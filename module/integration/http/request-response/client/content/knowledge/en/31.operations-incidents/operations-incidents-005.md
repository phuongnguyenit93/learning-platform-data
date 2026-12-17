# Read Timeout, Response Timeout, and Uncanceled In-Flight Requests

A payment service sends an HTTP POST to a partner. After three seconds, the client logs **Read timeout** and returns an error to the user. Yet the partner still completes the transaction in the fourth second. Another worker immediately retries, creating a second transaction. On the dashboard, everything looks as though “the client already timed out,” yet that neither proves **the request was canceled on the server**, nor proves the body stopped transmitting, let alone proves side effects did not occur.

Another scenario: an app issues a GET to download a large body. The provider returns headers after 100 ms, then streams 1 KiB every 400 ms. A **500 ms read idle timeout** never expires because bytes keep arriving steadily, yet the entire request drags on for tens of seconds, breaching a five-second SLA. A response-time metric measuring only until headers still reports “fast.”

The goal of this **Operations and Incidents** chapter lesson is to separate three independent questions:

1. **Which clock expired?** Waiting for a connection, headers, a single body read, the full response, or the end-to-end operation?
2. **Who stopped waiting and what was actually canceled?** A Future, subscription, task, HTTP exchange, TCP connection, or server-side business transaction?
3. **What consequences must be controlled?** The HTTP request may still run, resources may stay held, or a side-effecting command may have committed even though the caller received no response.

This lesson belongs to the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module: designing reliable Java HTTP clients for service integration from URIs, headers, methods, and responses to authentication, timeouts, retries, connection pooling, observability, and abnormal network testing. Examples use **JDK HttpClient**, **Spring RestClient**, **Spring WebClient**, **Reactor Netty**, JUnit 5, and HTTP test servers. No extra `SPECIAL_NOTE` applies.

After studying this lesson, you will be able to:

- Separate **connect timeout, pool acquisition timeout, response-header timeout, read idle timeout, body-read timeout, request timeout, and overall operation deadline**.
- Distinguish **HTTP 408/504** from client-originated timeouts, and distinguish timeouts from caller cancellations.
- Understand exact semantics of JDK `HttpRequest.timeout`, HTTP `BodyHandlers`, RestClient request factories, Reactor Netty `responseTimeout`, and Reactor `Mono.timeout`.
- Explain why a **canceled Future / reactive subscription** is only a cancellation signal, not a server rollback guarantee.
- Design **deadline propagation, retry budgets, idempotency keys, reconciliation, and bounded resources**.
- Write tests proving a server can still process commands after a client times out or cancels.
- Build dashboards, alerts, and incident runbooks distinguishing pool saturation, slow upstream headers, body stalls, slow trickles, and detached/background requests.

> **Example boundaries:** Java 21+, Spring Framework 6.x, BOM-compatible Reactor Core/Netty, JUnit Jupiter 5. Verify exact API names and method signatures against your application's library versions before using in production. Deadlines, durations, and figures in this lesson are **illustrative assumptions**, not benchmark results. Loopback HTTP examples use synthetic data; never replace production TLS/hostname verification or token security with test configurations.

## 1. Real-Time Model of an Outbound HTTP Request

### 1.1. A Call Has Multiple Stages

~~~mermaid
flowchart LR
    A["Logical request arrival"] --> B["Queue / bulkhead"]
    B --> C["Pool acquire"]
    C --> D["DNS / TCP / TLS"]
    D --> E["Write request headers + body"]
    E --> F["Wait response headers"]
    F --> G["Read response body chunks"]
    G --> H["Decode + validate"]
    H --> I["Commit result / reply"]
~~~

Not every request passes through every step sequentially: connection reuse skips TCP/TLS for one turn; HTTP/2 multiplexes multiple streams over one connection; request bodies can upload concurrently with responses; asynchronous clients use multiple callbacks. Still, the diagram pinpoints **where timers start and stop**.

### 1.2. Four Milestones to Log or Trace

| Milestone | Meaning | Why it matters |
| --- | --- | --- |
| **Logical start** | When the application accepts the work. | Measures real SLA including queuing. |
| **Request transmitted** | When the HTTP request is partially/fully sent. | Past this point side effects can occur. |
| **Response headers received** | Client knows the HTTP status. | Does not mean body reading/decoding is finished. |
| **Body consumed / operation completed** | Caller has a valid result or failure. | Measures end-to-end duration. |

For an API returning status 200 whose body arrives ten seconds later, **time-to-first-byte** can be tiny while **time-to-last-byte** is huge. Measuring only status/headers can trick you into thinking upstream is fast.

### 1.3. Budget Formula to Apply

~~~text
T_end_to_end =
  T_admission_wait
  + T_pool_wait
  + T_resolve_connect_tls
  + T_request_upload
  + T_wait_headers
  + T_response_body
  + T_decode_and_business
  + T_backoff_and_retries
~~~

This is a **conceptual breakdown of intervals** on an operation's critical path. Stages can overlap or repeat across retries; do not sum sub-metrics with mismatched measurement boundaries assuming they equal the exact total. Use an **absolute deadline from logical start** to cap every stage and retry under one shared budget.

### 1.4. An Incident Timeline Example

~~~text
00:00.000  Application receives order creation request.
00:00.050  Granted bulkhead permit.
00:00.140  Acquired connection.
00:00.160  POST begins sending.
00:00.240  Provider receives and writes order to DB.
00:02.000  Client sees no more bytes; idle read timeout fires.
00:02.015  Application returns 504 to caller.
00:02.050  Caller retries POST with a new request ID.
00:03.200  Provider commits/completes the initial order.
00:03.350  Provider starts processing the second POST.
~~~

The client's clock proves only that **the client stopped waiting**. It does not prove the provider rolled back the first transaction. Even if the user sees an error, the business state may be **UNKNOWN / PENDING RECONCILIATION**, not confirmed FAILED.

## 2. Timeout Map: Similar Names, Different Scopes

### 2.1. There Is No Single “HTTP Timeout”

| Type | Where does it start? | When does it end/trigger? | What it does **not** guarantee |
| --- | --- | --- | --- |
| **Admission timeout** | Logical request waits in bulkhead/worker queue. | Not admitted within budget. | Does not tell if upstream was called if boundaries are wrong. |
| **Pool acquire timeout** | Waiting for connection/HTTP2 stream slot. | Slot not leased before limit. | Does not mean DNS/connect is slow. |
| **DNS resolution timeout** | Resolver invoked. | Resolver yields no result within limit. | Not automatically governed across all DNS stacks by a single connect timeout. |
| **Connect timeout** | Starting TCP connection. | TCP not established in time. | Does not bound response/body duration. |
| **TLS handshake timeout** | Starting handshake. | TLS handshake incomplete before limit. | Does not guarantee certificate trust or fast server replies. |
| **Request write timeout** | Sending headers/body. | Insufficient bytes sent due to slow peer/socket stall. | Does not include server processing time after upload. |
| **Response-header timeout** | Request sent, waiting for status/headers per client policy. | Headers do not arrive in time. | Does not bound the entire response body. |
| **Read idle timeout** | During response reading. | No network read progress for a continuous interval. | Slow trickle bytes can keep resetting the timer. |
| **Full-body timeout** | Starting body consumption or body-encompassing deadline. | Body incomplete before limit. | Does not cancel server side effects. |
| **Per-attempt timeout** | Each HTTP attempt. | Attempt exceeds its budget. | Multiple retries can breach total SLA. |
| **Overall deadline** | When logical operation starts. | Entire operation budget exhausted. | Does not roll back already-committed side effects. |

Names vary across transports and frameworks. **Read timeout** in a blocking request factory usually limits waiting for socket data, with exact semantics dependent on implementation; Reactor Netty's **responseTimeout** has the scope defined in Reactor Netty docs; **Mono.timeout** is a publisher-level operator. Never set “3000 ms” everywhere assuming all three behave identically.

### 2.2. Response-Header Timeout vs Full-Response Timeout

~~~text
GET /report
  t=0 ms: request sent
  t=100 ms: 200 OK + headers received
  t=110 ms: body chunk 1
  t=210 ms: body chunk 2
  t=310 ms: body chunk 3
  ...
  t=30 s: final body chunk
~~~

Response headers arrive in **100 ms**; a timer stopping at headers reports healthy. Yet the app needs the full JSON to proceed, making real latency **30 seconds**. For a five-second SLA, you need an **overall deadline or full-body budget**, not just time-to-first-byte.

### 2.3. Read Idle Timeout vs Total Read Time

If the rule is “no new bytes within 500 ms” and the server sends **1 byte every 400 ms**, every read makes progress. After 1,000 bytes, total elapsed time hits ~400 seconds. Result: **read idle timeout never fires**, yet the SLA is wildly breached. That is why idle timeouts must pair with a **total deadline**.

### 2.4. HTTP 408 and 504 Are Not Client-Side Timeouts

- **HTTP 408 Request Timeout:** server reports it did not receive a complete request message within the time it was prepared to wait, per HTTP semantics.
- **HTTP 504 Gateway Timeout:** gateway/proxy reports it did not receive a timely response from its upstream.
- **Client-side TimeoutException / SocketTimeoutException / responseTimeout:** client stopped waiting per its own configuration; it may **never have received an HTTP response/status**.

Never record **httpStatus=504** merely because Java threw `TimeoutException`. Without a status line, metadata should have **httpStatus=null** and a populated **timeoutStage**. Conversely, receiving **504** means the client received **an HTTP response**; the body may be empty or hold error metadata.

### 2.5. Absolute Deadlines vs Relative Durations

A five-second total request budget from arrival spans multiple steps. If each step receives its own five seconds:

~~~text
queue 5 s + connect 5 s + headers 5 s + body 5 s
  = could drag on for 20 s before failing
~~~

Better is calculating a single deadline:

~~~text
deadline = logical_start_monotonic_time + 5 seconds
remaining = deadline - now

before each potentially blocking stage:
  if remaining <= 0: reject/timeout
  else cap stage budget by remaining
~~~

Use **monotonic time** for durations within one process. If propagating deadlines across machines, handle clock skew: propagate remaining timeout/budget and attach observation timestamps for tracing rather than blindly trusting a peer's wall clock.

## 3. Cancellation Is a Signal, Not a Rollback Guarantee

### 3.1. Levels of “Canceled”

~~~mermaid
flowchart TD
    A["Caller timeout / disconnect"] --> B["Application stops waiting"]
    B --> C["Task or subscription receives cancel"]
    C --> D["HTTP client attempts exchange cancellation"]
    D --> E["Socket close / HTTP2 reset / resource release"]
    E --> F["Server may notice disconnect upon I/O"]
    F --> G{"Business side effect already committed?"}
    G -->|Yes| H["Reconcile; network cancel cannot rollback"]
    G -->|No| I["Server may still proceed without cooperative cancellation"]
~~~

Not every step occurs. A caller may disconnect while the application runs a detached fire-and-forget task, never propagating cancellation to the HTTP client. Or the client closes the stream/TCP connection while the server runs a DB transaction without checking the socket again. **Terminating a network connection does not equal rolling back a database.**

### 3.2. Distinguishing Four Claims

| Claim | How can it be verified? | Conclusion not allowed |
| --- | --- | --- |
| **Caller stopped waiting** | Request controller/future timeout log. | Server stopped. |
| **Cancellation was requested** | `CompletableFuture.cancel`, Reactor CANCEL signal. | TCP closed immediately. |
| **Transport severed** | Socket/HTTP2 stream close/reset telemetry. | Provider did not commit. |
| **Provider confirmed no commit or rolled back** | Provider transaction/status API, idempotency record, reconciliation. | Cannot infer solely from client timeout. |

### 3.3. Cancellation Can Originate from Many Sources

- **User cancels action:** UI cancel or client connection disconnect.
- **Gateway deadline:** API gateway stops waiting for the application.
- **Application timeout:** `CompletableFuture`/Reactor timeout operator.
- **Worker/job cancellation:** shutdown, redeploy, scheduler cancel, distributed job abort.
- **Bulkhead/load shedding:** rejected before creating an outbound request.
- **Circuit breaker:** fails fast before sending; does not cancel already-sent requests.

Each source needs to know **whether the outbound request started**. If a bulkhead rejects pre-send, no upstream reconciliation is needed. If a POST was fully transmitted, timeout leaves the outcome **UNKNOWN**.

### 3.4. Local Logs Alone Cannot Guarantee “Real Cancellation”

A log line:

~~~text
request_timeout: 3000 ms, canceled=true
~~~

is merely an **application assertion**. To be sure, correlate the client exchange, connection close/stream reset, provider logs, and (when side effects exist) query transaction state. A server can continue working after the client left, especially if it commits to DB before responding or enqueues work internally.

### 3.5. HTTP/1.1 and HTTP/2 Cancel Differently

Under HTTP/1.1, canceling an in-flight request often forces the client to **close the connection** instead of reusing it, depending on client/transport/body stage. Under HTTP/2, the client can cancel **one stream** via reset while keeping the TCP connection alive for other streams. Still, HTTP/2 `RST_STREAM` does not undo server business side effects already committed. Never treat **closed socket count** as canceled operation count under HTTP/2 multiplexing.

### 3.6. Canceling a Task While the Request Keeps Running in Detached Work

~~~java
// Anti-pattern: spawns work detached from caller lifecycle.
CompletableFuture.runAsync(
    () -> paymentClient.charge(command));

return "request accepted";
~~~

Without a durable queue/job system, tracing, and clear ownership, the request keeps running after the caller times out, losing correlation, retry budgets, and result retrieval. Never use “fire-and-forget” to hide latency. For genuinely asynchronous work, use a **durable job ID, state machine, idempotency, and reconciliation**, never an ownerless background task.

## 4. JDK HttpClient: Synchronous, Asynchronous, and Body Consumption

### 4.1. HttpRequest.timeout Does Not Replace All Timers

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.time.Duration;

HttpClient http = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(1))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

HttpRequest request = HttpRequest.newBuilder(
            URI.create("https://inventory.example.test/v1/items/SKU-7"))
        .timeout(Duration.ofSeconds(3))
        .header("Accept", "application/json")
        .GET()
        .build();
~~~

- `HttpClient` **connectTimeout** governs establishing a new connection, not waiting for a response on a reused connection.
- **HttpRequest.timeout** is the JDK-defined request timeout. When it expires, the call can throw **HttpTimeoutException**; verify actual coverage across stages and body handlers.
- With **BodyHandlers.ofString() / ofByteArray()**, `send` waits until the body is received/assembled per handler, though large responses cause memory pressure.
- With **BodyHandlers.ofInputStream()**, `send` can return once headers arrive and expose the body as an **InputStream read afterward**; never assume request timeout guards long subsequent stream reads automatically.

### 4.2. Example: Body Read After send Has Returned

~~~java
import java.io.InputStream;
import java.net.http.HttpResponse;

HttpResponse<InputStream> response = http.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

int status = response.statusCode(); // Headers may already be here.
try (InputStream body = response.body()) {
    byte[] firstBytes = body.readNBytes(4096);
    // A large response may have many more bytes after firstBytes.
}
~~~

Having the status after `send` **does not mean the body finished downloading**, and **closing the InputStream** is required even if parsing/validation fails. Depending on JDK implementation, closing early may prevent connection reuse if the body was not drained; that is still far better than leaking a hung stream/connection lease.

### 4.3. Separating Response Timeout from Body-Read Timeout in Logs

~~~text
Case A:
  send(...) timed out waiting for response headers
  -> HttpTimeoutException / connect timeout subtype depending on stage.

Case B:
  send(...) returned HttpResponse<InputStream>
  -> later body.read(...) stalled
  -> separate read deadline/cancel must protect it.

Case C:
  send(...) returned status 504
  -> This is an HTTP response, not a client timeout exception.
~~~

Because exception types vary by JDK/connector/version, incident classifiers should capture **stage, actual status if received, cause chain, duration, and cancellation source**. Never lump all three into a single `SOCKET_TIMEOUT`.

### 4.4. sendAsync Returns CompletableFuture and Cancel Is Best Effort

~~~java
import java.net.http.HttpResponse;
import java.util.concurrent.CompletableFuture;

CompletableFuture<HttpResponse<byte[]>> inFlight =
        http.sendAsync(
                request, HttpResponse.BodyHandlers.ofByteArray());

// When the caller gives up on the request:
boolean accepted = inFlight.cancel(true);
// accepted reflects future state, not proof of server rollback.
~~~

JDK HttpClient attempts to cancel exchanges when `sendAsync`'s `CompletableFuture` is canceled. Still, cancellation **may not take effect immediately**, may close/prevent reuse of connections depending on protocol, and **cannot undo operations already sent to the server**. Java `Future.cancel` returns a boolean per Future semantics, not provider confirmation that the request went unprocessed.

### 4.5. Enforcing an Overall Deadline with Best-Effort Cancel

One caller-side control pattern, suitable for testing small responses:

~~~java
import java.time.Duration;
import java.util.concurrent.CancellationException;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

static HttpResponse<byte[]> fetchWithBudget(
        HttpClient http,
        HttpRequest request,
        Duration remaining)
        throws InterruptedException, ExecutionException,
               TimeoutException {
    if (remaining.isZero() || remaining.isNegative()) {
        throw new TimeoutException("No remaining operation budget");
    }

    CompletableFuture<HttpResponse<byte[]>> exchange =
            http.sendAsync(
                    request, HttpResponse.BodyHandlers.ofByteArray());
    try {
        return exchange.get(
                remaining.toNanos(), TimeUnit.NANOSECONDS);
    } catch (TimeoutException ex) {
        exchange.cancel(true); // Best-effort transport cancellation.
        throw ex;
    } catch (InterruptedException ex) {
        exchange.cancel(true);
        Thread.currentThread().interrupt();
        throw ex;
    }
}
~~~

This is a **deadline coordination pattern for small responses**: `get`'s timeout caps waiting on the **CompletionStage of the full body**, since `BodyHandlers.ofByteArray()` completes only once the body is assembled per handler. Never use unbounded `ofByteArray()` for untrusted bodies; use bounded `BodySubscriber`/streaming decoders, per-connection/per-read policies, and a total deadline covering data consumption. **`Future.get(timeout)`** only caps caller wait time; calling cancel is a best-effort async cancellation request, not a guarantee the network/server stopped.

### 4.6. CompletableFuture.orTimeout Pitfall

~~~java
CompletableFuture<HttpResponse<byte[]>> pending =
        http.sendAsync(
                request, HttpResponse.BodyHandlers.ofByteArray());

pending.orTimeout(3, TimeUnit.SECONDS);
~~~

The **orTimeout** operator schedules exceptional completion on the `CompletableFuture`, yet completing the future with `TimeoutException` **does not prove the underlying HTTP exchange was canceled at the transport or server**. Never equate exceptional completion with socket closure; when cancellation is needed, wire an explicit cancellation path and test connector behavior. Avoid creating a detached timeout future and losing the handle to the original HTTP exchange.

### 4.7. Traces to Capture for JDK

| Fact | Example |
| --- | --- |
| Operation | GET inventory, POST charge |
| Request attempt number | 1/2 |
| Time until headers | 120 ms or none |
| HTTP status | 200, 503, or null |
| Body fully consumed | true/false |
| Timeout stage | CONNECT, WAIT_HEADERS, BODY_READ, OVERALL |
| Cancellation requested | true/false + source |
| Result classification | HTTP_ERROR, CLIENT_TIMEOUT, CANCELLED, UNKNOWN_EFFECT |
| Provider correlation | Sanitized request ID/idempotency key |

Do not log Authorization, cookies, full payloads, query secrets, or raw bodies when analyzing timeouts.

## 5. Spring RestClient: Timeouts Depend on the Request Factory

### 5.1. RestClient Does Not Implement One Unified Timeout

**Spring RestClient** provides a synchronous API with builder, `retrieve`, and `exchange`. However, connect/read timeouts are enforced by the underlying **ClientHttpRequestFactory**, such as `SimpleClientHttpRequestFactory`, `JdkClientHttpRequestFactory`, or `HttpComponentsClientHttpRequestFactory`. Do not assume timeout config on factory A behaves identically to factory B across DNS, connection leasing, TLS handshake, response headers, or body reads.

A service can change dependencies and receive a different request factory via classpath/auto-configuration. When investigating incidents, always record **which factory is actually in use**. With proxies, keep-alive, and pooling, connection/request timeout configuration at the Apache/Netty/JDK layer matters more than the `RestClient` facade name.

### 5.2. SimpleClientHttpRequestFactory Example

~~~java
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

SimpleClientHttpRequestFactory factory =
        new SimpleClientHttpRequestFactory();
factory.setConnectTimeout(1000); // milliseconds
factory.setReadTimeout(1500);    // milliseconds

RestClient client = RestClient.builder()
        .baseUrl("https://inventory.example.test")
        .requestFactory(factory)
        .build();
~~~

This example uses Spring Framework 6.x millisecond setters. **Read timeout on this factory configures socket/connection reads**, not a promise that “the entire HTTP operation completes in 1500 ms.” If chunks arrive under the read timeout spacing, the body can last far longer than 1500 ms. Executor waits, bulkheads, and business logic outside RestClient are likewise outside that read timeout.

### 5.3. Apache HttpComponents: Adds Connection Request Timeout

When using Apache HttpClient 5 via Spring's request factory, you may configure **connection request timeout** for pool leasing, connect timeout, and response/socket timeout. Builder/settings APIs vary by Spring/HttpClient version; verify against your exact BOM. Schematic configuration:

~~~text
connectionRequestTimeout: budget waiting for pool lease
connectTimeout:           budget establishing a new connection
response/socketTimeout:   budget waiting for response/read per transport
overallDeadline:          application-enforced cap across full logical operation
~~~

If the pool has only 20 connections and 200 blocking operations arrive, **lease wait time** can dominate even when the provider responds fast once called. Logging “read timeout” without pool metrics misleads investigations. Never add connect timeout and pool wait together assuming that bounds the overall deadline.

### 5.4. RestClient.retrieve and exchange Are Distinct Status Paths

~~~java
import org.springframework.http.HttpStatusCode;
import org.springframework.web.client.RestClient;

InventoryDto inventory = client.get()
        .uri("/v1/inventory/{sku}", "SKU-7")
        .retrieve()
        .onStatus(HttpStatusCode::isError,
                (request, response) -> {
                    int status = response.getStatusCode().value();
                    throw new IllegalStateException(
                            "Upstream HTTP status " + status);
                })
        .body(InventoryDto.class);
~~~

With **retrieve()**, Spring applies default or custom status handlers for 4xx/5xx. With **exchange()**, application code checks status/body directly per exchange API semantics. **Receiving HTTP 504** is not the same as a factory read timeout; here the status handler sees **504**. During an actual connect/read timeout, there is usually no response status for the handler to run; classify the factory exception or wrapper appropriately.

### 5.5. Do Not Turn Read Timeout Into “No Inventory”

~~~java
// Wrong if every failure is treated as resource not found.
try {
    return client.get()
            .uri("/v1/inventory/{sku}", sku)
            .retrieve()
            .body(InventoryDto.class);
} catch (Exception ignored) {
    return null;
}
~~~

This hides DNS/TLS failures, 401, 503, malformed JSON, pool starvation, and timeouts. An API returning 404 may map to NotFound per contract; **a read timeout is not proof that the SKU does not exist**.

### 5.6. Blocking Methods Do Not Auto-Cancel When the Caller Leaves

If a Servlet handler runs a blocking RestClient call on a worker, a gateway giving up after two seconds **does not prove the blocked worker was interrupted**. The worker can keep waiting until the underlying request factory times out or the body completes. Even with Servlet async requests or Spring MVC virtual threads, cancellation propagation depends on orchestration. You need:

- Operation deadline from ingress to outbound.
- Cancel/interrupt signaling down to tasks where supported by the framework.
- HTTP request factories with aligned timeouts.
- Metrics for active workers after ingress disconnect.
- Server tests confirming upstream continues when responses arrive late.

`Thread.interrupt()` is not guaranteed to abort every native blocking I/O or JDBC call; verify behavior per library version and resource cleanup.

## 6. Reactor Netty responseTimeout: Silence Between Network Reads

### 6.1. Transport-Layer Response Timeout

Reactor Netty `HttpClient` offers **responseTimeout(Duration)**. Per Reactor Netty documentation, this is the maximum duration **between network-level read operations** while receiving a response, not an absolute stopwatch summing all chunks.

~~~java
import java.time.Duration;
import reactor.netty.http.client.HttpClient;

HttpClient nettyHttp = HttpClient.create()
        .responseTimeout(Duration.ofSeconds(2));
~~~

Distinguish:

~~~text
headers followed by no body bytes for 3 s
  -> Triggers responseTimeout(2 s).

response streams bytes steadily every 1 s for 30 s
  -> Each silence gap is under 2 s;
     responseTimeout is not a 2 s total cap.
~~~

**Key takeaway:** `responseTimeout` is transport-level protection against response inactivity, while **`Mono.timeout`** serves as an application-level whole-publisher timeout. Do not set `responseTimeout=2 s` assuming every GET must finish within two seconds.

### 6.2. Configuring Reactor Netty: Pool, Connect, Response

~~~java
import java.time.Duration;
import io.netty.channel.ChannelOption;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

ConnectionProvider pool = ConnectionProvider.builder(
        "inventory-outbound")
        .maxConnections(50)
        .pendingAcquireMaxCount(100)
        .pendingAcquireTimeout(Duration.ofMillis(600))
        .build();

HttpClient http = HttpClient.create(pool)
        .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 1000)
        .responseTimeout(Duration.ofSeconds(2))
        .followRedirect(false);

WebClient webClient = WebClient.builder()
        .baseUrl("https://inventory.example.test")
        .clientConnector(
                new ReactorClientHttpConnector(http))
        .build();

// At application shutdown with no remaining in-flight operations:
pool.dispose();
~~~

**pool pendingAcquireTimeout=600ms** differs from **TCP connect timeout=1000ms** and **responseTimeout=2s**. A request can time out queuing for a connection before the HTTP server ever sees it. With HTTP/2, connection count and active stream count are not equivalent; observe pool and stream limits separately. When configuring SSL handshake timeouts, wiretap, resolvers, or proxies, include those boundaries in your breakdown.

### 6.3. Do Not Confuse Reactor Netty responseTimeout with Reactor Mono.timeout

| Property | Reactor Netty `responseTimeout` | Reactor Core `Mono.timeout` |
| --- | --- | --- |
| **Layer** | HTTP client transport/Netty pipeline. | Reactive publisher signals. |
| **Observed unit** | Transport read inactivity. | Time to publisher signal or inter-signal gap per operator. |
| **Covers full body?** | Not an absolute total elapsed budget. | Can, if placed on a Mono completing only once body is consumed. |
| **Aware of upstream service queue?** | No; Netty exchange scope only. | Yes, if publisher wraps queue/pool/decode from subscription. |
| **Cancels server side effects?** | No. | No. |

`Flux.timeout` monitors Flux signal gaps and resets between elements; if an absolute deadline is needed for an entire streaming operation, use a dedicated overall budget/cancellation controller rather than attaching an inter-element idle timeout thinking it is a total cap.

### 6.4. ResponseTimeout Differs from Server Request Timeout

An API gateway might time out after 5 s and emit HTTP 504; meanwhile Netty `responseTimeout=2s` fires before the gateway sends 504. The client sees a **local timeout** with no HTTP status. With Netty `responseTimeout=8s`, the client receives HTTP 504 at second five — **HTTP_ERROR(504)**. Both logs reflect the same root slowdown yet produce different observations and retry handling.

### 6.5. Different Errors While Reading Body

A partial body followed by connection reset can trigger premature close/`IOException`/codec errors depending on transport. If status 200 arrived, failure diagnostics should capture:

~~~text
actualHttpStatus = 200
bodyCompleted = false
failureStage = RESPONSE_BODY
transportCause = connection_reset
~~~

Do not conflate this with **200 JSON null**, nor treat it as **success** just because headers arrived. Read the complete body, validate checksum/schema when required, and clean up connection/stream resources on failure.

## 7. Spring WebClient: Publisher Timeouts and Cancellation Propagation

### 7.1. Placing Timers at the Right Spot in the Reactive Chain

Example WebClient GET requiring complete JSON:

~~~java
import java.time.Duration;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;
import reactor.core.publisher.SignalType;

public final class InventoryReactiveClient {
    private final WebClient webClient;

    public InventoryReactiveClient(WebClient webClient) {
        this.webClient = webClient;
    }

    public Mono<InventoryDto> get(String sku) {
        return webClient.get()
                .uri("/v1/inventory/{sku}", sku)
                .accept(MediaType.APPLICATION_JSON)
                .exchangeToMono(response -> {
                    int status = response.statusCode().value();
                    if (status != 200) {
                        return response.releaseBody().then(
                                Mono.<InventoryDto>error(
                                    new IllegalStateException(
                                        "HTTP " + status)));
                    }
                    return response.bodyToMono(InventoryDto.class)
                            .switchIfEmpty(Mono.error(
                                    new IllegalStateException(
                                        "Empty inventory response")))
                            .doOnNext(InventoryDto::validate);
                })
                .timeout(Duration.ofSeconds(3));
    }
}
~~~

Here `Mono<InventoryDto>` completes only after `bodyToMono` decodes and validates the payload; therefore `Mono.timeout(3s)` covers from subscription through value/error/completion of the chain. Placing a timeout only on a publisher completing at headers while consuming the body elsewhere fails to guard **full body consumption**.

Note that **3 seconds from subscription excludes time spent outside the publisher**: ingress queues, waiting before subscribing, blocking transforms downstream of the timeout, or external retries can still blow past the overall logical deadline. Start a clock at logical arrival and pass remaining budget into the chain.

### 7.2. Mono.timeout Emits Error and Requests Upstream Subscription Cancellation

~~~java
import java.time.Duration;
import java.util.concurrent.TimeoutException;
import reactor.core.publisher.Mono;
import reactor.core.publisher.SignalType;

Mono<InventoryDto> upstream =
        inventoryReactiveClient.get("SKU-7")
                .doFinally(signal -> {
                    if (signal == SignalType.CANCEL) {
                        // Record metric: application cancel requested.
                    }
                });

Mono<InventoryDto> guarded = upstream
        .timeout(Duration.ofSeconds(2));
~~~

When the timeout operator expires, it emits `TimeoutException` downstream and cancels the upstream subscription per Reactor semantics. That confirms only that cancellation **was signaled down the publisher chain**. Whether the HTTP connector closes a channel or resets a stream, and whether the provider stops processing, are separate steps requiring tests.

**Watch where `doFinally` is placed:** Placing it **after** the timeout operator sees **ON_ERROR** (timeout) downstream, not necessarily CANCEL. To observe cancellation of the original subscription, place `doFinally` **before** the timeout operator as shown. If you place timeouts twice (inside `get` and outside), know which clock wins; keep tests focused on one clear layer so failure sources are unambiguous.

### 7.3. Never Create Detached Subscriptions in WebClient Filters/Adapters

~~~java
// Wrong: request subscribed independently of caller publisher.
webClient.post()
        .uri("/v1/payments")
        .bodyValue(command)
        .retrieve()
        .bodyToMono(String.class)
        .subscribe();

return Mono.just("accepted");
~~~

When the caller cancels the returned publisher, it **cannot cancel a manually subscribed inner chain**. The HTTP POST keeps running in the background, and errors surface only in Reactor hooks/logs instead of business flows. For true async jobs, use **queues/durable state/idempotency**, never a hidden detached `subscribe()` in an adapter.

### 7.4. Timeout Is Not an HTTP 504 Response

~~~java
return webClient.get()
        .uri("/v1/inventory/{sku}", sku)
        .retrieve()
        .bodyToMono(InventoryDto.class)
        .timeout(Duration.ofSeconds(3))
        .onErrorMap(java.util.concurrent.TimeoutException.class,
                ex -> new DependencyDeadlineExceeded(
                        "Inventory deadline elapsed", ex));
~~~

`DependencyDeadlineExceeded` is an application-defined exception. This snippet classifies **local deadlines**. When the provider returns HTTP 504, `WebClient.retrieve` emits `WebClientResponseException` with status 504 rather than turning into `TimeoutException`. Never map every `WebClientResponseException` or 504 to a local timeout and drop the status.

### 7.5. Caller-Disconnect Cancellation Does Not Automatically Cross Every Layer

If a WebFlux handler returns a properly composed `Mono` and the framework cancels the subscription when the caller closes the connection, cancellation **can** reach WebClient. However, if the handler:

- Calls `subscribe()` manually.
- Hands commands to a queue/`ExecutorService` without retaining a cancel handle.
- Converts `Mono` to a `CompletionStage` without linking cancellation.
- Catches errors and triggers retries in an unlinked publisher lifecycle.
- Runs blocking JDBC/CPU work outside cooperative cancellation.

then outbound calls can keep executing. Test the **actual ingress framework/connector code path** rather than assuming every browser disconnect stops upstream requests.

### 7.6. Flux Stream Timeouts Differ from JSON Monos

An HTTP stream:

~~~java
Flux<InventoryEvent> events = webClient.get()
        .uri("/v1/inventory/events")
        .retrieve()
        .bodyToFlux(InventoryEvent.class)
        .timeout(Duration.ofSeconds(2));
~~~

In `Flux`, the `timeout` operator usually monitors **time until the next signal**, so a steady stream can live indefinitely. If a business operation must end within 30 seconds regardless of event rate, enforce an **absolute total deadline** or cap record count/duration. `InventoryEvent` is an example DTO.

### 7.7. Do Not Retry After Cancellation

A chain with `retryWhen` must stay bounded:

~~~java
return upstreamCall()
        .retryWhen(retryPolicy)
        .timeout(overallRemaining);
~~~

This is schematic code: `upstreamCall`, `retryPolicy`, and `overallRemaining` are application-defined. With `timeout` outside `retryWhen`, the outer operator can cancel the entire retry chain once budget runs out. With `timeout` inside `retryWhen`, **each attempt** gets its own timeout and retries can exceed the total deadline. Test scheduling/cancellation and actual network attempt counts rather than guessing from operator order alone.

## 8. Why Can the Network/Server Still Be Working After Cancellation?

### 8.1. Example With Multiple Non-Cooperative Layers

~~~mermaid
sequenceDiagram
    participant UI as Caller
    participant GW as Gateway
    participant APP as App
    participant HC as HTTP Client
    participant API as Provider
    participant DB as Provider DB
    UI->>GW: POST createCharge
    GW->>APP: Request
    APP->>HC: send POST
    HC->>API: HTTP POST
    API->>DB: Commit charge
    Note over GW: Gateway deadline elapsed
    GW-->>UI: 504 timeout
    Note over APP: Application may still wait
    API-->>HC: Response after caller left
    HC-->>APP: 201 Created (possibly discarded)
    Note over DB: Charge already committed
~~~

If the gateway times out without propagating cancellation to App, the HTTP client finishes and the server commits. Even if App cancels, an **already-committed DB change** cannot be undone by closing TCP. Always trace logical operations, idempotency keys, and provider transaction references together.

### 8.2. Five Common Causes

| Cause | Symptom | How to verify |
| --- | --- | --- |
| **Timeout only at ingress gateway** | Gateway 504 before app logs HTTP completion. | Join traces across gateway-app-upstream. |
| **Detached task / `subscribe()`** | HTTP attempts continue climbing after caller cancels. | Find tasks lacking parent lifecycle/cancel handles. |
| **Unclosed body stream** | Pool leases remain active, TCP reads continue. | HTTP client/connection pool metrics, stream lifecycles. |
| **Non-cooperative/unsupported cancellation** | Future canceled yet blocking method/DB keeps running. | Thread dumps/JFR/provider status. |
| **Server already committed side effect** | Payment/order exists despite client timeout. | Reconciliation API and idempotency records. |

### 8.3. Why Might the Server Not Detect Disconnect Right Away?

The server may be:

1. Running in-memory CPU processing.
2. Waiting on a DB transaction or broker acknowledgment.
3. Writing side effects before serializing any response.
4. Enqueuing the command internally detached from the HTTP socket.
5. Performing no socket I/O until writing the response.

Closing the client-side socket does not automatically interrupt a server busy inside CPU/DB work. The server may notice broken pipe only when writing the response — by which point the action is already complete.

### 8.4. Cooperative Provider Cancellation Mechanisms

If the provider offers a **cancel job API** or an idempotent operation state machine, the client can send a separate cancellation call. Yet:

- Cancel commands and execution can race; cancel may arrive post-commit.
- A 202 cancel response may mean only **cancel request accepted**, not `ROLLED_BACK`.
- Query terminal status: `CANCELED`, `SUCCEEDED`, `FAILED`, `UNKNOWN`.
- Never assume rollback unless explicitly guaranteed by the provider contract.

For financial or shipping operations, **compensation** (refund, void, cancel shipment) is a distinct business workflow, not a transport rollback.

### 8.5. Defining Uncertain Business States

A practical state model for side-effecting POSTs:

~~~text
NEW
  -> SENT
  -> CONFIRMED_SUCCESS
  -> CONFIRMED_FAILURE
  -> UNKNOWN / PENDING_RECONCILIATION
  -> RECONCILED_SUCCESS or RECONCILED_FAILURE
~~~

Never transition **TIMEOUT → CONFIRMED_FAILURE** without provider rejection/rollback proof. Users can receive a “verifying status” response with the operation ID, or a background job enqueues reconciliation per contract.

### 8.6. Practical Exactly-Once Semantics

HTTP transport does not guarantee exactly-once side effects. Achieving near-exactly-once business semantics requires:

- Stable business operation ID / idempotency key.
- Provider deduplication by key with documented retention.
- Identical key on retries of the same logical operation — never generating a fresh key.
- Status query/reconciliation when responses are lost.
- Idempotent consumers, deduplication, and transaction state in your own app.

If a provider lacks idempotency and status queries, timeouts after POST submission present an unresolvable ambiguity requiring manual reconciliation rather than blind retries.

## 9. Designing Deadline Propagation and Timeout Budgets

### 9.1. Single Source of Deadline per Logical Operation

Assuming an end-to-end SLA of **5 seconds** from command arrival, carry one deadline across all phases:

~~~text
0 ms        logical operation starts
0–200 ms    queue/bulkhead wait
200–400 ms  pool acquire/connect
400–1700ms  HTTP attempt 1
1700–1900ms retry backoff (if safe)
1900–4300ms HTTP attempt 2
4300–5000ms reserve for validation/persistence/result
5000 ms     overall deadline
~~~

This schedule is illustrative, not mandatory defaults. Every attempt must check **remaining time**, never resetting to a fresh 5 seconds. For side-effecting transactions, policy may **forbid retrying** even if budget remains.

### 9.2. Deadline Helper Using In-Process Monotonic Time

~~~java
import java.time.Duration;
import java.util.concurrent.TimeoutException;

public final class OperationDeadline {
    private final long startedNanos = System.nanoTime();
    private final long budgetNanos;

    public OperationDeadline(Duration budget) {
        if (budget.isNegative() || budget.isZero()) {
            throw new IllegalArgumentException(
                    "budget must be positive");
        }
        this.budgetNanos = budget.toNanos();
    }

    public Duration remainingOrThrow()
            throws TimeoutException {
        long elapsed = System.nanoTime() - startedNanos;
        long remaining = budgetNanos - elapsed;
        if (remaining <= 0L) {
            throw new TimeoutException(
                    "Logical operation deadline exceeded");
        }
        return Duration.ofNanos(remaining);
    }
}
~~~

Suitable for small budgets (seconds/minutes), avoiding overflow on huge Durations when converting to nanoseconds. **`System.nanoTime()`** measures elapsed time within one JVM, not a wall-clock timestamp for HTTP headers. If a task sits queued before creating the helper, it **misses admission wait**; instantiate the deadline when the logical operation begins.

### 9.3. Passing Remaining Budget Down to the HTTP Client

~~~java
OperationDeadline deadline =
        new OperationDeadline(Duration.ofSeconds(5));

// After admission wait; right before HTTP call:
Duration remaining = deadline.remainingOrThrow();

HttpRequest request = HttpRequest.newBuilder(uri)
        .timeout(remaining)
        .GET()
        .build();
~~~

This sets per-attempt request timeout to remaining budget, which **does not protect all body streams** in JDK HttpClient. Enforce overall control across async tasks/body decoding and response completion as shown in section 4. With Spring blocking clients, request factory read timeouts may not adjust flexibly per request across all implementations; pair operation-level executor deadlines with safe transport timeouts.

### 9.4. Never Sum Stage Timeouts Past Overall Deadline

~~~text
connectTimeout = min(configuredConnectTimeout, remaining)
poolAcquireTimeout = min(configuredAcquireTimeout, remaining)
responseIdleTimeout = configuredIdleTimeout
bodyCompletionDeadline = remaining after headers
retryBackoff = min(policyDelay, remaining budget)
~~~

Response idle timeout can keep its own value (e.g., 2s between reads) while the **absolute overall deadline remains enforced**. If remaining budget is less than retry delay, do not sleep only to time out; fail or defer per policy.

### 9.5. Downstream Services Must Not Receive a Fresh Full Timeout

Suppose Service A has a 5s SLA and calls Service B after spending 4s. If B receives a header saying “timeout=5s,” the chain can stretch another 5s and breach the caller's SLA. Propagate remaining budget (minus network overhead) or deadline metadata accounting for clock skew. Never trust external caller headers to hold resources open indefinitely; clamp against server-side maximums.

### 9.6. Retry Policy Tied to Budget and Idempotency

| Scenario | Starting retry decision |
| --- | --- |
| Idempotent GET, connect failed before headers, 2s left | Can retry once with bounded jitter. |
| GET received HTTP 503 + Retry-After 10s, 2s left | Do not wait 10s inside sync SLA; return failure/defer. |
| POST payment timed out after sending body | Reconcile first; retry with same idempotency key only if provider supports it. |
| POST failed pre-connect with zero bytes sent | Verify policy; safer to retry once stage is proven pre-send. |
| PATCH version conflict HTTP 412 | Never blindly retry identical payload/ETag. |
| Caller canceled | Never retry canceled operations. |
| Unknown exception/cause | Never default to unbounded retries. |

### 9.7. How Much Timeout Is Enough?

Example configuration for a GET operation with a 5s SLA:

~~~text
admission wait        max 200 ms
pool acquire          max 300 ms
TCP connect           max 1 s
TLS handshake         max 1 s (if new TLS connection)
response read idle    max 1.5 s between network reads
overall deadline      5 s from logical arrival
max attempts          2 only for replay-safe GET
retry total budget    bounded by same 5 s deadline
~~~

Limits need not sum to 5s because stages overlap and connections reuse. Size using each dependency's **latency budget/SLO**; never copy example values directly into production. On slow trickles, only **overall** caps total duration.

## 10. Resource Lifecycle After Timeout and Cancellation

### 10.1. Closing Bodies Is Part of Timeout Hygiene

Once headers arrive, you may hold a socket/pool lease and a body stream. On error paths:

~~~java
HttpResponse<InputStream> response =
        http.send(request, HttpResponse.BodyHandlers.ofInputStream());
try (InputStream body = response.body()) {
    if (response.statusCode() != 200) {
        // Capture status + bounded error body if needed.
        throw new UpstreamHttpFailure(response.statusCode());
    }
    return parseBoundedBody(body);
}
~~~

`UpstreamHttpFailure` and `parseBoundedBody` are application-defined. Whether the parser throws or status is 503, try-with-resources closes the body. Never drain huge error bodies endlessly just to preserve connection reuse; cap bytes, close, and accept non-reuse when necessary.

### 10.2. Releasing WebClient Bodies When Discarded

~~~java
return webClient.get()
        .uri("/v1/inventory/{sku}", sku)
        .exchangeToMono(response -> {
            int status = response.statusCode().value();
            if (status == 204) {
                return response.releaseBody()
                        .thenReturn(new EmptyResult());
            }
            if (status != 200) {
                return response.releaseBody().then(
                        Mono.error(new UpstreamHttpFailure(status)));
            }
            return response.bodyToMono(InventoryDto.class);
        });
~~~

`EmptyResult` is an illustrative DTO; in real business APIs, 204 succeeds only if permitted by endpoint contract. When touching low-level `DataBuffer`, follow Reactor Netty/Spring ownership/ref-count/release rules so buffers are never leaked on cancel/error. `exchangeToMono` assists lifecycle management, yet custom streaming subscriptions still require explicit cancellation/cleanup design.

### 10.3. Pool Exhaustion After Client Timeouts

A wave of timeouts can pile up waiting tasks/futures, yet production symptoms look starkly concrete:

~~~text
active connections = maxConnections
pendingAcquire queue = maxPending
pending acquire latency p99 climbs
new GETs hit acquire timeouts even while provider looks idle
~~~

One culprit is unconsumed/unreleased body streams; others are slow providers, slow trickles pinning slots, or pools undersized for in-flight concurrency. Do not blame “Netty bugs” globally; use metrics and thread dumps/traces to verify lease ownership.

### 10.4. When Cancellation Arrives After HTTP Response Headers

While streaming a body, the connector cancels the subscription and closes/resets the stream; already-arrived bytes may sit in buffers. Never assume:

- Zero bytes arrive immediately after requesting cancellation.
- Every pooled connection remains reusable.
- The provider stops recording side effects.
- Response bodies auto-free if app code manually retained `DataBuffer`s.

Test **cancellation during body**, then send follow-up requests and verify pool queues/active leases recover.

### 10.5. Service Shutdown With In-Flight Requests

Graceful shutdown requires:

1. Stop accepting **new work**.
2. Let in-flight read-only requests finish within a finite budget.
3. Request cancellation on remaining tasks per policy.
4. For side-effecting operations left UNKNOWN, persist durable reconciliation records.
5. Dispose HTTP clients/`ConnectionProvider`s and shut down executors.
6. Never log “all payments aborted” merely because the JVM shut down.

In Java 21, `ExecutorService` implements `AutoCloseable`; closing can wait for tasks per semantics. For hard shutdowns, set clear deadlines/interrupt policies so uncooperative blocking I/O does not stall termination past orchestration limits.

### 10.6. Bulkheads and Queues Must Be Bounded

Lightweight virtual threads and reactive async do not prevent one million concurrent requests from creating:

~~~text
1,000,000 logical operations
  -> 1,000,000 context/timeout objects
  -> bounded 50 HTTP connection slots
  -> 999,950 operations waiting/queued
~~~

Never accept unlimited requests merely because you use virtual threads or publishers. Enforce **admission limits**, bounded wait queues, and early overload rejection. Pool `pendingAcquireTimeout` caps only pool waiting, not overall deadlines or upstream quotas.

## 11. Observing Incidents: Logical Operation vs HTTP Attempt

### 11.1. Instrument Both User-Visible Deadlines and Network Attempts

~~~text
logical_operation_id = order-1287
incoming_request_id = ingress-abc
outbound_attempt_id = attempt-1
upstream_request_id = partner-req-foo
idempotency_key = operation-1287
retry_attempt = 1
~~~

One logical operation can generate multiple network attempts (retries, redirects, token refreshes), each with its own pool lease and timeout. Counting only HTTP attempts makes traffic look higher while completed business operations drop. **Correlation IDs** and **idempotency keys** serve distinct purposes: tracing an exchange does not grant deduplication semantics.

### 11.2. Recording Unambiguous Outcomes

| Outcome | HTTP status | Timeout stage | Cancellation source | Side effect certainty |
| --- | --- | --- | --- | --- |
| HTTP 504 from gateway | 504 | Gateway/gateway's upstream | none local | UNKNOWN for sent POST |
| Client connect timeout | null | CONNECT | local timeout | request usually unsent; verify stage |
| Pool acquisition timeout | null | POOL_ACQUIRE | local timeout | upstream not called on that attempt |
| Response idle timeout | null or known header status | WAIT_HEADERS/BODY_READ | transport timeout | UNKNOWN after POST |
| `Mono.timeout` | null or known status | OVERALL_PUBLISHER | timeout operator | UNKNOWN after POST |
| User disconnect | depends on stage | none/unknown | CALLER_DISCONNECTED | UNKNOWN if request sent |
| `Future.cancel(true)` | depends on stage | none/unknown | APPLICATION_CANCEL | Unknown from cancel boolean alone |

If HTTP status 200 arrived and the body reset afterward, keep **actualHttpStatus=200** and **bodyCompleted=false**. Without a status, never fabricate 500/504. For HTTP 408/504, preserve the original status as a protocol fact.

### 11.3. Baseline Metrics

| Suggested metric or dimension | Meaning |
| --- | --- |
| **outbound.logical.duration** | End-to-end latency from logical arrival. |
| **outbound.attempt.duration** | Duration of each HTTP attempt. |
| **outbound.pool.acquire.duration** | Connection/stream wait time. |
| **outbound.response.headers.duration** | TTFB/headers latency if connector measures it. |
| **outbound.body.read.duration** | Full body consumption latency. |
| **outbound.timeout.count{stage}** | Timeouts across CONNECT, POOL, RESPONSE_IDLE, BODY, OVERALL. |
| **outbound.cancel.requested.count{source}** | Caller/app cancellation requests. |
| **outbound.cancel.transport_confirmed.count** | Only if reliable transport telemetry exists. |
| **outbound.inflight / pool.pending / pool.active** | Whether requests and leases are accumulating. |
| **outbound.retry.attempts / rate_limited.count** | Retry storms/quota pressure. |
| **business.operation.unknown.count** | Side effects awaiting reconciliation. |

These are **illustrative metric names**, not defaults emitted by every JDK/Netty/Spring version. Use low-cardinality labels: upstream, operation template, stage, status family, cancellation source. Never make raw URLs, tokens, business IDs, or random correlation IDs metric labels.

### 11.4. Safe Structured Logs

~~~json
{
  "event": "outbound_operation_timed_out",
  "upstream": "payment-provider",
  "operation": "createCharge",
  "logicalOperation": "synthetic-op-17",
  "attempt": 1,
  "httpStatus": null,
  "timeoutStage": "RESPONSE_BODY",
  "elapsedMs": 3000,
  "cancelRequested": true,
  "cancelSource": "OVERALL_DEADLINE",
  "sideEffectState": "UNKNOWN",
  "traceId": "synthetic-trace-17"
}
~~~

Never log JSON bodies with payment data, Authorization, Cookies, access tokens, signed URLs, raw PII queries, or payload-bearing exception messages. Sanitize logged source/request IDs against CR/LF injection with retention/access controls. Never use log tables as the sole reconciliation state store.

### 11.5. Trace Spans Should Reflect Stages

~~~mermaid
flowchart TD
    A["logical createCharge span"] --> B["admission wait"]
    A --> C["outbound attempt 1"]
    C --> D["pool acquire"]
    C --> E["connect / TLS"]
    C --> F["request write"]
    C --> G["response headers"]
    C --> H["body read"]
    A --> I["reconcile if UNKNOWN"]
~~~

Not every instrumentation creates all sub-spans automatically; combine Micrometer/OTel instrumentation with custom events. Distinguish **client span ended due to timeout** from **provider span still running**; a finished parent span does not prove remote child execution stopped.

### 11.6. Reading p99 Alongside Active Requests

Low headers p95 with high full-body p99 points to **slow body / streaming**. High pool acquire wait p99 points to **pool saturation/leaks**. High logical duration with low HTTP attempt duration points to **admission queues, retry backoff, or CPU decoding**. Active in-flight climbing after caller disconnects points to **missing cancellation propagation**.

## 12. Incident Runbook: Diagnosing Timeouts by Symptom

### 12.1. First Question: Was an HTTP Status Received?

~~~mermaid
flowchart TD
    A["Alert: outbound timeout / slow request"] --> B{"Client received HTTP status?"}
    B -->|Yes| C{"Status 408 / 504 / 429 / 5xx?"}
    C -->|Yes| D["HTTP_ERROR; preserve status, headers, provider trace"]
    C -->|No| E["Check body incomplete / decoder / local deadline"]
    B -->|No| F["No HTTP response; classify stage"]
    F --> G{"Pool acquire / connect / TLS?"}
    G -->|Yes| H["Check pool, DNS, network, TLS"]
    G -->|No| I["Check request write, wait headers, read idle, overall"]
    D --> J["Correlate with upstream / gateway"]
    E --> J
    H --> J
    I --> J
    J --> K{"Side-effecting request sent?"}
    K -->|Yes| L["Stop blind retry; reconcile / idempotency"]
    K -->|No| M["Apply bounded retry or safe failure"]
~~~

This sequence avoids the common mistake of seeing “timeout” and blindly tweaking **read timeout** or growing the connection pool. Determine which stage stalled, whether an HTTP status arrived, whether a body stream stayed open, and whether the caller canceled.

### 12.2. Symptom: All Requests Time Out After the Exact Same Interval

Check:

1. Does the API gateway/inbound deadline match that exact duration?
2. Does the outbound client share a 2s/3s timeout?
3. Is `Mono.timeout` outside the entire chain or per HTTP attempt?
4. Are deadlines/remaining budgets propagated from ingress?
5. Is `httpStatus` null or genuinely 504?
6. Do server logs show completion after client timeout?

If clients consistently time out at 3.000s while upstream finishes in 3,200 ms, either the app deadline is too tight or upstream slowed down. **Do not raise timeouts blindly**: review SLAs, queue/latency distributions, and downstream capacity. For side-effecting calls, stop auto-retries before checking for duplicates.

### 12.3. Symptom: Fast Response Headers, Request Hangs Long Afterward

Clues:

~~~text
headers received at 100 ms
first body byte at 120 ms
last body byte after 30 s
HTTP status 200
~~~

Investigation path:

- Is the server streaming chunked/gzip bodies continuously?
- Is a **full-body deadline** enforced?
- Are small chunks continually resetting the read idle timeout?
- Is body buffering/JSON decoding waiting for the complete document?
- Is slow consumer backpressure stalling reads?
- Is the payload huge or CPU decompression/validation slow?

For intentionally unbounded streams (SSE), do not force JSON-document completion caps; use **stream-specific lifetime/idle policies**, heartbeats, record caps, and bounded subscription ownership.

### 12.4. Symptom: Low CPU Yet High Pool Pending Acquire

Possibilities:

- `maxConnections` is lower than in-flight concurrency.
- Some responses are not consumed/released/closed.
- High read-idle timeout lets slow trickles pin slots.
- Multiple client instances contend on the same upstream quota, slowing replies.
- HTTP/2 stream limit reached despite low TCP socket count.

Actions:

1. Measure active/idle connections, pending leases, and p99 acquire wait.
2. Measure open response bodies and cancellation counts.
3. Compare request attempts/s against provider successful throughput.
4. Test for leaks across consecutive error responses followed by recovery.
5. Tune pools **with bounds and upstream protection**, never unbounded.

### 12.5. Symptom: Request Keeps Processing After Caller Left

Trace lifecycle:

~~~text
ingress disconnect
  -> app handler cancellation
  -> task/subscription cancellation
  -> HTTP exchange cancel requested
  -> transport close/reset
  -> provider stop/commit status
~~~

At each arrow, verify instrumentation and test coverage. Look for **unmanaged `subscribe()`**, lost `CompletableFuture` handles, non-interruptible async tasks, callbacks continuing retries, unclosed HTTP body streams, and non-cooperative blocking drivers. **Databases do not roll back** just because a socket closed.

### 12.6. Symptom: Duplicate Payments/Orders After a Timeout Wave

Business safety first:

1. **Stop blind retries** for `UNKNOWN`-outcome side-effecting POST/PATCH requests.
2. Correlate logical operation IDs/idempotency keys to provider transaction IDs.
3. Query provider status: pending, committed, rejected.
4. Compensate via approved business workflows (void/refund/cancel), never raw duplicate POSTs.
5. Drain unfinished reconciliation records.
6. Fix idempotency/retry policies and add fault tests losing responses post-commit.

Raising response timeout from 3s to 10s lowers visible timeouts yet **never fixes race/duplication** when networks can still drop responses anytime.

### 12.7. Symptom: HTTP Attempts Keep Climbing After Timeout

Possibilities:

- `retryWhen` sits **outside** the overall deadline and keeps resubscribing attempts.
- Timer only completes a wrapper `CompletableFuture` exceptionally while the underlying exchange runs on.
- Detached tasks/subscriptions.
- Scheduler queued retries without rechecking cancellation/deadline before executing.
- Proxy caller timeout not propagated into the service.

Inspect attempt IDs and timestamps. Useful invariant:

~~~text
After logical operation CANCELLED/EXPIRED:
  no new application-level attempts for that logical operation;
  in-flight cancellation must be requested;
  resources must converge back to baseline;
  side-effect state may remain UNKNOWN pending reconciliation.
~~~

Never mark side-effect state `CONFIRMED_FAILED` just because attempts stopped.

### 12.8. First 15-Minute Incident Workflow

| Step | Action | Expected output |
| --- | --- | --- |
| 1 | Identify affected upstream/operation/tenant scope. | Blast radius and error budget. |
| 2 | Separate HTTP 408/504 from local timeouts. | Accurate failure category. |
| 3 | Inspect pool/connect/headers/body/overall timing distributions. | Stage bottleneck. |
| 4 | Check retries, offered attempts, 429/503. | Presence of retry amplification. |
| 5 | Inspect in-flight/pending pools/threads/event loops. | Resource exhaustion check. |
| 6 | For POST/PATCH, verify idempotency/reconciliation. | Prevent duplicate side effects. |
| 7 | Trace from client to provider. | Confirm whether server kept processing. |
| 8 | Apply temporary mitigation: rate limit/load shed/disable retry/rollback. | Limit damage. |

This is a **technical runbook**, not a substitute for incident management, security response, or business approval processes. Production retry/timeout changes must follow change control and monitor p99/error budgets.

## 13. Abnormal Network Test Scenario Matrix

This matrix lists **expected outcomes**, not identical exception subclasses across all JDK/Spring/Netty versions.

| # | Scenario | Key observation | Classification / what to assert |
| --- | --- | --- | --- |
| 1 | Request rejected pre-bulkhead permit. | No HTTP sent. | `ADMISSION_REJECTED`, zero upstream attempts. |
| 2 | Pool exhausted, `pendingAcquireTimeout`. | Lease not acquired. | `POOL_ACQUIRE_TIMEOUT`, do not label network read. |
| 3 | DNS hostname fails resolution. | Not connected. | `DNS_FAILURE`, status null. |
| 4 | TCP connect to unresponsive IP. | Connect budget expires. | `CONNECT_TIMEOUT`, status null. |
| 5 | TLS handshake hangs/expires. | TCP may connect. | `TLS_HANDSHAKE_TIMEOUT`, never fake HTTP 504. |
| 6 | Server reads request body too slowly. | Request upload stalls. | `WRITE_TIMEOUT`/cancellation, side effect stage per evidence. |
| 7 | Server sends no headers. | Waiting on status line. | `RESPONSE_HEADERS_TIMEOUT`. |
| 8 | Fast 200 headers, body delayed 10s. | Status known, body incomplete. | `FULL_BODY_DEADLINE`/`READ_IDLE` per config. |
| 9 | 200 headers, steady chunks under idle threshold. | Body unfinished, idle silent. | `OVERALL_DEADLINE` caps total. |
| 10 | 200 headers, body stalls completely for 3s. | Idle gap breached. | `RESPONSE_READ_IDLE_TIMEOUT`. |
| 11 | 200 headers, truncated JSON with intact HTTP framing. | Parser fails. | `DECODE_ERROR`, status=200. |
| 12 | `Content-Length` larger than actual bytes, socket closes. | Incomplete transport. | `BODY_READ_FAILURE`, status=200 if received. |
| 13 | HTTP 503 + empty body. | Actual status 503 present. | `HTTP_ERROR(503)`, not client timeout. |
| 14 | HTTP 504 from proxy. | Actual status 504 present. | `HTTP_ERROR(504)`, never local `TimeoutException`. |
| 15 | HTTP 408 from server. | Actual status 408 present. | `HTTP_ERROR(408)`, not DNS timeout. |
| 16 | HTTP 429 + Retry-After 5. | Quota signal. | `RATE_LIMITED`, bounded retries. |
| 17 | Client times out at 2s, server returns 200 at 3s. | Caller stops before response. | Local deadline, server may finish. |
| 18 | Client cancels Future before send. | No headers/body sent. | `CANCELLED`, no side effect if unsent confirmed. |
| 19 | Client cancels Future after POST body sent. | Provider received command. | `CANCELLED` locally; business status `UNKNOWN`. |
| 20 | WebClient `Mono.timeout` after 2s. | Downstream `TimeoutException`. | Upstream cancellation requested; server may proceed. |
| 21 | WebClient `doFinally` before timeout. | `SignalType.CANCEL` observable. | Proves reactive subscription cancel only. |
| 22 | WebClient `doFinally` after timeout. | `SignalType.ON_ERROR`. | Do not conclude transport didn't cancel. |
| 23 | WebClient `subscribe()` detached from parent. | POST continues after caller cancels. | Detached operation, lifecycle bug. |
| 24 | Gateway times out while app blocking worker waits. | HTTP request continues. | Missing cancellation propagation. |
| 25 | Slow JSON decode after full body read. | Network finished, CPU busy. | `CPU/DECODE_DELAY`, not read timeout. |
| 26 | Body read fails, stream not closed. | Pool pending queue grows. | Resource leak test. |
| 27 | Error 503 parsed yet body unreleased. | Pool starvation. | Cleanup failure. |
| 28 | Single HTTP/2 stream reset. | TCP connection stays usable. | Separate stream cancel from socket close. |
| 29 | GET retried within budget. | 2 attempts, one success. | Bounded attempt count/elapsed. |
| 30 | POST retried after timeout with new idempotency key. | Can duplicate charge. | Test must reject this behavior. |
| 31 | POST timed out yet server committed. | Provider state succeeded. | `UNKNOWN -> RECONCILED_SUCCESS`. |
| 32 | POST timed out and server rollback verified. | Provider state failed. | `UNKNOWN -> RECONCILED_FAILURE`. |
| 33 | Caller cancels while waiting for pool. | No HTTP sent. | Removed from pending queue, zero leaks. |
| 34 | Caller cancels after headers, before body end. | Partially read body. | In-flight closes/releases, no success DTO. |
| 35 | Service graceful shutdown with active POST. | Task may be interrupted. | Durable reconciliation record; no blind replay. |
| 36 | Retry-After 60s, 2s deadline left. | Cannot wait safely. | No retry in synchronous operation. |
| 37 | Pool acquisition takes 1s, response takes 20ms. | Slow total. | Pool bottleneck, not provider latency. |
| 38 | Servlet disconnect triggers no handler cancel. | Worker stays active. | Framework lifecycle test, no assumptions. |
| 39 | Reactive pipeline maps cancel to empty result. | False success possible. | Never silently succeed on cancellation. |
| 40 | Idempotent POST returns prior result on same-key retry. | Zero duplicate mutations. | Contract-verified behavior. |

### 13.1. Organizing Test Suites

- **Timeout taxonomy:** pool/connect/TLS/headers/body/overall and HTTP 408/504.
- **Publisher/future cancellation:** before send, after headers, during body, after commit.
- **Body read semantics:** delayed body, slow trickle, incomplete framing, malformed JSON.
- **Resource lifecycle:** stream close, pool lease release, HTTP/2 stream reset.
- **Business safety:** idempotency keys, `UNKNOWN` state, reconciliation, and compensation.
- **Operational behavior:** retry counts, logs/traces, alerts, ingress disconnects.

Never cram every case into one 90-second test asserting only “timeout happened.” Short, deterministic tests with clear oracles diagnose far better.

## 14. JUnit: Proving the Server Executed Side Effects After Client Cancellation

This is the **core test** of the topic. Instead of asserting only `Future.isCancelled`, it uses a **real loopback HTTP server**, a side-effect counter, and two **`CountDownLatch`es** to hold the response until the test triggers cancellation. Because the server increments the counter **before** responding, the test proves a critical reality: **the future is canceled, yet the server-side action still occurred**.

### 14.1. Sleep-Free JDK HttpServer Test

~~~java
import static org.junit.jupiter.api.Assertions.*;

import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class CancellationAfterCommitTest {
    @Test
    void canceledClientFutureDoesNotUndoServerSideEffect()
            throws Exception {
        AtomicInteger committed = new AtomicInteger();
        CountDownLatch serverCommitted = new CountDownLatch(1);
        CountDownLatch releaseResponse = new CountDownLatch(1);

        ExecutorService serverWorkers =
                Executors.newCachedThreadPool();
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        server.setExecutor(serverWorkers);

        server.createContext("/payments", exchange -> {
            try {
                // Server genuinely reads the request body.
                exchange.getRequestBody().readAllBytes();

                // Synthetic side effect for verification.
                committed.incrementAndGet();
                serverCommitted.countDown();

                // Hold off sending the HTTP response.
                if (!releaseResponse.await(
                        5, TimeUnit.SECONDS)) {
                    return;
                }

                byte[] payload = "{\"payment\":\"created\"}"
                        .getBytes(StandardCharsets.UTF_8);
                exchange.getResponseHeaders().set(
                        "Content-Type", "application/json");
                exchange.sendResponseHeaders(201, payload.length);
                exchange.getResponseBody().write(payload);
            } catch (IOException | InterruptedException ex) {
                // Client cancel may cause IOException on write.
                // That DOES NOT undo committed.incrementAndGet().
                if (ex instanceof InterruptedException) {
                    Thread.currentThread().interrupt();
                }
            } finally {
                exchange.close();
            }
        });

        server.start();
        try {
            URI uri = URI.create(
                    "http://127.0.0.1:"
                            + server.getAddress().getPort()
                            + "/payments");
            HttpClient client = HttpClient.newBuilder()
                    .connectTimeout(Duration.ofSeconds(1))
                    .followRedirects(HttpClient.Redirect.NEVER)
                    .build();

            HttpRequest request = HttpRequest.newBuilder(uri)
                    .header("Content-Type", "application/json")
                    .POST(HttpRequest.BodyPublishers.ofString(
                            "{\"operationId\":\"synthetic-17\"}"))
                    .build();

            CompletableFuture<HttpResponse<String>> future =
                    client.sendAsync(
                            request,
                            HttpResponse.BodyHandlers.ofString());

            assertTrue(serverCommitted.await(
                    3, TimeUnit.SECONDS),
                    "Provider must receive and commit first");
            assertEquals(1, committed.get());

            // Cancel future before server sends response.
            assertTrue(future.cancel(true));
            assertTrue(future.isCancelled());

            // Never assume request went unprocessed:
            assertEquals(1, committed.get());
        } finally {
            releaseResponse.countDown();
            server.stop(0);
            serverWorkers.shutdownNow();
        }
    }
}
~~~

**Explanation:**

- A real POST HTTP request travels to the loopback `HttpServer`.
- The handler reads the body, increments `committed`, and signals `serverCommitted`.
- The test cancels only after verifying the side effect happened, before the server replies.
- The future reaches canceled state, yet `committed` remains **1**.
- When the server tries writing the response post-cancel, it may encounter `IOException` or succeed depending on timing/transport; the test **does not assert synchronous instant socket closure**.

This test proves **cancellation does not roll back already-committed side effects**. It does not prove every provider continues after cancel, does not simulate real DB transaction rollbacks, and does not validate per-JDK/connector network cancellation internals. It is a safety regression test preventing false assumptions.

### 14.2. Why Not Test Using Arbitrary Thread.sleep?

Writing:

~~~text
server sleeps 500 ms
client waits 300 ms
client cancels
assert server processed
~~~

introduces races: the server might not have received the request before cancel, or CI load might invert timings. **`CountDownLatch`** enforces strict logical ordering:

~~~text
Server committed -> signal
Test observed signal -> cancel future
Test asserts committed
~~~

Bounded delays remain useful for response-timeout tests; **latches** are superior for proving commit-vs-cancel ordering.

### 14.3. Upgrading to an Idempotency Regression Test

Extend the fake server with a map:

~~~text
idempotencyKey -> paymentResult
~~~

Send two attempts with the same key (attempt 1 canceled post-commit, attempt 2 retried). Assert:

- HTTP request count may be **2**.
- Business mutation count is **only 1**.
- Both attempts carried the **exact same idempotency key**.
- Attempt 2 returns attempt 1's stored result per simulated provider contract.

If a retry sends a new key, the test must catch **mutation count becoming 2** and fail policy. That shows why retry safety cannot be verified solely through HTTP status/timeouts.

### 14.4. Observe Responses at the Exact Stage Under Test

Asserting only `cancel(true)` returns true tests `Future` lifecycle. To verify transport cancellation:

1. Attach transport metrics/tracing to see exchange abort or stream reset.
2. Check connection reuse after cancel per protocol/JDK.
3. Check whether the provider observes client disconnect while writing the response.
4. Never claim the provider canceled business logic merely on disconnect.

Under HTTP/2, the stream may reset while the TCP connection keeps serving other requests. Under HTTP/1.1, the client may close the connection on cancel. Neither alters the rule for **already-committed side effects**.

## 15. JUnit + MockWebServer + Reactor Test: Timeouts and Cancellation

### 15.1. Slow Response Headers Over Real HTTP

MockWebServer can delay sending response headers, simulating an upstream holding requests before emitting status. Example:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Duration;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicBoolean;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.SignalType;
import reactor.test.StepVerifier;

class ReactiveCancellationTest {
    @Test
    void timeoutRequestsCancelOfOriginalSubscription()
            throws Exception {
        MockWebServer server = new MockWebServer();
        server.start();
        try {
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .setHeader("Content-Type", "text/plain")
                    .setHeadersDelay(2, TimeUnit.SECONDS)
                    .setBody("late response"));

            WebClient client = WebClient.builder()
                    .baseUrl(server.url("/").toString())
                    .build();
            CountDownLatch canceled = new CountDownLatch(1);

            var source = client.get()
                    .uri("/slow-headers")
                    .retrieve()
                    .bodyToMono(String.class)
                    .doFinally(signal -> {
                        if (signal == SignalType.CANCEL) {
                            canceled.countDown();
                        }
                    });

            StepVerifier.create(
                    source.timeout(Duration.ofMillis(150)))
                    .expectError(TimeoutException.class)
                    .verify(Duration.ofSeconds(4));

            assertTrue(canceled.await(
                    2, TimeUnit.SECONDS),
                    "Underlying reactive subscription was canceled");
        } finally {
            server.shutdown();
        }
    }
}
~~~

This test uses a real HTTP socket to verify **`Mono.timeout` emits `TimeoutException`** and **cancellation signals the original upstream publisher** (since `doFinally` sits before `timeout`). **It does not prove the provider aborted DB/CPU work**, nor assert socket closure within exact milliseconds. Wall-clock tests experience scheduling jitter; if flaky in CI, widen the margin between timeout and delay or latch request arrival before starting the timer.

### 15.2. Slow Trickle: Idle Gap Timeout Does Not Equal Overall Timeout

A pure Reactor test free of network timing illustrates signal semantics:

~~~java
import java.time.Duration;
import java.util.concurrent.TimeoutException;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class ReactiveTimeoutSemanticsTest {
    @Test
    void frequentElementsAvoidIdleTimeoutButNotTotalDeadline() {
        StepVerifier.withVirtualTime(() ->
                Flux.interval(Duration.ofMillis(100))
                    .take(100)
                    .timeout(Duration.ofMillis(250))
                    .collectList()
                    .timeout(Duration.ofMillis(450)))
                .thenAwait(Duration.ofMillis(500))
                .expectError(TimeoutException.class)
                .verify();
    }
}
~~~

- Each element arrives every 100 ms; the 250 ms timeout **between elements** never triggers.
- `collectList` waits for all 100 elements (~10 seconds virtual time).
- `Mono.timeout` 450 ms bounds **total `collectList` completion** and terminates the stream.

This tests **Reactor operator semantics**, not Netty transport `responseTimeout`. Virtual time does not fast-forward MockWebServer, DNS, TCP, or SSL handshakes. To test Netty `responseTimeout` across network-read gaps, throttle body transmission on a real socket server and inspect the connector-appropriate exception/cancellation.

### 15.3. Testing That 504 Is an HTTP Status, Not Local TimeoutException

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;

class GatewayTimeoutStatusTest {
    @Test
    void http504IsAReceivedResponse() throws Exception {
        MockWebServer server = new MockWebServer();
        server.start();
        try {
            server.enqueue(new MockResponse()
                    .setResponseCode(504)
                    .setHeader("Content-Type", "text/plain")
                    .setBody("gateway timeout"));

            HttpRequest request = HttpRequest.newBuilder(
                    server.url("/inventory/SKU-7").uri())
                    .GET()
                    .build();
            HttpResponse<String> response =
                    HttpClient.newHttpClient().send(
                            request,
                            HttpResponse.BodyHandlers.ofString());

            assertEquals(504, response.statusCode());
            assertEquals("gateway timeout", response.body());
            assertEquals(1, server.getRequestCount());
        } finally {
            server.shutdown();
        }
    }
}
~~~

This test proves the client received HTTP 504. **Never** assert a local timeout occurred when complete headers/body arrived from the server. If a JSON error body violates schema, preserve `actual HTTP status=504` before parsing vendor details.

### 15.4. Testing Body Slower Than Response Headers

~~~java
server.enqueue(new MockResponse()
        .setResponseCode(200)
        .setHeader("Content-Type", "application/json")
        .setHeadersDelay(100, TimeUnit.MILLISECONDS)
        .setBodyDelay(2, TimeUnit.SECONDS)
        .setBody("{\"sku\":\"SKU-7\",\"availableUnits\":10}"));
~~~

This fixture runs inside a test with a started server. With JDK HttpClient `BodyHandlers.ofInputStream()`, `send` returns after headers while `body.read` still blocks; measure **time to headers vs full body completion** separately and verify body-read/overall deadlines. With `BodyHandlers.ofByteArray()`, completion covers the body per handler. With WebClient `bodyToMono`, the `Mono` completes only after decoding the full body.

### 15.5. Testing Cancellation Mid-Body Read

A fixture sending a small body in pieces:

~~~java
server.enqueue(new MockResponse()
        .setResponseCode(200)
        .setHeader("Content-Type", "application/json")
        .setBody("{\"sku\":\"SKU-7\",\"availableUnits\":10}")
        .throttleBody(1, 200, TimeUnit.MILLISECONDS));
~~~

When the client times out/cancels before the full body arrives:

- Never build a successful `InventoryDto` from partial JSON.
- Do not issue extra network retries after cancellation.
- Body resources must be released/closed.
- A normal follow-up request still completes within deadline.
- If HTTP status 200 was observed, preserve `status=200`/`bodyIncomplete=true`.

**Never assert exact premature-close exception text.** Netty/JDK/mock server versions, HTTP/1.1 framing, and OS scheduling produce varying cause classes. Test against application failure categories and resource convergence.

### 15.6. Reading Body Every 200ms for Tens of Seconds

If Netty `responseTimeout=500ms` while the server sends a few bytes every 200ms, the response idle timer resets continuously. This is the crucial **slow trickle test**: even though inactivity protection works as designed, the **overall deadline** must still end the request per SLA. Pick a body long enough not to finish before deadline and verify:

~~~text
response headers arrival
first byte arrival
bytes received before cancellation
overall elapsed
timeout classification
pool in-flight cleanup after cancellation
~~~

A test waiting two seconds expecting `SocketTimeoutException` while the body makes steady progress is **testing the wrong timer**.

### 15.7. Do Not Confuse Mock Server Timeouts With Client Timeouts

MockWebServer shutdown, test runner timeouts, or JUnit timeout guards can also abort tests. When a test fails, read the stack/cause stage before claiming the HTTP client `responseTimeout` fired. Order test clocks/budgets cleanly:

~~~text
client timeout << server deliberate response delay << JUnit safety timeout
~~~

while avoiding tight wall-clock equality checks. For tests proving commit-vs-cancel ordering, prefer latches as in section 14.

## 16. Typical Incidents and Proper Handling

### 16.1. Gateway Times Out While Spring MVC Worker Keeps Calling REST

~~~text
Ingress gateway timeout = 2 s
Spring MVC RestClient read timeout = 10 s
Upstream response time = 5 s
~~~

Clients receive 504 at second two, yet application threads keep waiting on RestClient until second five. If each request holds a platform worker, rising traffic saturates the worker pool even though the gateway already answered errors. Switching to virtual threads lowers platform thread occupancy yet **does not** fix cancellation or operation budgets; thousands of virtual threads can still pin HTTP connections and memory.

**Resolution:** Enforce an overall logical deadline of at most two seconds (or aligned to SLA), set outbound timeouts lower than the gateway deadline (leaving margin to reply), propagate cancellation to HTTP exchanges where supported, and enforce bounded admission. For side-effecting POSTs, persist `UNKNOWN` state and reconcile.

### 16.2. WebClient Reports TimeoutException While Netty Pending Pool Stays High

~~~text
WebClient .timeout(2s) at application.
Reactor Netty pool maxConnections=20, pending=200.
500 logical requests arrive together.
~~~

Some subscriptions spend two seconds **before ever leasing an HTTP connection**. This is not slow provider responses; upstream may never have seen those requests. Post-timeout, verify whether the pending queue drains upon cancellation. If not, suspect connector/lifecycle bugs or broken instrumentation.

**Resolution:** Cap admission/`flatMap` concurrency near capacity, measure `pendingAcquireTime`, set aligned pool acquisition timeouts and overall deadlines, and reject early when queues overload. Never raise `responseTimeout` to fix a pool acquire queue.

### 16.3. Slow Trickle Download Never Triggers Read Timeout

~~~text
responseTimeout = 1 s idle
server sends 256 bytes every 800 ms
total response size = 2 MiB
~~~

The server delivers steady network reads so idle timeouts stay silent, yet total download stretches very long. Using `BodyHandlers.ofInputStream()` reading until EOF without an end-to-end watchdog pins a worker and connection lease long after the user left.

**Resolution:** Enforce an absolute full-body deadline, max response size, streaming consumer backpressure, bounded buffers, and cancellation. For deliberately long-lived streams (SSE), apply dedicated lifetime/idle/heartbeat policies instead of a JSON document deadline.

### 16.4. Real HTTP 504 Logged as Local Java Timeout

A proxy returns:

~~~http
HTTP/1.1 504 Gateway Timeout
Content-Type: application/problem+json

{"status":504,"title":"Origin did not respond in time"}
~~~

If the app catches everything and logs `SOCKET_TIMEOUT`, operators investigate the wrong problem. Here both JDK HttpClient and WebClient have **actual HTTP status=504**; the proxy actively sent a response. Upstream origin may be slow, yet the client did not expire its own timeout before the proxy.

**Resolution:** Separate `received_http_error` from `local_client_timeout` in metrics; retain status 504, sanitized gateway identifiers, and trace context. Retry per idempotency and budget without assuming POSTs are safe.

### 16.5. Canceling a Dependent Future While Leaving the Original Exchange Running

~~~java
CompletableFuture<HttpResponse<String>> raw =
        http.sendAsync(request,
                HttpResponse.BodyHandlers.ofString());

CompletableFuture<String> transformed =
        raw.thenApply(HttpResponse::body);

// If caller holds only transformed without managing raw,
// cancellation propagation to the underlying stage must be verified.
transformed.cancel(true);
~~~

Never assume canceling a dependent `CompletableFuture` **automatically propagates** cancellation back to the root future and socket. A `CompletionStage` graph can complete downstream exceptionally while the underlying raw HTTP request continues. Design explicit **ownership**: retain the original HTTP exchange handle and propagate `cancel` when the caller aborts. Verify via server latches/correlation, not `transformed.isCancelled()`.

### 16.6. Reactive Chain Spawns Blocking Work Outside Cancellation Scope

~~~java
return httpMono.flatMap(response ->
        Mono.fromCallable(() -> blockingRepository.save(response))
                .subscribeOn(Schedulers.boundedElastic()));
~~~

This isolates blocking repositories from the event loop, yet canceling the publisher does not roll back database transactions. Once `save` starts writing, it can still commit. Operations with side effects need operation IDs and reconciliation/compensation policies even when the preceding HTTP call is reactive.

### 16.7. HTTP/2 Stream Reset While the Connection Stays Healthy

One HTTP/2 request cancels and resets its stream; other streams on the same TCP connection complete normally. An operator watching **unchanging TCP connection count** mistakes that for missing cancellation. This is normal HTTP/2 multiplexing behavior.

**Resolution:** Observe stream lifecycle/resets/errors and active streams alongside connection counts. Never force HTTP/2 cancellations to close the entire TCP connection; that hurts performance and disrupts sibling requests.

### 16.8. Read Timeout After 201 Header Before Confirmation Body

An API returns `HTTP 201 Created` with a body carrying the transaction ID, then the connection resets right after headers. The client saw 201, yet lacks the provider reference required by the use case. It can neither declare full contract success nor assume no side effect happened.

**Resolution:** Record **`actualHttpStatus=201, bodyCompleted=false`**, query using the idempotency key/merchant reference, and keep status `UNKNOWN` until confirmed. Never drop the status and never auto-send a fresh POST.

### 16.9. Raising Read Timeout Converts Timeouts Into Memory Exhaustion

A slow-body upstream sees 20,000 concurrent requests. Raising read timeout from 2s to 30s keeps requests alive longer, holding body buffers, connection leases, and virtual threads/subscriptions. Goodput may not improve while heap/GC and p99 worsen.

**Resolution:** Measure sustainable capacity, bound in-flight work, response sizes, overall deadlines, and upstream rates. Never raise timeouts without calculating **concurrency × duration × memory per operation**.

### 16.10. Error Path Fails to Close Response Stream

~~~java
HttpResponse<InputStream> response =
        http.send(request, BodyHandlers.ofInputStream());
if (response.statusCode() >= 400) {
    throw new RuntimeException("upstream failed");
}
~~~

Throwing before closing the body leaks streams/connection leases, starving pools under error loads. Every response path — 200, 404, 503, decode failures, and cancellations — must enforce clear resource lifecycles via try-with-resources or framework `releaseBody`/consumers.

## 17. System Design to Prevent “Phantom Requests” and Duplicate Retries

### 17.1. Assign One Owner per Logical Operation

Every outbound operation should track:

~~~text
owner = inbound request / job ID / durable workflow ID
deadline = absolute or remaining budget
cancelHandle = Future / Subscription / task scope
idempotencyKey = stable logical operation ID if side-effecting
attemptCounter = bounded
state = IN_PROGRESS / SUCCEEDED / FAILED / UNKNOWN
cleanup = close stream, release permit, cancel scheduled retries
~~~

If the owner disappears, enforce a clear decision: cancel transient GETs, or hand off to a controlled durable async job. Never silently convert timed-out synchronous requests into detached fire-and-forget work.

### 17.2. Structured Concurrency and Lifecycle Ownership

Modern Java features **structured concurrency APIs evolving across JEPs/previews by JDK version**; never assume they are final and identical across JDK 21–26. Whether using plain `ExecutorService`, structured task scopes, or Reactor `Mono`, the rules remain:

- Parent operation tracks child tasks/subscriptions.
- Parent deadline can request child cancellation.
- Never spawn untracked “orphan” children.
- Parent returns only after required children finish or failures are classified.
- Cancellations/exceptions never skip resource cleanup.

For side-effecting jobs meant to outlive caller disconnects, transfer ownership to a **durable workflow/queue** with an operation ID rather than tying lifecycle to the initial HTTP request.

### 17.3. Cancelable Request Handles Are Insufficient

Suppose you have:

~~~java
interface CancelableCall<T> {
    java.util.concurrent.CompletionStage<T> completion();
    void cancel();
}
~~~

This propagates application cancellation yet **does not tell whether the server transaction rolled back**. Separate:

~~~java
enum TransportLifecycle {
    NOT_STARTED, SENT, RESPONSE_STARTED,
    COMPLETED, CANCEL_REQUESTED, ABORTED
}

enum BusinessOutcome {
    CONFIRMED_SUCCESS, CONFIRMED_FAILURE,
    UNKNOWN_PENDING_RECONCILIATION
}
~~~

Transport `CANCEL_REQUESTED` can coexist with business `CONFIRMED_SUCCESS`. Never collapse both enums into a single “CANCELLED” state and mislead users.

### 17.4. Persist Reconciliation Records Before Abandoning Requests

For a sent side-effecting POST:

~~~text
operationId: order-789
provider: payment
idempotencyKey: order-789
sentAt: ...
lastAttempt: 1
transportOutcome: TIMEOUT_AFTER_SEND
businessOutcome: UNKNOWN_PENDING_RECONCILIATION
nextCheckAt: ...
~~~

Storage must follow security/PII retention rules; never store raw card data, access tokens, or full request payloads. Reconciliation workers query the provider via safe references and transition to terminal states only upon contract-backed proof. If the provider still has not settled status, bound recheck attempts and alert manual intervention.

### 17.5. Cancellation and Rate Limits Across Multiple Replicas

An instance canceling a local task does not refund upstream quota already consumed by the HTTP request. If 20 instances each retry 429/503 together, aggregate attempts worsen the outage. Use shared quota coordinators or fair rate limiters per API key/tenant, jitter, and per-upstream retry budgets. Never rely solely on per-instance virtual thread or Reactor `flatMap` caps.

### 17.6. Deadline Expiry vs Server-Side Operation Expiry

An HTTP call has a 5s deadline while the server enqueues a 10-minute background job. When 5s elapses client-side, the **HTTP wait** ends while the **business job** lives on independently. Contracts unable to finish synchronously should return `202 Accepted` + job ID with explicit status/cancel APIs — never fake 200/201 upon mere enqueueing unless explicitly defined by contract.

### 17.7. When Is Automatic Retry Safe?

| Condition | Enables safe retry? | Notes |
| --- | --- | --- |
| Read-only, replay-safe GET | Usually yes | Still requires budget/rate limits. |
| Connection failed pre-send | Possibly | Requires stage evidence and body replayability. |
| POST with provider-guaranteed idempotency key | Conditionally | Same key, same logical operation, bounded attempts. |
| POST timed out after send, no status query | Insufficient evidence | Reconcile/manual review. |
| HTTP 429 Retry-After | Delay hint only | Never grants permission to replay side effects. |
| HTTP 503 | Usually transient but uncertain | Classify by operation/provider contract. |
| Caller canceled | No | Never issue new attempts post-cancel. |
| Malformed 200 JSON | Not by default | Likely deterministic contract defect. |

### 17.8. Eliminating “Phantom Requests” at Two Layers

**Transport-layer hygiene:** cancellation propagation, deadlines, bounded queues, pool releases, no detached subscriptions, per-attempt tracing. **Business-layer hygiene:** idempotency keys, durable operation state, reconciliation, provider status queries, and compensation. Both are required; neither replaces the other.

## 18. Exception Classification and Failure Handling Contracts

### 18.1. Never Map Every Exception to SocketTimeoutException

A clean integration failure record captures:

~~~text
upstream / operation
logicalOperationId
attemptId
actualHttpStatus (nullable)
timeoutStage (nullable)
transportFailureKind (nullable)
bodyComplete (true/false/unknown)
cancelRequested (true/false)
cancelSource (nullable)
retryDisposition
businessOutcomeConfidence
cause (internal only)
~~~

For example, **HTTP 504** has a status without necessarily a local `timeoutStage`. A **pool acquire timeout** has no status and is not a read timeout. `Mono.timeout` emits `TimeoutException` yet the underlying client may already have received status 200; if instrumentation captured that status, preserve it for diagnostics.

### 18.2. Illustrative Error Taxonomy

~~~java
public enum OutboundFailureKind {
    ADMISSION_TIMEOUT,
    POOL_ACQUIRE_TIMEOUT,
    DNS_FAILURE,
    CONNECT_TIMEOUT,
    TLS_FAILURE,
    REQUEST_WRITE_TIMEOUT,
    RESPONSE_HEADERS_TIMEOUT,
    RESPONSE_READ_IDLE_TIMEOUT,
    RESPONSE_BODY_FAILED,
    OVERALL_DEADLINE_EXCEEDED,
    HTTP_ERROR,
    DECODE_ERROR,
    CALLER_CANCELLED,
    UNKNOWN_TRANSPORT_FAILURE
}

public enum BusinessCertainty {
    NOT_SENT,
    CONFIRMED_SUCCESS,
    CONFIRMED_FAILURE,
    UNKNOWN_AFTER_SEND
}
~~~

This is a reference taxonomy, not built-in Java/Spring enums. You cannot always guarantee `NOT_SENT` from a generic `IOException`; bytes may have left the client before failure surfaced. Without clear proof, choose `UNKNOWN_AFTER_SEND` for side-effecting operations.

### 18.3. Separating Status Facts from Failure Kinds

~~~java
public record OutboundFailure(
        String upstream,
        String operation,
        Integer httpStatus,
        OutboundFailureKind kind,
        BusinessCertainty businessCertainty,
        boolean cancellationRequested,
        String safeMessage) {

    public OutboundFailure {
        if (upstream == null || operation == null
                || kind == null || businessCertainty == null
                || safeMessage == null) {
            throw new IllegalArgumentException(
                    "Failure details are required");
        }
        if (httpStatus != null
                && (httpStatus < 100 || httpStatus > 599)) {
            throw new IllegalArgumentException(
                    "Invalid actual HTTP status");
        }
    }
}
~~~

**`httpStatus=null`** means no HTTP response arrived or no reliable status exists. If 201 arrived and the body reset, keep **201** and `failureKind=RESPONSE_BODY_FAILED`; `businessCertainty` may be `UNKNOWN_AFTER_SEND` since data needed for verification is missing. `cancellationRequested=true` does not make `businessCertainty` equal `CONFIRMED_FAILURE`.

### 18.4. Distinguishing Inherited JDK Timeout Exceptions

~~~java
import java.net.http.HttpConnectTimeoutException;
import java.net.http.HttpTimeoutException;

try {
    return http.send(request,
            HttpResponse.BodyHandlers.ofString());
} catch (HttpConnectTimeoutException ex) {
    // New connect attempt expired.
    throw classifyConnectTimeout(ex);
} catch (HttpTimeoutException ex) {
    // HTTP request timeout; inspect stage/timing.
    throw classifyRequestTimeout(ex);
}
~~~

`HttpConnectTimeoutException` extends `HttpTimeoutException`; catch the subtype **before** the parent type. The `classify*` helpers are application-defined. Never collapse `Connection refused`, `UnknownHostException`, `SSLHandshakeException`, and HTTP 504 into `HttpTimeoutException` just to shrink catch blocks.

### 18.5. CancellationException Differs from TimeoutException

~~~java
try {
    return future.get(remainingNanos, TimeUnit.NANOSECONDS);
} catch (java.util.concurrent.TimeoutException ex) {
    future.cancel(true);
    throw classifyDeadlineExceeded(ex);
} catch (java.util.concurrent.CancellationException ex) {
    throw classifyCallerOrAppCancelled(ex);
}
~~~

A `Future` can be canceled **by the caller**, **by service shutdown**, or by a timeout controller. `isCancelled` and `CancellationException` do not reveal the source; capture cancel source at the execution boundary instead of guessing from exception class alone.

### 18.6. WebClient and Reactor Netty Exception Wrapping

WebClient emits `WebClientRequestException` for network-level issues and `WebClientResponseException` when `retrieve()` sees error statuses, while timeout/cancellation/codec failures carry operator/connector-specific types. An `onErrorMap` or classifier should:

1. Check application-layer errors first.
2. Preserve status if caused by an HTTP response.
3. Walk a bounded root-cause chain for DNS/TLS/connect/pool/read stage clues.
4. Never swallow cancellations into business success.
5. Keep diagnostic causes internal without exposing raw payloads.

If a timeout fires inside a per-attempt operator, determine whether it occurred **before or after** HTTP headers. Type matching divorced from stage telemetry can misclassify. Test against the exact production connector version.

### 18.7. Avoid Catch-All Retries

~~~java
// Anti-pattern: every error assumed transient.
catch (Exception ex) {
    return retrySamePostCommand();
}
~~~

The error might be invalid credentials, 409 conflict, 422 payment declined, JSON contract break, caller cancellation, or a committed payment whose response was lost. Retry decisions must evaluate **method, idempotency, failure kind, provider code, deadline, and attempt budget**.

### 18.8. Public HTTP Responses Should Not Blindly Mirror Upstream Timeouts

When exposing a public API, you may map local dependency timeouts to public HTTP 503/504 or async 202 per contract. Still, a public 504 does not mean upstream returned 504. Internal structured logs/traces should keep both fields distinct:

~~~text
publicHttpStatus = 504
upstreamActualHttpStatus = null
upstreamFailureKind = OVERALL_DEADLINE_EXCEEDED
~~~

Public responses must never expose private DNS hostnames, network routes, auth tokens, provider stack traces, or raw response bodies.

## 19. Anti-Patterns: Timeout Reported Properly While the Request Escapes Control

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| **One generic timeout assumed to cover all stages.** | Admission/pool/body can exceed SLA. | Stage-specific guards + overall deadline from logical start. |
| **Read idle timeout treated as total download cap.** | Slow trickle pins requests long. | Full-body deadline/max size. |
| **Measuring response time only to headers.** | Fast 200 yet JSON arrives very late. | Record both TTFB and full-body completion. |
| **JDK `ofInputStream`: treating `send` return as body complete.** | `body.read` can hang indefinitely. | Body-read watchdog, close stream. |
| **Using `CompletableFuture.get(timeout)` then dropping Future.** | Underlying exchange keeps running. | Retain original exchange future and request best-effort cancel. |
| **`orTimeout` exceptional completion = network abort.** | Detached HTTP exchange goes untracked. | Instrument cancellation paths and transport behavior. |
| **`Future.cancel(true)` = server rollback.** | Duplicate side effects or wrong state reports. | Reconciliation/idempotency and provider status. |
| **Client disconnect = server task canceled.** | Detached work continues. | Test propagation across ingress/framework/task/connector. |
| **`subscribe()` inside a WebClient adapter.** | Subscription escapes parent lifecycle. | Return publisher to owner or use durable jobs. |
| **Timeout operator inside `retryWhen` per attempt.** | Every retry gets fresh budget, breaching SLA. | Overall deadline wrapping retry chain. |
| **`retryWhen` ignoring cancel/deadline.** | Fresh attempts after caller timeout. | Bounded policy and cancellation-aware scheduling. |
| **`Retry-After` treated as permission to retry POST.** | Duplicate charges. | Idempotency contract and budget. |
| **HTTP 504 = Java `TimeoutException`.** | Loses actual HTTP status/gateway diagnostics. | Separate received status from local timeouts. |
| **HTTP 408 = client connect timeout.** | Broken incident classifier. | Separate HTTP status facts from timeout stages. |
| **Assigning `httpStatus=500` to DNS failures.** | Corrupts semantics and SLOs. | `Status=null`, `failureStage=DNS`. |
| **Netty `responseTimeout` treated as total deadline.** | Slow trickles never trigger idle timeout. | `Mono`/operation overall deadline. |
| **`Flux.timeout` assumed to cap stream at N seconds.** | Heartbeats/elements reset idle timer. | Explicit total stream lifetime policy. |
| **WebClient `.block()` on Netty event loop.** | Event-loop starvation and deadline cascades. | Reactive end-to-end or bounded offload. |
| **RestClient `readTimeout` assumed to bound pool acquire wait.** | Pool queue waits too long. | Separate acquire timeout and admission. |
| **Raising `readTimeout` during pool exhaustion.** | Holds leases longer, growing heap/queues. | Measure pool active/pending and response cleanup. |
| **Making `maxConnections` unlimited after timeouts.** | Provider overload, socket/memory surges. | Capacity planning, quotas, bounded limits. |
| **503 body unreleased.** | Pool/stream lease leak. | `try-with-resources`/`releaseBody`. |
| **Stopping HTTP body reads while leaving `InputStream` open.** | Connection never reclaimed. | Close stream and manage reuse policy. |
| **Canceling HTTP/2 stream assumed to close TCP connection.** | Misread telemetry/disrupted sibling streams. | Track reset streams separately. |
| **Server write failure = business transaction rolled back.** | Broken reconciliation. | Query DB/provider operation status. |
| **Post-POST timeout mapped to `PAYMENT_DECLINED`.** | Status may be `SUCCESS`/`UNKNOWN`. | `UNKNOWN` + reconcile. |
| **Generating a new idempotency key per retry.** | Deduplication fails. | Same key for same logical operation. |
| **Assuming POST retries are idempotent because of `Retry-After`.** | Duplicate side effects. | Provider contract must genuinely ensure replay safety. |
| **Counting canceled futures as canceled business operations.** | Skewed reports and hidden duplicate charges. | Separate transport and business state metrics. |
| **Failing to separate logical requests from HTTP attempts.** | Retry storms look like rising throughput. | Separate counters and per-attempt spans. |
| **Logging full requests/responses for debugging.** | Credential/payment/PII leaks. | Safe fields, redaction, controlled access. |
| **Using random trace IDs as metric labels.** | Cardinality explosion. | Low-cardinality labels; trace IDs in logs/traces. |
| **Testing socket cancel with uncoordinated sleep.** | Flaky CI races, fails to prove side-effect stage. | Latches and bounded waits. |
| **Unit-testing `Mono.timeout` and claiming socket close is tested.** | Leaves transport layer untested. | HTTP integration tests and connector telemetry. |
| **Testing HTTP 504 expecting `TimeoutException`.** | Wrong primary outcome. | Assert received HTTP response status. |
| **Not testing slow trickles.** | Idle-only policy breaches SLA. | Real socket throttling + absolute deadline. |
| **Not testing resource cleanup after errors.** | Pool exhausts under error loads. | Failure burst followed by healthy request recovery. |
| **Graceful shutdown only closes executor.** | `UNKNOWN` side effects abandoned. | Durable operation/reconciliation state. |
| **Leaving queues unbounded because virtual threads are cheap.** | Heap and in-flight requests explode. | Bounded admission and load shedding. |
| **Leaving `Flux` buffers unbounded assuming reactive backpressure.** | Buffers still grow with slow consumers. | Bounded demand/buffers and streaming design. |
| **Assuming `Thread.interrupt` always aborts blocking I/O.** | Tasks/transactions keep running. | Library-specific cancellation tests. |
| **Using external cancel APIs to compensate for missing idempotency.** | Cancel arrives too late post-commit. | Cancel is cooperative only; still reconcile. |

### 19.1. Twelve Questions Every Incident Should Answer

1. **Who set the timeout**: gateway, application, transport, retry controller, or server?
2. Did the timer start at **logical start**, subscription, or network read?
3. Is there an **actual HTTP response/status**?
4. Were **headers** received, **how many body bytes**, and did the body finish?
5. Was there waiting in **admission**, **connection pool**, or **TLS handshake**?
6. At **which layer** was cancellation requested?
7. Does telemetry confirm the stream/socket closed/reset?
8. Did any **detached task, `subscribe()`, or retry** continue after cancel?
9. Did the provider **commit side effects**, and is a status query available?
10. Did retries reuse the **same idempotency key** while deadline remained?
11. Did pools/threads/virtual threads/event loops **return to baseline**?
12. Do logs/metrics accurately preserve stage, status, attempt ID, and trace correlation?

### 19.2. Verifying Causes with Small Controlled Experiments

If you suspect timeouts do not truly cancel requests, never investigate by spamming a production provider. Stand up a **loopback HTTP test server** with latches:

~~~text
server receives POST
server records synthetic side effect
server waits without sending response
client cancels/times out
server released
test confirms synthetic side effect == 1
~~~

Combined with unit tests for cancellation signals and integration tests checking post-cancel recovery, this pinpoints **where propagation breaks** without risking real transactions.

### 19.3. A Fix Can Introduce New Risks

| Change | New risk | Safe conditions |
| --- | --- | --- |
| Lower overall deadline. | Increases `UNKNOWN` outcomes for POSTs. | Reconciliation/idempotency first. |
| Raise read idle timeout. | Extends leases/heap, worsens p99. | Body-size/absolute deadlines and capacity sizing. |
| Grow HTTP pool connections. | Overloads provider/burns quota. | Upstream capacity and rate coordination. |
| Enable extra retries. | Retry storms, duplicate side effects. | Operation-specific retry budgets/idempotency. |
| Cancel Futures earlier. | May discard already-committed successes. | `UNKNOWN` business state handling. |
| Move blocking to virtual threads. | Unbounded in-flight/memory surges. | Bounded admission/cancellation tests. |
| Switch RestClient to WebClient. | Event-loop blocking, detached subscriptions. | Reactive ownership/cleanup and connector parity tests. |
| Tear down all HTTP/2 connections on stream cancel. | Disrupts unrelated requests. | Proper stream-level lifecycle handling. |

**Operational lesson:** Timeouts are usually symptoms of slow/overloaded systems or misaligned budgets, not a magic “delete request from existence” button. Fixing them properly requires controlling resource state and business state simultaneously.

## 20. Implementation Checklist, Exercises, and Self-Check Questions

### 20.1. Timeout and Deadline Checklist

1. **Measure SLA from logical arrival**, not just HTTP send/subscribe.
2. **Separate admission, pool acquisition, DNS, connect, TLS, request write, response headers, body read, and overall timeout**.
3. **Never treat read idle timeout as a total download cap**.
4. **Enforce an absolute deadline for full JSON/HTTP operations**, including slow trickles.
5. **Never reset the full deadline on retries**; pass remaining budget.
6. **Size per-attempt timeouts against remaining budget and provider latency**, never exceeding overall SLA.
7. **Set connect/pool acquisition limits** matching connection reuse and HTTP version.
8. **Configure RestClient request factories explicitly**, knowing connect/read/pool timeout semantics.
9. **Remember JDK `BodyHandlers.ofInputStream`** consumes the body after `send` returns.
10. **Remember Reactor Netty `responseTimeout`** guards network-read gaps, not total duration.
11. **Remember Reactor `Mono.timeout` and `Flux.timeout`** monitor publisher signals with operator-specific scopes.
12. **Record actual HTTP status when present**, never fabricating 504 from local exceptions.
13. **Separate HTTP 408/504** from client-side connect/read/overall timeouts.
14. **Body/JSON validation** must finish before declaring operation success.
15. **Separate queue/pool starvation timeouts from slow provider responses** using metrics.

### 20.2. Cancellation and Resource Lifecycle Checklist

16. **Bind every outbound call to one parent owner**: inbound request or durable job.
17. **Never spawn detached `subscribe()`/`runAsync` tasks** without lifecycle/cancel handles.
18. **On caller cancel**, request cancellation of tasks/subscriptions and original HTTP exchanges where supported.
19. **Never use `Future.isCancelled` as proof of server rollback**.
20. **Never assume `Thread.interrupt` cancels all blocking I/O or DB transactions**.
21. **Close JDK `InputStream`** even on HTTP error statuses, parser errors, or caller cancellations.
22. **Release WebClient bodies / `DataBuffer`s via proper APIs** on success/error/cancel.
23. **Test HTTP/2 stream resets separately from TCP connection closure**.
24. **Bound concurrent requests and queue lengths**, including virtual threads/reactive flows.
25. **Track in-flight operations, HTTP pool active/pending, and canceled subscriptions**.
26. **Graceful shutdown** must handle durable `UNKNOWN` operations and clean up clients/executors.
27. **Never retry after cancellation** or after remaining deadline expires.
28. **Record cancellation source and stage**, not merely a boolean canceled flag.

### 20.3. Side-Effect Safety and Operations Checklist

29. **Separate transport lifecycle from business outcome** in your state model.
30. **Side-effecting POST/PATCH calls after timeout can be `UNKNOWN`**; never blindly mark `CONFIRMED_FAILURE`.
31. **Use stable idempotency keys** for retries when supported by the provider.
32. **Provide status query/reconciliation**, plus manual review when undetermined.
33. **Never send a new POST with a new key** merely because the prior POST's response was lost.
34. **Check `Retry-After` and total retry budgets** for replay-safe operations.
35. **Prevent retry amplification** via bounded attempts, jitter, and shared quotas.
36. **Trace per logical operation and per network attempt** without blindly reusing request IDs.
37. **Measure header latency and full-body completion separately**.
38. **Record timeout metrics by stage and cancels by source** with low-cardinality labels.
39. **Redact Authorization, cookies, PII, raw error bodies, and idempotency keys as required**.
40. **Maintain runbooks for duplicate side effects, pool exhaustion, slow trickles, and detached requests**.
41. **Implement load shedding/circuit breakers/bulkheads** during upstream overload; never raise timeouts infinitely.
42. **Enforce identical policies in tests and production adapters**, or document exact differences.

### 20.4. Exercise A — Same Response, Two Different Timers

Use an HTTP test server returning headers right away, then sending one byte every 200 ms for five seconds. Configure:

~~~text
response idle timeout = 500 ms
overall operation deadline = 1 s
~~~

Expect the idle timeout **not to trigger** since reads progress under 500 ms, while the overall deadline terminates the operation. Measure response status, bytes received, elapsed time, cancellation signal, and resource release. Then change the fixture to pause the body for 1.5s to observe read idle timeout.

### 20.5. Exercise B — JDK ofInputStream After Headers

Create a server returning 200 headers immediately while delaying the body by two seconds. Call:

~~~java
HttpResponse<InputStream> response = http.send(
        request, HttpResponse.BodyHandlers.ofInputStream());
~~~

Measure time until `send` returns vs time until `body.readAllBytes` finishes. Verify body-read watchdog/overall deadlines. Intentionally throw a parser exception mid-read and confirm the `InputStream` closes.

### 20.6. Exercise C — Future Cancellation and Side Effects

Use the JDK `HttpServer` test from section 14:

1. Server receives POST and increments the side-effect counter.
2. Client observes the `serverCommitted` latch.
3. Client calls `cancel(true)` before receiving the response.
4. Assert future is canceled; side-effect counter remains 1.
5. Repeat the attempt with the **same idempotency key** against a deduplicating server.
6. Assert mutations remain 1.

Report two distinct findings: **transport cancellation status** and **business outcome**. Never use real data in tests.

### 20.7. Exercise D — RestClient and WebClient on the Same Timeout Stage

Use a `MockWebServer` delaying response headers:

- RestClient with request factory/`readTimeout`, verifying exception and stage.
- WebClient with Reactor Netty `responseTimeout`, verifying network inactivity.
- WebClient `bodyToMono` with `Mono.timeout`, verifying publisher deadline/cancel signal.
- Complete HTTP 504, verifying it is a **status**, not a local timeout.

Do not force all three exceptions into the same Java subclass. Map outcomes into an application taxonomy preserving intended semantics alongside exact source/timing stage.

### 20.8. Exercise E — Simulating a Gateway Timeout Incident

Simulate:

~~~text
Gateway deadline = 2s
App outbound read timeout = 10s
Provider completes after 4s
~~~

Observe: ingress response expired, whether app worker kept running, whether HTTP request canceled, provider side effects, and business state. Fix via overall deadline propagation, cancellation ownership, and reconciliation. Verify queues/active pool return to baseline afterward.

### 20.9. Exercise F — Runbook After a Retry Storm

Controlled server returns 503 for a fraction of attempts. Compare two policies:

1. Infinite/un-jittered retries to observe the anti-pattern in a sandbox.
2. Max two retry attempts with budget, jitter, and idempotency.

Measure logical operations/s, actual HTTP attempts/s, timeout ratio, pool pending, and p99. For side-effecting POSTs, never run blind retries against a real provider; use synthetic tests and reconciliation simulations.

### 20.10. Self-Check Questions

1. How do **read idle timeout** and **overall deadline** differ?
2. Why can a stream sending 1 byte every 400 ms breach a 5s SLA despite a 500 ms read timeout?
3. Does connect timeout protect pool acquisition waits or body reads?
4. How does JDK `BodyHandlers.ofInputStream` change the completion boundary of `send`?
5. When does `CompletableFuture.get(timeout)` merely make the caller stop waiting?
6. Why does `Future.cancel(true)` not prove the server stopped?
7. When can `orTimeout` leave the underlying exchange unconfirmed as canceled?
8. How do HTTP 408 and 504 differ from local timeout exceptions?
9. What state should be recorded when HTTP 201 headers arrive yet the body truncates?
10. Why does RestClient `readTimeout` depend on `ClientHttpRequestFactory`?
11. Where does Reactor Netty's pending acquire timeout apply?
12. Is Reactor Netty `responseTimeout` a cap on total download time?
13. How do `Mono.timeout` and `Flux.timeout` differ in the signals they wait for?
14. Why does placing `Mono.timeout` after `bodyToMono` differ from placing a timeout on a headers-only publisher?
15. What signals can `doFinally` observe before vs after a `timeout` operator?
16. Does a caller disconnecting automatically cancel a manual `subscribe()`?
17. When might a server discover a closed socket only after committing to the DB?
18. Does HTTP/2 `RST_STREAM` roll back side effects? Must it close the TCP connection?
19. When a POST payment times out after send, why is the outcome not certainly `FAILED`?
20. How must an idempotency key stay stable across attempts?
21. How does reconciliation differ from HTTP retry?
22. Why can a timeout operator inside `retryWhen` exceed the overall SLA?
23. Why record cancellation source alongside boolean canceled?
24. What distinguishes pool starvation from provider response-header delays?
25. Why can an unreleased 503 response body cause subsequent read/connection timeouts?
26. What does the latch test in section 14 prove, and what does it **not prove**?
27. Can virtual time simulate real TCP socket cancellation?
28. Can closed TCP connection counts measure canceled HTTP/2 operations?
29. How do logical-operation vs network-attempt metrics expose retry storms?
30. Seeing a 2s gateway timeout alongside a 5s provider response, which three points do you investigate first?

**Conclusion:** **Timeouts do not mean requests were actually canceled.** Read timeouts typically guard read inactivity, response-header timeouts guard waiting for initial response headers, and **overall deadlines** bound all work from logical start across queues, pools, network, body, decoding, and retries. A **canceled Future** or **Reactor CANCEL signal** proves only that cancellation was requested at one layer; the connection/HTTP2 stream might remain open, and the provider may already have committed side effects. Reliable HTTP client operations demand **stage-aware timeouts, bounded admission, cancellation propagation, response resource cleanup, per-attempt observability, idempotency, and reconciliation**. Testing on real sockets where the server holds responses post-commit drives home the crucial boundary: **client stopped waiting ≠ server did not process**.

### References

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — status 408/504, HTTP methods, retries, and response semantics.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112) — message framing, connection handling, and incomplete bodies.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113) — stream resets, flow control, and multiplexing.
- [Java SE 21 — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html) — client connect timeout, `send`/`sendAsync`, async cancellation.
- [Java SE 21 — HttpRequest](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.html) — request timeout and request builders.
- [Java SE 21 — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html) — `ofInputStream`, `ofString`, and `ofByteArray`.
- [Java SE 21 — CompletableFuture](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/CompletableFuture.html) — completion, cancel, `orTimeout`.
- [Java SE 21 — HttpTimeoutException](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpTimeoutException.html) — HTTP request timeout exception.
- [Java SE 21 — HttpConnectTimeoutException](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpConnectTimeoutException.html) — connect timeout subtype.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — RestClient `retrieve`/`exchange` and request factories.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html) — `exchangeToMono`, body decoding, and reactive HTTP cancellation lifecycles.
- [Reactor Netty — HTTP Client](https://projectreactor.io/docs/netty/release/reference/http-client.html) — `responseTimeout`, connection provider, SSL/TCP settings, and HTTP/2.
- [Project Reactor — Reference Guide](https://projectreactor.io/docs/core/release/reference/) — timeouts, cancellation, error handling, and schedulers.
- [Reactive Streams Specification](https://www.reactive-streams.org/) — subscribe/request/cancel signals and backpressure.
- [Java SE 21 — Java Flight Recorder](https://docs.oracle.com/en/java/javase/21/jfapi/java-flight-recorder-api.html) — tracing JVM execution/locks/calls.
- [OpenTelemetry — Traces](https://opentelemetry.io/docs/concepts/signals/traces/) — parent/child spans, events, and context propagation.
- [Micrometer — Reference](https://docs.micrometer.io/micrometer/reference/) — low-cardinality metrics and observation.
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — secret redaction, log integrity, and access control.
- [OWASP — Error Handling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Error_Handling_Cheat_Sheet.html) — avoiding exposing sensitive exception/body details.
- [OkHttp — MockWebServer](https://square.github.io/okhttp/features/mockwebserver/) — scripted HTTP response timing and socket-fault tests.
- [AWS Builders Library — Timeouts, retries and backoff with jitter](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/) — timeout budgeting, retries, and load amplification.
