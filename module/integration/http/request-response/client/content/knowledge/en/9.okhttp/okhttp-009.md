# EventListener and MockWebServer for Observability and Testing

In the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module, building a reliable HTTP client goes beyond constructing valid URIs, headers, and methods. Integrating applications must also explain *where a request spent its time*, *whether it actually connected to the service*, *whether redirects or retries occurred*, and *how slow responses or mid-stream drops are handled*. **OkHttp** offers two complementary tools for these questions: **`EventListener`** to observe the lifecycle of a `Call`, and **`MockWebServer`** to verify real HTTP requests and responses in a controlled environment.

This lesson belongs to the **OkHttp** chapter. The Java examples below use **OkHttp 4.12.x** and its matching **`okhttp3.mockwebserver`** module; this is a stable illustrative version, **not a claim of the latest release**. In OkHttp 5.x—especially the newer MockWebServer artifact—packages and APIs may differ; check the documentation and dependencies of your project's exact version. We carefully distinguish what client-side events observe from what only a real test HTTP server can verify.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain where `EventListener` sits in the OkHttp pipeline and distinguish it from **application interceptors** and **network interceptors**.
2. Record `callStart`, DNS, connect/TLS, request transmission, response reception, and completion/failure milestones for a `Call`.
3. Create an `EventListener.Factory` supplying **an independent listener per Call**, avoiding unsafe shared timing state across concurrent requests.
4. Explain why **not every Call emits DNS/connect/TLS events**, and why event order or counts change under connection reuse, redirects, or retries.
5. Use `MockWebServer` to serve scripted responses and inspect `RecordedRequest`: method, path, headers, and raw body.
6. Test timeouts, HTTP error responses, slow bodies, redirects, server request counts, and the difference between error HTTP statuses and I/O failures.
7. Design telemetry that protects secrets and avoids high metric cardinality, resource leaks, and flaky assertions.

## 2. Which Layer Observes What?

A single `OkHttpClient` can be reused across many `Call`s. Each `Call` represents **one logical call** from the application, yet internally it can span **multiple network exchanges** when following redirects or recovering from connection faults per configured policy.

~~~mermaid
flowchart LR
    A["Application"] --> B["OkHttpClient.newCall(request)"]
    B --> C["Application interceptors (if any)"]
    C --> D["Retry / follow-up and route selection"]
    D --> E["Network interceptors (if any)"]
    E --> F["DNS / TCP / TLS / HTTP exchange"]
    F --> G["Server"]
    B -. "Lifecycle callbacks" .-> L["Per-Call EventListener"]
    D -. "Per-phase events as they occur" .-> L
    F -. "I/O events" .-> L
    G -. "Real requests and test responses" .-> M["MockWebServer"]
~~~

| Tool | What It Observes | What You Should Not Use It For |
| --- | --- | --- |
| **`EventListener`** | Call lifecycle, DNS, connection, request/response headers/body, and phase-level I/O failures | Mutating bodies, forcing retries, or inferring exact server processing time |
| **Application interceptor** | Logical request/response wrapping the follow-up chain; can edit headers and time the call | Assuming it always sees every TCP connection or every redirect exchange |
| **Network interceptor** | Each real network exchange; ideal for exchange-level headers | Observing cache hits that skip the network, or fully replacing EventListener |
| **`MockWebServer`** | Requests **that actually reached the test server**, headers, raw body; scripts responses, delays, and disconnects | Replicating the full live Internet, production TLS, load balancers, and all failure modes with one mock |

An **HTTP 503** is a *protocol-valid response*, not an `IOException` simply because its status is 5xx. Likewise, `EventListener.callFailed` signals a Call failure at the execution layer; receiving 404/503 and reading/closing the body normally does not automatically invoke `callFailed`.

## 3. Common Phases of EventListener

`EventListener` resides in package `okhttp3`. OkHttp invokes callbacks as corresponding steps occur. A typical sequence for **HTTPS over a new connection** looks like:

~~~text
callStart
  proxySelectStart / proxySelectEnd      (if applicable)
  dnsStart / dnsEnd
  connectStart
  secureConnectStart / secureConnectEnd (HTTPS when establishing new TLS)
  connectEnd
  connectionAcquired
  requestHeadersStart / requestHeadersEnd
  requestBodyStart / requestBodyEnd      (when body exists and is sent)
  responseHeadersStart / responseHeadersEnd
  responseBodyStart / responseBodyEnd    (when body is read)
  connectionReleased
callEnd                                    (Call finishes normally)
~~~

This is **not a mandatory sequence for every Call**. Phases may be absent, repeated, or end in failure callbacks. Events fire when the corresponding operation actually executes—not to populate every field in a fixed histogram.

| Callback | Typically Indicates | Inference Caveat |
| --- | --- | --- |
| `callStart` | Call execution began | Does not mean the first byte hit the wire |
| `dnsStart` / `dnsEnd` | DNS lookup started/finished | May be absent on connection reuse or alternative paths |
| `connectStart` / `connectEnd` | Establishing a new network connection | Multiple routes/IPs possible; not one connect per Call |
| `secureConnectStart` / `secureConnectEnd` | TLS handshake on a new HTTPS connection | Skipped when reusing a TLS connection |
| `connectionAcquired` | Call obtained a connection for exchange | HTTP/2 can run multiple streams on one connection |
| `requestHeadersStart` / `requestHeadersEnd` | Transmitting request headers | Can fire multiple times on follow-ups |
| `requestBodyStart` / `requestBodyEnd` | Transmitting request body | Bodyless GETs normally omit this pair |
| `responseHeadersStart` / `responseHeadersEnd` | Receiving response headers | Reading headers does not mean body is fully read |
| `responseBodyStart` / `responseBodyEnd` | Reading/completing response body | Timing depends on how the app consumes the body |
| `connectionReleased` | Call returned connection control to client | Does not mean the TCP socket was closed |
| `callEnd` | Call completed per OkHttp lifecycle | May fire **after** `execute()` returns `Response` |
| `callFailed` | Call ended with an I/O error | Does not mean all HTTP 4xx/5xx responses failed |

Failure callbacks such as `connectFailed`, `requestFailed`, and `responseFailed` report errors in specific phases. When diagnosing failures, record **the failing phase and exception class**, rather than dumping raw messages that could expose sensitive data.

### 3.1. Connection Reuse Makes Certain Callbacks Disappear

~~~text
Call A (new connection):
  DNS -> TCP -> TLS -> connectionAcquired -> HTTP -> connectionReleased

Call B (pooled connection):
  connectionAcquired -> HTTP -> connectionReleased
  (no fresh DNS/TCP/TLS needed)
~~~

If Call B emits no `dnsStart`, **never record DNS latency as 0 ms**. More accurately: *no separate DNS lookup phase occurred for this Call*. Metrics must distinguish **"did not occur / not observed"** from a **0** measurement.

With HTTP/2, multiple logical requests can share one connection; connection acquisition and stream lifecycles do not mean each request owns a dedicated TCP socket. Events from concurrent Calls **interleave in time**, so never compute timings using global variables lacking Call isolation.

### 3.2. Redirects and Retries Repeat Events

~~~text
Logical Call GET /old
  requestHeaders... responseHeaders... (302 Location: /new)
  requestHeaders... responseHeaders... (200 at /new)
callEnd
~~~

A single `Call` can receive multiple internal responses while surfacing only the final response to the app. Never equate `callStart` count with HTTP attempt count: typically one Call fires one `callStart`, yet spawns multiple internal exchanges.

Note that `OkHttpClient` does not automatically retry all 503 responses; connection recovery, HTTP follow-ups, and application-level retry policies are separate mechanisms. To verify **actual requests reaching the upstream**, check server logs or `MockWebServer.getRequestCount()` in tests.

## 4. Using EventListener.Factory per Call

Never share a single **mutable-state** `EventListener` across hundreds of concurrent Calls. Instead, create one instance **per Call** via `EventListener.Factory`:

~~~java
import okhttp3.Call;
import okhttp3.EventListener;
import okhttp3.OkHttpClient;

OkHttpClient client = new OkHttpClient.Builder()
        .eventListenerFactory(call -> new TimingListener())
        .build();
~~~

The factory receives the `Call`, allowing it to read non-sensitive metadata like request tags or attach correlation IDs. Creating one listener per Call isolates per-request timestamps cleanly.

### 4.1. TimingListener Example Recording Duration and Final Outcome

The Java example below captures **total Call duration**, **DNS duration when that phase runs**, and I/O errors. Use `System.nanoTime()` for elapsed intervals since it is monotonic and unaffected by wall-clock shifts.

~~~java
import java.io.IOException;
import java.net.InetAddress;
import java.util.List;
import java.util.concurrent.TimeUnit;

import okhttp3.Call;
import okhttp3.EventListener;
import okhttp3.OkHttpClient;
import okhttp3.Response;

public final class TimingListener extends EventListener {
    private long callStartNanos;
    private long dnsStartNanos = -1L;

    @Override
    public void callStart(Call call) {
        callStartNanos = System.nanoTime();
        // Log host only; path/query may contain sensitive data.
        System.out.println("call start host="
                + call.request().url().host());
    }

    @Override
    public void dnsStart(Call call, String domainName) {
        dnsStartNanos = System.nanoTime();
    }

    @Override
    public void dnsEnd(
            Call call, String domainName, List<InetAddress> addresses) {
        if (dnsStartNanos != -1L) {
            long duration = TimeUnit.NANOSECONDS.toMillis(
                    System.nanoTime() - dnsStartNanos);
            System.out.println("dns durationMs=" + duration);
            dnsStartNanos = -1L;
        }
    }

    @Override
    public void responseHeadersEnd(Call call, Response response) {
        System.out.println("HTTP status=" + response.code());
        // Never call response.body().string() here.
    }

    @Override
    public void callEnd(Call call) {
        finish("ok", null);
    }

    @Override
    public void callFailed(Call call, IOException ioe) {
        finish("io-failed", ioe);
    }

    private void finish(String outcome, IOException error) {
        long elapsed = TimeUnit.NANOSECONDS.toMillis(
                System.nanoTime() - callStartNanos);
        String cause = error == null
                ? "none" : error.getClass().getSimpleName();

        System.out.println("call outcome=" + outcome
                + " elapsedMs=" + elapsed
                + " errorClass=" + cause);
    }
}
~~~

Building the client:

~~~java
OkHttpClient client = new OkHttpClient.Builder()
        .eventListenerFactory(call -> new TimingListener())
        .build();
~~~

The example prints to `System.out` for readability. Production code should emit structured metrics/tracing without logging sensitive values. The code assumes one `TimingListener` instance per Call from the factory; never reuse one listener object across Calls.

**Do not assume every phase happens only once.** When DNS or connect retries across routes, record separate spans or aggregate carefully; `dnsStartNanos` in this example tracks only the **most recent DNS pair**, not all DNS attempts.

### 4.2. Measuring Multiple Phases Without Muddling Semantics

To add `connectStart`/`connectEnd`:

~~~java
import java.net.InetSocketAddress;
import java.net.Proxy;
import okhttp3.Call;
import okhttp3.Protocol;

// Illustrative methods added inside TimingListener:
private long connectStartNanos = -1L;

@Override
public void connectStart(
        Call call, InetSocketAddress address, Proxy proxy) {
    connectStartNanos = System.nanoTime();
}

@Override
public void connectEnd(
        Call call, InetSocketAddress address,
        Proxy proxy, Protocol protocol) {
    if (connectStartNanos != -1L) {
        long millis = TimeUnit.NANOSECONDS.toMillis(
                System.nanoTime() - connectStartNanos);
        System.out.println("connect durationMs=" + millis);
        connectStartNanos = -1L;
    }
}
~~~

This snippet extends the `TimingListener` class body above; it is **not a standalone Java class**. If a route tries multiple IPs, hits `connectFailed`, and falls back, record each attempt separately and reset state on failure. Never subtract timestamps from two different connect attempts and label the result "TCP latency."

### 4.3. Why Doesn't a Call End Right After `execute()` Returns?

OkHttp's `Call.execute()` can return `Response` once headers arrive, **before the body is completely read**. For responses carrying bodies, the Call normally completes only once the application reads or closes the response body properly.

~~~java
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;

Request request = new Request.Builder()
        .url("https://api.partner.example/v1/orders/42")
        .get()
        .build();

try (Response response = client.newCall(request).execute()) {
    System.out.println(response.code());
    if (response.body() != null) {
        String json = response.body().string(); // Consume once.
        System.out.println("Chars: " + json.length());
    }
} // Closes Response even if parsing throws.
~~~

Therefore, "time to return `Response`" and "time until Call/body completes" **are not identical**. If the body streams slowly or the response is left unclosed, `callEnd`/`connectionReleased` is delayed.

In async `enqueue(Callback)` calls, also close `Response` inside `onResponse`. Failing to close leaks resources, harms the connection pool, and skews timing metrics.

## 5. How Does EventListener Differ from Interceptors?

| Need | Choose | Why |
| --- | --- | --- |
| Measure DNS, connect, TLS, acquisition | **EventListener** | Fires callbacks for transport phases |
| Inject `Authorization`, correlation IDs, policy headers | **Application interceptor** or request builder | Needs to modify outgoing requests |
| Observe each wire exchange across follow-ups | **Network interceptor** and/or EventListener | Application interceptors wrap the entire chain |
| Measure app JSON parsing duration | **Application layer** | EventListener has no visibility into subsequent business deserialization |
| Verify exact request reaching the server | **MockWebServer** / server observability | Client-side listeners cannot prove server reception or processing |
| Modify returned status/body | Appropriate handler/interceptor | EventListener must never mutate responses |
| Log request body | Requires security policy; usually **avoided** | Risks leaking PII/tokens and consuming one-shot streams |

**An EventListener does not replace an HTTP logging interceptor.** Conversely, a logging interceptor cannot give phase-level DNS/TLS timings. When enabling logging in development, pick the minimum verbosity needed and redact sensitive headers/bodies. Reading streaming request bodies just to log can alter behavior or add heavy overhead.

## 6. MockWebServer: A Real HTTP Server on Loopback

`MockWebServer` is part of OkHttp's test toolkit; it opens a local HTTP port, accepts real requests, and serves scripted responses. This delivers **HTTP-level integration tests**, not Java method mocks.

Dependency example for **OkHttp 4.12.0** (keeping the test server in test scope):

~~~groovy
dependencies {
    implementation("com.squareup.okhttp3:okhttp:4.12.0")
    testImplementation("com.squareup.okhttp3:mockwebserver:4.12.0")
    testImplementation("org.junit.jupiter:junit-jupiter:<junit-version>")
}

test {
    useJUnitPlatform()
}
~~~

In Maven, put `com.squareup.okhttp3:okhttp` in application dependencies and `com.squareup.okhttp3:mockwebserver` with `scope=test` at matching versions. **Never ship MockWebServer in production runtime** if used only for tests. On OkHttp 5.x, check MockWebServer 3 artifact/package names and Java-Kotlin interop; `okhttp3.mockwebserver.*` imports below target **4.12.x**.

### 6.1. Basic Test Flow

~~~mermaid
sequenceDiagram
    participant T as JUnit test
    participant S as MockWebServer
    participant C as OkHttpClient
    T->>S: start(), enqueue(response)
    T->>C: newCall(request).execute()
    C->>S: Real HTTP request on 127.0.0.1
    S-->>C: Configured Response
    C-->>T: Response
    T->>S: takeRequest(timeout)
    S-->>T: RecordedRequest
    T->>T: assert method / path / headers / body
    T->>S: shutdown()
~~~

Key APIs:

| API | Role |
| --- | --- |
| `new MockWebServer()` and `start()` | Starts the server on an ephemeral port unless specified |
| `server.url("/path")` | Builds a valid URL pointing to the test server's real host/port |
| `server.enqueue(new MockResponse()...)` | Queues a response for the next incoming request |
| `server.takeRequest(timeout, unit)` | Retrieves a received request within a bounded wait; may return `null` |
| `RecordedRequest.getMethod()` | Wire HTTP method seen by the server |
| `getPath()`, `getHeader(name)` | Path/query and headers received by the server |
| `getBody().readUtf8()` | Reads recorded request body as UTF-8 **when text is expected** |
| `getBody().readByteArray()` | Retrieves raw bytes for binary/checksum comparison |
| `getRequestCount()` | Total requests received by the test server |
| `shutdown()` | Stops server and releases port/resources |

**Important:** prefer `takeRequest(timeout, unit)` over unbounded `takeRequest()` in failure-prone tests so the suite never hangs if a request fails to reach the server.

When tests issue **concurrent** requests, never assume scripted responses match business order deterministically. Use a dispatcher routing by **path/headers** or correlation IDs instead of relying purely on FIFO ordering.

## 7. Complete Test Example: JSON POST, Headers, and EventListener

JUnit 5 example for OkHttp 4.12.x: starts a server, enqueues a JSON response, counts `callEnd`/`callFailed` via a listener, sends a POST, and inspects the raw wire request.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.io.IOException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

import okhttp3.Call;
import okhttp3.EventListener;
import okhttp3.MediaType;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.RequestBody;
import okhttp3.Response;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;

import org.junit.jupiter.api.Test;

class OkHttpObservationTest {

    @Test
    void recordsPostAndCompletesOneCall() throws Exception {
        MockWebServer server = new MockWebServer();
        server.start();

        AtomicInteger ended = new AtomicInteger();
        AtomicInteger failed = new AtomicInteger();

        OkHttpClient client = new OkHttpClient.Builder()
                .eventListenerFactory(call -> new EventListener() {
                    @Override
                    public void callEnd(Call call) {
                        ended.incrementAndGet();
                    }

                    @Override
                    public void callFailed(Call call, IOException ioe) {
                        failed.incrementAndGet();
                    }
                })
                .build();

        try {
            server.enqueue(new MockResponse()
                    .setResponseCode(201)
                    .addHeader("Content-Type", "application/json")
                    .setBody("{\"id\":\"A-42\"}"));

            String json = "{\"sku\":\"CA-PHE\",\"note\":\"Cà phê sữa\"}";
            RequestBody body = RequestBody.create(
                    json, MediaType.get("application/json; charset=utf-8"));

            Request request = new Request.Builder()
                    .url(server.url("/v1/orders?source=test"))
                    .header("Accept", "application/json")
                    .header("X-Correlation-Id", "test-42")
                    .post(body)
                    .build();

            try (Response response = client.newCall(request).execute()) {
                assertEquals(201, response.code());
                assertNotNull(response.body());
                assertEquals("{\"id\":\"A-42\"}",
                        response.body().string());
            }

            RecordedRequest seen =
                    server.takeRequest(1, TimeUnit.SECONDS);
            assertNotNull(seen);
            assertEquals("POST", seen.getMethod());
            assertEquals("/v1/orders?source=test", seen.getPath());
            assertEquals("test-42",
                    seen.getHeader("X-Correlation-Id"));
            assertEquals(json, seen.getBody().readUtf8());
            assertTrue(seen.getHeader("Content-Type")
                    .startsWith("application/json"));

            assertEquals(1, server.getRequestCount());
            assertEquals(1, ended.get());
            assertEquals(0, failed.get());
        } finally {
            client.dispatcher().executorService().shutdown();
            client.connectionPool().evictAll();
            server.shutdown();
        }
    }
}
~~~

Technical behaviors verified:

1. **A real request traveled** over the loopback socket, rather than a stubbed method returning `201`.
2. The server received the UTF-8 JSON payload intact thanks to `RequestBody`'s charset.
3. Headers, query parameters, and method match the contract.
4. `callEnd` incremented after consuming/closing the response; `callFailed` did not fire.
5. `getRequestCount() == 1` confirms exactly one request hit the test server.

In tests, a fresh client isolates configuration. In production, use **one shared `OkHttpClient`** and manage dispatcher, connection pool, and cache across the application lifecycle rather than creating a client per API call.

### 7.1. Verifying HTTP Errors Do Not Automatically Trigger callFailed

~~~java
server.enqueue(new MockResponse()
        .setResponseCode(503)
        .setBody("temporarily unavailable"));

Request request = new Request.Builder()
        .url(server.url("/v1/orders/42"))
        .get()
        .build();

try (Response response = client.newCall(request).execute()) {
    assertEquals(503, response.code());
    assertNotNull(response.body());
    assertEquals("temporarily unavailable",
            response.body().string());
}
~~~

This snippet **assumes an enclosing test with `server` and `client` already initialized**. Unless an interceptor or application layer throws an exception, `503` returns as a normal `Response`. EventListener emits `responseHeadersEnd` and `callEnd` once the body completes, **without necessarily invoking `callFailed`**.

If the application maps 503 to a business failure, do so **after reading the status/body per contract**; never treat every 5xx status as a transport fault.

## 8. Testing Timeouts and Connection Faults

### 8.1. Server Delays Response Headers

`MockResponse.setHeadersDelay(...)` stalls header transmission. With a short `readTimeout` and `retryOnConnectionFailure(false)` for deterministic test behavior, the client fails with a timeout before receiving status:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.io.IOException;
import java.util.concurrent.TimeUnit;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;

// Inside a JUnit test:
MockWebServer server = new MockWebServer();
server.start();

OkHttpClient client = new OkHttpClient.Builder()
        .readTimeout(100, TimeUnit.MILLISECONDS)
        .retryOnConnectionFailure(false)
        .build();

try {
    server.enqueue(new MockResponse()
            .setHeadersDelay(600, TimeUnit.MILLISECONDS)
            .setBody("late"));

    Request request = new Request.Builder()
            .url(server.url("/slow"))
            .get()
            .build();

    assertThrows(IOException.class, () -> {
        try (Response response = client.newCall(request).execute()) {
            if (response.body() != null) {
                response.body().string();
            }
        }
    });
} finally {
    client.dispatcher().executorService().shutdown();
    client.connectionPool().evictAll();
    server.shutdown();
}
~~~

This demonstrates a **request failing to receive a timely response**; the exact exception subclass depends on where the timeout occurs. In production test suites, assert the expected exception type/cause for your version and environment without coupling tightly to OS socket message strings.

**Distinguishing timeouts:**

| Timeout | Application Level | What to Check |
| --- | --- | --- |
| `connectTimeout` | TCP connection setup | Does not apply when reusing a pooled connection |
| `readTimeout` | Wait per I/O read operation | Not necessarily whole-call deadline; slow body reads can still time out |
| `writeTimeout` | Wait per write operation | Crucial for uploads / slow-reading peers |
| `callTimeout` | Total duration limit for **one OkHttp Call** | Covers internal redirects/follow-ups; retries **outside** the Call need a separate business deadline |

When application retry loops issue **multiple `Call`s**, each `callTimeout` covers only its own Call; backoff and new Calls accumulate outside that limit. Enforce an **overall business operation deadline** where needed.

### 8.2. Intentional Disconnection

MockWebServer 4.x provides `SocketPolicy` options such as `DISCONNECT_AT_START` to simulate premature socket drops:

~~~java
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.SocketPolicy;

server.enqueue(new MockResponse()
        .setSocketPolicy(SocketPolicy.DISCONNECT_AT_START));
~~~

Combine with `retryOnConnectionFailure(false)` to prevent automatic recovery from masking a single-fault test. **Never assume the server received the full request body** when the socket closes immediately; recorded request counts depend on when the drop happens.

A more realistic test lets the server read the full POST body and then drop the socket before responding. The client sees `IOException` even though the server may have committed data, illustrating why **timeouts/resets never prove a request went unprocessed**. For payment POSTs, enforce contract-supported idempotency keys or status queries before retrying.

### 8.3. Slow Body and Separating Time-to-Headers

~~~java
server.enqueue(new MockResponse()
        .setBody("0123456789")
        .setBodyDelay(500, TimeUnit.MILLISECONDS));
~~~

With a small `readTimeout`, `execute()` can return `Response` and status **before reading `response.body().string()` times out**. Therefore always test **body consumption**, not merely that `execute()` returned a response.

EventListener helps show `responseHeadersEnd` completed while `responseBodyEnd` never arrived, or `callFailed` fired mid-body read.

## 9. Observing Redirects and Retries via Request Count

### 9.1. Redirects Generate Extra Requests Within One Call

OkHttp follows redirects per client policy. For a GET with a relative `Location`, a test can enqueue two responses:

~~~java
server.enqueue(new MockResponse()
        .setResponseCode(302)
        .addHeader("Location", "/new"));
server.enqueue(new MockResponse()
        .setResponseCode(200)
        .setBody("finished"));

Request request = new Request.Builder()
        .url(server.url("/old"))
        .get()
        .build();

try (Response response = client.newCall(request).execute()) {
    assertEquals(200, response.code());
    assertEquals("finished", response.body().string());
}

assertEquals(2, server.getRequestCount());

RecordedRequest first =
        server.takeRequest(1, TimeUnit.SECONDS);
RecordedRequest second =
        server.takeRequest(1, TimeUnit.SECONDS);
assertNotNull(first);
assertNotNull(second);
assertEquals("/old", first.getPath());
assertEquals("/new", second.getPath());
~~~

This snippet assumes `server`, `client`, and JUnit/MockWebServer imports already exist in the test. One `Call` yielded a final `200` yet **two HTTP requests reached the server**. `EventListener.callStart` still tracks the single logical Call while header/connection events may repeat.

**Do not assume every redirect preserves method/body.** For `301/302/303`, methods can change; for `307/308`, HTTP semantics preserve method, yet **a specific client may decline to follow certain methods/redirects**. For write APIs, assert the method and body received at the final target, not just final status.

### 9.2. Application-Level Retries: Create a Fresh Call Each Attempt

An OkHttp `Call` is **one-shot**: never call `execute()` twice on the same instance. For application-managed retries, build a new `Call`:

~~~java
Request request = new Request.Builder()
        .url(server.url("/availability"))
        .get()
        .build();

server.enqueue(new MockResponse()
        .setResponseCode(503)
        .setBody("busy"));
server.enqueue(new MockResponse()
        .setResponseCode(200)
        .setBody("ok"));

int firstStatus;
try (Response first = client.newCall(request).execute()) {
    firstStatus = first.code();
    if (first.body() != null) {
        first.body().string();
    }
}

if (firstStatus == 503) {
    try (Response second = client.newCall(request).execute()) {
        assertEquals(200, second.code());
        assertEquals("ok", second.body().string());
    }
}
assertEquals(2, server.getRequestCount());
~~~

This demonstrates an **idempotent GET** with two explicit attempts; it omits backoff, jitter, `Retry-After`, attempt caps, and overall deadlines. Production code must enforce those safeguards to prevent retry storms. One OkHttp `Request` can spawn multiple Calls when its body is replayable; **never** reuse a spent one-shot body source.

Note that `retryOnConnectionFailure(false)` governs OkHttp's transport connection recovery; it **does not** disable application retries like the loop above, nor does OkHttp automatically retry all HTTP 503 responses.

### 9.3. Using a Dispatcher for Concurrent Requests

`server.enqueue(...)` serves responses in arrival order. Under parallel requests, arrival order is non-deterministic. When responses depend on path:

~~~java
import okhttp3.mockwebserver.Dispatcher;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.RecordedRequest;

server.setDispatcher(new Dispatcher() {
    @Override
    public MockResponse dispatch(RecordedRequest request) {
        if ("/orders/1".equals(request.getPath())) {
            return new MockResponse().setBody("{\"id\":1}");
        }
        if ("/orders/2".equals(request.getPath())) {
            return new MockResponse().setBody("{\"id\":2}");
        }
        return new MockResponse().setResponseCode(404);
    }
});
~~~

**Never mix FIFO enqueue and a custom dispatcher without understanding how your version dispatches.** When tests require exact ordering, use test synchronization primitives (latches/barriers) rather than arbitrary sleeps.

## 10. Observing Connection Reuse, HTTP/2, and Test Limitations

Across sequential requests on one shared `OkHttpClient`, connections can be reused from the pool. Subsequent Calls then skip DNS/TCP/TLS events, emitting `connectionAcquired` and request/response events instead.

HTTP/2 multiplexes streams over a single TCP/TLS connection, so concurrent Calls can share one connection when server and client negotiate h2. **Never equate Call count with TCP connection count.** Also note that HTTP/2 does not eliminate TCP-level head-of-line blocking under packet loss.

In tests:

- To verify **reuse**, observe `connectionAcquired` / connect counts alongside server logs or `RecordedRequest.getSequenceNumber()` in controlled HTTP/1.1 runs. Never hardcode an assumption that every run uses exactly one socket: connections can be closed or routes switched.
- To verify **HTTP/2**, the test server must genuinely speak h2 and TLS/ALPN (over HTTPS) must negotiate properly. A default HTTP/1.1 MockWebServer setup **never proves** HTTP/2 multiplexing.
- When enabling HTTPS on MockWebServer, supply test certificates and trust config **strictly inside tests**; never disable certificate or hostname verification in production to speed up tests.
- In parallel test suites, cap in-flight concurrency, thread pools, and timeouts to prevent resource exhaustion failures.

`EventListener` measures from the client's perspective. It cannot report server DB execution time or individual reverse-proxy latencies. For end-to-end diagnostics, pair it with **server-side tracing**, safely propagated trace context headers, and multi-hop metrics.

## 11. Designing Effective Telemetry for Integrating Applications

Minimum observability fields for an HTTP call:

| Field | Appropriate Source | Recommendation |
| --- | --- | --- |
| Normalized target dependency/host | `call.request().url().host()` or service config | Never place raw user-controlled hostnames in metric labels |
| HTTP method | Request | Low cardinality, safe for labels |
| URI template | Request-building layer | Use `/orders/{id}`, never raw `/orders/123` |
| Total Call duration | `callStart` → `callEnd/callFailed` | Remember this spans body reading/closing |
| DNS/connect/TLS duration | EventListener pairs when present | **Absent** is distinct from 0 ms |
| Response status | `responseHeadersEnd` or returned response | Status may belong to an intermediate hop |
| Execution error | `callFailed` and classified error kind | Never log messages leaking URLs/tokens |
| Request/response bytes | `requestBodyEnd`, `responseBodyEnd` | May be absent if no body, unread, or failed |
| Redirect/retry attempts | Events combined with application policy | Count wire HTTP exchanges, not only logical Calls |
| Correlation/trace ID | Passed via header or request tag | Never use PII as IDs; never log secrets |
| Pool/dispatcher pressure | Separate pool/dispatcher metrics | EventListener alone lacks full pool stats |

### 11.1. Example: Avoiding High Metric Cardinality

Avoid labels like:

~~~text
http_client_duration_ms{url="https://api.partner.example/orders/482935?email=a@x"}
~~~

Use instead:

~~~text
http_client_duration_ms{
  downstream="partner-orders",
  method="GET",
  route="/orders/{id}",
  outcome="success"
}
~~~

In production, export tags via your project's managed metrics library with bounded routes and error classes. Always **mask `Authorization`, cookies, query tokens, JSON payloads, and personal data** in logs/traces. `EventListener` never needs to read raw bodies just to measure timing—never do that solely "for extra telemetry."

### 11.2. Attaching Non-Sensitive Metadata to Associate Listeners with Calls

Use `Request.tag(...)` or an application-generated correlation ID to tie events to an operation. Keep custom request tag objects small and free of tokens/PII; they exist for correlation, not for retaining large payloads in Call memory.

In async flows, never rely on `ThreadLocal` from the `enqueue()`-calling thread to identify Calls: callbacks can execute on worker threads. Per-Call listener factories and explicitly propagated trace contexts are reliable.

## 12. Resource Management and Reliability

### 12.1. Closing Response Is Essential

~~~java
try (Response response = client.newCall(request).execute()) {
    if (response.body() != null) {
        String body = response.body().string();
        // Parse/validate DTO per Content-Type and contract.
    }
}
~~~

For large response bodies, `string()` buffers everything in RAM; stream with `ResponseBody.byteStream()`, enforce byte limits, and close responses promptly. When reading byte streams in async callbacks, guarantee closure on both success and failure branches.

### 12.2. Never Let Event Handlers Stall I/O

An `EventListener` executes tightly along OkHttp's I/O path. Slow synchronous logging, nested network calls, blocking, or unchecked exceptions inside listener callbacks inflate latency and distort measurements. Always:

- Record small metrics quickly without blocking.
- Forward data to managed metrics/tracing sinks with bounded overhead.
- Never issue recursive HTTP calls back into the same client from timing callbacks.
- Never read the full response body inside `responseHeadersEnd`.
- Apply sampling or throttling under high QPS and measure instrumentation overhead.

### 12.3. Retries and Timeouts Must Work Together

A body-read failure can happen **after** the upstream already applied side effects. For idempotent GETs, bounded retries with replayable bodies are reasonable. For payment POSTs, require server-supported idempotency keys or status checks; `callFailed` alone **never proves** retrying is safe.

OkHttp provides `connectTimeout`, `readTimeout`, `writeTimeout`, and `callTimeout`. If the application wraps Calls in retry loops, enforce a business deadline covering all attempts plus backoff. EventListener helps diagnose which phase stalled, yet does not define retry policy.

## 13. Common Mistakes

**"Having `callStart` means an HTTP request was sent."** False. A Call can fail before sending headers, e.g., on DNS/TCP/TLS failure.

**"No DNS event means DNS took 0 ms."** False. The connection may have been pooled; distinguish skipped phases from zero-millisecond measurements.

**"`responseHeadersEnd` means the entire body was read."** False. The response body may still be streaming or unread by the application.

**"HTTP 503 always triggers `callFailed`."** False. 503 is a valid HTTP response; if read and closed normally, the Call can finish with `callEnd`.

**"One shared mutable `EventListener` across all Calls is simpler."** False. Concurrent Calls interleave and corrupt timestamps/state; use `EventListener.Factory` per Call.

**"MockWebServer just mocks a Java method, not real HTTP."** False. It binds a loopback socket and captures raw wire requests.

**"`server.getRequestCount() == 1` proves no retries happened anywhere in the system."** It proves only one request hit **that test server** in that scenario; retries elsewhere or failures before reaching the server are excluded.

**"MockWebServer returning 200 is enough to test a client."** False. Assert method, path, headers, raw body, status handling, error paths, body consumption, and actual request counts.

**"Sleeping briefly and asserting parallel request order."** Flaky. Use path-based dispatchers or explicit synchronization primitives.

**"Logging full headers and bodies gives the best observability."** Risks leaking secrets, inflating overhead, and breaking streaming. Prefer timings, statuses, route templates, and correlation IDs.

**"Testing HTTPS just means disabling certificate validation."** False. Use test certificates and test-only trust configs; never disable TLS verification in production.

## 14. Recommended Test Matrix

| Scenario | MockWebServer Setup | What Must Be Verified |
| --- | --- | --- |
| Successful JSON GET | `200` with JSON body | Correct method/path/Accept; response closed; `callEnd` |
| UTF-8 JSON POST | `201`, capture `RecordedRequest` | `Content-Type`, raw bytes, and Vietnamese characters intact |
| Business HTTP errors | `400`/`404` | Returns response status; not misclassified as network error |
| Throttling | `429` + `Retry-After` | App retry policy bounded; no retry storm |
| Service error | `503` | Distinguishes HTTP response from I/O error; counts attempts |
| Slow headers | `setHeadersDelay(...)` | Phase-appropriate timeout triggers; `callFailed` may occur |
| Slow body | `setBodyDelay(...)` / `throttleBody(...)` | Reading response body also times out properly |
| Server reset | Appropriate `SocketPolicy` | No hang; exception handled without assuming server skipped work |
| Redirect | `302` + `Location` | Request count/paths and post-redirect method |
| One-shot request body | POST using single-read source | No unsafe auto-replay; replay errors caught |
| Connection reuse | Sequential requests | Does not demand DNS/TCP/TLS events on every Call |
| HTTP/2 multiplexing | Test server actually speaking h2 | Multiple logical calls over one connection when eligible |
| Resource leak | Deliberately skip reading/closing body in dedicated test | Pool/`callEnd` diagnostics; fixed by closing response |
| Cancellation | `Call.cancel()` while waiting | Callback fails/terminates cleanly without hanging test suite |

When using advanced fault-injection policies, note that certain `SocketPolicy` settings drop the connection **before the server records the request**; tests must not assume a `RecordedRequest` is always available in those cases.

## 15. Comprehensive Exercise

You are implementing an OkHttp client for a partner order service. Practice:

1. Create a shared `OkHttpClient` with sensible `callTimeout`, `connectTimeout`, and `readTimeout`, configured with an `EventListener.Factory` creating one listener per Call.
2. Record `callStart`, `connectionAcquired`, `requestHeadersEnd`, `responseHeadersEnd`, and `callEnd`/`callFailed` in a summary record tagged with correlation ID. For DNS/connect/TLS, record timings only when the actual callback pair fires.
3. Use `MockWebServer` to stub `POST /orders` returning `201`; verify UTF-8 JSON, method, path, and `X-Correlation-Id` via `RecordedRequest`.
4. Add scenarios for `503`, `429`, header delays, body delays, and socket disconnects. Distinguish **error HTTP status** from **IOException**, and confirm every response closes.
5. Add a 302 GET redirect. Verify `getRequestCount() == 2` and both paths, even though client code issued one `Call`.
6. Issue two parallel GETs. Replace FIFO enqueue with a path-based dispatcher to avoid timing flakiness.
7. Simulate a lost response after a side-effecting POST and explain why `callFailed` alone never justifies automatic retries. Design an idempotency key and business deadline matching the partner contract.
8. Cross-check `EventListener` metrics against `MockWebServer` logs; specify **which metrics come from client observation** and **what is proven to have reached the server**.

**Self-Check Questions**

**1.** Why should you use `EventListener.Factory` instead of a single shared mutable listener?  
**Answer:** Each Call needs isolated timing state; concurrent Calls interleave events and corrupt shared variables.

**2.** Does a GET reusing a pooled connection necessarily emit `dnsStart` and `connectStart`?  
**Answer:** No. Those phases can be skipped when an eligible connection is already pooled.

**3.** Why does a `503` response not necessarily trigger `callFailed`?  
**Answer:** It is a protocol-valid HTTP response; `callFailed` reports Call execution failures, not HTTP error statuses directly.

**4.** What does `MockWebServer.takeRequest(...)` prove?  
**Answer:** It proves an HTTP request reached the test server and reveals the wire method, path, headers, and body observed by the server.

**5.** Why must you read or close `Response` before evaluating Call completion time?  
**Answer:** `execute()` can return once headers arrive while the body remains unread; final Call completion waits for body consumption/closing.

**6.** If one Call follows a 302 and then receives 200, what are the `callStart` count and server request count?  
**Answer:** Typically one `callStart` for the logical Call, while the server receives two HTTP requests; verify request counts in tests.

> **Remember:** `EventListener` reveals **which phases ran on the client**; `MockWebServer` proves **which requests actually hit a test HTTP server** and simulates controlled responses/faults. Combining both with timeouts, response-body cleanup, and security policies makes HTTP clients observable, testable, and reliable in production.
