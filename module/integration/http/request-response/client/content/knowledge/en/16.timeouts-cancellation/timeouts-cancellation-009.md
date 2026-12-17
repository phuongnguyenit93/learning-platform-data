# Preventing Deadline-Expired Calls from Holding Connections or Threads

## 1. The Problem: Caller Timed Out While Resources Remain Occupied

An Orders application calls the Inventory API. After two seconds, the service layer throws `InventoryTimeout` to avoid breaching its SLA. Yet the thread reading the HTTP response may keep waiting up to 30 seconds, or the connection remains pinned by an unclosed response body. Under high traffic, calls **already expired from a business standpoint** pile up inside the system:

- Application thread pools fill up even though users already received timeout errors.
- The HTTP pool shows high `leased` connections, few `available`, and growing `pending` queues.
- Outer retries launch new requests while old attempts keep running.
- Unobserved subscriptions or callbacks keep processing, parsing bodies, or writing to databases.
- Server-side transactions may already have run even though the client gave up on the result.

**Deadline** is the point in time/limit after which a result is no longer useful for an operation. **Cancellation** requests stopping unneeded work. **Resource release** returns/closes connections, response bodies, buffers, tasks, and threads. These three relate closely, yet **are not automatically synonymous**.

In the **Timeouts and Cancellation** chapter of the **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`** module, this lesson focuses on **preventing deadline-expired calls from continuing to hold connections or threads**. Knowledge is grounded in reliable HTTP client design: URIs, headers, methods, authentication, timeouts/retries, connection management, responses, observability, and abnormal network testing using JDK HttpClient, Spring RestClient/WebClient, and related HTTP stacks.

After this lesson, you will be able to:

1. Separate **waiter** timeouts, **logical operation** deadlines, and real **HTTP transport** cancellation.
2. Carry remaining time budgets across multiple API calls, retries, queues, and body-processing steps.
3. Proactively stop or bound remaining work in **JDK HttpClient, OkHttp, Apache HttpClient 5, Spring RestClient, and WebClient**.
4. Reclaim response bodies, connection leases, Reactive Streams subscriptions, and executor resources across success/error/cancel branches.
5. Handle races between timeouts, late responses, retries, and side-effecting writes.
6. Verify via tests that **no tasks/sockets/connections stay held needlessly**, rather than merely asserting a timeout exception.

> **Technical scope:** Illustrative code uses Java 17+, modern JDK HttpClient, core OkHttp 4.x/5.x APIs, Apache HttpClient 5 Classic, and Spring Framework 6.x/WebClient with Reactor Netty. Cancellation APIs and I/O termination are **best effort**, varying by stack/JDK/version. Never extrapolate one library's behavior to another or treat a timeout wrapper as proof the server stopped processing.

## 2. Three Distinct "Time's Up" Layers

| Concept | Core question | What it **does not do automatically** |
| --- | --- | --- |
| **Waiter timeout** | How long does the caller thread/future wait at most? | Guarantee the underlying request stopped |
| **Operation deadline** | After what instant are results no longer acceptable? | Close responses or return pool connections |
| **Transport cancellation/abort** | Is the HTTP stack asked to stop I/O and free resources? | Promise the server never received or committed the request |
| **Resource release** | Are streams/bodies/sockets/leases/buffers/tasks closed or returned? | Determine idempotency or business outcomes |

Example with `Future.get(2, SECONDS)`:

```java
try {
    return future.get(2, TimeUnit.SECONDS);
} catch (TimeoutException timeout) {
    // Caller stops waiting.
    // The underlying HTTP future/task is NOT automatically cancelled.
    throw new InventoryTimeoutException(timeout);
}
```

This snippet **bounds only `get`**. Without cancelling the task, setting transport timeouts, or closing responses, the network request can continue running. Even `future.cancel(true)` mainly **sends an interrupt/cancel request**; it cannot force every I/O API to comply immediately.

**Right goal:** once results are no longer acceptable, stop spawning new work, request cancellation of in-flight work through the transport's real API, and verify resources return within reasonable bounds.

## 3. Request Lifecycle: Failures Must Flow to Cleanup

```mermaid
flowchart TD
    A["Operation starts: deadline + request ID"] --> B["Wait for pool / DNS / connect / TLS"]
    B --> C["Send request and read response"]
    C --> D{"Response finished before deadline?"}
    D -->|Yes| E["Decode + validate + commit result"]
    D -->|No| F["Deadline expired: signal cancel/abort"]
    E --> G["Consume or close response"]
    F --> H["Stop retries / downstream processing"]
    H --> G
    G --> I["Release pool lease, stream, buffer, and task"]
    I --> J["Operation ends; record outcome"]
```

In practice, timeouts strike **right while waiting on the pool**, before TCP even opens, or **after receiving status 200** while reading the body. Those states carry different root causes and costs. Never log `HTTP 200` on response headers and declare success before payload decoding finishes.

### 3.1. States Worth Observing

An operation can move through these states:

```text
NEW -> QUEUED -> ACQUIRING -> CONNECTING -> SENDING
                              -> READING -> DECODING
                              -> COMPLETED
                        \----> FAILED
                        \----> CANCEL_REQUESTED -> TERMINATED
```

This is an **illustrative state model**, not a standard HTTP client API. `CANCEL_REQUESTED` differs from `TERMINATED`: the cancel signal was sent, yet callbacks/network tasks may still be unwinding, and connection closure may occur later.

## 4. Overall Deadlines Differ from Per-Phase Timeouts

An HTTP request may use:

- `connectionRequestTimeout` / `pendingAcquireTimeout` to cap pool waits.
- DNS query timeout if supported by the resolver/transport.
- TCP connect timeout and TLS handshake timeout for new connections.
- Write/read/response timeouts to avoid hanging on I/O.
- **Overall deadline** for the whole operation, covering queueing, retries, backoff, and result processing.

Example starting budget of **1,500 ms**:

| Phase | Actual time spent | Remaining budget |
| --- | ---: | ---: |
| Operation start | 0 ms | 1,500 ms |
| Pool wait | 200 ms | 1,300 ms |
| DNS + TCP + TLS | 330 ms | 970 ms |
| Server returns headers | 450 ms | 520 ms |
| Read body / decode | 300 ms | 220 ms |
| Downstream logic | Must finish within 220 ms | Must not reset to 1,500 ms |

**Total timeout is not a naive sum of individual timeouts.** Phases get skipped on connection reuse, repeat across multiple IPs or redirects, and spawn new attempts on retries. The overall deadline must travel with the **logical operation**, never re-initialized inside internal helper calls.

## 5. Using a Monotonic Clock to Calculate Remaining Time

An in-process Java deadline should measure elapsed time using **`System.nanoTime()`**, independent of system clock shifts from NTP or manual adjustments.

```java
import java.time.Duration;

public final class Deadline {
    private final long startedNanos;
    private final long budgetNanos;

    private Deadline(Duration budget) {
        if (budget.isNegative() || budget.isZero()) {
            throw new IllegalArgumentException(
                    "Deadline budget must be positive");
        }
        this.startedNanos = System.nanoTime();
        this.budgetNanos = budget.toNanos();
    }

    public static Deadline after(Duration budget) {
        return new Deadline(budget);
    }

    public Duration remaining() {
        long elapsed = System.nanoTime() - startedNanos;
        long left = budgetNanos - Math.max(0L, elapsed);
        return Duration.ofNanos(Math.max(0L, left));
    }

    public boolean expired() {
        return remaining().isZero();
    }
}
```

This compact pattern targets **short, positive budgets**, not extreme durations that overflow `toNanos()`. `nanoTime()` applies strictly to elapsed/deadline tracking **within the same process**; never transmit `nanoTime` values over HTTP for another process to compare.

Usage:

```java
Deadline deadline = Deadline.after(
        Duration.ofMillis(1_500));

// After queueing or another service consumed time:
Duration remaining = deadline.remaining();
if (remaining.isZero()) {
    throw new IllegalStateException(
            "Operation deadline expired, do not issue new HTTP call");
}
```

### 5.1. Distributed Deadlines Require Explicit Conventions

When propagating budgets across services, use an agreed header such as `X-Request-Timeout-Ms` or `X-Request-Deadline`. **These are not universal standard HTTP timeout headers**; downstreams should accept them only per contract, clamp values, and authenticate callers.

If sending an absolute UTC timestamp, account for cross-host clock skew. If sending remaining duration, deduct transit/queueing costs. Either way, upstreams must impose an **internal deadline cap** so untrusted clients cannot demand infinitely held connections.

## 6. Blocking Work Before It Even Starts

Cancelling in-flight work matters, yet **even cheaper is never starting expired work**:

```java
Duration left = deadline.remaining();
if (left.isZero()) {
    return Mono.error(new TimeoutException(
            "No budget left to call Inventory"));
}
return inventoryApiCall(left);
```

`inventoryApiCall(left)` is an **illustrative** method returning `Mono<?>`, defined by the application adapter. In reactive pipelines, compute `remaining()` **when subscription/attempt actually begins**, not early at publisher assembly, to avoid stale budgets.

Checkpoints to verify the deadline:

1. Before submitting a task to an executor queue.
2. Before acquiring a connection or building a new HTTP request.
3. Before every retry after backoff.
4. Before launching a second downstream call in a workflow.
5. Before parsing or processing a large payload when results are no longer useful.
6. Before committing results to caches/application state, especially on late responses.

**Caution on step 6:** not every commit can be cancelled over caller deadlines. Critical writes require state machines and reconciliation; you cannot casually roll back already-executed backend work.

## 7. Types of Post-Timeout Resource Leaks

| Failure mode | Symptom | Prevention mechanism |
| --- | --- | --- |
| **Zombie blocking task** | `Future.get` times out yet worker remains stuck in `read()` | Transport timeouts + supported cancel/close + bounded executor |
| **Pinned pool lease** | Unclosed HTTP response; `leased` climbs | Consume/close response across all branches |
| **Late callback** | Caller abandoned request yet callback parses/updates state | Cancellation state, race guards, idempotent callbacks |
| **Retry amplification** | New retry launches while prior attempt still runs | Shared deadline, attempt budget, abort prior attempt where appropriate |
| **Unbounded executor queue** | Callers time out while tasks keep queueing | Bounded queue, explicit rejection, cancel queued entries |
| **Uncancelled reactive work** | Pipeline stays alive after downstream client leaves | Propagate cancellation; avoid fire-and-forget `subscribe()` |
| **`DataBuffer` leak** | Direct memory climbs despite timed-out requests | Release/consume `DataBuffer` per API |
| **Unbounded streaming** | SSE/downloads hold connections permanently | Streaming deadlines, max bytes/items, cancellation policy |

Monitoring exception counts alone is insufficient. A system can show low timeout rates while **leased connections** and blocked threads mount due to forgotten response bodies.

## 8. Differences Between Interrupt, Cancel, and Close

In Java:

- **`Thread.interrupt()`** sets the interrupt flag and affects blocking APIs that honor interruption; many I/O calls do not guarantee immediate exit.
- **`Future.cancel(true)`** requests cancellation and attempts to interrupt the worker; actual effect depends on worker code and waiting APIs.
- **`CompletableFuture.cancel(...)`** changes completion state; network I/O impact depends on the future subtype and implementation that created it.
- **HTTP transport cancellation** (e.g., `OkHttp Call.cancel()` or JDK `sendAsync` cancelable futures) attempts to halt the real request.
- **`close()` on response/body/socket** frees resources per API; an aborted connection may close rather than return to the pool for reuse.

```text
Caller no longer needs result
    |
    +--> stop awaiting result / complete future with error
    |
    +--> request transport or subscription cancellation
    |
    +--> close/return response body and buffers
    |
    +--> prevent new retries or side effects
    |
    +--> observe actual resource state
```

**Do not equate "future completed exceptionally" with "worker terminated".** A future can report timeout while a socket or thread keeps running underneath.

## 9. Anti-Pattern: Wrapping RestTemplate in Future.get(timeout)

Dangerous example:

```java
ExecutorService executor = Executors.newFixedThreadPool(10);
Future<Stock> future = executor.submit(
        () -> restTemplate.getForObject(
                "https://inventory.example.com/v1/stocks/SKU-42",
                Stock.class));

try {
    return future.get(500, TimeUnit.MILLISECONDS);
} catch (TimeoutException error) {
    // WRONG: abandons future without controlling underlying HTTP call.
    throw new InventoryTimeoutException(error);
}
```

When `get` expires at 500 ms, the task running `getForObject` **may keep waiting for connect, read timeout, or response**; all 10 workers gradually get tied up. If the first request hangs for 30 seconds, the caller waits half a second while the executor stays jammed for 30 seconds.

Adding `future.cancel(true)` improves task handling **yet is not a complete solution**. If the underlying I/O ignores interrupts, threads and connections stay pinned. Prioritize:

1. Timeouts enforced at the **real transport** (connect, read/response, pool lease, TLS if applicable).
2. Overall deadline for orchestration and retries.
3. Transport-supported cancellation/abort mechanisms.
4. Bounded executors/pools without infinite task queues.
5. Closing/consuming response bodies and tracking post-cancel resources.

### 9.1. Why `ExecutorService.shutdownNow()` Does Not Solve Individual Requests

`shutdownNow()` interrupts all workers in a shared executor, disrupting healthy concurrent requests, without guaranteeing all blocking I/O stops. **Never shut down an entire executor over one request timeout**; manage cancellation **per operation**, reserving executor shutdown for application lifecycle.

## 10. JDK HttpClient: Request Deadlines and Cancelling sendAsync

JDK `java.net.http.HttpClient` exposes `HttpRequest.Builder.timeout(...)` and `sendAsync(...)` returning `CompletableFuture`.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;

HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .build();

Deadline deadline = Deadline.after(
        Duration.ofSeconds(5));

Duration left = deadline.remaining();
if (left.isZero()) {
    throw new IllegalStateException("Deadline expired");
}

HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create(
                "https://inventory.example.com/v1/stocks/SKU-42"))
        .timeout(left)
        .GET()
        .build();

CompletableFuture<HttpResponse<String>> pending =
        client.sendAsync(
                request, HttpResponse.BodyHandlers.ofString());
```

**Never instantiate a new `HttpClient` per request.** Reuse HTTP clients per lifecycle so connection pooling avoids repeated DNS/TCP/TLS overhead.

In modern JDKs, `sendAsync` futures support cancellation per HTTP implementation mechanics. Still, cancellation is **best effort**: it may abort the active exchange and close the stream/connection, without promising the server never received the request or sockets reclaim synchronously inside callbacks.

### 10.1. Do Not Rely Solely on orTimeout for Cancellation

```java
CompletableFuture<HttpResponse<String>> response =
        client.sendAsync(
                request, HttpResponse.BodyHandlers.ofString());

response.orTimeout(2, TimeUnit.SECONDS);
```

`orTimeout` completes the future exceptionally after the duration; **it is not a universal contract cancelling the underlying HTTP exchange**. To stop the transport, configure native request timeouts and invoke cancel via the future/request/HTTP implementation API.

To separate `HttpTimeoutException`, `HttpConnectTimeoutException`, TLS errors, and app-requested cancels, inspect the **cause chain** and operation state. Never assign HTTP `504` when no response arrived.

### 10.2. Cancelling via the sendAsync Future Itself

```java
CompletableFuture<HttpResponse<String>> exchange =
        client.sendAsync(
                request, HttpResponse.BodyHandlers.ofString());

// When caller truly no longer needs the result:
boolean cancellationRequested = exchange.cancel(true);
```

`cancel`'s return value tells whether the future transitioned to cancelled state, **not a receipt confirming the server stopped**. Never record `connectionReleased=true` merely because `cancel(true)` returned `true`.

### 10.3. Deadlines Do Not Live Solely Inside HttpRequest

If an operation spent 1 second waiting in a queue before calling `sendAsync`, creating a fresh 5-second request timeout lets total workflow duration reach nearly 6 seconds. Pass **`deadline.remaining()` into the request** and block new attempts once budget runs out, rather than reusing `Duration.ofSeconds(5)` for every try.

## 11. JDK HttpClient: BodyHandlers Decide When the Body Truly Ends

Two body handlers have distinct lifecycle semantics:

- `BodyHandlers.ofString()` collects the body into a `String` before completing the `HttpResponse<String>` future.
- `BodyHandlers.ofInputStream()` can return a response carrying an **unconsumed stream**. The caller must read or close the stream properly; seeing the future complete does not mean the connection returned to the pool.

```java
import java.io.InputStream;
import java.net.http.HttpResponse;

CompletableFuture<HttpResponse<InputStream>> responseFuture =
        client.sendAsync(
                request, HttpResponse.BodyHandlers.ofInputStream());

responseFuture.thenAccept(response -> {
    try (InputStream body = response.body()) {
        // Process body only while still valid.
        // Large files require byte caps and dedicated deadlines.
        byte[] firstBytes = body.readNBytes(1024);
        processPreview(firstBytes); // Illustrative app function.
    } catch (Exception error) {
        reportDownloadFailure(error); // Illustrative app function.
    }
});
```

**This is a lifecycle illustration, not a complete file-download strategy.** `processPreview` and `reportDownloadFailure` represent application methods. Reading only the first 1 KiB and closing early may prevent connection reuse, yet **freeing resources outweighs preserving a connection whose data is no longer needed**.

### 11.1. Race: Future Cancelled Yet Response Still Arrives?

Timeouts, response headers, body streaming, and cancellation can happen nearly simultaneously. With stream-returning body handlers:

1. Discard results once the deadline expires if business rules forbid late use.
2. Close the body whenever code receives a stream no longer needed.
3. Do not rely solely on `whenComplete` on a cancelled future to retrieve a response that will never be delivered through that future.
4. Write tests proving your target JDK transport frees connections/tasks after cancellation.

**Note:** closing `InputStream` can affect connection reuse, yet never risk a resource leak just to optimize reuse. With large bodies and frequent calls, this is the difference between a healthy pool and an exhausted one.

## 12. OkHttp: callTimeout and Call.cancel() Reinforce Each Other

OkHttp lets you configure:

- `connectTimeout`, `readTimeout`, `writeTimeout` for I/O phases;
- `callTimeout` for the **entire HTTP call** per OkHttp semantics, covering DNS, connect, read/write, and OkHttp-driven redirects/retries;
- `Call.cancel()` to abort an active or dispatcher-queued call.

Example:

```java
import java.io.IOException;
import java.util.concurrent.TimeUnit;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;

OkHttpClient client = new OkHttpClient.Builder()
        .connectTimeout(2, TimeUnit.SECONDS)
        .readTimeout(3, TimeUnit.SECONDS)
        .writeTimeout(3, TimeUnit.SECONDS)
        .callTimeout(5, TimeUnit.SECONDS)
        .build();

Request request = new Request.Builder()
        .url("https://inventory.example.com/v1/stocks/SKU-42")
        .get()
        .build();

okhttp3.Call call = client.newCall(request);

try (Response response = call.execute()) {
    if (!response.isSuccessful()) {
        throw new IOException(
                "Inventory HTTP " + response.code());
    }
    String content = response.body() == null
            ? ""
            : response.body().string();
    // Validate content before business use.
}
```

**`try (Response response = ...)`** closes the response body per OkHttp contract across both 2xx and error statuses. Never keep `ResponseBody` open to read on another thread after the request expires.

### 12.1. callTimeout Differs from readTimeout

`readTimeout(3s)` primarily bounds individual read waits per OkHttp policy; a server trickling bytes on schedule can stretch **total download time** well past three seconds. `callTimeout(5s)` imposes a broader bound across the call, including multiple phases and internal redirects/retries.

Even so, **an OkHttp Call's `callTimeout` excludes workflow time spent before creating/enqueuing the call**, such as app queue waits, prior database work, or outer-layer retries creating new `newCall()` instances. Share one logical-operation **`Deadline`**.

### 12.2. Cancelling a Specific Call

```java
okhttp3.Call call = client.newCall(request);

// In timeout/cancel branch, caller stops needing response:
call.cancel();

boolean cancelled = call.isCanceled();
```

`isCanceled()` reports the call's cancel state, **not proof the upstream skipped processing**. Callbacks can still receive cancellation failure, and I/O stops best effort. A `Call` cannot be re-executed/enqueued once used; retries must create a new Call after verifying deadline and idempotency.

## 13. OkHttp enqueue: Connecting Caller Cancellation to the Call

OkHttp `enqueue(...)` is callback-based async. When wrapping it in `CompletableFuture<T>`, a common bug is **expiring the future without forwarding cancel to the Call**.

Small-body bridge example:

```java
import java.io.IOException;
import java.util.concurrent.CancellationException;
import java.util.concurrent.CompletableFuture;
import okhttp3.Call;
import okhttp3.Callback;
import okhttp3.Request;
import okhttp3.Response;
import org.jetbrains.annotations.NotNull;

public final class OkHttpFutureBridge {
    private final okhttp3.OkHttpClient client;

    public OkHttpFutureBridge(okhttp3.OkHttpClient client) {
        this.client = client;
    }

    public CompletableFuture<String> get(Request request) {
        Call call = client.newCall(request);

        CompletableFuture<String> result =
                new CompletableFuture<>() {
                    @Override
                    public boolean cancel(boolean mayInterruptIfRunning) {
                        boolean changed =
                                super.cancel(mayInterruptIfRunning);
                        call.cancel(); // Propagate cancel to HTTP transport.
                        return changed;
                    }
                };

        call.enqueue(new Callback() {
            @Override
            public void onFailure(
                    @NotNull Call call, @NotNull IOException error) {
                result.completeExceptionally(error);
            }

            @Override
            public void onResponse(
                    @NotNull Call call, @NotNull Response response)
                    throws IOException {
                try (response) {
                    if (result.isDone()) {
                        return; // Already cancelled/timed out; just close response.
                    }
                    if (!response.isSuccessful()) {
                        result.completeExceptionally(
                                new IOException(
                                        "HTTP " + response.code()));
                        return;
                    }
                    if (response.body() == null) {
                        result.complete("");
                    } else {
                        result.complete(response.body().string());
                    }
                } catch (IOException error) {
                    result.completeExceptionally(error);
                }
            }
        });

        return result;
    }
}
```

This shows `CompletableFuture.cancel(...)` proactively invoking `Call.cancel()`. In OkHttp **4.x**, `@NotNull` annotations follow project dependencies; with OkHttp 5.x, match version annotation packages or omit if compiler overrides permit.

**Do not call `result.orTimeout(...)` assuming the `cancel` override runs.** `orTimeout` completes the future **exceptionally** without necessarily calling `cancel(...)`. For overall deadlines, configure transport `callTimeout` (from remaining budget) and/or a dedicated deadline hook that **explicitly calls `call.cancel()`** on expiry.

### 13.1. Races Still Exist in the Bridge

`result.isDone()` is checked before reading the body; the deadline can expire **right after that check**. When the caller cancels, `Call.cancel()` asks I/O to stop; the callback must still rely on `try (response)` to close the body on every branch.

`result.complete(...)` returns `false` if timeout/cancel already won. In that case, trigger zero downstream side effects outside the future. For large bodies, enforce size limits and avoid buffering an entire response just to discover the caller left.

### 13.2. One HTTP Call Has One Response Owner

Once the callback receives `Response`, the callback owns closing it. **Never store `Response` in a singleton field**, pass raw streams outward, or skip closing simply because `future.complete(...)` returned `false`.

## 14. Spring RestClient/RestTemplate: Why Cancelling Blocking Calls Is Hard

`RestClient` and `RestTemplate` are **synchronous** HTTP client facades. A call like:

```java
Stock stock = restClient.get()
        .uri("/v1/stocks/{sku}", "SKU-42")
        .retrieve()
        .body(Stock.class);
```

can hold the calling thread across DNS, pool acquire, TCP connect, TLS, response wait, or body parsing. Wrapping it in `CompletableFuture.supplyAsync(...)` and timing out the future **does not necessarily stop the blocking call underneath**.

**The fix for synchronous clients is multi-layered:**

1. Configure the request factory on the real transport with **pool lease, connect, response/read, and TLS timeouts** where supported.
2. Check **remaining budget** before calling to avoid issuing expired requests.
3. Use executors with **bounded threads and queues** if offloading blocking calls from main threads.
4. Provide **real cancellation capability** for the operation if the underlying transport supports it, rather than only timing out futures.
5. Ensure responses are consumed/closed and connections returned on all branches.
6. Under strict deadlines where blocking APIs cannot abort I/O reliably, consider migrating the adapter to an HTTP stack with **explicit cancellation** (e.g., WebClient/Reactor Netty or OkHttp Call).

### 14.1. Single-Phase Timeouts Do Not Equal Overall Deadlines

`connectTimeout=2s` and `readTimeout=3s` do not mean an operation finishes in 5 seconds. DNS, pool wait, TLS, retries, redirects, and body streaming all add time. Never name a property `totalTimeout` and wire it into `setReadTimeout`.

### 14.2. Never "Fix" Blocking with Unbounded Executors

Spawning a new `Thread` per HTTP request or using `Executors.newCachedThreadPool()` for hang-prone blocking I/O causes thread explosions during network outages. Enforce **concurrency caps + bounded queues**, and measure rejected/cancelled tasks after timeouts.

## 15. Apache HttpClient 5 Classic: Pool Lease, Response Body, Shutdown

With Spring RestClient using `HttpComponentsClientHttpRequestFactory` and Apache HttpClient 5 Classic, configure at minimum:

```java
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.util.Timeout;

PoolingHttpClientConnectionManager manager =
        PoolingHttpClientConnectionManagerBuilder.create()
                .setMaxConnTotal(64)
                .setMaxConnPerRoute(16)
                .setDefaultConnectionConfig(
                        ConnectionConfig.custom()
                                .setConnectTimeout(Timeout.ofSeconds(2))
                                .setSocketTimeout(Timeout.ofSeconds(3))
                                .build())
                .build();

RequestConfig requestConfig = RequestConfig.custom()
        .setConnectionRequestTimeout(Timeout.ofMillis(500))
        .setResponseTimeout(Timeout.ofSeconds(3))
        .build();

CloseableHttpClient apacheClient = HttpClients.custom()
        .setConnectionManager(manager)
        .setDefaultRequestConfig(requestConfig)
        .build();
```

These are **operational limits per phase**, not an automatic overall deadline. `connectionRequestTimeout` prevents infinite pool waits; `connectTimeout` prevents hung TCP connects; `responseTimeout`/`socketTimeout` cap their respective response/I/O phases.

Once a synchronous call enters blocking I/O, thread interruption **should not be treated as a guarantee** that the exchange and connection close immediately across every stack/version. Where strong cancellation is required, use transport APIs supporting per-operation abort/close or an async client, verified on your exact version.

### 15.1. Response Handler Lifecycle Management

```java
import java.nio.charset.StandardCharsets;
import org.apache.hc.client5.http.classic.methods.HttpGet;
import org.apache.hc.core5.http.HttpEntity;
import org.apache.hc.core5.http.io.entity.EntityUtils;

HttpGet get = new HttpGet(
        "https://inventory.example.com/v1/stocks/SKU-42");

String responseBody = apacheClient.execute(get, response -> {
    int status = response.getCode();
    if (status != 200) {
        throw new IllegalStateException(
                "Inventory HTTP " + status);
    }
    HttpEntity entity = response.getEntity();
    return entity == null ? ""
            : EntityUtils.toString(
                    entity, StandardCharsets.UTF_8);
});
```

This uses Apache's response handler to manage response lifecycle; `EntityUtils.toString` fits only small/bounded payloads. Production code must validate content types, schemas, and byte caps rather than trusting any 200 response.

**Never call `apacheClient.close()` after a single request timeout.** It is usually a shared client serving concurrent requests; closing it breaks unrelated operations. Close the pool/client with the **application lifecycle**, while reclaiming individual request responses/streams per call.

### 15.2. Pool Stats Confirm Release

With `PoolingHttpClientConnectionManager`:

```java
var stats = manager.getTotalStats();
int leased = stats.getLeased();
int pending = stats.getPending();
int available = stats.getAvailable();
int max = stats.getMax();
```

**A snapshot showing `leased > 0` does not mean a leak** if valid requests are in flight. Compare before/after timed-out requests finish, watch trends, and distinguish legitimate long streams from "orphaned" connections.

## 16. Reactor Netty/WebClient: Subscription-Driven Cancellation

`WebClient` provides reactive publishers. When downstream **cancels the subscription**, Reactor propagates cancellation back to the HTTP connector, stopping I/O reads/writes and reclaiming connections/buffers per lifecycle.

```java
import java.time.Duration;
import reactor.core.publisher.Mono;
import reactor.core.publisher.SignalType;

Mono<Stock> stock = webClient.get()
        .uri("/v1/stocks/{sku}", "SKU-42")
        .retrieve()
        .bodyToMono(Stock.class)
        .timeout(Duration.ofMillis(1_500))
        .doFinally(signal -> {
            // Track COMPLETE, ERROR, CANCEL...
            recordTermination(signal);
        });
```

`recordTermination` is an illustrative instrumentation helper; **never run heavy blocking I/O inside `doFinally`**. Observing `doFinally(CANCEL)` or `doFinally(ON_ERROR)` reports Reactor's **lifecycle signal**, not a synchronous receipt that the socket returned to the pool.

### 16.1. Timeouts Must Wrap the Right Scope

Compare:

```java
// Each attempt gets its own timeout; retries can stretch total duration.
Mono<Stock> wrongScope = callInventory()
        .timeout(Duration.ofSeconds(1))
        .retry(2);

// Outer timeout bounds the retry/backoff pipeline per subscription.
Mono<Stock> boundedScope = callInventory()
        .retryWhen(
                reactor.util.retry.Retry.backoff(
                        2, Duration.ofMillis(100)))
        .timeout(Duration.ofSeconds(2));
```

`callInventory()` is an application function returning `Mono<Stock>`, e.g., a WebClient source. Placing `timeout` **outside** the retry chain bounds total subscription wait under Mono semantics, whereas an inner timeout resets on each resubscription. Production code still needs retry error filtering: `retryWhen` must never apply indiscriminately to side-effecting POSTs or HTTP 4xx.

**Note:** workflow deadlines covering steps prior to `callInventory()` must begin at the **start of the workflow**, never granting a fresh two seconds after prior steps finished.

### 16.2. Cancellation Does Not Roll Back the Backend

`Mono.timeout(...)` cancels the upstream subscription; Reactor Netty tries to abort the HTTP exchange. Still, a POST committed by the server before cancel arrives **is not rolled back** simply because the client stopped waiting. Use idempotency keys and status lookups on unknown outcomes.

## 17. Reactive Cancellation Easily Breaks with Manual subscribe()

Anti-pattern:

```java
public Mono<Void> placeOrder() {
    // WRONG: detached subscription, not tied to caller.
    webClient.post()
            .uri("/v1/reservations")
            .bodyValue(new ReservationCommand("SKU-42", 2))
            .retrieve()
            .bodyToMono(String.class)
            .subscribe(receipt -> persist(receipt));

    return Mono.empty(); // Caller thinks workflow completed.
}
```

If the caller times out or cancels `placeOrder()`, the inner subscription keeps running because **it is outside the returned reactive chain**.

Better pattern:

```java
public Mono<Void> placeOrder() {
    return webClient.post()
            .uri("/v1/reservations")
            .bodyValue(new ReservationCommand("SKU-42", 2))
            .retrieve()
            .bodyToMono(ReservationReceipt.class)
            .flatMap(receipt -> reactiveStore.save(receipt))
            .then();
}
```

`ReservationCommand`, `ReservationReceipt`, and `reactiveStore.save(...)` are illustrative application types/APIs; the repository **must be genuinely non-blocking** if running on the event loop. Never spawn fire-and-forget subscriptions to dodge timeouts or hide write failures.

### 17.1. flatMap Can Trigger Unintended Fan-Out

If `flatMap` invokes many HTTP APIs without a concurrency cap, connections and subscriptions spike rapidly. Use `flatMap(fn, concurrency)` paired with pool limits, rate limiting, timeouts, and retry budgets.

**Reactive Streams backpressure is not an HTTP rate limiter.** Connectors, proxies, and servers maintain independent buffering and concurrency limits.

## 18. WebClient: Read Bodies Inside Lifecycle, Leave No Orphan Connections

With `retrieve().bodyToMono(Stock.class)`, Spring codecs consume the body before emitting the DTO. With `exchangeToMono`, the application inspects status/headers and decides how to read the body:

```java
Mono<Stock> result = webClient.get()
        .uri("/v1/stocks/{sku}", "SKU-42")
        .exchangeToMono(response -> {
            if (response.statusCode().is2xxSuccessful()) {
                return response.bodyToMono(Stock.class);
            }
            return response.createException()
                    .flatMap(error -> Mono.<Stock>error(error));
        })
        .timeout(Duration.ofSeconds(2));
```

With `exchangeToMono`, Spring manages releasing unconsumed bodies per callback contract; **never pass raw `ClientResponse` or `DataBuffer` outside the lifecycle for ad-hoc later use**. Any code retaining body stream references must enforce explicit ownership/release.

### 18.1. Branches That Do Not Read a Body

When an endpoint returns `204 No Content` or `304 Not Modified`, do not attempt JSON decoding. If only status matters:

```java
Mono<Integer> status = webClient.head()
        .uri("/v1/stocks/{sku}", "SKU-42")
        .exchangeToMono(response ->
                Mono.just(response.statusCode().value()));
```

This example uses `HEAD`, which carries no body per protocol. For a GET with an unneeded body, rely on WebClient's body-release handling to avoid pinning connections; Spring `exchangeToMono` cleans up when the callback completes.

### 18.2. Avoid Legacy Raw exchange() Where Release Is Forgotten

Older APIs returning raw `ClientResponse` make it easy to forget consuming/releasing bodies. Prefer `retrieve`, `exchangeToMono`, or `exchangeToFlux` so Spring governs lifecycle cleanly, especially under cancellation.

## 19. DataBuffer and Streaming: Cancellation Must Free Memory Too

When streaming bytes in WebFlux, connectors often use **reference-counted buffers**. If application code consumes `DataBuffer` directly without releasing when done, direct memory climbs even after the socket closes.

Pattern for **inspecting buffers and releasing immediately**:

```java
import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferUtils;
import reactor.core.publisher.Flux;

Flux<DataBuffer> byteStream = webClient.get()
        .uri("/v1/files/{id}", "file-42")
        .retrieve()
        .bodyToFlux(DataBuffer.class);

Mono<Long> counted = byteStream
        .map(buffer -> {
            try {
                return (long) buffer.readableByteCount();
            } finally {
                DataBufferUtils.release(buffer);
            }
        })
        .reduce(0L, Long::sum);
```

This is a **counting example**, not real file downloading. For writing files, prefer APIs like `DataBufferUtils.write(...)` per contract, checking ownership-release semantics so each buffer releases **exactly once**. Never release a buffer before downstream finishes reading it, nor hold buffers indefinitely.

### 19.1. Byte Limits and Streaming Duration

A `Flux<DataBuffer>` can emit continuously; `collectList()` on an unbounded stream holds every buffer and exhausts memory. Enforce **max bytes**, duration caps, consumer rate control, and cancel when no more data is needed. After timeouts, verify byte sources close, retained buffers release, and file-writing stops.

## 20. Blocking Operators on the Event Loop Degrade Cancellation

Example:

```java
Mono<Stock> unsafe = webClient.get()
        .uri("/v1/stocks/SKU-42")
        .retrieve()
        .bodyToMono(Stock.class)
        .map(stock -> {
            Thread.sleep(5_000); // Never block the event loop.
            return stock;
        });
```

This illustrates an **anti-pattern**; real Java requires handling `InterruptedException`, so the snippet is not standalone compilable code. Blocking an event-loop thread stalls timers, cancellation, and unrelated HTTP operations.

If you are forced to invoke a blocking library:

```java
Mono<Stock> adapted = Mono.fromCallable(
        () -> blockingInventoryClient.fetch("SKU-42"))
        .subscribeOn(reactor.core.scheduler.Schedulers.boundedElastic())
        .timeout(Duration.ofSeconds(2));
```

`blockingInventoryClient` is an illustrative dependency. **`boundedElastic()` caps thread/queue growth per policy; it does not make blocking I/O interruptible**. When Mono times out, the worker can stay holding its connection if the underlying HTTP stack cannot cancel. Always configure transport timeouts, cap concurrency, and test actual resource recovery.

## 21. Never Emit Late Success After the Deadline Expired

Even when a request returns `200`, the callback may fire after the caller timed out. If the adapter updates caches, credits balances, creates reservations, or mutates order state in a late callback, the app causes **post-deadline side effects**.

Mental model:

```text
  T0: Operation started
  T1: HTTP request sent
  T2: Deadline expired -> caller receives TIMEOUT
  T3: HTTP response 200 arrives
  T4: Callback tries to update application state

  If T4 commits as if the request were still valid:
      -> zombie callback / stale update / race.
```

Maintain a **single** decision point for operation state. When cancel and result race, only one side may finalize the outcome. `CompletableFuture.complete(...)` returns a boolean showing whether it **won the race**; `compareAndSet` on dedicated state variables also guards transitions.

### 21.1. Guard Before Applying Side Effects

```java
if (deadline.expired()) {
    // Skip downstream processing that is no longer needed.
    return;
}

boolean accepted = operationState.compareAndSet(
        State.RUNNING, State.SUCCEEDED);
if (!accepted) {
    return; // Deadline/cancel or another outcome already won.
}

// Execute only writes backed by matching idempotency contracts.
updateReadOnlyCacheIfAllowed(result);
```

`operationState`, `State`, and `updateReadOnlyCacheIfAllowed` are illustrative application constructs. This guard **is not enough** to prevent a write already dispatched upstream pre-timeout; cross-process safety needs **idempotency, operation IDs, and reconciliation**.

## 22. Races Between Timeout, Success Response, and Cancellation

Never assume events arrive in a fixed sequence. Example:

```mermaid
sequenceDiagram
    participant C as Caller
    participant T as Deadline timer
    participant H as HTTP transport
    participant A as Async callback
    C->>H: Send request
    T-->>C: Deadline expired
    C->>H: Cancel / abort best effort
    H-->>A: Late success or error response
    A->>A: Check operation state
    alt State already TIMED_OUT
        A->>H: Close response / release resources
    else State RUNNING and deadline remains
        A-->>C: Complete result once
    end
```

Common races:

| Race | Consequence if mishandled | Mitigation |
| --- | --- | --- |
| Timeout right as headers arrive | Caller sees timeout yet callback holds stream | Callback checks state and always closes body |
| Timeout during JSON parse | Parser burns CPU, may mutate cache | Cap bytes/decode, check operation state |
| Cancel while request sits in queue | Task dispatches anyway after deadline | Cancel queued entry and re-check deadline right before send |
| Response completes right before cancel | Both branches try completing future | Atomic completion and winner check |
| Cancel during retry backoff | Timer fires an expired next attempt | Cancel scheduled retry and check remaining budget |
| Connection reuse after abort | Pool receives broken connection | Let transport close non-reusable connections |

**Reporting timeout to the caller must be idempotent.** Late callbacks may log/metric cleanly and release resources, yet **must never emit competing business outcomes**.

### 22.1. Cancellation Signals Are Asynchronous

Calling `cancel()` may confirm immediately that cancellation was **requested**; socket/buffer release events can follow later. Tests should observe two moments:

1. Deadline fires -> caller stops waiting.
2. After a **bounded cleanup grace period** -> resources are no longer held abnormally.

Never demand `leased==0` on the exact nanosecond of timeout. Define an eventual steady-state assertion once responses close and callbacks finish, without masking leaks behind huge grace periods.

## 23. Bounded Executors: Do Not Turn Timeouts into Zombie Queues

A **bounded executor** helps when blocking HTTP clients must be called from high-concurrency services. Example:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor httpWorkers = new ThreadPoolExecutor(
        8,                           // core threads
        8,                           // max threads
        30, TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(32),
        new ThreadPoolExecutor.AbortPolicy());
```

Here at most 8 tasks execute and 32 queue under this sample config. When full, `RejectedExecutionException` signals **exhausted capacity**; never auto-spill tasks onto an unbounded executor to hide overload.

### 23.1. Cancelling Queued Tasks

`Future.cancel(...)` transitions a future to cancelled even before execution starts. Yet **cancelled tasks can remain inside the queue structure until purged/drained**, depending on executor/task type.

Design requirements:

- Cancel tasks when callers no longer need results.
- Use bounded queues with proper cleanup/purge policies.
- Re-check `deadline.remaining()` **as soon as the task starts**, not only at submit time.
- Measure `activeCount`, queue depth, rejected counts, and task wait times.
- Never let an expired task send an HTTP call merely because it was finally dequeued.

### 23.2. Worker Deadline-Check Example

```java
Deadline deadline = Deadline.after(
        Duration.ofMillis(1_500));

Future<Stock> task = httpWorkers.submit(() -> {
    if (deadline.expired()) {
        throw new TimeoutException(
                "Deadline expired in executor queue");
    }
    return blockingGateway.fetchWithTransportTimeouts(
            "SKU-42", deadline.remaining());
});
```

`blockingGateway.fetchWithTransportTimeouts` is an **illustrative** adapter API; it must pass remaining time into the real HTTP transport. Once an HTTP call is sent, deadline expiry also needs proper abort/close mechanisms. **Checking only at entry cannot stop a task already wedged in I/O.**

## 24. Circuit Breakers and Bulkheads Complement Cancellation

When upstreams slow down:

- **Timeouts/deadlines** bound single operations.
- **Cancellation** asks unneeded work to stop.
- **Bulkheads** cap concurrent operations competing for threads/connections.
- **Circuit breakers** block new calls when failure/slowness rates breach thresholds.
- **Rate limiters** bound request rates per quota.

```mermaid
flowchart TD
    A["Request arrives"] --> B["Deadline still valid?"]
    B -->|No| F["Fail fast"]
    B -->|Yes| C["Bulkhead / concurrency budget"]
    C --> D["Circuit breaker"]
    D --> E["HTTP transport / pool"]
    E --> G["Response + close"]
    E --> H["Timeout / cancel"]
    H --> I["Abort best effort + release"]
```

An `OPEN` circuit breaker does not automatically free requests dispatched before opening. A large bulkhead does not fix response body leaks. Measure each resource independently; never increase thread counts solely from error rates.

### 24.1. Avoid Masking Overload with Aggressive Cancellation

If upstream p99 rises from 200 ms to 3 seconds, imposing a 100 ms deadline causes nearly every request to time out and cancel—solving nothing at the root. Analyze SLOs, saturation, backpressure, rate limits, and upstream contracts, then set timeouts that protect stability without excessive false failures.

## 25. Retries After Deadline: Never Issue a Second Request

Computing a fresh timeout per retry attempt is especially hazardous:

```text
Logical operation budget: 2 seconds

Attempt 1: times out after 1.5 seconds
Backoff:   0.4 seconds
Attempt 2: 0.1 seconds left -> must NOT reset timeout to 1.5 seconds
```

Granting Attempt 2 a fresh 1.5 seconds breaches the SLA even though every HTTP call stayed "within timeout". Sound pattern:

```java
Duration left = deadline.remaining();
if (left.compareTo(Duration.ofMillis(150)) < 0) {
    throw new TimeoutException(
            "Insufficient budget for a new attempt");
}

Duration attemptLimit = left.compareTo(
        Duration.ofMillis(600)) < 0
        ? left
        : Duration.ofMillis(600);

HttpRequest attemptRequest = HttpRequest.newBuilder()
        .uri(uri)
        .timeout(attemptLimit)
        .GET()
        .build();
```

`uri` was validated/encoded beforehand; this snippet shows a **GET eligible for policy-permitted retries**, not a template for POST/DELETE. `attemptLimit` uses only remaining budget; when the new attempt runs, continue enforcing cancellation and cleanup.

### 25.1. Timeout/Retry Order Determines Budget

With Reactor:

```java
Mono<Stock> wholeOperation = callInventory()
        .retryWhen(
                reactor.util.retry.Retry.backoff(
                        2, Duration.ofMillis(100)))
        .timeout(Duration.ofSeconds(2));
```

With JDK/OkHttp or synchronous services, create a **`Deadline`** at the start of the logical operation and pass `remaining()` into every attempt. Both styles must still account for body consumption, queues, and pre/post-HTTP business steps.

**Never retry without enough budget for both the attempt and backoff.** Do not hit upstreams with a few milliseconds left when actual success odds are near zero.

## 26. Idempotency: Cancellation Does Not Protect Writes

A reservation-creation POST:

```http
POST /v1/reservations HTTP/1.1
Host: reservation.example.com
Content-Type: application/json
Idempotency-Key: order-842-reserve-1

{"sku":"SKU-42","quantity":2}
```

The server may persist the reservation and lose the response; when the client times out and cancels:

- Never conclude "not written".
- Never return fake success without confirmation.
- Never retry using a **different idempotency key** for the same operation.
- If the API supports it, query by key/operation ID before deciding to resend.
- Distinguish `PENDING_RECONCILIATION` from `FAILED_NOT_COMMITTED` per contract.

Some systems provide outboxes/inboxes, transaction status endpoints, or confirmation webhooks. HTTP client cancellation is strictly a **resource behavior**, not a distributed transaction protocol.

### 26.1. Cancelling Reads vs. Cancelling Writes Require Different Policies

| Operation type | When deadline expires | When late response arrives |
| --- | --- | --- |
| Display-data GET | Cancel and discard unneeded results | Do not update UI for stale request; may cache per policy |
| Non-standard GET with side effects | Evaluate special contract | Never assume every GET is 100% side-effect-free |
| Payment-creation POST | Cancel waiting, save uncertain state | Reconcile by operation ID; prevent double commit |
| HTTP-idempotent PUT | Consider retry per contract | Check ETag/version; handle races |
| DELETE | HTTP-idempotent, response may vanish | Distinguish "deleted" from "not found" per API |
| SSE/stream | Cancel subscription, close stream | Ignore stale messages post-unsubscribe |

"Idempotent" describes **repeated execution effects**, not zero load or zero secondary errors. Retries still require budgets, backoff, and attempt tracking.

## 27. Deadline Propagation Across Multiple Microservices

Suppose a request crosses three hops:

```mermaid
sequenceDiagram
    participant U as User
    participant A as Order API
    participant B as Inventory gateway
    participant C as Stock backend
    U->>A: GET /checkout (deadline 2s)
    A->>B: HTTP request (remaining budget)
    B->>C: HTTP request (remaining budget)
    Note over A,C: All hops draw time from one logical budget
    C-->>B: Response or timeout
    B-->>A: On time / budget exhausted
    A-->>U: Result or timeout
```

At each hop:

1. Accept deadline/budget from a **trusted** caller and apply an internal ceiling.
2. Subtract queue waits, CPU work, and consumed network latency.
3. Set transport and operation timeouts aligned with **remaining budget**.
4. Stop calling downstreams once budget expires; cancel unneeded work.
5. Never treat upstream cancellation as proof downstreams halted instantaneously.
6. Propagate correlation IDs/trace context to observe which hop timed out.

There is no universal HTTP `Deadline` header understood automatically by every service. Custom headers work only when **both sides share semantics** and validation. Absolute timestamps require clock-skew tolerance; relative durations require hop overhead deductions.

### 27.1. Gateway Timeout Differs from Local Deadline

If an API gateway returns `HTTP 504` after 1 second, the client received **HTTP status 504**, unlike a local deadline expiring **without a status**. The gateway may keep executing its own upstream/cancel policies; never treat every 504 as a Java `HttpTimeoutException`.

## 28. Observability: Measuring "Expired Requests" and "Stopped Resources"

A system tracking only `timeout_count` misses zombie tasks. Measure concurrently:

| Signal | Question answered |
| --- | --- |
| `operation_deadline_expired_total` | How many logical operations expired? |
| `http_call_cancel_requested_total` | Was transport cancellation requested? |
| `http_call_terminated_total` | How many calls actually reached terminal lifecycle? |
| `late_callback_total` | Which callbacks arrived past deadline? |
| `http_pool_leased` / `http_pool_pending` | Are connections pinned / queues rising? |
| `http_request_in_flight` | How many HTTP exchanges remain active? |
| `blocking_executor_active` / `queue_depth` | Are threads/tasks backed up? |
| `reactive_cancel_total` | Which subscriptions were cancelled? |
| `response_body_open` / `bytes_in_flight` | Are bodies or buffers being reclaimed? |
| `retry_attempts_per_operation` | How many HTTP attempts does one logical call trigger? |
| `cleanup_delay_ms` | How long after cancel until resources actually finish? |

These are **suggested metric names**, not claims that JDK, OkHttp, Apache, Reactor Netty, or Spring emit them automatically. Prefer your stack's built-in Micrometer/OpenTelemetry instrumentation first, adding custom metrics only for gaps.

### 28.1. Avoid High-Cardinality Metric Labels

Never use `requestId`, arbitrary SKUs, user IDs, or raw URLs as metric labels. Use route templates, upstream names, methods, and normalized error/phase categories.

### 28.2. Structured Cleanup Log Example

```json
{
  "upstream": "inventory",
  "method": "GET",
  "route": "/v1/stocks/{sku}",
  "deadlineExpired": true,
  "cancelRequested": true,
  "terminationSignal": "CANCEL",
  "elapsedMs": 1522,
  "cleanupDelayMs": 43,
  "httpStatus": null,
  "outcome": "TIMEOUT"
}
```

Never fabricate `cleanupDelayMs` unless actual lifecycle completion was measured. `httpStatus=null` is valid when no HTTP response arrived; never fake status 500 to simplify dashboards. Never log Bearer tokens, cookies, sensitive queries, or raw error bodies.

## 29. Testing Fast Timeouts Where I/O Keeps Running

First, write a test **reproducing the anti-pattern**:

1. Use an HTTP test server that accepts requests and holds responses indefinitely.
2. Run a synchronous client inside a bounded executor.
3. At the caller, call `Future.get(200ms)` without cancelling.
4. Confirm the caller catches `TimeoutException`.
5. Observe the worker **remains active** or the server still sees an open connection.
6. Next, apply proper transport timeouts and cancellation.
7. Confirm after a bounded cleanup window that the worker is no longer stuck and the connection/stream released.

Never rely on the public Internet to simulate slow servers. With team-owned test servers, you control response headers, body cadence, TCP resets, and socket closure deterministically.

**Key test requirement:** do not stop at `assertThrows(TimeoutException.class)`; assert resource state **eventually stabilizes** post-timeout.

### 29.1. Do Not Confuse Caller Stopped Waiting with Worker Terminated

A `Future` can enter cancelled state while the worker thread remains blocked in I/O. Tests must separate:

- `future.isCancelled()` / `future.isDone()`;
- Executor `activeCount` / thread state;
- Pool `leased` / `pending`;
- Open client sockets/connections;
- Server request/close events.

`future.isDone()==true` alone does not prove the connection returned.

## 30. OkHttp MockWebServer: Verifying callTimeout and Callback Cleanup

With OkHttp 4.x and matching `mockwebserver` artifacts, tests can create a server **accepting requests without responding**:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.io.IOException;
import java.util.concurrent.TimeUnit;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.SocketPolicy;
import org.junit.jupiter.api.Test;

class OkHttpDeadlineTest {

    @Test
    void callTimeoutDoesNotWaitForServerForever()
            throws IOException {
        try (MockWebServer server = new MockWebServer()) {
            server.start();
            server.enqueue(new MockResponse()
                    .setSocketPolicy(SocketPolicy.NO_RESPONSE));

            OkHttpClient client = new OkHttpClient.Builder()
                    .callTimeout(300, TimeUnit.MILLISECONDS)
                    .connectTimeout(1, TimeUnit.SECONDS)
                    .readTimeout(5, TimeUnit.SECONDS)
                    .build();

            Request request = new Request.Builder()
                    .url(server.url("/slow"))
                    .build();

            long started = System.nanoTime();
            assertThrows(IOException.class, () -> {
                try (var response =
                        client.newCall(request).execute()) {
                    // Do not expect a response.
                }
            });

            long elapsedMs = TimeUnit.NANOSECONDS.toMillis(
                    System.nanoTime() - started);
            assertTrue(elapsedMs < 3_000,
                    "Must not wait until readTimeout=5s");
        }
    }
}
```

**Version note:** `okhttp3.mockwebserver` and `SocketPolicy.NO_RESPONSE` are standard MockWebServer **4.x** APIs; newer releases may change packages/artifacts/test structures. The `3_000 ms` bound is a generous CI tolerance, **not a demand for millisecond-exact timers**.

### 30.1. What Does This Test Actually Prove?

This test proves **`callTimeout` stops the caller from waiting forever** when the server sends no response. It is **not enough** alone to prove all sockets/dispatchers cleaned up at the instant of exception. In thorough integration tests:

- Wait a bounded grace period, then inspect `client.dispatcher().runningCallsCount()` / `queuedCallsCount()` per version.
- Verify which requests the server received and check callback/connection close events where supported.
- Loop repeatedly to detect socket/thread growth across requests.
- Include a large-body HTTP 200 branch verifying `Response.close()`.
- Include an explicit caller `Call.cancel()` before timeout, rather than testing `callTimeout` alone.

When testing async `enqueue`, coordinate callbacks with latches and **ensure callbacks always close `Response`**. Never assume `onFailure` executes synchronously on the thread calling `cancel()`.

## 31. Testing WebClient: Cancelling Subscriptions and Resources

For WebClient, tests should separate **Reactor logic** from **network transport**:

1. Unit test with `StepVerifier` to verify publisher completion, errors, or pipeline cancellation.
2. Integration test against an HTTP test server holding responses, slowing chunked bodies, or resetting connections to exercise **real Reactor Netty**.
3. Measure active connections/pending acquisitions and confirm no streams remain pinned post-cancel.

Example checking cancellation on a bounded publisher:

```java
import java.time.Duration;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

Flux<Long> stream = Flux.interval(
        Duration.ofMillis(100));

StepVerifier.create(stream)
        .expectNext(0L, 1L)
        .thenCancel()
        .verify();
```

This test **verifies only Reactive Streams cancellation**; it **issues zero network requests** and does not prove the HTTP connector closed sockets. That is why real slow-HTTP-server tests are mandatory.

### 31.1. Testing WebClient Network Timeouts

Test skeleton:

```java
// server.baseUrl() points to a real test HTTP server.
WebClient client = WebClient.builder()
        .baseUrl(server.baseUrl())
        .build();

Mono<String> response = client.get()
        .uri("/hold-response")
        .retrieve()
        .bodyToMono(String.class)
        .timeout(Duration.ofMillis(300));

StepVerifier.create(response)
        .expectError(java.util.concurrent.TimeoutException.class)
        .verify();
```

`server` is an **illustrative** test fixture; the test must implement `/hold-response` holding responses cleanly without shutting down mid-flight. When using `StepVerifier.withVirtualTime` for Reactor operators, **virtual schedulers do not simulate real DNS, TCP, or TLS**; testing network cancellation requires real servers/sockets plus metrics/connection checks.

### 31.2. Testing Queue Saturation Without the Internet

With a small Reactor Netty pool (e.g., `maxConnections=1` and `pendingAcquireTimeout=200ms`), have request A hold the HTTP/1.1 connection; request B waits and fails. After cancelling A, request C must succeed within finite time. This tests **resource recovery**, not merely "B got an acquire timeout".

## 32. Failure Injection Matrix: Assert Cleanup Too

| Scenario | Simulation technique | What to verify |
| --- | --- | --- |
| Task still in executor queue | Saturate workers, submit short-deadline task | When dequeued, task issues no new HTTP request |
| Pool acquire waiting | Pool size 1, response A holds connection | B times out/cancels; pending drops after cleanup |
| DNS hangs | Mock resolver / DNS test service | Deadline/cancel prevents infinite retries; right stage |
| TCP SYN dropped | Controlled network harness | Connect timeout; no fabricated HTTP status |
| TLS handshake stalled | Server accepts TCP yet stalls TLS | Handshake timeout; connection not held long-term |
| Server takes request, sends no headers | Test server holds connection | Client times out; call/worker stops or cleans up per transport |
| Server sends headers then cuts body | Returns `200`, closes mid-body | Never returns success DTO; body released |
| Server trickle-feeds bytes | Sends chunk before read timeout | Overall deadline still terminates call |
| `204` without body | Empty response | Does not hang waiting for nonexistent JSON |
| `404/503` with error body | Error response with body | Error branch never leaks streams |
| Oversized JSON response | Body exceeds max size | Byte cap enforced, close/cancel; memory stable |
| Caller cancels mid-decode | Response arrives near deadline | Late result does not corrupt state |
| OkHttp enqueue callback post-cancel | Latches/gates ordering events | Callback closes body; never completes future twice |
| WebClient subscription cancelled | Cancel `Disposable` / downstream | Terminates publisher, reclaims connection/buffers |
| JDK `ofInputStream` partially read | Read preview only | Stream closed; connection not leased forever |
| Retry backoff exceeds deadline | Attempt 1 fails, long backoff | No attempt 2 after expiry |
| POST commits yet response lost | Backend writes then resets | No duplicate retry; reconciliation triggered |
| Gateway returns `504` | Proxy returns HTTP response | Actual status distinguished from local timeout |
| HTTP/2 multiplexing | Multiple streams per connection | Do not apply HTTP/1.1 pool ownership assumptions |
| Client shuts down with active requests | Graceful shutdown test | Zero new tasks; active operations drained/cleaned within shutdown cap |

### 32.1. "Pass" Must Include Resource Criteria

Every timeout/cancel test should verify at least:

- **Caller bound:** caller does not wait forever.
- **No new work:** zero new attempts start after deadline expiry.
- **Transport termination:** call/subscription reaches a terminal state per contract within bounded cleanup time.
- **Resource recovery:** active workers, pool leased/pending, buffers, and sockets stay flat across repeated runs.
- **Business safety:** no fake success recorded, no duplicate side effects.
- **Observability:** accurate HTTP/transport/cancel classification without leaking secrets.

A test that only calls `assertThrows(TimeoutException.class)` fails to prove the core goal of **preventing deadline-expired calls from holding connections or threads**.

## 33. When to Replace the HTTP Client Instead of Adding Wrappers

If business requirements demand "after 800 ms, abort an HTTP exchange and reclaim resources within measurable bounds", evaluate the HTTP stack's **true cancellation capabilities** rather than wrapping every synchronous call in `Future.get(800ms)`.

| Need | Design direction |
| --- | --- |
| Synchronous service, small responses, finite timeouts | RestClient/RestTemplate + proper request factory, explicit response lifecycle |
| Per-call cancellation of active requests by caller | Transport API with explicit cancel/abort, e.g., OkHttp `Call.cancel()` |
| High concurrency, reactive pipelines | WebClient + Reactor Netty, subscription cancellation |
| JDK-only integration | JDK HttpClient `HttpRequest.timeout` + best-effort `sendAsync` cancel |
| Deeply pooled Apache Classic | Pool lease/connect/response timeouts, response handlers, bounded blocking workers |
| Long-lived SSE/downloads | Explicit streaming design, byte/duration caps, cancellation, and buffer ownership |
| Critical write operations | Deadline + idempotency + status lookup/reconciliation; never use cancel for rollback |

**Do not migrate from RestClient to WebClient solely because average response latency is high.** First diagnose whether the bottleneck is DNS, pooling, TCP, TLS, upstream, decoding, or leaks. Changing HTTP stacks alters threading, observability, error handling, and testing; do it when real cancellation/concurrency needs justify it.

## 34. Production Incident Runbook

Suppose reports arrive: "API times out in 2 seconds, yet the JVM still has 500 HTTP threads waiting":

1. **Identify the logical operation and upstream:** client name, route template, concurrency, deadline, HTTP method.
2. **Locate where timeout fired:** `Future.get`/`orTimeout`, native request timeout, Netty timeout, or gateway 504?
3. **Inspect threads:** thread dumps/JFR reveal blocking frames, queue depth, and active workers.
4. **Inspect pools:** leased, available, pending, max; check for unclosed or long-held response bodies.
5. **Inspect transport phases:** DNS/connect/TLS/response/body timings; distinguish reused vs. new connections.
6. **Trace cancellation path:** when callers expire, do they actually invoke cancel/abort/dispose?
7. **Check late callbacks:** are expired callbacks still updating caches/DBs or launching retries?
8. **Count real attempts:** are server/gateway/mesh layers silently retrying and amplifying load?
9. **Fix the right layer:** transport timeouts, bounded executors, body closure, bulkheads, or a cancellable client API.
10. **Regression test:** reproduce the slow server in CI/staging, asserting cleanup and zero duplicate writes.

**Never blindly bump `maxConnections`, `maxThreads`, or timeouts to silence alerts.** When zombie requests or body leaks are the cause, raising capacity only delays exhaustion.

## 35. Error-Prone Misconceptions

| Misconception | Reality to remember |
| --- | --- |
| "Caller timeout means the HTTP request stopped." | Waiter timeouts do not abort network I/O automatically. |
| "`Future.cancel(true)` always closes the socket." | Cancel/interrupt is a request; effectiveness depends on the I/O API. |
| "`CompletableFuture.orTimeout` automatically calls `Call.cancel`." | No general guarantee; wire real cancellation to the transport. |
| "200 response headers mean the connection was released." | The body may still be open or stalled mid-stream. |
| "Pool `leased=0` immediately at cancel is mandatory." | Cleanup can be asynchronous; assert eventual convergence within a bounded grace period. |
| "Request gone from UI means backend didn't commit." | Server may have processed POST before client cancelled. |
| "Retrying with a fresh timeout per attempt keeps the SLA." | One shared deadline must govern the entire operation. |
| "Creating a new client per call avoids leaks." | Kills connection reuse, inflates socket/TLS/DNS cost, and complicates lifecycle. |
| "Closing the shared HttpClient on one request timeout is good." | Disrupts unrelated calls; close on app shutdown only. |
| "`readTimeout` stops slow trickle streams." | Read timeout usually guards I/O silence; overall deadline is needed. |
| "Reactive timeout always stops blocking JDBC/SDK calls." | Cannot magically make arbitrary blocking calls interruptible. |
| "`Schedulers.boundedElastic()` makes everything non-blocking." | Moves blocking work to a bounded thread pool; tasks can still wedge in I/O. |
| "`subscribe()` inside a service auto-cancels with caller." | Detached subscriptions keep running after caller timeout. |
| "`Flux.collectList` is safe for infinite streams." | Pins connections/memory forever; enforce bounds and cancellation. |
| "Letting GC collect `DataBuffer` is enough." | Reference-counted buffers have explicit release contracts. |
| "`OPEN` circuit breaker cancels all in-flight requests." | Usually blocks new calls without rolling back active ones. |
| "HTTP 504 is a Java socket timeout." | 504 is an HTTP response returned by a gateway/server. |
| "One connection equals one HTTP request." | HTTP/2 multiplexes many streams on a single connection. |
| "Cancelled tasks vanish immediately from executor queues." | Check queue cleanup, purging, and worker termination. |
| "A test asserting an exception proves zero leaks." | Verify threads, pools, buffers, sockets, and business state. |

## 36. Production Readiness Checklist

1. **Shared deadline:** Does a deadline start when the logical operation begins without resetting on retries/hops/queues?
2. **Budget check:** Does every new HTTP attempt verify `remaining()` right before sending?
3. **Transport timeouts:** Are pool acquire, DNS (if supported), TCP connect, TLS handshake, response/read, and write capped appropriately?
4. **Right cancel API:** Are JDK `sendAsync`, OkHttp `Call.cancel`, or Reactor subscription cancellation wired per contract rather than timing out waiters alone?
5. **Blocking workers:** Are executors and queues bounded, avoiding infinite thread creation?
6. **Response lifecycle:** Do success, error, and cancel paths all consume/close responses/bodies and return connections?
7. **Streaming:** Are max bytes/duration/items set, `DataBuffer`s released, and `collectList` avoided on infinite streams?
8. **Races:** Are late callbacks prevented from completing results or mutating state past deadline?
9. **Retries:** Are new attempts blocked after expiry, with backoff, jitter, and attempt budgets?
10. **Idempotency:** Do POST/write calls carry idempotency keys, operation IDs, and reconciliation for unknown outcomes?
11. **Distributed deadlines:** Do gateways/downstreams receive trusted budgets, clamp them, and deduct elapsed time properly?
12. **Observability:** Are cancelled requests, terminated calls, cleanup delays, pool leased/pending, active threads, and retry counts measured?
13. **HTTP vs. transport:** Are DNS/TLS/timeout errors recorded without fabricated HTTP status codes?
14. **Testing:** Do tests cover slow servers, queue/pool saturation, truncated bodies, late callbacks, cancellation, and resource recovery?
15. **Shutdown lifecycle:** Do request timeouts leave shared clients open while proper graceful shutdown handles termination?
16. **Security:** Is TLS verification intact, tokens/PII omitted from logs, and user-controlled URLs barred from credentialed clients?

## 37. Summary

**A deadline-expired call is only handled properly when it no longer pins unneeded resources.** Throwing `TimeoutException` or completing a future exceptionally is insufficient: stop retries and new work, abort the HTTP exchange via the proper transport API, close/consume response bodies, release buffers, and verify workers and connections are reclaimed.

With **JDK HttpClient**, pair `HttpRequest.timeout`, `sendAsync`, and future cancellation per JDK semantics while governing body streams. With **OkHttp**, combine `callTimeout` and `Call.cancel()`, always closing `Response` inside callbacks. With **Spring RestClient/RestTemplate and Apache HttpClient 5**, set transport timeouts, bound blocking executors, and manage connection pool/response lifecycles—never treating `Future.get(timeout)` as a real abort. With **Spring WebClient/Reactor Netty**, propagate cancellation across the reactive pipeline, avoid fire-and-forget `subscribe()`, and release `DataBuffer`s in low-level streaming.

In the **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`** module, success means more than **callers failing on time**: it means **pools do not drain, threads do not jam, late callbacks do not corrupt state, retries never breach deadlines, and transactions never duplicate**. Designing deadlines, cancellation, cleanup, idempotency, and observability as one cohesive chain keeps HTTP clients reliable under slow networks, upstream failures, and caller abandonment.
