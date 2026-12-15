# Managing the Lifecycle of `java.net.http.HttpClient` Across JDKs and Modern Applications

## 1. Why Does the HTTP Client Lifecycle Matter?

`java.net.http.HttpClient` is the official HTTP client in the `java.net.http` module starting in Java 11. A single client can send many synchronous (`send`) and asynchronous (`sendAsync`) requests; once built, the client's configuration is immutable. The client may manage resources such as connections, buffers, and background I/O work. Therefore, creating clients, reusing them, closing response bodies, and shutting down the application must be designed around **the target JDK version** and **resource ownership boundaries**.

The practical question is not just "should I call `close()`?" but includes:

- Is the client shared across the application or created per task?
- Is the target JDK 11/17 or 21 and later?
- Are there unfinished requests and response streams?
- Who created the executor, and who is responsible for stopping it?
- Is the application shutting down, or is only one request finishing?
- Is a framework managing beans/services, or is plain Java code managing them directly?

**Overarching principle:** consistently reuse clients when sharing configuration, manage lifecycles at the application/service scope, handle response bodies properly, and call only shutdown methods that actually exist on the target JDK. The knowledge in this lesson remains applicable on modern JDKs; differences across JDKs are stated explicitly so newer APIs are not mistakenly applied to Java 11.

## 2. Differences by JDK Version: The Decision Point

| Target JDK | Does `HttpClient` implement `AutoCloseable`? | Has `close()`/`shutdown()`/`awaitTermination()`? | Strategy |
| --- | --- | --- | --- |
| **Java 11** | No | No | Create and reuse client for the service/app lifecycle; close/consume body streams; manage app-created executors yourself; do not call nonexistent shutdown methods |
| **Java 17** | No | No | Same API contract group as Java 11; do not assume Java 17 has `HttpClient.close()` |
| **Java 21** | Yes | Yes | Can use `try-with-resources` for short-lived scoped clients, or `close`/`shutdown` when the app exits; note that closing waits for active requests/bodies |
| **Java 25 and newer JDKs with corresponding API** | Yes | Yes | Explicit lifecycle management; choose graceful shutdown, bounded waits, and cancellation per system requirements |

According to the Java SE 21 documentation, `close()`, `shutdown()`, `shutdownNow()`, `awaitTermination(Duration)`, and `isTerminated()` were added in **Java 21**; from that version on, `HttpClient` implements `AutoCloseable`. On Java 11 and 17, those methods **are not part of the API**, so code like the following **does not compile with `--release 11`**:

```java
// JDK 21+ only, DO NOT use when compiling with --release 11.
try (HttpClient client = HttpClient.newHttpClient()) {
    // ...
}
```

If maintaining a system running on Java 11, **do not suggest "just call `client.close()`."** When upgrading to JDK 21+, review real lifecycle changes against the current Javadoc instead of guessing that all JDKs behave identically.

## 3. A Client Is Not Synonymous with One Request

`HttpClient` and `HttpRequest` have different roles:

- **`HttpClient`**: holds shared configuration (preferred HTTP version, redirect policy, proxy, SSL, authenticator, executor, connect timeout); can send many requests. Configuration is locked after `build()`.
- **`HttpRequest`**: describes one specific request: URL, method, headers, request timeout, request body. The request object is built via a builder and can then be sent through a client.
- **`HttpResponse<T>`**: represents the result for one request. The `BodyHandler<T>` type determines whether the response body goes into a `String`, file, `InputStream`, stream of lines, or publisher.
- **`CompletableFuture<HttpResponse<T>>`**: represents an asynchronous result, not a second client. When the workflow finishes, response resources must still be handled.

**Recommendation for multiple requests sharing the same policy:** use a shared client with a sufficiently long lifecycle (or a small set of clients corresponding to independent configurations), rather than creating a new client after every HTTP call. The Javadoc emphasizes that clients support sharing resources across requests. Creating clients repeatedly can reduce connection reuse opportunities and increase resource costs; exact impact depends on configuration, load, and JDK, and should be measured in the real environment.

A client can be used concurrently from multiple threads for requests; do not treat it as a "single-use object." You do not mutate a built `HttpClient` by calling the builder again: if you want a different configuration, create a different client with its own ownership policy.

## 4. Choosing Ownership Scope in an Application

### 4.1. Long-Lived Service or Application

Suitable for REST backends, workers, and programs making many outbound calls.

```java
import java.net.http.HttpClient;
import java.time.Duration;

public final class SharedHttpClient {
    private static final HttpClient CLIENT = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

    private SharedHttpClient() {}

    public static HttpClient get() {
        return CLIENT;
    }
}
```

This is a **valid Java 11 class**, though without `main`. When configuration is tightly bound to the application, using a shared instance like this is a simple option. With dependency injection (DI), you should usually create a single `HttpClient` bean/service and inject it into components that need it, rather than using a global static field if the app needs testing or configuration swapping.

Do not create a separate client inside every business method just to send one request. Nor must every system have only *one* client: you may need distinct clients for independent TLS, proxy, authenticator, or timeout/configuration policies.

### 4.2. Short-Lived CLI or Bounded Task

On **JDK 21+**, a client exclusively owned within a block of work can be closed via `try-with-resources`. On **JDK 11**, `HttpClient` does not support this pattern; CLI programs typically exit with the JVM process, yet must still wait for their tasks to complete and close any body streams/files/executors managed by the application.

Crucially: **do not rely on "the process will eventually exit" as a solution for long-running servers**. On servers, there must be policies for completing/cancelling requests and owning other resources.

### 4.3. Frameworks and Bean-Managed Applications

With DI frameworks, prefer keeping configuration centralized, creating the client when the module/service initializes, and managing resource release on container shutdown within the JDK's capabilities:

- Java 11/17: do not declare a callback calling `HttpClient.close`; application callbacks can stop accepting new work, await requests, close response resources, and handle executors **owned by the application**.
- Java 21+: register a client-closing callback only when the bean **actually owns the client**. If the client is owned by the framework or another module, do not close it from an arbitrary consumer.
- A long-lived service must not close a shared client every time one business request completes; doing so disrupts other requests sharing that client.
- In tests, if you need to create a dedicated client and alter TLS/authorization/timeouts per test, manage ownership and teardown separately to avoid interfering with shared production clients.

Do not apply the exact same lifecycle assumptions to both the JDK's `java.net.http.HttpClient` and third-party HTTP clients; they have different closing APIs and ownership models.

## 5. Complete Java 11 Program: Reusing the Client Without Calling New Shutdown APIs

The program below illustrates lifecycle **without needing a network**: it creates the client once, reuses it across request constructions, and prints configuration info. Save the code to **`HttpClientLifecycle11Demo.java`**:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.time.Duration;

public class HttpClientLifecycle11Demo {
    private static final HttpClient CLIENT = HttpClient.newBuilder()
            .version(HttpClient.Version.HTTP_1_1)
            .followRedirects(HttpClient.Redirect.NEVER)
            .connectTimeout(Duration.ofSeconds(3))
            .build();

    static HttpClient sharedClient() {
        return CLIENT;
    }

    static HttpRequest buildRequest(String url) {
        return HttpRequest.newBuilder(URI.create(url))
                .timeout(Duration.ofSeconds(5))
                .GET()
                .build();
    }

    public static void main(String[] args) {
        HttpClient first = sharedClient();
        HttpClient second = sharedClient();
        HttpRequest request = buildRequest(
                "https://example.com/api");

        System.out.println("Same client: " + (first == second));
        System.out.println("HTTP version: " + first.version());
        System.out.println("Redirects: " + first.followRedirects());
        System.out.println("Connect timeout seconds: "
                + first.connectTimeout().orElseThrow().getSeconds());
        System.out.println("Request timeout seconds: "
                + request.timeout().orElseThrow().getSeconds());
        System.out.println("Request method: " + request.method());
    }
}
```

Compile with JDK 11 (or a newer JDK supporting target 11):

```bash
javac --release 11 -encoding UTF-8 HttpClientLifecycle11Demo.java
java HttpClientLifecycle11Demo
```

**Deterministic output:**

```text
Same client: true
HTTP version: HTTP_1_1
Redirects: NEVER
Connect timeout seconds: 3
Request timeout seconds: 5
Request method: GET
```

This is a complete runnable program that **sends no HTTP requests**, so it needs no Internet access, external server, or live data. In a real application, `sharedClient()` is used to send many different `HttpRequest` instances via `send` or `sendAsync`.

**Key point:** `--release 11` code does not call `close`, `shutdown`, or `awaitTermination` on the client because those APIs do not exist in Java 11. Not having those methods does not mean you can ignore response resources or executors created by the application itself.

## 6. Response Body Lifecycle Is Often Just as Important as Client Lifecycle

Although many `BodyHandler` forms return a fully collected body, others return a resource that must be consumed or closed:

| `BodyHandler` | Body Value | What Must Be Managed |
| --- | --- | --- |
| `BodyHandlers.ofString()` | `String` | Entire body content is collected into memory; cap response size per requirements |
| `BodyHandlers.ofByteArray()` | `byte[]` | All bytes are held on the heap; be cautious with large responses |
| `BodyHandlers.ofFile(path)` | `Path` | Response is written to a file; manage outcome/file per data lifecycle |
| `BodyHandlers.ofInputStream()` | `InputStream` | **Read to EOF or close stream**; never leave streams dangling open |
| `BodyHandlers.ofLines()` | `Stream<String>` | Close stream via `try-with-resources`; terminal operation must run per contract |
| `BodyHandlers.ofPublisher()` | `Publisher<List<ByteBuffer>>` | Subscribe and request data / cancel when stopping; manage backpressure |

Modern JDK Javadocs note that failing to read completely, close, or cancel streams/subscriptions can **prevent graceful shutdown**. The underlying resource risk also requires attention on JDK 11.

### 6.1. Example of Handling `InputStream` Properly

**Java 11 snippet; requires declaring a valid URL and handling `IOException`/`InterruptedException` inside a method:**

```java
HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://example.com/data")).GET().build();

HttpResponse<InputStream> response = client.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

try (InputStream body = response.body()) {
    byte[] buffer = new byte[8192];
    while (body.read(buffer) != -1) {
        // Process each chunk; avoids buffering the entire body automatically.
    }
}
```

Required imports: `java.net.URI`, `java.net.http.HttpRequest`, `java.net.http.HttpResponse`, and `java.io.InputStream`; `client` is an `HttpClient` supplied by the caller or DI. This snippet is **not a complete program** and will not run without configuring a real endpoint. When you cannot finish reading, you still must **close the body stream** so the application does not retain unneeded resources. Closing may affect connection reuse depending on the protocol and exchange state; never promise that a connection is always reused.

When retrieving the body as `Stream<String>` from `ofLines()`, use `try (Stream<String> lines = response.body()) { ... }` following the same principle. With `ofPublisher()`, design subscriptions properly and do not treat "received `HttpResponse`" as having finished consuming the content.

### 6.2. Do Not Forget Timeouts, Backpressure, and Body Limits

A long-lived client can accumulate pending requests if load is unmanaged:

- `connectTimeout` on the client limits the connection-establishment phase (per API contract); it is not a timeout covering all request processing.
- `HttpRequest.Builder.timeout(Duration)` limits request execution time per API contract; define business-level deadlines and verify streaming-body behavior.
- `BodyHandlers.ofString` or `ofByteArray` holds content in memory: unsuitable for large/unbounded payloads. Use streaming or file output, and enforce size limits in the application.
- Bound concurrency/in-flight requests to downstream capacity; use semaphores, bounded queues, or equivalent governance. Reusing a client does **not** mean the client knows your system's business limits.

## 7. Executors: Distinguishing Ownership and Shutdown

`HttpClient.Builder.executor(Executor)` lets you supply a custom executor. That is a **separate resource** from `HttpClient` itself.

```java
ExecutorService executor = Executors.newFixedThreadPool(4);
HttpClient client = HttpClient.newBuilder()
        .executor(executor)
        .build();
```

This is a **Java 11 snippet**, requiring imports for `java.util.concurrent.ExecutorService`, `java.util.concurrent.Executors`, and `java.net.http.HttpClient`. It does not close resources and is not a complete program.

If the application **creates and owns** this executor, the application must plan `executor.shutdown()` and await completion according to its actual lifecycle. **Do not shut down the executor immediately after calling `sendAsync`** if related tasks still need it. Nor should you shut down an executor shared by multiple modules unless you are the designated owner.

On Java 11/17, `HttpClient` lacks `close()`, yet `ExecutorService` still has `shutdown()` and `awaitTermination(...)`. Do not mistake `executor.shutdown()` for an API that closes the entire HTTP client or its entire connection pool. When a client uses the default executor and `client.executor()` returns `Optional.empty()`, you do not have an owned executor to shut down via that API.

Reasonable shutdown pattern for an application-owned executor:

1. Stop accepting new HTTP tasks.
2. Wait for or cancel `sendAsync` tasks within an appropriate deadline, and process/close held response bodies.
3. Once executor-dependent work finishes, shut down the **application-owned executor** and await with a bounded timeout.
4. If tasks still have not finished, apply your error/cancellation policy and log appropriately; `shutdownNow()` on `ExecutorService` is an attempted stop, not a guarantee every task will terminate.
5. Ensure logging, metrics, callbacks, and other modules do not keep sending requests through the client past the stop point.

Do not rely on default threads being daemon or non-daemon to define shutdown policies, as implementation details and environments can vary.

## 8. Java 21+: Closing the Client Deliberately

**This section applies only to JDK 21 and later. Do not compile with `javac --release 11`.**

Starting in Java 21, `HttpClient` implements `AutoCloseable` and provides:

| Method | Semantics |
| --- | --- |
| `close()` | Initiates graceful shutdown, accepts no new requests, and **waits** for operations of prior requests to complete/terminate |
| `shutdown()` | Initiates graceful shutdown **without waiting**; new requests are rejected |
| `awaitTermination(Duration)` | Bounded wait after a stop request; returns `true` if terminated, `false` if time expired |
| `shutdownNow()` | Attempts immediate stop; does not guarantee instant termination or that every task is notified |
| `isTerminated()` | Indicates whether all operations have completed after shutdown |

Shutdown methods **do not replace** consuming/closing response bodies. Per the Java 21+ Javadoc, an unread/unclosed `InputStream`/`Stream<String>` body or stalled publisher/subscriber can cause graceful shutdown to wait indefinitely or fail to complete.

### 8.1. Short-Lived Client with Clear Ownership

**JDK 21+ example**, sending no requests:

```java
import java.net.http.HttpClient;

public class ShortLivedClient21Demo {
    public static void main(String[] args) {
        try (HttpClient client = HttpClient.newHttpClient()) {
            System.out.println("Client created");
        }
        System.out.println("Client closed");
    }
}
```

Compile/run on JDK 21+:

```bash
javac --release 21 ShortLivedClient21Demo.java
java ShortLivedClient21Demo
```

Output:

```text
Client created
Client closed
```

Use this pattern only when the client **is owned by that block**; never use `try-with-resources` to close a shared singleton/bean client in the middle of the application's lifetime.

### 8.2. Bounded Waiting Before Force Stopping

When an application has a shutdown deadline, you usually **do not want to block indefinitely** on `close()` alone. You can shut down progressively:

```java
// JDK 21+ snippet; requires java.time.Duration and HttpClient.
client.shutdown();
if (!client.awaitTermination(Duration.ofSeconds(5))) {
    client.shutdownNow();
    if (!client.awaitTermination(Duration.ofSeconds(2))) {
        System.err.println("HTTP client still not terminated");
    }
}
```

This is a **snippet**, not a standalone program. `awaitTermination` can throw `InterruptedException`, so handle interrupts inside lifecycle hooks (usually restoring the interrupt flag if caught and not rethrown). `shutdownNow` is **best effort**, not an absolute guarantee that every request stops immediately.

`close()` can wait on running operations; if interrupted, the Java 21 API docs describe that it may attempt a fast stop and then keep waiting. Therefore, choose your shutdown mechanism based on operational needs rather than casually calling blocking `close()` on an event loop or a short-deadline thread.

## 9. Asynchronous Requests, Cancellation, and Graceful Shutdown

`sendAsync` returns `CompletableFuture<HttpResponse<T>>`. The lifecycle of an async request spans: initiation → I/O → response body processing → downstream tasks → success/failure/cancel. **Do not confuse completing a `CompletableFuture` you wrapped externally with all underlying network resources being freed immediately.**

An appropriate management approach:

- Track in-flight request counts, timeouts, failures, and cancellation rates.
- Reject incoming new requests when shutdown begins.
- Await prior requests up to a deadline, then cancel requests no longer needed.
- On newer JDKs, invoke client shutdown after handling response streams/cancellations; on JDK 11, there is no analogous client close method.
- For failed requests, never retry indefinitely; weigh idempotency and exponential backoff. Retries should halt during shutdown.

**Distinguishing timeouts:**

1. `HttpRequest.timeout` is the HTTP request configuration.
2. `CompletableFuture.orTimeout` imposes a deadline at the future-completion layer; do not automatically assume it halted all background I/O at that exact instant.
3. `CompletableFuture.cancel(...)` requests cancelling the future; depending on JDK and implementation, this may affect the exchange, but does not guarantee the server did not process the request or resources vanished immediately.

Handle `IOException`, `InterruptedException` (for `send`), and async completion failures; when catching an interrupt in synchronous code without rethrowing, typically restore `Thread.currentThread().interrupt()`.

## 10. Lifecycle Architecture Examples by Application Type

| Application Type | Client Owner | When Created | When Stopped | Key Things to Watch |
| --- | --- | --- | --- | --- |
| Backend HTTP server | DI container or outbound HTTP service | When bean/service starts | When service/container stops | Shared across many requests; cap concurrency; avoid leaking body streams |
| Long-running batch worker | Worker controller | Before processing tasks | When worker shuts down or config changes | Limit client/task creation; manage in-flight work and retries |
| Desktop app | Application network layer | When network layer initializes | When closing app or module | Do not block UI thread waiting for shutdown |
| Small CLI | `main` / scoped owner | Within one run | After CLI requests finish | JDK 11 has no `close()` on client; JDK 21+ supports `try-with-resources` |
| Integration tests | Test fixture or test container | Before a test group | After the test group | Do not close a client shared by other tests; clean up response resources |

**Note on configuration changes:** because `HttpClient` is immutable, changing proxy/authenticator/TLS policies may require creating a new client. Design a clean handoff: build the new client, stop issuing requests on the old client, let old requests finish/cancel, then release per the JDK's API. Never swap out an active client in a way that loses track of open futures/streams.

## 11. Operational Signals and Checklist

Observe these metrics in real environments:

- In-flight HTTP requests; p95/p99 latency distribution; timeouts/cancellations/failures; retry rate.
- Unconsumed body streams/responses, hanging async tasks, and actual shutdown duration.
- Application-owned executor resources: active threads, queued tasks, rejections, shutdown duration.
- Open/held connections via runtime observability tools; do not assume a pool closes just because a request object goes out of scope.
- Response sizes, especially when using `ofString`/`ofByteArray`, to avoid unbounded heap risk.

Before deploying, check:

1. **Target JDK**: Which version does the app compile and run on? Does code meant to run on 11/17 call `close/shutdown` APIs that only exist since 21?
2. **Ownership**: Who creates the client and who is responsible for stopping/closing it? Could a consumer close a shared client at the wrong time?
3. **Scope**: Is the client reused across multiple requests sharing the same configuration?
4. **Bodies**: Are all `InputStream`, `Stream<String>`, or publisher bodies consumed/closed/cancelled properly?
5. **Executor**: Who created it? Might anything shut it down before HTTP tasks complete?
6. **Deadlines**: Are connect/request/operation timeouts and graceful shutdown deadlines clearly defined?
7. **Concurrency**: Are there limits on concurrent requests and a backpressure strategy?
8. **Testability**: Are concurrent requests, cancellation, unread response streams, shutdown under load, and config swaps tested?
9. **Observability**: Are metrics in place to detect resource leaks and stalled shutdowns?
10. **Operations**: Are errors, logs, and interrupts handled explicitly instead of caught and ignored?

## 12. Common Mistakes and Fixes

| Mistake | Consequence | Right Approach |
| --- | --- | --- |
| Calling `client.close()` in Java 11 or 17 | Compile error because the API does not exist | Do not call it; manage app lifecycle and resources actually owned |
| Creating `newHttpClient()` on every request | Increases creation overhead and reduces connection sharing | Reuse client at service/config scope |
| Closing a singleton client after one request on JDK 21+ | Other requests on the shared client cannot be accepted/completed | Only the owner closes at teardown |
| Leaving a streaming `response.body()` unclosed | Can hold connections or stall graceful shutdown | Read to completion/close/cancel per protocol |
| Using `ofString()` for unbounded bodies | Can cause heap spikes | Use streaming / byte limits |
| Shutting down the executor right after `sendAsync()` | Async tasks relying on the executor can fail | Stop new work, await completion, then shut down owned executor |
| Thinking `executor.shutdown()` equals `client.close()` | Fails to manage all client resources | Distinguish executor from HTTP client |
| Using `close()` when a hard deadline is needed | Can wait indefinitely if tasks/bodies stall | Consider `shutdown` + `awaitTermination` + `shutdownNow` (JDK 21+) |
| Assuming `shutdownNow` guarantees immediate termination | Tasks/connections may still linger briefly | Log and handle best-effort results |
| Relying on `future.orTimeout` to claim the HTTP exchange was cancelled | Background I/O/state may still remain | Design cancellation + cleanup independently |
| Not testing shutdown while requests are in flight | App hangs on exit or drops requests | Test concurrent load, body streams, and deadlines |
| Changing runtime config while reusing an old client | Old configuration persists on the instance | Create a new client and hand over ownership cleanly |

## 13. Practice Exercises

**Exercise 1.** A Java 11 application creates an `HttpClient` per API call, and plans to switch to `try (HttpClient c = ...)` to "release connections." Is that valid?

**Answer:** No. Java 11 `HttpClient` is not `AutoCloseable`; `try-with-resources` applies to clients from JDK 21+. On Java 11, reuse the client at the service level and close response/executor resources actually owned by the application.

**Exercise 2.** A JDK 21+ `HttpClient` is shared by multiple modules. One module finishes a request and calls `close()`. What goes wrong?

**Answer:** `close()` begins shutting down the client and stops accepting new requests; other modules can be disrupted. Only the client's owner decides when to close it.

**Exercise 3.** You call `send` with `BodyHandlers.ofInputStream()`, receive `HttpResponse<InputStream>`, and ignore the stream. What is the consequence?

**Answer:** It can hold onto resources/connections and hinder request completion or graceful shutdown. You must read to completion or close the stream per application policy.

**Exercise 4.** Why should `connectTimeout(Duration.ofSeconds(3))` not be understood as "every HTTP request finishes within 3 seconds"?

**Answer:** It applies to establishing a connection, not as a deadline for all HTTP operations and response processing. Set `HttpRequest.timeout` and enforce business deadlines separately.

**Exercise 5.** When a Java 21+ application must stop within a bounded time while requests are still running, what approach should you take?

**Answer:** Stop accepting new requests, try to complete/cancel active bodies, call `shutdown()`, `awaitTermination(Duration)`, and if the deadline expires, call best-effort `shutdownNow()`. Do not claim every task is guaranteed to stop.

## 14. Summary and Official Documentation

- **Java 11/17:** `HttpClient` can be reused across many requests; **has no `close/shutdown` API**. Manage the client at service/app level, along with response bodies and custom executors.
- **Java 21+:** `HttpClient` has `AutoCloseable`, `close`, `shutdown`, `shutdownNow`, `awaitTermination`, and `isTerminated`. Close the client only at the proper ownership boundary after planning for active requests/bodies.
- **All JDKs:** client lifecycle differs from request/response lifecycle; timeouts/cancellations/backpressure and resource management remain application design responsibilities.
- **Do not rely on guesses about pools/threads**, never catch `OutOfMemoryError`, and never use forced shutdown as normal processing flow.
- **Verify the target runtime and API specification**; do not copy templates verbatim across incompatible JDK versions.

Oracle documentation still valuable for reference:

- [`HttpClient` — Java SE 11](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html) — creating clients, sharing resources, sync/async, builder.
- [`HttpClient` — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html) — API lifecycle prior to JDK 21.
- [`HttpClient` — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html) — `AutoCloseable` and `close/shutdown` methods added in 21, noting open streams.
- [`HttpClient` — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/HttpClient.html) — checking still-supported APIs on modern JDKs.
- [`HttpResponse.BodyHandlers` — Java SE 11](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html) — receiving response content.
 client on JDK 21+ mean that service has the authority to shut down the pool?

**Answer:** No. A pool is managed by the pool's owner and stops only when no shared components/tasks remain.

**Question 6.** Does `future.cancel(true)` on a POST mean the server has not written data?

**Answer:** No. Cancellation is only best effort; idempotency and business-state verification are required.

**Question 7.** `client.isTerminated()` returns false while a JDK 21 client is idle and not yet shut down. Is a request stuck?

**Answer:** No. The terminated state reflects completion after shutdown has been requested, not normal idle state.

## 16. Summary and Official Documentation

- **JDK 11/17:** reuse one client per owner/config; track requests, futures, bodies, and executors; **there is no public `HttpClient` close API**.
- **JDK 21+:** `HttpClient` implements `AutoCloseable`, with `close()` and `shutdown/awaitTermination/shutdownNow`; still close **per the owner's lifecycle**, not per request.
- **All JDKs:** unconsumed/unclosed streaming responses can keep requests open. Application-owned executors have their own lifecycle.
- Do not treat GC, timeouts, future cancellation, or `shutdownNow` as guarantees that resources will be freed immediately.
- Build stop/timeout/concurrency and observability policies suited to the application, and do not copy newer-JDK code onto a Java 11 target.

Official API documentation, still relevant:

- [`HttpClient` — Java SE 11](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html): Java 11 API, client configuration, and `send`/`sendAsync`.
- [`HttpClient.Builder` — Java SE 11](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.Builder.html): executor, connection timeout, TLS/proxy configuration.
- [`HttpClient` — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html): reference showing JDK 17 still lacks close.
- [`HttpClient` — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): `AutoCloseable` and new shutdown APIs from 21.
- [`HttpClient` — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/HttpClient.html): lifecycle, connection pool, and response body streaming on modern JDKs.
- [`HttpResponse.BodyHandlers` — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html): receiving responses as strings, streams, and publishers.