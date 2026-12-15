# Combining Multiple I/O Calls with CompletableFuture and a Dedicated Executor

This is a hands-on lab in the **Practice** group: combining independent I/O calls, managing executors, and aggregating results using current Java APIs.

## 1. Problem: Calling Multiple Independent Services and Aggregating Results

An overview dashboard may require three data sources: user profile, order list, and feature flags. If you call each service sequentially and wait for one to finish before starting the next, total latency is roughly the sum of all three calls.

When calls are independent, you can **launch all of them first, then combine the results**. This is the fan-out/fan-in pattern:

~~~text
                   Aggregate Request
                           |
               +-----------+-----------+
               |           |           |
               v           v           v
            Profile      Orders       Flags
             I/O           I/O         I/O
               |           |           |
               +-----------+-----------+
                           |
                           v
                  Dashboard Aggregation
                           |
                           v
                       Response
~~~

**CompletableFuture** represents a result that will complete in the future and lets you chain processing steps once values become available. **A dedicated executor** controls where asynchronous and dependent tasks run, helping the application manage resources and avoid accidentally dumping workloads onto the default common pool.

This lesson focuses on issuing multiple independent I/O calls, setting timeouts, combining results, handling failures, bounding load, and managing lifecycles. All selected APIs remain supported in modern Java.

## 2. Identify Dependencies Before Chaining Futures

Not every call can run concurrently. First, map out the dependencies between them:

| Situation | How to Compose |
| --- | --- |
| Fetch profile, orders, and flags independently | Launch all three, then use **`allOf`** |
| Fetch profile, then use profile ID to fetch details | Use **`thenCompose`** |
| Two independent sources, then combine two values | Use **`thenCombine`** |
| Only need the first result to complete | Consider **`anyOf`** or **`applyToEither`** |
| An optional source may fail | Handle errors locally with **`handle`** or **`exceptionally`** before aggregating |

Dependency example:

~~~text
GET /profile
      |
      v
read profile.id
      |
      v
GET /profile/{id}/preferences
~~~

The second call needs the result of the first and therefore cannot start until the ID is available. Use `thenCompose` to chain the two stages without creating nested `CompletableFuture`s.

Conversely, if `orders` does not depend on `profile`, start both requests as soon as their inputs are ready. **Parallelize only what is genuinely independent**; running dependent steps concurrently leads to missing data or broken logic.

## 3. Distinguishing `CompletableFuture`, `HttpClient`, and `Executor`

These three components play distinct roles:

- **`CompletableFuture<T>`:** represents an asynchronous result of type `T`, supporting `thenApply`, `thenCompose`, `allOf`, `handle`, and other stages.
- **`HttpClient`:** sends HTTP requests synchronously via `send` or asynchronously via `sendAsync`. `sendAsync` returns a `CompletableFuture` of `HttpResponse`.
- **`Executor`:** dispatches tasks executed asynchronously; an executor can be a dedicated pool, an application-managed executor, or an executor passed directly to a stage.

**`CompletableFuture` has existed since Java 8 (Since 1.8).** `thenApplyAsync`, `thenComposeAsync`, `allOf`, and `supplyAsync` with an `Executor` are all available in Java 8.

**`java.net.http.HttpClient` was added in Java 11.** Therefore, the full HTTP demo in this lesson runs on Java 17+. If your application still runs on Java 8, you can still use `CompletableFuture` with a Java 8-compatible client/DAO and run blocking calls on a dedicated executor. Near the end is a Java 8 program verifying the same fan-out/fan-in pattern using file I/O.

## 4. Why Not Run Every Async Task on the Common Pool?

By `CompletableFuture`'s contract, async methods **without an explicit `Executor`** generally use `ForkJoinPool.commonPool()`. For example:

~~~java
CompletableFuture.supplyAsync(() -> loadProfile());
~~~

And:

~~~java
future.thenApplyAsync(this::parseResponse);
~~~

Neither example specifies an executor. Both may share the common pool with unrelated tasks elsewhere in the same JVM.

For applications issuing many I/O calls, define pools explicitly:

~~~java
ExecutorService ioExecutor = Executors.newFixedThreadPool(8);
ExecutorService cpuExecutor = Executors.newFixedThreadPool(2);
~~~

- **`ioExecutor`:** for blocking I/O tasks or configured as `HttpClient`'s executor.
- **`cpuExecutor`:** for CPU-intensive parsing/transformation when response processing is non-trivial.
- **Do not share one small pool for everything** if tasks risk waiting on each other or exhausting workers.

For `HttpClient`, configure the executor via `HttpClient.Builder.executor(...)`. The Javadoc describes this executor as used for asynchronous and dependent tasks. It is not a guarantee that every socket operation executes directly on pool threads, nor does it cap in-flight requests to a server.

## 5. Reusing One `HttpClient` Across Its Lifecycle

`HttpClient` is immutable once built and designed to send multiple requests. A single client typically manages its own connection pool to reuse connections.

**Do not create a new `HttpClient` per request.** Doing so forfeits connection reuse and increases connection setup cost.

Create a shared client per service/component:

~~~java
HttpClient client = HttpClient.newBuilder()
        .executor(ioExecutor)
        .connectTimeout(Duration.ofSeconds(2))
        .build();
~~~

**`connectTimeout`** limits the time allowed to establish a new connection. It does not replace a timeout for the full request/response exchange.

`HttpClient.Builder.executor` takes the `Executor` used for asynchronous and dependent tasks. Passing an application-owned executor makes clear where those tasks run.

On Java 11–20, `HttpClient` does not implement `AutoCloseable`; manage the executor externally and wait for in-flight requests to complete before shutting down the executor. Starting in Java 21, `HttpClient` implements `AutoCloseable` and provides `close()`/`shutdown()`/`awaitTermination()` to close the client cleanly. Do not close the client while requests still need to finish.

## 6. Launching Asynchronous Requests with `sendAsync`

A basic HTTP request:

~~~java
HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://api.example.test/profile"))
        .timeout(Duration.ofSeconds(4))
        .header("Accept", "application/json")
        .GET()
        .build();
~~~

Sending asynchronously:

~~~java
CompletableFuture<HttpResponse<String>> responseFuture =
        client.sendAsync(request, HttpResponse.BodyHandlers.ofString());
~~~

`sendAsync` returns a `CompletableFuture` immediately; when the response arrives, the future completes. The application can compose it with other futures without blocking the coordinating thread at send time.

**Do not call `get()`/`join()` right after each `sendAsync`** before sending the next request. That turns fan-out back into sequential execution:

~~~java
// Avoid: waiting for the first request before sending the second.
HttpResponse<String> profile =
        client.sendAsync(profileRequest, handler).join();
HttpResponse<String> orders =
        client.sendAsync(ordersRequest, handler).join();
~~~

Launch all three futures first:

~~~java
CompletableFuture<HttpResponse<String>> profile =
        client.sendAsync(profileRequest, handler);
CompletableFuture<HttpResponse<String>> orders =
        client.sendAsync(ordersRequest, handler);
CompletableFuture<HttpResponse<String>> flags =
        client.sendAsync(flagsRequest, handler);
~~~

At this point, all independent requests are in flight. Wait for results only at the fan-in point or at the application's synchronous boundary.

## 7. Combining Requests with `allOf`

**`CompletableFuture.allOf(...)`** returns a future that completes when all supplied futures complete:

~~~java
CompletableFuture<Void> all =
        CompletableFuture.allOf(profile, orders, flags);
~~~

`allOf` returns `CompletableFuture<Void>`, **not a `List` of results**. Once `all` completes normally, read each future:

~~~java
CompletableFuture<Dashboard> dashboard =
        CompletableFuture.allOf(profile, orders, flags)
                .thenApplyAsync(ignored ->
                        new Dashboard(
                                profile.join(),
                                orders.join(),
                                flags.join()),
                        cpuExecutor);
~~~

Here, the `join()` calls run after `allOf` has already completed normally, so they do not block waiting on I/O again. If any future fails, `allOf` also completes exceptionally; the `thenApplyAsync` success callback does not run.

**Do not use `allOf` assuming it collects values automatically.** If you need a list, assemble it from the futures after `allOf` completes or construct a strongly typed result object.

## 8. Choosing the Right `CompletionStage` Method

| Method | When to Use |
| --- | --- |
| **`thenApply` / `thenApplyAsync`** | Transform one result `T` into `U` |
| **`thenCompose` / `thenComposeAsync`** | Next function also returns a `CompletionStage`; chain dependent stages |
| **`thenCombine` / `thenCombineAsync`** | Combine results of two independent stages |
| **`allOf`** | Wait for multiple futures to complete |
| **`anyOf`** | Complete when any one future completes |
| **`thenAccept`** | Consume result without producing a return value |
| **`thenRun`** | Run an action that does not need the prior result |
| **`handle` / `handleAsync`** | Handle both result and exception |
| **`whenComplete` / `whenCompleteAsync`** | Observe result/error, typically for logging/metrics, while preserving completion state |

**`thenApply`** does not turn a blocking call into an asynchronous one. It merely attaches a transformation after the prior stage finishes.

**`thenApplyAsync`** dispatches the callback on the default executor or the supplied executor. If the callback parses large JSON, transforms substantial data, or runs CPU-intensive logic, pass a separate `cpuExecutor`.

**`thenCompose`** fits dependent calls:

~~~java
CompletableFuture<Preferences> preferences =
        fetchProfile()
                .thenCompose(profile ->
                        fetchPreferences(profile.id()));
~~~

Using `thenApply` here would produce `CompletableFuture<CompletableFuture<Preferences>>`; `thenCompose` flattens the nested stage.

## 9. Always Specify an Executor for Important Async Callbacks

Non-async callbacks like `thenApply` may run on whichever thread completed the previous future or the thread invoking the composition. Therefore, keep them short and non-blocking.

Async callbacks without an `Executor` use the default async executor, typically `ForkJoinPool.commonPool()`:

~~~java
responseFuture.thenApplyAsync(this::parseJson);
~~~

For explicit control:

~~~java
responseFuture.thenApplyAsync(this::parseJson, cpuExecutor);
~~~

With `HttpClient`, the executor passed to the builder serves the client's async/dependent tasks. Application callbacks can still specify a separate executor for parsing or aggregation.

**Never perform blocking database/network calls inside a callback running on the common pool** if avoidable. If a blocking API must be called, move it to a dedicated executor with explicit worker and queue bounds.

## 10. Distinguishing Connect Timeout, Request Timeout, and Overall Deadline

Three timeout levels are commonly needed:

1. **Connect timeout:** caps time spent establishing a new connection.
2. **Request timeout:** caps time spent executing a single HTTP request/response.
3. **Overall deadline:** caps total time the entire fan-out/fan-in is allowed to spend.

`HttpClient` example:

~~~java
HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .executor(ioExecutor)
        .build();

HttpRequest request = HttpRequest.newBuilder(uri)
        .timeout(Duration.ofSeconds(4))
        .GET()
        .build();
~~~

If a request fails to receive its response within the request timeout, `sendAsync` completes exceptionally with `HttpTimeoutException`.

To enforce an aggregate deadline, use a timed wait:

~~~java
Dashboard result = dashboardFuture.get(6, TimeUnit.SECONDS);
~~~

This works in Java 8. Starting in Java 9, `CompletableFuture` adds **`orTimeout`** and **`completeOnTimeout`**; those are not in Java 8.

**Timing out in the thread calling `get()` does not automatically stop child requests.** When the overall deadline expires, the application should apply a cancel/cleanup policy to any still-running futures.

## 11. HTTP 4xx/5xx Statuses Do Not Automatically Fail the Future

`sendAsync` can complete normally with an `HttpResponse` even when the server returns HTTP 404, 429, or 503. At the transport layer, those are valid HTTP responses.

Therefore, check the status code explicitly:

~~~java
static String requireSuccess(HttpResponse<String> response) {
    int status = response.statusCode();
    if (status < 200 || status >= 300) {
        throw new CompletionException(
                new IllegalStateException("HTTP status " + status));
    }
    return response.body();
}
~~~

Chain the check:

~~~java
CompletableFuture<String> body =
        client.sendAsync(request, HttpResponse.BodyHandlers.ofString())
                .thenApplyAsync(
                        MyClient::requireSuccess,
                        parseExecutor);
~~~

If 404 should be treated as a business outcome (e.g., profile does not exist yet), model it with an explicit result type rather than turning every status into an exception.

**Separate transport errors from business outcomes:**

- DNS/connect/timeout/IO failure: the request could not retrieve an expected response.
- HTTP 4xx/5xx: the server returned a response, but the status is outside the policy's success range.
- Domain results such as "not found": may be a valid state depending on the API.

## 12. `allOf` and Errors: Required vs. Optional Dependencies

If all three sources are required, let errors propagate out:

~~~java
CompletableFuture<Dashboard> required =
        CompletableFuture.allOf(profile, orders, flags)
                .thenApply(ignored ->
                        new Dashboard(
                                profile.join(),
                                orders.join(),
                                flags.join()));
~~~

If one stage fails, the aggregate fails exceptionally. Never return a `Dashboard` missing data and mark it successful if business rules require all three sources.

If `flags` is strictly optional, handle errors directly on that stage:

~~~java
CompletableFuture<Optional<String>> optionalFlags =
        fetchFlags()
                .handleAsync((value, error) -> {
                    if (error == null) {
                        return Optional.of(value);
                    }
                    logOptionalFailure(error);
                    return Optional.empty();
                }, parseExecutor);
~~~

Then combine the required `profile`/`orders` with `optionalFlags`. `Optional` clearly distinguishes "no value" from an empty string.

**Never use `exceptionally(error -> null)` thoughtlessly.** Returning `null` can disguise an infrastructure failure as valid-looking data and push the error to a later step.

## 13. Collecting Partial Results When Optional Sources Exist

If remaining data should still be displayed when an optional source fails, create a result type holding both value and error:

~~~java
final class Outcome<T> {
    final T value;
    final Throwable error;

    Outcome(T value, Throwable error) {
        this.value = value;
        this.error = error;
    }

    boolean succeeded() {
        return error == null;
    }
}
~~~

Build the outcome:

~~~java
CompletableFuture<Outcome<String>> flags =
        fetchFlags().handle((value, error) ->
                new Outcome<String>(
                        value,
                        error == null ? null : unwrap(error)));
~~~

Once all outcomes complete, the aggregate can decide whether to display a warning, omit the flags section, or apply an approved business fallback.

**Keep error visibility.** A valid fallback should emit metrics/logs indicating which source is failing and for how long; never mask persistent outages behind a default value.

For required sources, do not turn an exception into a successful `Outcome` unless the business layer defines an explicit policy for missing results.

## 14. Differences Between `whenComplete`, `handle`, and `exceptionally`

- **`whenComplete`:** observes result/error; commonly used for metrics or logging; the returned stage preserves the original result/error unless the callback itself throws.
- **`handle`:** always receives both value and error and produces a new result. Use when transforming both outcomes.
- **`exceptionally`:** runs only when the stage fails and can supply a fallback value.
- **`exceptionallyCompose`:** introduced in Java 12, used when recovery must return another stage; do not use if targeting Java 8.

Logging example:

~~~java
CompletableFuture<String> observed =
        requestFuture.whenComplete((value, error) -> {
            if (error != null) {
                recordFailure(unwrap(error));
            }
        });
~~~

If `recordFailure` can block or log slowly, consider an async callback on a separate executor. Never let a slow metrics callback stall the thread completing the response.

**Never log tokens, `Authorization` headers, personal data, or full sensitive payloads.** Log correlation ID, endpoint category, status, duration, and error class for diagnosis.

## 15. Cancellation Is Best Effort, Not a Rollback

If the overall deadline expires or a required dependency fails, you can request cancellation of remaining requests:

~~~java
profile.cancel(true);
orders.cancel(true);
flags.cancel(true);
~~~

For `CompletableFuture` in general, `cancel` is represented as exceptional completion; it does not directly control arbitrary underlying computations.

For futures returned by `HttpClient.sendAsync`, the JDK implementation may attempt to cancel the HTTP exchange when `cancel(true)` is called, yet **there is no guarantee the server has not already received or processed the request**. Underlying resources may also be released asynchronously.

Therefore:

- Never treat `cancel` as a server-side transaction rollback.
- Never retry `POST`/payment/create requests merely because the caller timed out.
- Use idempotency keys or operation IDs when safe retries are required.
- Distinguish "caller stopped waiting" from "remote side effect stopped."
- Set timeouts on both client and service/dependency sides when possible.

If the entire fan-out must cancel when a required request fails, register an explicit `whenComplete` policy to cancel the remaining futures. If partial results are desired, do not cancel remaining sources prematurely.

## 16. Do Not Block Executor Threads with Nested `get`/`join`

Common pitfall:

~~~java
CompletableFuture<Result> result =
        CompletableFuture.supplyAsync(() -> {
            // Bad: blocks a worker thread while waiting on another task.
            return anotherFuture.join();
        }, smallExecutor);
~~~

If the awaited task is submitted to that same small pool, all workers can block while the awaited task never gets a thread to run. This is a form of thread starvation/deadlock.

Prefer stage composition:

~~~java
CompletableFuture<Result> result =
        firstFuture.thenCompose(this::loadNextAsync);
~~~

**`join` after `allOf`** inside the aggregation callback is different: once `allOf` completes normally, all child futures are already done, so `join` does not wait on I/O again. Keeping the reads inside that callback remains clean.

Synchronous boundaries on a main/request thread can use `get(timeout)`, but never block an executor worker that may be needed to execute the very future it is waiting on.

## 17. Dedicated Executor and Bounded Queue

An example `ThreadPoolExecutor` for async/dependent tasks:

~~~java
ThreadPoolExecutor ioExecutor = new ThreadPoolExecutor(
        8,
        8,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<Runnable>(128),
        threadFactory,
        new ThreadPoolExecutor.AbortPolicy());
~~~

Parameters to tune based on workload:

- **Core/max workers:** how many tasks the executor can execute concurrently.
- **Queue capacity:** how many tasks can wait before saturation.
- **ThreadFactory:** thread names, daemon policy, and needed context.
- **RejectedExecutionHandler:** behavior when the queue is full or the executor is shut down.

**`newFixedThreadPool(n)`** uses a fixed worker count but an unbounded shared queue. If submissions outpace execution, the queue can grow and consume heap.

A bounded queue caps backlog. `AbortPolicy` throws `RejectedExecutionException` so callers immediately observe overload. `CallerRunsPolicy` applies backpressure by running the task on the submitting thread; choose it only if slowing the caller thread is safe.

**Executor queue capacity does not equal a cap on in-flight HTTP requests.** `HttpClient` manages transport and connections separately. If a downstream API permits at most `N` concurrent requests, enforce that at the dependency boundary with a `Semaphore`, rate limiter, or bulkhead.

## 18. Using `Semaphore` to Limit Calls to a Dependency

A non-blocking admission-control example:

~~~java
Semaphore permits = new Semaphore(20);

if (!permits.tryAcquire()) {
    throw new RejectedExecutionException(
            "downstream concurrency limit reached");
}

CompletableFuture<HttpResponse<String>> response;
try {
    response = client.sendAsync(
            request,
            HttpResponse.BodyHandlers.ofString());
} catch (RuntimeException failure) {
    permits.release();
    throw failure;
}

response.whenComplete((value, error) -> permits.release());
~~~

This snippet assumes `client`, `request`, and `Semaphore` exist in the managed scope. The permit is held until the response future completes and is released on both success and failure.

When using streaming body handlers, define when the body is actually consumed/closed before releasing the permit; the response future may complete as soon as the stream is handed to the caller while the caller is still reading the body.

Concurrency limits must match downstream quotas, connections, and capacity. Do not set 20 just because the example uses 20; measure and tune against the real dependency.

## 19. Keep Requests Independent and Avoid Shared Mutable State

Multiple callbacks can run on different threads. Never mutate a shared non-thread-safe `ArrayList`, `HashMap`, or mutable object across stages.

Prefer:

- Passing immutable request context via parameters/stages.
- Giving each request isolated data.
- Aggregating results in a single final stage.
- Using concurrent collections or atomic primitives only when shared state is genuinely required.
- Never sharing a single JDBC `Connection` across concurrent futures; acquire and close a separate connection from the `DataSource`/pool per task.

**Do not rely on `ThreadLocal` as if every stage runs on the same thread.** Async continuations can hop to another executor thread. For tracing/security context, use framework context propagation or pass context explicitly; never copy secrets into logs.

## 20. `BodyHandler` and Response Size

Examples here use:

~~~java
HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
~~~

This is convenient when response bodies are moderate and needed as a `String`. The body is buffered in memory; many large responses concurrently can spike heap usage.

For large bodies:

- Use `BodyHandlers.ofFile` to stream the response to disk.
- Use `BodyHandlers.ofInputStream` when managing streaming manually; always close the stream.
- Use a custom `BodySubscriber` when custom flow control or stream processing is required.
- Enforce response size limits per business rules.
- Avoid buffering all response bodies in memory merely to wait for `allOf` if safe incremental processing/writing is possible.

When using `BodyHandlers.ofInputStream`, close or fully drain the stream so request/body resources are released. Never abandon the stream once the future returns the response.

## 21. Retries and Backoff When Multiple Services Fail Together

If multiple dependencies time out simultaneously, immediate synchronized retries can send another wave of traffic into an already overloaded system.

Retries should include:

- A small, configurable max attempt count.
- Exponential backoff and jitter.
- Overall deadline not exceeding the parent request SLA.
- Classification of retryable vs. non-retryable errors.
- Idempotency keys for side-effecting operations.
- Circuit breakers or rate limits during prolonged degradation.
- Metrics for retry counts and retry success.

Never call `Thread.sleep` inside an I/O executor callback to wait for backoff. Use a scheduler/delayed execution or a proven resilience library. `CompletableFuture.delayedExecutor` and `orTimeout` were added in Java 9; Java 8 targets need `ScheduledExecutorService` or a compatible library.

**Never blindly retry HTTP 400/validation errors.** Never retry payment or order-creation writes without an idempotency contract.

## 22. Lifecycle: Who Owns the Client and Executor?

A service should define a clear lifecycle:

1. Create `HttpClient` once per service/application scope.
2. Create or receive an application/container-managed executor.
3. Create new `CompletableFuture`s per request, never a new pool per request.
4. On shutdown, stop accepting new requests.
5. Wait for or cancel in-flight requests per policy.
6. Close any open body streams.
7. Close `HttpClient` on Java 21+; on Java 11–20, wait for requests to finish and manage the supplied executor.
8. Shut down executors owned by the service and await termination.

**Never shut down an executor immediately after submitting a request.** The client may still need the executor to run callbacks or complete futures.

Never shut down an executor injected by a framework or shared with other components; only the owner is responsible for closing resources.

## 23. Java 21+: Virtual Threads as an Option for Blocking I/O

Java 21+ provides virtual threads, well suited for tasks that spend most of their time waiting on I/O. You can write blocking code in a thread-per-task style:

~~~java
try (ExecutorService executor =
        Executors.newVirtualThreadPerTaskExecutor()) {
    Future<Profile> profile =
            executor.submit(() -> loadProfileBlocking(id));
    Future<List<Order>> orders =
            executor.submit(() -> loadOrdersBlocking(id));

    Profile p = profile.get();
    List<Order> o = orders.get();
}
~~~

Virtual threads improve concurrency scalability for blocking I/O; **they do not make CPU code faster** and do not increase downstream quotas or connection limits. Do not pool virtual threads like platform thread pools; each task can get its own virtual thread while downstream limits use `Semaphore`s or connection pools.

If an application already uses `HttpClient.sendAsync` and `CompletionStage`, continuing the async pipeline is sensible. Avoid haphazardly mixing an async framework with blocking calls. When simpler blocking code is preferable and the runtime is Java 21+, virtual threads can be a more readable option.

## 24. Complete Java 17+ Program: HTTP Fan-Out, Fan-In, Errors, and Timeouts

The program below launches a local HTTP server inside the same JVM, requiring no Internet access or API keys. The three endpoints `profile`/`orders`/`flags` wait for each other to arrive concurrently, proving the requests overlap.

The program uses:

- **`HttpClient.sendAsync`** to launch three independent requests.
- A dedicated **`ThreadPoolExecutor`** for `HttpClient`'s async/dependent tasks, with a bounded queue of 32.
- A dedicated **`parseExecutor`** for status checks and response aggregation.
- **`CompletableFuture.allOf`** for fan-in.
- Per-request timeouts, HTTP 503 validation, and optional-source fallback.
- Clean shutdown/await for executors and the local server.

Save file **`CompletableFutureIoDemo.java`**:

~~~java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicInteger;

public class CompletableFutureIoDemo {
    private static final AtomicInteger THREAD_ID = new AtomicInteger();

    private static ThreadFactory namedThreads(String prefix) {
        return task -> new Thread(task,
                prefix + "-" + THREAD_ID.incrementAndGet());
    }

    private static void respond(HttpExchange exchange, String body,
                                int status, CountDownLatch allArrived)
            throws IOException {
        if (allArrived != null) {
            allArrived.countDown();
            try {
                if (!allArrived.await(3, TimeUnit.SECONDS)) {
                    status = 503;
                    body = "fan-out did not reach all endpoints";
                }
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                throw new IOException(
                        "server handler interrupted", interrupted);
            }
        }

        byte[] bytes = body.getBytes(StandardCharsets.UTF_8);
        exchange.getResponseHeaders().set(
                "Content-Type", "text/plain; charset=utf-8");
        exchange.sendResponseHeaders(status, bytes.length);
        try (OutputStream out = exchange.getResponseBody()) {
            out.write(bytes);
        }
    }

    private static CompletableFuture<String> getText(
            HttpClient client, ExecutorService parseExecutor,
            URI uri, Duration requestTimeout) {
        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(requestTimeout)
                .header("Accept", "text/plain")
                .GET()
                .build();

        return client.sendAsync(request, HttpResponse.BodyHandlers.ofString(
                        StandardCharsets.UTF_8))
                .thenApplyAsync(response -> {
                    int status = response.statusCode();
                    if (status < 200 || status >= 300) {
                        throw new CompletionException(new IOException(
                                "HTTP status " + status + " from " + uri));
                    }
                    return response.body();
                }, parseExecutor);
    }

    private static Throwable rootCause(Throwable error) {
        Throwable current = error;
        while ((current instanceof ExecutionException
                || current instanceof CompletionException)
                && current.getCause() != null) {
            current = current.getCause();
        }
        return current;
    }

    public static void main(String[] args) throws Exception {
        CountDownLatch allArrived = new CountDownLatch(3);
        ExecutorService serverExecutor = Executors.newFixedThreadPool(
                5, namedThreads("local-server"));
        ExecutorService parseExecutor = Executors.newFixedThreadPool(
                2, namedThreads("response-parse"));
        ThreadPoolExecutor httpExecutor = new ThreadPoolExecutor(
                4, 4, 0L, TimeUnit.MILLISECONDS,
                new ArrayBlockingQueue<Runnable>(32),
                namedThreads("http-client"),
                new ThreadPoolExecutor.AbortPolicy());

        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        server.setExecutor(serverExecutor);
        server.createContext("/profile",
                exchange -> respond(exchange, "profile=ada", 200, allArrived));
        server.createContext("/orders",
                exchange -> respond(exchange, "orders=3", 200, allArrived));
        server.createContext("/flags",
                exchange -> respond(exchange, "flags=beta", 200, allArrived));
        server.createContext("/unavailable",
                exchange -> respond(exchange, "temporarily unavailable",
                        503, null));
        server.createContext("/slow", exchange -> {
            try {
                Thread.sleep(800);
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                throw new IOException(
                        "slow handler interrupted", interrupted);
            }
            respond(exchange, "slow response", 200, null);
        });
        server.start();

        try {
            int port = server.getAddress().getPort();
            URI base = URI.create("http://127.0.0.1:" + port);

            HttpClient client = HttpClient.newBuilder()
                    .executor(httpExecutor)
                    .connectTimeout(Duration.ofSeconds(2))
                    .build();

            // Fan-out: start all independent requests before waiting for any.
            CompletableFuture<String> profile =
                    getText(client, parseExecutor, base.resolve("/profile"),
                            Duration.ofSeconds(4));
            CompletableFuture<String> orders =
                    getText(client, parseExecutor, base.resolve("/orders"),
                            Duration.ofSeconds(4));
            CompletableFuture<String> flags =
                    getText(client, parseExecutor, base.resolve("/flags"),
                            Duration.ofSeconds(4));

            // Fan-in: allOf signals completion; it does not collect the values.
            CompletableFuture<String> dashboard =
                    CompletableFuture.allOf(profile, orders, flags)
                            .thenApplyAsync(ignored ->
                                    profile.join() + " | " +
                                    orders.join() + " | " +
                                    flags.join(),
                                    parseExecutor);

            String result;
            try {
                result = dashboard.get(6, TimeUnit.SECONDS);
            } catch (ExecutionException | TimeoutException failure) {
                profile.cancel(true);
                orders.cancel(true);
                flags.cancel(true);
                throw failure;
            }

            System.out.println("dashboard: " + result);
            System.out.println("all three requests overlapped: " +
                    (allArrived.getCount() == 0));
            System.out.println("HTTP executor is dedicated: " +
                    client.executor().isPresent());
            System.out.println("HTTP executor queue capacity: " +
                    (httpExecutor.getQueue().remainingCapacity()
                            + httpExecutor.getQueue().size()));

            CompletableFuture<String> unavailable =
                    getText(client, parseExecutor,
                            base.resolve("/unavailable"),
                            Duration.ofSeconds(2));
            try {
                unavailable.get(3, TimeUnit.SECONDS);
                throw new AssertionError("HTTP 503 should fail the stage");
            } catch (ExecutionException expected) {
                System.out.println("non-2xx status rejected: " +
                        (rootCause(expected) instanceof IOException));
            }

            CompletableFuture<String> optional =
                    getText(client, parseExecutor,
                            base.resolve("/unavailable"),
                            Duration.ofSeconds(2))
                            .handleAsync((value, error) ->
                                    error == null ? value :
                                            "optional=unavailable",
                                    parseExecutor);
            System.out.println("optional failure fallback: " +
                    optional.get(3, TimeUnit.SECONDS));

            CompletableFuture<String> slow =
                    getText(client, parseExecutor, base.resolve("/slow"),
                            Duration.ofMillis(150));
            try {
                slow.get(3, TimeUnit.SECONDS);
                throw new AssertionError("request timeout should fail");
            } catch (ExecutionException expected) {
                System.out.println("request timeout observed: " +
                        (rootCause(expected) instanceof HttpTimeoutException));
            }
        } finally {
            server.stop(0);
            httpExecutor.shutdown();
            parseExecutor.shutdown();
            serverExecutor.shutdown();
            await(httpExecutor);
            await(parseExecutor);
            await(serverExecutor);
        }
        System.out.println("executors terminated: true");
    }

    private static void await(ExecutorService executor)
            throws InterruptedException {
        if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
            executor.shutdownNow();
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                        "executor did not terminate");
            }
        }
    }
}
~~~

Compile/run on JDK 17+:

~~~bash
javac --release 17 --add-modules jdk.httpserver CompletableFutureIoDemo.java
java --add-modules jdk.httpserver CompletableFutureIoDemo
~~~

**Verified stdout:**

~~~text
dashboard: profile=ada | orders=3 | flags=beta
all three requests overlapped: true
HTTP executor is dedicated: true
HTTP executor queue capacity: 32
non-2xx status rejected: true
optional failure fallback: optional=unavailable
request timeout observed: true
executors terminated: true
~~~

The three primary endpoints use a `CountDownLatch`: each handler waits until all three requests have arrived at the server. The line **`all three requests overlapped: true`** proves the program launched all three requests before waiting for results.

This example verifies fan-out/fan-in, status handling, timeouts, and executor lifecycle in a local environment. It does not measure production network speed and does not claim a 4/32 worker/queue configuration is optimal for all systems.

## 25. Java 8 Example: `CompletableFuture` with a Dedicated Executor for Multiple I/O Calls

Java 8 does not include `java.net.http.HttpClient`. However, `CompletableFuture.supplyAsync`, `allOf`, and `ExecutorService` have been available since Java 8. The right pattern is to submit blocking calls of an existing client/DAO to a dedicated executor.

The program below uses three local files to verify the API and result aggregation, fully compatible with Java 8. In a real application, `read` can be replaced with JDBC calls or a blocking HTTP client configured with timeouts.

Save file **`CompletableFutureJava8FileDemo.java`**:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class CompletableFutureJava8FileDemo {
    private static String read(Path path) {
        try {
            byte[] bytes = Files.readAllBytes(path);
            return new String(bytes, StandardCharsets.UTF_8);
        } catch (IOException failure) {
            throw new CompletionException(failure);
        }
    }

    public static void main(String[] args) throws Exception {
        Path directory = Files.createTempDirectory("cf-io-demo");
        Path profile = directory.resolve("profile.txt");
        Path orders = directory.resolve("orders.txt");
        Path flags = directory.resolve("flags.txt");
        Files.write(profile,
                "profile=ada".getBytes(StandardCharsets.UTF_8));
        Files.write(orders,
                "orders=3".getBytes(StandardCharsets.UTF_8));
        Files.write(flags,
                "flags=beta".getBytes(StandardCharsets.UTF_8));

        ExecutorService ioExecutor = Executors.newFixedThreadPool(3);
        try {
            CompletableFuture<String> profileFuture =
                    CompletableFuture.supplyAsync(
                            () -> read(profile), ioExecutor);
            CompletableFuture<String> ordersFuture =
                    CompletableFuture.supplyAsync(
                            () -> read(orders), ioExecutor);
            CompletableFuture<String> flagsFuture =
                    CompletableFuture.supplyAsync(
                            () -> read(flags), ioExecutor);

            String combined = CompletableFuture.allOf(
                    profileFuture, ordersFuture, flagsFuture)
                    .thenApply(ignored ->
                            profileFuture.join() + " | " +
                            ordersFuture.join() + " | " +
                            flagsFuture.join())
                    .get(5, TimeUnit.SECONDS);

            System.out.println("Java 8 I/O result: " + combined);
            System.out.println("all futures complete: " +
                    (profileFuture.isDone() &&
                     ordersFuture.isDone() &&
                     flagsFuture.isDone()));
        } finally {
            ioExecutor.shutdown();
            if (!ioExecutor.awaitTermination(5, TimeUnit.SECONDS)) {
                ioExecutor.shutdownNow();
                if (!ioExecutor.awaitTermination(5, TimeUnit.SECONDS)) {
                    throw new IllegalStateException(
                            "executor did not terminate");
                }
            }
            Files.deleteIfExists(profile);
            Files.deleteIfExists(orders);
            Files.deleteIfExists(flags);
            Files.deleteIfExists(directory);
        }
        System.out.println("Java 8 executor terminated: true");
    }
}
~~~

Compile/run with a modern JDK targeting Java 8:

~~~bash
javac --release 8 CompletableFutureJava8FileDemo.java
java CompletableFutureJava8FileDemo
~~~

On JDK 8 itself, invoke `javac`/`java` directly since `--release` was added in a later JDK.

**Verified stdout with `javac --release 8`:**

~~~text
Java 8 I/O result: profile=ada | orders=3 | flags=beta
all futures complete: true
Java 8 executor terminated: true
~~~

When replacing file I/O with JDBC or a blocking HTTP client:

~~~java
CompletableFuture<User> user =
        CompletableFuture.supplyAsync(
                () -> userRepository.loadUser(userId),
                ioExecutor);

CompletableFuture<List<Order>> orders =
        CompletableFuture.supplyAsync(
                () -> orderRepository.loadOrders(userId),
                ioExecutor);
~~~

This snippet assumes configured repositories and an executor. Each repository call must manage its connection/resources properly; never share a JDBC `Connection` concurrently across multiple futures. For a blocking HTTP client, configure connect/read timeouts on that client before submitting to the executor.

## 26. How Do Java 8 and Java 11+ Differ Here?

| Capability | Java 8 | Java 11+ |
| --- | --- | --- |
| `CompletableFuture` / `CompletionStage` | Yes | Yes |
| `supplyAsync` with `Executor` | Yes | Yes |
| `allOf` / `anyOf` | Yes | Yes |
| `thenCompose` / `thenCombine` / `handle` | Yes | Yes |
| Built-in JDK `HttpClient` | Not present | Since Java 11 |
| `HttpClient.sendAsync` | Not present | Since Java 11 |
| `HttpRequest.timeout` | Not present | Since Java 11 |
| `CompletableFuture.orTimeout` | Not present | Since Java 9 |
| `HttpClient.close` / `AutoCloseable` | Not present | Since Java 21 |

If your runtime is Java 8, select a client/driver supported on Java 8 and run blocking calls on a dedicated bounded executor. On Java 11+, `HttpClient.sendAsync` provides a JDK-native asynchronous HTTP API.

**Never compile `HttpClient` code and expect it to run on Java 8.** Separate modules/source sets per target JDK or use a transport abstraction so orchestration code does not depend on one specific HTTP API.

## 27. Context Propagation, Tracing, and Logging

An aggregated request often carries a correlation ID, trace/span, tenant ID, and deadline. When launching multiple futures, ensure context flows across stages:

- Attach trace context to HTTP headers on each outgoing request.
- Use framework-supported context propagation when callbacks switch threads.
- Pass request-scoped data via immutable objects or method parameters.
- Record metrics per dependency and for the aggregate.
- Never rely on `ThreadLocal` unless the framework guarantees context propagation.
- Never write tokens, cookies, secrets, or sensitive payloads to logs.

Track metrics per endpoint/dependency: request count/status, request latency/timeouts, retries/cancellations, queue depth/active workers, total fan-out/fan-in duration, and aggregate success/failure/partial-result counts.

An overall dashboard average may look fast while hiding one consistently slow dependency. Recording per-future latency reveals which source dominates tail latency.

## 28. Correctness Testing and Performance Testing

**Correctness tests:**

- All endpoints succeed.
- One endpoint returns 404/503.
- One endpoint times out.
- An optional source fails while the aggregate returns a valid fallback.
- Multiple futures complete in different orders.
- Empty responses, large bodies, or invalid JSON.
- Cancellation occurs while requests are in flight.
- Executor queue is full or executor has shut down.
- Aggregation never drops or mixes data across users/tenants.

**Concurrency testing:** use a local HTTP server, barriers/latches, or stubs to prove independent calls overlap in flight. Do not rely solely on wall-clock timing of a single run.

**Performance testing:** compare sequential vs. fan-out/fan-in using the same input, server/dependencies, timeouts, and load. Measure p50/p95/p99, throughput, error rate, queue depth, and memory. A local demo proving concurrency mechanics is not a production benchmark.

## 29. Common Mistakes When Combining Multiple I/O Calls

1. **Calling `get`/`join` after every `sendAsync`.** Serializes requests.
2. **Using the common pool for all async callbacks.** Unrelated workloads can contend.
3. **Omitting the executor on critical `thenApplyAsync`/`thenComposeAsync`.** Callbacks fall back to the default async executor.
4. **Creating a new `HttpClient` per request.** Loses connection reuse benefits.
5. **Creating a new `ExecutorService` per request.** Spawns threads and complicates lifecycle management.
6. **Shutting down the executor right after submission.** Callbacks still need the executor to complete.
7. **Using an unbounded queue with fast producers.** Backlog can grow and exhaust heap.
8. **Assuming a bounded executor queue limits in-flight HTTP requests.** Use a limiter/semaphore at the downstream boundary.
9. **Not setting a request timeout.** A hung dependency can stall the aggregate indefinitely.
10. **Confusing `connectTimeout` with request timeout.** They cover different scopes.
11. **Ignoring `statusCode`.** HTTP 503 can still complete normally at the transport level.
12. **Thinking `allOf` returns a list of results.** It returns `CompletableFuture<Void>`.
13. **Thinking `allOf` cancels siblings when one future fails.** Define an explicit cancellation policy.
14. **Using `exceptionally` returning `null` for all errors.** Masks failures and produces ambiguous data.
15. **Blocking inside callbacks on an I/O executor.** Starves workers.
16. **Blocking on child tasks inside the same small pool.** Can cause starvation/deadlock.
17. **Sharing mutable collections across callbacks.** Causes races or corrupted results.
18. **Unchecked response sizes.** Many large bodies in parallel create heap pressure.
19. **Failing to close streaming response bodies.** Leaks resources.
20. **Unbounded retries or retries without jitter.** Overwhelms degraded dependencies further.
21. **Assuming `cancel` stops remote server processing.** The server may already have processed the request.
22. **Retrying non-idempotent writes.** Can create duplicate side effects.
23. **Relying on `ThreadLocal` across async stages.** Context can be lost or mixed.
24. **Logging full requests/responses.** Risks leaking credentials or sensitive data.
25. **Testing only the happy path.** One failing dependency can break the aggregate.
26. **Using `CompletableFuture` just to wrap a trivial method.** Adds complexity with no benefit.
27. **Not measuring per-dependency tail latency.** One slow source can dominate dashboard latency.

## 30. Repeatable Implementation Workflow

1. List all I/O sources and the dependencies between them.
2. Separate required sources from optional ones.
3. Establish a sequential baseline to verify business output.
4. Choose transport APIs matching the JDK version.
5. Create a reusable `HttpClient` and lifecycle-managed executors.
6. Bound queue capacity, downstream concurrency, request timeouts, and overall deadline.
7. Launch independent requests before waiting.
8. Use `thenCompose` for dependent chains and `allOf`/`thenCombine` for fan-in.
9. Check HTTP statuses and parse responses on an appropriate executor.
10. Handle required/optional failures according to policy.
11. Define cancellation, retry, idempotency, and partial-result rules.
12. Test happy path, timeouts, 4xx/5xx, queue saturation, and shutdown.
13. Measure per-dependency and aggregate latency under load.
14. Increase worker/queue sizes only when metrics prove current bounds are the bottleneck.

## 31. Pre-Production Checklist

**Dependencies:** which requests are truly independent? Which steps depend on an earlier result?

**Executors:** who owns the executor? Is an executor explicitly passed to async callbacks? Are worker/queue bounds and rejection policies configured?

**Downstream:** are connection pools, rate limits, quotas, and concurrency limits respected? Are `Semaphore`s/bulkheads used where needed?

**Timeouts:** are connect timeout, request timeout, and overall deadline set? Do timeouts trigger cleanup/cancellation per policy?

**Failures:** are 4xx/5xx statuses classified? Are required and optional dependencies handled differently? Are error causes observable?

**Cancellation/Retries:** is cancellation understood as best-effort? Are side effects idempotent? Do retries use backoff, jitter, and max attempts?

**Resources:** are body streams closed? Are clients/executors closed by their owners? Are resources kept open until futures finish?

**Thread safety:** is context propagated properly? Is there any shared mutable state or concurrent use of a JDBC `Connection`?

**Observability:** are per-endpoint latency, aggregate latency, queue/rejection, and timeout/retry/cancel metrics collected?

**Testing:** are partial failures, error statuses, timeouts, concurrency overlap, overload, and shutdown tested?

## 32. Exercises and Answers

**1.** Which Java version introduced `CompletableFuture`?  
**Answer:** Java 8.

**2.** Which Java version introduced JDK `HttpClient`?  
**Answer:** Java 11.

**3.** What type does `sendAsync` return?  
**Answer:** `CompletableFuture<HttpResponse<T>>`.

**4.** Why create all three futures before calling `get`?  
**Answer:** To run independent requests concurrently instead of sequentially.

**5.** Does `allOf` return a `List` of results?  
**Answer:** No; it returns `CompletableFuture<Void>`. Read each future after `allOf` completes.

**6.** When should you use `thenCompose`?  
**Answer:** When the next step depends on the prior result and itself returns another stage/future.

**7.** Which pool do async methods without an `Executor` normally use?  
**Answer:** `ForkJoinPool.commonPool`.

**8.** Does `thenApply` always run on `HttpClient`'s configured executor?  
**Answer:** No; non-async callbacks may run on whichever thread completed the prior stage or on the caller thread.

**9.** Does HTTP 503 automatically cause `sendAsync` to fail exceptionally?  
**Answer:** Not necessarily; inspect `statusCode` and apply policy.

**10.** Does `allOf` automatically cancel sibling futures when one fails?  
**Answer:** No; implement an explicit cancellation policy if needed.

**11.** Does `CompletableFuture.cancel(true)` guarantee the remote server stops processing?  
**Answer:** No; `HttpClient` cancellation is best effort.

**12.** How do `connectTimeout` and `HttpRequest.timeout` differ?  
**Answer:** One bounds connection establishment; the other bounds the request/response exchange.

**13.** Why avoid unbounded queues?  
**Answer:** Backlogs can grow indefinitely and exhaust heap when producers outpace consumers.

**14.** Does a bounded executor queue limit in-flight HTTP requests?  
**Answer:** Not directly; use a `Semaphore`/rate limiter to cap downstream concurrency.

**15.** Can JDK `HttpClient` be used on Java 8?  
**Answer:** No; built-in `HttpClient` starts in Java 11. `CompletableFuture` can still pair with a Java 8-compatible blocking client.

## 33. Current Java Documentation

- **CompletableFuture (Java SE 26):** `allOf`/`anyOf`, default executor, cancellation, completion policies, and async methods: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CompletableFuture.html
- **CompletableFuture (Java SE 8):** baseline API compatible with Java 8: https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/CompletableFuture.html
- **HttpClient (Java SE 26):** `sendAsync`, connection reuse, body handlers, cancellation, and lifecycle: https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpClient.html
- **HttpClient.Builder (Java SE 26):** `executor` and `connectTimeout`: https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpClient.Builder.html
- **HttpRequest.Builder (Java SE 26):** request timeout: https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html
- **ExecutorService (Java SE 26):** `submit`, `shutdown`, `awaitTermination`, and task management: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ExecutorService.html
- **ThreadPoolExecutor (Java SE 26):** worker bounds, bounded/unbounded queues, and rejection policies: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html
- **Semaphore (Java SE 26):** limiting concurrent operations: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/Semaphore.html
- **Virtual Threads (Java SE 26):** blocking I/O, throughput, and CPU-bound limits: https://docs.oracle.com/en/java/javase/26/core/virtual-threads.html

**Versions and verification scope:** the HTTP program uses `HttpClient` from Java 11 and was compiled/run targeting Java 17. The Java 8 program uses `CompletableFuture`/`ExecutorService` with file I/O and was compiled/run with `javac --release 8`. Stdout outputs reflect actual local test execution, not production benchmarks. Executor sizes, queue capacities, timeouts, and concurrency limits in the examples are illustrative defaults; measure and tune against your real downstream services.

**Conclusion:** Launch independent I/O calls using `sendAsync` or `supplyAsync` with an explicit executor, combine them with `allOf`/`thenCombine`, and chain dependent steps with `thenCompose`. Set timeouts, bound load, classify errors, and manage lifecycles from the start so fan-out/fan-in operates safely under real traffic.