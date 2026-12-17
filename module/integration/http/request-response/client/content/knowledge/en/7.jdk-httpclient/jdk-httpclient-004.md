# Synchronous Calls with `HttpClient.send()` and Handling `InterruptedException`

## 1. Goal and Context

In the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module, the goal is to design reliable HTTP clients for service integration: crafting URIs/headers/methods, receiving responses, authentication, timeouts, retries, connection management, observability, and testing abnormal networks. This lesson in the **JDK HttpClient** chapter focuses on a common operational pitfall: **synchronous calls via `send()` can be interrupted, and `InterruptedException` must be handled according to Java's task-cancellation contract**.

After this lesson, you will be able to:

- Write synchronous HTTP calls using `java.net.http.HttpClient.send()` with explicit request timeouts and status code handling.
- Distinguish HTTP 4xx/5xx statuses, `IOException` network errors, timeouts, and `InterruptedException`.
- Choose between **propagating** `InterruptedException` and **restoring the interrupt flag** when translating into another error type.
- Understand the limits of cancellation: interrupting a thread does not guarantee the request never reached the server or that side effects were rolled back.
- Test slow server responses and thread interruption while waiting on `send()`.

The APIs used in this lesson have been available since **Java 11** (`java.net.http`); the examples are compatible with modern Java applications, including Java 21.

## 2. What Does `send()` Actually Do?

Typical path of an HTTP call:

```mermaid
sequenceDiagram
    participant A as Application thread
    participant C as JDK HttpClient
    participant S as HTTP service
    A->>C: send(request, BodyHandler)
    Note over A,C: Calling thread blocks inside send()
    C->>S: Connect / send request
    S-->>C: Status, headers, body
    C-->>A: HttpResponse<T>
    Note over A: Continue processing status and data
```

Key signature:

```java
<T> HttpResponse<T> send(
        HttpRequest request,
        HttpResponse.BodyHandler<T> responseBodyHandler
) throws IOException, InterruptedException;
```

**`send()` is a blocking operation.** The calling thread does not proceed to the statement after `send()` until the method returns or throws an exception. With `BodyHandlers.ofString()`, the result is ready only once the body has been read and converted into a string. With `BodyHandlers.ofInputStream()`, `send()` can return as soon as response headers arrive while the body stream is read later; the caller must close the stream properly.

`HttpClient` should be **reused** across many requests to benefit from connection pooling, keep-alive, TLS, and HTTP/2 connections when available. `HttpRequest` is an immutable description of a request after calling `build()`. A `send()` call may use an already open connection, so connect timeout does not protect every phase of a request.

Completion outcomes to distinguish:

| Outcome | Meaning for Application |
|---|---|
| Returns `HttpResponse<T>`, status 2xx | HTTP response received; validate body per API contract. |
| Returns `HttpResponse<T>`, status 4xx/5xx | Server **returned an HTTP response**; `send()` does not automatically throw an exception just because the status is not 2xx. |
| Throws `HttpTimeoutException` | Exceeded request time limit; this is an I/O error branch, not an HTTP status. |
| Throws `IOException` | Failed to complete HTTP exchange due to I/O, DNS, connection, TLS, or related errors; preserve specific cause. |
| Throws `InterruptedException` | Calling thread was interrupted while waiting; this is a **task control/cancellation** signal, not proof of a server error response. |

## 3. Synchronous Call Example: Creating Client, Request, and Reading Response

The snippet uses `GET /orders/42` for illustration. The URL is a sample address; in real implementations, replace it with the real upstream and build/encode URIs from trusted data. The communication layer returns both status and body so the business layer can classify them itself.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public final class OrderHttpGateway {
    // Reuse the client across the application lifecycle.
    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

    public record RawResult(int statusCode, String body) {}

    public RawResult getOrder(URI uri, String bearerToken)
            throws IOException, InterruptedException {
        if (!"https".equalsIgnoreCase(uri.getScheme())) {
            throw new IllegalArgumentException("Upstream must use HTTPS");
        }

        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(5))
                .header("Accept", "application/json")
                .header("Authorization", "Bearer " + bearerToken)
                .GET()
                .build();

        HttpResponse<String> response = client.send(
                request,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
        );

        return new RawResult(response.statusCode(), response.body());
    }
}
```

Intentional choices in the example:

1. `connectTimeout(2s)` bounds the new-connection phase; `request.timeout(5s)` bounds the request duration per JDK semantics. Across multiple attempts/retries, the application still needs an **overall deadline**.
2. `followRedirects(NEVER)` lets the program decide proactively when upstream returns 3xx, avoiding automatically forwarding Authorization to another destination without evaluating security policy.
3. `send()` is called in a method declaring `throws IOException, InterruptedException`. This is simple and correct if the caller can handle task cancellation.
4. `RawResult` preserves the raw status: HTTP 404 or 503 is a valid protocol-level response; retry rules and error mapping must be applied separately.
5. The token is passed via a request header; **never print the token to logs**. In practice, enforce an allowed host list (allowlist) and never assemble raw URIs from unencoded input.

**Memory note:** `ofString()` holds the body in memory. For large or streaming responses, use `BodyHandlers.ofInputStream()` / `ofFile()` and handle closing streams/resources; once `send()` returns, stream reading can fail independently and is no longer covered by the same wait inside `send()`.

## 4. What Is `InterruptedException` and When Does It Appear?

Each `Thread` in Java has an **interrupt flag**. Another thread can call `thread.interrupt()` to ask a running thread to stop or leave a potentially blocking operation. Blocking APIs such as `Thread.sleep()`, `Object.wait()`, and `HttpClient.send()` can report this event by throwing `InterruptedException`.

Examples in integration applications:

- A task in an `ExecutorService` is cancelled via `Future.cancel(true)`; the thread running the task is requested to interrupt.
- The application is shutting down and instructs workers to stop waiting on I/O.
- A timeout/deadline in an orchestration layer requires the calling thread to terminate.
- The thread was interrupted before or while `send()` was waiting to complete.

Interruption **is not a "kill thread" command** and does not roll back work on the target service. It is a cooperative signal; handling code must stop properly or propagate the signal upward. An HTTP call currently sending its body or waiting for a response may already have caused side effects on the server before the thread receives `InterruptedException`.

Per the JDK HttpClient contract, when `send()` is interrupted, the default implementation **attempts to cancel the HTTP exchange** and throws `InterruptedException`. Cancellation may not be instantaneous; a TCP connection may be closed or an HTTP/2 stream reset, depending on the situation. **Never conclude that the request definitely was not processed by the server.**

### 4.1. Why Care About the Interrupt Flag?

Two markedly different APIs:

```java
Thread.currentThread().isInterrupted(); // Reads the flag only; does not clear it.
Thread.interrupted();                   // Reads AND clears the current thread's flag.
Thread.currentThread().interrupt();     // Sets the current thread's flag back.
```

Many blocking operations **clear the interrupt flag when throwing `InterruptedException`**. If the application catches the exception, neither propagates it nor resets the flag, the orchestrating layer can lose the stop signal. For example, a worker in a pool might keep processing the next request even though the current work was asked to stop.

**Practical rule:** If you catch `InterruptedException` and do not propagate it per your method signature, call `Thread.currentThread().interrupt()` before leaving the catch branch or translating to another exception. Never use `Thread.interrupted()` merely to "check whether it was interrupted," because that call clears the flag.

### 4.2. Two Correct Ways to Handle It: Propagate or Restore the Flag

**Approach A — Propagate to Caller:** Use when the current layer declares `throws InterruptedException`, like `getOrder()` above.

```java
public OrderHttpGateway.RawResult readOrder(
        OrderHttpGateway gateway, URI uri, String token
) throws IOException, InterruptedException {
    // Do not catch and swallow InterruptedException.
    return gateway.getOrder(uri, token);
}
```

The caller decides to stop work, record the cancellation event, and manage the lifecycle. When propagating the exception cleanly, you do not need to catch just to reset the flag at every layer; the final layer that catches and translates it must honor the interrupt contract.

**Approach B — Catch and Translate to an Application Error:** Use when a boundary cannot declare checked exceptions or needs to expose a domain error type.

```java
import java.io.IOException;
import java.net.URI;

public final class OrderService {
    private final OrderHttpGateway gateway;

    public OrderService(OrderHttpGateway gateway) {
        this.gateway = gateway;
    }

    public OrderHttpGateway.RawResult load(URI uri, String token)
            throws IOException {
        try {
            return gateway.getOrder(uri, token);
        } catch (InterruptedException e) {
            // Preserve cancellation signal so orchestrators can still observe it.
            Thread.currentThread().interrupt();
            throw new OrderCallInterruptedException(
                    "Order HTTP call interrupted", e);
        }
    }

    public static final class OrderCallInterruptedException
            extends RuntimeException {
        public OrderCallInterruptedException(String message, Throwable cause) {
            super(message, cause);
        }
    }
}
```

Here, the translated exception distinguishes **interruption cancellation** from connection errors. Restoring the flag happens right where `InterruptedException` is caught and not propagated as a checked exception. Do not continue retrying or return fake data as if the request succeeded.

Do not "handle" it by ignoring it:

```java
// Wrong: swallows the stop signal and keeps executing.
try {
    client.send(request, HttpResponse.BodyHandlers.ofString());
} catch (InterruptedException e) {
    // ignored
} catch (IOException e) {
    // handled like any other error
}
```

Also do not lump interruption into normal retry handling:

```java
// Policy error: interrupted calls could still be retried.
catch (Exception e) {
    retrySameRequest();
}
```

## 5. Reality While Sending a Request: State and Race Conditions

A synchronous call can be interrupted at several points. That is why the handler must not assume what happened at the remote end.

```mermaid
flowchart TD
    A[send starts] --> B[DNS / connect / TLS]
    B --> C[Send request]
    C --> D[Wait for response]
    D --> E[Read body via BodyHandler]
    E --> F[Return HttpResponse]
    B --> I[Interrupt received]
    C --> I
    D --> I
    E --> I
    I --> J[Client attempts to cancel HTTP exchange]
    J --> K[Throw InterruptedException]
    K --> L[Caller propagates or restores flag]
    L --> M[No automatic retry after interrupt]
```

If an application sends **POST /payments**, then gets interrupted while waiting for the response, the server may already have recorded the payment. Retrying "because no 200 status was received" can create a duplicate transaction. You need a deduplication contract such as a server-supported **idempotency key**, or a lookup/reconciliation mechanism. This rule also applies to connection resets and request timeouts: **not seeing a response does not mean the operation was not executed**.

When implementing cancellation from an upstream API/web request, ensure it actually reaches the thread inside `send()`; merely setting a `cancelled=true` variable without checking it or interrupting the thread will not terminate a blocking call immediately. With `sendAsync()`, cancellation works differently: the call returns a `CompletableFuture` and you must verify cancellation behavior per API/JDK version; do not treat `future.cancel(true)` as directly identical to interrupting a thread calling `send()`.

## 6. Distinguishing Interrupts, Timeouts, I/O Errors, and HTTP Errors

Different errors lead to different actions. Accurate classification is the foundation for timeouts, retries, and monitoring of reliable HTTP clients.

| Signal | Example | Appropriate Action |
|---|---|---|
| `InterruptedException` | Worker hit `cancel(true)` or shutdown | Stop task, propagate or restore flag; **do not retry**. |
| `HttpConnectTimeoutException` | Failed to connect to upstream in time | Track connect timeout; evaluate bounded retry if safe and budget remains. |
| `HttpTimeoutException` | Request exceeded timeout | Record timeout metric; retry only if request is safe/idempotent and time budget remains. |
| Other `IOException` | DNS failure, connection reset, TLS handshake fail | Classify root cause and retry policy; usually do not retry certificate errors. |
| HTTP 429 response | Upstream throttling | Honor `Retry-After` if retry policy allows. |
| HTTP 500/503 response | Server returned error | Handle status, retry selectively; this is not an `IOException` by default. |
| HTTP 401/403 response | Authentication/authorization failed | Check credentials and scope; do not retry blindly. |

`HttpConnectTimeoutException` is a subtype of `HttpTimeoutException`, and `HttpTimeoutException` is a subtype of `IOException`. Therefore, when catching specifically, the order is **timeouts first, IOException last**:

```java
try {
    var response = client.send(
            request, HttpResponse.BodyHandlers.ofString());
    handleStatus(response.statusCode(), response.body());
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    throw new CallCancelledException("HTTP call was interrupted", e);
} catch (java.net.http.HttpConnectTimeoutException e) {
    recordMetric("connect_timeout");
    throw e;
} catch (java.net.http.HttpTimeoutException e) {
    recordMetric("request_timeout");
    throw e;
} catch (IOException e) {
    recordMetric("io_failure");
    throw e;
}
```

In the snippet above, `handleStatus`, `recordMetric`, and `CallCancelledException` are illustrative application helpers/classes, not part of the JDK. In real projects, replace them with your own adapter/metric/error mapping; the example focuses on **catch ordering and meaning**.

### 6.1. Timeouts Do Not Replace Interruption

`HttpClient.Builder.connectTimeout(...)` takes effect when **establishing a new connection**. A reused connection may skip this phase. `HttpRequest.Builder.timeout(...)` sets a timeout for a single request; completion depends on the `BodyHandler` and consumed data. When downloading via stream, design an additional policy for the stream-reading lifecycle.

A business operation usually has an **overall deadline** covering resource waiting, connecting, reading the response, and retries. For example, with a 4-second deadline and a 3-second request timeout *per attempt*, retrying 3 times can exceed 4 seconds unless controlled separately. Before each retry, calculate remaining time; do not use interruption as a "manual timeout" in place of proper deadline design.

## 7. Thread, Executor, Virtual Thread, and Retry Constraints

### 7.1. Blocking Calls and Concurrency Limits

Each `send()` occupies the calling thread until it completes or throws, even if the underlying HTTP connection is reused. With a 20-thread pool and an upstream taking 30 seconds, 20 tasks can all block and starve other requests. Therefore:

- Limit concurrent calls per upstream rather than relying solely on thread pool size.
- Set timeouts and deadlines to avoid waiting indefinitely when a server stops responding.
- Use metrics for pending calls, p95/p99 latency, timeouts, interrupts, and pool saturation where applicable.
- If using **virtual threads** (Java 21+), still cap concurrent calls and connections appropriately; cheaper threads do not give upstream infinite capacity.

### 7.2. `ExecutorService` and `Future.cancel(true)`

Illustrative mechanism: a task calling `send()` can receive an interrupt when the orchestrator cancels its future.

```java
import java.net.URI;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

try (ExecutorService pool = Executors.newFixedThreadPool(4)) {
    OrderHttpGateway gateway = new OrderHttpGateway();

    Future<?> future = pool.submit(() -> {
        try {
            gateway.getOrder(
                    URI.create("https://api.example.com/orders/42"),
                    "token-from-secure-provider"
            );
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            // End task: do not retry after being cancelled.
        } catch (java.io.IOException e) {
            // Report I/O error per application policy.
        }
    });

    // Illustrating a cancellation request decided by an orchestrator:
    future.cancel(true);
}
```

`try`-with-resources for `ExecutorService` is available from **Java 19** onward, so this example assumes Java 21. `cancel(true)` sends an interrupt request if the task is running; it does not prove the server has not received the request. In practice, the orchestrator only calls `cancel(true)` for valid reasons (user cancellation, deadline, shutdown), not immediately after creating the future as in this illustration.

**Note:** When calling `Future.get()` to wait for a result, the caller itself can also throw `InterruptedException`. That is the interruption of the **thread waiting on the future**, not necessarily the interruption of the thread running the HTTP call. Propagation/cancellation must be designed clearly across layers, especially when multiple executors are involved.

### 7.3. Retries and Interruption

Retrying a request after an `InterruptedException` almost always violates the intent to cancel the work. For `IOException` or HTTP 429/503, retries are only justified when:

1. The API allows safe replay (`GET` or requests with an upstream-supported idempotency key).
2. Enough deadline budget remains and the total attempt limit has not been reached.
3. Backoff/jitter is used, or `Retry-After` is honored when appropriate.
4. No interrupt/cancellation is pending; sleeping between attempts must also handle `InterruptedException` properly.

If a retry wrapper calls `Thread.sleep(backoff)` and gets interrupted, the wrapper must stop—never use a broad catch block to proceed to the next attempt.

## 8. Testing Interruption with a Slow Local Server

To verify without depending on a real service, you can use `com.sun.net.httpserver.HttpServer` (JDK's `jdk.httpserver` module) to create an endpoint that intentionally waits before responding. The following test proves a thread waiting on `send()` can receive an interrupt; the test checks the interrupt flag **after catching and restoring it**. Run as a standalone Java program without external HTTP testing libraries.

```java
import com.sun.net.httpserver.HttpServer;

import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicReference;

public final class SendInterruptedDemo {
    public static void main(String[] args) throws Exception {
        CountDownLatch reachedServer = new CountDownLatch(1);
        CountDownLatch releaseServer = new CountDownLatch(1);

        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        var serverExecutor = Executors.newCachedThreadPool();
        server.setExecutor(serverExecutor);

        server.createContext("/slow", exchange -> {
            reachedServer.countDown();
            try {
                releaseServer.await(5, TimeUnit.SECONDS);
                exchange.sendResponseHeaders(200, -1);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            } catch (IOException ignored) {
                // Client may have cancelled the connection: response write error is expected.
            } finally {
                exchange.close();
            }
        });
        server.start();

        HttpClient client = HttpClient.newHttpClient();
        URI uri = URI.create(
                "http://127.0.0.1:" + server.getAddress().getPort() + "/slow");
        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(10))
                .GET()
                .build();

        AtomicBoolean flagRestored = new AtomicBoolean();
        AtomicReference<Throwable> unexpected = new AtomicReference<>();

        Thread caller = new Thread(() -> {
            try {
                client.send(request, HttpResponse.BodyHandlers.ofString());
                unexpected.set(new AssertionError("Expected interrupt"));
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                flagRestored.set(Thread.currentThread().isInterrupted());
            } catch (IOException e) {
                unexpected.set(e);
            }
        }, "http-send-test");

        try {
            caller.start();
            if (!reachedServer.await(3, TimeUnit.SECONDS)) {
                throw new AssertionError("Request did not reach server");
            }

            caller.interrupt();
            caller.join(3_000);

            if (caller.isAlive()) {
                throw new AssertionError("Caller did not stop");
            }
            if (unexpected.get() != null) {
                throw new AssertionError("Unexpected outcome", unexpected.get());
            }
            if (!flagRestored.get()) {
                throw new AssertionError("Interrupt flag was not restored");
            }
            System.out.println("PASS: interruption handled");
        } finally {
            releaseServer.countDown();
            caller.interrupt();
            caller.join(1_000);
            server.stop(0);
            serverExecutor.shutdownNow();
        }
    }
}
```

**Why use `CountDownLatch` instead of `Thread.sleep(100)`?** The test issues the interrupt **only after the server confirms it received the request**, reducing race conditions where the interrupt fires before `send()` is actually waiting. On very slow CI, the 3-second threshold might need adjustment; do not turn this test into a performance benchmark.

Additional scenarios to cover in an integration suite:

| Scenario | Verification Expectation |
|---|---|
| Server returns 200 immediately | `send()` returns `HttpResponse`, body is correct, no interrupt. |
| Server returns 404/503 | Still receives `HttpResponse`; caller handles status separately. |
| Server slower than request timeout | Throws `HttpTimeoutException`; classified as timeout. |
| Thread interrupted while waiting for response | Catches `InterruptedException`, stops and propagates or restores flag. |
| Server processed POST but response lost | No retry causing duplicate transaction when idempotency is absent. |
| Large body or partially read stream | Enforces memory limits and closes stream to release connections. |
| Executor shutdown with in-flight calls | Tasks finish in a controlled manner, resources are released, and no secrets are logged. |

**Test limitation:** A thread receiving an interrupt and `send()` throwing `InterruptedException` does not prove the server rolled back the request. Upstream/idempotency behavior must be tested separately if the operation creates or updates data.

## 9. Observability, Security, and Common Mistakes

Record at least the following signals at the call site:

- `upstream`, method, endpoint template, HTTP status if received, total wait duration.
- Outcome category: `success`, `http_error`, `io_error`, `timeout`, or `interrupted`; count cancelled requests separately.
- Attempt/retry count and remaining deadline, to detect retry storms or overly long operations.
- Correlation ID/trace context across requests and logs; log URIs only after redacting sensitive data.

Never log bearer tokens, cookies, credentials, or bodies containing personal data. Avoid putting tokens in URLs/query strings because URLs are often logged at multiple layers. An HTTP status alone does not contain enough information to diagnose network errors; conversely, `InterruptedException` means the application received a stop request, not that the partner service failed.

Anti-patterns to avoid:

- **`catch (Exception) { return defaultValue; }`:** hides interruption and tricks the caller into thinking a valid result was obtained.
- **`catch (InterruptedException) { log.warn(...); }`:** swallows interruption; work continues against the orchestrator's intent.
- **Retrying after interruption:** turns cancellation into multiple new requests that can cause side effects.
- **Treating 503 as an implicit `IOException`:** overlooks `response.statusCode()` and status policies.
- **Configuring only connect timeout:** leaves response waiting or multiple attempts unbounded.
- **Creating an `HttpClient` per request:** diminishes connection reuse and increases resource overhead.
- **Concluding the request "never reached the server" because it was interrupted:** false under real network conditions, especially for POST.

## 10. Practice Exercise

**Context:** A reservation service calls `POST /reservations` using `HttpClient.send()` on an executor. The orchestration layer has a 2-second deadline, and the partner sometimes finishes processing but returns the response slowly. When the deadline expires, the orchestration layer cancels the future.

Design and explain:

1. When the worker catches `InterruptedException`, what should it do with the interrupt flag? Why should it not retry immediately?
2. How can you ensure a reservation is not duplicated when the caller does not know whether the POST succeeded?
3. If the server returns `503 Retry-After: 2` when only 500 ms remain in the deadline, should you retry?
4. What minimum metrics/traces are needed to distinguish timeout, interrupt, and HTTP 503?
5. Write a local test reproducing 200, 503, timeout, and interrupt; prove that responses/streams are closed and concurrent requests are bounded.

**Completion Criteria:** Dedicated handling for `InterruptedException`, no lost cancellation signals, no blind POST retries; statuses preserved, timeouts/I/O errors classified, and deadlines enforced across all attempts.

## 11. Takeaways

- `HttpClient.send()` executes **synchronous, thread-blocking** HTTP calls and returns `HttpResponse<T>` or throws an exception; 4xx/5xx are normal HTTP responses at the transport layer.
- `InterruptedException` is a **task-control signal**. Propagate it if the API allows; if catching and translating the error, **restore `Thread.currentThread().interrupt()`**.
- Cancelling during send/wait does not guarantee the server has not processed the request. Use idempotency and reconciliation for operations with side effects.
- Timeouts, retries, connection lifecycles, concurrency limits, auth, observability, and abnormal network testing together make an HTTP client reliable, whether using JDK HttpClient directly or Spring RestClient/WebClient adapters above it.

**Self-Check Questions:** Why can `Thread.interrupted()` lose a cancellation signal? Under what conditions can you retry a GET that timed out? If `send()` returns HTTP 500, will you catch `IOException` or inspect `statusCode()`?
