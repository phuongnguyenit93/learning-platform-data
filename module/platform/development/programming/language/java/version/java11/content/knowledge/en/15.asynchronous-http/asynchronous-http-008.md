# Distinguishing Connect Timeout, Request Timeout, and Business Deadlines in Asynchronous HTTP (Java 11+)

## 1. Problem: Three Time Limits That Do Not Replace One Another

When using `java.net.http.HttpClient`, an application may have to connect to a service, send a request, receive a response, parse content, call additional APIs, and decide whether to retry. Every step risks taking longer than desired. Since **Java 11**, the HTTP Client API supports two distinct timeout settings; in addition, applications typically need a **business deadline** spanning the *entire* workflow.

Three concepts:

1. **Connect timeout — limit for creating a new connection.** Set on `HttpClient.Builder.connectTimeout(Duration)`; takes effect only when the client actually needs to establish a new connection.
2. **Request timeout — limit for one HTTP request.** Set on `HttpRequest.Builder.timeout(Duration)`; applies to each individual request when calling `send` or `sendAsync`.
3. **Business deadline — latest time by which the entire job still has value.** Defined by the application, encompassing multiple HTTP requests, retries/backoff, response processing, data access, and non-HTTP steps. The Java HTTP Client **has no built-in configuration that automatically spans all of these steps**.

Imagine a lookup screen that must finish within at most 800 ms. It calls service A, parses JSON, and then calls service B. If each request has `timeout(700 ms)`, the application can still exceed 800 ms because the two requests run sequentially and additional processing takes time. An **end-to-end deadline** is the contract of the whole workflow, not a duplicate of a single request timeout.

~~~text
Workflow starts                          Business deadline
        |                                       |
        v                                       v
     Build/send request A ---> parse A ---> request B ---> save result
         |                         |
         |--- Request timeout A ---|
                                    |--- Request timeout B ---|
       |--- Connect timeout when opening new connection ---|
        <------ Total time must stay within deadline -------------->
~~~

The diagram is illustrative only: connect timeout can overlap within a request, and existing connections may not need a new connection. **Do not mechanically add** timeouts together as mandatory sequential phases.

## 2. Connect Timeout Belongs to `HttpClient`

API:

~~~java
HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .build();
~~~

This is an **illustrative snippet** requiring imports for `java.net.http.HttpClient` and `java.time.Duration`. When the client needs to create a new connection and cannot establish it within the configured limit, the API can report **`HttpConnectTimeoutException`**:

- With `client.send(...)`: the exception is thrown directly.
- With `client.sendAsync(...)`: the `CompletableFuture` can complete exceptionally with `HttpConnectTimeoutException` as the cause.
- If a pooled connection is reused, **`connectTimeout` has no effect** on that request because no new connection setup occurs.
- `HttpClient.Builder.connectTimeout` takes a **positive `Duration`**; zero and negative values throw `IllegalArgumentException`.
- `client.connectTimeout()` returns **`Optional<Duration>`**; `Optional.empty()` if unconfigured.

**Exact meaning:** connect timeout specifically protects the *new connection* setup phase. It is **not a limit on total time from send to body reception**, and is not guaranteed to be an independent "DNS timeout", "TLS timeout", or "read timeout" across every implementation. If the connection succeeds yet the server holds the request without responding, connect timeout is insufficient.

### Why Avoid Using a Fake Connection to Test Connect Timeout?

Connecting to a closed port may fail immediately with `ConnectException: Connection refused`, **not** necessarily waiting for the timeout. An unreachable IP may be rejected differently by routes, proxies, or firewalls. Do not write unit tests for `HttpConnectTimeoutException` by hardcoding an "unresponsive" public IP address.

For reliable testing, use a controlled **network fault injection/test environment**; the example in section 7 will only **print the connect-timeout configuration** and verify request timeout and business deadlines through a loopback server without fabricating a connect-timeout exception.

## 3. Request Timeout Belongs to `HttpRequest`

Each request can have its own time limit:

~~~java
HttpRequest quick = HttpRequest.newBuilder(uri)
        .timeout(Duration.ofMillis(250))
        .GET()
        .build();

HttpRequest slowAllowed = HttpRequest.newBuilder(uri)
        .timeout(Duration.ofSeconds(3))
        .GET()
        .build();
~~~

This is **illustrative code** requiring imports for `java.net.http.HttpRequest`, `java.time.Duration`, and a declared `URI uri`.

`HttpRequest.Builder.timeout(Duration)` has existed since **Java 11** and remains supported. Per the API, if the response is not received within the specified time, `send()` throws **`HttpTimeoutException`**, while `sendAsync()` completes the future exceptionally with `HttpTimeoutException` as the cause.

Points to remember:

- The limit belongs to the *request*, not a global timer variable on `HttpClient`. Two requests on the same client can have different timeouts.
- `request.timeout()` returns `Optional<Duration>`. Not setting a timeout means **no dedicated limit from that setting**; it does not mean the application cannot fail or cancel for other reasons.
- `Duration.ZERO` or negative durations are rejected with `IllegalArgumentException`.
- When sent over a reused connection, request timeout still applies even though connect timeout no longer takes effect.
- A timeout can fail the request after the server **has already received and processed** it. It is not confirmation of rollback and does not guarantee no side effects occurred.
- HTTP status 408 or 504 is an **HTTP response sent by a server/proxy**, whereas `HttpTimeoutException` is a **client-side failure to receive a response within the configured limit**. The two may require separate handling policies.

### How Far Does Request Timeout Reach?

The API documentation defines the limit for waiting on the response. In current built-in HTTP Client behavior, request timeout relates to acquiring a connection, receiving the response, and processing the response body via `BodySubscriber`, **but do not infer** that it acts as an immutable deadline for all application code executing afterward.

With `BodyHandlers.ofString()`/`ofByteArray()`, the handler accumulates the body into the result type before the future succeeds. However, with `BodyHandlers.ofInputStream()`, `ofLines()`, or `ofPublisher()`, the `HttpResponse` object can be returned once headers arrive while the body **is still being received or consumed**. Subsequent reading, parsing, file writing, or downstream processing in the application may require its own timeout.

**Do not confuse `request.timeout(Duration)` with a per-read timeout on every byte**. If business logic requires detecting a stalled stream, in addition to an overall deadline you must design idle timeouts/rate limits, size caps, and contract-compliant body cancellation/closing.

## 4. Business Deadlines Are Not Purely Part of the HTTP API

A **deadline** is a *final point in time*, not merely a duration. When a workflow starts, the application establishes a budget, for example:

~~~text
Initial budget: 800 ms
  |
  +-- call API A spent: 260 ms
  +-- parse/validate A spent: 80 ms
  |
  +-- remaining max: 460 ms for B and final steps
~~~

If only 460 ms remain when request B starts, do not reset the workflow to give "B a fresh 800 ms" and let the whole operation exceed its budget. A **static request timeout** has no idea how much time prior steps already consumed.

Practical pattern:

1. Record the deadline once when accepting the task.
2. Before each potentially blocking operation, compute **remaining time**.
3. If remaining time `<= 0`, do not start new tasks; transition to business timeout/fallback.
4. If time remains, set the new request's timeout to **min(per-attempt cap, remaining time)**, with a positive `Duration`.
5. Bound result-waiting and downstream work to the **same deadline**, without recreating a fresh deadline on every retry.
6. Upon expiration, stop scheduling subsequent steps, attempt to cancel pending requests, clean up resources, and return a timeout error/signal to the caller.

### Using a Monotonic Clock for Durations

`System.nanoTime()` is suitable for measuring elapsed durations and computing timeouts within one JVM process; do not use `System.currentTimeMillis()` to measure durations that must remain accurate against system clock adjustments.

~~~java
long deadlineNanos =
        System.nanoTime() + Duration.ofSeconds(2).toNanos();

long remainingNanos = deadlineNanos - System.nanoTime();
if (remainingNanos <= 0) {
    throw new TimeoutException("Business deadline exceeded");
}
~~~

This is **illustrative code**, requiring `Duration` and `TimeoutException` imports inside a method with appropriate `throws`/`catch`. `nanoTime()` represents relative elapsed differences, **not** a Unix timestamp; this style of deadline is meaningful **only within the same process** and must guard against overflow for very large durations. The example in section 7 uses short budgets and does not hit overflow.

If you need to **propagate deadlines across services**, use an explicit protocol convention (e.g., passing remaining budget or normalized deadline with clock-skew guards). Never send raw `System.nanoTime()` to another process because `nanoTime` origins are not shared across JVMs.

### Allocating Budget per Attempt

You can compute each new request's timeout as:

~~~text
requestLimit = min(
    maximumTimeForThisAttempt,
    businessDeadline - now
)
~~~

Example:

~~~java
static Duration selectRequestLimit(
        long deadlineNanos, Duration perAttemptCap)
        throws TimeoutException {
    long remaining = deadlineNanos - System.nanoTime();
    if (remaining <= 0) {
        throw new TimeoutException("No remaining business budget");
    }
    Duration left = Duration.ofNanos(remaining);
    return left.compareTo(perAttemptCap) < 0 ? left : perAttemptCap;
}
~~~

This is an **illustrative standalone helper method** requiring `Duration` and `TimeoutException` imports. The caller must pass a positive `perAttemptCap` and consider timer resolution and feasibility of tiny timeouts. If only 1 ms remains while a normal request needs 100 ms, it is usually better to fail fast than to send a request almost certain to expire.

Important: a **per-request** limit does not cover queue wait times, retry backoffs, or response parsing/usage. You must still check the deadline at other boundaries.

## 5. Distinguishing Errors in `sendAsync()`

In Java 11:

~~~java
CompletableFuture<HttpResponse<String>> pending =
        client.sendAsync(
                request,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
~~~

The snippet above illustrates initiation; it needs `client`, `request`, and imports. The future returns almost immediately while HTTP proceeds asynchronously. While the result is not ready, the caller can perform other work; however, `pending.join()` or `pending.get(...)` **can block the calling thread**.

If sending fails, `join()` typically throws `CompletionException` with the cause in `getCause()`. With `get()`, the wrapper is `ExecutionException`. Classify the **root cause**, not just the wrapper message.

| Scenario | Typical symptom | Handling layer |
| --- | --- | --- |
| New connection setup exceeds connect timeout | `HttpConnectTimeoutException` (subtype of `HttpTimeoutException`) | HTTP client, connection phase |
| Request exceeds request timeout | `HttpTimeoutException` | HTTP client, response-waiting phase |
| Calling `future.get(remaining, unit)` exceeds wait limit | Direct `TimeoutException` | Caller/workflow wait coordinator |
| `future.orTimeout(delay, unit)` triggers | Future completes exceptionally with `TimeoutException` | `CompletableFuture` / timeout composition |
| Request cancelled | `CancellationException` | Future/task cancellation mechanism |
| Connection reset, DNS failure, TLS error... | `IOException` or related type | Transport/HTTP runtime |
| HTTP 408/429/500/504 | `HttpResponse.statusCode()` | Server/proxy returned normal HTTP response |
| Body parse failure or validation error | Application parser/logic exception | Application layer, not automatically an HTTP timeout |

**Classification order in Java:**

~~~java
static String classify(Throwable cause) {
    if (cause instanceof HttpConnectTimeoutException) {
        return "CONNECT_TIMEOUT";
    }
    if (cause instanceof HttpTimeoutException) {
        return "REQUEST_TIMEOUT";
    }
    if (cause instanceof TimeoutException) {
        return "WORKFLOW_WAIT_TIMEOUT";
    }
    if (cause instanceof CancellationException) {
        return "CANCELLED";
    }
    return "OTHER_ERROR";
}
~~~

This is an **illustrative method** requiring imports for `java.net.http.HttpConnectTimeoutException`, `HttpTimeoutException`, and `java.util.concurrent.TimeoutException`/`CancellationException`. The connect-timeout type must be checked **before** `HttpTimeoutException` because it extends it. Recognize that timeouts from `orTimeout` can produce `TimeoutException` just like wait timeouts, yet the two origins have different semantics and ownership; distinguish them via execution context/metrics.

### Catch Example Using `join()`

~~~java
try {
    HttpResponse<String> response = pending.join();
    int status = response.statusCode();
    // Validate status, then process body per contract.
} catch (CompletionException e) {
    Throwable root = e.getCause();
    if (root instanceof HttpConnectTimeoutException) {
        // Could not establish a new connection within limit.
    } else if (root instanceof HttpTimeoutException) {
        // Request exceeded response wait limit.
    } else {
        // Other transport or processing error; do not force into timeout.
        throw e;
    }
}
~~~

This is an **illustrative snippet**, assuming `pending` was created elsewhere. Real code also needs to handle `CancellationException` and propagate errors back to the orchestration layer as specified. Do not treat every `CompletionException` as a timeout.

## 6. `get(timeout)`, `orTimeout`, and `HttpRequest.timeout` Are Not the Same

Differences that commonly cause bugs in asynchronous programming:

| API | What does it limit? | On expiration | Does it completely rollback/cancel HTTP? |
| --- | --- | --- | --- |
| `HttpClient.Builder.connectTimeout(d)` | Establishing a **new** connection | `HttpConnectTimeoutException` | No |
| `HttpRequest.Builder.timeout(d)` | Response wait time for **one request** | `HttpTimeoutException` | Does not roll back server work |
| `future.get(t, TimeUnit)` | Time **calling thread waits for future** | `TimeoutException` (direct) | **No**; future may keep running |
| `future.orTimeout(t, TimeUnit)` | Time for the **future to complete** | Completes exceptionally with `TimeoutException` | No guarantee of cancelling underlying I/O |
| Application-defined total deadline | Entire multi-step workflow | Error/fallback signal per business rules | Requires explicit cancel/cleanup design |

### Note on `CompletableFuture.orTimeout`

~~~java
pending.orTimeout(800, TimeUnit.MILLISECONDS);
~~~

This is **illustrative code**, requiring `TimeUnit` import. `orTimeout` (since Java 9) mutates **that exact future**: if it does not finish on time, it completes exceptionally with `TimeoutException`. The method **does not** create a new independent future; it returns the same `CompletableFuture`.

Important: exceptional completion of the future **does not mean the HTTP exchange was cancelled**. If `orTimeout` is called on the future returned by `sendAsync` and it already timed out, calling `cancel(true)` afterward can no longer transition an *incomplete* future to cancelled. Therefore, when you need to attempt releasing HTTP resources on a business timeout, manage the **original HTTP future** and a proper deadline/cancellation mechanism rather than relying solely on `orTimeout`.

### When Is `get(timeout)` Useful?

~~~java
try {
    HttpResponse<String> response =
            pending.get(500, TimeUnit.MILLISECONDS);
} catch (TimeoutException timeout) {
    pending.cancel(true); // Attempt to cancel HTTP exchange if still running.
    throw timeout;
}
~~~

This is **illustrative code**; `InterruptedException`/`ExecutionException` also need handling, and you must decide whether cancelling belongs to the caller. `get` only stops *the thread's wait*, not HTTP itself. `cancel(true)` on an incomplete future from the JDK HTTP Client attempts to cancel the HTTP exchange, though it **does not guarantee immediate stop**, nor does it guarantee the server never received the request.

In fully non-blocking pipelines, you can use a scheduler/deadline future and attach a cancel action to the original HTTP future. However, you must handle races among completion, cancellation, timeout signals, and streaming body management properly; never create separate per-step timers that reset the deadline.

## 7. Complete Java 11 Example: Three Timeout Layers on Asynchronous HTTP

The following example creates a loopback HTTP server using `jdk.httpserver`, requiring no Internet or tokens. There are two endpoints:

- `/fast` returns text `FAST` immediately.
- `/slow` sleeps about 1,200 ms before sending text `SLOW`.

One `HttpClient` configured with `connectTimeout = 2 seconds` is used for both endpoints. Then the program:

1. Sends `/slow` with a **150 ms request timeout**; waits on the future to receive `HttpTimeoutException`.
2. Opens a **shared 500 ms deadline** for a workflow consisting of `/fast` and `/slow`.
3. Both workflow requests have their own **3-second request timeout**, yet the second cannot wait past the remaining shared budget. The program awaits via `future.get(remaining, TimeUnit.NANOSECONDS)` and attempts to cancel the incomplete future once the business deadline expires.
4. Prints only deterministic outcomes; does not print actual elapsed milliseconds because thread scheduling and loopback networking are not hard real-time.

Create the file **AsyncTimeoutLayersDemo.java**:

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
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public class AsyncTimeoutLayersDemo {
    public static void main(String[] args) throws Exception {
        ExecutorService workers = Executors.newCachedThreadPool();
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        server.setExecutor(workers);
        server.createContext("/fast", e -> respond(e, "FAST"));
        server.createContext("/slow", e -> {
            try {
                Thread.sleep(1_200);
                respond(e, "SLOW");
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                e.close();
            } catch (IOException disconnected) {
                e.close();
            }
        });
        server.start();
        try {
            URI base = URI.create("http://127.0.0.1:"
                    + server.getAddress().getPort() + "/");
            HttpClient client = HttpClient.newBuilder()
                    .connectTimeout(Duration.ofSeconds(2))
                    .version(HttpClient.Version.HTTP_1_1)
                    .followRedirects(HttpClient.Redirect.NEVER)
                    .build();
            System.out.println("clientConnectTimeoutMs=" +
                    client.connectTimeout().orElseThrow().toMillis());

            HttpRequest shortRequest = HttpRequest.newBuilder(
                    base.resolve("slow"))
                    .timeout(Duration.ofMillis(150)).GET().build();
            System.out.println("requestTimeoutMs=" +
                    shortRequest.timeout().orElseThrow().toMillis());
            try {
                client.sendAsync(shortRequest,
                        HttpResponse.BodyHandlers.ofString(
                                StandardCharsets.UTF_8)).join();
                System.out.println("requestTimedOut=false");
            } catch (CompletionException e) {
                System.out.println("requestTimedOut=" +
                        (e.getCause() instanceof HttpTimeoutException));
            }

            Duration workflowBudget = Duration.ofMillis(500);
            long deadline = System.nanoTime() + workflowBudget.toNanos();
            System.out.println("workflowBudgetMs=" + workflowBudget.toMillis());

            HttpRequest fast = HttpRequest.newBuilder(base.resolve("fast"))
                    .timeout(Duration.ofSeconds(3)).GET().build();
            CompletableFuture<HttpResponse<String>> first =
                    client.sendAsync(fast,
                            HttpResponse.BodyHandlers.ofString(
                                    StandardCharsets.UTF_8));
            HttpResponse<String> firstResponse;
            try {
                firstResponse = awaitBefore(first, deadline);
            } finally {
                if (!first.isDone()) first.cancel(true);
            }
            System.out.println("firstStatus=" + firstResponse.statusCode());

            HttpRequest slow = HttpRequest.newBuilder(base.resolve("slow"))
                    .timeout(Duration.ofSeconds(3)).GET().build();
            CompletableFuture<HttpResponse<String>> second =
                    client.sendAsync(slow,
                            HttpResponse.BodyHandlers.ofString(
                                    StandardCharsets.UTF_8));
            try {
                awaitBefore(second, deadline);
                System.out.println("workflowTimedOut=false");
            } catch (TimeoutException expected) {
                System.out.println("workflowTimedOut=true");
            } finally {
                if (!second.isDone()) second.cancel(true);
            }
        } finally {
            server.stop(0);
            workers.shutdownNow();
        }
    }

    private static <T> T awaitBefore(
            CompletableFuture<T> future, long deadlineNanos)
            throws InterruptedException, ExecutionException, TimeoutException {
        long remaining = deadlineNanos - System.nanoTime();
        if (remaining <= 0) throw new TimeoutException("workflow expired");
        return future.get(remaining, TimeUnit.NANOSECONDS);
    }

    private static void respond(HttpExchange exchange, String content)
            throws IOException {
        byte[] bytes = content.getBytes(StandardCharsets.UTF_8);
        try {
            exchange.getResponseHeaders().set(
                    "Content-Type", "text/plain; charset=UTF-8");
            exchange.sendResponseHeaders(200, bytes.length);
            try (OutputStream out = exchange.getResponseBody()) {
                out.write(bytes);
            }
        } finally {
            exchange.close();
        }
    }
}
~~~

Compile/run with **JDK 11 or later having module `jdk.httpserver`**. Use `--release 11` when verifying on a newer JDK to enforce checking APIs and syntax available in Java 11:

~~~bash
javac --release 11 --add-modules jdk.httpserver AsyncTimeoutLayersDemo.java
java --add-modules jdk.httpserver AsyncTimeoutLayersDemo
~~~

**Verified stdout** with JDK 24 and `javac --release 11`:

~~~text
clientConnectTimeoutMs=2000
requestTimeoutMs=150
requestTimedOut=true
workflowBudgetMs=500
firstStatus=200
workflowTimedOut=true
~~~

### Reading Each Output Line

1. `clientConnectTimeoutMs=2000`: configuration value read from `HttpClient.connectTimeout()`. **No actual connect timeout is triggered** here, because connect errors depend on networking and routing.
2. `requestTimeoutMs=150`: `HttpRequest shortRequest` has its own timeout, independent of the 2,000 ms client connect timeout.
3. `requestTimedOut=true`: the `/slow` server sleeps about 1,200 ms, longer than the 150 ms request timeout. `sendAsync` completes the future exceptionally and `join()` wraps `HttpTimeoutException` inside `CompletionException`.
4. `workflowBudgetMs=500`: the deadline is computed **once** before the workflow starts; later steps use **the same `deadline` timestamp** and `System.nanoTime()` to compute remaining time.
5. `firstStatus=200`: `/fast` replies immediately, well within the shared deadline in the test environment.
6. `workflowTimedOut=true`: `/slow` has its own **3-second** request timeout, yet the workflow has less than 500 ms remaining. `awaitBefore` throws `TimeoutException` when the remaining budget runs out; `finally` attempts to cancel the running HTTP future.

**Stability level:** This is a timing-based simulation example. On heavily overloaded machines or loopback-restricted environments, even `/fast` might fail to finish within 500 ms. In production test suites, use controlled latency environments and appropriate margins; never assume schedulers are millisecond-exact.

**Example limitation:** `awaitBefore` uses `future.get(...)` to demonstrate the deadline clearly while printing stdout, so the demo thread **does block** while waiting even though requests are sent with `sendAsync`. Real async applications can replace this wait with a deadline signal coordinated via `CompletionStage`/executor while ensuring cancellation and cleanup of original HTTP futures. The server is a test fixture only, not a production HTTP server.

## 8. Combining Timeouts with Multiple Requests and Retries

Suppose the workflow budget is 1,000 ms:

~~~text
t=0         1,000 ms deadline starts
t=200       Request A succeeds
t=300       Validate/parse A completes
t=450       Request B attempt 1 fails with retryable error
t=650       Backoff completes
t=650       Only 350 ms left before deadline
t=1,000     Deadline expires; must not wait on B past this point
~~~

If each attempt of B is given a 700 ms timeout, the last attempt can exceed the overall budget. The right way is to **recompute remaining time before starting each attempt**, then pick:

~~~java
Duration remaining = Duration.ofNanos(deadlineNanos - System.nanoTime());
if (remaining.isZero() || remaining.isNegative()) {
    throw new TimeoutException("business deadline reached");
}
Duration perAttemptMax = Duration.ofMillis(700);
Duration requestLimit = remaining.compareTo(perAttemptMax) < 0
        ? remaining : perAttemptMax;

HttpRequest nextAttempt = HttpRequest.newBuilder(uri)
        .timeout(requestLimit)
        .GET().build();
~~~

This is an **illustrative code snippet** requiring valid imports and `deadlineNanos`/`uri` variables. In production, account for timer resolution, request preparation time, thread scheduling, body streaming, and keeping the overall deadline constant across retries. If you need reserve time for validation, leave a buffer before budget expiration.

### Retries Are Not the Default Answer to Timeouts

After a timeout, the server may already have finished processing a POST while the client missed the response. Arbitrarily resending a POST can cause duplicate side effects such as creating orders/transactions twice. Endpoint contracts need idempotency, idempotency keys, transaction status checks, or deliberately designed retry policies.

For GETs without side effects, retries still require attempt caps and backoff/jitter to avoid overloading an already struggling service. **Never reset the business deadline on retry**.

### Parallel Requests

If A and B are independent, they can be sent concurrently with `sendAsync` and combined with `CompletableFuture.allOf(...)`. Yet `allOf` only tracks future completion; it **does not enforce a business deadline**. When the overall timeout triggers, manage the **list of original HTTP futures** to attempt cancelling unfinished requests, clean up streaming bodies, and report the proper cause.

Do not calculate "total timeout = A.timeout + B.timeout" for two parallel requests; total duration also depends on dispatch time, queueing, network speed, result processing, and other factors.

## 9. Cancellation Does Not Mean Stopping the Server Immediately

In the standard Java HTTP Client implementation, a `CompletableFuture` returned by `sendAsync` can be cancelled with `cancel(true)` when **incomplete**. The JDK attempts to cancel the HTTP exchange and free resources, **but instant cancellation is not guaranteed**: the request may already have been sent, the server may still be processing it, and connections may be cleaned up only asynchronously.

- With HTTP/1.1, cancellation attempts may abruptly close the underlying connection.
- With HTTP/2, cancellation attempts may reset the stream.
- `cancel(true)` is not a server-side transaction rollback. If the request mutates data, design idempotency and status verification mechanisms.
- Even after the future is cancelled, application-layer callbacks or resources may still require separate cleanup.
- When using `BodyHandlers.ofInputStream()` or `ofPublisher()`, **the future may already have completed after receiving headers while the body is still being consumed**; cancelling an already-completed future does not replace closing the `InputStream` or cancelling `Flow.Subscription`.

For business deadlines, the right mental model is **"stop using late results + request cancelling background work + release resources"**, rather than "timeout guarantees the server stopped executing".

### Avoid Accidentally Cancelling a Shared Resource

`HttpClient` is typically reused across many requests and may share a connection pool. When one workflow times out, do not arbitrarily shut down the entire shared client; that can break valid requests from other callers. Manage cancellation **per request/stream** with clear ownership. In Java 11, `HttpClient` has no `AutoCloseable` contract as newer JDKs do; never write `try (HttpClient client = ...)` in code that must run on `--release 11`.

## 10. Streaming Body Lifecycles and Total Deadlines

`HttpResponse<T>` does not mean the body always has all data ready immediately. Depending on `BodyHandler<T>`:

| Handler | `T` | Relationship with deadline |
| --- | --- | --- |
| `BodyHandlers.ofString(UTF_8)` | `String` | Accumulates body into a string before the response future completes normally |
| `BodyHandlers.ofByteArray()` | `byte[]` | Waits for body bytes; requires RAM size limits |
| `BodyHandlers.ofFile(path)` | `Path` | Writes body to file; requires handling partial files on timeout |
| `BodyHandlers.ofInputStream()` | `InputStream` | Response can be created early; subsequent stream reading needs deadlines and resource closing |
| `BodyHandlers.ofPublisher()` | `Flow.Publisher<List<ByteBuffer>>` | Subscriber must `request(n)`/`cancel()` and finish per policy |
| `BodyHandlers.ofLines()` | `Stream<String>` | Consume stream and close; do not assume content is complete upon receiving response |

When business logic must read the entire body within a deadline, you must manage **the phase after `HttpResponse` is already available**. Setting only a request timeout and then parsing or writing files unboundedly can still violate the end-to-end deadline.

In particular, do not run a multi-second `thenApply(response -> parseLargeJson(response.body()))` callback without accounting for it in the deadline. Which thread executes it and when depends on the completion chain/executor; bound CPU, memory, and parser duration as needed.

## 11. Timing Observability: Which Metrics and Logs Are Useful?

An asynchronous HTTP request can benefit from separate metrics:

- **Connect failures / connect timeouts:** was a new connection opened, `HttpConnectTimeoutException` or another connection error?
- **Request timeout:** request duration while waiting for response, `HttpTimeoutException`.
- **Business timeout:** initial deadline, remaining budget before steps, step active at expiration.
- **HTTP status:** 2xx/4xx/5xx codes returned (not a substitute for exceptions).
- **Cancellation attempted/completed:** whether code requested cancelling future/subscription; do not infer server stopped.
- **Streaming body completion:** actual bytes received, EOF/`onComplete` timestamp, errors/cancellations while receiving.
- **Retry:** attempt index, backoff, retry cause, remaining deadline.
- **Tail latency:** latency percentiles such as p95/p99 by endpoint and outcome.

Never put tokens, `Authorization` headers, cookies, secrets, or URIs containing credentials into logs. For correlation, use safe request IDs and structured logging, avoiding printing full sensitive request/response bodies.

### Distinguishing Exceptions in Telemetry

With `sendAsync`, when calling `join()`, inspect `getCause()` on `CompletionException`. With `future.get(...)`, inspect `getCause()` on `ExecutionException`. With `get(timeout, unit)`, `TimeoutException` itself **may be the waiting caller's timeout**, not an `HttpTimeoutException` emitted by the HTTP client.

Do not measure or classify latency by parsing `e.getMessage()`; use exception types and a monotonic clock. When a `Future` is cancelled, classify `CancellationException` separately.

## 12. Common Practical Mistakes

| Misconception / mistake | Consequence | Correct approach |
| --- | --- | --- |
| "`connectTimeout` = total API wait time." | Connection can finish while response hangs | Set request timeout and overall deadline |
| "Reused connections still hit connect timeout." | Misunderstands configuration scope | Connect timeout applies only when opening a new connection |
| "Each call's request timeout is the workflow deadline." | Sequential requests exceed SLO | Create deadline once and compute remaining time |
| "`sendAsync` means nothing blocks anywhere." | `join`/`get`/downstream blocking still waits | Separate async send from awaiting/processing |
| "`orTimeout` definitely cancels underlying HTTP." | May only complete the future exceptionally | Manage cancellation/cleanup of original HTTP future |
| "`future.get(timeout)` cancels the future." | Future can continue completing | Explicitly decide `cancel(true)` upon expiration |
| "`request.timeout(Duration.ZERO)` means no waiting limit." | Throws `IllegalArgumentException` | Positive Duration or omit |
| "HTTP 504 is `HttpTimeoutException`." | Two separate error layers | Inspect status and exceptions separately |
| "All connect failures are connect timeouts." | Connection refused/DNS/TLS can fail quickly | Classify `IOException` properly |
| "`HttpConnectTimeoutException` is not a request timeout." | It extends `HttpTimeoutException` | Catch subtype first |
| "Timeout proves a POST did not execute." | Retries risk duplicate transactions | Use idempotency/status lookup |
| "Once timed out, response stream can be ignored." | Leaks connections/resources | Close stream or cancel subscription |
| "`request.timeout` bounds all parsing/DB calls." | Post-HTTP work can still take long | Overall deadline must cover downstream work |
| "Every retry resets the full budget." | Workflow extends indefinitely | Maintain one shared deadline |
| "Closing shared `HttpClient` when one call expires." | Breaks other callers' requests | Cancel per request, manage ownership |
| "Timeouts are always exact to the millisecond." | Schedulers/networks introduce jitter | Build buffer into budget and load-test |
| "With request timeout, no byte budget is needed." | Huge responses still exhaust RAM | Bound bytes/streaming/cancellation |
| "Using `System.currentTimeMillis()` for accurate intervals." | Wall clock can jump | Use `System.nanoTime()` within the same JVM |
| "Passing raw `nanoTime()` to another server." | `nanoTime` origins are not shared | Pass remaining budget or normalized deadline |

## 13. Checklist for Designing Deadline-Aware Asynchronous HTTP

1. **Business target:** how quickly must the workflow return a result/fallback? Is there a clear SLO?
2. **Client:** is `connectTimeout` positive and tuned for new connections and proxy/TLS policies?
3. **Request:** does each `HttpRequest` have a reasonable `timeout(Duration)`? At the start of each attempt, do you take `min(cap, remaining)`?
4. **Shared deadline:** is it recorded once and propagated across steps, retries, and downstream processing?
5. **Monotonic:** is remaining time measured via `System.nanoTime()` or an appropriate clock, avoiding wall-clock jumps?
6. **Async future:** are HTTP timeouts distinguished from `get(timeout)`/`orTimeout`/`join()` and future outcomes understood?
7. **Exceptions:** are `HttpConnectTimeoutException`, `HttpTimeoutException`, `TimeoutException`, `CancellationException`, and HTTP 408/504 distinguished?
8. **Cancellation:** on expiration, do you attempt to cancel still-running original HTTP futures without expecting server rollback?
9. **Streaming bodies:** are bodies read/closed/cancelled after headers, with byte limits, idle checks, and downstream bounds?
10. **Retries:** are attempt limits and backoff bounded, avoiding duplicate side effects on POST timeouts?
11. **Concurrency:** if a workflow calls multiple APIs in parallel, do they share a deadline and cancel expired branches without impacting unrelated requests?
12. **Observability:** are timeout types, step, elapsed/remaining time, and metrics recorded without logging sensitive data?
13. **Java compatibility:** does the code use APIs present in Java 11, avoiding direct `HttpClient.close()` in code targeting `--release 11`?
14. **Testing:** are fast/slow requests, cancellation, future failures, streaming bodies, and multi-step deadlines tested against a controlled server?

**Conclusion:** `HttpClient.connectTimeout` protects only the **new connection creation step**; `HttpRequest.timeout` protects **one HTTP request**; and the **business deadline** constrains the **entire workflow chain**, typically coordinated via remaining budgets, future timeouts/cancellations, and resource cleanup. The three limits work together rather than replacing one another.

## Official References (Still Applicable)

- [Oracle Java SE 11 — `HttpClient.Builder`](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.Builder.html): `connectTimeout(Duration)` for new connections.
- [Oracle Java SE 11 — `HttpRequest.Builder`](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html): `timeout(Duration)` for a single request.
- [Oracle Java SE 11 — `HttpTimeoutException`](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpTimeoutException.html): request timeout.
- [Oracle Java SE 11 — `HttpConnectTimeoutException`](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpConnectTimeoutException.html): connect timeout, a subtype of `HttpTimeoutException`.
- [Oracle Java SE 11 — `CompletableFuture`](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/concurrent/CompletableFuture.html): `get(timeout, unit)`, `orTimeout`, `cancel`, `CompletionException`.
- [Oracle Java SE 25 — `HttpClient.Builder`](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/HttpClient.Builder.html): current connect timeout and connection reuse contract.
- [Oracle Java SE 25 — `HttpRequest.Builder`](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html): request timeout contract.
- [Oracle Java SE 25 — `HttpClient`](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/HttpClient.html): `sendAsync`, completion, best-effort cancel, response streaming.
- [Oracle Java SE 25 — `CompletableFuture`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CompletableFuture.html): `get(timeout)`/`orTimeout` and future states.
- [Oracle Java SE 11 — module `jdk.httpserver`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.httpserver/module-summary.html): loopback HTTP test server for examples.

This lesson focuses on standard APIs supported from Java 11 through current JDKs; it avoids the incubator HTTP Client, avoids confusing HTTP timeouts with business deadlines, and avoids relying on "guaranteed cancellation" behaviors the library does not promise.