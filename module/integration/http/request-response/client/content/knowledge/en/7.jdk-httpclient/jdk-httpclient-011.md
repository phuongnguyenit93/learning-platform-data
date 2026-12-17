# Closing Streams, Cancelling Calls, and Managing HttpClient Lifecycle in Java 21

## 1. Why Is Resource Lifecycle Part of Reliability?

In the **JDK HttpClient** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module, knowing how to build requests and read responses is only half the job. An HTTP client also manages TCP/TLS connections, HTTP/2 streams, buffers, asynchronous tasks, and response-body readers. If an application forgets to consume or close streams, cancels calls improperly, or continually creates and closes `HttpClient`s, resources can be held longer than expected, timeouts become hard to diagnose, and application shutdown becomes slow or hangs.

This lesson focuses on **Java 21**: closing response `InputStream` and `Stream<String>`, handling `CompletableFuture` cancellation, organizing a shared `HttpClient`, and using lifecycle methods `shutdown()`, `awaitTermination(...)`, `shutdownNow()`, and `close()`. Examples align with designing reliable HTTP clients for service integration: timeouts, retries, authentication, error handling, observability, and abnormal network testing.

Three resource types to distinguish:

| Object | Role | Who Is Responsible for Completion? | Consequence of Neglecting |
| --- | --- | --- | --- |
| `HttpClient` | Manages HTTP configuration, connections, and tasks | Client owner, usually the application or service container | Client/pool lives too long; hard to shut down cleanly |
| `HttpResponse<InputStream>`, `HttpResponse<Stream<String>>` | Allows incremental reading of response body | Code receiving the body must read fully or close it | Exchange/connection can stay held; client `close()` may wait |
| `CompletableFuture<HttpResponse<T>>` from `sendAsync` | Represents an in-flight or completed request | Initiating code/orchestrator decides timeouts, cancellation, and result handling | Unneeded tasks keep running; call may have already produced side effects |

**Key distinction:** closing a **response body** is not closing **`HttpClient`**; cancelling a `CompletableFuture` does not mean the server definitely skipped processing the request; and `HttpClient.close()` is not something to call after each individual request.

## 2. Lifecycle of a Call: Response Bodies Can Outlive send()

The HTTP client builds the request, sends it over an existing or new TCP/TLS connection, receives status and headers, and supplies the body to the application. When the sending method finishes depends on the **BodyHandler**.

~~~mermaid
flowchart TD
    A["Create or obtain shared HttpClient"] --> B["Send HttpRequest"]
    B --> C["Receive HTTP headers and status"]
    C --> D{"BodyHandler?"}
    D -- "ofString / ofByteArray" --> E["Buffer response body in memory"]
    D -- "ofFile" --> F["Write body to file"]
    D -- "ofInputStream / ofLines" --> G["Return live body reader"]
    D -- "ofPublisher" --> H["Publisher emits bytes on demand"]
    E --> I["Process content and status"]
    F --> I
    G --> J["Read completely or close stream"]
    H --> K["Subscribe, read completely, or cancel subscription"]
    J --> I
    K --> I
    I --> L["Reuse HttpClient for next request"]
    L --> M["On app shutdown: shut down client"]
~~~

With `BodyHandlers.ofString()` or `ofByteArray()`, the JDK normally collects the entire body before `send()` returns the response. The advantage is simplicity; the drawback is high memory consumption if the body is huge or an external service returns an unexpectedly large error page.

With `BodyHandlers.ofInputStream()`, `send()` can return **after receiving headers**, while the application still has to read the body from `InputStream`. Receiving `HttpResponse<InputStream>` therefore **does not prove the response body has been completely read**. The same applies to `ofLines()` and `ofPublisher()`.

### 2.1. Responsibility Table by BodyHandler

| BodyHandler | Value of `response.body()` | Manual Close/Consumption Needed? | Notes |
| --- | --- | --- | --- |
| `ofString()` | `String` | No response stream to close | Watch body size limits if server is untrusted |
| `ofByteArray()` | `byte[]` | No response stream to close | Can use significant heap with large bodies |
| `ofFile(path)` | `Path` | No response stream held by caller | Caller manages destination file, partial files on error, and file lifecycle |
| `ofInputStream()` | `InputStream` | **Yes**: read to EOF or `close()` | Close across all paths, including error status/parse failure |
| `ofLines()` | `Stream<String>` | **Yes**: `Stream.close()` after use | Terminal operations like `limit(10)` do not replace closing the stream |
| `ofPublisher()` | `Flow.Publisher<List<ByteBuffer>>` | **Yes**: subscriber must consume or cancel subscription | Watch backpressure and abandoned subscribers |

### 2.2. Why Reading the Full Body Helps Connection Reuse

Persistent HTTP connections can return to a ready state for another request once the previous body finishes with proper framing. If the caller closes the response stream early, the library may have to discard the HTTP/1.1 connection or reset an HTTP/2 stream; exact behavior depends on protocol and implementation.

Do not **read an entire huge error body unboundedly** just to keep a connection alive. For a very large error response, capping readable bytes is essential for security and memory; then close the stream to release the exchange. Treat losing reuse of a single connection as an acceptable cost to bound risk.

## 3. Closing InputStream with try-with-resources

Basic pattern with a GET request downloading content to a file:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.time.Duration;

public final class StreamDownload {
    public static void download(
            HttpClient client, URI uri, Path destination)
            throws IOException, InterruptedException {

        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(20))
                .header("Accept", "application/octet-stream")
                .GET()
                .build();

        HttpResponse<InputStream> response = client.send(
                request, HttpResponse.BodyHandlers.ofInputStream());

        // Open stream and guarantee closing it across all paths.
        try (InputStream body = response.body()) {
            if (response.statusCode() != 200) {
                throw new IOException(
                        "Unexpected HTTP status: " + response.statusCode());
            }

            Path parent = destination.toAbsolutePath().getParent();
            Path temp = Files.createTempFile(
                    parent, "http-download-", ".part");
            try {
                try (OutputStream output = Files.newOutputStream(temp)) {
                    body.transferTo(output);
                }
                // Publish file only after copying succeeds.
                Files.move(temp, destination,
                        StandardCopyOption.REPLACE_EXISTING);
            } finally {
                Files.deleteIfExists(temp);
            }
        }
    }
}
~~~

This example transfers response bytes to a temporary file and moves it to the target file once copying finishes. When atomicity is needed, consider `ATOMIC_MOVE` if the filesystem supports it and provide a fallback policy. When high content integrity is needed, check checksum/size per contract before publishing the file.

Points to note:

1. **The response stream is closed** on unexpected status, file write failure, or successful transfer.
2. **Never read long error bodies** merely to populate an exception message. Keep only status and permitted diagnostic fields.
3. **Temp files are cleaned up** even if `transferTo(...)` or `Files.move(...)` throws.
4. **The client belongs to the caller**; `download()` does not close the client—it manages only the resources it created and received for this request.
5. If a thread is interrupted, preserve the interrupted state at the call layer; e.g., declare `InterruptedException` so callers decide.

In multithreaded apps, one `HttpClient` can serve many requests. Closing the client inside a single file-download method breaks concurrent and subsequent callers sharing that client.

### 3.1. Reading a Bounded Prefix of an Error Body

If you need external error details, limit the bytes read directly from **the InputStream itself**, and extract only permitted fields after verifying content and schema.

~~~java
import java.io.InputStream;
import java.net.http.HttpResponse;

static void inspectError(HttpResponse<InputStream> response)
        throws Exception {
    final int maxBytes = 4096;

    try (InputStream body = response.body()) {
        // Read at most 4097 bytes to detect whether budget was exceeded.
        byte[] prefix = body.readNBytes(maxBytes + 1);
        boolean truncated = prefix.length > maxBytes;

        System.out.println("status=" + response.statusCode());
        System.out.println("errorBodyTruncated=" + truncated);

        // Do not log raw prefix directly.
        // Parse error code only if body is complete, small, and schema-valid.
    }
}
~~~

`readNBytes(4097)` does not guarantee the rest of the body was consumed; thanks to `try-with-resources`, the stream is still closed. Truncating strings after using `ofString()` to buffer tens of MB **does not** provide comparable memory protection.

### 3.2. Closing Even When JSON Parsing Fails

When streaming-parsing JSON, place parsers/readers inside `try-with-resources` and clarify who closes the underlying stream. With wrappers like `InputStreamReader`, closing the wrapper normally closes the underlying stream; still, document ownership so nothing is forgotten or closed prematurely if shared. If a parser returns early, close the body even if remaining bytes were unread.

## 4. ofLines(): Stream<String> Must Also Be Closed

For line-oriented text data, `BodyHandlers.ofLines()` provides a Java `Stream<String>`. This is **not** just an in-memory collection of strings; it is backed by reading the HTTP response body.

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.stream.Stream;

static void previewLines(HttpClient client, URI uri)
        throws Exception {
    HttpRequest request = HttpRequest.newBuilder(uri)
            .GET()
            .build();

    HttpResponse<Stream<String>> response = client.send(
            request, HttpResponse.BodyHandlers.ofLines());

    try (Stream<String> lines = response.body()) {
        if (response.statusCode() != 200) {
            return;
        }
        lines.limit(10).forEach(System.out::println);
    }
}
~~~

Even though `limit(10)` only consumes ten lines, the stream must still be closed. Terminal operations like `forEach`, `count`, `findFirst`, or `limit(...)` **do not automatically close every Stream**. Reading to EOF usually lets the connection be reused; exiting early still requires closing the stream to release resources.

Also consider encoding, maximum line count, and maximum line length. Against a server returning infinite or huge lines, limiting element count alone does not cap bytes or total time.

## 5. ofPublisher(): Managing Subscribers and Backpressure

`BodyHandlers.ofPublisher()` returns a `Flow.Publisher<List<ByteBuffer>>`. An HTTP response publisher may only begin emitting bytes once subscribed and given demand by the subscriber.

Lifecycle concept:

~~~mermaid
sequenceDiagram
    participant H as HttpClient
    participant P as Response Publisher
    participant S as Subscriber
    H-->>P: Response headers received
    S->>P: subscribe()
    P-->>S: onSubscribe(subscription)
    S->>P: subscription.request(n)
    P-->>S: onNext(List<ByteBuffer>)
    alt Read entire response
      P-->>S: onComplete()
    else Body no longer needed
      S->>P: subscription.cancel()
    end
~~~

A subscriber is responsible for:

- Storing `Flow.Subscription` when receiving `onSubscribe`.
- Calling `request(n)` with valid demand and handling `onNext`, `onError`, and `onComplete`.
- Calling `subscription.cancel()` when remaining chunks are no longer needed.
- Bounding buffers and guaranteeing completion/cancellation signals along exception branches.

If there is no subscriber or the subscriber stops requesting bytes without cancelling, the HTTP exchange may stay pending and delay client shutdown. Cancelling the subscription releases resources, yet does not guarantee the server never received the request or processed data.

When integrating reactive stacks, understand ownership boundaries between JDK's `Flow.Publisher`, Reactor `Flux`, and stream operators; never assume dropping a publisher reference automatically closes the connection.

## 6. Cancelling Asynchronous Requests via CompletableFuture

JDK `HttpClient.sendAsync(...)` returns `CompletableFuture<HttpResponse<T>>`. In Java 21, **cancelling the future returned by sendAsync** asks the HTTP client to attempt cancelling the associated exchange and releasing resources early; it is not proof that cancellation succeeded on the server.

~~~mermaid
sequenceDiagram
    participant App as Application
    participant F as CompletableFuture
    participant H as HttpClient
    participant S as Server
    App->>H: sendAsync(request)
    H-->>App: future
    H->>S: HTTP request
    alt Response arrived
       S-->>H: Response
       H-->>F: complete(response)
       F-->>App: Result
    else Caller times out or cancels
       App->>F: cancel(true)
       F->>H: Request exchange cancellation
       Note over H,S: May close connection / reset stream
       Note over S: Server may have received and processed request
    end
~~~

### 6.1. Example Cancelling When Waiting Too Long

Example using `BodyHandlers.ofString()` for a small-response JSON API, combining request timeout with a caller-side wait limit:

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public final class AsyncCancellationExample {
    public static void check(HttpClient client, URI uri)
            throws Exception {
        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(4))
                .header("Accept", "application/json")
                .GET()
                .build();

        CompletableFuture<HttpResponse<String>> call =
                client.sendAsync(
                        request, HttpResponse.BodyHandlers.ofString());

        try {
            HttpResponse<String> response =
                    call.get(5, TimeUnit.SECONDS);
            System.out.println(response.statusCode());
        } catch (TimeoutException e) {
            // Cancel on the original future returned by sendAsync.
            call.cancel(true);
            throw e;
        } catch (InterruptedException e) {
            call.cancel(true);
            Thread.currentThread().interrupt();
            throw e;
        }
    }
}
~~~

**Explanation:** in the example, `request.timeout(4s)` is managed by `HttpClient`; `get(5s)` bounds the waiting thread. At the caller level, `get(...)` might expire due to scheduling jitter or implementation details, so the example still includes `cancel(true)`. In production, enforce a **total deadline** spanning retries/orchestration and track which timeout type actually occurred.

An `ExecutionException` from `get(...)` (for instance wrapping `HttpTimeoutException` or `IOException`) should be classified by `getCause()` at the adapter layer; this example lets it propagate to the caller.

### 6.2. What Can Cancelling a Future Do?

- **Not guaranteed to stop immediately.** Cancelling an HTTP exchange can take time and depends on transmission state.
- **Does not guarantee the request was not sent.** For a payment/order-creating `POST`, the server may have committed before the caller cancelled.
- **Can affect connections.** Cancelling an HTTP/1.1 exchange may close the connection; in HTTP/2 it may reset the stream, impacting that stream and in some cases the connection.
- **Do not rely on `mayInterruptIfRunning` assuming a specific thread will definitely be interrupted.** `CompletableFuture.cancel(true)` is not a general thread-interruption contract; HTTP exchange cancellation comes from `HttpClient.sendAsync` behavior.
- **Once a future completes, `cancel(...)` does not undo the result.** If the body handler returned a stream right after headers, stream ownership must still be resolved.

### 6.3. Be Careful When Chaining Asynchronous Stages

Example:

~~~java
CompletableFuture<HttpResponse<String>> original =
        client.sendAsync(request,
                HttpResponse.BodyHandlers.ofString());

CompletableFuture<Integer> mapped =
        original.thenApply(HttpResponse::statusCode);
~~~

If the caller only invokes `mapped.cancel(true)`, **there is no guarantee** it cancels `original`'s HTTP exchange. When cancellation is required, define explicit propagation from higher-level tasks down to the root future, or use an abstraction with clear cancellation semantics.

Similarly, `CompletableFuture.orTimeout(...)` marks the future expired per the CompletableFuture API, yet **should not be treated as proof the underlying HTTP exchange was stopped and released**. Prefer setting `HttpRequest.timeout(...)` on the request, while also cancelling the root future when the caller's deadline ends.

### 6.4. Difference When BodyHandler Returns a Stream

With `sendAsync(..., BodyHandlers.ofInputStream())`, the future can **complete when response headers arrive**, while the body is read afterward. If body-processing code hangs or stops reading, calling `cancel` on the already-completed future usually does not stop body reading. You must close the held `InputStream` (or cancel the publisher's `Flow.Subscription`).

This is why response body ownership must be separated clearly from `CompletableFuture` ownership.

## 7. Interrupting Synchronous Calls and InterruptedException

With `client.send(...)`, Java raises `InterruptedException` when the waiting thread is interrupted in a way the implementation detects. Proper handling preserves thread cancellation semantics:

~~~java
try {
    HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString());
    handleResponse(response);
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    throw new IllegalStateException(
            "HTTP call interrupted", e);
}
~~~

In the example, `request` and `handleResponse` are application-defined components. If the method declares `throws InterruptedException` for callers to handle, you can let it propagate instead of translating to `IllegalStateException`; when catching and mapping, restore the interrupt flag.

**An interruption cannot prove the server rolled back.** If the call was sent, server-side outcome may be *unknown*. For operations with side effects, callers must rely on idempotency keys, operation IDs, or status-lookup APIs before retrying.

### 7.1. Four Cancellation Scenarios to Distinguish

| Scenario | Signal | Resource Handling |
| --- | --- | --- |
| Synchronous request interrupted | `InterruptedException` | Restore interrupt flag or propagate exception; close body if already received |
| Unfinished `sendAsync` future cancelled by caller | `cancel(true)` | Requests cancelling HTTP exchange; unsure if server already processed |
| Future already completed with `InputStream` | `cancel` usually does not help | Close or read through received stream |
| Mid-read stream/publisher no longer needed | `InputStream.close()` or `Subscription.cancel()` | Releases remaining consumption; record server outcome as possibly unknown |

## 8. Java 21: HttpClient Has Lifecycle Methods and AutoCloseable

Starting in **Java 21**, `java.net.http.HttpClient` offers explicit lifecycle management methods, including `close()` via `AutoCloseable`. This differs from older patterns that relied on dropping client references and letting the runtime reclaim resources.

| Method | Purpose | Things to Watch |
| --- | --- | --- |
| `shutdown()` | Initiates orderly shutdown | Rejects new requests; previously submitted tasks are allowed to finish |
| `awaitTermination(Duration)` | Waits up to a limit for client termination | Returns whether terminated; can be interrupted |
| `shutdownNow()` | Requests immediate shutdown, tries to interrupt active tasks | No guarantee all exchanges or tasks stop instantaneously |
| `isTerminated()` | Checks whether client completed termination | Useful for observability/shutdown orchestration |
| `close()` | Orderly shutdown waiting for client termination | Can **block for a long time** if requests/response bodies remain pending |

### 8.1. Shared Client Owned by the Application

In a service calling APIs frequently, create one client per needed configuration profile and reuse it:

~~~java
public final class DocumentGateway {
    private final HttpClient client;

    public DocumentGateway(HttpClient sharedClient) {
        this.client = sharedClient;
    }

    public void deleteById(String id) {
        // Use client to send requests ...
        // DO NOT call client.close() at the end of this method.
    }
}
~~~

This snippet illustrates ownership, not a complete implementation. The layer creating the client (such as application bootstrap or a resource-managing bean) is responsible for closing it on shutdown. An adapter must never close a client it **borrows** from the caller.

Reuse lets the client manage connection pools, avoid redundant DNS/TCP/TLS handshakes, and leverage HTTP/2 multiplexing when supported. `HttpClient` is designed for concurrent use across many requests; create each `HttpRequest` per operation.

### 8.2. try-with-resources Fits Short-Lived Tools

If a method owns a dedicated client and runs only a short batch of requests, you can write:

~~~java
import java.net.http.HttpClient;

try (HttpClient client = HttpClient.newHttpClient()) {
    // Send and process all requests.
    // Read completely/close all streaming response bodies inside this block.
} // Java 21 calls client.close()
~~~

Never apply this pattern mechanically per request on a continuously running server. Closing the client after every request forfeits reuse, increases connection costs, and can hurt concurrency. Especially with streaming responses, close or consume streams **before** the client's `try` block exits.

### 8.3. Graceful Shutdown with a Deadline

In server applications, avoid waiting forever if a caller left a stream open. Pattern with bounded wait:

~~~java
import java.net.http.HttpClient;
import java.time.Duration;

static void stopClient(HttpClient client) {
    client.shutdown(); // Reject new requests; let existing ones finish.
    try {
        boolean finished =
                client.awaitTermination(Duration.ofSeconds(10));
        if (!finished) {
            client.shutdownNow(); // Attempt to stop remaining tasks.
        }
    } catch (InterruptedException e) {
        client.shutdownNow();
        Thread.currentThread().interrupt();
    }
}
~~~

In real shutdown sequences, stop accepting new work at the **application layer** before shutting down the client; let active requests finish or cancel within a deadline; close held streams/publishers; and inspect `isTerminated()` after requesting shutdown if confirmation is required.

`shutdownNow()` is **best effort**, not guaranteed to free every resource immediately. Never turn this snippet into data deletion or business rollback logic. If waiting briefly after `shutdownNow()`, define a time budget and policy for reporting non-terminated state.

### 8.4. Why Can close() Block for a Long Time?

`HttpClient.close()` waits for orderly termination. If a response `InputStream` is neither consumed nor closed, or a publisher has no subscriber consuming/cancelling it, HTTP tasks may remain active. If a server streams endlessly or the application keeps holding a stream, `close()` may not return within expectations.

Therefore:

- Set appropriate timeouts for requests and body consumption.
- Clean up streams in `finally` / `try-with-resources`.
- Cancel root futures when callers no longer need pending HTTP exchanges.
- Enforce shutdown deadlines with `shutdown()` + `awaitTermination(Duration)`.
- Avoid calling blocking `close()` uncontrollably on event loops or critical threads.

If using an application-supplied executor via `HttpClient.Builder.executor(...)`, clearly decide **who owns and shuts down that executor**. Do not assume closing the client automatically shuts down every custom `ExecutorService`. Never shut down a shared executor while other components still depend on it.

## 9. Combining Timeouts, Cancellation, and Retries Properly

Bounding an HTTP request takes more than `connectTimeout`. There are multiple deadline layers:

| Limit | Typical Scope | Notes |
| --- | --- | --- |
| `HttpClient.Builder.connectTimeout(...)` | Establishing new connection | Does not replace body reading time; reused connections skip connect |
| `HttpRequest.Builder.timeout(...)` | Request timeout per JDK API | With streaming bodies, also bound body consumption lifecycle |
| `Future.get(...)` timeout | How long caller thread waits | Wait expiration **does not automatically** cancel the future; must cancel to stop request |
| Business deadline | Total time for calling, body handling, retries/reconciliation | Should include wait time after each attempt |
| Stream/file read timeout | Body consumption can drag on | Requires suitable deadline/cancel/close mechanism, not just waiting for `send()` |
| Shutdown deadline | Time allowed for active requests to finish before stopping client | Prevents hanging forever on leaked streams |

For requests with side effects, **cancellation and retry are two separate decisions**:

1. Caller expires → request exchange cancellation and release owned resources.
2. If server may have received the request → mark server outcome *unknown*, never infer failure.
3. Verify operation idempotency or server-supported idempotency key.
4. If an operation ID/correlation ID exists, reconcile state before issuing a new request.
5. Retry only when policy allows, with backoff/jitter, max attempts, and remaining deadline.
6. For single-read streaming upload bodies, never retry automatically if the body cannot be replayed accurately.

For example, `POST /payments` cancelled after sending the request body: the client stops waiting for the response, yet the server already persisted the transaction. Issuing a new `POST` with a different idempotency key risks double-charging. Retries must **reuse the same idempotency key** for the same logical operation when the contract mandates it, or query status first.

## 10. Integrating Resource Management with Spring

A Spring application may use JDK `HttpClient` directly inside an adapter or use Spring `RestClient`/`WebClient`. Regardless of abstraction, ownership rules must be clear.

### 10.1. Container-Managed JDK HttpClient

Illustrative Spring setup:

~~~java
import java.net.http.HttpClient;
import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class HttpClientConfiguration {
    @Bean(destroyMethod = "close")
    HttpClient remoteHttpClient() {
        return HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(3))
                .build();
    }
}
~~~

The bean belongs to the container; Spring invokes the destroy method on normal context shutdown. In systems with strict shutdown deadlines, define a lifecycle bean or hook controlling shutdown order, proactively cancelling/closing live body streams and calling `shutdown()` + `awaitTermination(...)` before forcing termination. Ensure other components stop dispatching requests before the client shuts down.

Never call `close()` inside a `@Service` after a single API call on a container-provided client.

### 10.2. RestClient and WebClient Have Different Ownership Rules

- With Spring `RestClient`, response bodies are typically read and closed by message converters/REST client per the API used. If accessing raw `InputStream` or handling responses directly inside `exchange(...)`, callbacks must obey Spring's lifecycle rules and never retain bodies past managed scopes.
- With Spring `WebClient`, `Mono`/`Flux` have their own cancellation and backpressure; ensure subscribers consume or cancel when no longer needed. Distinguish reactive pipeline cancellation from cancelling underlying JDK `sendAsync`, depending on the connector/transport.
- Never assume every `WebClient` uses JDK `HttpClient`. It may use Reactor Netty or another connector with its own connection pool and shutdown hooks. Shutdown rules must match the actual client connector.

## 11. Handling Errors and Observing Resource Lifecycles

A request returning status `200` whose stream drops mid-transfer is still incomplete data. Classify states and failures by stage:

| Stage | Example | What to Record |
| --- | --- | --- |
| Before response | DNS/connect/TLS, `HttpTimeoutException` | Transport category, attempt, latency, null status |
| Response headers received | HTTP `404/503` | Status and permitted headers; never auto-log full body |
| Consuming body | Unexpected EOF, `IOException` on read | Received status (if any), body-read error, bytes processed |
| Caller cancelled | Future cancel or early stream close | Cancel kind, deadline reason, remote outcome uncertain |
| Closing client | `awaitTermination(...)` expired | Active request count if measurable, wait time, fallback shutdown |

Useful observability signals:

- `dependency`, `operation`, method, and route template rather than full URIs carrying tokens/IDs.
- HTTP status, failure type, time to headers, body read time, total time.
- Pending requests, cancel count, timeout count, unclosed body streams (if instrumented), graceful shutdown duration.
- Retry attempt, request/trace ID, business outcome `COMPLETED`, `PENDING`, `REJECTED`, or `UNKNOWN`.
- Connection reuse and HTTP/1.1 vs. HTTP/2 where runtime/connector exposes it.

**Never log** Authorization, Cookie, URIs with tokens in queries, binary bodies, uploaded documents, or exception messages holding sensitive data. With JDK `HttpClient`, not every DNS/connect/TLS milestone or connection count has a high-level metric API; observe via instrumentation, JFR, logs, or proxies and note measurement boundaries.

## 12. Testing Closing and Cancellation Paths

A test asserting only HTTP status cannot prove the client releases resources properly. With an HTTP test server controlling send timing and socket closure, verify:

| Scenario | Expected Behavior |
| --- | --- |
| `ofInputStream()` receives small body and reads to EOF | Body closed, complete data, client still works for next request |
| `ofInputStream()` receives `404` and returns early | Stream still closed on error branch |
| Writing file fails mid-transfer | Response stream closed; temp file deleted |
| `ofLines()` reads `limit(10)` | Stream closed even without reaching EOF |
| `ofPublisher()` subscriber abandons early | Subscription cancelled; does not wait forever |
| `sendAsync()` waits long then caller cancels | Root future receives cancel; does not claim server skipped processing |
| Cancel after stream future already completed | Code closes body stream rather than only cancelling future |
| `Future.get(timeout)` expires | Does not leave request silently running once caller decides to stop |
| Timeout after sending `POST` | No blind retry; checks idempotency/reconciliation |
| Graceful shutdown with no active requests | `awaitTermination(Duration)` finishes within deadline |
| Graceful shutdown with open response stream | Test detects non-termination; closes stream/cancels then completes |
| Shutdown exceeds deadline | Calls `shutdownNow()`, records uncertain termination state |
| Many requests on shared client | Never closes client after first request; subsequent requests succeed |
| Custom executor | Correct owner shuts down executor per application lifecycle |

### 12.1. Organizing Integration Tests

Use an HTTP test server or simulator like MockWebServer/WireMock suited to the stack to produce responses:

- Send headers first and delay the body, confirming `send(...ofInputStream())` can return before body reading finishes.
- Send body in chunks and drop mid-transfer, asserting stream-reading failure.
- Let a request hang long, cancel the future from the caller; server records whether it received the request to demonstrate uncertainty.
- For uploads, send a request with an idempotency key to a fake server and count side effects across retries.
- For shutdown, intentionally keep a stream open in one branch, assert the client does not terminate within a short deadline, then close/cancel to clean up.

Tests with timeouts should use short, bounded budgets and clean up threads/servers in `finally` so the test suite never hangs. Never rely on `Thread.sleep(...)` as the sole synchronization mechanism when latches/conditions can deterministically order events.

### 12.2. Basic Ownership Policy Test Example

You can directly test that an adapter does not close a shared client by calling two endpoints sequentially with a single `HttpClient` instance scoped to the test. For a Java 21 client owned by the test, use try-with-resources at the test level and ensure every response stream closes before the test exits. Tests should verify real behavior—like the second request succeeding—rather than merely verifying `close()` was not invoked on a mock.

## 13. Common Mistakes

| Practice | Harm | Fix |
| --- | --- | --- |
| Creating and closing `HttpClient` per request | Wastes connections and handshakes, misses pooling | Share client per config and app lifecycle |
| Calling `send(...ofInputStream())` and forgetting `close()` | Holds connections/exchanges and blocks shutdown | `try-with-resources` for body on every path |
| Using `ofLines().limit(10)` without closing Stream | Body-reading lifecycle never ends cleanly | `try (Stream<String> lines = ...)` |
| Using `ofPublisher()` without subscribing/cancelling | Publisher awaits demand, resources stay pending | Subscriber must complete or cancel subscription |
| `future.get(5s)` times out and drops future | HTTP exchange may keep running | Explicitly cancel root future or set request timeout |
| Cancelling derived stage without cancelling root future | Original request may still proceed | Design explicit cancellation propagation |
| `cancel(true)` then claiming "server did not process" | Risks duplicate side effects on retry | Record remote outcome unknown; reconcile/idempotency |
| Calling `client.close()` in a shared method | Breaks concurrent and future requests | Only lifecycle owner closes client |
| Blocking `client.close()` on event loop | Stalls critical processing threads | Use deadline-bounded shutdown in proper lifecycle hook |
| Using only connect timeout to protect requests | Body/response can stall indefinitely | Combine request timeout, body deadline, and total deadline |
| Reading huge error bodies just to reuse connection | Wastes RAM/time and risks info leaks | Bounded read then close; never log raw error body |

## 14. Practice Exercise

A document service exposes two endpoints:

- `GET /reports/{id}/download` returns a large file that may stream slowly.
- `POST /imports` accepts a CSV file and returns `202 Accepted` with an operation ID; occasionally the gateway drops the connection after receiving the file.

Implement a Java 21 adapter meeting these requirements:

1. Use one shared `HttpClient`, configured with connect/request timeouts and closed by the owner on service shutdown.
2. For file downloads, use `BodyHandlers.ofInputStream()`, write to a temp file, ensure stream closure, and delete temp files on failure.
3. For async calls, keep the root future from `sendAsync()`, handle caller deadlines and cancellation, and simulate timeout after the server already received the request.
4. For `202` responses, return `PENDING` with the validated operation ID; never report import complete.
5. For timeouts after upload, use the API's idempotency/reconciliation mechanism before resending.
6. For shutdown, reject new requests, let active attempts complete within a budget, close/cancel remaining live response bodies, then run `shutdown()`, `awaitTermination(...)`, and fallback `shutdownNow()`.
7. Record metrics for status, latency, timeouts/cancellations, attempt counts, and business states without logging files or secrets.

**Completion Criteria:** zero leaked response streams, no lingering unneeded requests, no premature closing of shared clients, shutdown completes within deadline policy, and zero duplicate side effects on network failures.

## 15. Takeaways

1. `HttpClient` manages connections and requests; response `InputStream`/`Stream<String>` have independent lifecycles. **Close the right resource at the right owner.**
2. `ofInputStream()`/`ofLines()` can return an unconsumed streaming body. Use `try-with-resources` even on error HTTP statuses or partial reads.
3. `ofPublisher()` requires a subscriber that consumes or cancels the subscription. Dropping references is not resource cleanup.
4. `sendAsync()` returns a cancellable future to attempt stopping the HTTP exchange; cancellation **does not** prove the server skipped execution.
5. `Future.get(timeout)` only limits caller waiting; combine with `HttpRequest.timeout(...)` and cancellation when requests are no longer needed.
6. In **Java 21**, `HttpClient` provides `close()`, `shutdown()`, `awaitTermination(Duration)`, `shutdownNow()`, and `isTerminated()`. Use them at the owner lifecycle boundary, never closing the client per request.
7. Design shutdown with deadlines and clean up streams before awaiting termination; `shutdownNow()` only attempts immediate stopping.
8. Retrying after timeouts/cancellations, especially for `POST`, requires idempotency or state lookup because server outcomes may be uncertain.

A well-managed HTTP client lifecycle reduces hangs, saves connections, enforces timeouts, preserves error fidelity, and stops applications safely. It is a foundational pillar of building reliable HTTP clients in service-integration systems.
