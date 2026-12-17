# Testing Cancellation, Body Release, and Connection Pool Exhaustion

An HTTP client can receive `200 OK` and still render the system unable to serve the next request. If the response body is not read or closed properly, the connection/stream may continue to be held; subsequent requests wait to acquire a connection, the pending queue grows long, and then they time out. With a reactive client, forgetting to release a pooled `DataBuffer` can also cause native memory to grow even while the heap still looks fine. Therefore, HTTP client testing needs to verify **response and resource lifecycle**, not just assert status codes.

This lesson belongs to the **Client Testing** chapter of module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** — designing reliable HTTP clients from URIs, headers, methods, and responses to authentication, timeouts, retries, connection management, error handling, observability, and abnormal network testing. The focus is **testing cancellation, body release, and connection pool exhaustion** on JDK HttpClient, Apache HttpClient 5, Spring RestClient/WebClient, and common transports.

> **Principle:** Every response body has a lifecycle and an owner. The success path must consume/close the body according to contract; error, timeout, and cancellation paths must also close/cancel properly. A good test proves **pool leases/pending waiters/buffers are released after both success and failure**, and proves a second request can continue running after the first request is cancelled.

Examples use Java 17+/21, JUnit 5, OkHttp MockWebServer 4.x, Apache HttpClient 5, and Reactor Netty. Configuration code may differ slightly by minor version; snippets are explicitly noted when they are skeletons/pseudocode. Running real load in production is not necessary to prove lifecycle behavior.

## 1. Why can HTTP 200 still exhaust a connection pool?

Suppose the pool to Inventory allows only one connection per route:

1. Request A receives `200` response headers.
2. Body A remains open; the client neither consumes nor closes it.
3. The connection stays leased to A (or an HTTP/2 stream continues occupying a stream slot).
4. Request B needs a connection, but no slot is available.
5. B waits in the pending queue.
6. A pending acquire timeout occurs; throughput drops even though Inventory is still healthy.

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant P as Connection pool (max=1)
    participant S as Inventory
    participant B as Request B
    A->>P: acquire connection
    P->>S: GET /slow-body
    S-->>A: 200 headers + body stream
    Note over A,P: A holds lease, body not consumed/closed
    B->>P: acquire connection
    Note over P,B: pending acquire, no slots left
    P-->>B: acquire timeout
    A->>P: close/cancel response body
    Note over P: release lease / stream capacity
~~~

### 1.1. Resources that can be held

| Resource | When it is held | Symptoms |
| --- | --- | --- |
| Connection lease (HTTP/1.1) | Response body incomplete or response not closed | Pool leased rises, pending rises |
| HTTP/2 stream slot | Stream not ended/cancelled | Concurrent streams rise, requests wait |
| Pooled DataBuffer | Buffer not released after read/error/cancel | Native memory/leak detector reports |
| InputStream/file descriptor | Stream not closed | Open files/sockets rise |
| Pending acquire waiter | Request waiting on pool | Pending count/queue latency rises |
| Worker thread | Blocking read without timeout/cancel | Thread dump shows many blocked threads |
| Retry task | Unbounded backoff/scheduler | Queue and attempts grow |

Not every client has the exact same "connection pool". Some use an explicit connection manager; JDK HttpClient manages connections internally and does not provide a public API to configure/read pool capacity like Apache. HTTP/2 also multiplexes multiple streams over one connection, so **connection count and concurrent request capacity are not the same number**.

### 1.2. Connection reuse depends on body lifecycle

If the body is consumed completely and the response is closed per contract, the transport usually has an opportunity to reuse the connection. If the client stops mid-body and closes early, the transport may cancel the stream or discard the connection instead of reusing it. **Closing the body is always essential; connection reuse is a transport/protocol decision**—never assume early close will always keep the socket in the pool.

## 2. Distinguishing consume, close, cancel, and release

These terms are related but not synonymous:

| Action | Meaning | Example |
| --- | --- | --- |
| Consume | Read body until EOF or let body handler complete processing | Parse JSON, write file |
| Close | Close resource/response body handle | `InputStream.close()`, `Response.close()` |
| Cancel | Request stopping an in-flight operation | `CompletableFuture.cancel`, Reactor `Subscription.cancel` |
| Release | Return buffer/lease/resource to owner/allocator/pool per contract | `DataBufferUtils.release`, connection manager release |
| Drain/discard | Read/discard remaining body bytes | Consume unneeded entity |

### 2.1. Cancellation does not always mean the remote operation stops

Client cancellation can:

- Stop the client from continuing to read/write the body.
- Send a stream cancel/reset signal to the transport.
- Close the connection in certain scenarios.
- Stop waiting on a future/publisher on the caller side.

However, the server may have already received the request and be executing business logic. **Cancelling on the client does not roll back a database, does not reverse a committed payment, and does not guarantee the server stops processing**. Side effects require idempotency, a cancellation protocol, or separate compensation.

### 2.2. When to consume vs. when to close?

- Small body to parse: consume via decoder/body handler, close response per API.
- Large body to save: stream with quota, read/write, check EOF, close upon completion.
- Unneeded body: bounded drain/discard or close/cancel according to transport policy.
- Oversized body or malicious server: stop early and close/cancel; do not read gigabytes just to keep a connection reusable.
- Timeout/cancellation: ensure response/stream/buffers are released on every branch.

Do not use `EntityUtils.consume`/drain an unbounded body if an attacker could send infinite bytes. Sometimes closing and discarding the connection is safer than trying to consume everything.

## 3. Timeouts and limits to separate

~~~text
Application deadline
  + wait for connection-pool lease
  + DNS / TCP connect
  + TLS handshake
  + wait for response headers
  + read response body (idle/read timeout)
  + decode / write / business processing
~~~

| Timeout/budget | Protects | If missing |
| --- | --- | --- |
| Pool acquire timeout | Time waiting for connection/stream slot | Pending requests wait indefinitely |
| Connect timeout | DNS/TCP connect (scope depends on client) | Connect hangs |
| TLS handshake timeout | TLS establishment | Prolonged handshake |
| Response/header timeout | Waiting for response headers | Silent server |
| Read-idle timeout | Duration without receiving bytes | Slow-drip/slowloris |
| Overall deadline | Total operation duration | Individual phases sum up too long |
| Body size limit | Actual bytes received | Unbounded or oversized body |
| Pending queue limit | Requests waiting on pool | Unbounded queue memory/thread growth |

Some clients do not expose separate read-idle timeouts or pool acquire timeouts; you must understand the specific API/version and have an application deadline as a protective layer. Do not set everything to a single `timeout=5s` value and assume the entire lifecycle is bounded.

## 4. Invariants to prove with tests

A good test suite should prove:

1. Successful response: body is consumed/closed; lease returns to pool when transport can reuse.
2. Error status: error body is read boundedly or released; next request still runs.
3. Cancel before response headers: exchange is stopped best-effort and does not hold waiter/lease forever.
4. Cancel after response headers: body stream is closed/cancelled, buffers are released.
5. Read timeout/reset mid-body: does not leave resources in a leased state forever.
6. Small max pool: while holding response A, request B becomes pending; once A closes/cancels, B can proceed.
7. Repeated hundreds of times: leased/pending/native buffers do not grow monotonically.
8. Concurrency exceeding capacity: queue and acquire timeout behave per policy without exhausting threads/heap.
9. Client shutdown: in-flight requests are cancelled/closed per application lifecycle.
10. Business semantics: client cancellation is not misinterpreted as rolling back a remote operation.

## 5. JDK HttpClient: InputStream response must be closed

`BodyHandlers.ofInputStream()` returns the response after headers arrive; the body is read through the stream. The caller is responsible for closing the stream:

~~~java
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

HttpResponse<InputStream> response = client.send(
        HttpRequest.newBuilder(
                URI.create("https://inventory.example/large"))
                .timeout(Duration.ofSeconds(10))
                .GET()
                .build(),
        HttpResponse.BodyHandlers.ofInputStream());

if (response.statusCode() != 200) {
    try (InputStream ignored = response.body()) {
        // Boundedly consume error body or close immediately.
    }
    throw new IllegalStateException(
            "Unexpected status " + response.statusCode());
}

try (InputStream body = response.body()) {
    // Stream in chunks; do not retain response body out of scope.
    copyWithLimit(body, destination, 10L * 1024 * 1024);
}
~~~

`copyWithLimit` is an application helper that must count bytes before writing past the cap. The example illustrates **body lifecycle**, not a complete downloader. If a body is returned to a caller, the caller must own and close the stream; never let a response stream outlive the component that created the request.

### 5.1. Do not read body and forget to close

~~~java
// ANTI-PATTERN
HttpResponse<InputStream> response = client.send(
        request, HttpResponse.BodyHandlers.ofInputStream());
return response.body(); // caller lacks clear contract to close
~~~

If an API needs to return a stream to a caller, return an `AutoCloseable` abstraction with clear ownership and document that the caller must close it; better yet, have the download component consume into file/storage itself and return the completed result.

### 5.2. `ofString()` and `ofByteArray()` are unsuitable for unbounded bodies

These two handlers buffer the entire body in memory. They are useful for small payloads with caps/contracts, but not for large/untrusted responses. Use a stream handler and a hard byte limit; test both missing Content-Length headers and chunked bodies exceeding the limit.

### 5.3. `sendAsync()` and cancellation

~~~java
var future = client.sendAsync(
        request,
        HttpResponse.BodyHandlers.ofString());

// Inside timeout/cancellation handler:
boolean cancellationRequested = future.cancel(true);
~~~

`CompletableFuture.cancel(true)` requests cancelling the exchange if the transport can still cancel it. It **does not guarantee** the server stops processing, and if the body handler has already finished, the future is already complete; cancellation does not replace closing the response body. If using `ofInputStream` with async send, when the future has returned a response and the stream is still open, you must still close the stream.

### 5.4. JDK HttpClient has no public pool-size knob

JDK `HttpClient` manages connections internally; the public API does not provide max total/per-route connection settings or pool leased/pending metrics similar to Apache PoolingHttpClientConnectionManager. Therefore:

- Do not write tests assuming you can configure `maxConnections=1` on JDK HttpClient.
- Verify body close/cancel, server-observed disconnect where appropriate, and ability for subsequent requests to proceed.
- If a bulkhead is needed, place a semaphore/admission control at the application layer.
- Observe sockets/server/OS or use a client with connection manager metrics if pool-level diagnostics are needed.

## 6. Apache HttpClient 5 classic: response is a closeable resource

Apache HttpClient 5 classic uses `CloseableHttpResponse`; closing the response is a key part of returning the connection lease:

~~~java
import org.apache.hc.client5.http.classic.methods.HttpGet;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.CloseableHttpResponse;
import org.apache.hc.core5.http.io.entity.EntityUtils;

HttpGet request = new HttpGet(
        "https://inventory.example/api/stocks/SKU-42");

try (CloseableHttpResponse response =
             client.execute(request)) {
    int status = response.getCode();
    if (status == 200) {
        // Parse/consume entity within scope.
        String json = EntityUtils.toString(
                response.getEntity());
        return parseStock(json);
    }
    // Error body may contain untrusted data.
    // Only consume up to limit or close response.
    throw new IllegalStateException("HTTP " + status);
}
~~~

`CloseableHttpResponse` must be closed whether parsing succeeds or throws an exception. `EntityUtils.toString` buffers the body; only use it with small responses that already have a size limit. For large files, stream the entity into the destination via a bounded copy and then close the response.

### 6.1. Apache pool stats

With `PoolingHttpClientConnectionManager`, you can observe:

- `leased`: connections currently held by requests.
- `available`: idle connections eligible to be leased.
- `pending`: requests waiting for a lease.
- `max`: pool capacity.

Example:

~~~java
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.core5.pool.PoolStats;

PoolStats total = connectionManager.getTotalStats();
System.out.printf(
        "leased=%d available=%d pending=%d max=%d%n",
        total.getLeased(),
        total.getAvailable(),
        total.getPending(),
        total.getMax());
~~~

`PoolStats` is a snapshot at read time; do not use a single sample to claim there is no leak. Observe over time, after requests complete and after waiting for idle connection cleanup.

### 6.2. Connection manager with explicit limits

~~~java
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;

PoolingHttpClientConnectionManager manager =
        PoolingHttpClientConnectionManagerBuilder.create()
                .setMaxConnTotal(20)
                .setMaxConnPerRoute(5)
                .build();

CloseableHttpClient client = HttpClients.custom()
        .setConnectionManager(manager)
        .evictExpiredConnections()
        .build();
~~~

This is an Apache HttpClient 5 classic configuration. You also need to configure pool lease timeout, connect/response timeouts, TLS, proxy, and idle eviction according to version/SLA. When a manager is shared, closing the client/manager lifecycle must be owned by one component; do not close the manager after every request.

## 7. Spring RestClient: consume body within response lifecycle

`RestClient.retrieve()` with `body`/`toEntity` lets Spring read the body via message converters; do not retain raw responses outside scope:

~~~java
OrderDto order = restClient.get()
        .uri("/api/orders/{id}", id)
        .retrieve()
        .body(OrderDto.class);
~~~

With `exchange()`, the callback receives the response directly and the framework closes the response once the callback finishes. Read/consume the body inside the callback:

~~~java
return restClient.get()
        .uri("/api/files/{id}", id)
        .exchange((request, response) -> {
            if (!response.getStatusCode().is2xxSuccessful()) {
                // Boundedly read error body or throw error.
                throw new IllegalStateException(
                        "Unexpected status "
                                + response.getStatusCode());
            }
            try (var in = response.getBody()) {
                return copyToStaging(in);
            }
        });
~~~

Do not return `InputStream` from the callback and read it after the callback finishes; the response may already be closed. If streaming a file is required, copy/validate inside the callback or use a dedicated streaming API with explicitly managed resource lifetime.

### 7.1. Testing RestClient body lifecycle

Use a fake HTTP server returning:

- `200` + small body, assert decoder/copy receives all bytes.
- `500` + error body, assert response closes after handler runs.
- Delayed body followed by disconnect, assert exception propagates and subsequent call does not stall.
- Body larger than cap, assert copy stops and staging is cleaned up.

A Spring request factory can use JDK, Apache, Jetty, or another transport; **pool behavior belongs to the underlying request factory**, so do not infer it solely from the RestClient API. If pool stats are needed, expose/inspect the underlying connection manager.

## 8. Spring WebClient: cancellation and DataBuffer ownership

`WebClient` is a reactive client. A publisher only performs I/O when subscribed; when a subscriber cancels, Reactor/the connector can propagate cancellation to the HTTP exchange. You must verify **subscription lifecycle and pooled buffer release**, especially when using `DataBuffer` directly.

### 8.1. Using bodyToMono/bodyToFlux for standard decoding

~~~java
Mono<StockDto> stock = webClient.get()
        .uri("/api/stocks/{sku}", sku)
        .retrieve()
        .bodyToMono(StockDto.class);
~~~

When the caller subscribes and receives the result, WebClient/codec manages body decoding. If a downstream operator cancels before the body completes, the connector must receive the cancel signal; tests need to verify the exchange does not keep holding the stream/connection indefinitely.

### 8.2. Handling error statuses with exchangeToMono

~~~java
Mono<StockDto> result = webClient.get()
        .uri("/api/stocks/{sku}", sku)
        .exchangeToMono(response -> {
            if (response.statusCode().isError()) {
                return response.releaseBody()
                        .then(Mono.error(
                                new IllegalStateException(
                                        "Inventory returned "
                                                + response.statusCode())));
            }
            return response.bodyToMono(StockDto.class);
        });
~~~

`releaseBody()` actively consumes/releases the body when the application does not need to read it. `exchangeToMono` also has a mechanism to release unconsumed bodies once the publisher returned by the callback terminates; however, if code manages buffers or response streams manually, it must still follow the ownership contract. Do not return a raw `DataBuffer` or InputStream out of the callback and let the response lifecycle close before the consumer reads it.

### 8.3. Writing DataBuffer to OutputStream

When streaming a body to an `OutputStream`, `DataBufferUtils.write` has an overload returning a publisher of written buffers; the caller must release buffers according to that overload's contract:

~~~java
Flux<DataBuffer> body = response.bodyToFlux(DataBuffer.class);

Mono<Void> write = DataBufferUtils.write(body, outputStream)
        .doOnNext(DataBufferUtils::release)
        .doOnDiscard(DataBuffer.class, DataBufferUtils::release)
        .then();
~~~

This snippet is **the body of a pipeline**, not the complete lifecycle. The caller must also close `OutputStream` on success/error/cancel (e.g., via `usingWhen` or a resource abstraction), enforce a byte cap before writing, and handle partial files. For the overload writing to `Path`, release semantics may differ by API/version; read the Javadoc for the exact overload rather than copying rules from the OutputStream overload.

### 8.4. Pooled DataBuffer: do not release twice

With Netty, certain buffers are reference-counted. Reading a buffer without releasing it can leak direct memory; releasing too early before a writer finishes can cause use-after-release. Release strictly per the ownership contract:

- If the codec already consumed and managed the buffer, do not release it again.
- If the application receives a raw `DataBuffer`, determine which component owns it.
- Once a buffer has finished being written, release it at the exact boundary.
- When queued buffers are discarded due to error/cancel, use `doOnDiscard` appropriately.
- Do not call `retain` unless actually transferring ownership across an asynchronous boundary; if retained, there must be a matching release.

### 8.5. Cancelling a reactive subscription

~~~java
Disposable subscription = webClient.get()
        .uri("/api/slow")
        .retrieve()
        .bodyToMono(String.class)
        .subscribe(
                value -> handle(value),
                error -> record(error));

// When the request owner no longer needs the result:
subscription.dispose();
~~~

`dispose()` cancels the subscription; it does not mean the server has rolled back the business operation. If response headers have arrived and the body is streaming, the connector must terminate/cancel the stream and release resources. Tests must wait until pool metrics return to baseline, not just assert `subscription.isDisposed()`.

## 9. Reactor Netty: limiting connection pools and observing metrics

When WebClient uses Reactor Netty, you can configure `ConnectionProvider` with max connections, pending queue, and acquire timeout:

~~~java
import java.time.Duration;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;

ConnectionProvider provider =
        ConnectionProvider.builder("inventory-pool")
                .maxConnections(10)
                .pendingAcquireMaxCount(20)
                .pendingAcquireTimeout(Duration.ofSeconds(2))
                .maxIdleTime(Duration.ofSeconds(30))
                .maxLifeTime(Duration.ofMinutes(5))
                .metrics(true)
                .build();

HttpClient http = HttpClient.create(provider);

WebClient client = WebClient.builder()
        .baseUrl("https://inventory.example")
        .clientConnector(new ReactorClientHttpConnector(http))
        .build();
~~~

Builder methods depend on the Reactor Netty version; verify the API version in use. `maxConnections` is the connection limit within the provider, not the general request count for all HTTP/2 streams; HTTP/2 multiplexing and remote SETTINGS affect concurrency. `pendingAcquireMaxCount` caps the queue waiting for a lease; `pendingAcquireTimeout` bounds the wait duration.

### 9.1. Metrics to watch

When `metrics(true)` is enabled and a Micrometer registry is wired, observe series corresponding to:

- Active connections.
- Idle connections.
- Pending connections/acquires.
- Max connections.
- Acquire time and pending time.
- Connections created/closed.
- Errors/timeouts.

Exact meter names depend on Reactor Netty version and registry. Do not hardcode dashboards to unverified metric names; inspect the meter list at runtime/in tests.

### 9.2. Pool config does not replace business bulkheads

A pool cap protects the transport, yet a single tenant can consume all slots with long downloads. You can add bulkheads/admission control per dependency, tenant, or operation; the pending queue must be bounded. Do not keep increasing max connections to mask unreleased bodies.

## 10. Testing pool exhaustion with Apache HttpClient 5

The Apache connection manager is well suited for deterministic tests because it exposes public pool stats and max total/per-route limits. Set max connections = 1, keep the first response body open, then send a second request.

### 10.1. Building a single-connection manager

~~~java
PoolingHttpClientConnectionManager manager =
        PoolingHttpClientConnectionManagerBuilder.create()
                .setMaxConnTotal(1)
                .setMaxConnPerRoute(1)
                .build();

CloseableHttpClient client = HttpClients.custom()
        .setConnectionManager(manager)
        .build();
~~~

In tests, configure a short connection-request timeout via Apache HttpClient 5 `RequestConfig`. Builder names and duration types vary by minor version; what needs asserting is that **the lease waiter expires** when no connection slot is available, rather than depending on an exact exception message.

### 10.2. Holding the first response to induce a pending acquire

~~~java
CloseableHttpResponse first =
        client.execute(new HttpGet(serverUrl + "/slow"));

// Not yet reading/closing first's entity body.
PoolStats stats = manager.getTotalStats();
assertEquals(1, stats.getLeased());

// Another thread sends a second request to the same route.
Future<Integer> second = executor.submit(() -> {
    try (CloseableHttpResponse response =
                 client.execute(new HttpGet(serverUrl + "/next"))) {
        return response.getCode();
    }
});

// Wait for pending waiter via deadline-bounded latch/poll.
assertEventually(() ->
        manager.getTotalStats().getPending() == 1);
~~~

`assertEventually` is a test helper: it polls with a short deadline and fails clearly; do not use arbitrary long `Thread.sleep` calls. The mock server must keep the first body/response open so the connection lease remains genuinely occupied.

### 10.3. Closing the response and verifying the second request proceeds

~~~java
first.close();

assertEquals(200, second.get(3, TimeUnit.SECONDS));
assertEventually(() -> {
    PoolStats current = manager.getTotalStats();
    return current.getLeased() == 0
            && current.getPending() == 0;
});
~~~

Tests must clean up the executor, client, manager, and mock server in `finally`/try-with-resources. If the server closes the connection when the body was not consumed, the client may **not reuse the old socket** yet must still release the lease so the next request can acquire a new connection. The critical assertion is no stuck lease/pending waiter, not necessarily that the exact same TCP socket was reused.

### 10.4. An anti-pattern causing pool exhaustion

~~~java
// ANTI-PATTERN: response is never closed.
CloseableHttpResponse response =
        client.execute(new HttpGet(serverUrl + "/slow"));
return response.getCode();
~~~

This code path forgets both the body and the response; after several calls, leased connections can hit max. Fix with try-with-resources and consume/close the entity.

## 11. Testing pending acquire timeout

Another test actively proves the pool rejects requests waiting too long:

1. Pool max total/per-route = 1.
2. Request A receives headers while body is incomplete and response stays open.
3. Request B is submitted and waits to acquire.
4. Acquire timeout is smaller than overall test deadline.
5. Assert B fails with the client version's timeout/connection-request timeout exception category.
6. Close response A.
7. Assert pool leased/pending return to 0.
8. Send request C and assert success.

Do **not** only assert that request B timed out; without checking steps 6–8, the test has not proven the pool recovered.

### 11.1. Distinguishing acquire timeout from response timeout

| Outcome | Cause |
| --- | --- |
| B times out before server receives request | Could not acquire connection/slot |
| B received by server but no headers | Response/header timeout |
| B receives headers but body stops sending | Read-idle/overall timeout |
| B already has response, caller cancels | Cancellation/lifecycle |

The test server should record request arrival to determine whether the timeout happened before or after sending the request. An exception message alone is insufficient if the client wraps exceptions.

## 12. JUnit + MockWebServer: cancelling after receiving headers

To test body stream lifecycle, set up a server returning a slow body; the client receives headers, reads partially, and closes the stream. Then send a new request to prove the client can still make progress.

~~~java
import java.io.InputStream;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okio.Buffer;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class JdkBodyCancellationIT {
    @Test
    void closingPartialBodyAllowsNextRequest() throws Exception {
        try (MockWebServer server = new MockWebServer()) {
            byte[] slowBody = new byte[1024 * 1024];
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .setHeader("Content-Type", "application/octet-stream")
                    .setBody(new Buffer().write(slowBody))
                    .throttleBody(1024, 100, TimeUnit.MILLISECONDS));
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .setBody("next-ok"));
            server.start();

            HttpClient client = HttpClient.newHttpClient();
            HttpRequest firstRequest = HttpRequest.newBuilder(
                    server.url("/slow").uri()).GET().build();

            HttpResponse<InputStream> first = client.send(
                    firstRequest,
                    HttpResponse.BodyHandlers.ofInputStream());
            assertEquals(200, first.statusCode());

            try (InputStream body = first.body()) {
                assertTrue(body.read() >= 0);
                // Close before EOF to cancel remaining body.
            }

            HttpResponse<String> second = client.send(
                    HttpRequest.newBuilder(
                            server.url("/next").uri())
                            .GET().build(),
                    HttpResponse.BodyHandlers.ofString());

            assertEquals(200, second.statusCode());
            assertEquals("next-ok", second.body());
            assertNotNull(server.takeRequest(2, TimeUnit.SECONDS));
            assertNotNull(server.takeRequest(2, TimeUnit.SECONDS));
        }
    }
}
~~~

This test proves **the subsequent request completes after closing the body**, not that the transport must reuse the exact TCP socket from the first response. Even if early close causes the connection to be evicted from the pool, the client must still release resources and be able to open a new connection.

### 12.1. Cancelling before response headers

~~~java
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.SocketPolicy;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class JdkRequestCancellationIT {
    @Test
    void cancelPendingExchangeAndContinueUsingClient()
            throws Exception {
        try (MockWebServer server = new MockWebServer()) {
            server.enqueue(new MockResponse()
                    .setSocketPolicy(SocketPolicy.NO_RESPONSE));
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .setBody("ok"));
            server.start();

            HttpClient client = HttpClient.newHttpClient();
            CompletableFuture<HttpResponse<String>> pending =
                    client.sendAsync(
                            HttpRequest.newBuilder(
                                    server.url("/never").uri())
                                    .GET().build(),
                            HttpResponse.BodyHandlers.ofString());

            assertNotNull(server.takeRequest(
                    2, TimeUnit.SECONDS));
            assertTrue(pending.cancel(true));
            assertTrue(pending.isCancelled());

            HttpResponse<String> next = client.send(
                    HttpRequest.newBuilder(
                            server.url("/next").uri())
                            .GET().build(),
                    HttpResponse.BodyHandlers.ofString());
            assertEquals(200, next.statusCode());
            assertEquals("ok", next.body());
        }
    }
}
~~~

`NO_RESPONSE` creates a request waiting for a response; cancelling the future requests the JDK transport to stop the exchange if possible. Do not assert that the server definitely stops all business work: MockWebServer only controls test sockets/responses and does not simulate a committed database transaction.

## 13. WebClient cancellation and Reactor Netty pool recovery

This integration test example uses a single-connection pool to create clear pressure. The first response streams slowly; the test cancels after the first chunk, then calls the second endpoint.

~~~java
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okio.Buffer;
import org.junit.jupiter.api.Test;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;
import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferUtils;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.*;

class WebClientCancellationIT {
    @Test
    void cancellingBodyReleasesPoolCapacity() throws Exception {
        try (MockWebServer server = new MockWebServer()) {
            byte[] payload = new byte[1024 * 1024];
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .setBody(new Buffer().write(payload))
                    .throttleBody(1024, 100, TimeUnit.MILLISECONDS));
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .setBody("next-ok"));
            server.start();

            ConnectionProvider provider =
                    ConnectionProvider.builder("test-one-slot")
                            .maxConnections(1)
                            .pendingAcquireMaxCount(2)
                            .pendingAcquireTimeout(
                                    Duration.ofSeconds(2))
                            .metrics(true)
                            .build();

            try {
                WebClient client = WebClient.builder()
                        .baseUrl(server.url("/").toString())
                        .clientConnector(
                                new ReactorClientHttpConnector(
                                        HttpClient.create(provider)))
                        .build();

                Flux<DataBuffer> body = client.get()
                        .uri("/slow")
                        .exchangeToFlux(response ->
                                response.bodyToFlux(DataBuffer.class));

                Flux<Integer> firstChunk = body
                        .doOnNext(DataBufferUtils::release)
                        .doOnDiscard(
                                DataBuffer.class,
                                DataBufferUtils::release)
                        .map(ignored -> 1)
                        .take(1);

                StepVerifier.create(firstChunk)
                        .expectNext(1)
                        .verify(Duration.ofSeconds(3));

                StepVerifier.create(
                                client.get()
                                        .uri("/next")
                                        .retrieve()
                                        .bodyToMono(String.class))
                        .expectNext("next-ok")
                        .verify(Duration.ofSeconds(3));
            } finally {
                provider.disposeLater().block(Duration.ofSeconds(3));
            }
        }
    }
}
~~~

This is an integration-test skeleton requiring the `reactor-test` dependency and compatible Reactor Netty/Spring versions. `take(1)` cancels upstream after the first chunk; `doOnNext` releases the received chunk, and `doOnDiscard` handles dropped buffers. If the pipeline adds operators or retains buffers, re-check ownership to avoid double release. The test must have a deadline so CI does not hang.

### 13.1. Testing manual cancellation with Disposable

~~~java
Disposable subscription = client.get()
        .uri("/slow")
        .retrieve()
        .bodyToFlux(DataBuffer.class)
        .doOnNext(DataBufferUtils::release)
        .doOnDiscard(DataBuffer.class, DataBufferUtils::release)
        .subscribe();

// After the test observes at least one chunk:
subscription.dispose();
~~~

In real tests, use `CountDownLatch`/sink/test publisher to know for certain the first chunk has arrived before disposing; do not use a fixed sleep to guess timing. After cancellation, wait for pool metrics to return to baseline and send the next request.

## 14. Testing mid-body errors: disconnect and read timeout

Set up a server sending part of the response and then closing the socket:

~~~java
server.enqueue(new MockResponse()
        .setResponseCode(200)
        .setBody("partial-body")
        .setSocketPolicy(
                SocketPolicy.DISCONNECT_DURING_RESPONSE_BODY));
~~~

Expectations:

- Body decoder/copy receives an exception or cancellation signal depending on transport.
- File/staging output is not published as a complete result.
- Response/stream and buffers are released.
- Next request does not remain pending forever.
- Metrics distinguish `response body interrupted` from HTTP 5xx (since 200 headers may already have been received).

### 14.1. A slow response is not always a pool leak

A server sending one byte per second can hold a connection validly for a long time. If a test only sees `leased=1` while the body is still being sent, that is not sufficient evidence of a leak. You must:

1. Set read-idle/overall timeouts.
2. Cancel or close after the deadline.
3. Wait for leased/pending counts to drop.
4. Verify the next request is served.

### 14.2. Timeouts must have an owner

An application-layer timeout can cancel a future/publisher, yet if code ignores an already returned response stream, the lease may still stay held. Ensure the timeout handler closes **the exact resource handle** owning the body. Do not merely time out the caller-facing CompletableFuture and forget the stream inside.

## 15. Apache pool exhaustion test: pending waiters must be released

This test focuses on pool leases, not just exceptions. Assume MockWebServer returns a slow response body and the Apache manager has max total/per-route set to 1.

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okio.Buffer;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.CloseableHttpResponse;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.client5.http.classic.methods.HttpGet;
import org.apache.hc.core5.util.Timeout;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class ApachePoolRecoveryIT {
    @Test
    void closingFirstResponseReleasesPendingLease()
            throws Exception {
        try (MockWebServer server = new MockWebServer()) {
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .setBody(new Buffer().write(new byte[1024 * 1024]))
                    .throttleBody(1024, 100, TimeUnit.MILLISECONDS));
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .setBody("second"));
            server.start();

            PoolingHttpClientConnectionManager manager =
                    PoolingHttpClientConnectionManagerBuilder.create()
                            .setMaxConnTotal(1)
                            .setMaxConnPerRoute(1)
                            .build();

            RequestConfig requestConfig = RequestConfig.custom()
                    .setConnectionRequestTimeout(
                            Timeout.ofSeconds(3))
                    .build();

            try (CloseableHttpClient client =
                         HttpClients.custom()
                                 .setConnectionManager(manager)
                                 .setDefaultRequestConfig(requestConfig)
                                 .build();
                 ExecutorService executor =
                         Executors.newSingleThreadExecutor()) {

                CloseableHttpResponse first =
                        client.execute(new HttpGet(
                                server.url("/slow").toString()));
                assertEquals(200, first.getCode());
                assertEquals(1, manager.getTotalStats().getLeased());

                Future<Integer> second = executor.submit(() -> {
                    try (CloseableHttpResponse response =
                                 client.execute(new HttpGet(
                                         server.url("/next").toString()))) {
                        return response.getCode();
                    }
                });

                assertEventually(
                        () -> manager.getTotalStats().getPending() == 1);
                first.close();

                assertEquals(200, second.get(4, TimeUnit.SECONDS));
                assertEventually(() ->
                        manager.getTotalStats().getLeased() == 0
                                && manager.getTotalStats().getPending() == 0);
            }
        }
    }
}
~~~

The snippet above uses Java 19+ so `ExecutorService` can be managed with try-with-resources; if targeting Java 17, call `shutdownNow()` in `finally`. `assertEventually` is the test suite's deadline-bounded poll helper. If the server/transport behaves differently under HTTP/2, keep this test on HTTP/1.1 to prove connection leasing clearly and write a separate HTTP/2 test for stream concurrency.

### 15.1. Testing pending acquire timeout followed by pool recovery

Variant:

1. Request A keeps response open.
2. Request B uses a 200–500 ms connection-request timeout.
3. Assert B fails due to lease timeout, not HTTP response status.
4. Close A.
5. Request C succeeds and pool stats return to baseline.

If B times out yet `pending` stays elevated after the future completes, the request waiter might not have been cleaned up; check pool/client version and cancellation behavior.

## 16. Reactor Netty pool acquire timeout and cancellation

With `ConnectionProvider.maxConnections(1)`, keep one exchange alive long and send a second request. The second request must wait boundedly and can receive `PoolAcquireTimeoutException` depending on connector/version.

~~~java
Mono<String> holdResponse = webClient.get()
        .uri("/hold")
        .exchangeToMono(response -> Mono.never());

Disposable first = holdResponse.subscribe();
// Wait for fake server to confirm /hold arrived.

StepVerifier.create(
                webClient.get()
                        .uri("/next")
                        .retrieve()
                        .bodyToMono(String.class))
        .expectError()
        .verify(Duration.ofSeconds(3));

first.dispose();

StepVerifier.create(
                webClient.get()
                        .uri("/after-cancel")
                        .retrieve()
                        .bodyToMono(String.class))
        .expectNext("recovered")
        .verify(Duration.ofSeconds(3));
~~~

This is pseudocode for the test body; the fake server must keep the first response incomplete and enqueue a response for `/after-cancel`. Do not assert exception class by absolute name if Reactor Netty versions vary; assert that the cause chain contains an acquire timeout per the chosen contract.

**Point to prove:** after `first.dispose()`, subscription cancellation causes the exchange to be released, and the third request gets a slot. `Mono.never()` is only a way to keep the callback publisher incomplete in a test; never use this pattern in a production response handler.

## 17. HTTP/1.1 vs. HTTP/2: pool exhaustion is not identical

| Aspect | HTTP/1.1 | HTTP/2 |
| --- | --- | --- |
| Commonly observed concurrency unit | Connection per active exchange | Stream over one connection |
| Response body left open | Usually holds connection lease | Holds stream/flow-control capacity |
| Mid-body cancellation | May close/discard connection | Usually resets/cancels stream; connection remains usable for other streams |
| Pool metrics | Leased/available/pending connections | Connections + active streams/stream limits |
| Right test | One connection, two competing requests | One connection, stream concurrency limit/cancel |

HTTP/2 servers have `SETTINGS_MAX_CONCURRENT_STREAMS` and transports have their own limits. Therefore, do not use the assertion "an unclosed response body must raise connection count to two" across every protocol. Tests must know whether requests are using HTTP/1.1 or HTTP/2.

### 17.1. Multiplexing does not eliminate body lifecycle

HTTP/2 allows multiple streams on the same connection, yet an unconsumed/uncancelled body can still hold:

- A stream slot.
- Receive flow-control window.
- Pooled DataBuffers/direct memory.
- Subscriber/worker state.

Many slow streams can block progress or exhaust flow control even with only one socket. Close/cancel and buffer release are still essential.

### 17.2. ALPN and protocol testing

When testing TLS/HTTP2, verify the protocol actually negotiated. Do not infer HTTP/2 solely from an HTTPS URL. You can assert JDK `HttpResponse.version()` or corresponding transport metadata. Keep one deterministic HTTP/1.1 test for pool leases and a separate HTTP/2 test if production uses multiplexing.

## 18. Checking connection pool metrics and multi-round recovery

A single `leased=0` snapshot after one request is not enough to prove there is no leak. Run multiple rounds:

~~~text
baseline: leased=0, pending=0

repeat 100 times:
  start response
  read a few bytes
  cancel/close response
  send a small follow-up request
  assert follow-up succeeds

after loop:
  wait for idle cleanup
  assert leased=0
  assert pending=0
  assert no unbounded native-memory growth
~~~

### 18.1. Metrics to observe

| Metric | Meaning | Warning sign |
| --- | --- | --- |
| Leased/active | Connections/streams currently in use | Staying near max unusually long |
| Available/idle | Reusable connections | Always 0 under high load may need sizing |
| Pending | Requests waiting for a lease | Growing steadily or not returning to 0 |
| Acquire latency | Time to get a slot | p95/p99 climbing |
| Acquire timeout count | Failed to get slot within deadline | Spike after deploy |
| Body read duration | Time to consume response | Body stream too slow |
| Cancellation count | Callers stopped exchanges | Unusual rise may indicate timeouts |
| Active DataBuffers/native memory | Off-heap/pooled memory | Leak detector/allocator pressure |
| Connection create/close rate | Transport churn | Surges after early closes/retries |
| Worker blocked count | Threads waiting on network/pool | Saturation |

Metric names depend on transport; do not map a Reactor Netty meter named `active.connections` to Apache `leased` without checking semantics.

### 18.2. Distinguishing leaks from legitimate load

High pool leased **is not automatically a leak**. During peak load, all connections may be serving real requests. Stronger evidence of a leak is:

- Requests have completed/cancelled yet leased does not drop back to baseline.
- Pending does not drop even after workload stops.
- Every batch of requests pushes leased/native memory higher without recovery.
- Thread dumps show response reads/lease waits held past deadline.
- Repeated tests at low concurrency still exhaust the pool.

## 19. Leak detection for Netty DataBuffers

In test environments you can enable Netty's leak detector:

~~~text
-Dio.netty.leakDetection.level=paranoid
~~~

`paranoid` carries significant overhead; enable it only in test/debug scopes, never by default for production traffic. Use detector logs as corroborating evidence—do not treat "no leak warning" as proof that all buffers are released.

### 19.1. Testing buffer ownership

A raw `DataBuffer` test should establish:

1. Who receives the buffer from the decoder/connector?
2. Who consumes/reads the bytes?
3. Who releases after writing?
4. If an operator filters/maps/drops a buffer, does the discard hook release it?
5. If cancel/error occurs mid-chunks, how are remaining queued buffers handled?
6. Is there any `retain()`? If so, where is the matching release?

### 19.2. No double-release

`DataBufferUtils.release(buffer)` may return false if the buffer is not reference-counted or was already released; do not use that return value as a reason to call release a second time. When the framework/codec already owns and releases the buffer, the application must not release it again. Write ownership tests matching the exact overload and connector instead of copying one `doOnDiscard` into every pipeline.

## 20. Shutdown testing: closing client while requests are running

A client/connection provider is typically an application-scoped resource. During service shutdown:

- Stop accepting new requests.
- Wait for in-flight requests within a grace period if policy allows.
- Cancel/close requests exceeding the deadline.
- Close owned response bodies/streams.
- Dispose connection provider/client after requests have finished or been cancelled.
- Verify thread pools/event loops stop and no pending acquires remain.

Do not create an HttpClient/ConnectionProvider per request and leave it unclosed; likewise, do not close a singleton shared client after every method. Resource ownership must follow the application's lifecycle.

### 20.1. Graceful shutdown test

~~~text
1. Start server with one slow response.
2. Start client request and wait until server receives it.
3. Trigger application shutdown lifecycle.
4. Assert no new requests are accepted.
5. Wait grace deadline.
6. Assert in-flight request completes or is cancelled by policy.
7. Assert pool/provider disposed and pending=0.
8. Assert no non-daemon worker/event-loop threads remain.
~~~

This is a lifecycle integration test; do not merely call `client.close()` in a unit test and conclude Spring context shutdown works properly.

## 21. Test helper: deadline-bounded pool state polling

Avoid using `Thread.sleep(500)` and assuming a request has entered the pending queue. Use a latch to confirm the server received the request and a deadline-bounded polling helper for pool state:

~~~java
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import java.util.function.BooleanSupplier;
import org.junit.jupiter.api.Assertions;

static void assertEventually(
        BooleanSupplier condition,
        Duration timeout,
        String description) throws InterruptedException {

    long deadline = System.nanoTime() + timeout.toNanos();
    while (System.nanoTime() < deadline) {
        if (condition.getAsBoolean()) {
            return;
        }
        TimeUnit.MILLISECONDS.sleep(10);
    }
    Assertions.fail("Timed out waiting for: " + description);
}
~~~

This helper only polls **observable state**; it does not replace latches controlling the server. For race-sensitive tests, use:

- MockWebServer `takeRequest(timeout)` to confirm the request arrived.
- `CountDownLatch`/barrier to synchronize test threads.
- PoolStats to observe pending/leased.
- Overall test deadline so CI never hangs.

Do not use long sleeps to guess that a body was cancelled; synchronize on observable signals.

## 22. Small load test: detecting leaks over iterations

A useful regression test runs 100–500 exchanges at moderate concurrency and intentionally cancels a portion of responses:

~~~text
pool max total = 4
concurrent workers = 8
iterations = 200

for each iteration:
  issue GET with slow/large body
  read first chunk
  cancel/close body
  issue follow-up GET with small body
  assert follow-up completes within deadline

after all workers finish:
  wait for idle cleanup
  assert leased == 0
  assert pending == 0
  assert no unbounded native memory growth
~~~

Run tests with a small pool so bugs surface clearly, while avoiding thousands of unnecessary requests that make CI flaky. Pick deterministic server throttling and bound the overall duration.

### 22.1. Measuring success, error, and cancellation together

| Test share | Body behavior | Outcome |
| --- | --- | --- |
| 50% | Consume body to EOF | Success and lease release |
| 20% | HTTP 4xx/5xx, consume/close error body | Error classified, lease release |
| 20% | Cancel after first chunk | Cancel and lease/stream release |
| 10% | Disconnect/read timeout | Failure and cleanup |

Percentages are illustrative fixtures only; choose based on real workload. What matters is testing every terminal branch, not just the happy path.

### 22.2. Checking recovery after load stops

After workers finish, keep sending small requests for a few seconds. If pending still grows or new requests still time out, investigate:

- Unclosed Response/Entity.
- Unreleased DataBuffer.
- Pool lease timeout too long.
- Stale/half-closed connections.
- DNS/TLS/remote server errors mistaken for pool exhaustion.
- Retry tasks or executors still active outside test scope.

## 23. Diagnosing pool exhaustion in production

When seeing a request timeout, determine whether it was **waiting on pool**, **waiting on connect**, **waiting on headers**, or **reading body**.

### 23.1. Symptom matrix

| Symptom | Likely cause | Next evidence |
| --- | --- | --- |
| Apache leased = max, pending rising | Unclosed responses or workload exceeds capacity | Thread dump, response ownership, request duration |
| Low leased, still high pending | Route-specific max, slow connection creation/TLS, stale pool | Per-route stats, acquire latency |
| Pending timeout, server received no request | Acquire timeout before sending | Server access log/fake capture |
| Server returned 200 yet client does not complete | Slow body stream/blocked decoder | Body read progress, read-idle timeout |
| Reactor Netty active connections high, pending rising | Pool max/stream capacity or uncancelled body | Connection provider meters, event-loop state |
| Heap stable, direct memory growing | Pooled DataBuffer leak or native transport pressure | Netty leak detector, direct memory metrics |
| Pool exhausts only after 5xx errors | Error response body not consumed/released | Error handler paths |
| Pool exhausts after timeouts | Caller future timed out yet response stream stays open | Resource ownership, cancellation hooks |
| Connections create/close spike | Early close, server resets, idle eviction, retry churn | Transport logs, server resets |
| One dependency exhausted, others healthy | Per-route hot spot/slow upstream | Route stats and per-dependency bulkhead |

### 23.2. A practical investigation order

1. Identify the actual client engine/request factory.
2. Read pool stats by total and per route/host.
3. Determine leased, available, pending, and acquire latency.
4. Find requests holding response bodies the longest.
5. Check whether all success/error/timeout/cancel branches close/release.
6. Check read-idle and overall deadlines.
7. Check retry amplification and queue sizes.
8. Check server latency/resets/TLS/DNS to avoid misdiagnosis.
9. Run a regression test reproducing the exact body lifecycle.
10. Tune pool size/bulkhead after ownership and timeouts are correct.

Increasing pool size can relieve symptoms during legitimate peak load, yet if bodies are leaking it only delays exhaustion and increases held resources.

## 24. Anti-patterns and fixes

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| JDK `ofInputStream` left unclosed | Response body retains resources | try-with-resources or ownership abstraction |
| Apache `CloseableHttpResponse` not closed | Connection lease never returned | try-with-resources |
| Reading `getCode()` then returning, ignoring entity | Response incomplete | Bounded consume/discard or close |
| Using `ofByteArray/ofString` for unbounded bodies | Heap/OOME | Stream handler + byte cap |
| Cancelling only future, forgetting returned stream | Body remains open | Close InputStream/response handle |
| Assuming client cancel rolls back server | Wrong business outcome | Idempotency/compensation/read-after-write |
| Unbounded body drain to reuse connection | Request held too long | Cap drain; close/cancel when exceeded |
| Using an unbounded pool | Queue/resource exhaustion | Max connections + pending cap + acquire timeout |
| Only raising max pool when pending is high | Masks body leak/slow upstream | Investigate lease lifecycle first |
| Unbounded pending queue | Uncontrolled memory/latency growth | Bounded pending queue and fail fast |
| Not separating acquire timeout from response timeout | Hard to diagnose | Per-phase metrics/error types |
| Unreleased WebClient raw DataBuffer | Direct memory leak | Ownership + release/doOnDiscard |
| Releasing DataBuffer before writer reads | Use-after-release | Release after consume at proper boundary |
| Releasing DataBuffer twice | Reference-count corruption | Single responsible owner |
| Forgetting buffer cleanup on cancel | Leak when request stops | Discard/cancel hooks per contract |
| Using `Mono.never()` in production response handler | Holds exchange/stream indefinitely | Test-only or always bounded by deadline |
| Reading ThreadLocal for cancel state | Scope unreliable across threads | Explicit subscription/request context |
| Test asserting only `future.isCancelled` | Does not prove resource release | Pool stats + follow-up request |
| Test asserting only pending timeout | Does not prove pool recovery | Close first response then send request C |
| Using fixed sleep to synchronize tests | Flaky under CI load | Latch, takeRequest, deadline poll |
| Test ignoring HTTP version | Wrong assumption of connection/stream capacity | Assert negotiated protocol |
| Using single socket reuse as sole criterion | Valid early close may evict connection | Assert lease release and next request success |
| Closing shared client after every request | Loses pool reuse, connection churn | Application-scoped client/provider |
| Not disposing client/provider on shutdown | Event loop/thread/resource leak | Clear application/bean lifecycle |
| Treating `leased=max` as always a leak | False positive during peak traffic | Compare with concurrency, latency, post-load baseline |
| Treating zero Netty leak warnings as guaranteed clean | Leak detector does not catch every bug | Pool/memory tests and ownership review |

### 24.1. Code review checklist

- [ ] Does every response body have a defined owner?
- [ ] Is JDK InputStream closed on success/error/cancel?
- [ ] Is Apache CloseableHttpResponse/Entity consumed or closed?
- [ ] Does RestClient exchange callback avoid returning a live stream out of the callback?
- [ ] Is WebClient body publisher consumed/released per lifecycle?
- [ ] Is raw DataBuffer released exactly once, including on error/discard/cancel?
- [ ] Does cancellation propagate to transport and is resource cleanup tested?
- [ ] Is client cancel never mistaken for server rollback?
- [ ] Does the pool have max connections, pending queue cap, and acquire timeout?
- [ ] Are connect/response/read-idle/overall deadlines configured appropriately?
- [ ] Are pool stats/metrics observed per route/dependency?
- [ ] Do tests cover HTTP 200, 4xx/5xx, disconnect, slow body, cancel, and timeout?
- [ ] Does the pool recovery test send a new request after cleanup?
- [ ] Are tests aware of whether HTTP/1.1 or HTTP/2 is running?
- [ ] Is client/provider closed properly per application lifecycle?

## 25. Lab exercise: proving the client never exhausts the pool

**Prompt:** Build a test suite for Orders calling Inventory over an HTTP client with a bounded pool. Inventory returns a slow response body and may disconnect; tests must prove cancellation/close returns resources and the next request continues being processed.

### 25.1. Test fixture contract

~~~text
Inventory mock:
  GET /slow        -> 200, 1 MiB body, throttle chunks
  GET /disconnect  -> 200 headers, disconnect during body
  GET /never       -> no response
  GET /next        -> 200 "ok"

Client:
  pool max total/per route = 1 (Apache or Reactor Netty)
  pending acquire max = 2
  acquire timeout = 500 ms
  overall test deadline = 5 s
~~~

These numbers are a **test fixture**, not production sizing. JDK HttpClient does not expose public pool-size settings; if testing pool exhaustion with JDK, test body lifecycle/next request and use an application bulkhead or a transport with pool metrics for capacity verification.

### 25.2. Stage A — Happy path and body release

1. Call `GET /next` and consume the full body.
2. With Apache, assert leased returns to 0 after closing the response.
3. With Reactor Netty, observe active/idle metrics returning to baseline after the exchange.
4. Call `GET /next` again and assert success.
5. Repeat across many rounds to catch cumulative leaks.

### 25.3. Stage B — Cancel after headers

1. Call `GET /slow`.
2. Wait until the server records the request and the client receives `200` headers.
3. Read part of the body.
4. Close the InputStream/response or cancel the reactive subscription.
5. Assert leased/pending no longer hold slots after the deadline.
6. Call `GET /next` and assert success.
7. Record received body bytes and cancellation reason.

### 25.4. Stage C — Controlled pool exhaustion

1. Configure Apache or Reactor Netty pool max=1.
2. Hold response A unconsumed.
3. Send request B and wait for pending count = 1.
4. Assert B has not reached the server while waiting to acquire.
5. Close/cancel A; B must acquire the lease or fail per acquire timeout.
6. Send request C; assert success and pending=0.
7. Repeat the test with a short acquire timeout to prove fail-fast.

### 25.5. Stage D — Disconnect and timeout

- Server disconnects mid-body: assert body incomplete, temp output cleanup, pool recovery.
- Server sends no response: cancel exchange; assert follow-up request success.
- Slow-drip body: read-idle/overall deadline; assert cancellation and resource release.
- HTTP 500 with large error body: error handler does not buffer unboundedly, response is released.
- TLS/connect failure: distinguish transport error from pool acquire timeout.

### 25.6. Stage E — Reactive buffers and cancellation

1. Stream `DataBuffer` through WebClient.
2. Release buffers after consume/write.
3. Cancel mid-stream and configure discard cleanup.
4. Enable Netty leak detector in tests.
5. Run multiple concurrent subscriptions with a small max pool.
6. Assert follow-up request succeeds and provider disposes cleanly.
7. No double-release or retain without matching release.

### 25.7. Results report

| Test | Expected | Observed | PASS/FAIL |
| --- | --- | --- | --- |
| Full body success | Body consumed, lease released | *(fill in)* | *(fill in)* |
| Error response | Body bounded/closed | *(fill in)* | *(fill in)* |
| Cancel before headers | Exchange cancelled best-effort | *(fill in)* | *(fill in)* |
| Cancel after headers | Body/stream released | *(fill in)* | *(fill in)* |
| Disconnect during body | Incomplete result, cleanup | *(fill in)* | *(fill in)* |
| Pool max=1, hold A | Leased=1 | *(fill in)* | *(fill in)* |
| Request B while A held | Pending=1 or acquire timeout | *(fill in)* | *(fill in)* |
| Close A | Pending/leased recovers | *(fill in)* | *(fill in)* |
| Request C after close | HTTP success | *(fill in)* | *(fill in)* |
| 100 cancellation loops | No monotonic lease/buffer growth | *(fill in)* | *(fill in)* |
| Reactor DataBuffer cancel | No leak warning, provider recovers | *(fill in)* | *(fill in)* |
| Shutdown in-flight request | Graceful complete/cancel | *(fill in)* | *(fill in)* |

### 25.8. Acceptance criteria

- All response paths have explicit consume/close/release.
- Cancellation both before and after response headers is tested.
- A bounded pool is genuinely driven into pending state by deterministic tests.
- After close/cancel, pending/leased return to baseline or connections are controlledly discarded and the pool creates replacement connections.
- Follow-up requests succeed after resources are released.
- Tests cover disconnect/slow body/read timeout and HTTP errors.
- No buffer ownership ambiguity or double-release.
- Pool acquire timeout/pending queue are bounded.
- Tests do not assume JDK HttpClient exposes public pool-size/metrics.
- Cancellation is never interpreted as rolling back a business operation.

**Outcome to prove:** not merely that the first request was cancelled, but that **the client stays healthy after cancellation** — no leases/pending waiters/buffers remain held indefinitely, and the next request completes within its deadline.

## 26. Self-check questions

1. Why does HTTP 200 not prove the response body has been released?
2. Distinguish consume, close, cancel, release, and drain/discard.
3. In HTTP/1.1, how can an unread response body affect the connection lease?
4. In HTTP/2, what resources can an uncancelled body hold even though the socket still multiplexes?
5. Why is connection count not equivalent to concurrent request capacity?
6. Why does closing a body early not guarantee the transport reuses that exact TCP socket?
7. Which parts can client cancellation stop, and what does it not guarantee on the server?
8. Why does cancelling a request not roll back a committed payment?
9. How does pool acquire timeout differ from connect timeout?
10. How does response/header timeout differ from read-idle timeout?
11. What does an overall deadline protect when multiple individual timeouts accumulate?
12. Why must a pending queue have a bounded size?
13. When does JDK `BodyHandlers.ofInputStream` return the body?
14. Who is responsible for closing JDK HttpClient's InputStream?
15. Why are `ofString`/`ofByteArray` unsuitable for unbounded bodies?
16. Does `sendAsync().cancel(true)` guarantee the server stops processing the request?
17. If the future has already completed and the response body is an open InputStream, what must the caller do?
18. Does JDK HttpClient have a public API to configure max total/per-route pool connections?
19. Why should you not write JDK HttpClient tests assuming maxConnections=1?
20. How must Apache `CloseableHttpResponse` be managed?
21. Is `EntityUtils.toString` suitable for large files/untrusted responses?
22. What do PoolStats `leased`, `available`, `pending`, and `max` represent?
23. Why examine pool stats per route rather than only total pool stats?
24. How does `ConnectionRequestTimeout` differ from response timeout?
25. In Spring RestClient `exchange()`, why should you not return an InputStream outside the callback?
26. How does Spring WebClient `exchangeToMono`/`exchangeToFlux` handle unconsumed bodies after the callback?
27. When using `DataBufferUtils.write` to an OutputStream, who releases DataBuffers according to the contract?
28. Why can releasing a DataBuffer too early cause use-after-release?
29. Why must retaining a DataBuffer have a matching release?
30. Which case does `doOnDiscard` help handle in a reactive pipeline?
31. What does Reactor `Disposable.dispose()` prove, and what does it not prove yet?
32. Why does a max=1 pool make pool exhaustion tests deterministic?
33. Why must a test hold response A open before sending request B?
34. After closing A, what is the right criterion for B/C?
35. Why is it not mandatory for request C to reuse the same TCP socket?
36. In HTTP/2, how does cancelling one stream differ from closing the entire connection?
37. Why must multiplexing tests assert the negotiated HTTP version?
38. When the server disconnects mid-body, how can a response already have status 200 while the business operation still fails?
39. Why is `leased=1` while a body is being sent slowly not enough to prove a pool leak?
40. Which metrics help distinguish pool exhaustion from server latency?
41. Which environment is Netty leak detector at `paranoid` level suitable for?
42. Why does having no leak warning not prove buffer lifecycle is completely correct?
43. How do you distinguish a connection leak from legitimate peak load?
44. Why might increasing pool size only delay pool exhaustion caused by a body leak?
45. During client shutdown, what order should stopping new requests, waiting for in-flight requests, and disposing the provider follow?
46. Why not create a new shared HttpClient/ConnectionProvider per request?
47. What should cancellation tests check beyond `future.isCancelled()` or `subscription.isDisposed()`?
48. Why is a follow-up request needed after every cancellation/timeout test?
49. How must a pending acquire timeout test verify pool recovery?
50. How do you prove a client no longer holds leases, pending waiters, or buffers after 100 cancellation rounds?
51. When should you drain an error body versus closing/cancelling immediately?
52. Why can draining an unbounded body be more dangerous than discarding the connection?
53. Why must tests use latches/observable signals instead of fixed sleeps?
54. How can pool exhaustion on one dependency affect other dependencies?
55. Why can metric names between Apache and Reactor Netty not be assumed to share the same semantics?

## 27. Official References

- [JDK 21 — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html): body handlers, including `ofInputStream`, `ofString`, and `ofByteArray`.
- [JDK 21 — HttpResponse](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.html): status, headers, response body, and HTTP protocol version.
- [JDK 21 — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): send/sendAsync, cancellation, and client lifecycle.
- [Apache HttpClient 5 — PoolingHttpClientConnectionManager](https://hc.apache.org/httpcomponents-client-5.3.x/current/httpclient5/apidocs/org/apache/hc/client5/http/impl/io/PoolingHttpClientConnectionManager.html): pool total/per-route limits and pool statistics.
- [Apache HttpClient 5 — PoolStats](https://hc.apache.org/httpcomponents-core-5.3.x/current/httpcore5/apidocs/org/apache/hc/core5/pool/PoolStats.html): leased, available, pending, and max.
- [Apache HttpClient 5 — RequestConfig](https://hc.apache.org/httpcomponents-client-5.3.x/current/httpclient5/apidocs/org/apache/hc/client5/http/config/RequestConfig.html): connection-request/connect/response timeout configuration.
- [Apache HttpClient 5 — EntityUtils](https://hc.apache.org/httpcomponents-core-5.3.x/current/httpcore5/apidocs/org/apache/hc/core5/http/io/entity/EntityUtils.html): consuming and converting entities; watch body size/stream lifecycle.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): RestClient retrieve/exchange and response lifecycle.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html): reactive response body, exchangeToMono/exchangeToFlux, and cancellation.
- [Spring Framework — DataBufferUtils Javadoc](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/core/io/buffer/DataBufferUtils.html): write/release/join/takeUntilByteCount and buffer lifecycle.
- [Spring Framework — Data Buffers and Codecs](https://docs.spring.io/spring-framework/reference/core/databuffer-codec.html): pooled DataBuffer ownership, release, and memory considerations.
- [Reactor Netty — Connection Provider](https://projectreactor.io/docs/netty/release/reference/http-client.html): connection pool configuration, pending acquire, timeouts, and metrics.
- [Reactor Core — Cancellation](https://projectreactor.io/docs/core/release/reference/coreFeatures/simple-ways-to-create-a-flux-or-mono-and-subscribe-to-it.html): subscription/disposable lifecycle and cancellation.
- [Reactor Test — StepVerifier](https://projectreactor.io/docs/test/release/api/reactor/test/StepVerifier.html): deterministic verification for reactive publishers.
- [OkHttp MockWebServer](https://square.github.io/okhttp/4.x/mockwebserver/okhttp3.mockwebserver/): fake HTTP server, delayed/chunked bodies, and socket fault policies.
- [Netty — Resource Leak Detection](https://netty.io/wiki/reference-counted-objects.html): reference-counted buffers and leak detection.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP response semantics, message bodies, and protocol behavior.

**Conclusion:** Cancellation is only safe when it properly terminates the client-side lifecycle: the response body is consumed or closed, the stream is cancelled, DataBuffers are released, and connection leases/pending waiters are returned per the transport's contract. Pool exhaustion must be tested by **holding a response under control, creating a waiting request, releasing the response, and then proving the next request succeeds**. Use metrics to distinguish leased, pending, acquire latency, body duration, and cancellation; set bounded pool/pending limits alongside finite timeouts. JDK HttpClient does not expose public pool-size controls like Apache/Reactor Netty, so choose tests suited to the transport. Most importantly, tests must prove the client recovers after success, error, timeout, and cancellation — not merely that the caller received a cancellation signal.
