# Asynchronous Calls with sendAsync and CompletableFuture

## 1. Why Does an HTTP Client Need Asynchronous Execution?

A service-integration application often has to call multiple external APIs. For example, an Order service may need to read **inventory**, **pricing**, and **customer status** before returning a result. Each call can take hundreds of milliseconds due to DNS, TLS, network hops, gateways, and server processing time. If synchronous HTTP is used sequentially, the total waiting time can approach the sum of each API's latency.

The JDK has provided `java.net.http.HttpClient` since Java 11. In addition to the synchronous `send()` method, it provides **`sendAsync()`**, which returns a `CompletableFuture<HttpResponse<T>>` so the application can describe how to process data **when the response becomes ready** instead of blocking the calling thread.

This lesson belongs to the **JDK HttpClient** chapter of the **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`** module: designing reliable HTTP clients for integration applications, from URIs, headers, methods, and responses to authentication, timeouts, retries, connection management, observability, and network fault testing. The topic of this lesson is **asynchronous sending with `sendAsync` and composing results via `CompletableFuture`**, not building a new reactive framework.

After completing this lesson, you will be able to:

- Distinguish `send()` and `sendAsync()` calls and understand what happens when a future completes or fails.
- Use `thenApply`, `thenCompose`, `thenCombine`, `allOf`, `handle`, `exceptionally`, and `whenComplete` for their intended purposes.
- Preserve status, headers, and body, and distinguish **HTTP 4xx/5xx** from **connection/timeout errors**.
- Configure timeouts and handle cancellation in a controlled manner; avoid confusing future completion with guaranteed server-side termination.
- Limit concurrent in-flight requests, prevent callbacks from blocking critical threads, observe, and test abnormal network scenarios.

## 2. Execution Model: send vs. sendAsync

| Criterion | `HttpClient.send(...)` | `HttpClient.sendAsync(...)` |
| --- | --- | --- |
| Return type | `HttpResponse<T>` | `CompletableFuture<HttpResponse<T>>` |
| Calling thread | Waits until the operation completes per body handler or fails | Receives a future and can continue performing other work |
| Getting result | Uses `response.statusCode()`, `body()` directly | Registers callbacks/operators or waits at an appropriate boundary |
| Connection errors | Typically throws `IOException`; can be interrupted with `InterruptedException` | Future completes exceptionally; code handles via completion stages |
| HTTP 4xx/5xx status | Can receive a normal `HttpResponse` | Future can still complete **technically normally** with an `HttpResponse` containing an error status |
| Best suited for | Synchronous business flows, sequential batches, simple logic | Multiple independent I/O calls, async coordination, avoiding blocking the calling thread |

**"Asynchronous" does not mean "everything executes on a new thread you own."** JDK HttpClient manages I/O and internal tasks; `CompletableFuture` callbacks may execute on the thread completing the future or another thread depending on the operator and executor. Do not assume a callback always runs on a fixed "HTTP worker thread."

### 2.1. Lifecycle of an Asynchronous Call

```mermaid
sequenceDiagram
    participant App as Business thread
    participant Client as JDK HttpClient
    participant API as Inventory API
    App->>Client: sendAsync(request, bodyHandler)
    Client-->>App: CompletableFuture immediately
    Note over App: Continue processing or register callbacks
    Client->>API: HTTP request
    API-->>Client: Status + headers + body
    Client-->>App: Complete future with HttpResponse
    Note over App: thenApply / thenCompose / whenComplete
```

When using `BodyHandlers.ofString()`, the future typically completes once **the body has been received and decoded into a string** or an error occurs. With some streaming handlers, such as `ofInputStream()`, the future can complete as soon as the stream is ready, **before the application finishes reading the body**. Therefore, "the future has completed" must be interpreted **according to the contract of the BodyHandler** in use.

## 3. JDK Components to Remember

| Component | Role |
| --- | --- |
| `HttpClient` | Transport config, connect timeout, proxy, redirects, HTTP version; should be reused |
| `HttpRequest` | Describes URI, method, headers, body publisher, and per-request timeout |
| `HttpResponse<T>` | Holds `statusCode()`, `headers()`, `body()`, `uri()`, `version()` |
| `HttpResponse.BodyHandler<T>` | Determines how to receive/decode the body, dictating type `T` |
| `CompletableFuture<T>` | Represents a future result; supports transformation, composition, error handling, and cancellation |
| `CompletionStage<T>` | Interface for chaining asynchronous steps; `CompletableFuture` is an implementation |

Two common overloads:

```java
CompletableFuture<HttpResponse<String>> textFuture =
        client.sendAsync(request, HttpResponse.BodyHandlers.ofString());

CompletableFuture<HttpResponse<byte[]>> binaryFuture =
        client.sendAsync(request, HttpResponse.BodyHandlers.ofByteArray());
```

These are **two separate requests if both lines are executed**. Do not resend just to "read the body in two formats"; choose the right body handler upfront. The library also provides an overload for HTTP/2 server push with `PushPromiseHandler`, though push support depends on the server and environment and is unnecessary for most JSON API calls.

## 4. Java 11+ Example: Asynchronous GET and Reading the Full Response

The full example below uses a hypothetical Inventory API. The code focuses on `sendAsync`, timeouts, and inspecting status/headers/body; the illustrative URL **is not an active endpoint**.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;

public final class AsyncInventoryDemo {
    private static final HttpClient CLIENT = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .build();

    public static CompletableFuture<HttpResponse<String>> fetchStock() {
        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create(
                        "https://inventory.example.com/v1/stocks/SKU-42"))
                .timeout(Duration.ofSeconds(5))
                .header("Accept", "application/json")
                .header("X-Client-Name", "order-service")
                .GET()
                .build();

        return CLIENT.sendAsync(
                request,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
    }

    public static void main(String[] args) {
        CompletableFuture<Void> completion = fetchStock()
                .thenAccept(response -> {
                    int status = response.statusCode();
                    String contentType = response.headers()
                            .firstValue("Content-Type")
                            .orElse("(missing)");

                    System.out.println("HTTP status: " + status);
                    System.out.println("Content-Type: " + contentType);
                    System.out.println("HTTP version: " + response.version());

                    if (status == 200) {
                        // Does not automatically validate JSON/schema.
                        System.out.println(
                                "Body characters: " + response.body().length());
                    } else {
                        System.out.println("Need to classify HTTP status " + status);
                    }
                });

        // Wait only at the CLI program boundary so main does not exit early.
        try {
            completion.join();
        } catch (CompletionException error) {
            System.err.println("HTTP call failed: "
                    + error.getCause());
        }
    }
}
```

Key distinctions:

1. `fetchStock()` **returns a future immediately**, without waiting for the response like `send()`.
2. `thenAccept(...)` executes when the call achieves a future-level normal result; inspecting `statusCode()` is the application's responsibility.
3. `join()` in `main` **does block the thread**. This is an intentional choice at a CLI boundary; never place `join()` inside an asynchronous pipeline or on a WebFlux event loop.
4. The example does not print tokens or the full body. In real systems, the response must be decoded into a DTO, schema-validated, and have its status handled per the API contract.
5. `HttpClient` is created once; reusing it enables connection reuse and avoids configuring a new transport per request.

## 5. CompletableFuture: Choosing Operators by Business Question

`CompletableFuture` has many methods, but choosing becomes clearer if you ask: *Do I want to transform a result, send a subsequent call, combine calls, or handle errors?*

| Operator | Meaning | Typical Purpose |
| --- | --- | --- |
| `thenApply(value -> result)` | Synchronous result transformation | From `HttpResponse<String>` to validated DTO/metadata |
| `thenAccept(value -> ...)` | Consumes result without returning a new value | Record metrics/push result to a controlled sink |
| `thenRun(() -> ...)` | Runs an action without using prior result | Notify that a step completed |
| `thenCompose(value -> future)` | Chains a **dependent future** and flattens | Receive order ID then call order details |
| `thenCombine(other, (a,b) -> c)` | Combines **two independent futures** | Merge stock and price |
| `allOf(futures...)` | Waits for all futures to complete | Aggregate a group of requests |
| `whenComplete((value,error) -> ...)` | Observes result or error, usually keeping outcome unchanged | Metrics and logging without modifying data |
| `exceptionally(error -> fallback)` | Recovers on error with a fallback value | Use fallback cache for GET when policy permits |
| `handle((value,error) -> result)` | Converts either success or failure into a new result | Format a typed `Result` |
| `thenApplyAsync(..., executor)` | Runs transformation on specified executor | Offload heavy CPU parsing from completion thread |

**Two common error misconceptions:**

- `thenApply(...)` runs only if the previous stage **completed normally**. A `503` response still enters `thenApply`, because `sendAsync` does not automatically treat HTTP 503 as exceptional completion.
- `exceptionally(...)` runs only if the future **completed exceptionally**. It will **not run solely because of status 404/503** unless you explicitly turn those statuses into errors.

## 6. Classifying HTTP Status Before Converting to Data

An integration adapter should not pass `response.body()` up to a service as if every `2xx` is valid data and every `4xx` is an IOException. You can separate **receiving the response** from **mapping the result**.

Example converting `CompletableFuture<HttpResponse<String>>` to `CompletableFuture<String>`:

```java
import java.net.http.HttpResponse;
import java.util.concurrent.CompletableFuture;

public static CompletableFuture<String> expectStockBody(
        CompletableFuture<HttpResponse<String>> responseFuture) {
    return responseFuture.thenCompose(response -> {
        int status = response.statusCode();
        if (status == 200) {
            return CompletableFuture.completedFuture(response.body());
        }
        if (status == 404) {
            return CompletableFuture.failedFuture(
                    new IllegalStateException("SKU not found"));
        }
        return CompletableFuture.failedFuture(
                new IllegalStateException("Inventory API: HTTP " + status));
    });
}
```

This snippet illustrates a **hypothetical contract**: `200` is success and `404` is not found. In production, create error types containing **status, API name, business error code, `Retry-After` if present, and a sanitized request ID**, rather than just a string. Never dump full error bodies or auth headers into exceptions/logs.

Because `CompletableFuture.failedFuture(...)` is a Java 9+ API, it works on Java 11+. Once a stage receives a `503` response and returns a failed future, downstream error-handling operators receive the exceptional completion signal. This is an **adapter decision**, not the default behavior of `sendAsync`.

### 6.1. "HTTP Success" Does Not Equal Business Validity

Suppose the server returns `200` and JSON `{"available":-2}`. Both the future and JSON parser may succeed, yet domain rules require non-negative quantities. The adapter must validate schema and data before publishing results. Errors worth distinguishing include:

| Type | Example | Has HTTP Status? |
| --- | --- | --- |
| HTTP error | `404`, `429`, `503` | Yes |
| Transport error | DNS failure, TLS handshake error, connect timeout | May have no response at all |
| Body/decoder error | Truncated JSON, wrong media type/schema | May have already received status `200` |
| Business error | Negative stock quantity violating contract | Usually has response, but data is unusable |

## 7. Coordinating Two Independent Calls with thenCombine

Suppose Order Placement needs to call **Stock** and **Price**; the two APIs do not depend on each other's data. Sending concurrently lets potential wait time approach the slower call plus overhead, rather than always being the sum of both latencies.

```mermaid
flowchart TD
    A["Start order processing"] --> B["sendAsync: GET stock"]
    A --> C["sendAsync: GET price"]
    B --> D["thenCombine: merge both responses"]
    C --> D
    D --> E["Validate status, body, and business rules"]
```

Java example:

```java
import java.net.http.HttpResponse;
import java.util.concurrent.CompletableFuture;

CompletableFuture<HttpResponse<String>> stockFuture =
        client.sendAsync(stockRequest, HttpResponse.BodyHandlers.ofString());

CompletableFuture<HttpResponse<String>> priceFuture =
        client.sendAsync(priceRequest, HttpResponse.BodyHandlers.ofString());

CompletableFuture<String> combined =
        stockFuture.thenCombine(priceFuture, (stock, price) -> {
            if (stock.statusCode() != 200 || price.statusCode() != 200) {
                throw new IllegalStateException(
                        "Unable to aggregate price and stock");
            }
            // Illustrates combining two bodies, without DTO parsing yet.
            return "stock=" + stock.body() + "; price=" + price.body();
        });
```

Variables `client`, `stockRequest`, and `priceRequest` are assumed to be created beforehand. **Both `sendAsync` calls are initiated before** `thenCombine` waits for results; hence they can proceed concurrently. If you need to ensure a value is fetched only after another call returns, use `thenCompose` (next section).

**Error note:** if one future fails, `combined` may complete exceptionally. That **does not prove the remaining request was cancelled**. Do not assume combining futures stops I/O or releases all running tasks.

## 8. Dependent Calls with thenCompose, Avoiding Nested Futures

For example, the first API returns a transaction ID, and the second API needs that ID to look up status:

```java
CompletableFuture<String> transactionIdFuture = fetchTransactionId();

CompletableFuture<String> statusFuture =
        transactionIdFuture.thenCompose(transactionId ->
                fetchTransactionStatus(transactionId));
```

`fetchTransactionId()` and `fetchTransactionStatus(String)` are illustrative methods returning `CompletableFuture<String>`. `thenCompose` waits for the first result, then **starts** the second call with the received ID, and returns a single flat future.

Comparison:

```java
// Nested future: usually not the desired result.
CompletableFuture<CompletableFuture<String>> nested =
        transactionIdFuture.thenApply(id -> fetchTransactionStatus(id));

// Flattened future: caller only deals with one stage.
CompletableFuture<String> flat =
        transactionIdFuture.thenCompose(id -> fetchTransactionStatus(id));
```

**URI data warning:** if an ID from the first API is placed into the path of the second call, you must use a URI builder/encode path segments and validate against the contract. Never concatenate untrusted input directly into URIs, especially when `/`, `?`, `#`, or Unicode may be present.

## 9. Aggregating Multiple Calls with allOf

`CompletableFuture.allOf(...)` waits for a set of futures. It returns `CompletableFuture<Void>`, **and does not automatically collect a list of `HttpResponse`s**. After `allOf` completes normally, you can read values from each individual future.

```java
import java.net.http.HttpResponse;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.stream.Collectors;

List<CompletableFuture<HttpResponse<String>>> futures =
        requests.stream()
                .map(request -> client.sendAsync(
                        request, HttpResponse.BodyHandlers.ofString()))
                .collect(Collectors.toList());

CompletableFuture<Void> all = CompletableFuture.allOf(
        futures.toArray(new CompletableFuture<?>[0]));

CompletableFuture<List<HttpResponse<String>>> responses =
        all.thenApply(ignored ->
                futures.stream()
                        .map(CompletableFuture::join)
                        .collect(Collectors.toList()));
```

Assume `requests` is a valid `List<HttpRequest>` and `client` is configured. After `all` completes normally, each `join()` inside the aggregation step **does not wait further** because all futures have already completed. If any future fails, `all` completes exceptionally and the normal aggregation step does not run.

**Important:** `allOf` does not limit concurrency. If `requests` contains tens of thousands of elements, the code above can launch tens of thousands of pending requests, overloading the client, proxies, and target API. You must design **in-flight limits**, batch sizes, or bounded queues before issuing requests.

## 10. Limiting Concurrent Requests and Avoiding Unbounded Fan-Out

Asynchronous does not mean "resource-free." Every request can consume sockets/streams, buffers, DNS/TLS, connection-pool slots, and partner API quotas. A tight loop calling `sendAsync` without limits can lead to:

- `429 Too Many Requests` from the server or gateway;
- growing pending-request queues and high memory usage;
- cascading timeouts and load-amplifying retries;
- unfairness across different types of work;
- holding many bodies awaiting decoding in RAM.

An illustration of **in-flight limiting by failing fast on overload**:

```java
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;

public final class BoundedSender {
    private final HttpClient client;
    private final Semaphore permits = new Semaphore(20);

    public BoundedSender(HttpClient client) {
        this.client = client;
    }

    public CompletableFuture<HttpResponse<String>> send(HttpRequest request) {
        if (!permits.tryAcquire()) {
            return CompletableFuture.failedFuture(
                    new RejectedExecutionException(
                            "Exceeded 20 in-flight requests"));
        }

        try {
            return client.sendAsync(
                    request, HttpResponse.BodyHandlers.ofString())
                    .whenComplete((response, error) -> permits.release());
        } catch (RuntimeException error) {
            permits.release(); // Avoid leaking permit if initiation fails.
            return CompletableFuture.failedFuture(error);
        }
    }
}
```

Key takeaways:

- `tryAcquire()` **does not wait**; if 20 requests are already in flight, the new call is rejected immediately. This is a **small bulkhead**, not a fair queue or full rate limiter.
- With `BodyHandlers.ofString()`, the permit is released when the future completes (both success and error) and the body has been collected per contract.
- If switching to `BodyHandlers.ofInputStream()`, the future may complete **before the body is fully read**. In that case, releasing the permit in `whenComplete` may be **too early**; manage the permit until the stream is closed/consumed.
- The limit of 20 is illustrative only and must be determined based on latency, quotas, upstream limits, and load-test measurements.
- If queuing is desired, add a **bounded queue**, deadlines, and a backpressure/rejection strategy; do not turn "20 in-flight" into "unbounded pending."

A system with multiple retry layers across the HTTP client, gateway, and service mesh must coordinate an **overall total attempt limit**, rather than measuring only initial logical requests and ignoring actual retry volume hitting the backend.

## 11. Timeouts: Distinguishing HTTP Timeout from Future Timeout

For a reliable client, timeout is not a single number.

| Mechanism | Scope | What to Pay Attention To |
| --- | --- | --- |
| `HttpClient.Builder.connectTimeout(Duration)` | Limits time to establish a **new connection** | Reused connections may not need a new connect; `HttpConnectTimeoutException` is a connection-related timeout |
| `HttpRequest.Builder.timeout(Duration)` | Limits time waiting for a request's response per JDK API | On expiration, request may fail with `HttpTimeoutException`; do not infer backend did not process |
| `CompletableFuture.orTimeout(...)` | Sets deadline for **future completion** | On expiration future completes exceptionally with `TimeoutException`; does not automatically guarantee background I/O was cancelled |
| Business deadline | Limits entire processing, possibly across multiple APIs/attempts | Must include connection, processing, retries, queue, and decode times; requires cross-layer coordination |

Example:

```java
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://api.example.com/v1/stocks/SKU-42"))
        .timeout(Duration.ofSeconds(3))
        .GET()
        .build();

CompletableFuture<HttpResponse<String>> future =
        client.sendAsync(request, HttpResponse.BodyHandlers.ofString());

future.orTimeout(4, TimeUnit.SECONDS);
```

`orTimeout` mutates **the future itself** (returning the same object), rather than creating an independent copy. In this example, the 3-second HTTP request timeout typically fires before the 4-second future limit; however, actual timing depends on connection stage, body handler, and scheduler.

**Do not use `orTimeout` as a guarantee that the socket will close, server processing will abort, or a POST will roll back.** When the business deadline expires, the application may need to cancel/cut off processing and limit downstream attempts per policy. Measure/test cancellation behavior with the JDK and HTTP versions in deployment.

### 11.1. completeOnTimeout Does Not Turn an Unknown Result into a Correct One

`completeOnTimeout(fallback, delay, unit)` can return a value upon expiration. This is worth considering for **GET requests where cached/fallback data is acceptable**, but you should never turn a timed-out `POST /payments` request into "payment succeeded" via a default value. Always distinguish real results, cached results, unknown states, and errors.

## 12. Exception Handling in CompletableFuture Chains

`sendAsync` can fail due to DNS, TLS, connect timeout, connection reset, request body publisher, or response body handler. The future completes exceptionally; calling `join()` typically raises `CompletionException` wrapping the cause, while `get()` may throw `ExecutionException`.

Example observing errors **without swallowing them**:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutionException;

static Throwable unwrap(Throwable error) {
    Throwable current = error;
    while ((current instanceof CompletionException
            || current instanceof ExecutionException)
            && current.getCause() != null) {
        current = current.getCause();
    }
    return current;
}

CompletableFuture<HttpResponse<String>> future =
        client.sendAsync(request, HttpResponse.BodyHandlers.ofString());

CompletableFuture<HttpResponse<String>> observed =
        future.whenComplete((response, error) -> {
            if (error != null) {
                Throwable cause = unwrap(error);
                System.err.println(
                        "HTTP transport/processing failure: "
                                + cause.getClass().getSimpleName());
            } else {
                System.out.println(
                        "Received HTTP status: " + response.statusCode());
            }
        });
```

Assume `client` and `request` are already created. `whenComplete` is suitable for recording metrics and **sanitized** logs; if the callback does not throw a new error, downstream stages preserve the prior result or error.

Intentional recovery example:

```java
CompletableFuture<String> cachedOrLive =
        fetchPublicCatalog()
                .exceptionally(error -> loadLastKnownCatalog());
```

`fetchPublicCatalog()` returns `CompletableFuture<String>`, and `loadLastKnownCatalog()` returns a cached string. This approach **is only valid if business rules allow stale data** and only after proper error classification. Never use `exceptionally(error -> "")` unconditionally, because it hides authentication errors, contract errors, and invalid business states.

### 12.1. How Do thenApply, handle, and exceptionally Affect Errors?

| Usage | When Normal | When Upstream Fails |
| --- | --- | --- |
| `thenApply(fn)` | Invokes `fn` and returns transformed result | Skips `fn`, propagates error |
| `whenComplete(observer)` | Observes, keeps value | Observes, usually keeps original error |
| `exceptionally(recover)` | Keeps value | Invokes `recover` to produce replacement value |
| `handle((value,error) -> result)` | Allows transforming value | Allows transforming error into a result |
| `thenCompose(fnReturningFuture)` | Chains next stage | Does not call next step, propagates error |

Place error handling **at business boundaries**: error handlers at the HTTP adapter classify failures; services decide whether cache fallback is permitted; controllers or batch entrypoints decide error codes/event emission.

## 13. Cancelling CompletableFuture: Cancelling the Wait Does Not Guarantee Cancelling Side Effects

When a user cancels a transaction or an overall deadline expires, the application may call:

```java
CompletableFuture<HttpResponse<String>> inFlight =
        client.sendAsync(request, HttpResponse.BodyHandlers.ofString());

// An operation in the lifecycle manager decides to cancel.
boolean cancelled = inFlight.cancel(true);
```

In the JDK HttpClient implementation, cancelling the future returned by `sendAsync` may **attempt to cancel the HTTP exchange**, but this is **best effort**: cancellation may close a connection or reset a stream and does not guarantee the server stops processing. The `cancelled` return value only indicates whether the future transitioned to cancelled state per the API, **not that the server rolled back the request**.

Additionally:

- Cancelling a **dependent future** does not automatically propagate to all upstream futures/requests. If orchestration comprises multiple requests, manage each request's lifecycle per policy.
- For `POST` with side effects, a lost response or late cancellation can leave an **unknown state**. Use an idempotency key or a status-lookup API.
- When the caller no longer needs the data, continuing to read a large body unchecked wastes resources. For streaming bodies, provide appropriate stream-closing/subscription-cancellation mechanisms.
- Never treat `cancel(true)` as an "HTTP rollback"; HTTP does not provide transactional rollback that way by default.

## 14. Where Do Callbacks Execute?

Operators without the `Async` suffix such as `thenApply(...)` may run on the thread that completes the future or the thread registering the callback if the future is already complete. Consequently, **parsing huge payloads, calling blocking JDBC, or performing heavy I/O** directly inside callbacks can impact critical pipeline threads.

To isolate a processing step from the completion stage's execution context, use an application-managed executor:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

ExecutorService parsingPool = Executors.newFixedThreadPool(4);

try {
    CompletableFuture<ParsedStock> parsed =
            client.sendAsync(request, HttpResponse.BodyHandlers.ofString())
                    .thenApplyAsync(response -> {
                        if (response.statusCode() != 200) {
                            throw new IllegalStateException(
                                    "HTTP " + response.statusCode());
                        }
                        return parseStock(response.body());
                    }, parsingPool);

    ParsedStock stock = parsed.join(); // Only at CLI/test boundary.
    useStock(stock);
} finally {
    parsingPool.shutdown();
}
```

`ParsedStock`, `parseStock(...)`, and `useStock(...)` are illustrative application APIs, not built-in JDK classes. For long-lived services, **do not create/shutdown an executor per request**: manage executors per application lifecycle. If `parseStock` uses a JSON library, perform schema validation and body-size limiting before passing data to business logic.

`HttpClient.Builder.executor(...)` also allows configuring an executor for client asynchronous activities. That **does not guarantee all application callbacks always run on that exact executor**. When you need to control a specific processing step, specify the executor explicitly on `thenApplyAsync`/`thenComposeAsync`.

## 15. Asynchronous Execution Does Not Replace Retry and Idempotency Policies

Suppose you send a payment creation request:

```java
HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://payments.example.com/v1/payments"))
        .timeout(Duration.ofSeconds(5))
        .header("Content-Type", "application/json")
        .header("Idempotency-Key", paymentOperationKey)
        .POST(HttpRequest.BodyPublishers.ofString(
                jsonPayload, StandardCharsets.UTF_8))
        .build();

CompletableFuture<HttpResponse<String>> future =
        client.sendAsync(request, HttpResponse.BodyHandlers.ofString());
```

`paymentOperationKey` and `jsonPayload` are prepared by business logic. **The `Idempotency-Key` header prevents duplicates only when the target API genuinely supports and defines its semantics.** Never assume the server understands this key automatically.

Suppose the body was sent successfully but the response was lost, so the future completes exceptionally. The client **cannot know for sure** whether the server created the transaction. If retrying, you must:

1. Check the **HTTP method and idempotency contract**; `GET` is generally safer to retry, while `POST` with side effects should not be retried by default.
2. Keep the **same idempotency key** when retrying the *same logical operation* if the contract specifies it; new operations must get distinct keys.
3. Control attempt count, total deadline, jittered backoff, and `Retry-After` when the API returns `429`/`503` appropriately.
4. Combine with concurrency/rate limits; avoid client, gateway, and service mesh all retrying multiple times and amplifying load.
5. If the outcome remains unknown, **query status** or route the transaction into a reconciliation workflow rather than arbitrarily declaring failure or success.

`CompletableFuture.exceptionally(...)` or `handle(...)` **is not a retry policy**. To actually retry, you must **conditionally issue a new HTTP attempt** and manage attempt state.

## 16. Reading Bodies Asynchronously and Managing Resources

`BodyHandlers.ofString()` fits small text/JSON responses. `BodyHandlers.ofByteArray()` holds binary contents in memory. Both can put pressure on memory if the server returns large or unbounded payloads.

Other options to understand:

- `ofFile(path)` writes content to a file; you must manage HTTP status, file location, and cleanup when downloads fail. Do not assume a `404` status prevents the file from being written if the body handler was chosen to write.
- `ofInputStream()` provides a stream for the application to read; **you must close the stream** when done and not equate future completion with the entire body being read.
- `ofLines()`, `ofPublisher()`, or other handlers support streaming data-processing models; read each handler's contract and manage lifecycle.
- When status is `429` or `503`, error bodies can also be large; restrict logging raw bodies and avoid holding unbounded data in RAM.

Example reading a stream with `ofInputStream()`:

```java
import java.io.InputStream;
import java.net.http.HttpResponse;
import java.util.concurrent.CompletableFuture;

CompletableFuture<Long> processed =
        client.sendAsync(request, HttpResponse.BodyHandlers.ofInputStream())
                .thenApply(response -> {
                    try (InputStream body = response.body()) {
                        if (response.statusCode() != 200) {
                            throw new IllegalStateException(
                                    "HTTP " + response.statusCode());
                        }
                        return countBytesWithLimit(body, 10_000_000L);
                    } catch (java.io.IOException error) {
                        throw new java.io.UncheckedIOException(error);
                    }
                });
```

`countBytesWithLimit(...)` is an illustrative function that must **read in chunks and stop if the limit is exceeded**; it is not a JDK API. This `thenApply` snippet can **block the callback-running thread** while reading the stream. In systems requiring high parallel I/O, move the blocking read step to a bounded executor using `thenApplyAsync(..., executor)` or choose a non-blocking consumption method. Always close the stream even on unexpected statuses.

## 17. Observability, Tracing, and Lifecycle Management

For an asynchronous request, observability data to capture includes:

| Data | Why It Matters |
| --- | --- |
| Target API name, normalized route, and method | Pinpoints failing upstream without exposing sensitive full URIs |
| HTTP status when response exists | Distinguishes `404`, `429`, `503`, etc. |
| Exception type when no response exists | Distinguishes DNS/TLS/connect timeout/body-read error |
| Duration from send to future completion | Measures latency of the operation aligned with body handler semantics |
| In-flight and rejected request counts | Detects excessive fan-out and resource exhaustion |
| Retry count and remaining deadline | Prevents attempt amplification and business-budget overruns |
| Correlation/trace ID | Connects logs across client, gateway, and services |

A simple timing pattern:

```java
long startedNanos = System.nanoTime();

CompletableFuture<HttpResponse<String>> measured =
        client.sendAsync(request, HttpResponse.BodyHandlers.ofString())
                .whenComplete((response, error) -> {
                    long elapsedMs = java.util.concurrent.TimeUnit.NANOSECONDS
                            .toMillis(System.nanoTime() - startedNanos);
                    if (error != null) {
                        recordTransportFailure(elapsedMs, unwrap(error));
                    } else {
                        recordHttpStatus(elapsedMs, response.statusCode());
                    }
                });
```

`recordTransportFailure(...)` and `recordHttpStatus(...)` are application-defined methods. **Recording a status does not mean business logic succeeded**: if downstream JSON/schema validation fails in a later stage, emit a separate metric for decode/contract errors.

If using `traceparent` per W3C Trace Context or a contract-defined request ID, attach them to **each HttpRequest** in a controlled manner. Never put Bearer tokens, API keys, cookies, or sensitive bodies into logs. Metrics should use low-cardinality route names/methods/statuses; never use random IDs or full URIs as labels.

## 18. Testing sendAsync Against Controlled Network Failures

Do not test solely by sending requests to a live Internet API; external network conditions are difficult to reproduce reliably. Use an **HTTP test server** (in-process or mock server) to deterministically return responses, introduce delays, drop connections, and count received requests.

### 18.1. A Small JDK Test Server

Java includes the `jdk.httpserver` module with `com.sun.net.httpserver.HttpServer`, useful for basic tests. Example server with a single JSON-returning endpoint:

```java
import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;

HttpServer server = HttpServer.create(
        new InetSocketAddress("127.0.0.1", 0), 0);

server.createContext("/stock", exchange -> {
    byte[] body = "{\"sku\":\"SKU-42\",\"available\":3}"
            .getBytes(StandardCharsets.UTF_8);
    exchange.getResponseHeaders().add(
            "Content-Type", "application/json");
    exchange.sendResponseHeaders(200, body.length);
    try (java.io.OutputStream out = exchange.getResponseBody()) {
        out.write(body);
    }
});

server.start();
int port = server.getAddress().getPort();
// Use http://127.0.0.1:<port>/stock for test requests.
// After testing: server.stop(0).
```

This is a **component snippet** placed in test setup, not a complete class with `main()`. When needed, add the `jdk.httpserver` module to the build/runtime configuration for your JDK. A localhost test server is a tool for checking HTTP logic; deep TLS, proxy, HTTP/2, or network reset cases require other suitable test tools.

### 18.2. Test Matrix

| Scenario | Server/Transport Behavior | Expectation |
| --- | --- | --- |
| Valid `200` JSON | Fast response with small body | Future completes normally; status and body match |
| `204 No Content` | Empty body | Does not parse empty JSON; returns contract-compliant result |
| `404` | Error HTTP response with valid body | `sendAsync` can still complete with `HttpResponse`; adapter classifies it |
| `429` + `Retry-After` | Rate limiting | Records status/hint; does not retry endlessly |
| `503` | Server temporarily failing | Bounded retry policy, if safe |
| Invalid JSON schema | `200` with invalid body | Future succeeds at HTTP level but validation reports data error |
| Connection refused | No server listening on port | Future completes exceptionally; no fabricated HTTP status |
| Server delay | Sleeps longer than request timeout | Future fails per appropriate timeout |
| Connection drop mid-body | Server sends partial body then drops | Does not treat body as complete; releases resources |
| Two independent GETs | Return responses with different latencies | `thenCombine` aggregates only when both have data |
| Dependent future | API A provides ID for API B | `thenCompose` calls B only after A succeeds |
| Many requests | Sends beyond allowed threshold | In-flight limiter rejects/queues per policy |
| Cancellation | Cancel future while request is in flight | Client finishes lifecycle cleanly, does not assume server rolled back |
| POST written but response lost | Server writes then closes connection | No duplicate transaction created; requires idempotency/reconciliation |
| Heavy callback | Large body parsing or intentional blocking | Protects executor/concurrency, does not stall whole pipeline |

For concurrency tests, use `CountDownLatch`/controlled synchronization to confirm both requests were genuinely dispatched before either returns a response, rather than relying on `Thread.sleep` and timing luck. Verify both **the number of requests received by the backend** and the number of completed futures, as retries/cancellations can cause those two numbers to differ.

## 19. Production Readiness Checklist

Before using `sendAsync` in an integration application, confirm:

1. **Client reuse:** Is there a suitable `HttpClient` sharing the same transport, proxy, TLS, connection, and auth context policy?
2. **Contract-compliant requests:** Are URI, method, headers, auth, and body publisher right, with per-request timeout set?
3. **Status/headers/body:** Are 2xx/3xx/4xx/5xx classified, `Retry-After` read when needed, and body size/decoding bounded?
4. **Pipeline matching dependency type:** Independent calls use `thenCombine`/`allOf`; dependent calls use `thenCompose`; no unnecessary nested futures?
5. **No accidental blocking:** `join()`/`get()` appears only at boundaries needing to wait; heavy callbacks have dedicated executors?
6. **Load bounding:** Are there in-flight limits, bounded queues, rate limits/quotas, and overall retry control?
7. **Structured errors:** Are HTTP errors, transport errors, timeouts, decode errors, and business errors clearly separated?
8. **Cancellation and streaming:** Is body handler completion timing understood; are streams closed and in-flight requests managed?
9. **Idempotency:** Do write operations have deduplication or state verification?
10. **Observability/testing:** Are latency, statuses, errors, attempt counts, and in-flight counts measured; are timeouts, resets, 429/503, and truncated bodies tested?

## 20. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "`sendAsync()` always runs the request on a new thread." | The API returns a future; transport and executors are managed by the JDK per implementation. |
| "Without calling `join()`, the request is not sent." | `sendAsync` already initiates the asynchronous operation; `join` merely waits for the result. |
| "`join()` is async because it is on CompletableFuture." | `join()` **blocks the calling thread** until the future completes. |
| "HTTP 500 automatically fails the future." | `sendAsync` can complete normally with a 500 status response; the adapter must classify it. |
| "`thenApply` and `thenCompose` are the same." | `thenCompose` flattens a future returned from a dependent step. |
| "`allOf` automatically limits concurrency and returns a list of responses." | `allOf` does not limit requests and returns `CompletableFuture<Void>`. |
| "Cancelling the future guarantees cancelling the transaction on the server." | Cancellation is best effort on the client and does not guarantee rollback of side effects. |
| "`orTimeout` guarantees closing the connection immediately." | It sets a deadline for future completion; stopping the HTTP exchange is a separate matter. |
| "`ofInputStream()` future completing means the file finished downloading." | The stream may still need to be read and closed after future completion. |
| "You can retry GET/POST infinitely because it is async." | Retries must respect contract, idempotency, quotas, backoff, and deadlines. |
| "A million futures use no resources because they don't block." | Sockets, buffers, queues, CPU, connection slots, and quotas remain bounded. |
| "Reading the body as JSON completes error handling." | You still have statuses, headers, schemas, business rules, and transport errors. |

## 21. Summary

`HttpClient.sendAsync(...)` is the JDK's way to send HTTP requests **without forcing the calling thread to wait for the response at the call site**. `CompletableFuture<HttpResponse<T>>` allows transforming results with `thenApply`, chaining dependent steps with `thenCompose`, combining independent calls with `thenCombine`, and aggregating groups with `allOf`. Error-handling operators such as `whenComplete`, `handle`, and `exceptionally` serve distinct purposes and must be chosen intentionally.

In real integrations, **asynchrony is only an execution model**. The HTTP client still has to read status/headers/body, distinguish HTTP errors from network errors, bound concurrency, configure timeouts, manage cancellation/streaming, and protect write operations from duplicate retries. When these decisions are placed at proper adapter boundaries and tested under abnormal network conditions, `sendAsync` enables efficient I/O coordination while keeping application behavior correct.
