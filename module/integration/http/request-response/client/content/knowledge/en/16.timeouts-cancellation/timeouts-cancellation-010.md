# Testing Timeouts with Servers Responding Slowly at Each Stage

An HTTP client may be configured with **connect timeout = 2 seconds** and **response timeout = 5 seconds**, yet that does not guarantee every request finishes within 7 seconds. Requests can still wait on connection pools, go through TLS handshakes, upload bodies, wait for response headers, receive body chunks incrementally, decode data, and be retried. Writing a single test where "the server sleeps 10 seconds then returns 200" fails to show **which stage** timed out, whether resources were released, or whether the request ever reached the server.

This lesson belongs to the **Timeouts and Cancellation** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. In line with module goals, we design reliable HTTP clients for service integration: URIs, headers, methods and responses, authentication, timeouts, retries, connection management, observability, and abnormal network testing. Here, we build **targeted tests for individual HTTP stages** using slow mock servers, appropriate network tools, and cancellation verification criteria.

After this lesson, you will be able to:

1. Distinguish **pool acquire**, **DNS**, **TCP connect**, **TLS handshake**, **request upload**, **response headers**, **response body**, **retry/backoff**, and **overall deadline**.
2. Choose the right delay-injection technique: **MockWebServer**, **Reactor Netty HttpServer**, raw TCP/TLS test servers, or network fault injectors.
3. Write automated tests for **delayed headers**, **body delay**, **slow-drip bodies**, **call timeout**, **cancellation**, and **pool saturation**.
4. Recognize cases where ordinary HTTP servers **cannot** reliably reproduce connect timeouts or DNS timeouts.
5. Verify **error type**, **failure timing**, **actual requests reaching the server**, and **connection/stream release**.
6. Compare limit placement across **JDK HttpClient**, **OkHttp**, **Spring RestClient/RestTemplate**, and **Spring WebClient + Reactor Netty**.
7. Design retry tests with overall deadlines, idempotency, and cancellation before versus after sending data.

> **Example scope:** Java 17+, JUnit 5; MockWebServer examples use common APIs from **OkHttp/MockWebServer 4.x** (`okhttp3.mockwebserver` package), Reactor Netty, and Spring Framework 6.x. If your project uses MockWebServer 5.x, different Spring/Reactor versions, or another client transport, adapt imports and APIs to compatible dependencies. Never deploy tiny test timeouts into production simply because tests used them.

## 1. Locating Every Stage of an HTTP Exchange

Before writing tests, identify precisely where latency arises:

~~~mermaid
sequenceDiagram
    participant App as Caller
    participant Pool as Connection pool
    participant Net as Network transport
    participant Peer as HTTP server
    App->>Pool: Request connection
    Note over App,Pool: Pool acquire / queue wait
    Pool->>Net: DNS + TCP connect if needed
    Note over Pool,Net: DNS / connect timeout
    Net->>Peer: TLS ClientHello and handshake if HTTPS
    Note over Net,Peer: TLS handshake timeout
    App->>Peer: Request headers / upload body
    Note over App,Peer: Write/upload progress timeout
    Peer-->>App: Response status + headers
    Note over App,Peer: Response-header wait / TTFB
    Peer-->>App: Response body chunks
    Note over App,Peer: Read gap / body progress timeout
    App->>App: Decode, validate, persist
    Note over App,Peer: Overall deadline spans stages and retries
~~~

| Stage | Slowness symptom | Limit to inspect | How to simulate? |
| --- | --- | --- | --- |
| **Pool acquisition** | All connections busy; request waits in pending queue. | Connection request / pending acquire timeout. | Real pool sized to 1, holding first request unfinished. |
| **DNS resolution** | Unresolvable or slow DNS lookup. | Resolver timeout / overall deadline per transport. | Fake DNS resolver or network fault injector; HTTP mocks alone are insufficient. |
| **TCP connect** | TCP handshake incomplete. | Connect timeout. | Isolated network environment with SYN/packet drop rules. |
| **TLS handshake** | TCP connected yet TLS unfinished. | TLS handshake timeout or call deadline. | Test TLS server/proxy accepting TCP then intentionally stalling TLS. |
| **Request upload** | Server reads body slowly or link congested. | Write timeout / upload progress / overall deadline. | Server stops/throttles reading request body with large payload and controlled socket buffers. |
| **Response headers** | Server received request yet sends no status/headers. | Response/read timeout or overall deadline. | MockWebServer **`setHeadersDelay`**. |
| **Response body** | Status 200 sent, body starts late or stalls mid-stream. | Read/response timeout, body idle timeout. | **`setBodyDelay`**, **`throttleBody`**, or server sending controlled chunks. |
| **Retry/backoff** | Multiple attempts with waits between tries. | Overall logical deadline. | Mock server returning 503/429 in sequence, recording request count. |
| **Decode/processing** | JSON decoder or downstream logic lags. | Application deadline or task bound. | Dedicated decoder/processor tests; never mislabel as network read timeout. |

**Client-side timeouts** are not equivalent to HTTP statuses **408** or **504**. HTTP 408/504 are real status responses emitted by an HTTP peer; DNS failures, pool acquire timeouts, and read timeouts may carry **no status**.

### 1.1. Delayed Headers Differ from Delayed Bodies

~~~text
Case A — Slow response headers:
  client -> GET /slow-headers -> server
  server receives request
  ... 1,000 ms without sending HTTP status/headers ...
  server -> HTTP/1.1 200 OK + headers + body

Case B — Slow body:
  client -> GET /slow-body -> server
  server -> HTTP/1.1 200 OK + headers
  ... 1,000 ms without sending body ...
  server -> "hello"
~~~

In Case A, the caller may **not have received a `Response` object yet**. In Case B, some APIs already expose **status/response headers**, yet reading the body still fails. For example, **JDK `BodyHandlers.ofInputStream`** and **OkHttp `Call.execute()`** typically allow starting stream consumption once headers arrive, whereas **`BodyHandlers.ofString`** or full-body decoders usually return only after the body finishes reading.

### 1.2. Overall Delay Differs from Silence Between Two Reads

Suppose a server sends 1 byte every 100 ms for 10 seconds. A **500 ms read-idle timeout** may **never trigger** because the stream makes steady progress, even though the logical call takes 10 seconds. Enforcing a 2-second total SLA requires a **call timeout or overall deadline**, not just read timeout.

Likewise, if a server sends headers in 100 ms yet never finishes the body, a test asserting only **`status = 200`** completely misses the hung download.

## 2. Designing Evidence-Based Tests, Not Just Waiting for an Exception

A strong timeout test reveals **which stage blocked**, **which stages completed**, and **resource state post-failure**.

Observe at least:

1. **Did the request reach the server?** Use recorded requests/latches rather than guessing from exception classes.
2. **Did the server send status/headers?** Explicitly distinguish header-delay mode from body-delay mode.
3. **Did the client already receive status?** If failure happens reading the body, status may already be available.
4. **Which limit triggered?** Pool, connect, TLS, read/response, or overall timeout.
5. **Is elapsed time plausible?** Measure with a **monotonic** clock like **`System.nanoTime()`**, not wall-clock comparisons.
6. **How many requests were sent?** Track retries, redirects, and server-received request counts.
7. **Were resources cleaned up?** `ResponseBody`, `InputStream`, connections/streams, subscriptions, pools, and servers.

### 2.1. Leave Generous Margin Between Delay and Timeout

In CI environments, never set a server delay of **101 ms** against a **100 ms** timeout expecting stable passes. Scheduler jitter, GC, thread scheduling, and machine load can invert observed ordering.

Example slow-header test timings:

~~~text
server headers delay:        1,000 ms
client read timeout:           200 ms
client overall timeout:      3,000 ms
test watchdog timeout:       5,000 ms
~~~

**Read timeout** sits far below server delay. **Overall timeout** keeps the test from hanging on misconfiguration; **test watchdog** serves as a separate safety net. Adjust delays per each client's exact timeout semantics.

### 2.2. Synchronize with Signals Instead of Guessing Order with Thread.sleep

For tests needing a busy connection, never write:

~~~java
startFirstRequest();
Thread.sleep(100);  // Wrong: no guarantee request 1 acquired yet.
startSecondRequest();
~~~

Replace with **`CountDownLatch`**, **`Sinks.One`**, **`CompletableFuture`**, or a server signal confirming **the first request arrived** before dispatching the second. The server can actively withhold body completion until the test releases it.

### 2.3. Configure Clients Individually Per Timeout Under Test

A test isolating **read timeout** must set overall timeout **substantially longer** so call timeout does not mask it. Conversely, to prove **overall deadline** fires despite steady incoming bytes, set read timeout long enough and send a trickle body.

Never disable every unrelated timeout; bugs could hang the test suite forever. Keep a **finite watchdog** and identify root causes via exceptions, elapsed times, and server events.

## 3. MockWebServer: A Controllable Slow HTTP Server

**MockWebServer** is the test library in OkHttp's ecosystem. It runs a **real socket-backed HTTP server on loopback** and queues scripted responses. This differs starkly from mocking **`Call.execute()`**: real TCP connections and response reads take place.

Common MockWebServer 4.x APIs:

| API | Effect on response | Used to test |
| --- | --- | --- |
| **`enqueue(MockResponse)`** | Queues response for next request. | Multiple attempts, 503 then 200. |
| **`setHeadersDelay(time, unit)`** | Delays before sending response headers. | Header wait / read timeout. |
| **`setBodyDelay(time, unit)`** | Delays before sending response body. | Body read timeout after status arrives. |
| **`throttleBody(bytesPerPeriod, period, unit)`** | Caps body transmission speed. | Read gaps/slow progress, idle vs. total timeout. |
| **`takeRequest(timeout, unit)`** | Waits for and retrieves received request. | Confirms request actually reached server. |
| **`getRequestCount()`** | Count of requests recorded by server. | Confirms retries/cancellation didn't over-send. |
| **`server.url(path)`** | Builds URL for dynamically assigned port. | Avoids hardcoded test ports. |

**`setHeadersDelay`** and **`setBodyDelay`** simulate HTTP-layer slowness **after the socket connects**. They do not verify **DNS, TCP connect, or TLS handshake** timeouts.

### 3.1. Base Test Class Using JUnit 5 and OkHttp

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.io.IOException;
import java.util.concurrent.TimeUnit;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class OkHttpSlowServerTest {
    private MockWebServer server;

    @BeforeEach
    void start() throws IOException {
        server = new MockWebServer();
        server.start();
    }

    @AfterEach
    void stop() throws IOException {
        server.shutdown();
    }

    private Request request(String path) {
        return new Request.Builder()
                .url(server.url(path))
                .get()
                .build();
    }

    private OkHttpClient client(
            long readTimeoutMillis,
            long callTimeoutMillis) {
        return new OkHttpClient.Builder()
                .connectTimeout(500, TimeUnit.MILLISECONDS)
                .readTimeout(readTimeoutMillis, TimeUnit.MILLISECONDS)
                .callTimeout(callTimeoutMillis, TimeUnit.MILLISECONDS)
                .retryOnConnectionFailure(false)
                .build();
    }

    @Test
    void sanityCheckFastResponse() throws IOException {
        server.enqueue(new MockResponse().setBody("ok"));

        OkHttpClient client = client(500, 2_000);
        try (Response response = client.newCall(
                request("/fast")).execute()) {
            assertEquals(200, response.code());
            assertNotNull(response.body());
            assertEquals("ok", response.body().string());
        }

        assertEquals(1, server.getRequestCount());
    }
}
~~~

This is the **base test class**. Later test snippets are methods added to this class reusing **`request(...)`**, **`client(...)`**, and the started server. Create isolated clients/responses per test whenever you want to avoid connection-reuse interference from prior tests. MockWebServer must be in **test scope** with a compatible OkHttp version.

### 3.2. Why Disable Retries When Isolating One Phase?

**`retryOnConnectionFailure(false)`** reduces the risk of internal library retries skewing a single-phase timeout test. It does not disable **all** redirects or application-added retries. When testing retries explicitly, enable a controlled policy and count real requests.

Similarly, phase tests must target fixed loopback routes to avoid DNS, TLS, and production proxies. Never let system proxies intercept calls when measuring local mock server slowness.

## 4. Testing Delayed Response Headers

Goal: the server **received GET**, yet fails to send the status line and headers before the client's **read/response timeout** expires.

~~~java
@Test
void readTimeoutWhenHeadersArriveTooLate() {
    server.enqueue(new MockResponse()
            .setHeadersDelay(1_000, TimeUnit.MILLISECONDS)
            .setBody("ok"));

    OkHttpClient client = client(200, 3_000);

    long start = System.nanoTime();
    IOException error = assertThrows(
            IOException.class,
            () -> {
                try (Response response = client.newCall(
                        request("/headers-late")).execute()) {
                    if (response.body() != null) {
                        response.body().string();
                    }
                }
            });
    long elapsedMillis = TimeUnit.NANOSECONDS.toMillis(
            System.nanoTime() - start);

    assertNotNull(error);
    assertTrue(elapsedMillis >= 100);
    assertEquals(1, server.getRequestCount());
}
~~~

Expectations:

- Request reached the server; failure was not caused by a bad URL or failed TCP connect.
- Server **did not send HTTP status/headers on time**.
- Error triggered well before MockWebServer's scheduled 1,000 ms headers delivery.
- Catching **`IOException`** keeps the skeleton portable across versions; to assert read timeout specifically, inspect exception/cause per transport—commonly **`SocketTimeoutException`**.

Never assert exact `"failed in 200 ms ±1 ms"`; CI scheduling and OS jitter introduce variance. SLA latency validation uses sample distributions with realistic bounds, never millisecond-tight unit sleeps.

### 4.1. Negative Control: Raising Read Timeout Makes the Response Succeed

A valuable paired test:

~~~java
@Test
void laterHeadersSucceedIfReadBudgetIsSufficient()
        throws IOException {
    server.enqueue(new MockResponse()
            .setHeadersDelay(300, TimeUnit.MILLISECONDS)
            .setBody("ok"));

    OkHttpClient client = client(1_000, 3_000);
    try (Response response = client.newCall(
            request("/headers-late")).execute()) {
        assertEquals(200, response.code());
        assertEquals("ok", response.body().string());
    }
    assertEquals(1, server.getRequestCount());
}
~~~

Testing the **same route with different timeout thresholds** confirms your harness truly exercises header waiting rather than failing due to wrong URLs or stopped servers.

## 5. Testing Slow Response Body After Status Arrives

This scenario is easily missed when apps log only HTTP status. The server sends headers quickly yet delays the body:

~~~java
@Test
void bodyReadTimesOutAfterHeadersWereReceived()
        throws IOException {
    server.enqueue(new MockResponse()
            .setBodyDelay(1_000, TimeUnit.MILLISECONDS)
            .setBody("delayed-body"));

    OkHttpClient client = client(200, 3_000);

    // execute() typically returns once response headers arrive.
    try (Response response = client.newCall(
            request("/body-late")).execute()) {
        assertEquals(200, response.code());
        assertNotNull(response.body());

        assertThrows(IOException.class,
                () -> response.body().string());
    }
    assertEquals(1, server.getRequestCount());
}
~~~

What this test proves:

1. **HTTP status 200 already arrived**.
2. Body consumption failed because the server did not send data promptly.
3. **`try-with-resources`** still closes `Response` on error, preventing socket/lease leaks.

**A body read failure must never count as success merely because status was 200.** For JSON, partial bytes arriving before timeout leave invalid JSON. Never persist business records as "completed" if reading/validating the response failed.

### 5.1. Drip-Feed Bodies and Read Idle Timeouts

A server can send the body in tiny chunks:

~~~java
server.enqueue(new MockResponse()
        .setBody("abcdefghijklmnopqrstuvwxyz")
        .throttleBody(1, 400, TimeUnit.MILLISECONDS));
~~~

This sends very slowly per throttle settings. With a **150 ms** read timeout, a pause between bytes can fail the next read. With a **1,000 ms** read timeout, each incoming burst stays inside the inactivity limit even though the whole body takes many seconds.

Never assume **`throttleBody(1, 400 ms)`** guarantees every client read sees single bytes spaced exactly 400 ms apart; TCP buffering, kernel scheduling, and client implementations coalesce or split segments. For reliable tests, use larger bodies, read real streams, and maintain clear gaps between delays and timeouts.

### 5.2. Testing Call Timeout Even When Read Timeout Does Not Fire

A total **call timeout** governs the logical call in OkHttp; it can expire even when no single read pause is excessive.

~~~java
@Test
void callTimeoutStopsSlowWholeResponse() {
    server.enqueue(new MockResponse()
            .setBodyDelay(2_000, TimeUnit.MILLISECONDS)
            .setBody("eventually"));

    // Long read timeout, short call timeout.
    OkHttpClient client = client(3_000, 350);

    assertThrows(IOException.class, () -> {
        try (Response response = client.newCall(
                request("/call-deadline")).execute()) {
            if (response.body() != null) {
                response.body().string();
            }
        }
    });
    assertEquals(1, server.getRequestCount());
}
~~~

This separates **read timeout** from **call timeout**: read budget suffices to wait for the body, yet the whole call expires at 350 ms. To further demonstrate "body keeps making progress yet takes too long overall", combine **`throttleBody`** with gaps shorter than read timeout and total duration longer than call timeout.

### 5.3. HEAD, 204, and Bodyless Responses

For **`HEAD`** or **`204 No Content`**, clients must not wait for a body that semantically does not exist. When testing slow-body timeouts, choose a **GET returning 200 with real `Content-Length`/body** so bodyless-response rules don't interfere. When testing 204, confirm the client completes without awaiting body bytes.

## 6. Testing Request Cancellation While Server Holds Body

**Timeout** is a time policy. **Cancellation** is a caller signal indicating the result is no longer needed and work should stop. The two often interact yet are distinct:

- Callers may call **`cancel()`** before the deadline when users close screens.
- An expired deadline can trigger cancellation at the HTTP transport.
- Cancellation is **best effort**: the server may have received the body or committed data before the client stops waiting.
- Connections after cancellation may close or HTTP/2 streams may reset; socket reuse is never guaranteed.

### 6.1. Testing OkHttp Call.cancel()

JUnit 5 method extending the MockWebServer test class from section 3:

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import okhttp3.Call;
import okhttp3.mockwebserver.RecordedRequest;

@Test
void cancellationAbortsBodyReadAfterHeaders() throws Exception {
    server.enqueue(new MockResponse()
            .setBodyDelay(5, TimeUnit.SECONDS)
            .setBody("too late"));

    OkHttpClient client = client(8_000, 10_000);
    Call call = client.newCall(request("/cancel-after-headers"));
    CountDownLatch headersArrived = new CountDownLatch(1);
    ExecutorService executor = Executors.newSingleThreadExecutor();

    Future<String> reading = executor.submit(() -> {
        try (Response response = call.execute()) {
            headersArrived.countDown();
            return response.body().string();
        }
    });

    try {
        RecordedRequest received =
                server.takeRequest(2, TimeUnit.SECONDS);
        assertNotNull(received, "Server did not receive request");
        assertTrue(headersArrived.await(2, TimeUnit.SECONDS));

        call.cancel();

        ExecutionException error = assertThrows(
                ExecutionException.class,
                () -> reading.get(3, TimeUnit.SECONDS));
        assertTrue(error.getCause() instanceof IOException);
        assertTrue(call.isCanceled());
        assertEquals(1, server.getRequestCount());
    } finally {
        call.cancel();
        reading.cancel(true);
        executor.shutdownNow();
    }
}
~~~

**Test meaning:**

1. **`takeRequest`** proves the server received the request.
2. **`headersArrived`** proves **`Call.execute()` already returned `Response`** and the thread is reading the body.
3. **`call.cancel()`** signals cancellation while the body is incomplete.
4. The future fails with an I/O error due to request cancellation.
5. `Response` still closes via `try-with-resources` and the executor shuts down.

If failure occurred **before `headersArrived`**, the test failed at an earlier phase and would no longer prove "cancelling mid-body-read". Latches guarantee exact phase ordering unlike arbitrary `Thread.sleep` guesses.

### 6.2. Does Cancelling Before Send Guarantee Zero Side Effects?

No. **`cancel()`** can race with when the transport sends the request. Cancelling right after submit **might** preempt transmission, or it may already have been sent. Therefore:

- Tests should record **`server.getRequestCount()`** and arrival timestamps.
- Never assert "cancel succeeded means upstream definitely received nothing".
- For order-creation or payment POSTs, pair **idempotency keys** with lookup/reconciliation.
- Receiving HTTP **`504`** or a client timeout does not prove the upstream did not commit.

### 6.3. Cancelling While Waiting on Pool

When a request is pending acquisition and the caller cancels, the client should remove it from the wait queue and never send it once a connection frees. Tests should:

1. Have request 1 hold the connection.
2. Place request 2 in the acquire queue.
3. Have caller cancel request 2.
4. Complete request 1, freeing the connection.
5. Verify the server **never receives request 2 post-cancel** (outside controlled races).

Do not assert only that the Future/Mono reports cancelled; server request counts and pool signals provide essential proof.

## 7. JDK HttpClient: Request Timeout, Body Completion, and Future Cancellation

JDK **`java.net.http.HttpClient`** exposes **`connectTimeout`** on the client, **`timeout`** on `HttpRequest`, and **`send`/`sendAsync`**. Its timeout model differs from OkHttp and Apache HttpClient.

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofMillis(500))
        .build();

HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://api.example.com/v1/items"))
        .timeout(Duration.ofSeconds(2))
        .GET()
        .build();

HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());
~~~

**`HttpRequest.timeout`** is a request/response cap per the JDK contract, **not a read-idle timeout** identical to `OkHttp.readTimeout`. Exercise care with **`BodyHandlers.ofInputStream()`**: the call may hand back an `InputStream` before the body reaches EOF, requiring separate stream read deadlines, byte limits, and stream closure.

### 7.1. Testing Slow Headers with MockWebServer

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;
import java.net.http.HttpTimeoutException;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.TimeUnit;

@Test
void jdkRequestTimeoutOnSlowHeaders() throws Exception {
    server.enqueue(new MockResponse()
            .setHeadersDelay(1_000, TimeUnit.MILLISECONDS)
            .setBody("ok"));

    HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofMillis(500))
            .build();

    HttpRequest request = HttpRequest.newBuilder()
            .uri(server.url("/jdk-headers-late").uri())
            .timeout(Duration.ofMillis(200))
            .GET()
            .build();

    assertThrows(HttpTimeoutException.class, () ->
            client.send(request, HttpResponse.BodyHandlers.ofString()));
    assertEquals(1, server.getRequestCount());
}
~~~

**`HttpTimeoutException`** indicates request expiry; **`HttpConnectTimeoutException`** is the dedicated subclass for connect timeouts where applicable. Here loopback TCP connects fine and the server delays headers, **so this does not test `connectTimeout`**.

If JDK/OS/scheduler jitter varies exception subtypes, inspect causes and elapsed times before overly narrow assertions. Never raise production timeouts merely to soothe a flaky test.

### 7.2. BodyHandlers.ofString Differs from ofInputStream

~~~java
HttpResponse<String> fullBody = client.send(
        request, HttpResponse.BodyHandlers.ofString());

// This is a separate HTTP call; caller owns the body stream.
HttpResponse<java.io.InputStream> streaming = client.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

try (java.io.InputStream body = streaming.body()) {
    byte[] chunk = new byte[8192];
    while (body.read(chunk) != -1) {
        // Process within byte/time caps and stream out.
    }
}
~~~

These are **two separate HTTP calls**, not two views of one response. When testing body-stream timeouts, actually consume **`InputStream.read()`**, because merely checking that `send` returned `Response` misses delayed bodies. Add size limits and overall deadlines for untrusted upstreams.

### 7.3. Cancelling sendAsync via CompletableFuture

~~~java
import java.net.http.HttpResponse;
import java.util.concurrent.CompletableFuture;

CompletableFuture<HttpResponse<String>> future =
        client.sendAsync(request, HttpResponse.BodyHandlers.ofString());

// When caller no longer needs result:
boolean cancellationRequested = future.cancel(true);
~~~

Per JDK HttpClient contracts, cancelling the `CompletableFuture` returned by **`sendAsync`** may attempt to abort the in-flight exchange. This is **best effort**; it guarantees neither unsent requests nor absence of server side effects. Tests should track whether the server received the request, uploaded bytes, and response state.

### 7.4. Thread Interruption During Synchronous send

**`HttpClient.send`** can throw **`InterruptedException`** and attempt to cancel the exchange. Code must preserve the interrupt flag:

~~~java
try {
    HttpResponse<String> result =
            client.send(request, HttpResponse.BodyHandlers.ofString());
    handleResult(result);
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    throw new IllegalStateException("HTTP call interrupted", ex);
}
~~~

**`handleResult`** is an illustrative business method. Never swallow interrupts and silently retry POST. Even when interrupted, upstream may have received and executed the write.

## 8. Spring RestClient/RestTemplate: Testing Read Timeouts at the Request Factory

In Spring synchronous clients, HTTP timeouts live on **`ClientHttpRequestFactory`** and the underlying transport. **`MockRestServiceServer`** works well for URIs, headers, status handlers, and JSON mapping, yet **uses no real TCP sockets**, so it cannot verify network connection or read waits.

### 8.1. RestClient with SimpleClientHttpRequestFactory

~~~java
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

SimpleClientHttpRequestFactory factory =
        new SimpleClientHttpRequestFactory();
factory.setConnectTimeout(500);
factory.setReadTimeout(200);

RestClient restClient = RestClient.builder()
        .requestFactory(factory)
        .build();
~~~

Suitable for basic HTTP GETs. Factories built on legacy JDK HTTP stacks limit methods like PATCH; when deep pooling or another transport is required, choose a factory like **`HttpComponentsClientHttpRequestFactory`**.

### 8.2. Testing Slow Headers with RestClient Over Sockets

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;
import java.util.concurrent.TimeUnit;
import org.springframework.web.client.ResourceAccessException;

@Test
void restClientReportsReadTimeoutFromTransport() {
    server.enqueue(new MockResponse()
            .setHeadersDelay(1_000, TimeUnit.MILLISECONDS)
            .setBody("ok"));

    SimpleClientHttpRequestFactory factory =
            new SimpleClientHttpRequestFactory();
    factory.setConnectTimeout(500);
    factory.setReadTimeout(200);

    RestClient client = RestClient.builder()
            .requestFactory(factory)
            .build();

    assertThrows(ResourceAccessException.class,
            () -> client.get()
                    .uri(server.url("/restclient-slow").toString())
                    .retrieve()
                    .body(String.class));
    assertEquals(1, server.getRequestCount());
}
~~~

Transport failures typically wrap into **`ResourceAccessException`** in RestClient, distinct from **`HttpClientErrorException`/`HttpServerErrorException`** when an HTTP error response arrived. With other request factories, inspect your runtime's cause chain. **Never fabricate HTTP 503 when no response arrived**.

### 8.3. Apache HttpClient 5 Has Distinct Phases

When RestClient/RestTemplate uses **`HttpComponentsClientHttpRequestFactory`** backed by Apache HttpClient 5:

| Limit | Common config layer | Appropriate test |
| --- | --- | --- |
| **Connection request timeout** | Apache `RequestConfig`, waiting for pool connection. | Pool max 1, hold first request, second request waits. |
| **Connect timeout** | `ConnectionConfig`/connection manager or version transport API. | Dropped TCP connect, not delayed headers. |
| **Response timeout** | Apache `RequestConfig` or compatible config. | Server delays response headers/body. |
| **Overall deadline** | Gateway/retry orchestration. | Multiple attempts/backoff exceeding deadline together. |

Simply mocking **HTTP 503** in `MockRestServiceServer` **misses** Apache pool acquisition timeouts, connect timeouts, and TLS handshakes. Network tests require real servers/sockets and your actual production request factory.

## 9. Spring WebClient and Reactor Netty: responseTimeout Differs from Mono.timeout

Spring WebClient can use **`Reactor Netty HttpClient`** as its connector. Keep two timing layers distinct:

- **`HttpClient.responseTimeout(...)`**: transport-layer wait/read response cap per Reactor Netty.
- **`Mono.timeout(...)`** or pipeline deadline: caps the publisher from subscription onward, depending on operator placement.

~~~java
import java.time.Duration;
import io.netty.channel.ChannelOption;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;

HttpClient transport = HttpClient.create()
        .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 500)
        .responseTimeout(Duration.ofMillis(200));

WebClient webClient = WebClient.builder()
        .clientConnector(new ReactorClientHttpConnector(transport))
        .build();
~~~

### 9.1. Using MockWebServer to Test Late Headers

~~~java
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import reactor.test.StepVerifier;

@Test
void webClientTimesOutWaitingForHeaders() {
    server.enqueue(new MockResponse()
            .setHeadersDelay(1_000, TimeUnit.MILLISECONDS)
            .setBody("ok"));

    HttpClient transport = HttpClient.create()
            .responseTimeout(Duration.ofMillis(200));

    WebClient client = WebClient.builder()
            .clientConnector(new ReactorClientHttpConnector(transport))
            .build();

    StepVerifier.create(
            client.get()
                    .uri(server.url("/reactive-headers-late").toString())
                    .retrieve()
                    .bodyToMono(String.class))
            .expectError()
            .verify(Duration.ofSeconds(3));

    assertEquals(1, server.getRequestCount());
}
~~~

**`StepVerifier`** confirms the publisher emits `onError`. To assert exact subtypes, use **`expectErrorSatisfies`** and check exception/cause for your Reactor Netty version; WebClient can wrap Netty read timeouts. Never assume every timeout surfaces as an OkHttp-style class directly.

### 9.2. Mono.timeout Is a Publisher Deadline

~~~java
import reactor.core.publisher.Mono;

Mono<String> bounded = webClient.get()
        .uri(server.url("/slow").toString())
        .retrieve()
        .bodyToMono(String.class)
        .timeout(Duration.ofSeconds(2));
~~~

**`Mono.timeout(2s)`** cancels the subscription if the publisher fails to finish within 2 seconds of subscription. Even if upstream sends chunks fast enough to prevent **`responseTimeout`**, the overall deadline still stops the request.

With retries:

~~~java
Mono<String> result = webClient.get()
        .uri(server.url("/unstable").toString())
        .retrieve()
        .bodyToMono(String.class)
        .retryWhen(retryPolicy)
        .timeout(Duration.ofSeconds(3));
~~~

**`retryPolicy`** is an application-defined Reactor `Retry`. Placing `timeout` **after `retryWhen`** caps the full attempt chain and backoff. Placing it before `retryWhen` starts a fresh timeout on each retry, potentially blowing past the SLA.

### 9.3. Cancellation from Reactive Pipelines

When downstream cancels or **`timeout`** errors, cancellation propagates to the HTTP source. Never treat that as proof the server halted work. Tests should:

1. Confirm the server received the request.
2. Keep the response body incomplete.
3. Cancel the subscription or let `Mono.timeout` expire.
4. Verify the pool/connection returns to usable state if applicable, or the socket closes.
5. Count real HTTP requests received to spot retry/cancel races.

Never retain **`DataBuffer`** beyond its valid lifecycle, never **`collectList()`** an infinite `Flux`, and avoid blocking I/O on Netty event loops.

## 10. Pool Acquire Timeout: Cannot Be Simulated with Header Delay Alone

To test **`pendingAcquireTimeout`**, the server must actively occupy the **first connection** so the second request cannot obtain one. Configure **`ConnectionProvider.maxConnections(1)`**, **`pendingAcquireMaxCount(1)`**, **`pendingAcquireTimeout(150ms)`**, and HTTP/1.1.

### 10.1. Simulating Reactor Netty Pool Saturation

Example using the running MockWebServer and real WebClient connector:

~~~java
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.Disposable;
import reactor.netty.http.HttpProtocol;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;
import reactor.test.StepVerifier;

@Test
void pendingAcquireTimesOutWhileFirstBodyIsHeld()
        throws Exception {
    server.enqueue(new MockResponse()
            .setBodyDelay(5, TimeUnit.SECONDS)
            .setBody("first-late"));
    server.enqueue(new MockResponse().setBody("second"));

    ConnectionProvider provider =
            ConnectionProvider.builder("phase-test")
                    .maxConnections(1)
                    .pendingAcquireMaxCount(1)
                    .pendingAcquireTimeout(
                            Duration.ofMillis(150))
                    .build();

    Disposable first = null;
    try {
        HttpClient transport = HttpClient.create(provider)
                .protocol(HttpProtocol.HTTP11);
        WebClient client = WebClient.builder()
                .clientConnector(
                        new ReactorClientHttpConnector(transport))
                .build();

        first = client.get()
                .uri(server.url("/first").toString())
                .retrieve()
                .bodyToMono(String.class)
                .subscribe(value -> {}, error -> {});

        assertNotNull(server.takeRequest(2, TimeUnit.SECONDS));

        StepVerifier.create(client.get()
                        .uri(server.url("/second").toString())
                        .retrieve()
                        .bodyToMono(String.class))
                .expectError()
                .verify(Duration.ofSeconds(3));

        // Second request must not be sent while pool is busy.
        assertEquals(1, server.getRequestCount());
    } finally {
        if (first != null) {
            first.dispose();
        }
        provider.dispose();
    }
}
~~~

**What this proves:** the first request reached the server and is reading a delayed body; the pool allows only one connection; the second request cannot acquire a connection within 150 ms. This is a **local acquisition error**, not an upstream HTTP 503.

For precision and anti-flakiness in larger suites, beyond counting requests:

- Measure **pending connections / pending acquires** on the provider.
- Assert the **cause** is acquisition timeout per your Reactor Netty version, not just a broad `expectError()`.
- Verify the first response holds its lease post-headers using latches/metrics.
- After cancelling the first request, send another request verifying pool recovery; never reuse a disposed provider.
- Use dynamic ports, HTTP/1.1, and disable auto-retries/redirects when verifying exact request counts.

### 10.2. Apache HttpClient 5: Connection Request Timeout

Apache uses **`PoolingHttpClientConnectionManager`** and **`connectionRequestTimeout`**:

~~~java
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.util.Timeout;

var pool = PoolingHttpClientConnectionManagerBuilder.create()
        .setMaxConnTotal(1)
        .setMaxConnPerRoute(1)
        .build();

RequestConfig config = RequestConfig.custom()
        .setConnectionRequestTimeout(
                Timeout.ofMilliseconds(200))
        .setResponseTimeout(Timeout.ofSeconds(5))
        .build();

CloseableHttpClient apache = HttpClients.custom()
        .setConnectionManager(pool)
        .setDefaultRequestConfig(config)
        .build();
~~~

Test steps:

1. HTTP/1.1 server accepts request A and holds the body over 200 ms.
2. Request A occupies the connection; ensure wrappers do not read/close the body prematurely.
3. Send request B to the **same route** using the same Apache client.
4. B fails on lease wait expiration (check version-specific exception/cause); **server never receives B**.
5. Close response A, send request C, and verify pool recovery.
6. Close Apache client and server in teardown so connections never leak across tests.

Raising **`maxConnTotal`** does not relieve **`maxConnPerRoute`** saturation if per-route remains 1. If a shared manager targets multiple hosts, ensure A and B hit the **same route** so B actually waits on the pool.

### 10.3. Why Mock-Only Testcontainers/WireMock Setups Fall Short

Mocking an HTTP response without real sockets/pools **cannot** verify acquire timeouts. **MockWebServer, WireMock, or Reactor Netty HttpServer over real sockets** can, provided your real production request factory/connector is wired in. Adding proxy containers, network fault injectors, or service meshes lets tests also measure DNS, TLS, and socket stalls; never confuse an in-memory mock exchange with network simulation.

## 11. DNS, TCP Connect, and TLS Handshake: Test Below HTTP

This is the single most important rule for stage-by-stage testing: **an HTTP server that started and delays headers has usually already finished TCP connect**. Thus, header-delay tests never prove TCP connect timeouts.

### 11.1. Slow DNS Resolution

DNS happens **before knowing where TCP should connect**. A MockWebServer giving a loopback URL cannot slow down the client's resolver. Appropriate techniques:

- Custom fake DNS resolver injected into the HTTP client, if supported by the library.
- Isolated test DNS proxy/resolver that stalls or drops DNS responses.
- Network namespace/container with a mock DNS server or controlled fault injection.
- Unit tests targeting deadline/cancellation inside your gateway's resolver abstraction.

**Never rely on a nonexistent Internet domain** to claim DNS timeout. `NXDOMAIN` arrives rapidly, while OS and corporate resolver caches make timings unstable.

### 11.2. TCP Connect Timeout: Avoid the "Slow Server Accept" Trap

A test server that is **already listening** yet delays **`accept()`** does not guarantee a client TCP connect timeout: the kernel TCP backlog can complete **SYN/SYN-ACK/ACK** before the application calls `accept()`. Hence:

- **Server accepts connection then sends no HTTP headers** tests **response wait**, not TCP connect.
- **Server binds port without calling `accept()` promptly** does not reliably trigger connect timeout.
- **Unbound port** usually causes fast **connection refused**, not timeout.
- **"Nonexistent" IP address** may yield immediate network unreachable/refused depending on routers.

To reproduce connect timeout, use an isolated network environment capable of **dropping SYN/packets**, such as firewall rules inside an isolated container/network namespace or a network fault injector holding the connect phase. Never alter corporate or dev-host firewalls just for tests, and always clean up rules.

### 11.3. TLS Handshake Timeout: TCP Succeeds While TLS Stalls

An HTTPS client needs TCP first, then exchanges **TLS ClientHello/ServerHello/certificate/finished**. To test handshake stalls, use a raw TCP server:

1. Bind a **`ServerSocket`** on loopback and accept the TCP connection.
2. Send zero TLS handshake bytes for longer than the tested timeout.
3. Call the HTTPS client against that exact host/port.
4. Confirm TCP connect succeeded while TLS handshake or overall deadline fired.
5. Close sockets and server threads in `finally`.

If the HTTP client has a **dedicated TLS handshake timeout**, set it specifically to verify that error class. If it has only an **overall call timeout**, the test verifies total deadline stopped the handshake stall—**not a dedicated TLS timeout**.

A TLS server presenting an **untrusted** certificate triggers a fast certificate verification error, **not a handshake timeout**. Never disable hostname verification or install trust-all trusts to turn a certificate test into a "timeout test".

### 11.4. Toxiproxy and Fault-Injection Tools

Test network proxies can control latency, bandwidth, timeouts, and connection drops; however, **not every proxy feature simulates TCP SYN drops**. A proxy accepting TCP and forwarding nothing stalls the **TLS/HTTP phase**, not connect timeout.

Clearly note proxy placement:

~~~text
Client --TCP connect--> Fault-injection proxy --TCP--> Upstream
             |                               |
       Connect to proxy               Delay to upstream
~~~

If the client connects to the proxy cleanly and the proxy stalls afterward, the observed timeout differs from client socket connect timeout. Test reports must record **which hop stalled** and **which socket finished connecting**.

## 12. Slow Body Upload: Testing Write Timeouts Requires Backpressure Control

Uploads differ from downloads. When sending large POST/PUT bodies, **write timeout** or overall deadline can fire if the receiver consumes request bodies too slowly. A server that merely pauses before replying **does not simulate a write stall**, because the client may have finished uploading and moved into response wait.

### 12.1. Why "Server Doesn't Read Body" Doesn't Always Trigger Write Timeout

TCP kernels maintain receive buffers. If a payload fits in available buffer space, the client can push the entire request body into the socket **without the server app reading a single byte**, turning the rest into a slow response wait.

To test write timeouts properly:

1. Run a TCP/HTTP server that **actively stops or throttles reading the request body**, not just delaying its response.
2. Send a payload large enough—streamed or generated deterministically—to exceed socket buffers.
3. Shrink send/receive buffers in the test environment if possible instead of relying on uncontrolled kernel defaults.
4. Set **write timeout shorter** than the server's non-reading pause, and **call deadline longer** so it doesn't mask it.
5. Observe bytes actually received by the server and client write progress.
6. Assert failure **during upload**, not a generic error when response arrives late.

### 12.2. OkHttp writeTimeout and callTimeout

~~~java
import java.util.concurrent.TimeUnit;
import okhttp3.OkHttpClient;

OkHttpClient uploadClient = new OkHttpClient.Builder()
        .connectTimeout(500, TimeUnit.MILLISECONDS)
        .writeTimeout(250, TimeUnit.MILLISECONDS)
        .readTimeout(3_000, TimeUnit.MILLISECONDS)
        .callTimeout(5_000, TimeUnit.MILLISECONDS)
        .build();
~~~

**`writeTimeout`** guards transport write operations; **`callTimeout`** caps the whole call. Do not set `writeTimeout=250ms`, send a 20-byte body, and expect guaranteed timeouts merely because the server app didn't read it. Ensure the server creates **genuine socket write backpressure**.

When streaming **`RequestBody`** from a slow source, distinguish:

- Data producer lags due to CPU/disk or application callbacks.
- TCP write blocked because peer stopped reading.
- Server read the whole request yet sent no response.

All three look like "slow POST", yet require different timeouts and fixes.

### 12.3. Expect: 100-continue Adds a Separate Wait Phase

Requests carrying **`Expect: 100-continue`** may wait for **`100 Continue`** before transmitting the body. If the server lags here, you cannot diagnose a write stall or network upload stall; the client is honoring the HTTP handshake.

When testing `Expect: 100-continue` endpoints, verify:

1. Did the client send request headers?
2. Did the server send `100 Continue` or a final status?
3. Did the client begin sending the body?
4. In which wait phase did the timeout fire?

Never test upload timeouts with a server withholding body permission and label the outcome "TCP write timeout".

## 13. Mid-Stream Truncated Responses: Not a Timeout Yet Easily Confused

Not every incomplete response is a timeout. The server may close the connection after sending part of the body:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 100

{"id":"SKU-42"
~~~

The response declares **100 bytes** yet sends a fragment and closes. Clients encounter **`EOFException`, `ProtocolException`, connection reset**, or decode failures depending on transport and detection timing—rather than timeouts.

**Test these two scenarios separately:**

| Scenario | What server does | Expected error |
| --- | --- | --- |
| **Body stall** | Holds connection open while stopping bytes. | Read/response timeout or overall deadline. |
| **Body truncated** | Sends fewer bytes than `Content-Length` then closes socket. | Body/protocol/I/O error; not automatically a timeout. |
| **Malformed JSON** | Sends full HTTP body with invalid JSON syntax. | Decode/contract error; not necessarily a network failure. |
| **Connection reset** | Abruptly closes via TCP RST. | I/O reset, either pre- or post-headers. |
| **Unterminated chunked response** | Sends some chunks without the terminating chunk. | May wait until timeout. |

If a system logs `"HTTP 200 success"` upon seeing status alone, a truncated response slips through as valid despite missing data. At the business layer, mark completion **only after reading and validating the full body**, or per an explicit streaming completion protocol.

### 13.1. When Can a Failed Body Be Retried?

A GET fetching an immutable representation can retry within retry budgets. However:

- Order/payment POSTs: upstream may already have committed.
- Event streams: retries may replay processed events; use checkpoints/cursors.
- Range downloads: verify **`ETag`**, **`Content-Range`**, and checksums before appending fragments.
- Multipart uploads: require server-supported resume/idempotency protocols.

**Retrying is never the default response whenever a body arrives incomplete.**

## 14. Testing Retries and Overall Deadlines Across Multiple Slow Responses

A single-attempt timeout test is insufficient when the app uses retries/backoff. For example, 2-second response timeouts across up to three attempts with 500 ms waits can exceed 7 seconds without a business deadline:

~~~text
Attempt #1: wait 2.0 s -> timeout
Backoff #1: 0.5 s
Attempt #2: wait 2.0 s -> timeout
Backoff #2: 0.5 s
Attempt #3: wait 2.0 s -> timeout
Total: 7.0 s (excluding pool/connect/deserialization)
~~~

Under a 3-second SLA, enforce a **3-second overall deadline** and drop attempts/backoffs that no longer fit. Never grant a fresh 3-second deadline per retry thinking the caller is protected.

### 14.1. MockWebServer Can Enqueue Status Sequences

~~~java
server.enqueue(new MockResponse()
        .setResponseCode(503)
        .addHeader("Retry-After", "1"));
server.enqueue(new MockResponse()
        .setResponseCode(503)
        .addHeader("Retry-After", "1"));
server.enqueue(new MockResponse()
        .setResponseCode(200)
        .setBody("ok"));
~~~

This scripts server responses for **three requests**, not automatic client retry code. The client/gateway needs its own retry policy. Assert:

1. Attempt counts stay within caps.
2. Retries occur only for permitted methods, exceptions, and statuses.
3. **`Retry-After: 1`** is honored rather than firing the next request immediately.
4. Overall deadline cuts off the chain after one or two attempts if needed.
5. Request bodies are replayable when retries resend payloads.
6. Once the logical call finishes or cancels, zero background attempts continue.

### 14.2. Testing Both Formats of Retry-After

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 3
~~~

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: Tue, 15 Nov 1994 08:12:31 GMT
~~~

**`Retry-After`** can be a non-negative integer second count or an HTTP-date. For dates, test parsers using a **fixed `Clock`/`Instant`** rather than system time. A common retry-delay formula is:

\[
\text{delay}=\max(\text{jittered backoff},\ \text{valid Retry-After})
\]

If `Retry-After` demands waiting 3 seconds while only 500 ms remain on the logical deadline, stop retrying (or hand off to a durable deferred job if business rules allow). Never truncate the hint down to 100 ms to resend early and chase the SLA.

### 14.3. Testing Against Unintended Retries When Responses Drop

A POST may execute upstream before the response resets. If a gateway retries POST without idempotency, it risks duplicate orders or payments.

Tests should run a mock server with a **side-effect counter**:

1. Receive POST, increment counter, and store idempotency key/body digest.
2. Intentionally close the connection before the client gets a complete response.
3. Observe whether the client auto-resends POST.
4. If retried, verify server deduplication **creates zero secondary side effects** per contract.
5. If idempotency cannot be ensured, the gateway must return an **uncertain outcome** state and reconcile.

**Never use 504 or timeouts as proof the server left the request unprocessed.**

### 14.4. Virtual Time vs. Network I/O

**`StepVerifier.withVirtualTime`** excels at testing pure Reactor time operators like **`delayElements`**, **`timeout`** on synthetic sources, or backoff logic. Yet socket-backed HTTP servers, Netty event loops, and OS kernels run in **wall-clock real time**. Never assume virtual time fast-forwards TCP/TLS/response waits in real integration tests.

Sound strategy:

- **Unit test** retry policies and deadline parsers with fake Clocks or virtual schedulers.
- **Integration test** over sockets for response stalls, cancellations, pool acquires, and transport timeouts.
- **Load/chaos test** in isolated environments for network faults, DNS, proxies, TLS, and heavy traffic.

## 15. Measuring Each Phase and Proving the Right Timeout Fired

A test throwing an exception after 200 ms does not prove which stage failed. Pair **client instrumentation** with server events whenever possible.

### 15.1. OkHttp EventListener

OkHttp's **`EventListener`** captures call milestones. Key callbacks include:

| Callback | Meaning |
| --- | --- |
| **`dnsStart / dnsEnd`** | Start/end of DNS lookup. |
| **`connectStart / connectEnd / connectFailed`** | TCP connection setup and outcome. |
| **`secureConnectStart / secureConnectEnd`** | HTTPS TLS handshake milestones. |
| **`connectionAcquired / connectionReleased`** | Call borrows/returns a connection per OkHttp events. |
| **`requestHeadersStart / requestHeadersEnd`** | Sending request headers. |
| **`requestBodyStart / requestBodyEnd`** | Uploading request body if present. |
| **`responseHeadersStart / responseHeadersEnd`** | Reading response headers. |
| **`responseBodyStart / responseBodyEnd`** | Reading response body. |
| **`callEnd / callFailed`** | Call completed or failed. |

**Not every callback fires on every call**: reused connections skip `connectStart`; bodyless requests skip body events; early failures never reach `responseHeadersStart`. Measure intervals with **`System.nanoTime()`** and never log full URLs, Authorization headers, or sensitive payloads.

### 15.2. Which Events Prove Each Scenario?

| Scenario | Key evidence |
| --- | --- |
| **Headers delay** | Server received request; client sent request headers; no response headers received before expiry. |
| **Body delay** | Client received response headers/status; no `responseBodyEnd`; error during body read. |
| **Connect timeout** | No `connectEnd`; matching `connectFailed`/cause; server received zero requests. |
| **TLS stall** | TCP connect succeeded; `secureConnectStart` fired; handshake never completed. |
| **Acquire timeout** | Request entered pending queue; no `connectionAcquired` for that request; server received zero requests. |
| **Upload stall** | Headers sent cleanly; no `requestBodyEnd`; socket write blocked/matching cause. |
| **Cancellation** | Caller signaled cancel; `callFailed` or terminal signal arrived; no infinite stream/lease retention. |
| **Overall deadline** | Multi-attempt total halted at deadline; zero retries after deadline expiry. |

In Reactor Netty, track **active/idle/pending connections**, **pending acquisition time**, **response time**, and pipeline/callback logs as needed. Exact metric/cause names depend on version. In Apache HttpClient, use pool manager stats and controlled transport logging.

### 15.3. Never Infer Timeout Type from Elapsed Time Alone

For instance, a test finishing after 200 ms could result from:

- A 200 ms read timeout.
- A 200 ms call timeout.
- A 200 ms pool acquire timeout.
- A test watchdog interrupting at 200 ms.
- The server closing the connection early around 200 ms.

Always **check exceptions and phase evidence** instead of declaring "test passed because it finished under 1 second". Similarly, an HTTP 503 arriving in 200 ms is not a timeout—it is an error HTTP status.

## 16. Targeted Test Matrix for Network Scenarios

| # | Scenario | Server/transport setup | Evidence and expected result |
| --- | --- | --- | --- |
| 1 | Fast GET | MockWebServer returns 200 immediately. | Full body read, no timeout, 1 request. |
| 2 | Headers slower than read timeout | `setHeadersDelay` exceeds threshold. | Server gets request; client errors before headers. |
| 3 | Slow headers within budget | `setHeadersDelay` shorter than threshold. | Response succeeds; negative control. |
| 4 | Slow body start | `setBodyDelay` exceeds read timeout. | Status 200 seen, body read fails, `Response` closed. |
| 5 | Trickle body with huge gaps | `throttleBody` sends tiny bytes with large gaps. | Read timeout during body read. |
| 6 | Steady trickle running very long | Gaps under read timeout, total over call deadline. | Overall timeout fires; no hang. |
| 7 | Truncated body | Server sends less than `Content-Length` then closes. | I/O/protocol/decode error; never treated as success. |
| 8 | Connection reset | Server sends TCP RST mid-body. | Distinctly classified I/O error. |
| 9 | Bodyless HEAD/204 | Server obeys bodyless semantics. | Client does not hang awaiting nonexistent body. |
| 10 | Pool max=1, request A holds body | B targets same route while A is busy. | B pends, hits acquire timeout; server never sees B. |
| 11 | Full pending queue | Callers exceed `pendingMax`. | Fail fast; no unbounded queueing. |
| 12 | Cancel while pending | Cancel B before A releases. | B never hits server once connection frees. |
| 13 | Cancel mid-body-read | Status arrived, long `bodyDelay`. | Caller gets cancel/error; stream cleaned up. |
| 14 | Dropped TCP connect | Isolated network drops SYN. | Connect timeout; zero HTTP requests sent. |
| 15 | Unbound TCP port | Connect to refused port. | Fast connection refused; distinct from connect timeout. |
| 16 | Slow DNS resolution | Mock resolver / DNS injector. | Resolver/deadline timeout properly classified. |
| 17 | TLS handshake stall | Raw TCP peer stalls TLS. | TCP succeeds; TLS/deadline times out. |
| 18 | Invalid certificate | TLS peer serves untrusted cert. | Certificate validation error, not timeout. |
| 19 | Upload body backpressure | Slow-reading server + large payload. | Write/upload timeout; inspect received bytes. |
| 20 | Waiting on `100 Continue` | Controlled delay on interim response. | Separate continue wait from network write stall. |
| 21 | 429 with `Retry-After` | Enqueue 429 then 200. | No retry before hint; never breaches deadline. |
| 22 | 503 then success | Enqueue 503, 503, 200. | Attempt/budget honored; no retry storm. |
| 23 | POST committed then response lost | Server records side effect then closes. | Retries avoid duplicate data; requires idempotency. |
| 24 | Redirect to slow/other host | Mock server returns `Location`. | Per-hop policy and timeout/deadline checked. |
| 25 | HTTP/2 multiplexing | HTTP/2 server with stream delays. | Stream count != connection count; avoid HTTP/1.1 pool assumptions. |
| 26 | Caller interrupted | Interrupt thread running sync client. | Interrupt flag preserved; no assumed server rollback. |
| 27 | Application shutdown | Stop context with active in-flight calls. | Pools/threads clean up after owned work stops. |

A minimal suite need not implement all 27 cases at once. Prioritize phases actually exposed in production clients/transports, yet **never skip body stalls, pool pressure, cancellation, and overall deadlines** merely because a header-delay test passed.

## 17. Preventing Flaky CI Tests and Protecting Test Environments

Slow-network tests easily flake without discipline. Follow these rules:

### 17.1. Use Dynamic Ports and Loopback

Call **`server.start()`** and use **`server.url(...)`**, or bind port `0` in Reactor Netty and read the assigned port. Never hardcode `8080`/`9090`, which frequently collide in CI. Use loopback so tests never depend on external Internet services, proxies, or corporate firewalls.

### 17.2. Separate Client Timeouts from Test Timeouts

Tests should define:

- **Client stage timeout**: e.g., 200 ms to exercise read timeout.
- **Overall call timeout**: e.g., 3 seconds to guard the full call.
- **Test watchdog**: e.g., 5 seconds to stop broken tests from hanging.

A test watchdog **never proves the HTTP client timed out correctly** if it is the layer killing the test. Inspect exception classes, causes, and timings to confirm the intended threshold fired.

### 17.3. Avoid Tight Timing Assertions

Never assert `"failed in exactly 200 ±1 ms"`. Keep wide separation between delays and timeouts, and measure wait intervals via a **monotonic clock**. Benchmarking p99 latency belongs to multi-sample performance suites, not unit sleep checks.

### 17.4. Clean Up Every Resource on Failure Paths

In `@AfterEach`/`finally`, release:

- **`MockWebServer.shutdown()`**, Reactor Netty **`server.disposeNow()`**.
- **`Response`/`ResponseBody`/`InputStream`** from synchronous calls.
- Active subscriptions/Calls/Futures; issue cancel then shut down test executors.
- Test-created **`ConnectionProvider.dispose()`** or Apache `CloseableHttpClient.close()`.
- Sockets/TCP proxies/namespaces and fault-injection firewall rules.
- Temporary files from streaming downloads.

Never dispose global resources or Spring-bean pools shared across other tests. If tests share a Spring context pool, coordinate lifecycles via test context hooks so parallel tests never interfere.

### 17.5. Isolate Scenarios to Avoid False Conclusions

When testing header delays, avoid enabling an overly short `pendingAcquireTimeout` on a saturated pool. When testing acquire timeouts, avoid HTTP/2 if assuming one connection serves one request. When testing TLS handshakes, avoid untrusted certs that fail before the stall.

When a test fails unexpectedly, inspect **what the server actually received and sent** instead of blindly bumping test timeouts to 30 seconds.

### 17.6. Symptom-Driven Diagnostics

| Symptom | Causes to check |
| --- | --- |
| Slow-header test returns 200 before timeout | Client uses different timeout config, different route, or header delay wasn't applied. |
| Body-delay test never fails | Test read status only without consuming body, or read timeout exceeded delay. |
| Acquire-timeout test shows server received both A and B | A released early, HTTP/2 multiplexed, wrong pool used, or different routes. |
| Connect-timeout test immediately returns refused | TCP port unbound rather than dropping packets. |
| TLS-timeout test throws `SSLHandshakeException` early | Certificate/protocol mismatch rather than TLS stall. |
| Write-timeout test succeeds | Payload too small, absorbed by OS buffers, or server kept reading. |
| Future cancelled yet server persisted data | Cancellation arrived after request hit server; valid behavior. |
| CI fails only under parallel runs | Shared pools/ports/globals, CPU contention, or overly tight timing margins. |
| HTTP 503 appears when test expected timeout | Upstream/mock actually returned status; separate HTTP errors from local timeouts. |

## 18. Checklist for Building Valuable Timeout Tests

1. **Draw the HTTP call timeline** and pick the target delay phase before writing code.
2. **Separate HTTP response timeouts from connect/pool/TLS timeouts**; never use delayed headers to prove TCP connect timeouts.
3. **Use socket-backed mock servers** for header delays, body delays, trickle bodies, and connection resets.
4. **Use raw TCP/TLS or isolated networks** for DNS, SYN drops, TLS handshake stalls, or upload backpressure.
5. **Configure stage timeouts and overall deadlines separately**; never let test watchdogs mask client bugs.
6. **Synchronize with latches/events**, never `sleep` guessing when requests reached the server.
7. **Assert server request counts** to spot retries, cancel races, and unintended dispatches.
8. **Consume response bodies in tests** verifying body timeouts; status 200 is not enough.
9. **Close streams/responses and cancel Futures/subscriptions** across all branches.
10. **Never treat cancellation as rollback**; POSTs require idempotency or reconciliation.
11. **Test real pool saturation** with small max connections, pending queues, and explicit acquire timeouts.
12. **Classify exceptions/causes by transport**, never faking HTTP 408/504 for local failures.
13. **Test retry budgets and `Retry-After`** against overall deadlines and observable attempt counts.
14. **Separate HTTP/1.1 and HTTP/2** whenever assuming one connection per request.
15. **Keep CI runs stable**: dynamic ports, loopback, wide timing margins, watchdogs, and cleanup.
16. **Never use trust-all TLS or production firewall edits** for network tests; keep fault injection isolated and reversible.
17. **Record phase-specific metrics**: pool acquire, connect/TLS, response headers/body, logical duration, and error kind.
18. **Include negative controls**, e.g., raising read timeout high enough makes the same delayed response pass.

### Self-Check Questions

1. A server waits 1 second before sending its status line; does that test connect timeout or response header wait?
2. Why does a 200 response not guarantee the client finished downloading the body?
3. If a server sends one byte every 100 ms for 10 seconds, how do a 500 ms read timeout and a 2-second overall deadline differ?
4. Why does a slow-accepting HTTP server fail to guarantee TCP connect timeouts?
5. Why might sending a 20-byte payload to a server that never reads the request body still not trigger write timeout?
6. With pool max=1 yet HTTP/2 enabled, must a second request necessarily pend?
7. If a client cancels a POST after the request reached the server, can we conclude the transaction rolled back?
8. In WebClient, why does placing `timeout` after `retryWhen` mean something different from placing it before?
9. Can tests using `MockRestServiceServer` verify real DNS failures or TLS handshake timeouts?
10. What minimum evidence proves a request failed during the body phase rather than before headers arrived?

**Conclusion:** Accurate timeout testing requires slowing down the **exact right stage** of a request: pool acquisition, DNS, TCP, TLS, upload, response headers, response body, and full retry chains. **MockWebServer** works well for HTTP-level phases; lower layers demand raw sockets or controlled network fault injection. A trustworthy test does more than assert an exception: it proves how far the request traveled, **which limit fired**, **how many attempts ran**, and **whether sockets, bodies, and subscriptions were released**. That discipline underpins resilient HTTP clients under real-world network faults.

### References

- [OkHttp — Calls, timeouts, and cancellation](https://square.github.io/okhttp/features/calls/) — synchronous/async calls, cancellation, and call lifecycle.
- [OkHttp — MockWebServer](https://square.github.io/okhttp/features/mockwebserver/) — socket-backed HTTP test server.
- [OkHttp — Timeouts](https://square.github.io/okhttp/features/calls/#timeouts) — connect, read, write, and call timeouts.
- [OkHttp — EventListener](https://square.github.io/okhttp/features/events/) — DNS, connect, TLS, and request/response milestones.
- [Java SE 21 — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html) — client, `connectTimeout`, `sendAsync`, and cancellation.
- [Java SE 21 — HttpRequest.Builder](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html) — request timeout.
- [Java SE 21 — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html) — `ofString`, `ofInputStream`, and body lifecycles.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — RestClient, RestTemplate, and request factories.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html) — response bodies, cancellation, and status handling.
- [Reactor Netty — HTTP Client](https://projectreactor.io/docs/netty/release/reference/http-client.html) — connection pools, timeouts, TLS, and metrics.
- [Reactor Core — Retry](https://projectreactor.io/docs/core/release/reference/coreFeatures/error-handling.html) — `retryWhen`, backoff, and error operators.
- [Apache HttpClient 5 — RequestConfig](https://hc.apache.org/httpcomponents-client-5.5.x/current/httpclient5/apidocs/org/apache/hc/client5/http/config/RequestConfig.html) — connection request timeout and response timeout.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — statuses, `Retry-After`, idempotency, and HTTP semantics.
