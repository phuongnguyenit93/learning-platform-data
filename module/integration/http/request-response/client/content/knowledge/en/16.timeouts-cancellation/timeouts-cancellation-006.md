# Cancelling CompletableFuture, Call, or Subscription and Effective Scope

In service-integration applications, a user closes the checkout page, an HTTP request misses its deadline, or a processing branch no longer needs a result. The application typically calls `future.cancel(true)`, `call.cancel()`, or `subscription.cancel()`. These APIs look similar because they express the intent **to stop waiting for or consuming a result**, yet their actual effect on HTTP requests, sockets, connection pools, and servers differs substantially.

This lesson belongs to the **Timeouts and Cancellation** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` module. On Java 21 and Spring Framework 6.1 / Spring Boot 3.3, we examine **JDK HttpClient with `CompletableFuture`**, **OkHttp with `Call`**, **Spring WebClient/Reactor with `Subscription` and `Disposable`**, alongside synchronous RestClient/RestTemplate or OpenFeign setups. We will distinguish cancellation, timeouts, and HTTP errors; manage response bodies and resources; handle retries/idempotency; and observe and test abnormal network conditions.

**Core principle:** client-side cancellation is a **control signal and a best-effort request to release resources per implementation capabilities**, **not a transaction rollback** and not proof that the server has not processed the request.

## 1. Distinguishing Cancellation, Timeout, and Failure

Three terms frequently appear together yet are not synonymous:

| Phenomenon | Trigger | Minimum meaning | What must **not** be inferred |
|---|---|---|---|
| **Cancellation** | User, caller, task scope, or subscription | Caller no longer wishes to wait/receive signals; asks work to stop | Server never received request or rolled back |
| **Timeout** | A time limit such as connect/read/response/operation deadline | Corresponding wait interval crossed the threshold | Every step stopped instantly, or an HTTP `504` occurred |
| **HTTP error** | Server/gateway actually sent a `4xx`/`5xx` status response | Client received an HTTP response with status | That this is a local timeout/cancellation |
| **Transport failure** | TCP reset, DNS, TLS, I/O exception | HTTP exchange did not complete as expected | That side-effecting requests are always safe to retry |
| **Decode/contract error** | Malformed JSON, wrong media type, missing schema field | A successful HTTP response may have arrived, yet payload is unusable | That raising connect timeout will fix it |

A reactive-layer timeout can **trigger upstream cancellation** and emit `TimeoutException` downstream. Thus, the same event can be observed from two angles: *upstream was cancelled* and *caller received a timeout error*. Record clearly where each observation happens so dashboards do not double-count or misattribute.

**HTTP 408/504 are not aliases for client timeout exceptions.** Only record `http.status_code=504` when a gateway genuinely returned `504 Gateway Timeout`.

## 2. At Which Stage of an HTTP Exchange Does Cancellation Happen?

A request can sit at several stages:

```mermaid
flowchart TD
    A["Create request / publisher / Call"] --> B["Wait for scheduling, subscription, or pool lease"]
    B --> C["DNS / TCP connect / TLS"]
    C --> D["Send request headers and body"]
    D --> E["Server received and may be processing"]
    E --> F["Receive response status/headers"]
    F --> G["Read response body / stream"]
    G --> H["Decode, validate, persist business data"]
    I["Cancellation / deadline"] -.-> B
    I -.-> C
    I -.-> D
    I -.-> E
    I -.-> F
    I -.-> G
    I -.-> H
```

Effective scope depends on **timing** and **API/transport**:

- **Before request starts or before subscribe:** may avoid creating the HTTP exchange altogether. For instance, an unsubscribed cold WebClient `Mono` normally sends no request.
- **Waiting on pool:** cancellation can withdraw the request from the acquire queue without opening a socket or sending HTTP. Verify behavior on your actual pool/connector.
- **Connecting:** the transport may attempt to stop connection establishment, release the socket, or signal cancellation.
- **Sending body:** part or all of the request may already have reached the server; unknown whether the server committed side effects.
- **Waiting for response:** the server may currently be processing the request. Cancelling does not mean the server can or will stop working.
- **Headers received, reading body:** cancel/close can sever the stream, causing the connection to close or an HTTP/2 stream reset.
- **Response fully received, decoding/writing DB:** cancelling the HTTP exchange **does not automatically abort** CPU tasks, database transactions, or application-layer state updates.

This is why you must define **cancellation propagation**: which work branches receive the cancel signal and at which boundaries it stops, rather than calling one API and assuming everything halted.

## 3. Cancelling JDK HttpClient CompletableFuture on Java 21

JDK `java.net.http.HttpClient` supports synchronous sending via `send(...)` and asynchronous sending via `sendAsync(...)`. `sendAsync` returns a `CompletableFuture<HttpResponse<T>>`; with the default implementation on Java 21, this future **supports cancelling the HTTP exchange**.

Example:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;

HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofMillis(600))
        .build();

HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://inventory.example.com/v1/stock?sku=A1"))
        .timeout(Duration.ofSeconds(2))
        .header("Accept", "application/json")
        .GET()
        .build();

CompletableFuture<HttpResponse<String>> exchange =
        client.sendAsync(request, HttpResponse.BodyHandlers.ofString());

// Caller determines the result is no longer needed:
boolean accepted = exchange.cancel(true);
```

Explanation:

1. `exchange` represents the outcome of the asynchronous HTTP exchange.
2. `cancel(true)` on the **cancelable future returned by the default JDK HttpClient** attempts to cancel the exchange if incomplete, aiming for early resource release.
3. `accepted` reports whether the future transitioned to cancelled state per `CompletableFuture` rules; it is **not** confirmation that the server stopped processing.
4. Java 21 documentation states there is **no guarantee on the exact timing** of cancellation handling; the request may already have been sent, the server may have started processing, and resources may only be released asynchronously.
5. Over HTTP/1.1, cancellation may abruptly close the connection; over HTTP/2, it may reset the stream, with behavior varying by timing/transport.

**Crucial detail about the `true` argument:** `CompletableFuture.cancel(boolean mayInterruptIfRunning)` **generally** does not use `mayInterruptIfRunning` to interrupt threads the way `FutureTask` does. However, the default JDK HttpClient provides its own cancelable future mechanism; Java 21 documentation specifically mentions `cancel(true)` to attempt cancelling the HTTP exchange. Do not generalize that calling `cancel(true)` on **any** `CompletableFuture` from any library will tear down sockets.

### 3.1. State of the Future After Cancel

A cancelled future can throw `CancellationException` when the caller invokes `join()` or `get()`. On dependent stages, errors may be wrapped in `CompletionException`/`ExecutionException` depending on how they are observed.

```java
import java.util.concurrent.CancellationException;
import java.util.concurrent.CompletionException;

try {
    HttpResponse<String> response = exchange.join();
    System.out.println(response.statusCode());
} catch (CancellationException ex) {
    // Caller cancelled the future under the CompletableFuture model.
} catch (CompletionException ex) {
    // I/O error, request timeout, or another failure:
    // inspect the cause; do not treat everything as cancel.
    Throwable root = ex.getCause();
    System.err.println(root == null ? ex : root);
}
```

Never classify every `CompletionException` as cancellation. It can also wrap `HttpTimeoutException`, `IOException`, parser errors, or exceptions thrown by callbacks.

### 3.2. Cancelling an Already Completed Future Does Not Reverse Outcomes

If the server already sent the response and `exchange` completed, calling `cancel(true)` afterward neither erases the response nor rolls back side effects. Cancellation races with completion in time; a request can finish **just before** the cancel signal arrives.

Telemetry should therefore distinguish:

- `CANCEL_REQUESTED`: caller attempted to cancel.
- `CANCELLED_LOCALLY`: future/subscription entered cancelled state per API.
- `HTTP_COMPLETED`: complete response arrived.
- `SERVER_OUTCOME_UNKNOWN`: client lacks proof of side-effect outcome.

These states are not mandatory JDK enums; they represent monitoring domain naming to avoid over-claiming.

## 4. Do Not Confuse CompletableFuture.orTimeout with cancel(true)

`CompletableFuture.orTimeout(duration, unit)` and `completeOnTimeout(value, duration, unit)` are **methods managing future completion**. They are not equivalent to an I/O cancellation command documented specifically by JDK HttpClient.

| API | Effect at the future layer | What must not be assumed |
|---|---|---|
| `future.cancel(true)` | Attempts to transition future to cancelled; with default JDK HttpClient cancelable futures, attempts to cancel HTTP exchange | Server rollback or immediate synchronous socket closure |
| `future.orTimeout(2, SECONDS)` | Completes **that specific future** exceptionally with timeout if unfinished | Automatically invokes `cancel(true)` on the underlying HTTP exchange |
| `future.completeOnTimeout(fallback, 2, SECONDS)` | Completes future with fallback value upon timeout | Request stopped; fallback implies no real server effect occurred |
| `request.timeout(Duration)` | Request-level response timeout per JDK HttpClient | Deadline covering retry chains, tasks, and DB work |
| `client.connectTimeout(Duration)` | Connect timeout for new connections | Request timeout or whole-business deadline |

Error-prone pattern:

```java
CompletableFuture<HttpResponse<String>> future =
        client.sendAsync(request, HttpResponse.BodyHandlers.ofString());

future.completeOnTimeout(
        fakeSuccessfulResponse, 1, java.util.concurrent.TimeUnit.SECONDS);
```

Here `fakeSuccessfulResponse` would have to be a fake `HttpResponse<String>` to compile. The problem is not merely Java types: **returning a value that looks like a real response** masks an in-flight request, misleading business logic into thinking the upstream succeeded. Never use fake success fallbacks on payment/order creation.

### Separating Deadlines from Cancellation Mechanisms

One sound design: the overall deadline is owned at the use case; upon expiry, the use case commands cancellation on **the active underlying HTTP future** via its held handle. `orTimeout` can express a future's time bound, but if active I/O release is required, verify the future/transport cancellation mechanism instead of assuming `orTimeout` suffices.

Do not call `cancel(true)` on an arbitrary future at the tail of a chain and assume it cancels the root exchange. **JDK 21 specifically documents cancelability for futures returned/derived from `sendAsync`**, whereas futures created, transformed, or combined by application code or other libraries may differ in semantics. When certainty is required, retain ownership of the **root HTTP handle** and test cancellation propagation.

## 5. Future Chains, allOf, and Cancelling Multiple Branches

A business operation may dispatch two HTTP requests in parallel:

```java
CompletableFuture<HttpResponse<String>> inventory =
        client.sendAsync(stockRequest,
                HttpResponse.BodyHandlers.ofString());

CompletableFuture<HttpResponse<String>> pricing =
        client.sendAsync(priceRequest,
                HttpResponse.BodyHandlers.ofString());

CompletableFuture<Void> combined =
        CompletableFuture.allOf(inventory, pricing);
```

**Cancelling `combined` is not a general contract guaranteeing that all child futures and corresponding HTTP exchanges are cancelled.** `CompletableFuture.allOf(...)` primarily aggregates completion states; it is not a lifecycle supervisor for child tasks.

If the user cancels the whole operation and the adapter owns both handles:

```java
// When whole-operation cancellation is accepted:
inventory.cancel(true);
pricing.cancel(true);
combined.cancel(true);
```

Design clear ownership of these handles to avoid accidentally cancelling requests shared by other business workflows. A future may already have completed when cancellation arrives; calling `cancel` creates no rollback mechanism.

With `thenApply`, `thenCompose`, `handle`, or library wrappers, verify propagation for that exact abstraction. JDK HttpClient 21 documents cancelability of futures derived from its cancelable futures, yet that **does not generalize across every Future/CompletionStage of every connector**.

### Cancelling a CPU Task Differs from Cancelling HTTP I/O

Suppose an HTTP response was decoded and the application then executes:

```java
CompletableFuture<Stock> parsed = exchange.thenApply(
        response -> parseAndValidate(response.body()));
```

If the parse stage is executing CPU-bound work, cancelling `exchange` too late may not stop Java code already running; cancelling `parsed` does not prove parsing or DB writes stopped either. Use cooperative cancellation or deadline checks for critical non-HTTP steps, and enforce dedicated database transaction boundaries.

## 6. Synchronous HttpClient.send and Thread.interrupt on Java 21

With `HttpClient.send(...)`, no `CompletableFuture` is returned for the caller to call `cancel(true)`. The synchronous method can terminate with `InterruptedException` if the waiting thread is interrupted. Java 21 docs note the default implementation **attempts to cancel the HTTP exchange** in this case, without guaranteeing the server never received the request or resources released instantaneously.

```java
import java.io.IOException;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public String readStock(
        HttpClient client, HttpRequest request) {

    try {
        HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());
        if (response.statusCode() != 200) {
            throw new IllegalStateException(
                    "HTTP status " + response.statusCode());
        }
        return response.body();

    } catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
        throw new IllegalStateException(
                "Operation interrupted; remote outcome unknown", ex);
    } catch (IOException ex) {
        throw new IllegalStateException(
                "Transport failure; inspect cause", ex);
    }
}
```

Why is `Thread.currentThread().interrupt()` necessary? When `InterruptedException` is thrown, the interrupt flag is typically cleared during detection. Restoring the flag informs calling layers or worker runtimes that cancellation was requested.

Never call `Thread.stop()` or forcibly kill threads. With synchronous RestClient/RestTemplate/OpenFeign, interrupt semantics also depend on the underlying request factory/HTTP transport; **do not infer** they offer cancellation APIs identical to JDK `sendAsync`.

### Virtual Threads Do Not Eliminate the Need for Cancellation

Java 21 virtual threads let applications run more I/O-waiting tasks at lower thread cost, yet:

- Requests still incur network latency and timeouts.
- Cancelling a virtual thread at task level does not guarantee the upstream stops.
- Connection pools, quotas, and concurrent request limits remain finite.
- Deadlines and cancellation still must propagate across child tasks.
- Never rely on interrupts alone to undo side-effecting `POST`s.

## 7. Call.cancel(): Example with OkHttp

The `Call` concept is central in **OkHttp** (and facades like Retrofit use their own `Call` type). An OkHttp `Call` represents **a single request/response execution**, runnable synchronously via `execute()` or asynchronously via `enqueue(Callback)`.

```java
import okhttp3.Call;
import okhttp3.OkHttpClient;
import okhttp3.Request;

OkHttpClient client = new OkHttpClient();

Request request = new Request.Builder()
        .url("https://inventory.example.com/v1/stock?sku=A1")
        .get()
        .build();

Call call = client.newCall(request);

// Caller no longer needs the result:
call.cancel();
boolean cancelRequested = call.isCanceled();
```

**`Call.cancel()` asks the transport to abort the call if still possible.** It can cause in-flight I/O to fail, terminate the socket/HTTP stream, or drop a queued call before execution starts. Once completed, however, it cannot be undone. If the server already processed a `POST`, local cancellation does not roll back.

### 7.1. A Call Can Only Be Executed or Enqueued Once

`Call` is not a reusable HTTP client:

- Reuse **`OkHttpClient`** to share the connection pool and dispatcher.
- Create a **new `Call`** for each new exchange.
- Never call `execute()` or `enqueue()` twice on the same `Call`; that violates lifecycle rules.
- To retry, create a separate `Call` or use follow-up/retry mechanisms aligned with business contracts.
- Keep the same idempotency key for the same transactional intent if the API supports it.

### 7.2. Async Callback and Cancelling a Call

```java
import java.io.IOException;
import okhttp3.Call;
import okhttp3.Callback;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;

OkHttpClient client = new OkHttpClient();
Request request = new Request.Builder()
        .url("https://inventory.example.com/v1/stock?sku=A1")
        .get()
        .build();

Call call = client.newCall(request);

call.enqueue(new Callback() {
    @Override
    public void onFailure(Call current, IOException ex) {
        if (current.isCanceled()) {
            // Cancellation was requested, though check races/cause
            // before recording it as the sole reason.
        } else {
            // DNS, TLS, read timeout, or other network failure.
        }
    }

    @Override
    public void onResponse(Call current, Response response)
            throws IOException {
        try (response) {
            int status = response.code();
            // Consume body within size caps, validate status.
        }
    }
});

// Another event (user cancel, deadline) can call:
call.cancel();
```

Callbacks can race with cancellation: `onResponse` may fire right before the caller cancels. Checking `isCanceled()` helps classify, yet never use that flag alone as proof the request was cut off before server processing.

**Always close `Response`/`ResponseBody`** once reading finishes; this is critical for streaming. Cancelling a call and closing the response body are related responsibilities that do not replace each other. If the application holds a received stream, it must close that resource properly.

### 7.3. OkHttp Call Timeout Differs from Response/Read Timeout

OkHttp provides `callTimeout` covering the Call lifecycle per API: DNS, connect, request write, server processing, reading response body, and internal redirects/retries within that Call. This differs from per-phase connect and read timeouts.

```java
import java.time.Duration;
import okhttp3.OkHttpClient;

OkHttpClient client = new OkHttpClient.Builder()
        .connectTimeout(Duration.ofMillis(500))
        .readTimeout(Duration.ofSeconds(2))
        .callTimeout(Duration.ofSeconds(3))
        .build();
```

Values are illustrative; `callTimeout` still is not a deadline spanning **multiple separate Calls** at the business layer, database work, or multi-upstream batches. Timeouts can trigger transport aborts without implying server rollback.

### 7.4. Retrofit Call Also Implies No Rollback

If using Retrofit, `retrofit2.Call<T>` provides `cancel()`/`isCanceled()` per Retrofit's API and typically delegates to OkHttp underneath. Inspect how converters, callbacks, and executors handle cancellation. **Do not confuse `retrofit2.Call` with `okhttp3.Call` as the same object**, nor assume every library naming a type `Call` defines cancellation identically.

## 8. Spring WebClient: Subscription, Subscriber, and Disposable

WebClient typically returns `Mono<T>` or `Flux<T>`. These are **publishers describing a workflow**; for standard HTTP publishers, the network exchange starts upon subscription.

At the Reactive Streams level:

- `Publisher` delivers data/signals to a subscriber.
- `Subscriber` receives a `Subscription` via `onSubscribe(...)`.
- `Subscription.request(n)` demands data.
- `Subscription.cancel()` signals the subscriber no longer cares about further signals.

In Reactor, `subscribe(...)` overloads normally return a `Disposable`; calling `dispose()` requests cancellation of that subscription.

### 8.1. Before Subscribe, Usually No HTTP I/O Occurs

```java
import reactor.core.publisher.Mono;

Mono<Stock> stockPublisher = webClient.get()
        .uri("/v1/stock?sku={sku}", "A1")
        .retrieve()
        .bodyToMono(Stock.class);

// Not subscribed yet: typically no HTTP request has been sent.
```

`Stock` in these examples is an application-defined DTO, e.g., `record Stock(String sku, Integer available) {}`.

Before subscribing, there is no active subscription to cancel. An unused publisher creates no request—unlike JDK `sendAsync(...)`, which initiates the HTTP exchange when invoked.

### 8.2. Cancelling with Disposable.dispose()

```java
import reactor.core.Disposable;
import reactor.core.publisher.Mono;
import reactor.core.publisher.SignalType;

Mono<Stock> operation = webClient.get()
        .uri("/v1/stock?sku={sku}", "A1")
        .retrieve()
        .bodyToMono(Stock.class)
        .doFinally(signal -> {
            if (signal == SignalType.CANCEL) {
                // Upstream observes subscription cancelled.
                // Do not infer server rollback.
            }
        });

Disposable disposable = operation.subscribe(
        stock -> handleStock(stock),
        failure -> handleFailure(failure));

// When the subscription owner decides the result is no longer needed:
disposable.dispose();
```

`handleStock` and `handleFailure` represent application callbacks. When calling `subscribe` directly, the caller must retain and dispose the handle per lifecycle. **In WebFlux controllers/services, prefer returning `Mono`/`Flux` to the framework rather than calling `subscribe` manually**; manual subscriptions detach work, breaking propagation of errors, backpressure, and cancellation from user requests.

### 8.3. Cancelling with Subscription.cancel()

At the lower Reactive Streams layer, a subscriber can retain `Subscription` and invoke `cancel()`. This notifies the publisher to stop emitting signals to that subscriber and release resources as supported by the implementation.

Contract illustration:

```java
import org.reactivestreams.Subscriber;
import org.reactivestreams.Subscription;

public final class CancelAfterFirst<T> implements Subscriber<T> {
    private Subscription subscription;

    @Override
    public void onSubscribe(Subscription s) {
        this.subscription = s;
        s.request(1);
    }

    @Override
    public void onNext(T item) {
        process(item);
        subscription.cancel();
    }

    @Override
    public void onError(Throwable ex) {
        report(ex);
    }

    @Override
    public void onComplete() {
        // Completed naturally.
    }

    private void process(T item) {}
    private void report(Throwable ex) {}
}
```

This merely illustrates the signals; in regular Reactor/WebClient code, prefer operators like `take(1)` instead of writing custom subscribers unless low-level control is truly needed.

## 9. Cancellation Signal Differs from onError in Reactor

When a subscriber calls `cancel()`, upstream receives a cancellation signal—**not an exception emitted downstream to the subscriber like `onError`**.

Reactor provides:

- `doOnCancel(Runnable)`: runs a side effect when the subscription is cancelled.
- `doFinally(Consumer<SignalType>)`: runs when the stream completes, errors, or cancels; distinguishes `ON_COMPLETE`, `ON_ERROR`, and `CANCEL`.
- `doOnError(...)`: runs only when an error signal passes that operator position.
- `doOnTerminate(...)`: handles complete/error; not a substitute for `doFinally` if observing cancellation.

Example:

```java
import reactor.core.publisher.Mono;
import reactor.core.publisher.SignalType;

Mono<String> publisher = webClient.get()
        .uri("/v1/stock?sku=A1")
        .retrieve()
        .bodyToMono(String.class)
        .doOnCancel(() ->
                metrics.recordCancelRequested("inventory"))
        .doFinally(signal -> {
            if (signal == SignalType.CANCEL) {
                metrics.increment("inventory", "cancel");
            } else if (signal == SignalType.ON_ERROR) {
                metrics.increment("inventory", "error");
            } else {
                metrics.increment("inventory", "complete");
            }
        });
```

`metrics` is an illustrative application abstraction, not a built-in framework class. Never tag metrics by raw URI/SKU/token, as that creates high cardinality or leaks secrets.

### What Happens When Using Mono.timeout?

```java
import java.time.Duration;
import java.util.concurrent.TimeoutException;
import reactor.core.publisher.Mono;
import reactor.core.publisher.SignalType;

Mono<Stock> upstream = webClient.get()
        .uri("/v1/stock?sku=A1")
        .retrieve()
        .bodyToMono(Stock.class)
        .doFinally(signal -> {
            if (signal == SignalType.CANCEL) {
                // Upstream of timeout was cancelled.
            }
        });

Mono<Stock> downstream = upstream
        .timeout(Duration.ofMillis(800))
        .doOnError(TimeoutException.class, ex -> {
            // Downstream sees timeout error.
        })
        .doFinally(signal -> {
            if (signal == SignalType.ON_ERROR) {
                // Pipeline after timeout terminated with error.
            }
        });
```

If `timeout` wins the race against the response:

1. The timeout operator sends a cancel signal to the upstream subscription.
2. Upstream can observe `SignalType.CANCEL`.
3. Downstream subscriber receives `TimeoutException` via `onError`.
4. The HTTP connector may attempt to abort the exchange and release resources.

**A single timeout can be logged as a cancel upstream and an error downstream.** That is accurate per signal semantics, yet if aggregate metrics ignore placement, dashboards will double-count the "incident".

`doFinally(...)` executes after the signal has propagated downstream past that operator; tests asserting metric counters must wait for asynchronous side effects instead of assuming synchronous updates right as `block()` returns.

## 10. Cancellation via take, timeout, switch, or User Action

Not every Reactor `CANCEL` indicates an application error:

| Scenario | Why was upstream cancelled? | Is downstream necessarily an error? |
|---|---|---|
| User navigates away, subscriber disposed | Result no longer consumed | No |
| `take(1)` on a long Flux | Requested single element received | No |
| `timeout(...)` wins before response | Pipeline time limit exceeded | Typically `TimeoutException` |
| `switchMap(...)` replaces old request with new | Old request result became stale | Not necessarily |
| `zip(...)` has a failing sibling | Cannot assemble combined result anymore | Sibling cancelled; downstream sees error |
| Application shutdown | Scope stopped accepting/keeping work | Depends on shutdown mechanism |
| Connection transport failure | Upstream may error rather than cancel | Likely I/O error |

Example taking 1 item from a stream:

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.SignalType;

Flux<String> firstLine = webClient.get()
        .uri("/v1/events")
        .retrieve()
        .bodyToFlux(String.class)
        .doFinally(signal -> {
            if (signal == SignalType.CANCEL) {
                // take(1) can legitimately cause upstream cancellation.
            }
        })
        .take(1);
```

Depending on content and codecs, `bodyToFlux(String.class)` may not correspond to individual event stream lines; this example explains operators, not production SSE parsing. For SSE upstreams, use proper media types/codecs and DTOs alongside heartbeat, reconnect, and cancellation handling.

**Do not page on-call merely because cancel counts spike.** In typeahead search UIs, cancelling prior requests as users type new keywords is normal behavior.

## 11. What Are the Limits of WebClient Cancellation into Reactor Netty?

With Spring WebClient over `ReactorClientHttpConnector`, subscription cancellation normally propagates down to the reactive HTTP exchange. The connector tries to stop network I/O and release or close resources depending on stream/connection state.

Yet never equate "subscription cancelled" with "socket closed":

- In HTTP/1.1, aborting an exchange or halting body reads midway can make the physical connection unsafe to reuse, forcing closure.
- In HTTP/2, the transport may reset a single stream while keeping the shared connection alive for other streams, depending on implementation and timing.
- Once the request is sent, the server may continue processing even if the client stops reading.
- If upstream already finished, a late cancel may have no effect.
- Connection/buffer release can occur asynchronously.
- Custom application filters or blocking callbacks may keep running unless coded to cooperate with cancellation.

**Observe actual behavior** via connection pool metrics, controlled Netty logs, and mock server tests rather than inferring from calling `dispose()`.

### Do Not Block the Event Loop

In Reactor Netty, filters or callbacks performing blocking JDBC, `Thread.sleep()`, or slow synchronous SDK calls stall the event loop. Subscription cancellation will not preemptively interrupt arbitrary blocking code. Use non-blocking APIs whenever possible; if blocking work is unavoidable, isolate it on a bounded scheduler with clear concurrency caps and scoped shutdowns.

## 12. Response Body Streaming and Resource Release

Cancellation matters most when the body has not finished arriving, because an HTTP response can hold a connection/stream longer than the initiating method call.

### 12.1. JDK BodyHandlers.ofInputStream

```java
import java.io.InputStream;
import java.net.http.HttpResponse;

HttpResponse<InputStream> response = client.send(
        streamRequest, HttpResponse.BodyHandlers.ofInputStream());

try (InputStream in = response.body()) {
    // Read body within byte cap and dedicated deadline.
    // Caller owns InputStream until closed.
}
```

With `BodyHandlers.ofInputStream()`, `HttpResponse<InputStream>` may return **before the application finishes reading the body**. Cancelling the future after completion does not prove this stream closed. The caller must close the stream, bound read duration/bytes, and handle I/O exceptions.

### 12.2. OkHttp ResponseBody

```java
import okhttp3.Call;
import okhttp3.Response;

Call call = client.newCall(request);

try (Response response = call.execute()) {
    // Read response.body() within appropriate scope,
    // verifying status, Content-Type, and size.
}
// Response.close() closes the underlying ResponseBody.
```

Never let a streaming response body escape a method without an explicit owner responsible for closing it. "Cancelling the call" does not replace `try-with-resources` for a response already handed to the caller.

### 12.3. WebClient and DataBuffer

In WebClient, body extractors/codecs manage much of the resource lifecycle. If application code handles `DataBuffer` directly, you must understand buffer release and cancellation; Reactor Netty, for example, may use pooled buffers.

```java
import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferUtils;
import reactor.core.publisher.Flux;

Flux<DataBuffer> body = webClient.get()
        .uri("/v1/download")
        .retrieve()
        .bodyToFlux(DataBuffer.class)
        .doOnDiscard(DataBuffer.class, DataBufferUtils::release);
```

`doOnDiscard` helps release buffers dropped by operators, but **does not automatically release every buffer delivered to a consumer**. Custom `DataBuffer` consumers must release buffers per contract; alternatively, use Spring's file/stream writing APIs that manage cleanup.

Test cancelling mid-chunk transfer, then verify memory/resources do not grow unboundedly and the connection provider does not retain leased connections forever.

## 13. Cancellation Differs from Timeouts Across HTTP Client Phases

Dedicated timers remain necessary even with cancellation:

| Wait type | Where does it block? | Examples | Cancellation note |
|---|---|---|---|
| Pool acquire/connection request timeout | Waiting for a connection from the pool | Apache HC5 `connectionRequestTimeout`; Netty `pendingAcquireTimeout` | Request may not have been sent to server yet |
| Connect timeout | Establishing a new connection | JDK `connectTimeout`; Netty `CONNECT_TIMEOUT_MILLIS` | Does not bound server work on reused connections |
| Response/read timeout | Waiting for response/data | JDK `HttpRequest.timeout`; Netty `responseTimeout`; OkHttp `readTimeout` | Semantics vary by transport |
| Whole call timeout | Scope of one Call | OkHttp `callTimeout` | Does not span separate external calls |
| Reactive pipeline timeout | Waiting for publisher signal | Reactor `Mono.timeout` | Can cancel upstream and deliver `TimeoutException` downstream |
| Business deadline | Entire workflow | 1,500 ms for OrderService | Includes retries, backoff, JSON decode, DB |

These timers do not mechanically sum into a total SLA. A call can wait on pool, connect, write body, wait for response, and decode; multiple attempts can push total duration past business budgets.

### Deadline Example with Retries

```text
Whole-business deadline:                 1,500 ms
Inventory GET attempt 1:                   600 ms (timeout)
Backoff before retry:                      100 ms
Inventory GET attempt 2:                   400 ms
JSON validation + business logic:          150 ms
Time left for DB/remaining branch:         250 ms
                                         --------
                                         1,500 ms
```

If attempt 1 expires and the caller cancels the future/Call/subscription, any new attempt must use only the **remaining time**. Never reset the business deadline back to 1,500 ms per attempt.

### Reactor: Timeout and Retry Order Matters

```java
import java.time.Duration;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

// Illustrative policy: retry only selected transient HTTP errors on GET.
Retry retryForStock = Retry.backoff(1, Duration.ofMillis(100))
        .filter(InventoryRetryPolicy::isRetryable);

// Separate cap per subscription/attempt:
Mono<Stock> perAttempt = fetchStock()
        .timeout(Duration.ofMillis(600))
        .retryWhen(retryForStock);

// Cap across the entire retry chain and backoff:
Mono<Stock> totalDeadline = fetchStock()
        .retryWhen(retryForStock)
        .timeout(Duration.ofMillis(1200));
```

`fetchStock()` and `InventoryRetryPolicy.isRetryable(Throwable)` are application components, not built-in Reactor methods. `Retry.backoff(1, ...)` means **one extra retry**, not one total attempt.

If a policy retries all errors including `TimeoutException`, placing `timeout` **before** `retryWhen` causes repeated cancel + resubscribe cycles. Placing `timeout` **after** retry cancels the whole chain when the overall deadline expires. Use an explicit classifier and never auto-retry user-initiated cancellations.

## 14. Cancellation Does Not Prove a POST Was Not Processed

Payments are the most critical test of cancellation semantics.

```mermaid
sequenceDiagram
    participant U as User
    participant O as OrderService / Client
    participant P as Payment API
    U->>O: Confirm order #901
    O->>P: POST /payments, Idempotency-Key: order-901
    P->>P: Persist transaction and capture payment
    U-->>O: Leaves page / cancels waiting for result
    O--xP: Cancel subscription / Call / future
    Note over O: Client stops caring about response
    Note over P: Transaction may already be complete
    O->>P: Reconcile by order-901 / payment ID
    P-->>O: Actual transaction status
```

For a side-effecting `POST`:

1. Local call cancellation does not necessarily reach the server.
2. The server may commit before receiving socket close/stream reset.
3. Retrying with a **new idempotency key** causes upstream to treat it as a separate transaction.
4. Cancelling a subscription when the user closes a tab means **payment processing should not depend solely on the user HTTP request lifecycle** if safe completion/reconciliation is required.
5. Depending on architecture, use a durable command/job/outbox, persist `PENDING/UNKNOWN`, and reconcile by business key.
6. Mark `FAILED` only with contractual failure evidence or after deterministic status verification.

**Do not conflate "user closed UI" with "user requested transaction cancellation" inside a single network cancel.** Server-side transaction cancellation, if supported, is a **separate business API** with authorization, state machines, idempotency, and concurrency rules.

### Outcome Certainty Table

| Cancellation timing | What is known? | Safe to conclude server did not process? |
|---|---|---|
| WebClient publisher not yet subscribed | This exchange normally has not been created | Reasonable to say that exchange didn't run, barring other sources |
| Request in pool queue, no connection opened/bytes sent | This attempt has not sent HTTP yet | High confidence, if stage is accurately verified |
| Connecting, request not sent | Connection not yet established | Usually no app request sent on that connection, given transport evidence |
| Partial request body sent | Server may already have received data | **No** |
| Full body sent, awaiting response | Server may already have committed | **No** |
| 2xx response received, parsing | HTTP succeeded | Cancelling does not roll back server result |
| After saving to local DB | Additional local side effects exist | Cancelling HTTP does not roll back DB |

These confidence levels reflect phase analysis, not universal API guarantees across all connectors. Relying on "request not sent" requires solid transport telemetry/testing.

## 15. Cancellation, Retries, and Side Effects of Multiple Subscriptions

In WebClient, subscribing twice to the same cold HTTP `Mono` can fire **two HTTP requests**. Disposing one subscription leaves the second running independently.

```java
Mono<PaymentResponse> publisher = paymentGateway.createPayment(
        orderId, idempotencyKey);

Disposable a = publisher.subscribe(
        value -> handleFirst(value),
        error -> handleFirstError(error));

Disposable b = publisher.subscribe(
        value -> handleSecond(value),
        error -> handleSecondError(error));

a.dispose(); // Does not automatically cancel b.
```

`handleFirst`/... are application callbacks. For side-effecting calls, accidental double subscription is a design bug even if an idempotency key mitigates damage.

Never blindly attach `cache()` or `share()` to per-user/tenant results: that alters subscription/response reuse and risks cross-caller data leaks. If one operation must serve multiple consumers, design explicit lifecycle, transaction keys, and ownership-scoped caching.

### The Same Applies to CompletableFuture

If two separate `sendAsync` calls initiate a payment, cancelling future A does not cancel future B even with the same URI. Manage **operation identity** and idempotency keys. Cancellation acts on a specific handle, never deduplicating identical requests automatically.

## 16. How Do Synchronous Spring RestClient, RestTemplate, and OpenFeign Cancel?

`RestClient`, `RestTemplate`, and Spring Cloud OpenFeign in synchronous setups normally **do not return a `Call` or `CompletableFuture` directly to the caller**. For example:

```java
Stock stock = restClient.get()
        .uri("/v1/stock?sku={sku}", "A1")
        .retrieve()
        .body(Stock.class);
```

The calling thread blocks until a response or exception arrives. If submitted to an `ExecutorService` and `Future.cancel(true)` is invoked, that requests task interruption under executor/future rules; **whether the HTTP transport actually aborts I/O depends on the underlying request factory/client**, and is not a uniform RestClient contract.

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Future;

ExecutorService executor = java.util.concurrent.Executors
        .newFixedThreadPool(4);

Future<Stock> task = executor.submit(() ->
        restClient.get()
                .uri("/v1/stock?sku=A1")
                .retrieve()
                .body(Stock.class));

// At caller cancellation boundary:
task.cancel(true);
```

Illustrative example; the executor must be shut down per application lifecycle and task errors handled. `cancel(true)` here only requests task cancellation/interruption per Java contracts, **without proving** the Apache/OkHttp/JDK request factory aborted the network exchange. For stricter I/O control, prefer async/reactive APIs with documented, tested transport cancellation handles.

With Feign, `RequestInterceptor` primarily mutates outgoing requests before dispatch, **not call cancellation**. Retryers, timeouts, and HTTP transports require separate configuration; never build a global interceptor assuming user cancellations propagate to in-flight calls.

## 17. Connection Pool Lifecycle When a Request Is Cancelled

Cancellation affects how the transport returns connections to the pool:

| Scenario | Possible resource outcome | How to verify |
|---|---|---|
| Cancelled before acquiring connection | Request leaves pending queue, no connection leased | Pending drops; server receives no request |
| Cancelled during TCP connect | Socket under construction closes or transport aborts I/O | Connect attempt/FD metrics |
| Cancelled after HTTP/1.1 sent request | Connection may be closed/discarded instead of reused | Pool available/leased, reset events |
| Cancelled one HTTP/2 stream | Stream may reset while connection continues serving other streams | Stream resets and active connections |
| Response body handed to consumer | Consumer still holding stream must close it | Zero leased/buffer leaks |
| Cancelled after response completed | No remote effect; connection may already be back in pool | HTTP completion + request timeline |

Never expect `available` to always increase after cancellation: a connection aborted mid-body may be unsafe to reuse. What matters is that **leased/pending return to normal**, resources do not leak, subsequent requests proceed, and no zombie work lingers.

### Never Close the Whole Client to Cancel One Request

A singleton JDK `HttpClient`, `OkHttpClient`, or Reactor Netty `ConnectionProvider` often serves many concurrent requests. To cancel **one** request, use its dedicated handle. Closing `HttpClient` or disposing the entire pool breaks unrelated in-flight requests.

Closing clients/pools belongs to **application shutdown** or controlled transport replacement, never routine per-request cancellation.

## 18. Propagating Cancellation from a Web Request into Downstream Calls

Suppose a Spring WebFlux handler calls Inventory:

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
public class StockController {
    private final InventoryGateway gateway;

    public StockController(InventoryGateway gateway) {
        this.gateway = gateway;
    }

    @GetMapping("/stock/{sku}")
    public Mono<Stock> stock(@PathVariable String sku) {
        return gateway.getStock(sku)
                .timeout(java.time.Duration.ofSeconds(2));
    }
}
```

Here:

- The handler **returns `Mono`**, rather than calling `subscribe()` and dropping the `Disposable`.
- When the downstream subscriber cancels due to user/framework request lifecycle, cancellation can propagate into the HTTP exchange if the connector supports it.
- `timeout(2s)` bounds the pipeline where placed, without governing external work outside that pipeline.
- If `gateway.getStock` spawns detached side-effecting work via an internal `subscribe()`, cancelling the outer subscription **has no handle to that detached job**.
- In synchronous or async Spring MVC/Servlets, client-disconnect propagation differs; never assume every frontend disconnect automatically aborts running backend HTTP calls.

For work that must finish even if the user leaves the page (e.g., payments, document submission), transfer ownership to a durable workflow with persisted state; never "detach a subscription" casually without durable state, idempotency, and monitoring.

## 19. Testing Real Cancellation Using a Controllable Server

Unit testing a cancelled future or a `doFinally(CANCEL)` publisher verifies only the **API signal**, not transport-level request/connection cancellation. You need a mock HTTP server capable of stalling each stage and counting requests actually received.

### 19.1. Test Matrix

| Scenario | Setup | What to verify |
|---|---|---|
| Cancel WebClient before subscribe | Build `Mono` without subscribing | Server receives 0 requests |
| Cancel while pending in pool | Small pool max, A holds connection, B queues | B leaves queue, never appears on server |
| Cancel while connecting | Proxy/fault injection induces TCP connect stall | Resources/attempts released best effort |
| Cancel JDK future before response | Server receives request then holds response | Future cancelled; exchange may abort; server count may still be 1 |
| Cancel JDK future after completion | Mock responds immediately | Completed result remains unchanged |
| Cancel enqueued OkHttp Call | Server delays response | Call reports cancel/proper failure; response body closed |
| Cancel OkHttp Call after `onResponse` | Callback already running | Does not undo HTTP response |
| Cancel WebClient subscription | Server sends long body/chunks | `doFinally(CANCEL)`, zero connection/buffer leaks |
| `take(1)` on Flux | Upstream sends many items | Normal cancel, not reported as network incident |
| `Mono.timeout` | Server accepts then delays | Downstream `TimeoutException`, upstream `CANCEL` |
| Gateway returns HTTP 504 | Mock returns 504 within budget | HTTP status 504, not local timeout |
| Network reset | Server sends half body then closes socket | I/O error, partial response not parsed |
| HTTP/2 stream cancel | Multiple streams share connection | Cancelling one stream doesn't always close whole connection |
| POST committed then cancelled | Mock persists transaction, withholds response | Local outcome `UNKNOWN`, no duplicate payment |
| Retry after cancel | Transient GET retry configured | Caller cancellation does not spawn new retries |
| Application shutdown | In-flight calls and pool | No resource leaks; owned calls cleanly stopped |

### 19.2. Testing JDK CompletableFuture Against an HTTP Server

Test plan:

1. Mock server listens on `/slow`, increments request count, and trips a latch once full headers arrive.
2. Call `HttpClient.sendAsync(...)` with a request timeout longer than test delays.
3. Await the latch confirming the server received the request.
4. Call `future.cancel(true)`.
5. Assert the future shows cancelled status or terminates per the raced outcome described by the test.
6. Allow the server to finish simulated work (e.g., record a payment).
7. Verify **the server received and could still complete the work**, even though the client future was cancelled.
8. Check resource release and absence of lingering thread/socket leaks.

**Asserting `cancel(true)` must always return true makes tests flaky** if the future completes before cancellation runs. Coordinate phases deterministically using latches/barriers.

### 19.3. Testing Reactor Cancellation with StepVerifier

`StepVerifier` can trigger and assert cancel signals at the publisher layer:

```java
import java.util.concurrent.atomic.AtomicInteger;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

AtomicInteger cancellations = new AtomicInteger();

Mono<String> neverEnding = Mono.<String>never()
        .doOnCancel(cancellations::incrementAndGet);

StepVerifier.create(neverEnding)
        .thenCancel()
        .verify();

// To verify asynchronous callbacks/side effects in more complex
// tests, use Awaitility/latches with explicit wait bounds.
```

This tests Reactor publisher cancellation signals, **not whether WebClient closed TCP**. For network transport, point a real WebClient at a mock server and inspect request counts, pool metrics, and stream-close events.

### 19.4. HTTP/1.1 and HTTP/2 Tests Differ

Under HTTP/1.1, cancelling mid-body may discard the connection; measure subsequent connection reuse. Under HTTP/2, resetting a stream may leave the physical connection open; test with an HTTP/2-capable mock server and inspect stream-level events.

Avoid brittle assertions demanding "cancel must close the socket" across every transport/version. Assert the real cancellation contract: responses are no longer consumed, resources release within acceptable bounds, and unrelated requests remain unaffected.

## 20. Observing Cancellation: Intent, Local Outcome, and Remote Outcome

A useful metrics/tracing schema keeps dimensions separated:

| Attribute | Example | Why needed |
|---|---|---|
| `downstream.service` | `inventory` | Partner attribution |
| `operation` | `get-stock` | Separates GET/POST by business operation |
| `cancel.reason` | `user_abandoned`, `deadline`, `superseded` | Cancellation can be normal behavior |
| `cancel.requested` | true | Caller issued cancel request |
| `local.terminal_signal` | `CANCEL`, `ERROR`, `COMPLETE` | Outcome observed at checkpoint |
| `failure.kind` | `TIMEOUT`, `CONNECT`, `HTTP`, `DECODE` | Prevents misclassifying errors |
| `http.status_code` | 503 if response arrived, else null | Prevents fake 504s |
| `attempt.count` | 1, 2 | Detects retries |
| `elapsed_ms` | 310 | Latency and deadline analysis |
| `pool.leased/pending` | Per transport | Detects unreleased resources |
| `outcome.certainty` | `known_success`, `known_failure`, `unknown` | Critical for side-effecting POSTs |

Never log access tokens, cookies, card numbers, or payment bodies. Use URI templates rather than raw URLs containing user IDs or order IDs. Break down cancellations by reason rather than alerting on every `CANCEL` as a failure.

**Local state alone never reveals remote outcomes.** Knowing Payment status requires reconciliation APIs, callbacks/events, or partner transactional contracts.

### Interpreting Anomalies

- **Cancellations rise after a search UI change:** often normal due to superseding stale queries.
- **Cancellations rise alongside response timeouts:** likely slow upstream; distinguish upstream `CANCEL` from downstream `TimeoutException`.
- **Pool leased stays high after cancellation:** possible resource leak, pending cleanup, or unclosed stream consumer.
- **High POST cancellations and rising `UNKNOWN` outcomes:** investigate idempotency, deadlines, and workflow design.
- **Rising HTTP 504s:** gateway responses; do not merge into local cancel counts.

## 21. End-to-End Scenario: OrderService Calling Inventory and Payment

A Spring Boot 3.3 service runs:

```text
OrderService
  ├── GET Inventory -> read-only, safe to retry transient faults
  ├── GET Pricing   -> read-only, can run in parallel
  └── POST Payment  -> side-effecting, requires idempotency
```

Policy:

1. **Inventory/Pricing:** use WebClient/RestClient/JDK HttpClient per architecture. When the user changes SKU or deadline expires, cancel in-flight requests to save resources. Limit retries to idempotent GETs within remaining time.
2. **Payment:** once a transaction command is dispatched, transfer ownership to a persisted-state workflow; closing the browser tab must never automatically mean "cancel payment".
3. **Cancellation handles:** keep the cancelable future in JDK; keep `Call` in OkHttp; in WebClient return `Publisher` to the framework or retain `Disposable` if the app owns the subscription.
4. **Timeouts and deadlines:** configure connect/response/pool timeouts at transport, add an operation deadline, and never reset the deadline on retries.
5. **Resources:** close `InputStream`/`ResponseBody` and release `DataBuffer` per contract; never dispose shared connection pools per request.
6. **Observability:** traces record reason, terminal signal, and status if any, without inferring remote outcome from local cancel.
7. **Testing:** mock server verifies cancel before send differs from cancel after server receipt; specifically, POSTs may commit even when cancelled by the client.

### Quick Comparison of Cancellation Across Stacks

| Stack | Common cancel handle | Minimum behavior | Limitations |
|---|---|---|---|
| JDK HttpClient `sendAsync` Java 21 | `CompletableFuture.cancel(true)` | Default cancelable future tries to abort HTTP exchange | Best effort; server may have received request |
| JDK HttpClient `send` | Thread interrupt / `InterruptedException` | Default implementation tries to cancel exchange | Must restore interrupt flag; no remote guarantee |
| OkHttp | `Call.cancel()` | Attempts to stop running/queued Call | One-shot Call; must close `ResponseBody` |
| Retrofit | `Call.cancel()` | Cancels per Retrofit/transport | Does not automatically mirror every OkHttp detail |
| Spring WebClient + Reactor | `Subscription.cancel()`, `Disposable.dispose()` | Stops demand and propagates cancel upstream | May not close physical socket; no rollback |
| Reactor `Mono.timeout(...)` | Timeout operator | Cancels upstream on expiry and signals error downstream | Not a transport connect/response timeout |
| Sync RestClient/RestTemplate/OpenFeign | Task interrupt or transport-supplied handle | Depends on underlying request factory/client | No unified cancellation API on facade |

## 22. Mistakes to Avoid

1. **Treating cancellation as rollback:** clients cannot infer the server rolled back a POST.
2. **Equating HTTP 504 with local timeouts:** a status exists only when a response arrives.
3. **Treating `CompletableFuture.orTimeout` as `cancel(true)`:** timeout completion does not automatically cancel network I/O.
4. **Assuming every `CompletableFuture.cancel(true)` interrupts threads/sockets:** JDK HttpClient has custom support; generic CFs differ from `FutureTask`.
5. **Cancelling an aggregate future assuming all HTTP branches stopped:** requires explicit ownership and propagation.
6. **Cancelling after HTTP response completed without closing streams:** resources can remain open.
7. **Reusing an OkHttp `Call`:** a `Call` executes/enqueues once only.
8. **Forgetting to close OkHttp `ResponseBody`:** leaks connections/buffers.
9. **Manually subscribing inside a Spring service without keeping `Disposable`:** breaks caller-lifecycle cancellation.
10. **Using `doOnError` as a cancel hook:** cancellation is a distinct signal.
11. **Counting `doFinally(CANCEL)` as a server failure:** `take(1)` and user superseding cancel normally.
12. **Putting timeout after retry while expecting per-attempt caps:** operator order alters scope.
13. **Putting timeout before retry without an overall deadline:** multiple attempts can breach SLA.
14. **Retrying POST with a fresh idempotency key after cancel:** risks duplicate transactions.
15. **Closing the entire client/pool to cancel one request:** disrupts unrelated requests.
16. **Not measuring resource release on stream cancel:** cancellation can be asynchronous.
17. **Using a handler that sleeps after TCP accept to test connect timeout:** that tests response timeout.
18. **Assuming frontend disconnect always cancels backend HTTP calls:** depends on framework and execution model.
19. **Leaving pending queues and concurrent calls unbounded:** cancellation does not replace bulkheads/timeouts.
20. **Omitting cancellation reasons:** makes normal user cancellations indistinguishable from slow downstreams.

## 23. Self-Check Questions

1. How does cancellation differ from timeouts and HTTP errors?
2. Why does a cancelled `CompletableFuture<HttpResponse<?>>` fail to prove the server never received the request?
3. What behavior does JDK HttpClient 21 document when calling `cancel(true)` on a future from `sendAsync`?
4. Why shouldn't that behavior be assumed for every `CompletableFuture`?
5. What do `orTimeout` and `completeOnTimeout` do to future state? Do they guarantee stopping sockets?
6. Why is `CompletableFuture.allOf(...).cancel(true)` not a universal contract cancelling all child futures?
7. With synchronous `HttpClient.send`, what must be done when catching `InterruptedException`?
8. Does cancelling an OkHttp `Call` undo a POST already processed by the server?
9. Why cannot an OkHttp `Call` execute twice, while `OkHttpClient` should be reused?
10. Why must `Response` be closed after OkHttp's `onResponse` callback finishes?
11. How does `Subscription.cancel()` differ from `onError` in Reactive Streams?
12. When `Mono.timeout` fires, why can upstream see `CANCEL` while downstream sees `TimeoutException`?
13. Does `doFinally(SignalType.CANCEL)` always indicate a failure?
14. Why can `take(1)` produce a completely normal cancellation?
15. Does `Disposable.dispose()` guarantee a physical TCP connection closes?
16. When a WebClient publisher has not been subscribed to, has the HTTP exchange necessarily started?
17. Why can two subscriptions on one POST `Mono` trigger two HTTP requests?
18. If a caller holds an `InputStream` from JDK `BodyHandlers.ofInputStream()`, who closes it?
19. If a custom consumer receives Reactor `DataBuffer`s, who is responsible for releasing them?
20. Why does cancellation not replace connect, pool acquire, or response timeouts?
21. When a payment POST times out or cancels after sending, why are idempotency keys/reconciliation needed?
22. Should a user closing their browser make the backend forget an in-flight payment transaction?
23. Why do synchronous Spring RestClient/OpenFeign lack a unified `Call.cancel()` on their facades?
24. Which tests verify that cancelling before send differs from cancelling after server receipt?
25. Which metrics distinguish intentional cancellation from slow-upstream timeouts?
26. How does an HTTP/2 stream reset differ from closing a physical TCP connection upon cancellation?
27. Why check pool `leased`/`pending` after cancelling a streaming response?
28. When cancelling one branch of multiple HTTP calls, how do you avoid cancelling an operation owned elsewhere?

## 24. Version-Specific References

- Java SE 21 API: [HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html), especially `send`/`sendAsync` docs covering cancelable futures, `cancel(true)`, and best-effort exchange cancellation.
- Java SE 21 API: [CompletableFuture](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/CompletableFuture.html), covering `cancel`, `orTimeout`, and `completeOnTimeout`.
- Project Reactor 3.6 Reference: [Handling Errors and Cleaning Up](https://projectreactor.io/docs/core/3.6.12/reference/index.html), covering `doFinally`, `SignalType.CANCEL`, and resource cleanup.
- Reactor Core 3.6 API: [Mono](https://projectreactor.io/docs/core/3.6.11/api/reactor/core/publisher/Mono.html), covering `timeout`, `doOnCancel`, and `doFinally`.
- OkHttp 4.x/5.x: [OkHttp](https://square.github.io/okhttp/) and [source project](https://github.com/square/okhttp), covering `Call` lifecycle, `Call.cancel()`, and `ResponseBody` closing rules.
- Spring Framework 6.1 Reference: [WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html), covering reactive HTTP exchanges, filters, and response lifecycles.

**Takeaway:** JDK HttpClient Java 21 `CompletableFuture.cancel(true)`, OkHttp `Call.cancel()`, and Reactor `Subscription.cancel()`/`Disposable.dispose()` all express a **client-side** request to stop work, yet differ in propagation and resource cleanup. **None of these APIs guarantees the server never received the request or rolled back side effects.** Keep cancellation distinct from timeouts and HTTP statuses, manage handle ownership cleanly, close response streams, preserve business deadlines, enforce retry/idempotency rules, and test pre-send, post-send, and streaming cancellation separately. Only then can an HTTP integration stop unneeded work while keeping business state accurate.
