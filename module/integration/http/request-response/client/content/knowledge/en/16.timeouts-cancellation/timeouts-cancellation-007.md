# Preserving Interrupted State and Stopping Blocking Tasks Cleanly

A synchronous HTTP request is waiting for data from a partner service. The user cancels the action, a job misses its deadline, or the application receives a shutdown signal. The orchestrating thread calls `Future.cancel(true)`, yet the request may still hang on a socket; a method catches `InterruptedException`, logs it, and keeps looping so the task never stops; a client-cancelled payment POST may already have been executed by the server. These three problems are connected, yet **cannot be solved by a single `interrupt()` call**.

This lesson belongs to the **Timeouts and Cancellation** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. The goal is writing reliable Java HTTP clients: preserving cancellation signals, bounding blocking tasks, managing threads and connections, classifying timeouts and network errors, and driving retry decisions via business contracts. Examples use Java 17, JDK `HttpClient`, OkHttp, Spring `RestClient`/`RestTemplate`, Reactor `WebClient`, and `ExecutorService`. Exact APIs/lifecycles may vary across versions; never assume every HTTP transport responds identically to interruption.

## 1. Three Questions You Must Answer When Cancelling an HTTP Task

| Question | Corresponding mechanism | What must **not** be inferred |
| --- | --- | --- |
| Has the Java thread received the stop request? | `Thread.interrupt()`, interrupted flag, `InterruptedException` | Does not guarantee the socket or server stopped |
| How can blocking I/O actually be stopped? | HTTP client cancellation, closing request/stream, timeouts, transport hooks | `Future.cancel(true)` does not automatically unblock all I/O |
| Has the server-side operation been cancelled? | Business cancel API, idempotency keys, status lookup/reconciliation | Client disconnect **does not** mean POST did not commit |

```mermaid
flowchart TD
    U["Deadline / user cancel / shutdown"] --> S["Cancellation signal to caller"]
    S --> I["Interrupt worker<br/>if owning thread/Future"]
    S --> C["Cancel HTTP call / subscription<br/>if API supports it"]
    I --> W["Blocking task checks / catches interruption"]
    C --> N["Transport attempts to stop I/O<br/>and release connection"]
    W --> F["Cleanup in finally<br/>preserve interrupted flag at boundaries"]
    N --> F
    F --> B["Report cancelled/timeout<br/>do not fabricate HTTP status"]
    B --> Q{"Could server have processed it?"}
    Q -->|Yes / unknown| R["Reconcile, check idempotency<br/>before retrying"]
    Q -->|Known not executed| A["Conditional retry<br/>if deadline remains"]
```

**Core principle:** interruption is a **cooperative request to stop**, not a safe thread-kill command. Tasks must exit cleanly, stop accepting new work, release resources, and preserve error semantics for callers.

## 2. How Does Java Interruption Work?

Every `Thread` maintains an **interrupted status flag**. `thread.interrupt()` sets the flag; how the thread reacts depends on its current state and what API it is waiting on:

1. **CPU-bound code:** does not stop automatically; it must poll the flag and exit explicitly.
2. **Interruptible operations** like `Thread.sleep`, `Object.wait`, `Thread.join`, `BlockingQueue.take`, or `Future.get` typically throw `InterruptedException`.
3. When several operations throw `InterruptedException`, **the interrupted flag is usually cleared** as part of throwing. Converting the exception into an unchecked error without restoring the flag hides the stop request from callers.
4. **Blocking network I/O:** interrupt behavior depends on the HTTP client, socket/channel implementation, and JDK version. Some mechanisms try to abort the exchange, some unblock only the waiting thread, and others do not respond promptly.

### 2.1. `isInterrupted()` Differs from `Thread.interrupted()`

```java
Thread current = Thread.currentThread();

boolean stillInterrupted = current.isInterrupted();
// Reads status only; does not clear the flag.

boolean wasInterrupted = Thread.interrupted();
// Reads and CLEARS the current thread's interrupted flag.
```

| API | Which thread's flag is read? | Clears the flag? |
| --- | --- | --- |
| `Thread.currentThread().isInterrupted()` | Current thread | **No** |
| `someThread.isInterrupted()` | Referenced thread | **No** |
| `Thread.interrupted()` (static) | **Current thread**, even if invoked via class name | **Yes** |
| `Thread.currentThread().interrupt()` | Current thread | **Sets** the interrupted flag |

In cancellation polling loops, `Thread.currentThread().isInterrupted()` is generally safer than `Thread.interrupted()`. Calling `Thread.interrupted()` "just to inspect" can accidentally **consume the cancellation signal**. Clear the flag only with explicit justification permitted by your layer's contract.

### 2.2. What Should You Do When Catching `InterruptedException`?

Choose **one** of two paths:

- **Propagate the exception:** declare `throws InterruptedException`, clean up before rethrowing; let the caller decide how to proceed. Re-setting the flag at every intermediate layer is unnecessary when propagating the checked exception itself.
- **Cannot or do not want to propagate checked exceptions:** restore the flag via `Thread.currentThread().interrupt()`, then **exit** the task or throw a cancellation-meaningful exception. This is standard in HTTP adapters, callbacks, or interface implementations lacking `throws InterruptedException`.

Never adopt "restore flag then keep retrying" as a habit. Once told to stop, the right action is normally to **halt work**.

## 3. Wrong and Right Ways to Catch InterruptedException

### 3.1. Wrong: Swallowing the Signal While the Loop Continues

```java
while (true) {
    try {
        Thread.sleep(1_000);
        fetchNextBatch();
    } catch (InterruptedException ex) {
        logger.warn("Sleep interrupted", ex);
        // WRONG: does not exit, does not propagate cancellation up.
    }
}
```

Because `sleep` throws `InterruptedException` and clears the interrupted status, this loop can run forever even after the scheduler/shutdown demands termination. It blocks shutdown, holds threads/connections, and can issue HTTP requests after task cancellation.

### 3.2. Right: Restore the Flag and Exit

```java
while (!Thread.currentThread().isInterrupted()) {
    try {
        Thread.sleep(1_000);
        fetchNextBatch();
    } catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
        break; // Stop sending further requests.
    }
}
```

`fetchNextBatch()` represents an application method. Real tasks must run cleanup in `finally`, including for non-interruption exceptions.

### 3.3. Right: Method Allows Propagating Checked Exception

```java
public void processQueue(
        java.util.concurrent.BlockingQueue<Job> queue)
        throws InterruptedException {
    for (;;) {
        Job job = queue.take();  // Interruptible blocking operation.
        process(job);
    }
}
```

Here `Job` and `process` are business types. When `take()` is interrupted, `InterruptedException` exits the method; the caller owns termination policy. If the caller wraps it into a `RuntimeException` and wants cancellation preserved, the caller must restore the flag first.

### 3.4. Right: Translating Checked Exception into Domain Failure

```java
public final class OperationInterruptedException
        extends RuntimeException {
    public OperationInterruptedException(String message, Throwable cause) {
        super(message, cause);
    }
}

public void awaitSignal(
        java.util.concurrent.CountDownLatch latch) {
    try {
        latch.await();
    } catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
        throw new OperationInterruptedException(
            "Operation interrupted while awaiting signal", ex);
    }
}
```

This code **neither hides** that work was cancelled **nor swallows** the signal. Using a distinct exception type helps callers separate it from HTTP `503` or JSON decode errors.

## 4. Lifecycle Diagram of a Controlled Blocking Task

Tasks need clear boundaries between work intake, I/O waits, and completion/cleanup:

```mermaid
stateDiagram-v2
    [*] --> Queued
    Queued --> Running: Worker picks up task
    Queued --> Cancelled: Cancelled before execution
    Running --> Succeeded: Response received and validated
    Running --> Failed: I/O, HTTP, or schema error
    Running --> CancelRequested: Interrupted / deadline / shutdown
    CancelRequested --> Cleaning: Stop/cancel I/O
    Running --> Cleaning: Exit after error/success
    Cleaning --> Cancelled: Cancellation observed
    Cleaning --> Succeeded: Completed before cancel signal
    Cleaning --> Failed: Error occurred
    Succeeded --> [*]
    Failed --> [*]
    Cancelled --> [*]
```

**Races are normal:** a response can arrive right as a timeout triggers. Never try to force "timeout always wins" or "response always wins" with unsynchronized flags. Use **exactly-once** completion (`Future`, `CompletableFuture`, state machines/atomic transitions) and always clean up, even when results arrive after callers stop waiting.

A POST cancelled locally while already processed by the server should not be reported as "operation definitely failed". The API layer may need an **outcome unknown** state for reconciliation.

## 5. JDK HttpClient Example: Catching and Restoring Interrupted State

`java.net.http.HttpClient.send(...)` is synchronous and can throw `InterruptedException`. Since JDK 11, when a thread is interrupted inside `send`, the implementation may attempt to abort the HTTP exchange; that neither proves the server never received the request nor that all network activity stops instantly.

### 5.1. Synchronous GET Adapter Classifying Interruption

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class JdkOrderHttpGateway {
    private final HttpClient http;

    public JdkOrderHttpGateway(HttpClient http) {
        this.http = http;
    }

    // URI must be built by the app from a trusted base URL.
    public String getOrderJson(URI approvedUri) throws IOException {
        HttpRequest request = HttpRequest.newBuilder(approvedUri)
            .timeout(Duration.ofSeconds(4))
            .header("Accept", "application/json")
            .GET()
            .build();

        try {
            HttpResponse<String> response = http.send(
                request, HttpResponse.BodyHandlers.ofString());

            if (response.statusCode() != 200) {
                throw new IOException(
                    "Unexpected partner HTTP " + response.statusCode());
            }
            String json = response.body();
            if (json == null || json.isBlank()) {
                throw new IOException(
                    "HTTP 200 without required order JSON");
            }
            return json;
        } catch (InterruptedException ex) {
            // send() may have cleared the interrupted flag when throwing.
            Thread.currentThread().interrupt();
            // Method does not declare throws InterruptedException.
            throw new OperationInterruptedException(
                "GET order interrupted", ex);
        }
    }
}
```

`OperationInterruptedException` was defined earlier. This method converts interruption into an unchecked exception while **preserving the interrupted flag**, allowing callers to inspect or propagate it. Never replace this with `catch (Exception)` returning `null` or an unbounded retry loop.

`IOException` here can originate from connect, TLS, timeout, or mapping unwanted HTTP statuses; in systems needing precise classification, throw a dedicated HTTP-status exception rather than overloading `IOException` as in this minimal snippet. **HTTP `503` is not automatically an `InterruptedException`**.

### 5.2. Using the Adapter via a Reusable Client

```java
HttpClient sharedHttp = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(2))
    .build();

JdkOrderHttpGateway gateway = new JdkOrderHttpGateway(sharedHttp);
URI endpoint = URI.create(
    "https://api.partner.example/v1/orders/order-42");

String json = gateway.getOrderJson(endpoint);
// JSON still requires contract parsing and validation.
```

`connectTimeout` and `request.timeout` serve different purposes. Beyond request timeout sits the **whole-business deadline**, covering worker queueing, backoff, retries, and response processing.

**Never** pass arbitrary user-supplied URIs into this method, which risks SSRF or leaking credentials to unintended origins. This snippet uses a fixed URI to focus on interruption; in production, use URI builders with host/scheme validation and encoding.

## 6. `Future.get(timeout)` Bounds Only the Caller's Wait

A common pattern for applying an outer deadline runs a blocking operation on an `ExecutorService` and waits:

```java
Future<String> future = workers.submit(() -> gateway.getOrderJson(uri));

try {
    String json = future.get(2, TimeUnit.SECONDS);
    consume(json);
} catch (TimeoutException ex) {
    future.cancel(true);
    reportTimedOut();
}
```

This is merely a **conceptual sketch**, not complete production code. `Future.get(2, SECONDS)` limits how long the calling thread waits on the `Future`; it **places no network timeout** on sockets. `future.cancel(true)` tries to interrupt a running worker, yet:

- The task may still sit in the **queue** without having started the HTTP call.
- The task may be inside I/O that **does not react promptly to interrupts**.
- `cancel(true)` can mark the `Future` cancelled before worker code actually exits.
- If a late response arrives, the worker must still close the response/stream and must not mutate business state whose ownership expired.
- Never shut down an entire shared executor just because one request timed out.

To prevent worker leaks, combine **both**: cooperative interruption in Java code **and** real HTTP client timeouts/cancellation.

### 6.1. Distinguish Four Numbers

| Parameter | What does it protect? | Example |
| --- | --- | --- |
| `get(timeout)` | Caller thread stops waiting too long for a result | 2 seconds |
| TCP connect timeout | New connections do not wait indefinitely | 1 second |
| Read/response timeout | Do not wait infinitely for response/body per transport | 3 seconds |
| Overall business deadline | Covers queue, HTTP, retries, backoff, and processing | 5 seconds |

Values are illustrative. Under a 5-second overall deadline, you cannot schedule three 4-second attempts plus 2-second backoffs and expect to meet the SLO. Worker/pool queue waits must also fit inside the budget.

### 6.2. A Bounded Executor Protects Better Than Unbounded Queues

`Executors.newFixedThreadPool(8)` caps worker threads yet uses a queue that can grow indefinitely when requests outpace downstream processing. For service integration, prefer `ThreadPoolExecutor` with a bounded queue:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor blockingPool = new ThreadPoolExecutor(
    8, 8, 0, TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(64),
    new ThreadPoolExecutor.AbortPolicy());
```

Values `8` and `64` must be sized from downstream capacity, concurrency, wait budgets, and JVM resources. When full, `AbortPolicy` rejects tasks with `RejectedExecutionException`; callers should convert this into controlled overload feedback, **not** spin-retry submission or dump tasks into another unbounded queue.

`CallerRunsPolicy` forces the request-handling thread itself to run blocking tasks, breaking caller latency/non-blocking invariants. Pick rejection policies by architecture, not just to suppress exceptions.

## 7. Real Cancellation at the HTTP Layer: OkHttp `Call.cancel()`

`OkHttpClient.newCall(request)` returns a `Call` exposing `cancel()`. For an `execute()` task running on a worker, pairing **Call cancellation** with **worker interruption** is far more explicit than `Future.cancel(true)` alone:

```java
import java.io.IOException;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import okhttp3.Call;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;
import okhttp3.ResponseBody;

public final class ControlledOkHttpGet {
    private final OkHttpClient http;
    private final ExecutorService workers; // Shared, app-managed.

    public ControlledOkHttpGet(
            OkHttpClient http, ExecutorService workers) {
        this.http = http;
        this.workers = workers;
    }

    public String getJson(Request request, long waitMillis)
            throws IOException, TimeoutException {
        if (waitMillis <= 0) {
            throw new IllegalArgumentException("waitMillis must be > 0");
        }
        Call call = http.newCall(request);

        Future<String> job = workers.submit(() -> {
            try (Response response = call.execute()) {
                if (!response.isSuccessful()) {
                    throw new IOException(
                        "Partner HTTP " + response.code());
                }
                ResponseBody body = response.body();
                if (body == null) {
                    throw new IOException("Missing response body");
                }
                return body.string(); // Bounded small JSON only.
            }
        });

        try {
            return job.get(waitMillis, TimeUnit.MILLISECONDS);
        } catch (TimeoutException ex) {
            call.cancel();      // Ask OkHttp to abort I/O.
            job.cancel(true);   // Interrupt worker if running.
            throw ex;
        } catch (InterruptedException ex) {
            call.cancel();
            job.cancel(true);
            Thread.currentThread().interrupt();
            throw new OperationInterruptedException(
                "Caller interrupted while awaiting HTTP", ex);
        } catch (ExecutionException ex) {
            Throwable cause = ex.getCause();
            if (cause instanceof IOException io) {
                throw io;
            }
            if (cause instanceof RuntimeException runtime) {
                throw runtime;
            }
            throw new IllegalStateException(
                "Unexpected worker failure", cause);
        }
    }
}
```

### Why Does This Code Control Both Sides of Cancellation?

1. `job.get(...)` limits **how long the caller waits**.
2. `call.cancel()` instructs **OkHttp** to abort the Call/transport.
3. `job.cancel(true)` tells the **worker** to stop waiting/running; if still queued, it may never start.
4. `try (Response response = ...)` guarantees body/stream closure if the worker received a response.
5. If the caller is interrupted, the adapter restores the interrupted flag and exits instead of continuing work.
6. If the worker completes right as timeout fires, `Future` settles the race cleanly without ad-hoc shared variables.

**Limitations:** this code does not guarantee cleanup finishes inside `waitMillis`; the worker may still be unwinding. `call.cancel()` does not prove the server skipped processing. `body.string()` buffers the whole response; large files require bounded streaming. Also, this snippet does not handle status mapping, JSON schemas, or retries.

Configure `OkHttpClient` with `callTimeout`, `connectTimeout`, `readTimeout`, and connection pool limits matching your SLA. **Never create a new `ExecutorService` per request**; the application owner shuts down the shared pool.

### 7.1. When Multiple Callers Share an OkHttpClient

Never call `http.dispatcher().cancelAll()` or `connectionPool().evictAll()` just to cancel a single request. Those act across **many calls or connections**, disrupting unrelated tasks. Cancel only the request's specific `Call`, ensure each `Call` runs `execute`/`enqueue` once, and manage each response independently.

### 7.2. `Call.cancel()` Is Not Business Cancellation

If `POST /payments` reached the server and committed before `cancel()` ran, the server does not roll back. You need a dedicated cancellation API or **idempotency-key lookup**. Cancelling a socket is a transport concern, not a business command.

## 8. Why Can CompletableFuture.cancel(true) Be Misleading?

In Java, `CompletableFuture` implements `cancel(boolean mayInterruptIfRunning)`, yet completing the future as cancelled **does not interrupt the thread running a supplier**. In the standard `CompletableFuture` implementation, `mayInterruptIfRunning` **does not trigger thread interrupts** as people expect from `FutureTask`.

```java
CompletableFuture<String> future = CompletableFuture.supplyAsync(
    () -> blockingHttpCall(), workers);

future.cancel(true);
// Caller sees CancellationException,
// yet blockingHttpCall() may keep running.
```

`blockingHttpCall` is illustrative. Do not rely on this pattern alone to halt network requests. Retain a **real handle to the HTTP Call/subscription** and invoke its cancel method, or use transports with verified timeouts/cancellation.

### 8.1. Bridging OkHttp Callbacks to CompletableFuture with Explicit Cancellation

```java
import java.io.IOException;
import java.util.concurrent.CompletableFuture;
import okhttp3.Call;
import okhttp3.Callback;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;
import okhttp3.ResponseBody;

public CompletableFuture<String> getJsonAsync(
        OkHttpClient http, Request request) {
    Call call = http.newCall(request);
    CompletableFuture<String> result = new CompletableFuture<>();

    result.whenComplete((value, error) -> {
        if (result.isCancelled()) {
            call.cancel();
        }
    });

    call.enqueue(new Callback() {
        @Override
        public void onFailure(Call c, IOException error) {
            result.completeExceptionally(error);
        }

        @Override
        public void onResponse(Call c, Response response) {
            try (Response res = response) {
                if (!res.isSuccessful()) {
                    throw new IOException(
                        "Partner HTTP " + res.code());
                }
                ResponseBody body = res.body();
                if (body == null) {
                    throw new IOException("Missing body");
                }
                result.complete(body.string());
            } catch (IOException | RuntimeException error) {
                result.completeExceptionally(error);
            }
        }
    });
    return result;
}
```

This is an **illustrative method inside a Java class** with appropriate imports and context. The callback drains/closes the response even if the future was cancelled so `Response` never leaks. `complete(...)` returns `false` if the future already completed/cancelled; that race is expected. Never expect OkHttp to call `onFailure` again after `onResponse` started and body reading threw `IOException`.

`CompletableFuture.orTimeout(...)` marks the future timed out without **automatically calling `cancel()`** on an OkHttp `Call`; checking `result.isCancelled()` inside `whenComplete` as above **misses completions via `TimeoutException`**. If deadlines must abort I/O, use `OkHttpClient.callTimeout` and/or a dedicated deadline timer that invokes `Call.cancel()` directly (managing timer lifecycles cleanly).

## 9. Spring RestClient and RestTemplate: Blocking Does Not Mean Interruptible

Spring's `RestClient`/`RestTemplate` delegate to a `ClientHttpRequestFactory`, backed by JDK, Apache HttpClient, or another transport. Whether interrupting the thread stops the network call **depends on the request factory and version**, not a uniform Spring guarantee:

- `Thread.interrupt()` may unblock waiting methods on some transports, yet never assume the socket closed.
- `RestClientException` / `ResourceAccessException` wrap I/O errors; do not treat all of them as interruptions.
- `connectTimeout`, `readTimeout`, connection request timeouts, and pool limits must be set on the underlying transport.
- If a blocking request must truly abort before read timeout expires, check whether your adapter exposes a **per-request abort/cancel handle**; many convenience APIs do not expose a handle like OkHttp `Call`.

### 9.1. Appropriate Boundary Diagram

```mermaid
flowchart LR
    S["Service / scheduler"] --> D["Deadline controller"]
    D --> E["Bounded executor"]
    E --> R["RestClient / RestTemplate"]
    R --> F["ClientHttpRequestFactory"]
    F --> N["Socket + connection pool"]
    D -. "Future.cancel(true)<br/>best effort" .-> E
    D -. "Transport timeout/cancel<br/>if supported by API" .-> F
```

If the request factory lacks explicit abort support, do not "treat `Future.cancel(true)` as a network timeout". Configure finite transport timeouts so workers eventually exit. When SLAs require earlier, reliable cancellation, choose an HTTP client with explicit cancellation handles or an async design.

### 9.2. Spring RestClient Example with Transport Timeouts

```java
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

SimpleClientHttpRequestFactory factory =
    new SimpleClientHttpRequestFactory();
factory.setConnectTimeout(2_000);
factory.setReadTimeout(5_000);

RestClient client = RestClient.builder()
    .requestFactory(factory)
    .baseUrl("https://api.partner.example")
    .build();

OrderDto order = client.get()
    .uri("/v1/orders/{id}", "order-42")
    .retrieve()
    .body(OrderDto.class);
```

`OrderDto` is an application-defined DTO. This snippet illustrates only connect/read timeouts without configuring an **overall deadline**, pooling, or retries. Under heavy load, `SimpleClientHttpRequestFactory` lacks pooling/HTTP2/PATCH features offered by a configured Apache HC5 transport. Test your **real request factory** before assuming interruption cuts off I/O at a deterministic time.

## 10. WebClient: Subscription Cancellation and Blocking Boundaries

Reactive `WebClient` uses **subscription cancellation**. When callers cancel a pipeline, the connector can cancel the corresponding I/O; this differs from setting the interrupted flag on a thread blocked in `Future.get`:

```java
Mono<OrderDto> operation = webClient.get()
    .uri("/v1/orders/{id}", "order-42")
    .retrieve()
    .bodyToMono(OrderDto.class)
    .timeout(Duration.ofSeconds(3));
```

`webClient`, `OrderDto`, and `Duration` come from configured Java context. Reactor's `timeout(...)` signals timeout error and cancels the upstream subscription at the deadline. The connector **may** attempt to stop the network operation, yet the server may still finish processing received requests, and cleanup completes asynchronously.

Never call `block()` on a Netty event-loop thread. If you must call `block(Duration)` at an imperative boundary:

- It is a **blocking wait**; understand both `block`'s timeout and connector timeouts.
- Catch interruption properly if surfaced; never swallow interrupted status.
- Never turn all timeouts/cancellations into `Mono.empty()`, making an HTTP outage look like missing data.
- Never use `block` inside high-concurrency loops thinking you are still using a non-blocking client.

### 10.1. When to Move to Async Instead of Forcing Interrupts on Blocking Code

With thousands of concurrent requests, fast cancellation requirements, and few worker threads, a reactive or event-driven async I/O API fits well. Yet reactive **does not automatically solve** retries/idempotency, API server backpressure, pool limits, or closing streams on cancellation.

For services already built on synchronous workers, explicit timeouts + bounded executors + cancellation handles remain solid, provided you load-test and verify state races.

## 11. CPU or Queue Tasks: Cooperatively Stop

Not every "blocking" task is HTTP I/O. Adapters also run large JSON parses, compression, checksums, semaphore waits, retry backoff delays, or queue polling. Several parts must actively check the flag:

```java
public byte[] transformLargePayload(byte[] input) {
    byte[] output = new byte[input.length];
    for (int i = 0; i < input.length; i++) {
        if ((i & 0xFFF) == 0
                && Thread.currentThread().isInterrupted()) {
            throw new java.util.concurrent.CancellationException(
                "Payload transformation cancelled");
        }
        output[i] = transformByte(input[i]);
    }
    return output;
}
```

`transformByte` is an application function, not in the JDK. Periodic polling avoids per-byte overhead while tuning responsiveness to desired cancellation latency.

### 11.1. Interruptible Backoff

```java
for (int attempt = 1; attempt <= 3; attempt++) {
    try {
        sendSafeGet();
        break;
    } catch (TransientNetworkException ex) {
        if (attempt == 3) {
            throw ex;
        }
        try {
            Thread.sleep(200L * attempt);
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            throw new OperationInterruptedException(
                "Interrupted during retry backoff", interrupted);
        }
    }
}
```

`sendSafeGet` and `TransientNetworkException` are application-defined. Real retry loops must also enforce deadlines, jitter, `Retry-After`, and cross-layer attempt caps. When backoff is interrupted, **stop retrying immediately**; never proceed to the next attempt.

### 11.2. Cancelling While Waiting for a Semaphore or Connection

`Semaphore.acquire()`, `BlockingQueue.take()`, and many `Lock`/`Condition` waits are interruptible. If a caller cancels while waiting for a concurrency permit, release the permit **only if acquired**, avoiding over-releasing:

```java
Semaphore permits = new Semaphore(8);
boolean acquired = false;
try {
    permits.acquire(); // Can throw InterruptedException.
    acquired = true;
    performBlockingHttpRequest();
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    throw new OperationInterruptedException(
        "Cancelled while awaiting permit", ex);
} finally {
    if (acquired) {
        permits.release();
    }
}
```

This snippet illustrates a block inside a method. Manage `Semaphore` per adapter/downstream rather than creating one per request. `performBlockingHttpRequest` still needs its own HTTP cancellation/timeouts. Holding permits while response bodies remain unclosed starves service concurrency.

## 12. Classifying InterruptedException, InterruptedIOException, and Timeouts

You cannot conclude a user cancelled merely because an exception name contains "Interrupted":

| Type/observation | Possible source | Safe interpretation |
| --- | --- | --- |
| `InterruptedException` | `sleep`, `wait`, `Future.get`, `HttpClient.send` | Interrupt signal occurred during wait; restore flag if converting to unchecked |
| `CancellationException` | `Future.get` on cancelled task, `CompletableFuture` cancel, cooperative code | Java task marked cancelled; I/O/side effects may still be running |
| `TimeoutException` | `Future.get(timeout)` | Caller wait expired; **does not confirm worker stopped** |
| `SocketTimeoutException` | Socket/transport read timeout | Subclass of `InterruptedIOException`, yet **does not prove `Thread.interrupt()` happened** |
| `InterruptedIOException` | Some interrupted or timed-out I/O paths | Inspect subtype/cause and transport; do not restore interrupt flag without proof the thread was interrupted |
| `IOException: Connection reset` | Peer/proxy closed socket | May be stale reuse or server crash; does not prove request went unprocessed |
| `WebClientRequestException` | WebClient request/transport failure | Do not fabricate HTTP status when no response arrived |
| `HttpStatusCodeException` | Spring blocking client HTTP error status | This is an **HTTP response**, not an interruption |
| HTTP `408`/`429`/`503` | Server actually sent status | Classify status/headers; never treat as `Thread.interrupt` |

**Subtle trap:** `java.net.SocketTimeoutException` extends `java.io.InterruptedIOException`. Therefore, code like this is broken:

```java
catch (InterruptedIOException ex) {
    Thread.currentThread().interrupt();
    throw new OperationInterruptedException("User cancelled", ex);
}
```

On a socket read timeout, this code **sets the interrupted flag even though nobody requested cancellation**, causing subsequent operations to fail unexpectedly. Handle `SocketTimeoutException` separately and restore the interrupt flag only when supported by real interrupt semantics—never merely from a superclass name.

## 13. Cancellation Does Not Guarantee Server Rollback

```mermaid
sequenceDiagram
    participant U as User / Scheduler
    participant C as Java client
    participant S as Payment server
    U->>C: Send POST /payments key=K
    C->>S: POST body and Idempotency-Key K
    S->>S: Commit payment
    U->>C: Cancel due to long wait
    C--xS: Client cancels / closes socket
    Note over C: No complete response
    Note over S: Payment may already be committed
    C->>S: Reconcile by K if API supports it
    S-->>C: Actual transaction status
```

Client cancellation operates **on the request/network stream**, not as an undo command for a committed server transaction. Never generate a new POST with a different key simply because the caller saw a timeout or cancellation.

### 13.1. Retry Matrix on Cancellation or Timeout

| Scenario | Retry? | Conditions |
| --- | --- | --- |
| Idempotent GET receives transient reset | Possibly | Bounded backoff, remaining deadline, and quota |
| GET actively cancelled by user | Usually **no** | Honor cancellation; avoid issuing new requests |
| Order-creation POST times out after send | Not by default | Server-enforced idempotency key or reconciliation required |
| PUT with same payload and `If-Match` | Possibly per contract | Never drop preconditions upon receiving `412` |
| PATCH incrementing count / appending | Not by default | Deduplication or idempotent operation required |
| Upload from single-read stream | No if body non-replayable | Reconstruct identical bytes before every attempt |
| TLS certificate/hostname error | Never blindly retry | Fix trust/config; never disable TLS verification |
| HTTP `429` with `Retry-After` | Possibly when allowed | Parse header and honor deadline/rate limit |

**A retry controller must know both "was the task cancelled?" and "is it safe to resend?"**. If the interrupted flag is set, never issue another attempt just to "use up remaining retries".

## 14. Controlled ExecutorService Shutdown

`shutdown()` stops accepting new tasks while letting submitted tasks continue per executor policy. `shutdownNow()` attempts to interrupt workers and returns unstarted tasks, **without guaranteeing all active tasks stop immediately**.

Example method for an application resource manager:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.TimeUnit;

public static void stopExecutorGracefully(ExecutorService executor) {
    executor.shutdown();
    try {
        if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
            executor.shutdownNow();
            if (!executor.awaitTermination(2, TimeUnit.SECONDS)) {
                reportWorkersStillRunning();
            }
        }
    } catch (InterruptedException ex) {
        executor.shutdownNow();
        Thread.currentThread().interrupt();
    }
}
```

`reportWorkersStillRunning()` is a controlled application logging/alerting helper. This snippet:

1. Stops accepting new tasks.
2. Gives active tasks a sensible drain window.
3. Attempts to interrupt any still-running tasks.
4. If the **shutdown thread itself** is interrupted, avoids swallowing the signal: invokes `shutdownNow()` and restores the flag.

**Never** shut down a shared executor you do not own. During application shutdown, sequence steps properly: stop ingress/schedulers, drain in-flight work, cancel/close HTTP calls, and close connection pools and executors by ownership. Do not close pools while workers still need to read/write responses unless policy forces fail-fast.

### 14.1. Should You Clear the Interrupted Flag Before Returning a Thread to a Pool?

Never write `Thread.interrupted()` in a `finally` block just to "clean up for the next task". That silently **erases cancellation requests**. Leave lifecycle management to the executor/worker coordinator, follow framework contracts, and retire workers per lifecycle. If any API *intentionally* consumes interruption and keeps going, document the reason explicitly and ensure it does not break shutdown policies.

## 15. Testing Interruption and Cleanup with JUnit 5

A good test verifies **the signal arrived**, **the flag is restored at exception translation**, and **resources are cleaned up**, rather than merely asserting any exception.

### 15.1. Testing Worker Interrupted Flag

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

class InterruptedTaskTest {
    @Test
    void restoresFlagAndExecutesFinallyWhenInterrupted()
            throws Exception {
        ExecutorService worker = Executors.newSingleThreadExecutor();
        CountDownLatch entered = new CountDownLatch(1);
        CountDownLatch cleaned = new CountDownLatch(1);
        CountDownLatch neverReleased = new CountDownLatch(1);
        CompletableFuture<Boolean> flagObserved =
            new CompletableFuture<>();

        try {
            Future<?> task = worker.submit(() -> {
                try {
                    entered.countDown();
                    neverReleased.await();
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                    flagObserved.complete(
                        Thread.currentThread().isInterrupted());
                } finally {
                    cleaned.countDown();
                }
            });

            assertTrue(entered.await(2, TimeUnit.SECONDS));
            assertTrue(task.cancel(true));
            assertTrue(flagObserved.get(2, TimeUnit.SECONDS));
            assertTrue(cleaned.await(2, TimeUnit.SECONDS));
        } finally {
            worker.shutdownNow();
        }
    }
}
```

The test uses `CompletableFuture<Boolean>` **purely to observe the worker's flag**. Because the task's `Future` was cancelled, calling `task.get()` cannot retrieve a boolean result from it. `CountDownLatch cleaned` confirms `finally` ran; finite timeouts keep the test from hanging on bugs.

### 15.2. Testing Cancellation While a Task Is Still Queued

Another test with a single-worker executor:

1. First worker waits on a `CountDownLatch` to occupy the slot.
2. Submit second task (responsible for sending an HTTP request).
3. Call `Future.cancel(true)` on the second task **before the slot opens**.
4. Release the first worker's latch; let the executor drain.
5. Assert the second task **sent zero HTTP requests** and triggered no application side effects.

This avoids conflating cancellation of an **unstarted** task with trying to abort I/O of a task **already running**. Never assert things `Future.cancel` cannot guarantee, like "server definitely never received the request" once execution passed the send point.

### 15.3. Testing Real HTTP with MockWebServer or a Fault-Injecting Proxy

To test cancelling a real network call, use MockWebServer/WireMock or a socket-controlling HTTP proxy:

- Enqueue an intentionally slow or unresponsive response **alongside** a finite HTTP call timeout.
- Run GET on a bounded worker pool, then trigger caller timeout/cancellation.
- Assert the caller exits within the permitted deadline, the HTTP `Call` receives cancellation or transport fails cleanly, and no responses/workers leak.
- Execute a fresh GET afterward to verify the HTTP client/pool remains healthy.
- Test resetting the connection **after the server receives a POST**; verify no auto-retry occurs without an idempotency key.
- Test timeouts across stages: executor queue wait, connection pool wait, connect/TLS, waiting for headers, reading body.

**Do not merely mock `Future.get` to throw `TimeoutException`** and conclude the socket closed: mocks verify only catch blocks, not transport I/O. Likewise, loopback HTTP stubs do not automatically cover every production proxy/TLS/packet-loss scenario.

### 15.4. Required Test Matrix

| Scenario | Expectation |
| --- | --- |
| `sleep` interrupted | Catch `InterruptedException`, restore flag if converting to unchecked, exit |
| `BlockingQueue.take` interrupted | Hold no item/permit improperly; stop worker |
| `Future.get(timeout)` times out | Caller exits; to stop I/O, cancel the Call separately |
| `Future.cancel(true)` on queued task | Task does not run when cancelled before starting |
| `Future.cancel(true)` on active I/O task | Do not assume immediate socket close; pair with timeouts/cancel handles |
| `CompletableFuture.cancel(true)` | Future cancelled while blocking supplier may still run |
| `InterruptedException` converted to `RuntimeException` | `isInterrupted()` remains true on catching/translating thread |
| `SocketTimeoutException` | Not misclassified as user cancellation or setting wrong flags |
| `OkHttp Call.cancel()` | Cancels only that Call; sibling Calls remain unaffected |
| JDK `HttpClient.send` interrupted | Caller preserves signal and avoids blind retries |
| POST times out after server commit | Do not report "definitely not created"; reconcile by key |
| Response arrives concurrently with cancel | Single completion, response closed |
| Callback after future already cancelled | Does not overwrite state/persist stale data; cleanup runs |
| Shutdown during active HTTP calls | Rejects new work, drains then cancels per ownership |
| Executor queue full | Rejects/throttles without unbounded accumulation |
| Real HTTP `503` | Distinguished from no-response `IOException` |

## 16. Observability, Error Classification, and Security

A normalized log entry for cancellation:

```text
partner=partner-orders
method=GET
route=/v1/orders/{id}
outcome=cancelled
cancel_reason=caller_interrupted
deadline_remaining_ms=0
http_status=absent
worker_cancel_requested=true
transport_cancel_requested=true
trace_id=<trace-id>
```

Record fields only when **actually observed or signaled**; never emit `transport_cancel_completed=true` merely because `cancel()` was invoked. If HTTP `503` arrived before cancellation, keep the real status. For `SocketTimeoutException` with no interrupt signal, use `outcome=timeout` instead of `caller_interrupted`.

### 16.1. Three Distinct Outcome Classes

| Outcome | Technical meaning | Caution |
| --- | --- | --- |
| `completed` | Client received/read response per contract | DTO validation still required |
| `timed_out` | Wait deadline exceeded | Worker may still be running; server may have processed |
| `cancelled` | Caller/task sent stop signal | Does not prove rollback or finished transport cleanup |
| `failed_http` | Received `4xx`/`5xx` HTTP response | Preserve status/headers; do not label I/O timeout |
| `failed_transport` | DNS, connect, TLS, reset, I/O error | Never fabricate HTTP status |
| `unknown_remote_outcome` | Side-effecting request sent, no decisive response | Reconcile before retrying |

Never log `Authorization`, cookies, client secrets, payment payloads, request URLs with sensitive tokens/queries, or raw response bodies while investigating cancellations. Use route templates, trace IDs, and safe stage metadata. Interrupting a worker serving multiple tenants must never leak another request's state via static/shared fields.

## 17. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| `catch (InterruptedException) { }` | Swallows shutdown signal | Propagate exception or restore flag and exit |
| Polling `Thread.interrupted()` in loops | Reads **and clears** the flag | Use `isInterrupted()` |
| Restoring flag yet continuing HTTP retries | Breaks cancellation semantics, issues new requests | Exit/propagate after restoring |
| Treating `Future.cancel(true)` as socket closed | Workers remain blocked | Set HTTP timeouts and dedicated cancel handles |
| Using `CompletableFuture.cancel(true)` to interrupt supplier | Supplier may keep running | Attach explicit HTTP cancellation |
| Replacing connect/read timeouts with `Future.get(timeout)` | Caller leaves while I/O continues | Combine layered timeouts |
| Treating every `InterruptedIOException` as user cancel | Misclassifies `SocketTimeoutException` | Inspect subtype/cause and real interrupt status |
| Creating a new thread/executor per HTTP request | Thread leaks, unbounded load | Shared bounded executor with lifecycle |
| Calling `release()` when permit was not acquired | Concurrency exceeds limit | Release only if acquire succeeded |
| Callbacks or late responses skipping body close | Connection leaks and memory growth | `try-with-resources`, caller-independent cleanup |
| Treating `shutdownNow()` as "kill thread" | Many tasks keep running | Cooperative stop, network timeouts, drain |
| Retrying GET after user left the screen | Generates useless traffic | Honor cancellation and deadlines |
| Retrying POST after timeout/cancellation | Risks duplicate transactions | Idempotency keys / reconciliation |
| Turning all errors into `null`/`Mono.empty()` | Masks network failures as empty data | Typed outcomes and error classification |
| Logging raw tokens/bodies upon interruption | Sensitive data exposure | Log safe metadata only |

## 18. Practice Scenarios

**Scenario 1.** A Java task calls `Thread.sleep` for backoff. The scheduler calls `cancel(true)`; the catch block logs and keeps retrying GET. What is wrong?

**Answer:** `InterruptedException` was caught and the stop signal swallowed; post-catch, the task sends further requests. Restore the flag if converting to unchecked, or propagate `InterruptedException`, and exit the retry loop immediately.

**Scenario 2.** `Future.get(500, MILLISECONDS)` throws `TimeoutException`, yet worker CPU/network stays high. Is that a `Future.get` bug?

**Answer:** No. `get` bounds only caller wait time. You need `cancel(true)` plus real HTTP cancellation/timeouts; measure how quickly workers exit I/O and clean up.

**Scenario 3.** `CompletableFuture.supplyAsync(...)` runs a blocking request. The caller invokes `cancel(true)` and observes `isCancelled() == true`. Did the request definitely stop?

**Answer:** No. `CompletableFuture` can finish cancelled while the supplier continues executing. Retain a handle to the Call/subscription or configure finite transport timeouts.

**Scenario 4.** Catching `SocketTimeoutException`, code calls `Thread.currentThread().interrupt()` because the exception subclasses `InterruptedIOException`. What is wrong?

**Answer:** Socket timeouts do not prove the thread was interrupted. Setting the flag fabricates a false signal that can break subsequent tasks or trigger unwanted job shutdowns.

**Scenario 5.** A service calls `POST /payments`, the server commits, and the response is lost. The caller misses its deadline, cancels the Future, and retries with a new idempotency key. What is the risk?

**Answer:** Duplicate payment. Server state is unknown after timeout/cancel; look up/reconcile or retry with **the exact same key** only if server contracts allow.

**Scenario 6.** During app shutdown, `shutdownNow()` is called yet two threads remain reading sockets. Is the JVM ignoring interrupts?

**Answer:** Not necessarily. Many blocking I/O paths depend on transport behavior and do not unblock immediately on interrupt. Set finite network timeouts, invoke cancel handles on active calls, and verify cleanup; `shutdownNow` is best effort.

**Scenario 7.** A worker is interrupted while waiting in `Semaphore.acquire()`; `finally` unconditionally calls `permits.release()`. What happens?

**Answer:** Because the permit was never acquired, an extra release pushes actual concurrency above the limit. Track an `acquired` boolean and release only when the permit was truly obtained.

## 19. Pre-Production Checklist

### Threads and Cancellation

- [ ] Every `InterruptedException` has a clear path: propagate or restore the flag and **stop**.
- [ ] Never call `Thread.interrupted()` merely to inspect status.
- [ ] Understand `Future.get(timeout)` as a waiter timeout, not guaranteed network I/O termination.
- [ ] When HTTP cancellation is required, provide transport cancel/abort APIs or finite timeouts rather than worker interruption alone.
- [ ] Do not treat `CompletableFuture.cancel(true)` as guaranteed supplier interruption.
- [ ] Shared executors have bounded threads/queues, rejection policies, and owner-controlled shutdown.
- [ ] Response bodies, streams, semaphore permits, and subscriptions clean up on every branch, including timeouts and late responses.

### HTTP, Business Logic, and Testing

- [ ] Timeouts are separated: queue/acquire, connect, response/read, overall deadline, and retry backoff.
- [ ] Never retry when interrupted/cancelled; other retries require proper idempotency semantics and remaining deadline.
- [ ] Side-effecting POST/PATCH operations have idempotency keys/reconciliation for lost responses.
- [ ] Distinguish `InterruptedException`, `CancellationException`, `SocketTimeoutException`, HTTP statuses, and transport errors.
- [ ] Test real thread interruption using latches; assert flag restoration and `finally` execution.
- [ ] Test cancelling queued tasks and active I/O tasks; never claim sockets closed merely because a Future cancelled.
- [ ] Include HTTP stubs/fault injection for slow responses, mid-body resets, shutdown, and concurrent cancel/complete races.
- [ ] Metrics/logs reflect only observable facts without tokens, cookies, sensitive URLs, or raw payloads.

**Takeaway:** `Thread.interrupt()` is a **cooperative signal**, `InterruptedException` usually **clears the flag** when thrown, and `Future.cancel(true)` is merely an **attempt** to stop a task. When not propagating the checked exception, **restore the interrupted status and exit**; when stopping blocking HTTP calls, pair **transport cancellation, finite timeouts, cleanup, and bounded executors**. Stopping a client request **never guarantees** the server skipped business processing, so post-timeout/post-cancel retries must rely on idempotency and reconciliation.
