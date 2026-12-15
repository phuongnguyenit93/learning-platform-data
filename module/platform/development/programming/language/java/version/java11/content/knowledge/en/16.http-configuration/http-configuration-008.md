# Java 11 — HTTP/2 Multiplexing and Connection Resources

**Topic:** Java 11 → HTTP Configuration. This lesson explains how **HTTP/2 multiplexing** enables multiple concurrent requests/responses on **streams** of a single connection, how Java 11 `java.net.http.HttpClient` utilizes connections, resource limits, and common pitfalls when configuring the client, concurrency, response body handling, timeouts, and retries. The content follows standard APIs available in Java 11 and HTTP/2 principles still applicable under RFC 9113; it does not use incubator APIs, HTTP/3, or methods exclusive to newer JDK versions.

**After this lesson, you will be able to:** distinguish request, stream, and TCP connection; understand why multiplexing does not mean unlimited requests or a single guaranteed connection; read the actual HTTP version; reuse `HttpClient` properly; bound in-flight requests/bodies; avoid holding connections open by forgetting to consume/cancel bodies; evaluate performance; and test H2 using a genuinely supporting fixture.

## 1. Three concepts never to conflate: request, stream, connection

An **HTTP request/response** is one exchange at the protocol layer: method, URI, headers, status, and body. With HTTP/2, each exchange is normally mapped onto a **stream** with its own ID and state within an **HTTP/2 connection**. An HTTP/2 connection runs over a transport connection, typically **TCP** (over TLS when using HTTPS).

~~~text
Java 11 Application
  GET /catalog ───── stream 1 ─┐
  GET /prices  ───── stream 3 ─┼─ HTTP/2 connection ─ TCP/TLS ─ Server
  GET /reviews ───── stream 5 ─┘
                               ^
           HEADERS/DATA frames from multiple streams can interleave
~~~

This diagram illustrates one valid possibility: three concurrent requests over one connection. It **does not promise** the JDK will always pick these exact three IDs, does not promise all requests share one TCP connection, and does not promise the server receives all three simultaneously. Stream IDs, framing, scheduling, and actual connection counts are managed by the protocol/implementation and both endpoints.

In HTTP/1.1, a persistent connection can be reused for multiple requests sequentially over time. However, running multiple responses **concurrently on the same connection** is constrained compared to HTTP/2 multiplexing. HTTP/1.1 clients commonly open multiple connections to achieve concurrency. **HTTP/1.1 does not mean each request opens a new TCP connection.**

| Concept | Meaning | Who needs to manage it? |
| --- | --- | --- |
| Request | One GET/POST/PUT... operation and its response. | App decides business logic, body, timeout, retry/idempotency. |
| HTTP/2 stream | Logical channel for one exchange inside an H2 connection. | HTTP stack manages ID, lifecycle, flow control; app manages completing/canceling the body. |
| HTTP/2 connection | Connection that can host multiple streams, SETTINGS, and shared state. | HTTP stack/server/proxy; app manages client lifecycle, concurrency, and resources. |
| TCP connection | Transport connection carrying HTTP/2 bytes, with its own congestion/retransmission. | OS/network/JDK; does not equal request count. |
| TLS session | HTTPS security and protocol negotiation via ALPN. | TLS stack and trust configuration; distinct from HTTP protocol version. |

**First conclusion:** Reducing connection counts via multiplexing can save handshakes/resources, yet streams still consume memory, flow-control windows, CPU, file descriptors, deadlines, and server capacity.

## 2. Multiplexing works via frames, not "interleaved text" HTTP requests

HTTP/2 transmits data as **binary frames**. A stream can consist of a HEADERS frame and DATA frames, with a stream ID identifying which request/response each frame belongs to. Both sides can **interleave frames from multiple streams** over the same connection while reassembling each message independently.

~~~text
Time →
Connection:  [HEADERS s1][HEADERS s3][DATA s1][DATA s3][DATA s1][DATA s3]
Stream s1:   [HEADERS]          [DATA]          [DATA]
Stream s3:               [HEADERS]       [DATA]          [DATA]
~~~

- Frame ordering rules apply **within each stream**; the application still receives the response matching its request.
- Streams can finish **out of the order requests were sent**. Await each request's `CompletableFuture` rather than assuming the first request returns first.
- A stream is not a Java thread. One H2 connection can carry many streams while the Java HTTP client uses threads/executors as appropriate; **there is no one-to-one mapping of stream ↔ thread ↔ socket**.
- One `InputStream.read` / `BodySubscriber.onNext` call does not necessarily correspond to one DATA frame or TCP packet. Byte/network boundaries are not guaranteed to align with business record boundaries.
- HPACK compresses **HTTP header fields**, not JSON/file bodies automatically. Whether a body is compressed via `Content-Encoding` and codecs is a separate concern.

HTTP/2 **does not eliminate head-of-line blocking at the TCP layer**: if a TCP segment is lost, data across multiple streams on that connection may stall waiting for retransmission. This is why you cannot conclude "one H2 connection is always faster than multiple H1.1 connections" on every network.

## 3. Stream concurrency is bounded and must respect SETTINGS

Per RFC 9113, a peer can advertise `SETTINGS_MAX_CONCURRENT_STREAMS` to limit the number of **active streams** the other side may open. Streams in `open` or `half-closed` states count toward this limit; this value is not "the maximum number of requests the application can ever make".

If the server limits active streams to 100:

- That **does not mean** the Java client may only create 100 `CompletableFuture` instances.
- When the application submits 1,000 requests, the client implementation must respect the H2 limit—by queuing, scheduling, using permitted connections per policy, or reporting errors in specific limit/failure cases.
- There is no public Java 11 contract guaranteeing every `HttpClient` opens strictly **one** connection per origin, nor a standard builder option to force TCP connections = 1 in all scenarios.
- H2 stream limits **do not replace** application-level business concurrency limits, threads, RAM, and service connection quotas.

**Do not hard-code "100 streams is the HTTP/2 default".** Any stream limit must be verified against the actual infrastructure, and can vary by server, gateway, proxy, connection, and time.

### 3.1. Stream errors vs. connection errors

- `RST_STREAM` signals closing/canceling **one stream**. Other streams on the connection can continue.
- `GOAWAY` signals that the connection is stopping acceptance of new streams under advertised conditions; existing streams may finish depending on state.
- `REFUSED_STREAM` can indicate the request on that stream was not processed per protocol, yet **application-level retry decisions still require caution**.
- A TCP reset, TLS failure, or connection error can affect **multiple streams** simultaneously.
- An `HttpResponse` with status `429`/`503` is a genuine HTTP response; it differs from stream/transport failures occurring before a response arrives.

Java 11 `HttpClient` handles low-level H2 framing details underneath. At the application layer, you normally see `IOException`, `CompletionException` in async calls, request timeouts, or response statuses. Do not rely on exception messages from a specific JDK provider always containing the exact strings `RST_STREAM` or `GOAWAY`; inspect causes and test business scenarios.

## 4. Flow control: a shared resource of streams and connections

HTTP/2 uses **flow-control windows** **per stream** and for the **entire connection**; receivers advertise capacity for more bytes using `WINDOW_UPDATE`. Flow control applies to **DATA frames**, not all control frames. This lets a receiver stop a sender from transmitting data faster than it can process at the HTTP/2 layer.

~~~text
Stream A: fast consumer -> receive window can open further
Stream B: slow consumer -> receive window/capacity becomes constrained
                    |
The shared HTTP/2 connection also faces the connection window,
TCP congestion, and server/proxy processing capacity.
~~~

**Design implications:**

1. A slow consumer on stream B can affect shared resources. Multiplexing **reduces** certain HTTP-layer blocking, yet does not make streams completely independent.
2. There is no promise that calling `Thread.sleep(100)` inside a Java callback immediately halts the server from sending: JDK, TLS, and OS buffers still exist; measure under controlled load and conditions.
3. Custom `BodySubscriber` or `Flow.Publisher` implementations must honor Java `Flow` **backpressure** if used; requesting unbounded `request(Long.MAX_VALUE)` and pushing into an unbounded queue can exhaust RAM.
4. Flow control does not automatically solve **CPU-bound processing**, slow databases, full disks, or thousands of already-created request futures.
5. Proxies/gateways maintain separate connections and flow-control states per hop. Seeing H2 on the front leg does not prove the backend behind it uses H2.

A large unconsumed or uncancelled download can hold stream, byte buffer, and connection resources longer than expected. **Reading to completion or closing/canceling the body per lifecycle** is part of H2 resource management, not merely an API choice for consuming content.

## 5. Java 11 HttpClient: sharing one client across many requests

JDK 11 standardized the `java.net.http` module (JEP 321). `HttpClient` is built via a builder, is **immutable once built**, and can send **many requests**. It holds configuration and shares resources across requests. When repeatedly calling the same service, **reuse an appropriately configured client** rather than creating a new client for every GET.

~~~java
HttpClient client = HttpClient.newBuilder()
    .version(HttpClient.Version.HTTP_2)
    .connectTimeout(Duration.ofSeconds(3))
    .followRedirects(HttpClient.Redirect.NEVER)
    .build();
~~~

This is an **illustrative snippet inside a method**, requiring imports for `java.net.http.HttpClient` and `java.time.Duration`. Java 11 defaults to preferring `HTTP_2` when version is omitted; `version(HTTP_2)` makes intent explicit here, though it **does not guarantee requests actually run over H2**.

### 5.1. Options actually available in Java 11

| Configuration | Purpose | What not to infer |
| --- | --- | --- |
| `version(HTTP_2)` | Prefer HTTP/2 when connection permits. | Cannot force server/proxy to support H2; does not pin a single connection. |
| `version(HTTP_1_1)` | Request H1.1 preference for compatibility/testing. | Does not mean every request opens a new connection. |
| `connectTimeout(duration)` | Bounds establishing a **new connection**. | Not the total deadline for the request/body streaming; does not act as a connect timeout when reusing an existing connection. |
| `followRedirects(policy)` | Chooses automatic redirect policy. | Does not guarantee redirects are safe or same-origin/protocol. |
| `proxy(ProxySelector)` | Selects proxy per configuration. | Proxies may restrict H2 capability; behavior differs from direct connections. |
| `executor(executor)` | Supplies executor for async/dependent tasks. | Not a switch setting concurrent HTTP/2 streams = thread count. |
| `sslContext/sslParameters` | Configures TLS per architecture. | Do not tamper with ALPN lists to force H2 or disable certificate checks. |
| `cookieHandler/authenticator` | Shared cookie/auth policy. | Credential/cookie sharing across origins must be controlled by security rules. |

**Crucial version detail:** the `HttpClient` API in **JDK 11 has no `close()`, `shutdown()`, or `shutdownNow()` as a public lifecycle contract**; do not write `try (HttpClient client = ...)` when targeting Java 11 source. Newer JDKs add lifecycle methods, yet this lesson must compile on Java 11.

For JDK 11, prefer **a small number of long-lived clients with sensible configuration**, proper response/stream consumption, and explicit lifecycle management of any **application-supplied executor**. Never shut down the executor while shared requests are still running; nor should you rely on internal `jdk.httpclient...` properties that are not part of the public configuration contract.

### 5.2. Do not confuse HttpClient with HttpRequest.Builder

Once built, `HttpClient` can be shared across threads per the HTTP client contract; the **mutable builder** is not meant for concurrent mutation by multiple threads. Create a separate `HttpRequest` for each request. If two endpoints require different truststores, proxies, or cookie policies, use separate clients for proper isolation—not to get "one connection per request".

## 6. Preference vs. negotiated version: only the response proves the actual version

~~~java
HttpClient client = HttpClient.newHttpClient();

HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://example.com/"))
    .GET()
    .build();

HttpResponse<Void> response = client.send(
    request, HttpResponse.BodyHandlers.discarding());

System.out.println("preferred=" + client.version());
System.out.println("override.present=" + request.version().isPresent());
System.out.println("actual=" + response.version());
~~~

This is an **illustrative snippet**, requiring imports for `java.net.URI`, `java.net.http.*`, and `IOException`/`InterruptedException` handling; public URLs may depend on network/proxy and actual output will vary.

- `client.version()` is the **default preference**, typically `HTTP_2` in Java 11.
- `request.version()` returns `Optional<Version>`: if the request **sets no override**, the Optional is empty and the client's preference is used when sending.
- `response.version()` reflects the **actual HTTP version of the response**: `HTTP_2` or `HTTP_1_1` in JDK 11.
- `response.statusCode()` is the HTTP status and does not prove H2 or H1.1.
- If the request fails on DNS/TLS/timeout before a response arrives, **there is no `response.version()`** to log; record a `NO_RESPONSE` state instead.

### 6.1. HTTPS, ALPN, and fallback

Over HTTPS, HTTP/2 is typically negotiated via TLS **ALPN**: `h2` for H2, `http/1.1` for H1.1. In architectures with proxies, TLS termination, or load balancers, the client→gateway hop may use H2 while the gateway→backend hop uses H1.1.

Over cleartext `http://` without TLS/ALPN, upgrading to **h2c** depends on the server, proxy, and client capabilities. **Do not** treat `version(HTTP_2)` on an `http://127.0.0.1` URL as proof that H2 was used.

For that reason, the local demo below intentionally uses an HTTP/1.1 server: it proves **reusing `HttpClient`, bounding concurrent requests, and observing fallback**, without pretending to be an H2 benchmark. Proving H2 multiplexing requires an **HTTPS fixture genuinely advertising `h2` via ALPN** plus server/proxy stream/connection observability.

## 7. Managing concurrency at the application layer

H2 multiplexing does not turn an API into a service with infinite resources. If an application does:

~~~java
for (int i = 0; i < 100_000; i++) {
    futures.add(client.sendAsync(
        requestFor(i), HttpResponse.BodyHandlers.ofByteArray()));
}
~~~

This **deliberately illustrates the hazard**, where `futures` and `requestFor` are application-defined. Creating 100,000 futures does not mean 100,000 streams run simultaneously; however, it still places heavy pressure on heap, queues, timers, the HTTP client, the server, and response buffers. If each response is 1 MiB using `ofByteArray()`, holding many responses can cause memory usage to spike rapidly.

**Apply protocol-independent limits:**

- `maxRequestsInFlight`: requests sent that have not yet finished and released resources.
- `maxBodyBytes` and `maxBytesInFlight`: bytes currently being read/buffered, especially when using `ofByteArray` or intermediate buffers.
- `maxQueuedOperations`: bound waiting tasks instead of unbounded queues.
- `requestTimeout` and an end-to-end deadline covering body receipt, parsing, and writing to sinks.
- `perOriginLimit` when talking to multiple hosts/services, preventing one slow origin from exhausting the entire budget.
- `cancellation/cleanup` when callers cancel or a circuit breaker trips.
- Distinguish metrics for **logical requests**, **active H2 streams**, **TCP connections**, **pending futures**, and **threads**.

One easy-to-test approach is **sending in small batches**; this is simple, though it leaves idle gaps between batches and does not maximize throughput. In production, use a semaphore, bounded executor, or reactive pipeline managing permits—acquiring a permit **before sending** and releasing it only when **the entire body/lifecycle** finishes.

### 7.1. Bounding with a Semaphore — mind where the permit is released

Illustrative snippet for a handler that **accumulates the complete body**:

~~~java
Semaphore slots = new Semaphore(16);

slots.acquire();
CompletableFuture<HttpResponse<byte[]>> future;
try {
    future = client.sendAsync(
        request, HttpResponse.BodyHandlers.ofByteArray());
} catch (RuntimeException ex) {
    slots.release();
    throw ex;
}
future.whenComplete((response, error) -> slots.release());
~~~

This is an **illustrative snippet** requiring imports for `java.util.concurrent.Semaphore`/`CompletableFuture` alongside HTTP APIs, plus handling `InterruptedException` from `acquire()`. `ofByteArray()` completes after the body has been accumulated; the permit is released once the future finishes. This code can still block the thread calling `acquire` and retain full byte arrays in RAM until the caller releases them; size memory budgets appropriately.

**Do not copy this release logic verbatim to `BodyHandlers.ofInputStream()`.** With `ofInputStream()`, the HTTP future can complete **as soon as the body stream is available**, while the application is still reading. Releasing the permit upon future completion then allows more open bodies than intended; release **after reading/closing the InputStream**. Similarly with `ofPublisher()`, release when the subscriber reaches a terminal event or cancels, not merely when the response object is constructed.

If completion callbacks perform slow work, isolate them on a suitable executor and resource pool; never let a future callback indefinitely block HTTP client I/O tasks.

## 8. Response body lifecycle directly impacts connection resources

### 8.1. BodyHandlers retain resources differently

| Java 11 Handler | When to use | Lifecycle / risk |
| --- | --- | --- |
| `BodyHandlers.discarding()` | Only status/headers needed; discard body. | JDK consumes and discards the body; still wait for future completion in async calls. |
| `BodyHandlers.ofString(UTF_8)` | Small, bounded text/JSON. | Holds entire body as a String; unsuitable for very large files. |
| `BodyHandlers.ofByteArray()` | Small binary needing raw bytes. | Entire byte array held in RAM; concurrency × body size is hazardous. |
| `BodyHandlers.ofFile(path)` | Download file to disk. | Validate path/permissions/size/partial files and clean up on error. |
| `BodyHandlers.ofInputStream()` | Consumer processes chunk by chunk. | `HttpResponse` can arrive before body finishes; **must read/close stream**. |
| `BodyHandlers.ofPublisher()` | Reactive consumer controlling demand. | **Subscribe only once**; consume until terminal signal or `cancel`. |

Proper example when streaming a large file:

~~~java
HttpResponse<InputStream> response = client.send(
    request, HttpResponse.BodyHandlers.ofInputStream());

if (response.statusCode() != 200) {
    try (InputStream ignored = response.body()) {
        // Decide whether to drain/close the body on the error branch.
    }
    throw new IOException("Unexpected HTTP status");
}

try (InputStream in = response.body()) {
    byte[] buf = new byte[8192];
    int n;
    long total = 0;
    while ((n = in.read(buf)) != -1) {
        if (n > MAX_BYTES - total) {
            throw new IOException("Response exceeds limit");
        }
        total += n;
        sink.write(buf, 0, n);
    }
}
~~~

This is an **illustrative snippet** requiring imports for `InputStream` and `IOException`; `sink` and `MAX_BYTES` are application-defined. When status/headers fail checks, **close the stream rather than leaving it dangling**. For large or untrusted bodies, write to a temp file and verify before publishing. If the consumer neither reads nor closes the stream, the request/connection can keep holding resources and impact other streams.

### 8.2. Flow subscriber receiving List<ByteBuffer>

~~~java
HttpResponse<Flow.Publisher<List<ByteBuffer>>> response =
    client.send(request, HttpResponse.BodyHandlers.ofPublisher());

Flow.Publisher<List<ByteBuffer>> publisher = response.body();
publisher.subscribe(subscriber);
~~~

This is an **illustrative snippet** requiring imports for `java.util.concurrent.Flow`, `java.util.List`, and `java.nio.ByteBuffer`. `subscriber` must conform to `Flow.Subscriber<List<ByteBuffer>>` and handle completion/cancellation properly.

One `request(1)` call on `Flow.Subscription` requests **one `List<ByteBuffer>` item**, not one byte and not one HTTP/2 frame. Each `ByteBuffer` has `remaining()` unread bytes. If downstream is slow, do not copy every buffer into an unbounded queue; process batch by batch and issue controlled demand.

When a user cancels a download, `InputStream.close()` or subscription `cancel()` can halt further reading and free some resources, yet **does not prove the server immediately stopped sending bytes at that instant**: TLS/kernel/JDK buffers already exist in flight. Do not rely on exact bytes written by the server as a portable cancellation invariant.

### 8.3. Do not ignore end-of-body errors just because HTTP 200 arrived

With `ofInputStream()`, a `statusCode()==200` response can return before the full body has been transmitted; during subsequent `read` calls, the connection can drop or the stream can reset. Only report `COMPLETED` once the entire body has been consumed/verified per contract, and only rename temp files after size/hash/schema checks pass. This guards against corrupt/partial files on H2 or network failures.

## 9. Timeouts, executors, and connection reuse

~~~java
HttpClient client = HttpClient.newBuilder()
    .version(HttpClient.Version.HTTP_2)
    .connectTimeout(Duration.ofSeconds(5))
    .build();

HttpRequest req = HttpRequest.newBuilder(uri)
    .timeout(Duration.ofSeconds(20))
    .GET().build();
~~~

Illustrative snippet; `uri` is a valid, controlled URI. `connectTimeout` applies **when establishing a new connection**; if an existing pooled connection is reused, no new connection is opened and this timeout does not apply to connection creation. `req.timeout` is the per-API request timeout; for responses returning an early body stream, design an additional **end-to-end deadline** covering consumer read/parse/write time.

When using a custom `ExecutorService` via `builder.executor(executor)`:

- The executor runs async/dependent tasks per contract; it is **not** a public API for setting the maximum number of H2 streams.
- Never pass a single-threaded executor where callbacks can wait on each other and deadlock; avoid heavy unbounded blocking I/O inside callbacks.
- The application manages shutting down the executor **after requests and body consumers using it have completed**. Shutting down early can cause futures to fail or tasks not to run.
- Never create a new client + executor per request: beyond connection overhead, this risks thread leaks.
- Bound workload with explicit policies (semaphores, bounded queues, deadlines), rather than inferring limits from thread pool size.

### 9.1. HTTP client is not a public connection-pooling API

Java 11 `HttpClient` manages connection resources at the implementation level. The public API does not let you enumerate or close individual TCP sockets, read stream IDs, or directly set `SETTINGS_MAX_CONCURRENT_STREAMS`. Actual pool/connection counts can differ across runtimes, TLS, proxies, servers, and traffic patterns.

When aiming for **"fewer connections"**, reuse `HttpClient`, use HTTPS H2 when compatible, consume/close bodies properly, bound concurrency, and **measure connection counts via network/server observability**. Never rely on private APIs, Reflection, or unguaranteed JDK-internal knobs to build production contracts.

## 10. Offline Java 11 demo: bounded concurrency, verifying fallback

This program uses a **local** HTTP/1.1 server on loopback, a single `HttpClient` preferring HTTP/2, and sends 6 GETs in three batches, **at most 2 in-flight requests per batch**. Outputs are read in deterministic index order after each batch completes, regardless of which network request finished first.

**Verifiable goals:** reusing one client across multiple requests; bounding active `sendAsync` calls; actual `response.version()` being HTTP/1.1 when the server only supports H1.1; concurrency not requiring one Java thread per logical stream.

**Do not use this demo to claim HTTP/2 multiplexing was tested:** `com.sun.net.httpserver.HttpServer` in JDK 11 is an HTTP/1.1 server. Real H2 testing follows the demo.

Save file **`BoundedHttpClientDemo.java`**:

~~~java
import com.sun.net.httpserver.HttpServer;
import java.io.OutputStream;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public final class BoundedHttpClientDemo {
    private BoundedHttpClientDemo() {
    }

    public static void main(String[] args) throws Exception {
        HttpServer server = HttpServer.create(
            new InetSocketAddress(
                InetAddress.getByName("127.0.0.1"), 0), 0);
        ExecutorService serverWorkers =
            Executors.newFixedThreadPool(3);

        server.setExecutor(serverWorkers);
        server.createContext("/item/", exchange -> {
            try {
                String path = exchange.getRequestURI().getPath();
                String id = path.substring("/item/".length());
                byte[] body = ("ok-" + id).getBytes(
                    StandardCharsets.UTF_8);

                exchange.getResponseHeaders().set(
                    "Content-Type", "text/plain; charset=utf-8");
                exchange.sendResponseHeaders(200, body.length);
                try (OutputStream out = exchange.getResponseBody()) {
                    out.write(body);
                }
            } finally {
                exchange.close();
            }
        });
        server.start();

        try {
            HttpClient client = HttpClient.newBuilder()
                .version(HttpClient.Version.HTTP_2)
                .connectTimeout(Duration.ofSeconds(3))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

            String base = "http://127.0.0.1:" +
                server.getAddress().getPort() + "/item/";
            System.out.println("client.preferred=" + client.version());
            System.out.println("batch.max.inflight=2");

            for (int begin = 0; begin < 6; begin += 2) {
                List<CompletableFuture<HttpResponse<String>>> batch =
                    new ArrayList<>();

                for (int i = begin; i < begin + 2; i++) {
                    HttpRequest request = HttpRequest.newBuilder(
                            URI.create(base + i))
                        .timeout(Duration.ofSeconds(5))
                        .GET()
                        .build();

                    batch.add(client.sendAsync(
                        request,
                        HttpResponse.BodyHandlers.ofString(
                            StandardCharsets.UTF_8)));
                }

                CompletableFuture.allOf(
                    batch.toArray(new CompletableFuture[0])).join();

                for (int index = 0; index < batch.size(); index++) {
                    int id = begin + index;
                    HttpResponse<String> r = batch.get(index).join();
                    if (r.statusCode() != 200
                            || r.version() != HttpClient.Version.HTTP_1_1
                            || !("ok-" + id).equals(r.body())) {
                        throw new AssertionError("Unexpected response");
                    }

                    System.out.println(
                        id + " " + r.version() + " " +
                        r.statusCode() + " " + r.body());
                }
            }
        } finally {
            server.stop(0);
            serverWorkers.shutdownNow();
        }
    }
}
~~~

Compile/run with JDK 11, source saved as UTF-8. Module `jdk.httpserver` is used **only for the test fixture**:

~~~bash
javac -encoding UTF-8 --add-modules jdk.httpserver BoundedHttpClientDemo.java
java --add-modules jdk.httpserver BoundedHttpClientDemo
~~~

**Exact expected stdout if loopback works and all assertions pass:**

~~~text
client.preferred=HTTP_2
batch.max.inflight=2
0 HTTP_1_1 200 ok-0
1 HTTP_1_1 200 ok-1
2 HTTP_1_1 200 ok-2
3 HTTP_1_1 200 ok-3
4 HTTP_1_1 200 ok-4
5 HTTP_1_1 200 ok-5
~~~

**Step by step:**

1. `HttpServer` binds an ephemeral port on `127.0.0.1`. Each `/item/i` path returns `ok-i`. No Internet/certs are used; the test requires loopback socket permission.
2. The server uses a 3-thread executor to process requests, though **one cannot infer one thread = one H2 stream**. Here the server is HTTP/1.1 only.
3. The client is built **once**, sets preferred version `HTTP_2`, and is reused for 6 GETs.
4. Each batch adds strictly **two** `sendAsync` futures before awaiting `allOf(...)`. The next batch starts only after the previous batch finishes; thus at most two sent, incomplete requests exist at any moment in the demo.
5. `ofString` accumulates the small body before the future completes; hence batch completion also means both response bodies have been read.
6. The print loop iterates by index rather than future completion order, keeping stdout **deterministic** even when two requests run concurrently.
7. `HTTP_1_1` does not contradict `client.preferred=HTTP_2`; the local endpoint does not support H2. Reading `response.version()` reveals the actual version.
8. `server.stop(0)` and `shutdownNow()` clean up the **server fixture executor**; `HttpClient.close()` is never called (it does not exist in the JDK 11 API).
9. This is **batching**, not a production connection-pool policy. In production, a semaphore/bounded queue keeps the pipeline fed continuously without waiting for fixed pairs.
10. If loopback binding is denied, times out, or hits an I/O error, the program can throw an exception before printing full stdout; do not misinterpret that as a different HTTP/2 result.

## 11. Measuring real HTTP/2: using an HTTPS server supporting ALPN h2

To verify an H2 environment, you need an HTTPS endpoint **supporting `h2` via ALPN**, not the HTTP/1.1 demo above. Build a CLI probe accepting an authorized target URL. Do not assume fixed stdout for actual version: CDNs, TLS termination, proxies, origins, and timing can change outcomes.

Save file **`H2VersionProbe.java`**:

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class H2VersionProbe {
    private H2VersionProbe() {
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            System.err.println(
                "Usage: java H2VersionProbe https://host/path");
            return;
        }

        URI uri = URI.create(args[0]);
        if (!"https".equalsIgnoreCase(uri.getScheme())) {
            throw new IllegalArgumentException("HTTPS required");
        }

        HttpClient client = HttpClient.newBuilder()
            .version(HttpClient.Version.HTTP_2)
            .connectTimeout(Duration.ofSeconds(5))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

        HttpRequest request = HttpRequest.newBuilder(uri)
            .timeout(Duration.ofSeconds(15))
            .GET().build();

        HttpResponse<Void> response = client.send(
            request, HttpResponse.BodyHandlers.discarding());

        System.out.println("preferred=" + client.version());
        System.out.println("actual=" + response.version());
        System.out.println("status=" + response.statusCode());
        System.out.println("uri=" + response.uri());
    }
}
~~~

Commands:

~~~bash
javac --release 11 H2VersionProbe.java
java H2VersionProbe https://example.com/
~~~

**Predictable first line when the request succeeds:**

~~~text
preferred=HTTP_2
~~~

The `actual`/`status`/`uri` lines depend on the endpoint and network path. Against a clearly verified H2 fixture, the **expected test assertion** is `response.version() == HttpClient.Version.HTTP_2`. If `HTTP_1_1` is returned, inspect ALPN, proxies, certificates, h2 enablement, and request overrides. Never try to "enable H2" with manual `Upgrade` headers or by disabling TLS certificate checks.

**The probe does not prove connection count or concurrent stream count**; to prove multiplexing, combine **multiple concurrent GETs to the same H2 origin** with access logs/frame traces on the server/gateway itself, verifying stream IDs and connection IDs. Do not infer connection counts from future counts.

**Security:** This is a CLI tool for authorized URLs. Do not turn it into a public HTTP endpoint accepting arbitrary URLs without a scheme/host/IP allowlist, blocking of loopback/private/cloud-metadata ranges, DNS rebinding protection, and redirect controls. Untrusted external URLs can introduce SSRF.

## 12. Testing real H2 multiplexing

When infrastructure needs confirmation that "requests actually multiplexed", maintain a **controlled H2 test fixture**:

1. HTTPS server with TLS/ALPN `h2`, valid test certificates, and a stable entry point.
2. One origin, one reused `HttpClient`, multiple concurrent `sendAsync` calls.
3. On the client, assert `response.version()==HTTP_2` for each received response and verify content/status.
4. On the server/proxy, record **connection ID** and **stream ID** (or equivalent H2 trace). Confirm at least two streams are active **simultaneously** on the same connection if that is the specific test goal.
5. Check the fixture's SETTINGS limits and application concurrency bounds; do not force a value unsupported by the server.
6. Run one slow response and one fast response: verify the fast response can still make progress; do not assert completion within an exact X ms under a non-deterministic scheduler.
7. Test stream cancel/reset, server GOAWAY, and connection failure in separate scenarios. Distinguish single-stream failures from failures affecting multiple streams.
8. Measure CPU/heap/FDs/network and timeouts under moderate load, rather than just timing a single GET.

An HTTP/1.1 fixture like `jdk.httpserver.HttpServer` **cannot** confirm H2 multiplexing. Nor is a public CDN a reliable CI fixture for checking stream IDs: its configuration can change outside your control.

### 12.1. Deterministic unit tests without networking

Builder/preference properties can be tested directly on Java 11:

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class Http2ConfigurationTest {
    @Test
    void clientPrefersHttp2() {
        HttpClient client = HttpClient.newHttpClient();
        assertEquals(HttpClient.Version.HTTP_2, client.version());
    }

    @Test
    void requestUsesClientPreferenceUnlessOverridden() {
        HttpRequest inherited = HttpRequest.newBuilder(
            URI.create("https://example.com/")).GET().build();
        assertFalse(inherited.version().isPresent());

        HttpRequest pinned = HttpRequest.newBuilder(
            URI.create("https://example.com/"))
            .version(HttpClient.Version.HTTP_1_1)
            .GET().build();
        assertEquals(HttpClient.Version.HTTP_1_1,
            pinned.version().orElseThrow());
    }
}
~~~

This is a **JUnit Jupiter 5.x class** usable when the project has a JDK 11-compatible test dependency/runner; JUnit is not part of Java SE. It sends no requests and **does not** prove the negotiated HTTP version or multiplexing. Testing the negotiated version requires a real server as shown earlier.

## 13. Retrying on stream/connection failure: replayable does not mean safe

Multiplexing introduces failure modes while multiple requests are in flight simultaneously:

| Situation | Observable outcome | How to handle |
| --- | --- | --- |
| Single stream receives RST_STREAM | That request fails; other streams can keep running. | Log cause; check whether request is retryable per contract. |
| Connection reset / GOAWAY | One or more requests may lack complete responses. | Check sent/processed state; never assume "no POST ran". |
| Server lowers MAX_CONCURRENT_STREAMS | New requests may wait/be scheduled per implementation. | Bound load, monitor queue/timeouts, honor peer settings. |
| TLS handshake fails | No HTTP response. | Check certificates, trust, SNI/ALPN/proxy; never disable TLS verification. |
| Mid-body timeout | Status may have arrived yet body is incomplete. | Cancel/clean up, do not publish partial files, retry per idempotency. |
| 429 or 503 | Real HTTP response arrived. | Honor `Retry-After`, backoff, and business policy. |
| 200 with bad checksum | HTTP exchange completed, yet data is invalid. | Reject publishing, report integrity error. |

**Especially for POST/PUT:** If the client receives no response due to a connection error, the server **may still have executed the side effect**. Do not default to automatically retrying or resending every request upon seeing an H2 error. Use idempotency keys, transaction IDs, status reconciliation, or appropriate business protocols. `HttpRequest.BodyPublisher` must also be able to **replay data** if the HTTP client resends under policy; a one-shot InputStream cannot be replayed.

**Do not equate `REFUSED_STREAM` with every `IOException`**; the protocol permits certain safe retry semantics under specific conditions, yet a generic exception does not confirm the server never processed the request.

## 14. Connection reuse and measuring instead of guessing

Reliable measurement methods, when you have observability access in the environment:

- **Client-side:** `client.version()` for preference, `request.version()` for request override, `response.version()` for actual. Record status, latency, bytes, timeout/errors, and pending futures count.
- **Server/gateway:** access logs with connection ID, H2 stream ID, TLS ALPN, active stream count, and SETTINGS; identify the exact hop.
- **OS/network:** TCP connection counts, socket states, bandwidth, retransmissions/loss, TLS handshake counts, and proxy statistics.
- **Application:** bounded queue depth, in-flight requests, open body readers, executor saturation, heap/RSS/GC, and disk/file handles.

**Do not infer "future count == active streams"**, nor "`response.version() == HTTP_2` means only one TCP connection is used". The system may open new connections to replace old ones, serve other origins, or satisfy policy/network conditions. If a gateway terminates TLS, the backend HTTP version may differ completely from the client→gateway leg.

Safe telemetry note: URIs can contain queries/tokens/PII; never use raw URLs as high-cardinality metric labels, and never record raw bodies or Authorization headers. Use approved route templates/host aliases, error codes, and correlation IDs.

## 15. Benchmarking HTTP/1.1 and HTTP/2 properly

### 15.1. Meaningful metrics

| Metric | Why it matters |
| --- | --- |
| p50 / p95 / p99 latency | Tail latency can spike when the server/connection saturates. |
| Throughput (requests/s, bytes/s) | H2 multiplexing can improve utilization under many concurrent GETs. |
| Active connections and H2 streams | Verifies connection reuse benefits and server limits. |
| Error/timeout/cancel rate | Never trade higher failure rates for raw throughput. |
| CPU/heap/GC/FD/thread count | Measures resource cost on client and server. |
| TLS handshakes/connection churn | Creating too many HttpClient instances destroys reuse benefits. |
| Queue depth, backpressure, and flow-control stalls | Identifies bottlenecks when consumers or servers slow down. |

### 15.2. Fair comparisons

- Use the **same endpoint**, payload, schema, authentication, cache state, and network infrastructure.
- Verify the actual HTTP version via `response.version()`, not just preference.
- Warm up connections/JIT and run multiple trials; document JDK, server, proxy, and environment configuration.
- Compare multiple concurrency levels (1, 2, 10, 50, ...), small and large files, fast/slow consumers.
- Keep retries, redirects, keep-alive, TLS, compression, and workload consistent.
- Separate network overhead from API/DB processing time; an endpoint bottlenecked on a database will not magically get faster by enabling H2.
- Set a load budget to avoid turning benchmarks into a production DoS. Use an authorized load-test environment.

**Accurate conclusion:** HTTP/2 often improves efficiency when many exchanges hit the same origin over a healthy connection, yet it remains subject to **TCP head-of-line blocking**, flow control, server limits, and contention. Never promise H2 is always faster than H1.1; measure against your application's own workload.

## 16. Common mistakes and fixes

| Misconception / bad code | Consequence | Fix |
| --- | --- | --- |
| `client.version()==HTTP_2` → concludes multiplexing is active | Reflects preference only; may fall back to H1.1. | Read `response.version()` and inspect server-side H2 traces. |
| Creating a new `HttpClient` per request | Loses connection/resource sharing, increases overhead. | Reuse clients under appropriate policies. |
| Calling `HttpClient.close()` in Java 11 | API does not exist for target JDK 11. | Manage bodies/executors; use public APIs of the target version. |
| 10,000 `sendAsync` calls means 10,000 streams | Wrong: H2 stream limits and client scheduling apply. | Bound app concurrency; measure actual streams/queues. |
| Assuming H2 always uses a single connection | Connections can be replaced or added as needed. | Observe connection IDs and infrastructure metrics. |
| Thinking flow control means no byte budget needed | App/OS buffers still consume RAM. | Bound bytes, queues, and consumer concurrency. |
| Using `ofByteArray` for many large concurrent files | Accumulates huge bodies on the heap. | Stream/save to files and bound bytes/concurrency. |
| Releasing semaphore permit when `ofInputStream` future completes | Body may still be open and occupying a stream. | Release after consuming/closing the body. |
| Not reading/closing InputStream | Can hold connection/stream resources open. | `try-with-resources`, or cancel on abort. |
| Using `Thread.sleep` as proof of H2 backpressure | Buffers and schedulers make results inconclusive. | Measure producer/window/queue with controlled fixtures. |
| Calling `request(1)` thinking it yields one byte | Flow element is `List<ByteBuffer>`. | Read each `ByteBuffer`'s `remaining()`, manage demand. |
| Treating `Content-Length` from an empty array as total size | Does not reflect actual received bytes and protocol framing. | Count `n` on each `read`; verify file size/hash. |
| Relying on one successful `sendAsync` to prove H2 | No concurrency or stream overlap occurred. | Send multiple concurrent requests to an H2 fixture and observe IDs. |
| Trying to force ALPN with an HTTP header | Wrong layer; H2 over HTTPS uses TLS ALPN. | Use HttpClient/TLS stack and standards-compliant h2 server. |
| Disabling TLS verification to test multiplexing | MITM exposure, hides config bugs. | Fix certificates/trust and verify ALPN safely. |
| Retrying POST blindly on stream/connection error | Can duplicate transactions. | Idempotency/reconciliation and conditional retries. |
| Relying on private JVM pool knobs as a contract | Unstable across JDKs/updates. | Public API + measured behavior + app-level limits. |
| Confusing HPACK with body gzip | Bodies are not automatically compressed. | Configure/decompress `Content-Encoding` separately. |

## 17. Practice exercises

**Exercise 1 — model:** Draw 6 concurrent GETs to the same HTTPS origin. Explain the difference between 6 requests, 6 HTTP/2 streams, and the actual TCP connection count. Why can you not conclude "6 requests = 6 sockets"?

**Exercise 2 — measuring fallback:** Run `BoundedHttpClientDemo.java`. Explain why `client.preferred=HTTP_2` while all six actual lines print `HTTP_1_1`. Explain why the demo does not prove H2 multiplexing.

**Exercise 3 — bounding concurrency:** Change batch size from 2 to 3 and verify last-batch logic. Write a Semaphore-based design keeping at most 3 requests continuously in flight; guarantee the permit is released only after the body is completely consumed.

**Exercise 4 — stream limit:** Suppose an H2 fixture sets `SETTINGS_MAX_CONCURRENT_STREAMS=10`. The app creates 100 concurrent futures. Name at least three resources still consumed and how to test queue/timeout behavior without assuming the server opens extra connections.

**Exercise 5 — Flow:** Build a consumer using `BodyHandlers.ofPublisher()` and `Flow.Subscription.request(1)` after processing each batch. Explain why one `List<ByteBuffer>` can contain many bytes, and why data must not be queued unboundedly.

**Exercise 6 — body lifecycle:** With `ofInputStream()`, why can the future complete before the file finishes downloading? Write `try-with-resources`, add a byte budget, and clean up the temp file if the stream fails.

**Exercise 7 — HTTP/2 test:** Using an H2 test fixture with TLS/ALPN, log connection IDs and stream IDs. How do you prove two streams overlapped on the same connection without assuming one `read` equals one frame?

**Exercise 8 — incident:** The server sends GOAWAY while multiple requests are running. List the information to log to tell which requests finished, which have no response yet, and when retries are safe; why must POST be handled carefully?

**Exercise 9 — performance:** Compare H1.1/H2 at concurrency=1 and concurrency=30 for 1 KiB and 1 MiB responses. Pick at least four metrics to collect; explain why packet loss can prevent H2 from outperforming H1.1.

**Exercise 10 — proxy:** Diagram Java client → API gateway → backend; first hop H2, second hop H1.1. State exactly what `response.version()` observes and which hop's logs confirm the backend uses H1.1.

**Exercise 11 — executor:** Supply a custom executor to the client and shut it down while requests remain active. What are the risks? Propose a proper lifecycle for the executor and shared client in Java 11.

**Exercise 12 — fault testing:** Simulate a server resetting a single stream without resetting the connection. Distinguish how that error is observed compared to an entire TCP/TLS connection drop affecting multiple streams.

## 18. Pre-production HTTP/2 checklist

1. **Protocol contract:** do services/proxies support H2 via HTTPS ALPN? Has the actual version been verified with `response.version()`?
2. **Reuse:** is `HttpClient` reused across matching proxy/TLS/auth/cookie policies instead of created per request?
3. **Concurrency:** are max in-flight/queue/budget limits set per origin and application-wide?
4. **Body:** are all streaming responses read to completion or closed/canceled? Are large bodies streamed rather than buffered in RAM?
5. **Flow control:** are H2 connection windows, stream windows, server concurrent stream limits, and internal buffering accounted for?
6. **Executor:** if supplying a custom executor, who owns and closes it; can callbacks block long or deadlock?
7. **Timeouts:** are connect timeout, request timeout, and total pipeline deadline clearly separated?
8. **Retry:** are HTTP statuses, stream errors, connection errors, timeouts, and request idempotency properly categorized?
9. **Proxy:** is the protocol at each hop clearly known, without assuming H2 on the front end means H2 to the backend?
10. **Testing:** are local HTTP/1.1 tests, H2/ALPN fixtures, and cancel/reset scenarios covered at the right layers?
11. **Observability:** are actual protocol, server connection/stream counts, p95/p99, queue depth, and memory/FDs tracked without leaking sensitive data?
12. **Java version:** is source verified to target Java 11 without calling `HttpClient.close()` or HTTP/3 APIs present only in other runtimes?

## 19. Official documentation and conclusion

- [Java SE 11 — HttpClient](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html): shared HTTP client, immutable after build, `send`/`sendAsync`, `version`.
- [Java SE 11 — HttpClient.Builder](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.Builder.html): `version`, proxy, connect timeout, executor, redirect, and TLS configuration.
- [Java SE 11 — HttpResponse](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.html): `response.version()` as actual version; response body lifecycle.
- [Java SE 11 — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html): `ofString`, `ofInputStream`, `ofPublisher`, `ofFile`.
- [Java SE 11 — Flow](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/concurrent/Flow.html): backpressure and `Flow.Subscription`.
- [JEP 321 — HTTP Client API](https://openjdk.org/jeps/321): Java 11 standardized HTTP Client.
- [RFC 9113 — HTTP/2 (2022)](https://www.rfc-editor.org/rfc/rfc9113.html): current RFC for HTTP/2, multiplexing, streams, SETTINGS, flow control, GOAWAY, and connection management; obsoletes RFC 7540.

**Remember:** HTTP/2 **allows multiple streams over one connection**, rather than promising a fixed connection count or unlimited resources. In Java 11, reuse one `HttpClient` per policy, verify `response.version()`, enforce **concurrency/body budgets**, consume or close streams properly, and test with a real H2 fixture. **Multiplexing is a protocol capability; resource bounds and request correctness remain the application's responsibility.**
