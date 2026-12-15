# HttpClient Executor and Execution Context for Subsequent Steps in Java 11+

## 1. Problem: Where Do Asynchronous Requests and Post-Response Processing Run?

Since **Java 11**, `java.net.http.HttpClient` can send HTTP requests asynchronously using `sendAsync(...)`. The method returns a `CompletableFuture<HttpResponse<T>>` immediately, allowing you to declare subsequent steps such as parsing JSON, transforming data, updating state, or logging.

Two questions must be kept separate:

1. **Who executes the asynchronous tasks serving the HTTP client?** You can configure an `Executor` for `HttpClient` via `HttpClient.newBuilder().executor(executor)`.
2. **Which thread executes application processing after the future completes?** This depends on how `CompletableFuture`/`CompletionStage` stages are attached: `thenApply(...)`, `thenApplyAsync(...)`, `thenApplyAsync(..., executor)`, etc.

**Crucial rule:** setting `executor(...)` when building `HttpClient` **does not mean** every downstream `thenApply`, `thenAccept`, or callback lambda is guaranteed to run on that executor. When you need control over where business logic executes, use `*Async(..., executor)` methods with an explicitly specified application executor.

These rules remain valid on modern JDKs. This lesson uses APIs compatible with **Java 11 and later**, without relying on frameworks or accidental thread behavior.

## 2. What Does `HttpClient.Builder.executor(...)` Actually Configure?

Core API:

```java
ExecutorService httpExecutor = Executors.newFixedThreadPool(4);

HttpClient client = HttpClient.newBuilder()
        .executor(httpExecutor)
        .build();
```

This is an **illustrative snippet** in a scope importing `HttpClient`, `ExecutorService`, and `Executors`; once finished, the application must manage `httpExecutor`'s lifecycle.

Per the `HttpClient.Builder.executor(Executor)` contract, this executor is used for **asynchronous and dependent tasks** of the HTTP client. It may serve internal operations, responses, or tasks related to HTTP communication. However, do not deduce that **all** I/O or all application callbacks necessarily run on this executor's threads: some tasks may run on the calling thread, other internal threads, or follow `CompletableFuture`'s own policy.

If `builder.executor(...)` is not called, the client still has a **default implementation-managed executor**. You do not have to configure an executor manually for `sendAsync()` to work.

You can inspect the supplied configuration via:

```java
Optional<Executor> configured = client.executor();
```

- If an executor was passed to the builder, `client.executor()` contains the configured executor.
- If not configured manually, `client.executor()` returns `Optional.empty()`, which **does not mean the client lacks an actual executor**; the implementation may still use a default executor not exposed through the API.
- `HttpClient` is **immutable after `build()`** and is normally reused across multiple requests.

Although `HttpClient.Builder.executor` mentions "dependent tasks" in its Javadoc, the `java.net.http` package documentation clarifies that **dependent stages attached by the developer to the future without specifying an explicit executor** follow the execution rules of `CompletableFuture` or the thread registering the stage when the future has already completed. Therefore, do not treat client configuration as a promise about which thread executes business logic.

## 3. Comparison Table of `CompletableFuture` Continuation Steps

Suppose:

```java
CompletableFuture<HttpResponse<String>> future =
        client.sendAsync(request, HttpResponse.BodyHandlers.ofString());
```

This is an illustrative snippet requiring `client` and `request` to be created beforehand. Available options:

| Pattern | Thread/executor running dependent step | Things to note |
| --- | --- | --- |
| `future.thenApply(response -> ...)` | May run on the thread completing the future or the thread attaching the stage if already complete | **No guarantee** of HTTP thread, main thread, or a specific pool. |
| `future.thenAccept(response -> ...)` | Same rules as non-`Async` stages | Avoid running blocking or CPU-heavy work without understanding impact on the triggering thread. |
| `future.thenApplyAsync(response -> ...)` | Default executor of `CompletableFuture`; typically `ForkJoinPool.commonPool()` | **Not** an instruction to use the client executor. Details may vary by default executor/subclass or environment. |
| `future.thenApplyAsync(response -> ..., appExecutor)` | **`appExecutor` passed directly** | Clear choice when dispatching business processing to a specific pool. |
| `future.thenComposeAsync(response -> otherFuture, appExecutor)` | Lambda invocation is scheduled on `appExecutor`, then chained with another future | Suitable when the next step is **also asynchronous**; do not wait synchronously with `join()` inside the lambda. |
| `future.whenCompleteAsync((value, error) -> ..., appExecutor)` | Completion-observing callback scheduled on `appExecutor` | Usually used for logging/cleanup; chain exceptions still need handling. |
| `future.handleAsync((value, error) -> ..., appExecutor)` | Step combining value/error scheduled on `appExecutor` | Can convert an error into a fallback result if application logic explicitly chooses to. |

**`thenApply`** is synchronous *in how the callback is triggered*, not "blocking the calling thread until HTTP finishes". It registers a dependent action and usually returns another future immediately. When the source future completes, the callback may run directly on the completing thread. Conversely, when the source future has **already** completed prior to registration, a non-`Async` callback may run immediately on the thread calling `thenApply`.

**`thenApplyAsync` without an executor argument** typically uses the common pool (per `CompletableFuture` policy). If the program needs a deterministic thread pool, **always use the overload taking an `Executor` parameter**, rather than inspecting thread names during a test run and assuming that is an API contract.

## 4. Complete Java Example: Separate HTTP Executor, Separate Business Step

The following example creates a local HTTP server using the `jdk.httpserver` module, so it **requires no Internet** or external APIs. It configures:

- `httpPool`: executor attached to `HttpClient`. This pool serves tasks deployed by the HTTP client. The program does not rely on any specific callback running on this pool.
- `appPool`: a **single-thread executor named `app-stage`**, explicitly specified for `thenApplyAsync(..., appPool)`. Thus, the thread name of the business step in the output is controlled.
- `TRACE_ID`: a `ThreadLocal<String>` illustrating a "request context" (trace ID). The program **captures the value** on the request-initiating thread and then **sets and cleans up** that value inside the asynchronously executed lambda.

Save as **`HttpExecutorContextDemo.java`**:

```java
import com.sun.net.httpserver.HttpServer;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class HttpExecutorContextDemo {
    private static final ThreadLocal<String> TRACE_ID =
            new ThreadLocal<>();

    public static void main(String[] args) throws Exception {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);

        server.createContext("/ping", exchange -> {
            byte[] payload = "pong".getBytes(StandardCharsets.UTF_8);
            exchange.sendResponseHeaders(200, payload.length);
            try (OutputStream output = exchange.getResponseBody()) {
                output.write(payload);
            }
        });

        ExecutorService httpPool = Executors.newFixedThreadPool(
                2, task -> new Thread(task, "http-worker"));

        ExecutorService appPool = Executors.newSingleThreadExecutor(
                task -> new Thread(task, "app-stage"));

        server.start();

        try {
            int port = server.getAddress().getPort();

            HttpClient client = HttpClient.newBuilder()
                    .version(HttpClient.Version.HTTP_1_1)
                    .executor(httpPool)
                    .build();

            HttpRequest request = HttpRequest.newBuilder(
                    URI.create("http://127.0.0.1:"
                            + port + "/ping"))
                    .GET()
                    .build();

            TRACE_ID.set("trace-42");
            String capturedTrace = TRACE_ID.get();

            CompletableFuture<String> result =
                    client.sendAsync(
                            request,
                            HttpResponse.BodyHandlers.ofString(
                                    StandardCharsets.UTF_8))
                    .thenApplyAsync(response -> {
                        TRACE_ID.set(capturedTrace);
                        try {
                            if (response.statusCode() != 200) {
                                throw new IllegalStateException(
                                        "Unexpected HTTP status");
                            }
                            return "status=" + response.statusCode()
                                    + ",body=" + response.body()
                                    + ",stageThread="
                                    + Thread.currentThread().getName()
                                    + ",context=" + TRACE_ID.get();
                        } finally {
                            TRACE_ID.remove();
                        }
                    }, appPool);

            TRACE_ID.remove();

            System.out.println("clientExecutorConfigured=" +
                    client.executor().isPresent());
            System.out.println(result.join());
        } finally {
            appPool.shutdown();
            httpPool.shutdown();
            server.stop(0);
        }
    }
}
```

Compile and run with **JDK 17+** (Java 11-compatible code), in an environment permitting loopback ports:

```bash
javac --add-modules jdk.httpserver HttpExecutorContextDemo.java
java --add-modules jdk.httpserver HttpExecutorContextDemo
```

**Exact stdout when loopback HTTP operates normally:**

```text
clientExecutorConfigured=true
status=200,body=pong,stageThread=app-stage,context=trace-42
```

Step-by-step explanation:

1. The server returns `200` and body `pong`. Port `0` lets the OS pick an available port; the application does not print that port so output stays deterministic.
2. `HttpClient.Builder.executor(httpPool)` configures the client's executor. `client.executor().isPresent()` is `true` because the executor was explicitly set.
3. `sendAsync(...)` schedules sending and returns `CompletableFuture<HttpResponse<String>>`; `BodyHandlers.ofString` produces the `String` body once all data arrives.
4. `thenApplyAsync(..., appPool)` ensures the **application lambda** is dispatched to `appPool`. `newSingleThreadExecutor` creates a thread named `app-stage`, hence `stageThread=app-stage`.
5. `TRACE_ID` is set to `trace-42` on the request-creating thread, then copied into `capturedTrace`. The async lambda sets the value on the `ThreadLocal` of whichever thread runs it, uses it, and calls `remove` in `finally` to prevent leaking context into the pool's next task.
6. `result.join()` **blocks the thread calling `join`** until both the HTTP request and the `thenApplyAsync` step complete or fail. `sendAsync` itself does not block; `join` in this console example is used to wait for results and print in order.
7. After the result finishes, `finally` shuts down the two application-created executors and stops the illustrative HTTP server.

The `jdk.httpserver` module is only for the test HTTP server; ordinary HTTP client applications do not need that module. If an environment forbids opening loopback sockets, the program may fail due to environment policy; in that case the success stdout cannot be expected.

**Note:** Using `ThreadLocal` in the example does **not** mean the HTTP client automatically propagates context from the thread calling `sendAsync` to the processing thread. Propagation here is **explicitly performed by application code** via `capturedTrace` and `TRACE_ID.set(...)` inside `thenApplyAsync`.

## 5. What Does "Continuation Context" Include?

Depending on the system, "context" may be:

- **Trace ID / correlation ID** to link HTTP request logs with parsing, validation, and storage steps.
- **MDC logging context** stored per thread by a logger.
- **Locale or per-request configuration information**.
- **Validated and minimally scoped authentication info** needed for business logic; avoid keeping secrets in thread-locals longer than necessary.
- **Transactional context** or framework-managed resource context, which must be propagated using the framework's official mechanism; never assume a transaction from thread A can simply be carried over as-is to thread B.

A normal `ThreadLocal` binds values to a **specific thread**, not to a `CompletableFuture`. When a step switches to another executor, `ThreadLocal` values from the previous thread **do not appear automatically**. Similarly, callbacks can execute on a reused pool thread holding **stale** values left behind by a previous task that forgot to clean up. That is why you must never rely on "seeing `ThreadLocal` still present in a test" to conclude propagation is safe.

Recommended handling pattern:

1. **Capture immutable context** when starting an async chain (e.g., `String traceId = ...`, or an immutable object holding only required data).
2. **Specify the executor for the stage** when thread affinity or resource policy is required.
3. **Install context inside the stage**, invoke business logic, and **restore or clear** the context inside `finally`.
4. If the thread might already hold another context and nested callbacks are possible, save the old value before setting and restore it afterward instead of always calling `remove()`.
5. For logging/tracing frameworks, use the framework's official propagation API if available; do not wrap only a single stage while forgetting error branches and subsequent stages.

For small applications, **passing context as an explicit parameter** is often easier to test than `ThreadLocal`:

```java
String traceId = "trace-42";
future.thenApplyAsync(response ->
        parseResponse(response, traceId), appPool);
```

`parseResponse(...)` is an application-defined method, not built into the JDK; this is an **illustrative snippet**, not a standalone runnable program. Passing parameters explicitly avoids depending on which thread executes the code.

**Do not use `InheritableThreadLocal` as a default fix** for propagating context into thread pools. Pools may have already created threads beforehand, reuse threads across requests, and do not spawn a new child thread per task. Context must be captured and applied per task, or handled via an appropriate framework mechanism.

## 6. Example of Handling Errors Without Losing Executor Control

`sendAsync` completes **exceptionally** on errors such as connection failure, timeout, cancellation, or errors occurring during response processing. Success-dependent stages such as `thenApply` do not run normally if the previous stage failed.

Pattern using a dedicated executor to observe both values and errors:

```java
CompletableFuture<Void> tracked =
        client.sendAsync(request,
                HttpResponse.BodyHandlers.ofString())
              .whenCompleteAsync((response, error) -> {
                  if (error != null) {
                      logFailure(error); // Application-defined method.
                      return;
                  }
                  logSuccess(response.statusCode());
              }, appPool);
```

This is an illustrative snippet assuming `client`, `request`, `appPool`, and two custom logging methods; not a standalone program. `whenCompleteAsync` is a **result/error observation callback** and does not turn an error into a success. To apply a fallback value, consider `handleAsync(...)` or `exceptionally(...)` with explicit logic.

Example:

```java
CompletableFuture<String> result =
        client.sendAsync(request,
                HttpResponse.BodyHandlers.ofString())
              .thenApplyAsync(response -> response.body(), appPool)
              .exceptionally(error -> "fallback");
```

This snippet only illustrates the mechanism. `exceptionally` has no `Executor` parameter in the overload above; do not assume the fallback handler runs on `appPool`. If error handling truly needs to run on a dedicated executor, choose `handleAsync(..., appPool)` or an appropriate `*Async` stage. Do not arbitrarily swallow all network errors into fake data in critical business logic.

**`join()` and `get()`:** `join()` waits and throws `CompletionException` if the future fails; `get()` uses `ExecutionException` and possibly `InterruptedException`. They are useful at synchronous boundaries of CLIs/tests, but calling `join()` inside a stage running on a small pool can block the thread needed for another future to complete, leading to starvation/deadlock. For async chains, prefer `thenCompose` / `thenComposeAsync` over waiting on a future with `join()` inside a callback.

## 7. Configuring Executors and Managing Resources in Practice

### 7.1. Separating I/O and Business Work When Needed

An application example may create two pools:

```java
ExecutorService httpPool = Executors.newFixedThreadPool(4);
ExecutorService businessPool = Executors.newFixedThreadPool(8);

HttpClient client = HttpClient.newBuilder()
        .executor(httpPool)
        .build();

client.sendAsync(request, HttpResponse.BodyHandlers.ofString())
        .thenApplyAsync(response -> transform(response.body()),
                businessPool);
```

This is an illustrative snippet requiring `request` and method `transform` to be declared. Separating pools is **not mandatory** for every project; it helps manage load when application stages are CPU-intensive or perform blocking operations.

Do not place an HTTP client on a too-small pool and then use that same pool for long-blocking callbacks, especially when sending many concurrent requests. Doing so can cause delays, starvation, or deadlock if tasks hold threads while waiting for work scheduled onto the same pool. Decide thread counts, queue bounds, and rejection policies based on actual measurements; there is no single fixed size optimal for all workloads.

### 7.2. Who Owns the `ExecutorService`?

When an application creates an executor and passes it to `HttpClient.Builder.executor(...)`, **the application manages that executor's lifecycle**. Do not call `shutdown()` right after `sendAsync(...)` because HTTP work and stages may not have finished. Use a clear shutdown point once no more requests need to run, wait for necessary futures, and then shut down per application policy.

On **Java 11**, `HttpClient` has no lifecycle method like `close()` for `try-with-resources`; designs typically create one reusable client. Newer JDKs added HTTP client lifecycle APIs, yet **closing the client and closing a self-supplied executor are two separate responsibilities**; do not rely on closing one as an implicit guarantee that all resources of the other are cleaned up.

If an executor is shared with other modules, do not shut it down arbitrarily after a single HTTP call; **the owner of the executor** decides when to close it. If an application server/framework supplies a managed executor, use the framework's management mechanism rather than creating/shutting down thread pools ad hoc.

### 7.3. The Default Executor Is a Runtime Mechanism, Not "No Executor"

`HttpClient.newHttpClient().executor()` can return `Optional.empty()`. This only indicates **no executor was explicitly configured**; the default implementation may still use threads serving HTTP. Do not interpret `isEmpty()` as meaning `sendAsync` runs on the main thread.

`HttpClient.Builder.executor(null)` is not a valid way to revert to default: a `null` argument is invalid. To use the default executor, **simply do not call `executor(...)`**.

### 7.4. `sendAsync()` Does Not Automatically Make Everything Downstream Non-Blocking

`sendAsync(...)` returns a future without waiting for the HTTP response the way `send(...)` does. But if the application supplies a `BodyPublisher`, `BodySubscriber`, or callback containing blocking I/O, that code can still block the executing thread. Choosing an `Executor` does not turn a blocking function into a non-blocking one.

When you need to continue into another asynchronous I/O workflow, prefer composing futures:

```java
CompletableFuture<Result> result =
        client.sendAsync(request, HttpResponse.BodyHandlers.ofString())
              .thenComposeAsync(response ->
                      saveAsync(response.body()), appPool);
```

This is **illustrative code** with `Result` as an application type and `saveAsync` as a custom method returning `CompletionStage<Result>`. It is not a full program. `thenComposeAsync` avoids creating `CompletableFuture<CompletableFuture<Result>>` and avoids calling `join()` inside the lambda.

## 8. Common Mistakes

| Misconception / error | Why it is wrong | How to fix |
| --- | --- | --- |
| Setting `HttpClient.Builder.executor(pool)` and assuming `thenApply(...)` always runs on `pool` | Non-`Async` callbacks run per `CompletableFuture` completion rules. | If thread affinity is needed, use `thenApplyAsync(..., pool)`. |
| Using `thenApplyAsync(fn)` and assuming it definitely uses the HTTP client's executor | No executor passed means default future executor, typically common pool. | Use `thenApplyAsync(fn, appExecutor)`. |
| Passing `ThreadLocal` across callbacks by only calling `set` on the origin thread | `ThreadLocal` binds to threads, not futures. | Capture and restore inside the callback or pass context as a parameter. |
| Forgetting to `remove` context in a pool | Subsequent tasks may read the previous request's trace ID by mistake. | Clean up/restore context inside `finally`. |
| Using `InheritableThreadLocal` to "propagate" context into any thread pool | Pool threads are usually reused, not newly spawned child threads each time. | Propagate context explicitly per task. |
| Thinking `client.executor().isEmpty()` means `sendAsync` has no threads | Client can still have an internal default executor. | Do not confuse visible configuration with implementation. |
| Calling `shutdown()` on the pool right after `sendAsync` | Work is not finished and may be rejected or interrupted. | Wait for all required requests/stages to finish before shutting down. |
| Running heavy parsing/blocking DB directly in `thenApply` | Can block the completing thread or stage-attaching thread. | Use an appropriate executor, or asynchronous APIs for the next I/O step. |
| Calling `join()` inside a callback on a single-thread pool | Risks deadlock if the awaited future also needs that pool. | Compose futures; do not wait synchronously inside. |
| Attaching only `thenAccept` and discarding the returned future | Errors in the dependent step may go unobserved. | Keep the final future of the chain and handle completion/errors. |

## 9. Self-Check Questions

**Q1:** Does `client = HttpClient.newBuilder().executor(httpPool).build()` guarantee `client.sendAsync(...).thenApply(fn)` runs `fn` on `httpPool`?

**Answer:** **No.** Non-`Async` stages follow `CompletableFuture` completion policy; they may run on the completing thread or the stage-attaching thread if the future is already complete. To specify an executor, use `thenApplyAsync(fn, appPool)`.

**Q2:** How does `thenApplyAsync(fn)` without an executor differ from `thenApplyAsync(fn, appPool)`?

**Answer:** The first uses `CompletableFuture`'s default executor (typically the common pool); the second schedules `fn` on the explicitly specified `appPool`.

**Q3:** Why does `client.executor().isEmpty()` not mean the client lacks asynchronous capability?

**Answer:** It only means **no executor was explicitly set** on the builder; the HTTP client can still use an internal default executor.

**Q4:** Is a `ThreadLocal` set on the request-creating thread automatically available inside the `thenApplyAsync` thread?

**Answer:** No. You must capture the data, apply it inside the callback, and clean/restore it in `finally`; or pass context data via explicit parameters.

**Q5:** Should `httpPool.shutdown()` be called immediately after `sendAsync` returns a future?

**Answer:** No. While the future is incomplete, HTTP tasks may still need the pool. Shut it down only when no related work remains and lifecycle coordination is complete.

**Q6:** If the next step returns another future, should you use `thenApply` plus `join`, or `thenComposeAsync`?

**Answer:** Usually use `thenComposeAsync(..., executor)` to chain two asynchronous stages without blocking threads, while controlling where the lambda runs when needed.

**Remember:** `HttpClient.Builder.executor(...)` configures an executor for the **HTTP client's** async/dependent tasks, not a promise that all application `CompletableFuture` callbacks run on that same pool. `thenApply` may run on the completing/attaching thread; `thenApplyAsync` without an executor uses the future's default; only `thenApplyAsync(..., appExecutor)` explicitly controls the **execution context of the next step**. `ThreadLocal`-style context must be actively propagated and cleaned up; application-owned executors must be shut down only after work completes.

**Official API references:** [Java SE 11 — HttpClient.Builder](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.Builder.html); [HttpClient](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html); [package java.net.http](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/package-summary.html); [CompletableFuture](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/concurrent/CompletableFuture.html); [Java SE 25 — HttpClient.Builder](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/HttpClient.Builder.html).