# Distinguishing Client Abandonment from Server Termination

In the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module, a reliable HTTP client does more than construct URIs, headers, methods, and bodies. It must classify error responses, handle authentication, timeouts, retries, connection management, and explain **how far a request actually progressed on the target system** when network faults strike. This is especially critical for payment POSTs, order creation, shipping commands, and any operation causing side effects.

This lesson belongs to the **Timeouts and Cancellation** chapter. Its core focus is an easily overlooked distinction:

> **The client no longer waiting, no longer receiving a response, or having cancelled the HTTP call _does not mean_ the server stopped processing or rolled back data.** Timeouts and cancellations describe one-sided lifecycle and observability limits; business outcomes on the server must be verified through a dedicated mechanism.

We will trace a request's path, separate timeout and cancellation layers, walk through JDK HttpClient, Spring RestClient/WebClient, and OkHttp, cover HTTP/1.1 and HTTP/2, and use a real HTTP test server to prove **the server committed an operation even though the client timed out**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Clearly explain **client-side timeout**, **cancellation**, and **server-side cancellation** as three separate phenomena.
2. Pinpoint stages in a request's lifecycle where the client loses visibility into the server's outcome.
3. Distinguish connect timeout, connection pool wait, write timeout, response/read timeout, call timeout, and **overall deadline**.
4. Understand the exact limits of `CompletableFuture.cancel(...)`, `Call.cancel()`, Reactor `cancel`/`timeout`, and Java thread interruption.
5. Explain why closing a TCP connection, resetting an HTTP/2 stream, or cancelling a subscription **does not automatically roll back a database transaction**.
6. Design workflows for **uncertain outcomes** after POST using idempotency keys, transaction/operation IDs, status queries, and reconciliation.
7. Decide when GET can be retried and when POST/PATCH must never be blindly replayed.
8. Prove using a local HTTP server that a client timeout does not prove the server left work undone.
9. Correlate logs, traces, and metrics across client, gateway, and server to separate network failures from business outcomes.
10. Specify sound timeout, cancellation, and recovery policies for high-consistency integrations.

## 2. One Request Has Multiple Parallel Lifecycles

Imagine a client calling `POST /v1/payments`:

~~~mermaid
sequenceDiagram
    participant C as HTTP client
    participant G as Gateway / Proxy
    participant S as Payment service
    participant DB as Database
    C->>G: POST /payments + request body
    G->>S: Forward request
    S->>DB: Persist transaction
    DB-->>S: COMMIT succeeded
    Note over S: Transaction already exists
    C--xG: Client wait expires / cancels
    S-->>G: HTTP 201 (cannot reach client)
    Note over C: Only knows no result arrived
    Note over DB: Transaction does NOT disappear
~~~

At the moment the client times out:

- **Client state:** the call failed under the caller's time budget.
- **Transport state:** the HTTP exchange/connection may be aborted or closed; a gateway may continue or stop forwarding depending on implementation.
- **Server state:** the thread/task/reactive pipeline may still be running, already finished, or cancelled depending on timing and disconnect detection.
- **Data state:** the transaction may have **committed**, still be in progress, rolled back due to a server error, or never started.

From a single `SocketTimeoutException`, you cannot deduce all four states.

### 2.1. Why Is This a Critical Problem?

If a client sees a timeout and immediately retries POST with a new transaction ID, the system can create **two** payments. If the client concludes the payment failed and displays "unpaid", the user may pay again even though money was already deducted. If the system persists `FAILED` solely because of an HTTP timeout, your records conflict with your partner's.

For these operations, the accurate state after an ambiguous error is usually:

**`UNKNOWN` / `PENDING_VERIFICATION` / `OUTCOME_UNCERTAIN`**, neither `SUCCESS` nor `FAILED`.

Follow-up steps include querying status by operation ID or idempotency key, or running a reconciliation workflow.

## 3. Three Concepts That Must Stay Separate

| Concept | From whose perspective? | What does it confirm? | What does it **not** confirm? |
| --- | --- | --- | --- |
| **Client timeout** | Caller / HTTP client | No result arrived before a time limit | Server never received request, never committed, or stopped |
| **Client cancellation** | Caller or subscriber | Caller no longer wants to continue the call/stream | Server received and executed a business cancellation |
| **Network disconnect/reset** | TCP/HTTP transport | Data channel closed/aborted at some hop | All upstream layers immediately stopped processing |
| **Server cancellation** | Server framework/application | A task was asked to cancel or stop remaining work | Previously committed work was rolled back |
| **Transaction rollback** | Database/business transaction | Changes within transaction scope were undone per DB rules | External non-DB side effects were undone |
| **Business operation cancelled** | Domain API | Business entity moved into a valid cancelled state | Original HTTP call was never received |

**Cancelling an HTTP call** and **calling a business cancellation API** are two different actions. For example, closing the connection on `POST /shipments` is not equivalent to invoking `POST /shipments/{id}/cancel` per the shipping contract.

### 3.1. "Stopped Waiting" Differs from "Commanded Server to Stop"

Some client mechanisms simply stop waiting and throw an error to the caller. Others actively close sockets or abort HTTP exchanges. How far cancellation stops depends on APIs, transports, proxies, and send timing. **Never treat a method named `cancel()` as proof the server rolled back.**

### 3.2. "Server Notified of Disconnect" Is Still Insufficient

Even when the server detects a peer disconnect:

1. The server may **not check** the disconnect signal while busy with CPU/DB work.
2. The transaction may have committed **before** the signal arrived.
3. The server may need to continue to maintain consistency or finish an outbox event.
4. Cancelling a coroutine/`Publisher` can stop subsequent steps without undoing already-completed side effects.
5. Calls to third-party dependencies may continue if cancellation context was not propagated.

Stopping server-side operations reliably requires dedicated cancel APIs, durable cancelled states, cooperative cancellation checks, and proper transactions/compensations.

## 4. Points Where the Client Loses Visibility

~~~mermaid
flowchart TD
    A["Start HTTP call"] --> B{"Where did failure happen?"}
    B --> C["Before TCP connection"]
    B --> D["While sending request"]
    B --> E["After server read body"]
    B --> F["After server COMMIT, before response"]
    B --> G["After response headers, reading body"]
    C --> H["Target server unlikely processed this call; verify path"]
    D --> I["May have received partial request"]
    E --> J["Server may be processing or finished"]
    F --> K["Side effects may already be complete"]
    G --> L["Status may be known, full body/detail incomplete"]
    H --> M["Recovery policy per operation type"]
    I --> M
    J --> M
    K --> M
    L --> M
~~~

| Failure point | What client sees | What may have happened on server | Appropriate response |
| --- | --- | --- | --- |
| Waiting for pool connection | Pool acquire timeout | Request **never left client** on this attempt | Shed load/queue; do not retry blindly forever |
| TCP connect fails | Connect exception/timeout | Connection to target origin likely not established | Check DNS/TCP/proxy; retry GET within budget |
| TLS handshake fails | SSL exception | Complete HTTP request likely never sent | Fix certificate/trust/config; no blind retries |
| Writing request body | Write/reset/connection failure | Server may have received part of body | Check upload contract and idempotency |
| Server read body but lags | Read/response timeout | Server may be processing, committed, or errored internally | For POST, mark outcome uncertain |
| Server committed, response lost | Timeout/reset | **Side effects already happened** | Look up by key/ID or reconcile |
| Headers received, body read fails | Read timeout/stream error | Server may have finished business work | Keep status/trace; don't infer empty body means failure |
| Caller cancels subscription | Cancel signal | Server may continue or stop cooperatively | Clean up client resources; check server state if needed |

**Client observations only give a lower bound on information**, not a snapshot of server state. Separate "network failure" from "business failure".

## 5. Do Not Conflate Timeout Types

| Timeout | Typical scope | API examples | Meaning upon expiry |
| --- | --- | --- | --- |
| **Pool acquire timeout** | Waiting for an idle pool connection | Apache `connectionRequestTimeout`, Reactor Netty `pendingAcquireTimeout` | Failed to obtain a slot on time |
| **DNS / resolution timeout** | Domain name lookup | Depends on resolver/engine | Route unresolved or unobtainable |
| **TCP connect timeout** | Opening a new TCP connection | JDK `connectTimeout`, OkHttp `connectTimeout` | TCP connection failed to complete within cap |
| **TLS handshake timeout** | TLS negotiation | SSL/connector configuration | Complete TLS session not established |
| **Write timeout** | Waiting to write request data | OkHttp `writeTimeout` | Write did not finish in budget; server may hold partial data |
| **Read/response timeout** | Waiting for response or readable data | Apache `responseTimeout`, Reactor Netty `responseTimeout`, OkHttp `readTimeout` | Desired data did not arrive on time |
| **Per-call timeout** | One HTTP call, possibly multi-phase | OkHttp `callTimeout`, JDK `HttpRequest.timeout` | HTTP call unfinished before deadline |
| **Reactive timeout** | Waiting for publisher signal / signal gaps per operator | Reactor `Mono.timeout`, `Flux.timeout` | Publisher turns into error/cancel per operator semantics |
| **Business deadline** | Entire operation including retries, backoff, status checks | Service/orchestration layer | Stop waiting/sending beyond permitted time |

No single `"timeout=3s"` setting applies identically across all client libraries and failure classes. **Connect timeout is not a total deadline.** **Read timeout** also does not prove the server executed no side effects.

### 5.1. Total Budget Example

Suppose a user waits at most **6 seconds** for a lookup. A reasonable policy might:

- Reserve at most 300 ms for pool acquire.
- Reserve at most 800 ms for connect if a new connection is needed.
- Leave remaining budget for response/body reads.
- Allow one GET retry **only if enough time remains**, with backoff.
- Never start a retry once the deadline expires.

This is an illustration, **not** an ideal preset for every partner. With 3 attempts each having a 5-second response timeout plus backoff, total time exceeds 15 seconds without a business deadline.

### 5.2. Deadlines Should Use a Monotonic Clock

For elapsed time inside one JVM, use `System.nanoTime()` to measure duration; avoid system wall-clock time that admins or NTP can shift:

~~~java
import java.time.Duration;
import java.util.concurrent.TimeUnit;

long budgetNanos = Duration.ofSeconds(6).toNanos();
long started = System.nanoTime();

// Before a new attempt:
long elapsed = System.nanoTime() - started;
long remaining = budgetNanos - elapsed;

if (remaining <= 0) {
    throw new IllegalStateException("Business deadline exceeded");
}

long remainingMillis =
        TimeUnit.NANOSECONDS.toMillis(remaining);
~~~

Note: converting to milliseconds yields `0` when under one millisecond remains; handle that per your timeout API rather than passing `0` if the library treats zero as "no timeout".

### 5.3. Deadlines Across Multiple Services

A request may travel API gateway -> order service -> payment service -> database. If each layer starts a fresh 30-second clock, the user waits far longer than the SLA.

Instead, services should track **remaining budget** and pass appropriate timeouts downstream. When passing deadlines via headers like `X-Request-Deadline`, trust only authenticated sources and validate formats; prevent untrusted callers from requesting infinite deadlines. Inter-service deadlines must also account for clock skew with absolute timestamps.

## 6. HTTP/1.1, HTTP/2, and Network Cancellation Signals

### 6.1. HTTP/1.1: Closing TCP Does Not Roll Back the DB

When a client cancels, the HTTP engine may close the TCP socket or fail the exchange. The server may see EOF, a read/write exception, or detect disconnect only when writing the response.

However, if the server **already executed a COMMIT** before writing the response, TCP close does not automatically send a `ROLLBACK` to the database. The server might log "broken pipe" when writing the response **after** the business transaction finished.

A lost response sequence looks like:

~~~text
t0  Client sends POST /payments
t1  Server reads entire body
t2  Server COMMITs payment 123
t3  Client read-times out, closes connection
t4  Server writes HTTP 201 -> socket error / peer gone
t5  Client sees only timeout; payment 123 still exists
~~~

### 6.2. HTTP/2: RST_STREAM Is Not Business Cancellation

HTTP/2 lets peers abort **a single stream** via `RST_STREAM` without tearing down the entire TCP connection. This frame signals protocol-level stream cancellation; **it is not a transaction rollback protocol**.

Likewise, `GOAWAY` communicates connection/stream processing status and does not prove whether requests committed. When retrying after an HTTP/2 disconnect, still evaluate whether the stream could have been processed and whether the operation is idempotent.

### 6.3. Proxies, Load Balancers, and Gateways Complicate Signals

~~~mermaid
flowchart LR
    C["Client"] --> G["Gateway"]
    G --> S["App server"]
    S --> D["Database / queue"]
    C -. "timeout / disconnect" .x G
    G -. "may still forward" .-> S
    S -. "may still process" .-> D
~~~

A gateway may:

- Return `504 Gateway Timeout` to the client while downstream already received and continues processing.
- Close the upstream connection or propagate cancellation, depending on configuration.
- Log non-standard status `499` in Nginx when the client closes early. **499 is not a standard HTTP status** and does not prove server rollback.
- Return `408 Request Timeout` when waiting on the client to finish sending the request, yet **408 is also not universal proof regarding side effects** across the system.

These statuses aid investigation of **network paths and single-hop timeouts**, never replacing authoritative business status.

## 7. When Can Cancellation Actually Help the Server Stop?

Some server frameworks and database drivers support cooperative cancellation. For example, a cancelled reactive request can send a cancel signal down the pipeline, or a JDBC statement exposes a cancel API. Even then:

1. The task must **support cancellation**.
2. The signal must **propagate across every layer**.
3. The work must **not yet have crossed an irreversible point**.
4. Transactions must enforce proper rollback semantics on abort.
5. External non-transactional side effects (sending email, publishing events, third-party calls) require separate **compensation**.

Therefore, design cancellation as an explicit **domain contract** whenever products require business cancellation:

~~~text
POST   /v1/jobs                 -> 202 Accepted, operationId=J
GET    /v1/jobs/J               -> PENDING | RUNNING | SUCCEEDED | FAILED
POST   /v1/jobs/J/cancel        -> request cancellation (if still allowed)
GET    /v1/jobs/J               -> CANCELLING | CANCELLED | SUCCEEDED | ...
~~~

Responses from `POST /cancel` must also be interpreted accurately: **"cancellation request accepted" does not mean the job was definitely cancelled**. Cancellation may arrive too late, be rejected, or require compensation.

## 8. JDK HttpClient: Timeouts, Cancel, and Uncertain Outcomes

JDK `java.net.http.HttpClient` supports request timeouts and async APIs. On Java 17+, configure `HttpClient.connectTimeout(...)` and `HttpRequest.Builder.timeout(...)`.

### 8.1. Connect Timeout Differs from Request Timeout

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(1))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://api.partner.example/v1/orders/A-42"))
        .timeout(Duration.ofSeconds(3))
        .GET()
        .build();

HttpResponse<String> response =
        client.send(request, HttpResponse.BodyHandlers.ofString());
~~~

`connectTimeout` applies to attempts establishing a new connection, not per request on reused connections. `HttpRequest.timeout` bounds **HTTP request** processing in JDK HttpClient, yet is not a deadline spanning multiple `send(...)` calls if the application retries.

### 8.2. Cancelling CompletableFuture Is Not a Rollback API

~~~java
import java.net.http.HttpResponse;
import java.util.concurrent.CompletableFuture;

CompletableFuture<HttpResponse<String>> pending =
        client.sendAsync(
                request, HttpResponse.BodyHandlers.ofString());

// Elsewhere in code, caller no longer needs the result:
boolean cancelled = pending.cancel(true);
~~~

In JDK HttpClient, cancelling the future returned by `sendAsync` **can make the implementation attempt to cancel the ongoing HTTP exchange**. Exact cancellation mechanics, signal timing, and socket/stream effects depend on JDK/transport. `cancel(true)` does not mean the server rolled back business work. For outer derived futures built with `thenApply`, `orTimeout`, or `completeOnTimeout`, never blindly assume the underlying HTTP layer stops identically.

**Key measurement:** if the client already sent the request before the future cancelled, server access logs and transaction stores may still show the request succeeded.

### 8.3. InterruptedException Does Not Prove the Server Stopped

~~~java
try {
    HttpResponse<String> result =
            client.send(request, HttpResponse.BodyHandlers.ofString());
    System.out.println(result.statusCode());
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    // Stop caller workflow.
    // Do not attach "server rolled back" status.
}
~~~

With synchronous `send(...)`, interrupting the thread may prompt the implementation to abort the exchange; that **never guarantees** the server did not receive or process the request. Always preserve the interrupt flag so outer layers know the workflow was interrupted.

### 8.4. Body Streaming Changes the Completion Point

With `BodyHandlers.ofInputStream()`, `send(...)` can return `HttpResponse<InputStream>` before the body finishes downloading. Callers must **read or close `InputStream`** per lifecycle:

~~~java
HttpResponse<java.io.InputStream> response = client.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

try (var input = response.body()) {
    // Process stream in chunks with byte limits.
}
~~~

Closing the stream early aborts unread data and impacts connection reuse, **without acting as a server rollback signal**. With `BodyHandlers.ofString()`, the body is read into a `String` before `send` returns, though response sizes still require appropriate limits.

## 9. Example: Server Commits Despite Client Timeout — Standalone Java 17+

This is the chapter's most important experiment. We spin up a real loopback HTTP server with JDK `HttpServer`. Upon receiving POST, the server **increments a side-effect counter first**, then **holds the response** behind a latch. The client uses JDK HttpClient with a short request timeout. After the client reports a timeout, the test verifies the server counter still equals `1`.

### 9.1. Test Code

~~~java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;

import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public final class ClientTimeoutDoesNotUndoServerWork {

    public static void main(String[] args) throws Exception {
        AtomicInteger committed = new AtomicInteger(0);
        CountDownLatch requestReceived = new CountDownLatch(1);
        CountDownLatch allowResponse = new CountDownLatch(1);

        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        var serverExecutor = Executors.newCachedThreadPool();
        server.setExecutor(serverExecutor);

        server.createContext("/payments", exchange -> {
            try {
                // Read request body then simulate committed side effect.
                exchange.getRequestBody().readAllBytes();
                committed.incrementAndGet();
                requestReceived.countDown();

                // Intentionally withhold response.
                if (!allowResponse.await(4, TimeUnit.SECONDS)) {
                    exchange.close();
                    return;
                }

                byte[] body = "created".getBytes(
                        StandardCharsets.UTF_8);
                exchange.sendResponseHeaders(201, body.length);
                try (var out = exchange.getResponseBody()) {
                    out.write(body);
                }
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                exchange.close();
            } catch (IOException connectionGone) {
                // Client may have closed socket on timeout.
                // Side effect above does NOT disappear.
                exchange.close();
            }
        });

        server.start();

        try {
            HttpClient client = HttpClient.newHttpClient();
            URI uri = URI.create(
                    "http://127.0.0.1:"
                    + server.getAddress().getPort() + "/payments");

            HttpRequest request = HttpRequest.newBuilder(uri)
                    .timeout(Duration.ofMillis(700))
                    .header("Content-Type", "application/json")
                    .POST(HttpRequest.BodyPublishers.ofString(
                            "{\"orderId\":\"A-42\",\"amount\":1000}"))
                    .build();

            var future = client.sendAsync(
                    request, HttpResponse.BodyHandlers.ofString());

            if (!requestReceived.await(3, TimeUnit.SECONDS)) {
                throw new AssertionError("Server did not receive request");
            }

            try {
                // Response is held; client will hit request timeout.
                future.get(3, TimeUnit.SECONDS);
                throw new AssertionError(
                        "Expected client timeout before response");
            } catch (ExecutionException wrapped) {
                if (!(wrapped.getCause()
                        instanceof HttpTimeoutException)) {
                    throw wrapped; // Do not mask unexpected errors.
                }
                System.out.println("Client observed timeout");
            }

            if (committed.get() != 1) {
                throw new AssertionError(
                        "Server side effect must equal 1");
            }

            System.out.println(
                    "Server side effect still exists: "
                    + committed.get());
        } finally {
            allowResponse.countDown();
            server.stop(0);
            serverExecutor.shutdownNow();
        }
    }
}
~~~

Run on Java 17+ with the `jdk.httpserver` module if using the Java Module System. The example uses `AtomicInteger` to **simulate a committed side effect**, not to prove identical semantics for a specific database transaction. For real payment testing, replace the counter with a mock transaction store and status endpoint.

**Expected result:** the client receives `HttpTimeoutException` after the server reads the body; the server-side effect counter remains `1`. When the server later attempts to write `201`, it may hit a socket write error because the client disconnected—and that **does not undo the counter**.

**Do not treat this test as an absolute timing guarantee:** socket/OS/CI scheduling varies; under heavy CI load, widen timeouts and latch waits to avoid flakiness. The test proves this outcome **can happen**, not that **every** timeout happens post-commit.

### 9.2. Why Is This Test Stronger Than Mocking Exceptions?

Simply mocking `HttpClient.send(...)` to throw `HttpTimeoutException` fails to show the server received anything. Here:

- The HTTP request actually traverses loopback TCP.
- The server reads the request body.
- The server **executes the simulated side effect before responding**.
- The client times out before receiving the response.
- The side effect persists independently of future state.

This is an **integration test of the decoupling between client outcome and server state**.

## 10. Spring RestClient / Apache HttpClient: Timeouts Do Not Synchronize State

Spring `RestClient` is a **synchronous** fluent API. The underlying `ClientHttpRequestFactory`/engine governs timeouts and actual cancellation behavior. With Apache HttpClient 5, separate pool acquire timeout, connect timeout, response timeout, and business deadline.

### 10.1. Explicit Configuration for an HTTP Client

~~~java
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.core5.util.Timeout;

import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

RequestConfig config = RequestConfig.custom()
        .setConnectionRequestTimeout(Timeout.ofMilliseconds(300))
        .setResponseTimeout(Timeout.ofSeconds(3))
        .build();

CloseableHttpClient apache = HttpClients.custom()
        .setDefaultRequestConfig(config)
        .disableAutomaticRetries()
        .disableRedirectHandling()
        .build();

RestClient restClient = RestClient.builder()
        .baseUrl("https://api.partner.example")
        .requestFactory(
                new HttpComponentsClientHttpRequestFactory(apache))
        .build();

// In real applications: apache is a shared resource,
// closed upon application shutdown.
~~~

`connectionRequestTimeout` bounds waiting to lease a connection from the pool, **not TCP connect timeout**. `responseTimeout` bounds waiting for a response per Apache HttpClient 5 semantics; it **does not guarantee** the entire operation (including service-layer retries) finishes within three seconds. TCP connect/TLS settings belong in connection manager / connection config objects matching your HttpClient 5 version.

### 10.2. Order-Creation POST Scenario

~~~java
import org.springframework.http.MediaType;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClientResponseException;

record CreateOrder(String sku, int quantity) {}

String key = "create-order-A42"; // Example; production uses unique keys.

try {
    var response = restClient.post()
            .uri("/v1/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .header("Idempotency-Key", key)
            .body(new CreateOrder("CA-PHE", 2))
            .retrieve()
            .toBodilessEntity();

    System.out.println("HTTP " + response.getStatusCode().value());
} catch (RestClientResponseException httpError) {
    // Received an HTTP error status. Classify per response/contract.
    System.out.println("HTTP status " +
            httpError.getStatusCode().value());
} catch (ResourceAccessException networkError) {
    // Insufficient evidence to conclude server did or did not create order.
    // Transition business state to PENDING_VERIFICATION.
    System.out.println("Outcome uncertain: query by key " + key);
}
~~~

**Never use a broad catch block to auto-replay POSTs.** On `ResourceAccessException`, query `GET /orders/by-request-id/{key}` or an agreed partner reconciliation endpoint. The `Idempotency-Key` header works only if **the server enforces** deduplication rules accurately.

Similarly, if a blocking thread is interrupted because the caller stopped waiting, you cannot infer the Apache HTTP engine or server halted immediately. Never mark a business transaction `FAILED` solely because the caller timed out; separate **call state** from **business state**.

### 10.3. Response Body and Pool Lifecycle

Receiving response headers without consuming the body can keep the connection occupied. If using `exchange(...)` or low-level Apache APIs, read/close the body within the proper scope. A connection closed on timeout may not be reusable; subsequent requests may need new connections. **Increasing pool size does not fix unsafe request replays.**

## 11. Spring WebClient / Reactor: Timeout Emits Cancellation, Not Rollback

`WebClient` uses reactive pipelines. `Mono.timeout(...)` emits an error when the publisher fails to signal within the timeout condition and typically **cancels the upstream subscription**. Reactor Netty may abort the exchange or close the stream/socket depending on timing. Yet **client-side cancellation signals do not roll back server transactions**.

### 11.1. Mono Timeout Example

~~~java
import java.time.Duration;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

WebClient webClient = WebClient.builder()
        .baseUrl("https://api.partner.example")
        .build();

Mono<String> payment = webClient.post()
        .uri("/v1/payments")
        .header("Idempotency-Key", "payment-order-A42")
        .bodyValue(java.util.Map.of(
                "orderId", "A-42", "amount", 1000))
        .retrieve()
        .bodyToMono(String.class)
        .timeout(Duration.ofSeconds(2));

// Subscription starts the HTTP exchange.
// Timeout does not prove the server did not process the request.
~~~

Upon timeout, downstream sees an error; the upstream publisher receives cancel. A server that committed the payment before receiving cancel **will not automatically roll back**.

### 11.2. Observing Error and Cancel at Two Different Positions

~~~java
import java.time.Duration;
import reactor.core.publisher.Mono;
import reactor.core.publisher.SignalType;

Mono<String> source = webClient.get()
        .uri("/v1/orders/A-42")
        .retrieve()
        .bodyToMono(String.class)
        .doFinally(signal -> {
            // Callback placed BEFORE timeout usually observes CANCEL
            // when the timeout below cancels the source.
            if (signal == SignalType.CANCEL) {
                System.out.println("Upstream subscription cancelled");
            }
        });

Mono<String> timed = source
        .timeout(Duration.ofMillis(500))
        .doOnError(error ->
                System.out.println(
                        "Caller sees " + error.getClass().getSimpleName()));
~~~

Here **one operator observes cancellation while another sees a timeout error**. That reflects the **reactive subscription** lifecycle—not proof the server task stopped. Confirming server cancellation requires server instrumentation and domain status.

### 11.3. Connector Timeouts Differ from Reactor Timeouts

~~~java
import java.time.Duration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;

HttpClient transport = HttpClient.create()
        .responseTimeout(Duration.ofSeconds(3));

WebClient webClient = WebClient.builder()
        .clientConnector(new ReactorClientHttpConnector(transport))
        .baseUrl("https://api.partner.example")
        .build();
~~~

- Reactor Netty's `responseTimeout` relates to transport response I/O waits.
- `Mono.timeout(...)` is a **publisher** timeout, unlike network-specific timeouts.
- Pool pending acquire, TCP connect, and TLS handshake have separate timeouts/configs.
- Whether `retryWhen(...)` sits **outside** or inside `timeout` alters time scope and subscription count.

Example:

~~~java
Mono<String> perAttempt = makeGetPublisher()
        .timeout(Duration.ofSeconds(2))
        .retryWhen(retrySpec); // Timeout resets on each attempt.

Mono<String> totalBudget = makeGetPublisher()
        .retryWhen(retrySpec)
        .timeout(Duration.ofSeconds(5)); // Encompasses the retry chain.
~~~

`makeGetPublisher()` and `retrySpec` are **illustrative names**: real apps must supply the HTTP publisher and a bounded retry policy with appropriate error filters and backoff/jitter. This snippet shows **operator placement alters deadline semantics**; never copy it standalone as complete code.

### 11.4. Flux Streaming: Cancelling a Stream Does Not Undo Finished Side Effects

~~~java
Flux<String> firstTen = webClient.get()
        .uri("/v1/stream")
        .retrieve()
        .bodyToFlux(String.class)
        .take(10);
~~~

Once 10 items arrive, `take(10)` cancels upstream and causes the transport to stop reading the remaining body. The server may see a stream reset or write failure, yet work executed beforehand still persists.

With raw `DataBuffer`, follow ownership/release rules when handling directly, including error/cancel branches. Never return `ClientResponse` or raw body streams outside `exchangeToMono`/`exchangeToFlux` expecting to read after framework cleanup.

### 11.5. Do Not Block the Event Loop

Never call `block()` or `Thread.sleep()` on a Reactor Netty event loop just to "wait for the server to cancel". Blocking stalls unrelated calls, cascading timeouts. For blocking work, use isolated boundaries/schedulers or pick Spring `RestClient` if the application is truly synchronous.

## 12. OkHttp: Call.cancel and callTimeout

In OkHttp, each `Call` executes one logical HTTP call. `Call.cancel()` instructs the transport to abort the exchange and return an error to the caller; `callTimeout` caps total duration for **one Call**. None of these APIs is defined as "abort server transaction".

### 12.1. Illustrative Code

~~~java
import java.util.concurrent.TimeUnit;
import okhttp3.Call;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;

OkHttpClient client = new OkHttpClient.Builder()
        .connectTimeout(1, TimeUnit.SECONDS)
        .readTimeout(2, TimeUnit.SECONDS)
        .callTimeout(3, TimeUnit.SECONDS)
        .build();

Request request = new Request.Builder()
        .url("https://api.partner.example/v1/orders/A-42")
        .get()
        .build();

Call call = client.newCall(request);

try (Response response = call.execute()) {
    System.out.println(response.code());
    if (response.body() != null) {
        String body = response.body().string();
        System.out.println("Chars " + body.length());
    }
}
// Another thread/owner can call call.cancel();
// this does not prove the server stopped processing.
~~~

`Call` is one-shot; never invoke `execute()` again on the same object after timeout/cancel. If retrying in application code, create a fresh Call and check idempotency and body replayability.

### 12.2. OkHttp's Four Timeouts

| Setting | Target | Caveat |
| --- | --- | --- |
| `connectTimeout` | TCP connection setup | Skipped on connection reuse |
| `readTimeout` | Waiting for I/O reads | Not a whole-Call deadline |
| `writeTimeout` | Waiting to write request body | Server may hold partial body |
| `callTimeout` | Total duration of one OkHttp Call | If app retries across multiple Calls, an outer business deadline is required |

`retryOnConnectionFailure(true/false)` is OkHttp's internal policy for recovering certain connection failures—it does **not** retry HTTP 503s or enforce POST idempotency. For side-effecting APIs, test actual HTTP request counts and request body semantics, not just Java call counts.

### 12.3. EventListener Can Reveal Where the Client Stopped

OkHttp `EventListener` captures `callStart`, DNS/connect/TLS, request/response headers/body, `callEnd`, and `callFailed`. Timing out after `requestBodyEnd` helps diagnose that the body **finished writing locally**, yet still **does not prove whether the server committed**.

Only correlating server logs via correlation ID, transaction ID, and idempotency key determines the end-to-end outcome.

## 13. Server-Side: Cooperative Cancellation and Points of No Return

A server receiving a request may pass through these stages:

~~~mermaid
flowchart TD
    A["Receive HTTP request"] --> B["Validate/authenticate"]
    B --> C["Acquire locks / write transaction"]
    C --> D{"Committed?"}
    D -- "No" --> E["May roll back if error/cancel detected and contract permits"]
    D -- "Yes" --> F["Side effect already exists"]
    F --> G["Build HTTP response"]
    G --> H{"Client still connected?"}
    H -- "Yes" --> I["Client sees result"]
    H -- "No" --> J["Server may hit response write error"]
    J --> K["Does NOT undo COMMIT"]
~~~

To cancel work effectively, servers must place **cancellation checkpoints** in still-cancellable stages, protect transaction boundaries, and define post-commit compensation.

### 13.1. Side Effects Are More Than Database Transactions

- Sending email: once dispatched, closing HTTP cannot "unsend" it.
- Publishing Kafka/queue events: the broker may already have acknowledged the event.
- Calling payment gateways: funds may already be captured at the third party.
- Triggering batches: job enqueued; server API may continue after client disconnects.
- Object uploads: files or multipart uploads may be saved completely or partially.

Designers must pinpoint **business commit points** and lost-response states rather than treating `"timeout = failed"` as a database state transition.

### 13.2. Spring MVC and Reactive Servers

In Spring MVC/Servlets, requests run on worker threads; disconnects are usually detected on socket read/write or via async/cancellation hooks. A controller method that finishes its service call and commits the DB does not automatically roll back because response writing failed.

In Spring WebFlux, cancellation can propagate down the reactive chain, though effective stopping depends on operators/drivers and side effects. Once a reactive pipeline completes an **irreversible** write, cancelling the subscriber afterward will not delete that data.

### 13.3. Do Not Misunderstand @Transactional

`@Transactional` manages transactions across Spring/database boundaries under matching exception and rollback rules. It does **not** carry automatic `"client disconnected => rollback"` semantics in every application. If a transaction commits before the HTTP response is written, response write failures occur far too late to roll back that transaction.

## 14. Which HTTP Statuses Involve Timeouts Yet Confirm No Side-Effect Absence?

| Status / signal | Who typically emits it? | What can be inferred? | What cannot be inferred? |
| --- | --- | --- | --- |
| `408 Request Timeout` | Server/intermediary | One layer timed out waiting for the request | Zero side effects guaranteed |
| `504 Gateway Timeout` | Gateway/proxy | Gateway didn't receive timely upstream response | Backend definitely stopped or rolled back |
| `499` (Nginx, non-standard) | Proxy log on early client close | Client left before proxy finished responding | Backend did not commit |
| `202 Accepted` | Server | Request accepted for processing, not necessarily done | Business work succeeded |
| `200/201` lost on network | Client **sees no** status | Client lacks direct confirmation via response | Server failed |
| `SocketTimeoutException` | Java client/transport | Client did not receive I/O in time | Server executed no side effects |
| `CancellationException` | Future/reactive caller | Caller workflow cancelled | Server DB auto-rolled back |

**Never map network states 1:1 into business verdicts.** You need APIs or records from the business-owning system for final confirmation.

## 15. Designing Idempotency to Prevent Duplicates Under Uncertain Outcomes

An idempotency-capable server might accept:

~~~http
POST /v1/payments HTTP/1.1
Content-Type: application/json
Idempotency-Key: payment-order-A42-v1

{"orderId":"A-42","amount":1000,"currency":"VND"}
~~~

If the first response is lost, the client **can** resend the same key and payload **only when** server contracts guarantee proper deduplication semantics. An `Idempotency-Key` header alone creates no deduplication automatically.

### 15.1. Client Rules

1. Generate **one** key per **one** logical operation.
2. Retain the identical key across all attempts of that operation.
3. Keep business payload identical; avoid generating a new transaction ID per attempt.
4. Never retry infinitely; cap attempts, deadlines, and backoff.
5. Distinguish **response timeout** from confirmed **`FAILED`**.
6. On deadline expiry, persist `PENDING_VERIFICATION` with the operation ID for follow-up.
7. Use status queries or verified webhooks to resolve outcomes.
8. If the partner enforces a key TTL, understand expiry behavior before retrying late.

### 15.2. Server Rules

Only the server can provide true guarantees:

- **Atomic claim/deduplication** keyed by idempotency key + scope/tenant.
- Store **payload hash/semantics** to reject reused keys with mismatched bodies.
- Allow only one execution at a time to perform the side effect; duplicate requests receive the stored result or an in-progress status.
- Persist outcomes and return them when clients retry.
- Idempotency records must survive restarts/retries.
- Define TTL and post-expiry policy; never assume *exactly once* under all failure modes.
- For external non-DB side effects, use transactional outbox/inbox or reconciliation mechanisms.

### 15.3. Illustrative State Machine

~~~mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> IN_PROGRESS: receive operation key
    IN_PROGRESS --> SUCCEEDED: commit and persist result
    IN_PROGRESS --> FAILED: terminal error, rollback/persist failure
    IN_PROGRESS --> PENDING_VERIFICATION: caller wait expires
    PENDING_VERIFICATION --> SUCCEEDED: query/reconciliation confirms success
    PENDING_VERIFICATION --> FAILED: query confirms real failure
    SUCCEEDED --> [*]
    FAILED --> [*]
~~~

**Note:** `PENDING_VERIFICATION` is a **caller-side** state. The server may already be `SUCCEEDED` at the exact same instant; both systems are **not always instantly synchronized**. Never auto-transition `PENDING_VERIFICATION -> FAILED` simply because no response arrived after a few seconds; wait for a definitive contract resolution.

### 15.4. Business Code Must Not Collapse Errors into Failure

Wrong:

~~~java
try {
    paymentClient.pay(command);
    order.markPaid();
} catch (Exception ex) {
    order.markPaymentFailed(); // WRONG for ambiguous timeouts.
}
~~~

Sound design:

~~~java
try {
    PaymentResult result = paymentClient.pay(command);
    recordConfirmedResult(result);
} catch (TransportTimeoutException uncertain) {
    recordPendingVerification(command.operationId());
    scheduleStatusReconciliation(command.operationId());
}
~~~

Classes and methods in the second snippet are **domain pseudocode**, not built-in Java/Spring APIs. The point is never transitioning business state to `FAILED` when **all you know** is the caller received no reply.

## 16. GET, POST, PUT, PATCH, DELETE: Different Recovery Policies

| Method / operation | HTTP semantics | On timeout/cancel, safe to retry? |
| --- | --- | --- |
| GET resource | Safe, idempotent by spec | Often yes for transient errors within deadline; server must honor contract |
| HEAD | Safe, idempotent | Similar to GET |
| PUT replace representation | Idempotent in intended effect | Possibly if body is replayable and concurrency/ETag contracts hold |
| DELETE resource | Idempotent in intended effect | Possibly per contract; later attempts may return 404 |
| POST create order | Not idempotent by default | **Do not retry blindly**; requires key or status lookup |
| POST payment | Financial side effect | Must enforce idempotency/reconciliation; timeout = uncertain outcome |
| PATCH increment count by 1 | Usually non-idempotent | Do not retry without deduplication |
| PATCH set fixed status | Can be idempotent by design | Check contract/concurrency before retrying |

**Replayable body differs from idempotent operation:** `ByteArrayEntity` or a JSON DTO can replay identical bytes, yet two POSTs still create two orders. A one-shot `InputStream` does not magically become replayable just because PUT is idempotent.

### 16.1. Nested Retries Are Especially Dangerous After Timeouts

If the HTTP client retries 3 times and the service layer retries 3 times, a single logical operation can issue up to 9 HTTP attempts. For POSTs, each attempt risks another side effect without server deduplication. For GETs, retry storms still overload downstreams.

Assign **one layer to own deadlines and attempt budgets**, classify exceptions, and honor `Retry-After` when present. Never retry immediately when pools are saturated, as that expands pending queues and worsens outages.

### 16.2. Stop Retrying at Deadline, Not Necessarily Reconciliation

Once the caller's SLA expires, stop sending new HTTP POSTs hoping "one succeeds". Yet a **reconciliation workflow** may continue asynchronously if supported by your architecture: persist the operation ID, poll status, and emit the final result when determined.

This is a separate controlled workflow, **never keeping the original request thread hanging**. If the product lacks background jobs/automation, design within real capabilities rather than assuming invisible background workers exist.

## 17. Testing Lost Response After Commit Using a Stateful HTTP Server

Section 9 used a counter. To mirror real business systems, build a stateful test server:

~~~text
POST /payments (key=K)
  1. If K already has a result -> return stored result for K.
  2. If K is in progress -> return in-progress status.
  3. If K is absent -> atomically reserve and process.
  4. Persist result durably.
  5. First attempt: intentionally withhold response so client times out.
GET /payments/by-key/K
  -> returns SUCCEEDED with stored transaction ID.
~~~

Assertions to verify:

- After POST times out, one transaction **was recorded**.
- GET by key returns the same transaction ID.
- If policy allows retrying POST with identical key/payload, **no second transaction is created**.
- Retrying with a different key causes the server to treat it as a **new operation**; test demonstrates duplicate risk.
- Lost error responses or connection resets do not roll back committed transactions.

Do not claim to prove exactly-once semantics using an in-process `AtomicInteger`: production testing must verify database atomicity, concurrent duplicates, restarts, and failures right at commit boundaries.

### 17.1. Testing Failure Stages

| Test scenario | How to construct | Key assertion |
| --- | --- | --- |
| Pool acquire timeout | Occupy all slots, new request waits | Zero requests reach target server from new attempt; no blind retry |
| Connect refused | Port without listener | Classified as network exception |
| Bad DNS | Unresolvable test domain | No HTTP status; no token logged |
| Server reads partial request then drops | Proxy/server cuts upload socket | Do not infer operation never started |
| Server reads full request then lags | Hold response after reading body | Client times out; server state may have changed |
| Server commits then drops response | Delay/close post-commit | Client uncertain; server status `SUCCEEDED` |
| HTTP 504 from gateway | Gateway times out before backend | Backend may continue; reconcile |
| Client cancels before subscribe | Reactive publisher unsent | Normally zero HTTP exchanges; verify server count |
| Cancel after request body | Cancel future/Call/subscription | Client stops; server side effect does not auto-rollback |
| Very slow response body read | Streaming response | Stopping stream does not undo committed work |
| Retry POST same key | Server has dedup store | One transaction, multiple HTTP attempts |
| Retry POST different key | Server sees new key | Detects duplicate side effects |
| HTTP/2 `RST_STREAM` | h2-capable server/proxy | Stream cancelled; transaction does not auto-rollback |
| Concurrent callers same key | Latches/barriers | Single side effect per server contract |

### 17.2. Tests Must Inspect Server State

A mock that merely throws `TimeoutException` cannot test side effects. Maintain at least **server request count**, **received body/key**, and a **state store** (test fixture) to verify commits.

MockWebServer can delay responses or drop connections and record `RecordedRequest`. Yet knowing the server received a request **is not enough to verify commits**; track side effects explicitly using counters or state machines inside `HttpServer`, WireMock extensions, or test apps.

## 18. Cross-Layer Observability

A dashboard showing only `"HTTP timeout=1"` **cannot confirm business state**. Tracing/logging should correlate:

| Field | Source | Meaning |
| --- | --- | --- |
| `operationId` | Generated by caller pre-request | Identifies one business operation |
| `traceId`/`spanId` | Distributed tracing | Links client/gateway/server hops |
| HTTP method + URI template | Client and server | Categorizes endpoint without logging raw PII |
| `request_sent_at` | Client/transport | Send timestamp on client clock |
| `server_received_at` | Server | Server received request |
| `business_committed_at` | Business transaction | **Evidence side effect completed** |
| `response_headers_sent_at` | Server | Server attempted sending headers |
| `client_timeout_at` | Caller | Caller deadline expired |
| `client_cancel_reason` | Cancellation source | User cancel, deadline, shutdown, or load shedding |
| `server_processing_state` | Domain status endpoint | `PENDING`/`RUNNING`/`SUCCEEDED`/`FAILED` |
| `retry_attempt` | Retry policy | Number of attempts issued by logical operation |
| `connection_pool_pending` | Transport metrics | Whether pool contention occurred pre-send |

Attach a stable correlation ID **for the logical operation**, plus separate attempt IDs per dispatch. Never collapse attempts into one log line, or you lose visibility into dropped responses and server commits.

### 18.1. Distinguish Three Terminal States

- **CALL_SUCCEEDED:** client received and decoded response successfully.
- **CALL_TIMED_OUT/CANCELLED:** client stopped waiting.
- **BUSINESS_SUCCEEDED/FAILED/UNKNOWN:** verdict from the business-owning system.

Never merge these states. `CALL_TIMED_OUT` and `BUSINESS_SUCCEEDED` can happen simultaneously. Conflating them damages billing accuracy, inventory integrity, and product reliability.

### 18.2. Protect Sensitive Data

Never log `Authorization`, `Cookie`, full financial request bodies, tokens in URLs, or sensitive idempotency keys. In metrics, use **URI templates** (`/payments/{id}`) instead of raw IDs, and keep operation IDs out of high-cardinality metric labels. Trace IDs and operation IDs belong in structured logs with proper retention and access control, not every metric label.

## 19. Workflow for Handling Uncertain Outcomes

An integration workflow can proceed as follows:

~~~mermaid
flowchart TD
    A["Caller sends request with operation ID / idempotency key"] --> B{"Confirmed response received?"}
    B -- "2xx per contract" --> C["Persist confirmed success"]
    B -- "Definitive error status per contract" --> D["Classify error and fix/retry eligibility"]
    B -- "Timeout / connection reset / cancel" --> E["Mark UNKNOWN or PENDING_VERIFICATION"]
    E --> F["Query status by operation ID"]
    F --> G{"Which result?"}
    G -- "SUCCEEDED" --> C
    G -- "Confirmed FAILED" --> H["Persist FAILED"]
    G -- "PENDING / unknown" --> I["Bounded delayed reconciliation/check"]
    I --> F
    G -- "No status API available" --> J["Stop blind retries; escalate per operational runbook"]
~~~

**This is a business model requiring real infrastructure**, not an automatic feature built into HTTP clients. If an integration lacks status endpoints, webhooks, or reconciliation tools, negotiate the contract with the partner proactively; tighter timeouts alone cannot resolve side-effect ambiguity.

### 19.1. When Can You Conclude Failure?

Only with **evidence from the contract/server** that the command never executed—such as a business response confirming no transaction was created, a verified `FAILED` status query, or explicit server dedup/transaction guarantees. A connect timeout before opening a socket to the origin lowers the chance that specific attempt executed, though proxies, gateways, and retries complicate topologies; never generalize that conclusion blindly across every topology.

### 19.2. When Should You Stop Making the User Wait?

When the business deadline expires, return an honest message: **"Outcome not yet confirmed; the system will verify status"** only when verification actually exists; otherwise, inform the user the outcome needs checking and provide lookup/support paths. Never label something "failed" merely to return a quick response.

## 20. Common Mistakes

**"Client timeout means the server hasn't run."** False. The server may already have read the body or committed.

**"Calling `cancel()` cancelled the server transaction."** False. Cancelling an HTTP exchange/subscription is not domain cancellation.

**"Closing the TCP connection rolls back the database."** False. Committed transactions are not rolled back by socket write errors.

**"HTTP/2 `RST_STREAM` guarantees business cancellation."** False. It signals protocol stream termination.

**"Gateway returning 504 means the backend did nothing."** False. The backend may keep running and commit.

**"Nginx 499 proves a server error."** No. It is a non-standard proxy log convention for early client close, revealing nothing about business verdicts.

**"A 201 in server logs guarantees the client got 201."** False. Responses can drop between server and client.

**"Client hit `IOException`, so POST should retry right away."** False. Server may already have executed side effects; use idempotency and reconciliation.

**"A replayable JSON payload makes POST idempotent."** False. Repeatability and idempotency are distinct properties.

**"Thread interrupt always stops blocking network I/O and server tasks immediately."** No. Depends on implementation and timing.

**"`Mono.timeout` just creates an error without involving cancellation."** Incomplete. The operator cancels upstream, yet client cancellation never rolls back the server.

**"No connection left means no task left."** No. The server may continue processing received data or queued jobs.

**"Use tiny timeouts to prevent duplicates."** No. Tiny timeouts **increase uncertain outcomes**, especially when paired with retries.

**"Adding an `Idempotency-Key` header solves everything."** No. The server must durably store and enforce deduplication across scope/payload/TTL.

**"A single unit test mocking exceptions is enough."** No. Test server state when responses vanish post-commit.

**"Per-call timeouts alone handle retry chains."** No. An overall deadline spanning attempts, backoff, and dependencies is required.

## 21. Design and Operations Checklist

Before deploying an HTTP client to production:

- [ ] Clearly separate **call result** from **business result** in the domain model.
- [ ] Configure connect, pool acquire, read/response, and per-call timeouts appropriately.
- [ ] Enforce a business deadline across the total operation and all retries.
- [ ] Never assume HTTP cancellation causes server rollback.
- [ ] For side-effecting POST/PATCH calls, enforce idempotency or status lookup.
- [ ] Never generate a fresh idempotency key per retry of the same logical operation.
- [ ] Ensure request bodies are properly replayable when retrying.
- [ ] Configure backoff/jitter, `maxAttempts`, `Retry-After`, and concurrency limits.
- [ ] Avoid nested retries exceeding the budget.
- [ ] Consume and close response bodies/streams, including on timeouts/cancellations.
- [ ] Correlate logs/traces across caller, gateway, upstream, and business commits.
- [ ] Separate call timeouts, cancels, HTTP statuses, and business outcomes in metrics.
- [ ] Never log tokens, PII, raw payment payloads, or secret keys.
- [ ] Test scenarios where the server commits then delays or drops the response.
- [ ] Test cancellation pre-send, mid-upload, and post-commit.
- [ ] Test gateway `504` and client disconnects while the backend keeps processing.
- [ ] Establish reconciliation workflows when callers cannot learn outcomes immediately.
- [ ] Guard terminal operation states against late-arriving responses after cancellation.

## 22. Comprehensive Practice Exercise

You are building an HTTP client for three capabilities: order lookup, payment creation, and large report download.

1. Configure JDK HttpClient with `connectTimeout` and `HttpRequest.timeout`; explain each timeout's scope.
2. Run the `ClientTimeoutDoesNotUndoServerWork` test, observing client timeout while the server side-effect counter stays at 1.
3. Issue a second POST with the same operation key—first against a non-deduplicating server to observe duplicate risk, then add a dedup store so only one transaction is created.
4. Use Spring RestClient / Apache HttpClient 5 configured with distinct pool acquire and response timeouts; simulate each failure independently.
5. Use WebClient with `Mono.timeout`; observe `doFinally(SignalType.CANCEL)` on the upstream source and `onError` at the caller without inferring server rollback.
6. Use OkHttp `Call.cancel()` and `callTimeout`; test requests already received by the server before cancellation.
7. Simulate a gateway returning `504` while the backend keeps running, paired with server-side transaction state.
8. Simulate streaming GET; cancel after a few chunks and verify client releases body/pool resources while server logs may still reflect prior work.
9. Design `UNKNOWN/PENDING_VERIFICATION` states and an operation-ID lookup API for payments.
10. Write bounded retry tests for GET; for POST, enforce reusing the same idempotency key with zero duplicates.
11. Verify totals: retries + backoff + call timeouts never breach the business deadline.
12. Use trace/correlation IDs to compare client timeout timestamps against server commit timestamps.

### Self-Check Questions

**1.** Does a client `HttpTimeoutException` prove the server did not execute a POST?  
**Answer:** No. The server may have read the request, committed, and lost the response.

**2.** Is `cancel()` in OkHttp or `CompletableFuture` a database `ROLLBACK` command?  
**Answer:** No. It acts on the client exchange/transport; server database transactions require separate mechanisms.

**3.** Why can a server still succeed in writing after the client stops waiting?  
**Answer:** The server already received data, runs independently, and may not detect disconnects or may cross commit before cancellation arrives.

**4.** Does `RST_STREAM` in HTTP/2 guarantee the server cancelled business work?  
**Answer:** No. It stops a protocol stream without undoing side effects.

**5.** When a payment POST times out, what should the caller's state be if the outcome is unverified?  
**Answer:** `UNKNOWN` or `PENDING_VERIFICATION`, followed by contractual lookup/reconciliation—never assume `FAILED`.

**6.** Why is `callTimeout=3s` insufficient to bound three application retries?  
**Answer:** Each retry may be a separate Call with its own timeout, plus backoff. An overall business deadline is needed across the whole chain.

**7.** Can an idempotency key be reused across two independent payments?  
**Answer:** No. One key maps to one logical operation; retries of the same operation keep the same key.

**8.** Does `504 Gateway Timeout` prove the backend has not committed?  
**Answer:** No. It means the gateway did not receive a complete response on time; the backend may keep running and commit.

**9.** With `Mono.timeout`, can a subscriber error and upstream cancellation happen together?  
**Answer:** Yes. The timeout operator signals `onError` downstream and cancels the upstream source; this does not mean server rollback.

**10.** How do you prove a client timed out while the server actually processed the request?  
**Answer:** Use an HTTP test server holding side-effect state, commit before withholding the response, let the client time out, and assert the server state persists.

> **Takeaway:** HTTP timeouts and cancellation are **observability, wait, and transport limits**, not **business verdicts**. Clients can stop waiting while servers already have—or still are—processing. For side-effecting operations, design idempotency, status queries, reconciliation, overall deadlines, and **lost-response-after-commit** tests so systems stay both fast and accurate.
