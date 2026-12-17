# execute, enqueue, and Handling Callbacks from Java

Suppose a Java application needs to call `GET /v1/orders/42` on a partner API. With OkHttp, a developer can use `call.execute()` to **wait for the response on the current thread**, or `call.enqueue(callback)` to **register for asynchronous result delivery**. Regardless of the choice, an HTTP status of `404`/`503` is still an **HTTP response**, the response body must still be closed, and a request timeout does not prove the partner did not process the business operation.

This lesson belongs to the **OkHttp** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. It supports the goal of building reliable HTTP clients when integrating services: URIs, headers, methods, responses, authentication, timeouts, retries, connection management, error handling, observability, and testing abnormal network scenarios. Examples are written in **Java** using the familiar `okhttp3` API from OkHttp 4.x; if using OkHttp 5.x or another version, verify the Java APIs and JDK/Android requirements for your exact project version.

## 1. From `OkHttpClient` to `Call`, `Response`, and `Callback`

| Component | Role | Lifecycle Notes |
| --- | --- | --- |
| `OkHttpClient` | Configures and coordinates HTTP, TLS, timeouts, dispatcher, cache, and connection pool | **Reuse** across the application; do not create a new client per request |
| `Request` | Describes an HTTP request: URL, method, headers, body | Can be used to create new `Call`s per contract |
| `Call` | One logical execution of a request, including internal follow-ups if any | **Execute or enqueue a Call only once**; do not invoke again on the same object |
| `Response` | Status, headers, and response body source from the HTTP stack | **Must be closed** when finished reading, including error responses |
| `ResponseBody` | Response payload consumable as stream/string/bytes | **Single-use consumption**; do not call `string()` twice |
| `Callback` | Receives `onFailure` or `onResponse` of an asynchronous call | Callback runs off the `enqueue`-calling thread; handle exceptions and thread safety |

```mermaid
flowchart TD
    A["Reusable OkHttpClient"] --> B["newCall(Request)"]
    B --> C{"Execution mode?"}
    C -->|execute| D["Blocks calling thread<br/>until Response/error"]
    C -->|enqueue| E["Dispatcher schedules<br/>and runs async"]
    E --> F{"Outcome"}
    F -->|Response received| G["Callback.onResponse"]
    F -->|I/O error before response callback| H["Callback.onFailure"]
    D --> I["try-with-resources<br/>read then close Response"]
    G --> I
    H --> J["Classify IOException<br/>and cancel/timeout"]
```

**Key takeaway:** `execute`/`enqueue` determines the *execution model*; it does not alter `GET`/`POST`/`PUT` semantics or guarantee that a request can be retried. `Callback.onResponse` signals that OkHttp received a response; it **does not mean the HTTP status is 2xx** or that the body has been completely read.

## 2. Creating a Shared `OkHttpClient`

Configuration example for a partner API:

```java
import java.util.concurrent.TimeUnit;
import okhttp3.OkHttpClient;

OkHttpClient client = new OkHttpClient.Builder()
    .connectTimeout(2, TimeUnit.SECONDS)
    .readTimeout(5, TimeUnit.SECONDS)
    .writeTimeout(5, TimeUnit.SECONDS)
    .callTimeout(8, TimeUnit.SECONDS)
    .build();
```

Each timeout serves a distinct purpose:

| Setting | General Meaning |
| --- | --- |
| `connectTimeout` | Limit for establishing a connection to the endpoint/proxy |
| `readTimeout` | Limit on waiting to read data on a connection, not equivalent to an end-to-end business deadline |
| `writeTimeout` | Limit on waiting while writing request data onto the connection |
| `callTimeout` | Total time limit for **one Call**, spanning phases such as DNS, connect, sending body, server processing/response, and OkHttp follow-ups |

These values are **examples**, not universal recommendations for every system. When business logic allows retrying multiple `Call`s, the total deadline must span **all attempts and backoff**, not just a single `callTimeout`. A short `connectTimeout` does not solve a server that returns body bytes slowly; a large `readTimeout` does not replace an overall deadline.

Manage `OkHttpClient` as a singleton/DI bean or per partner group sharing security settings. OkHttp can reuse TCP/TLS connections via its connection pool, reducing handshakes and saving resources. For a partner needing different settings, `client.newBuilder()` creates an adjusted configuration, but verify shared resources and shutdown ownership.

## 3. `execute()`: Calling Synchronously from Java

`execute()` **blocks the calling thread** until OkHttp returns a `Response` or throws an `IOException`. It fits naturally when the business flow is inherently synchronous, such as a worker processing tasks from a queue, provided timeouts and concurrent request limits are enforced.

### 3.1. Complete GET Example

```java
import java.io.IOException;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;
import okhttp3.ResponseBody;

public final class OrderSyncClient {
    private final OkHttpClient http;

    public OrderSyncClient(OkHttpClient http) {
        this.http = http;
    }

    // Example contract: GET returns 200 + JSON; 204 and 404 are other
    // outcomes to classify, not treated as order JSON.
    public String getOrderJson(String token) throws IOException {
        Request request = new Request.Builder()
            .url("https://api.partner.example/v1/orders/42")
            .get()
            .header("Accept", "application/json")
            .header("Authorization", "Bearer " + token)
            .build();

        try (Response response = http.newCall(request).execute()) {
            if (response.code() == 404) {
                throw new IOException("Order does not exist (HTTP 404)");
            }
            if (response.code() != 200) {
                throw new IOException(
                    "Unexpected partner HTTP status " + response.code());
            }

            ResponseBody body = response.body();
            if (body == null) {
                throw new IOException("HTTP 200 without JSON body");
            }
            String json = body.string();  // Consume body once.
            if (json.isEmpty()) {
                throw new IOException("HTTP 200 with empty JSON body");
            }
            return json;  // Adapter layer must still parse/validate schema.
        }
    }
}
```

The `try (Response response = ...)` block is critical: it **closes the response even when the status is an error or the parser throws an exception**. Omitting close can hold connection resources and body streams open longer, preventing the pool from reusing connections efficiently.

In the example, returning a `String` is suitable only for **small JSON payloads bounded by contract**. `ResponseBody.string()` consumes the body and may load the entire payload into memory. For large downloads, use `byteStream()`/`source()` to stream to a controlled destination, enforce size/cost limits, and close `Response` after reading.

### 3.2. Distinguishing HTTP Status from I/O Errors

```java
try (Response response = client.newCall(request).execute()) {
    int status = response.code(); // Could be 200, 404, 429, 503...
    // Inspect status, headers, and body per contract.
} catch (IOException ex) {
    // DNS/TCP/TLS/timeout or error while exchanging/reading response.
    // Do not assume ex equals HTTP 500/503.
}
```

A request receiving `503 Service Unavailable` **does not automatically throw `IOException`** just because the status is `5xx`. When a complete response is received, OkHttp returns a `Response` and application code classifies it.

Conversely, DNS failures, TLS handshake errors, timeouts, or connection resets may happen **before an HTTP response exists**; in those cases, there is no reliable `response.code()`. If the operation is a `POST` creating an order or payment, a timeout also does not prove the server has not processed it.

### 3.3. When Should You Avoid `execute()`?

Never perform long synchronous I/O on the Android **UI thread** or on an event loop / non-blocking execution thread. In server applications, running many `execute()` calls on a small thread pool can degrade throughput and cause stalling when downstream slows down. If the architecture requires non-blocking execution, `enqueue()` or a reactive abstraction may be a better fit.

## 4. `enqueue()`: Calling Asynchronously with `Callback`

`enqueue(callback)` schedules a `Call` for OkHttp to run via **`Dispatcher`** and typically returns immediately to the calling thread. When finished, OkHttp invokes **one** of two callbacks:

- **`onResponse(Call, Response)`:** an HTTP response arrived, *including* `4xx`/`5xx`. The callback is responsible for consuming and closing `Response`.
- **`onFailure(Call, IOException)`:** the `Call` failed due to an I/O issue, cancellation, or inability to obtain a response deliverable to `onResponse`. Do not rely on an HTTP status in this branch.

A subtle detail: `onResponse` is invoked when the response is ready for the application to read, **not necessarily once the entire response body has finished downloading**. Reading the body **inside `onResponse`** can still throw `IOException`; that failure must be handled inside the callback rather than expecting OkHttp to call `onFailure` a second time for the same call.

```mermaid
sequenceDiagram
    participant A as Application thread
    participant O as OkHttp Dispatcher
    participant S as API server
    A->>O: call.enqueue(callback)
    O-->>A: Returns immediately
    O->>S: HTTP request
    alt HTTP response received
        S-->>O: Status + headers + body stream
        O->>O: callback.onResponse(call, response)
        Note over O: Inspect status, read body<br/>and close response
    else Error before delivering response
        O-->>O: callback.onFailure(call, IOException)
    end
```

### 4.1. Java `Callback` Example Without Leaking Responses

```java
import java.io.IOException;
import okhttp3.Call;
import okhttp3.Callback;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;
import okhttp3.ResponseBody;

Request request = new Request.Builder()
    .url("https://api.partner.example/v1/orders/42")
    .header("Accept", "application/json")
    .build();

Call call = client.newCall(request);
call.enqueue(new Callback() {
    @Override
    public void onFailure(Call failedCall, IOException error) {
        // Network error or cancellation; no Response to close.
        // Report result to application layer in a thread-safe way.
        reportTransportFailure(error);
    }

    @Override
    public void onResponse(Call completedCall, Response response) {
        try (Response res = response) {
            if (!res.isSuccessful()) {
                // isSuccessful() is true for HTTP status 200..299.
                reportHttpFailure(res.code());
                return;
            }

            ResponseBody body = res.body();
            if (body == null) {
                reportInvalidResponse("Missing response body");
                return;
            }
            String json = body.string();
            // Parse/validate per endpoint contract.
            reportSuccess(json);
        } catch (IOException | RuntimeException error) {
            // Includes failures while reading the body inside onResponse.
            reportProcessingFailure(error);
        }
    }
});
```

`reportTransportFailure`, `reportHttpFailure`, `reportInvalidResponse`, `reportSuccess`, and `reportProcessingFailure` are **illustrative application-defined helpers**, not OkHttp APIs. They must hand results off safely across threads without blocking the dispatcher with heavy I/O or prolonged processing.

If the server returns `204 No Content` per contract, the application should handle bodyless success explicitly. The example above assumes the endpoint returns data and needs status/DTO checks tailored to the contract; **`isSuccessful()` does not guarantee a JSON body exists**.

### 4.2. Which Thread Runs the Callback?

`enqueue` callbacks run on a thread managed by OkHttp via `Dispatcher`, **not automatically on the `enqueue`-calling thread or the Android main thread**. Therefore:

- Do not update Android UI directly from a callback. Dispatch data via a `Handler`/`Executor`/appropriate state-management layer.
- Do not access unsynchronized shared variables between the callback and UI/business threads.
- Do not run heavy or long-blocking operations inside a callback; if large parsing, file writes, or computation is needed, offload to an appropriate executor while **clearly defining who owns closing the response**.
- Do not pass an open `Response` to another thread without managing lifecycle, timeouts, and stream closing; the safe pattern is usually to **read the needed data and close the response inside the callback**, then pass bounded DTOs/bytes onward.

## 5. A `Call` Must Not Be Executed Twice

Do not invoke both `execute()` and `enqueue()` on the same `Call`, or call `enqueue()` a second time after it has already run:

```java
Call call = client.newCall(request);
call.enqueue(callback);

// Wrong: this Call has already been executed.
// call.execute();        // IllegalStateException
// call.enqueue(callback); // IllegalStateException
```

If you need to send a new request:

```java
Call first = client.newCall(request);
Call second = client.newCall(request);
```

OkHttp also provides `Call.clone()` to create an unexecuted `Call` from an existing one, but **clone does not guarantee the request body is replayable**. A streaming `RequestBody` that can only be read once may be unsuitable for retry even with a new `Call` instance. For `POST`/`PATCH` with side effects, resending must also rely on an idempotency key or server-side deduplication contract.

Retry attempts must also verify that tokens/signatures remain valid, headers are preserved or regenerated per contract, and end-to-end deadlines are respected; never retry indefinitely.

## 6. `CompletableFuture`: Bridging Callbacks with Async Java APIs

In Java applications, wrapping callbacks in `CompletableFuture` lets callers chain subsequent steps, classify errors, and manage cancellation without deeply nested callbacks.

The following example shows **a fairly complete adapter**. The assumed contract for `GET /v1/orders/42` expects only `200 OK` with a non-empty JSON body; other codes are mapped to an exception carrying the status.

```java
import java.io.IOException;
import java.util.concurrent.CompletableFuture;
import okhttp3.Call;
import okhttp3.Callback;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;
import okhttp3.ResponseBody;

public final class AsyncOrderAdapter {
    private final OkHttpClient client;

    public AsyncOrderAdapter(OkHttpClient client) {
        this.client = client;
    }

    public CompletableFuture<String> fetchOrderJson(String accessToken) {
        Request request = new Request.Builder()
            .url("https://api.partner.example/v1/orders/42")
            .get()
            .header("Accept", "application/json")
            .header("Authorization", "Bearer " + accessToken)
            .build();

        Call call = client.newCall(request);
        CompletableFuture<String> future = new CompletableFuture<>();

        // cancel(true/false) on future must cancel the underlying Call I/O.
        future.whenComplete((value, error) -> {
            if (future.isCancelled()) {
                call.cancel();
            }
        });

        call.enqueue(new Callback() {
            @Override
            public void onFailure(Call failed, IOException error) {
                future.completeExceptionally(error);
            }

            @Override
            public void onResponse(Call completed, Response response) {
                try (Response res = response) {
                    if (res.code() != 200) {
                        future.completeExceptionally(
                            new PartnerHttpException(res.code()));
                        return;
                    }

                    ResponseBody body = res.body();
                    if (body == null) {
                        throw new IOException("Missing response body");
                    }
                    String json = body.string();
                    if (json.isEmpty()) {
                        throw new IOException("Empty JSON response");
                    }
                    future.complete(json);
                } catch (IOException | RuntimeException error) {
                    future.completeExceptionally(error);
                }
            }
        });

        return future;
    }

    public static final class PartnerHttpException extends IOException {
        private final int status;

        public PartnerHttpException(int status) {
            super("Partner returned HTTP " + status);
            this.status = status;
        }

        public int status() {
            return status;
        }
    }
}
```

Key characteristics of this implementation:

1. **Error classification:** `PartnerHttpException` carries the real status, while `IOException` from `onFailure` or body reading represents an I/O failure. The application can classify timeouts, TLS errors, and decode/validation failures separately.
2. **Closing response:** `try (Response res = response)` ensures closure even when JSON is missing or the future has already been cancelled.
3. **Cancellation:** `future.cancel(...)` triggers `call.cancel()`. Cancellation may cause the callback to receive an `IOException` or race with an arriving response; `CompletableFuture.complete(...)` returns `false` if the future is already completed or cancelled. Do not assume cancellation undoes business effects already applied on the server.
4. **Payload size:** `body.string()` suits bounded bodies only; large file downloads require streaming and dedicated resource/timeout handling.
5. **Execution:** `CompletableFuture` does not make callbacks non-blocking in all cases: `body.string()` still reads the body on the callback thread. Heavy work should be offloaded to another executor while closing the response at the proper time.

To consume the result:

```java
CompletableFuture<String> future = adapter.fetchOrderJson(token);

CompletableFuture<OrderDto> parsed = future.thenApplyAsync(
    json -> parseAndValidateOrder(json),
    businessExecutor);

parsed.whenComplete((order, error) -> {
    if (error != null) {
        reportFailure(error);  // May unwrap CompletionException.
    } else {
        publishOrder(order);
    }
});
```

`OrderDto`, `parseAndValidateOrder`, `businessExecutor`, and `reportFailure`/`publishOrder` belong to the application, not OkHttp. `thenApplyAsync` shifts CPU/parsing work onto an **application-managed** executor. Stages without the `Async` suffix may execute on the thread that completed the future, so avoid running blocking DB calls inside a `thenApply(...)` attached directly after the callback.

**Important limitation:** `CompletableFuture.orTimeout(...)` only completes the Java future with a timeout exception; it does not automatically `cancel()` an in-flight OkHttp `Call`. Use OkHttp's `callTimeout` or explicit cancellation wiring to `Call` if I/O must stop at the deadline.

## 7. Dispatcher, Queuing, and Concurrency

`OkHttpClient` uses **`Dispatcher`** to coordinate asynchronous calls and enforce limits on concurrently executing requests. These are request-scheduling limits, **not** connection pool sizes or deadlines.

```java
import java.util.concurrent.TimeUnit;
import okhttp3.Dispatcher;
import okhttp3.OkHttpClient;

Dispatcher dispatcher = new Dispatcher();
dispatcher.setMaxRequests(32);
dispatcher.setMaxRequestsPerHost(8);

OkHttpClient client = new OkHttpClient.Builder()
    .dispatcher(dispatcher)
    .connectTimeout(2, TimeUnit.SECONDS)
    .callTimeout(8, TimeUnit.SECONDS)
    .build();

int running = dispatcher.runningCallsCount();
int queued = dispatcher.queuedCallsCount();
```

`32` and `8` are illustrative only; choose values via load testing, latency profiling, partner quotas, and system capacity. When asynchronous calls exceed these limits, requests **wait in the dispatcher queue**. Capping running calls **does not bound queue growth**. The application may need a semaphore, bounded work queue, rate limiter, or backpressure mechanism before calling `enqueue()`.

If callbacks hold worker threads too long parsing huge bodies or waiting on databases, throughput for other calls drops. To avoid this:

- Read and close responses appropriately for body size.
- Move heavy business work to a controlled executor.
- Monitor `queuedCallsCount()`, `runningCallsCount()`, latency, timeouts, error rates, and per-host limits.
- Do not equate `maxRequestsPerHost` with TCP connection count: HTTP/2 can multiplex multiple streams over one connection.

Synchronous `execute()` blocks the **caller's thread**. Dispatcher limits for asynchronous calls do not replace dedicated concurrency limits for synchronous work in the application. If a service uses both `execute()` and `enqueue()`, account for total load from both paths against the same downstream.

## 8. `cancel()` and State Races

`Call.cancel()` instructs OkHttp to stop pending or active work:

```java
Call call = client.newCall(request);
call.enqueue(callback);

// When user cancels the operation or business deadline expires:
call.cancel();
boolean cancelled = call.isCanceled();
```

Understand accurately:

- Cancelling **does not** mean the server never received the request; the server may have processed a POST before client cancellation took effect.
- The callback may have already entered `onResponse` before `cancel()` ran; if the body is still being read, cancellation can cause a read error.
- `onFailure` caused by cancellation usually delivers an `IOException`; do not classify every `IOException` as a "broken network" when `call.isCanceled()` is true and cancellation was recorded.
- `isCanceled()` only indicates that cancellation was requested on the `Call`; it **does not** prove no response or server-side effect occurred.
- With `CompletableFuture` or UI state, callbacks may finish **late after the user no longer cares**. Use a state machine or one-shot completion guard; always close the response even if the result is discarded.

If business logic needs to abort a batch queue, `Dispatcher.cancelAll()` can cancel calls managed by that dispatcher. Use it only when **ownership scope is clear**, because a shared `Dispatcher` may serve multiple parts of the application. Never cancel requests belonging to unrelated modules indiscriminately.

## 9. Retries: Callbacks Do Not Decide Whether an Operation Is Safe

OkHttp includes mechanisms to handle connections, redirects, and certain recoverable failures depending on configuration—such as `retryOnConnectionFailure(...)`. That option **does not** replace a business retry policy for `429`, `503`, or payment POSTs, and does not guarantee every body can be re-sent.

| Scenario | Observed Behavior | Handling |
| --- | --- | --- |
| `GET` encounters transient connection error | `onFailure` or `execute` throws `IOException` | May retry with attempt limits and backoff if deadline permits |
| `GET` receives `503` | `onResponse` delivers status `503` | Classify status and `Retry-After`; do not treat as `onFailure` |
| `POST /payments` processed by server, response lost | May experience timeout/reset | Do not issue a new `Call` without an idempotency key or reconciliation |
| `PUT` sends a single-read stream body | Semantically idempotent, but body is not replayable | Construct a fresh body source or stable snapshot before considering retry |
| `401` or redirect to another origin | HTTP response received, possibly internal follow-up | Verify auth/redirect policy; avoid leaking tokens |
| `onResponse` fails with I/O error while reading body | Callback received headers/status, then body dropped | Do not expect a second `onFailure`; classify body-read error |

A `Call` executes once; **every application-level retry must use a new `Call`**, preserving the idempotency key/intent and ensuring the request body is replayable. When both an SDK and the application layer retry, actual requests hitting the server can multiply exponentially; measure actual traffic with a stub/gateway.

**Never retry blindly inside `onFailure`**. If a POST finished sending its body and timed out waiting for a response, the server-side state is **unknown**. The callback only provides an I/O signal; retry decisions require knowledge of the API contract.

## 10. Reading Response Bodies Properly

| Read Method | Characteristics | When to Use |
| --- | --- | --- |
| `body.string()` | Decodes and consumes entire content into a String; single-read | Small, bounded JSON/text |
| `body.bytes()` | Loads entire content into `byte[]`; single-read | Small bodies needing raw byte inspection |
| `body.byteStream()` | Reads incrementally as a stream | Large downloads needing resource and size bounds |
| `body.source()` | Okio data source supporting streaming reads | Okio-integrated code, streaming |
| `response.peekBody(maxBytes)` | Previews part of a response without consuming the main stream | Bounded debugging; **never** log sensitive data |

When `onResponse` runs, do not retain `Response` past the end of the callback unless there is an explicit ownership transfer model. If the callback hands the stream off to another thread, define strict closing, cancellation, and IOException handling rules; mistakes lead to connection leaks.

Note that `Content-Type` in a response is only what the server **declares**. A `200` with an HTML body when JSON was requested must be classified as a contract violation. A valid `204` must not be forced into a JSON parse error. For `4xx/5xx` error bodies, never log raw payloads if they might contain customer data or tokens.

## 11. Observing Errors and Protecting Data

For an adapter calling partner APIs, keep observability fields bounded:

```text
partner=shipping-api
method=GET
route=/v1/orders/{id}
execution=enqueue
http_status=503
error_kind=remote_http_error
elapsed_ms=304
retry_attempt=1
trace_id=<trace-id>
```

When no HTTP response arrived, omit `http_status` and classify `error_kind=transport_timeout`, `dns_failure`, `tls_handshake`, or `cancelled` based on the identified cause. Never fabricate `http_status=500` simply because the client caught an `IOException`.

OkHttp supports **interceptors** for consistent headers/policies and **`EventListener`** for observing stages such as DNS, connect, TLS, request/response, and call completion/failure. When instrumenting, avoid recording `Authorization`, cookies, access tokens, sensitive query strings, or payment bodies. Prefer route templates over full URIs to avoid data exposure and high metric cardinality.

When using asynchronous callbacks, propagate correlation/trace context explicitly if your platform stores them in `ThreadLocal`. Do not assume callbacks run on a thread carrying the caller's MDC.

## 12. Testing with `MockWebServer`

To verify `execute` and `enqueue` behavior, use **OkHttp MockWebServer** as a loopback HTTP stub. Tests should verify method, URI, headers, status, callbacks, and actual request counts—not merely mock `client.newCall(...)`.

### 12.1. JUnit 5 Example: HTTP `503` Goes to `onResponse`

The example below uses `okhttp3.mockwebserver.MockWebServer` (using the test artifact matching your OkHttp version) and JUnit 5. It verifies that a `503` response enters `onResponse`, **not** `onFailure`, merely because the status is non-2xx.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;
import java.io.IOException;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import okhttp3.Call;
import okhttp3.Callback;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;

class OkHttpCallbackTest {
    @Test
    void http503GoesToOnResponseNotOnFailure() throws Exception {
        MockWebServer server = new MockWebServer();
        server.enqueue(new MockResponse()
            .setResponseCode(503)
            .setBody("temporary unavailable"));
        server.start();

        try {
            OkHttpClient client = new OkHttpClient();
            Request request = new Request.Builder()
                .url(server.url("/v1/orders/42"))
                .get()
                .build();

            CountDownLatch done = new CountDownLatch(1);
            AtomicInteger onResponseCount = new AtomicInteger();
            AtomicInteger onFailureCount = new AtomicInteger();
            AtomicInteger httpStatus = new AtomicInteger(-1);

            client.newCall(request).enqueue(new Callback() {
                @Override
                public void onFailure(Call call, IOException error) {
                    onFailureCount.incrementAndGet();
                    done.countDown();
                }

                @Override
                public void onResponse(Call call, Response response) {
                    try (Response res = response) {
                        httpStatus.set(res.code());
                        onResponseCount.incrementAndGet();
                    } finally {
                        done.countDown();
                    }
                }
            });

            assertTrue(done.await(3, TimeUnit.SECONDS));
            assertEquals(1, onResponseCount.get());
            assertEquals(0, onFailureCount.get());
            assertEquals(503, httpStatus.get());
            assertNotNull(server.takeRequest(3, TimeUnit.SECONDS));
            assertEquals(1, server.getRequestCount());
        } finally {
            server.shutdown();
        }
    }
}
```

The test uses timeouts to prevent hanging forever if the callback is never invoked. Under heavy CI load, choose timeouts appropriate for the environment. `server.takeRequest(...)` verifies the server actually received the request, while `getRequestCount()` catches unintended extra requests.

### 12.2. Additional Cases for the Test Suite

| Scenario | Expectation |
| --- | --- |
| `execute` receives `200` with JSON | Returns response, reads once, and closes body |
| `execute` receives `404`/`503` | Returns `Response` with status; does not throw IOException solely from status |
| `enqueue` receives `201`/`204` | Runs `onResponse`, handles presence/absence of body per contract |
| `enqueue` hits DNS/TLS/connection refused | `onFailure` receives IOException; no fabricated HTTP status |
| Server sends headers then resets mid-body | `onResponse` may have started; body-read error handled inside callback |
| `call.cancel()` while queued | Call cancelled without leaking response/task |
| `call.cancel()` after server receives POST | Does not conclude server failed to execute the transaction |
| Future cancelled | Adapter propagates cancellation to Call; late callback does not overwrite state |
| Concurrent competing requests | Dispatcher enforces running limits; calls may queue |
| Unusually large body | Size limit enforced; `body.string()` not called unconditionally |
| `429` with `Retry-After` | Retry policy uses status/header, idempotency, and deadline |
| One-shot request stream needing resend | Rejects replay when payload cannot be recreated |
| Across many requests | Responses all closed; connection pool not exhausted by leaks |

## 13. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Creating a new `OkHttpClient` per request | Loses connection reuse, adds handshakes and threads | Reuse client across service lifecycle |
| Not closing `Response` in `onResponse` | Leaks body streams and connection resources | `try (Response res = response)` |
| Treating `onFailure` as the handler for all `4xx/5xx` | HTTP errors go unhandled by status | Check `code()`/`isSuccessful()` in `onResponse` |
| Assuming entering `onResponse` guarantees body reading succeeds | Misses resets/timeouts during body reads | Catch IOException while consuming response |
| Calling `execute()` again on the same `Call` | `IllegalStateException` | Create a new `Call`; verify safe retry |
| Calling `body.string()` twice | Body already consumed once | Read once, store bounded result |
| Parsing huge JSON directly on callback thread | Degrades dispatcher throughput | Stream or offload CPU work to a separate executor |
| Using `future.orTimeout` without cancelling Call | I/O continues after caller gives up | Use `callTimeout`, explicit cancellation, and cleanup |
| Treating dispatcher limits as global throttling for all requests | Queue can grow unbounded; sync calls block callers | Application-level bounded concurrency / rate limiting |
| Retrying POST directly inside `onFailure` | Risk of duplicate orders/payments | Idempotency key/reconciliation and retry budget |
| Updating UI directly in callback | Violates thread confinement | Dispatch onto UI/main thread |
| Logging raw responses/bodies/tokens for debugging | Sensitive data leakage | Log status/route/trace and normalized errors |

## 14. Practice Scenario

A `ShippingService` uses OkHttp to call three endpoints: `GET /shipments/42`, `POST /labels`, and `DELETE /draft-labels/42`. The API experiences timeouts, the gateway can return `503`, and users can cancel label generation.

**Question 1 — Should you use `execute` or `enqueue`?** If the business flow runs on a synchronous worker with bounded concurrency, `execute` can fit well. If it must return immediately without blocking the caller thread, use `enqueue`, callbacks, or a `CompletableFuture` bridge.

**Question 2 — When `GET` returns `503`, which callback fires?** `onResponse`, if a valid HTTP response was received. Read `Retry-After` if present and evaluate bounded retry eligibility.

**Question 3 — If reading JSON inside `onResponse` hits a connection reset, will `onFailure` also be called?** Do not rely on that. The callback already received the response; catch IOException directly in the body-reading block.

**Question 4 — The user cancels the future while `POST /labels` is sending; is it guaranteed no label was created?** No. `call.cancel()` only stops client-side work; the server may have already created the label. Lookup or reconcile using an idempotency key or intent ID.

**Question 5 — Can you call `enqueue` a second time on the same `Call` on timeout?** No. You must create a new Call, and only resend if business rules and the body source allow it.

**Question 6 — Does setting `Dispatcher.setMaxRequests(500)` always make the system faster?** No. Downstream capacity, bandwidth, pools, CPU/heap, callbacks, and quotas can become bottlenecks; measure load and apply backpressure.

## 15. Checklist for a Reliable Java OkHttp Adapter

- [ ] Reuse a single `OkHttpClient`, with timeouts configured to match SLAs and end-to-end deadlines.
- [ ] Choose `execute` for threads permitted to block; `enqueue` for flows needing async callbacks.
- [ ] Never execute a `Call` more than once; create a new `Call` when a valid retry is needed.
- [ ] Distinguish `onFailure(IOException)` from `onResponse(Response)`, including `4xx/5xx` responses.
- [ ] Catch **body-reading errors inside `onResponse`**, without expecting a second callback.
- [ ] Close `Response` on every branch, including HTTP errors, decode failures, cancellation, and exceptions.
- [ ] Handle `204`/empty bodies, media types, malformed JSON schemas, and oversized bodies explicitly.
- [ ] Never update UI directly or run long CPU/DB-blocking tasks on callback threads.
- [ ] When using `CompletableFuture`, propagate cancellation to `Call` and coordinate late arrivals.
- [ ] Monitor `Dispatcher`, queued/running calls, and enforce application-level concurrency/rate limits.
- [ ] Retry based on **method, idempotency contract, body replayability, error type, and deadline**; never retry POST blindly.
- [ ] Maintain HTTP stub tests for `200`, `204`, `404`, `429`, `503`, timeouts, TLS, resets, and cancellation.
- [ ] Log method, route template, status, retries, latency, and trace IDs without exposing tokens or sensitive payloads.

**Remember:** **`execute()`** blocks the calling thread; **`enqueue(Callback)`** delegates execution to the OkHttp Dispatcher and reports outcomes via `onResponse` or `onFailure`. Error HTTP statuses still flow through `onResponse` once a response arrives; reading the body inside the callback can still fail, and **`Response` must always be closed**. In Java, combining `CompletableFuture`, cancellation, concurrency control, and abnormal-network testing yields dependable HTTP adapters without turning retries into business hazards.
