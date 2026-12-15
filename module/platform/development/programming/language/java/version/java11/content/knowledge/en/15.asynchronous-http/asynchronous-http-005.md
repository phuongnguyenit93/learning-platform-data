# Java 11+ — Asynchronous HTTP: Offloading Long CPU Work from I/O Threads

## 1. Why Offload CPU-Bound Work from HTTP Reception?

With `java.net.http.HttpClient`, `sendAsync` sends an HTTP request and returns a `CompletableFuture<HttpResponse<T>>` without forcing the calling thread to wait until the response completes. This enables handling many concurrent requests without dedicating a blocking `send` call on each application thread.

However, **receiving a response does not mean business processing is done**. Once the body arrives, the application often still has to deserialize structures, validate data, perform calculations, transform images, aggregate statistics, or run heavy algorithms. Those tasks can consume far more CPU time than receiving I/O.

Placing long computations inside continuation callbacks without a clear executor policy risks keeping the thread completing HTTP tasks busy, increasing latency for other responses and reducing concurrent throughput. In Java 11, the common approach is:

1. Initiate and send requests using `HttpClient.sendAsync(...)`.
2. Offload **time-consuming CPU-bound steps** to a separate `Executor` via `thenApplyAsync(function, cpuExecutor)` or an appropriate async variant.
3. Handle success/failure within the `CompletableFuture` chain, avoiding `join()` or `get()` on I/O coordination threads.
4. Bound the number of concurrent CPU tasks, queue size, processing time, and input size to avoid creating a new bottleneck.

These APIs have existed since Java 11 or earlier and **remain appropriate in modern Java**. You do not need to build a manual "event loop" just to isolate CPU work from asynchronous HTTP results.

## 2. Understanding the Processing Flow Properly

Consider the logical chain:

```text
API calling thread / application thread
         |
         | client.sendAsync(request, handler)
         v
CompletableFuture<HttpResponse<String>>
         |
         | HTTP operations / response reception / BodyHandler
         | coordinated by HttpClient
         v
When the response future completes
         |
         | thenApplyAsync(response -> compute(response), cpuExecutor)
         | only schedules CPU work onto cpuExecutor
         v
Dedicated CPU thread group (bounded worker count)
         |
         | parse / validate / transform / compute
         v
CompletableFuture<Result>
         |
         v
Business result or exceptional completion
```

`HttpClient` is responsible for I/O and completing the future; `cpuExecutor` is responsible for the long computation. **Do not rely on internal `HttpClient` thread names**: execution threads vary by implementation and configuration. What you control is that heavy computation **is scheduled on the executor explicitly supplied by the application**.

Small steps such as reading `statusCode()`, checking a flag, or mapping a reference can execute quickly. However, a callback processing millions of elements, parsing huge payloads, compressing, or hashing large data should not run unbounded on the I/O completion path.

## 3. How `thenApply` Differs from `thenApplyAsync`

`CompletableFuture` and `CompletionStage` provide variants to handle a result once the previous stage completes:

| Method | Where the callback may run | When to use |
| --- | --- | --- |
| `thenApply(fn)` | May run on the **thread completing the prior stage** or a thread invoking a completion-related method; if already complete, may run immediately on the thread registering the callback. | **Very short** transformations with no waiting and low CPU usage. |
| `thenApplyAsync(fn)` | Uses `CompletableFuture`'s **default async executor** (typically `ForkJoinPool.commonPool()` with JDK fallback rules). | Work needing async execution while **intentionally** sharing common resources. |
| **`thenApplyAsync(fn, cpuExecutor)`** | The executor **explicitly specified** in the argument. | CPU-intensive computations needing a separate thread pool, bounded parallelism, and load monitoring. |
| `thenAcceptAsync(action, executor)` | Specified executor; no return value produced by the action. | Terminal side-effect tasks that should run separately. |
| `thenComposeAsync(fn, executor)` | Runs the child-stage factory on the executor; result **flattens** nested stages. | When the handler creates a new `CompletionStage<U>` instead of returning `U` directly. |

### Easily Confused Example

```java
// Assume client, request, and cpuExecutor are already initialized.
// Anti-pattern: very long computation may run directly on the HTTP-completing thread.
CompletableFuture<Result> risky = client
        .sendAsync(request, HttpResponse.BodyHandlers.ofString())
        .thenApply(response -> expensiveCpuComputation(response));

// Appropriate when CPU work must be isolated:
CompletableFuture<Result> isolated = client
        .sendAsync(request, HttpResponse.BodyHandlers.ofString())
        .thenApplyAsync(response -> expensiveCpuComputation(response), cpuExecutor);
```

The snippet above **illustrates structure**, not a standalone program because `Result`, `expensiveCpuComputation`, and the variables are undefined. Section 6 contains a complete runnable program.

**Core point:** `sendAsync` does not turn all chained `thenApply` calls into CPU operations running on a separate thread pool. A `thenApply` without the `Async` suffix **carries no guarantee** that the callback is isolated from the HTTP completion thread.

Conversely, `thenApplyAsync(fn)` without an executor argument also **does not mean** it runs on an application-managed "dedicated CPU pool". If multiple subsystems share the default/common pool, resource contention and unpredictable latency can occur. For significant CPU workloads, pass an explicit executor for control.

## 4. `HttpClient.Builder.executor` Does Not Replace the Application's CPU Executor

Java 11 allows creating a client as:

```java
HttpClient client = HttpClient.newBuilder()
        .executor(httpExecutor)
        .build();
```

This is **`HttpClient`'s executor**, serving asynchronous and dependent tasks per the client contract. It is not a recommendation to submit long CPU-bound business tasks to the same pool.

A more controllable option:

```java
HttpClient client = HttpClient.newBuilder()
        // Can let the client use its own default executor.
        .build();

CompletableFuture<Result> future = client.sendAsync(request, handler)
        .thenApplyAsync(response -> compute(response), cpuExecutor);
```

In these two snippets, `httpExecutor`, `request`, `handler`, `cpuExecutor`, `Result`, and `compute` are pieces that must be defined when integrated into an application. If an application customizes `HttpClient.Builder.executor`, recognize that policy is for HTTP client operations; **do not share it with a computation pool** when isolation is desired.

Inside the JDK, the client may use different threads across operational phases; do not inspect `Thread.currentThread().getName()` in a non-async callback to infer permanent runtime architecture. What is guaranteed in the example is that the `thenApplyAsync(..., cpuPool)` callback is executed by the separate executor provided.

## 5. Designing a Bounded CPU Pool

Do not default to `new Thread(...)` per response or a `newFixedThreadPool` with an unbounded queue policy. Under sustained load, an unbounded queue can grow memory and wait times without limit. A basic Java 11 control setup:

```java
// Requires importing java.util.concurrent.* and java.util.concurrent.atomic.AtomicInteger.
AtomicInteger nextId = new AtomicInteger();
ThreadFactory factory = task ->
        new Thread(task, "cpu-worker-" + nextId.incrementAndGet());

ThreadPoolExecutor cpuPool = new ThreadPoolExecutor(
        2, 2, 0L, TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(8),
        factory,
        new ThreadPoolExecutor.AbortPolicy());
```

Key details:

- `corePoolSize = maximumPoolSize = 2` caps simultaneous CPU tasks running in the demo pool at two.
- `ArrayBlockingQueue<>(8)` caps **queued** waiting tasks at eight, excluding the two running tasks.
- `AbortPolicy` rejects new tasks when capacity is exhausted, instead of silently occupying CPU on the I/O completion thread.
- Worker count and queue length **are illustrative**, not a universal formula for every service. Measure actual CPU capacity, core count, container limits, per-request cost, and SLAs.
- If the workload is actually **blocking I/O** (e.g., synchronous DB calls), do not share a compute-focused CPU pool. Blocking waits differ fundamentally from CPU-bound work; design dedicated pools, clients, or async APIs accordingly.

### Choosing a Rejection Policy Carefully

- `AbortPolicy`: signals overload via `RejectedExecutionException`/exceptional completion at scheduling time, making capacity shortage visible so the application can shed load.
- `CallerRunsPolicy`: **can execute CPU work directly on the thread calling `execute`**, such as the HTTP completion thread. This breaks the goal of "keeping CPU off the I/O path" under overload; use it only if you intentionally want that backpressure behavior and understand the consequences.
- Unbounded queue: avoids early rejection, but easily leads to growing latency and OOM risk when response arrival rates outpace CPU processing rates.

Do not simply multiply threads by dozens of times the core count to "compute CPU faster". For pure CPU-bound work, more threads usually increase contention and context switching; benchmark, bound admitted work, and measure queue latency.

## 6. Complete, Standalone Java 11 Program

The example uses `com.sun.net.httpserver.HttpServer` on **loopback** (JDK module `jdk.httpserver`) to provide two endpoints:

- `/ok` returns HTTP 200 with body `n=1000`.
- `/error` returns HTTP 503 with body `unavailable`.

The client calls `sendAsync`, then offloads parsing the body and computing the sum of squares from 1 to `n` to a **`ThreadPoolExecutor` whose threads are named `cpu-worker-*`**. The example intentionally uses `n = 1000` to run quickly and yield deterministic stdout; for longer CPU computations, the offloading structure remains the same.

Save as **`CpuOffloadHttpDemo.java`**:

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public final class CpuOffloadHttpDemo {
    static final class Result {
        final long sum;
        final String workerThread;
        Result(long sum, String workerThread) {
            this.sum = sum;
            this.workerThread = workerThread;
        }
    }

    private static void reply(HttpExchange exchange, int status, String body)
            throws IOException {
        byte[] bytes = body.getBytes(StandardCharsets.UTF_8);
        exchange.getResponseHeaders().set("Content-Type", "text/plain; charset=UTF-8");
        exchange.sendResponseHeaders(status, bytes.length);
        try (OutputStream output = exchange.getResponseBody()) {
            output.write(bytes);
        }
    }

    private static Result compute(HttpResponse<String> response) {
        if (response.statusCode() != 200) {
            throw new IllegalStateException("HTTP " + response.statusCode());
        }
        String text = response.body();
        if (!text.matches("n=[0-9]+")) {
            throw new IllegalArgumentException("Invalid body: " + text);
        }
        int limit = Integer.parseInt(text.substring(2));
        if (limit > 100_000) {
            throw new IllegalArgumentException("Too much work");
        }
        long sum = 0L;
        for (int i = 1; i <= limit; i++) {
            sum += (long) i * i;
        }
        return new Result(sum, Thread.currentThread().getName());
    }

    public static void main(String[] args) throws Exception {
        HttpServer server = HttpServer.create(
                new InetSocketAddress(InetAddress.getByName("127.0.0.1"), 0), 0);
        server.createContext("/ok", exchange -> reply(exchange, 200, "n=1000"));
        server.createContext("/error", exchange -> reply(exchange, 503, "unavailable"));

        AtomicInteger nextId = new AtomicInteger();
        ThreadFactory cpuThreads =
                runnable -> new Thread(runnable, "cpu-worker-" + nextId.incrementAndGet());
        ThreadPoolExecutor cpuPool = new ThreadPoolExecutor(
                2, 2, 0L, TimeUnit.MILLISECONDS,
                new ArrayBlockingQueue<>(8),
                cpuThreads, new ThreadPoolExecutor.AbortPolicy());

        server.start();
        try {
            URI base = URI.create("http://127.0.0.1:" + server.getAddress().getPort());
            HttpClient client = HttpClient.newBuilder()
                    .connectTimeout(Duration.ofSeconds(2)).build();

            HttpRequest successRequest = HttpRequest.newBuilder(base.resolve("/ok"))
                    .timeout(Duration.ofSeconds(5)).GET().build();
            CompletableFuture<Result> processed =
                    client.sendAsync(successRequest,
                                    HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8))
                            .thenApplyAsync(CpuOffloadHttpDemo::compute, cpuPool);

            System.out.println("request-submitted=true");
            Result result = processed.join(); // Only main/demo thread waits.
            System.out.println("sum-squares=" + result.sum);
            System.out.println("ran-on-cpu-executor=" +
                    result.workerThread.startsWith("cpu-worker-"));

            HttpRequest errorRequest = HttpRequest.newBuilder(base.resolve("/error"))
                    .timeout(Duration.ofSeconds(5)).GET().build();
            CompletableFuture<Result> failing = client
                    .sendAsync(errorRequest,
                            HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8))
                    .thenApplyAsync(CpuOffloadHttpDemo::compute, cpuPool);
            try {
                failing.join();
                System.out.println("http-error=unexpected-success");
            } catch (CompletionException ex) {
                System.out.println("http-error=" + ex.getCause().getMessage());
            }
        } finally {
            server.stop(0);
            cpuPool.shutdown();
            if (!cpuPool.awaitTermination(5, TimeUnit.SECONDS)) {
                cpuPool.shutdownNow();
            }
        }
    }
}
```

Compile and run with **JDK 11 or later**. The `--release 11` flag verifies Java 11 APIs and syntax; `jdk.httpserver` is used only for the local server fixture:

```bash
javac -encoding UTF-8 --release 11 --add-modules jdk.httpserver CpuOffloadHttpDemo.java
java --add-modules jdk.httpserver CpuOffloadHttpDemo
```

Exact stdout in the verification environment:

```text
request-submitted=true
sum-squares=333833500
ran-on-cpu-executor=true
http-error=HTTP 503
```

Explanation:

1. `request-submitted=true` only confirms the main thread constructed the async chain and reached the print statement. It does **not** claim the HTTP request had finished by that moment.
2. `sum-squares=333833500` is the sum `1² + 2² + ... + 1000²`, computed using `long` in `compute`.
3. `ran-on-cpu-executor=true` relies on the thread name **explicitly assigned by this program** to `cpuPool`. This purposefully verifies that the CPU stage ran on the dedicated pool; it makes no assumptions about `HttpClient`'s internal thread names.
4. `http-error=HTTP 503` illustrates that an error HTTP status **does not automatically turn `sendAsync` into a failed future**. `compute` checks `statusCode()` and throws `IllegalStateException`; `join()` on the main thread catches `CompletionException` and inspects its cause.
5. `processed.join()` and `failing.join()` appear only in the **demo `main`** so the program prints stdout in order. Do not copy this blocking wait into HTTP callbacks, UI threads, or event loops.
6. `reply` sends a UTF-8 response with a known byte count; the server runs on `127.0.0.1` using port 0 so the OS assigns an available port. No Internet access is needed.
7. `server.stop(0)` and `cpuPool.shutdown()` release resources after the test; `awaitTermination` sets a limit and falls back to `shutdownNow` if the pool has not stopped. In real services, executors usually live for the service's lifetime rather than being created and shut down per HTTP request.

**Fixture limitation:** using `HttpServer` from the JDK requires an environment that allows opening loopback sockets. A socket-restricted sandbox may reject the server even though the code compiles properly. The test uses no external hosts and sends no real data.

## 7. Why Not Call `join()` or `get()` Inside a Completion Callback?

`CompletableFuture.join()` and `get()` are **result-waiting** operations when a future is incomplete. Using them on the I/O completion path can block threads needed to finish other tasks.

```java
// Anti-pattern: illustrative snippet, should not be used on I/O completion paths.
client.sendAsync(request, handler).thenApply(response -> {
    return startAnotherAsyncTask(response).join(); // Blocking wait!
});
```

Besides slowing down throughput, if the newly started task needs to run on an executor/thread currently occupied by the waiting callback, the code can suffer **starvation or deadlock**.

Better approach:

```java
// Requires startAnotherAsyncTask(response) to return CompletableFuture<Result>.
CompletableFuture<Result> result = client
        .sendAsync(request, handler)
        .thenCompose(response -> startAnotherAsyncTask(response));
```

`thenCompose` chains futures **without calling `join` to fetch data**. If creating the next task itself is heavy work, consider `thenComposeAsync(..., appropriateExecutor)`. If the callback merely invokes an async API and immediately returns its stage, `thenCompose` may suffice; there is no need to force every step into an extra thread hop automatically.

The snippets in this section only illustrate differences; placeholder variable and method names must be defined in an application. For runnable standalone code, see section 6.

## 8. Large HTTP Payloads: Do Not Forget `BodyHandler`

In the example, `HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)` is suitable only because the body is a few bytes. This factory collects the entire body and decodes it into a `String` **before the response future containing `String` completes**. Offloading CPU work via `thenApplyAsync` **does not eliminate the cost of receiving and retaining the full response body in RAM**.

When responses can be hundreds of MB or come from untrusted sources:

- `BodyHandlers.ofByteArray()` also buffers the body in a byte array; not a safe streaming choice for unbounded content.
- `BodyHandlers.ofFile(path)` writes the body to a file, suitable for bounded file processing instead of holding everything in RAM; requires managing paths and file lifecycles.
- `BodyHandlers.ofInputStream()` returns an `InputStream` for incremental reading; reading the stream can be **blocking**, must be handled/closed properly, and long blocking I/O reads must not be placed into a **compute-only CPU pool**.
- `BodyHandlers.ofPublisher()` provides a `Flow` data publisher suited for **backpressure** designs, though it increases complexity around subscriptions, lifecycles, and failure/cancellation.

For large files/streams, a pipeline can span three resource domains: **network I/O**, **streaming/blocking I/O or decoding**, and **CPU work**. Do not force everything onto one CPU pool just because `thenApplyAsync` is used.

Input limits and request timeouts are also necessary when using `ofString`: the body is already buffered before the CPU stage starts, so checking `response.body().length()` **after reception** cannot stop an oversized response from consuming memory. For untrusted inputs, consider a `BodySubscriber`/streaming approach with a byte quota to abort reception as soon as the limit is exceeded.

## 9. Concurrent Load, Backpressure, and Overload

Suppose the application receives 1,000 HTTP responses/s while the CPU pool can only process 100 bodies/s. Pushing indefinitely onto an unbounded queue causes:

- Growing processing latency as each response waits in the queue;
- Increasing memory usage if each queued task holds references to large `HttpResponse`/`String`/`byte[]` objects;
- Degraded efficiency from GC pressure and contention, risking OOM;
- Delayed failure detection because HTTP requests appear successful while processing lags behind.

**A bounded CPU pool alone is not complete backpressure against the network.** When the pool rejects tasks, the application needs an intentional policy:

1. Limit in-flight HTTP requests via a semaphore or **bounded** input queue; initiate new requests only when downstream pipeline capacity is available.
2. Size the CPU queue and worker count; decide how to handle `RejectedExecutionException` (reject, return system overload, retry with appropriate backoff, or shed load) at the orchestration layer.
3. Do not choose `CallerRunsPolicy` merely to "not drop tasks": if the stage is scheduled from a completion thread, that thread itself may be forced to perform long CPU work.
4. Monitor `pool.getActiveCount()`, `pool.getQueue().size()`, rejection counts, p95/p99 latency, queue wait time, CPU saturation, and memory retained by response bodies.
5. If sources can return huge payloads, combine byte/stream caps with cancellation policies. CPU computation cannot protect an application from an unbounded response already buffered upstream.

**Do not retry blindly** when the CPU pool is saturated: re-issuing HTTP requests gives the CPU no extra capacity, worsens load, and can cause side effects (especially for non-idempotent requests).

## 10. Timeouts, Cancellation, and Errors in the Future Chain

### 10.1. Request Timeout Is Not CPU Computation Timeout

`HttpRequest.Builder.timeout(Duration)` limits the time to complete the HTTP request per the request contract. CPU computation running after the response completes **does not become part of that HTTP timeout**.

```java
// Illustrative snippet assuming request, client, and cpuExecutor already exist:
CompletableFuture<Result> pipeline = client
        .sendAsync(request, HttpResponse.BodyHandlers.ofString())
        .thenApplyAsync(response -> compute(response), cpuExecutor)
        .orTimeout(10, TimeUnit.SECONDS);
```

`orTimeout` (available in Java 11) causes `pipeline` to complete exceptionally if still unfinished at the deadline. However, this **does not guarantee** the running CPU task is interrupted or halted immediately; it only completes the future with a timeout error per contract. For long computations, cooperative cancellation is needed: check cancellation flags, chunk work, use interruption where appropriate, or manage tasks via `Future`/executor according to application policy.

Do not confuse **reporting a timeout to the caller** with **immediately reclaiming CPU and memory**.

### 10.2. Transport Errors, HTTP Statuses, and CPU Errors Differ

| Error source | Typical symptom | How to handle |
| --- | --- | --- |
| DNS, socket, timeout in `sendAsync` | HTTP future completes exceptionally; downstream CPU stage normally does not run. | Classify I/O cause and apply appropriate retry policy. |
| HTTP 4xx/5xx | Typically still yields a normal `HttpResponse<T>` with `statusCode()`. | Check code explicitly; optionally parse error payload using its own schema. |
| Decodable payload with invalid format | Parser/validator throws exceptions such as `IllegalArgumentException`. | Report invalid data; do not treat as network failure. |
| CPU task failure | Downstream future completes exceptionally. | Record cause, trace request, and bound logged data. |
| CPU pool overload | Executor may reject scheduling. | Reduce admitted work or signal overload; do not run heavy CPU directly in I/O callbacks. |

When calling `join()` at synchronous boundaries, downstream errors may be wrapped in `CompletionException`. With `get()`, you typically encounter `ExecutionException`; do not read only `ex.getMessage()` and lose the cause.

For `whenComplete(...)`, `handle(...)`, and `exceptionally(...)` **without the `Async` suffix**, the error-handling callback itself may also run on the completing thread. Use them only for lightweight actions. If generating heavy error reports or doing slow logging/DB writes, offload to an appropriate executor or non-blocking queue/event mechanism.

### 10.3. How Far Does Cancellation Propagate?

Cancelling a `CompletableFuture` in the middle of a pipeline **is not a contract that all upstream HTTP requests and downstream computations immediately stop**. Stage cancellation and HTTP exchange cancellation follow distinct rules depending on the future returned by `HttpClient` and its implementation. Do not assume calling `processed.cancel(true)` on a mapped result will always close connections and interrupt CPU workers.

Design intentional cancellation: retain a reference to the original `sendAsync` future if request cancellation is needed, provide flags so computations check and stop cooperatively, close streams/files, and record tasks exceeding deadlines. For critical data, understand the consequences of retrying after cancellation.

## 11. Testing the Offload Design Without Depending on JDK Thread Names

A good unit/integration test suite should verify:

| Case | Required assertion |
| --- | --- |
| HTTP 200 returns valid body | CPU result matches sample data, not just status 200. |
| Computation runs on separate CPU executor | Inside CPU stage, record/verify thread name **assigned by the app**, or use a test executor that tracks scheduling. |
| HTTP 503 | Business layer classifies error status; does not parse body as success. |
| Malformed body | Parser reports clear error; does not waste CPU on invalid data and does not mistake it for network error. |
| Network failure | Future reports transport error; CPU stage does not execute when upstream fails. |
| CPU pool saturation | Backpressure or exceptional completion/rejection **is handled**, without pushing unbounded heavy tasks onto I/O threads. |
| Concurrent requests | Track CPU capacity, queue depth, and latency; do not test only "Async was called". |
| Shutdown/timeout | Resources are closed, with no leaked workers/tasks outside policy. |

Do not assert internal JDK thread names such as `HttpClient-1-Worker-0` because JDKs, environments, and configurations can change. In section 6's example, `cpu-worker-*` is a name **assigned by the fixture itself**, making that assertion meaningful. Avoid `Thread.sleep(100)` followed by asserting exact thread ordering without synchronization; use `CountDownLatch` or futures to coordinate when needed.

### Simple Unit Test for the Computation (Without an HTTP Server)

Separate `compute(HttpResponse<String>)` and parsing/algorithms into directly testable functions, or extract pure logic like `sumSquares(int n)`:

```java
static long sumSquares(int n) {
    if (n < 0 || n > 100_000) {
        throw new IllegalArgumentException("n out of range");
    }
    long sum = 0;
    for (int i = 1; i <= n; i++) {
        sum += (long) i * i;
    }
    return sum;
}
```

This is an illustrative snippet inside a Java class; `sumSquares(1_000)` returns `333_833_500L`. Separating pure functions allows testing the formula and input validation in isolation; HTTP integration tests only need to verify orchestration, cross-thread offloading, and status handling.

**Do not create CPU benchmarks with unbounded loops in CI.** When testing concurrency behavior, use bounded workloads and environment-appropriate thresholds; absolute latency depends on CPU, JVM warmup, and system load.

## 12. Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "`sendAsync` automatically moves all CPU work onto a separate thread." | Only the request runs asynchronously; dependent stages need an explicit executor policy. |
| "`thenApply` always runs on a user thread." | It may run on the upstream completing thread; no guarantee of isolation from I/O. |
| "Adding `Async` without passing an executor gives a dedicated CPU pool." | It usually uses the default async executor; specify an executor for isolation. |
| "`HttpClient.Builder.executor` is where all CPU algorithms should run." | That executor serves the client; keep them separate if you want CPU work not to impact I/O. |
| "Just calling `Thread.sleep` inside a callback yields the CPU." | `sleep` blocks the callback thread and does not offload work. |
| "`join()` inside a callback is async because the future is async." | `join()` **waits blocking** when incomplete, risking starvation/deadlock. |
| "A huge thread count makes CPU-bound work faster." | Throughput is constrained by CPU cores, contention, and scheduling. |
| "Unbounded queues carry no risk." | Latency and memory can grow without bound. |
| "`CallerRunsPolicy` always keeps CPU isolated from I/O." | No: it can run CPU work directly on the thread calling `execute`. |
| "HTTP timeout also caps CPU computation after the response." | No; request timeout and computation timeout are distinct domains. |
| "`orTimeout` definitely stops the running task." | Does not guarantee immediate interruption or reclamation of work. |
| "If the future fails, the HTTP status must be 500." | Network failures, parser errors, and CPU errors differ from HTTP statuses. |
| "`ofString` is safe for multi-GB bodies as long as there is a CPU pool." | The response is buffered before the CPU stage runs; use caps/streaming. |
| "Cancelling a downstream future guarantees cancelling the upstream HTTP call." | There is no general guarantee; design cancellation at the proper layer. |

## 13. Application Checklist for Java 11+ Projects

1. **Identify genuinely CPU-heavy work:** parsing/validating large bodies, compression, image processing, calculations/transformations; verify with profiler and latency metrics.
2. **Keep I/O async:** use `HttpClient.sendAsync` and compose via `CompletionStage` instead of calling `send`/`get` on event loops.
3. **Keep callbacks fast:** non-async `thenApply`, `whenComplete`, and `exceptionally` should perform lightweight work only.
4. **Offload explicitly:** use `thenApplyAsync(fn, cpuExecutor)` when computations require CPU resources and must not impact completion threads.
5. **Choose a bounded pool:** size workers to capacity, bound queues, and define clear overload policies; avoid `CallerRunsPolicy` if strict separation from I/O threads is required.
6. **Minimize data retained in queues:** extract needed fields into compact structures after validation; avoid holding full large response bodies unnecessarily.
7. **Distinguish error sources:** network vs HTTP status vs parse/validation vs CPU rejection; preserve causes and safe diagnostics.
8. **Handle timeouts/cancellation intentionally:** request timeouts do not cover CPU stages, and `orTimeout` does not stop computations; use cooperative cancellation.
9. **Read bodies appropriately:** `ofString` for small content, streaming/quotas for large or untrusted inputs; avoid blocking reads on the CPU pool.
10. **Measure real load:** CPU usage, active workers, queue depth, queue wait, response latency, error/rejection rates, and memory.
11. **Test with a local server and app-named executor:** avoid relying on JDK thread names, the Internet, or absolute wall-clock timings.
12. **Manage resource lifecycles:** scope executors to service lifetime rather than creating pools per request; shut down test servers/pools and close streams on completion.

### Official Documentation

- [Oracle Java SE 11 — `HttpClient.sendAsync` and `HttpClient.Builder.executor`](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html)
- [Oracle Java SE 11 — `HttpClient.Builder.executor`](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.Builder.html)
- [Oracle Java SE 11 — `CompletableFuture`, `thenApplyAsync`, `thenCompose`, `orTimeout`](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/concurrent/CompletableFuture.html)
- [Oracle Java SE 11 — `HttpResponse.BodyHandlers` and body handling](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html)
- [Oracle Java SE 11 — `ThreadPoolExecutor` and `RejectedExecutionHandler`](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html)
- [Oracle Java SE 25 — `HttpClient` and `CompletableFuture` still supported](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/HttpClient.html)