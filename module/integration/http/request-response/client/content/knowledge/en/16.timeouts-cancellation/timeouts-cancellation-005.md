# Header Timeout and Streaming Body Read Timeout

## 1. Why Can an HTTP Request Receive 200 OK and Still "Hang"?

Imagine an application downloading a report from a partner service. After 300 ms, the server returns:

```http
HTTP/1.1 200 OK
Content-Type: application/octet-stream
Transfer-Encoding: chunked
```

Yet the server sends only a few bytes every 10 seconds or stops transmitting at 90% of the file. A timer measuring only from sending the request until receiving **response headers** reports "succeeded in 300 ms", while the user waits endlessly and the socket stays tied up. If the client sets a 15-second "read timeout" while the server sends one byte every 14 seconds, some implementations still never expire because no **continuous period of silence** exceeds 15 seconds.

The symmetric failure also occurs: TCP/TLS connects rapidly and the request finishes sending, yet the server takes 20 seconds to return the **status line and headers**. Here, the connect timeout already finished its job; the bottleneck sits in waiting for the initial response.

This lesson belongs to the **Timeouts and Cancellation** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module, supporting reliable HTTP client design: URIs, headers, methods, responses, authentication, timeouts, retries, connections, observability, and abnormal network testing. We focus on two phases often conflated:

- **Waiting for response headers:** from sending/completing the request until receiving enough of the status line and headers to expose an HTTP response.
- **Reading the response body as a stream:** reading chunks/bytes until EOF, encompassing gaps between reads, transfer speed, and total elapsed time.

Tied closely to these are **overall deadline**, **cancellation**, connection reuse, and truncated stream errors.

**After this lesson**, you will be able to distinguish the timeout clocks; pick appropriate settings for JDK HttpClient, OkHttp, Apache HttpClient 5, and Spring WebClient/Reactor Netty; write code that reads and closes response streams cleanly; test slow headers, slow bodies, "drip-feed" transfers, and abrupt disconnects; and determine when retries risk duplicate data processing.

> Example scope: Java 17, Spring Framework 6.x, Reactor Netty 1.1/1.2, Apache HttpClient 5, and OkHttp 4.x/5.x. Method names, defaults, and semantics can vary across releases and chosen transports. Do not impose a single definition of `readTimeout` onto every HTTP client.

## 2. Reading the Timeline: Five Distinct Clocks

```mermaid
sequenceDiagram
    participant A as Service
    participant P as Connection pool
    participant N as HTTP client/transport
    participant S as Upstream
    A->>P: Acquire connection
    Note over A,P: Pool-acquire timeout
    P-->>N: Connection reused or create new
    N->>S: DNS, TCP, TLS, send request
    Note over N,S: Connect/TLS/send constraints
    S-->>N: HTTP status + response headers
    Note over N,S: Time to response headers
    S-->>N: First body bytes
    Note over N,S: Time to first body byte
    loop Streaming body
        S-->>N: Chunk 1, chunk 2, ...
        Note over N,S: Read-idle / per-read timeout
    end
    S-->>N: End of body
    N-->>A: Body consumed / complete
    Note over A,S: Overall deadline spans all phases
```

To analyze accurately, track these milestones:

| Milestone | Symbol | Meaning |
|---|---|---|
| Request starts at client | `t0` | Start measuring business or HTTP attempt duration |
| Connection acquired and request sent | `t1` | Passed pool/connection waits and relevant request writes |
| Response headers fully received | `tH` | Client knows HTTP status, media type, content length, etc. |
| First body byte received | `tB1` | Real payload begins, may closely coincide with `tH` |
| Last body byte / EOF received | `tEnd` | Response body complete or stream ended |
| Business deadline | `tDeadline` | Latest instant allowed for completion |

Useful derived metrics:

- **Time to response headers**: `tH − t0`, or measured separately from request sent; document the starting point clearly.
- **TTFB (time to first byte)**: depending on tooling, can mean first byte of the *response overall*, not first body byte. Name metrics unambiguously: `time_to_headers` and `time_to_first_body_byte`.
- **Body transfer duration**: `tEnd − tH`, potentially very large for streaming.
- **Read-idle interval**: gap between incoming data bursts according to how the transport counts.
- **End-to-end duration**: `tEnd − t0` plus decoding/validation/business logic if required.

**Terminology warning:** Library A's `responseTimeout` may approximate "wait for response", while Library B's `responseTimeout` is implemented via a **network read-idle handler** throughout body reception. Never guess semantics from property names.

## 3. What Is Header Timeout?

An HTTP response begins with status and headers. The client only learns whether the response is 200, 404, or 503 after receiving and parsing this entire section.

Suppose a server takes 3 seconds to process before replying:

```text
t = 0.000 s: client sends GET /api/reports/42
t = 0.120 s: TCP/TLS ready, request sent
t = 3.120 s: server begins sending HTTP/1.1 200 OK + headers
t = 3.150 s: client finishes parsing response headers
t = 3.200 s: first body byte
t = 3.900 s: body complete
```

If policy allows at most 2 seconds to receive headers after sending finishes, the request must fail before `t = 3.150 s`. Raising connect timeout achieves nothing because TCP/TLS already succeeded.

### 3.1. Why Can Headers Arrive Slowly?

- Server queuing behind workers or DB resources.
- Upstream executing heavy computation before starting its response.
- Proxy/gateway buffering response headers or awaiting routing/auth results.
- HTTP/1.1 connection reuse hitting stale or constrained sockets.
- Client still waiting to acquire from the pool or finish sending the request body; if the clock starts at `t0`, those waits inflate `time_to_headers`.
- DNS, proxy CONNECT, TLS, and redirects also stretch `tH − t0`.

Determine which clocks measure **from network request start** and which measure **after request write**. For large upload requests, the server may not send response headers until the client finishes uploading. Therefore, never assume "time to headers" reflects only server CPU processing time.

### 3.2. Connect Timeout Is Not Header Timeout

| Setting | Phase captured | What it does not guarantee |
|---|---|---|
| Pool-acquire timeout | Waiting for a socket/connection from the pool | Fast server response |
| TCP connect timeout | Attempting a new TCP connection | TLS handshake, headers, or body completion |
| TLS handshake timeout | Security negotiation | Server sending headers promptly |
| Transport response-header/first-response timeout | Waiting for response to start | Entire body downloaded |
| Read-idle timeout | Period with no eligible network reads | Total body duration |
| Total deadline | Caller/operation overall budget | Server side-effect absence after cancellation |

HTTP/1.1, HTTP/2, and redirects alter how these phases unfold. No single portable API across all Java libraries sets an exact "2 seconds for headers only" rule across every backend.

## 4. What Is Streaming Body Read Timeout?

Once response headers arrive, the application consumes the body. Bodies range from a few KB of JSON to a 2 GB file, multi-record NDJSON, or Server-Sent Events (SSE) held open for hours.

**Silence-based read timeout** typically means: if no network data is read for a long enough period, abort/close reading. When new data arrives, the timer may reset.

Suppose read-idle timeout is 2 seconds:

```text
headers arrive: t = 0.2 s
chunk A:        t = 0.3 s
chunk B:        t = 1.8 s  (1.5 s after A)
chunk C:        t = 3.4 s  (1.6 s after B)
chunk D:        t = 5.0 s  (1.6 s after C)
...
EOF:            t = 60 s
```

If the transport monitors gaps between network reads and every gap stays under 2 seconds, **the read-idle timeout never fires even though the body takes 60 seconds**.

Conversely:

```text
headers: t = 0.2 s
chunk A: t = 0.3 s
no further bytes for 4 s
chunk B: t = 4.3 s
```

A 2-second read-idle timeout typically errors **before chunk B**, even if the server still intends to send data.

### 4.1. Network Read Differs from "Reading One Flux Element"

The TCP/Netty/OkHttp layer reads bytes, while the application may consume `Flux<BookDto>` decoded from NDJSON. One JSON record can span multiple TCP packets; the parser only emits `BookDto` once a complete record is assembled.

Therefore:

- **Network read-idle timeout**: checks socket/transport activity.
- **Reactive `Flux.timeout(Duration)`**: checks time between **elements emitted downstream**, not necessarily matching socket byte arrivals.
- **Business progress timeout**: checks real useful data rate/volume, e.g., "receive at least 1 MB within 10 seconds".

An upstream can drip a few bytes continuously without ever completing one JSON record. The socket sees traffic, yet downstream `Flux<BookDto>` emits nothing and times out at the application layer.

### 4.2. HTTP Chunked Encoding Is Not Always One Business Record

In HTTP/1.1, `Transfer-Encoding: chunked` frames representation transmission across chunks. A TCP segment, an HTTP chunk, and a JSON/NDJSON record are **three distinct concepts**. HTTP/2 uses data frames and streams instead. Never write timeout logic assuming "one network read = one NDJSON line".

## 5. Separating Three Policies: Idle, Total, and Minimum Progress

For streaming response bodies, **three independent limits** are often needed:

1. **Read-idle timeout**: refuse an upstream that goes silent for over N seconds.
2. **Overall deadline / max transfer duration**: the entire operation must finish within M seconds, if it is a bounded request type.
3. **Minimum progress**: for large downloads, require a minimum throughput per measurement window to mitigate *slow drip* attacks or stalls.

### 5.1. Numeric Example

Server returns 100 MB, sending 1 KB every 0.9 seconds:

- Read-idle timeout = 1 second.
- Gap between reads is only 0.9 seconds.
- Roughly 100 MB would take tens of hours.
- Read-idle timeout alone **is insufficient** to protect SLOs.

Adding a 30-second overall download deadline stops the transfer at 30 seconds. If the API legitimately serves very large files, use a minimum-progress policy rather than one tight hard deadline across all sizes—for example, cap download size, require minimum throughput, support HTTP Range resumption, and evaluate against contractual file sizes.

### 5.2. For Long-Lived Streams, "Finish in 30 Seconds" Is the Wrong Goal

SSE or event-update subscriptions can stay open for hours. For these:

- Do not set a short overall duration like a JSON-fetching REST GET.
- Configure heartbeat/idle policies, reconnect logic, and cancellation.
- Optionally enforce a **session lifetime** or rotate connections for operations without treating routine stream ends as errors.
- When downstream falls behind, enforce backpressure/memory bounds and terminate per policy.
- Ensure user/context cancellation tears down the corresponding subscription.

The right policy depends on **endpoint type**, never applying identical limits to 50 KB JSON, 5 GB files, and SSE.

## 6. Per-Library API Map: Similar Names, Different Effects

| Library | Waiting for headers/response | Reading body/stream | Whole-operation deadline | Special notes |
|---|---|---|---|---|
| JDK `java.net.http.HttpClient` | `HttpRequest.Builder.timeout` covers at least until `HttpResponse` creation, including headers | `BodyHandler` governs when `send`/body subscriber finishes; `ofInputStream` hands stream to caller to read/close | Do not treat request timeout as a portable guarantee for all `InputStream` reads after `send` returns | No separate portable builder API for OkHttp-style socket read-idle |
| OkHttp | `readTimeout` governs waits during response network reads | `readTimeout` bounds time between read operations; body is read lazily | `callTimeout` bounds entire `Call`, including receiving body | `ResponseBody` must be closed; `Call.cancel()` |
| Apache HttpClient 5 classic | `RequestConfig.responseTimeout` bounds time until response arrives per transport | Socket/read timeout can affect body; configure `ConnectionConfig`/`SocketConfig` per version | `responseTimeout` is not an absolute deadline | Multiplexing HTTP transports may not support identical semantics |
| Spring `RestClient` / `RestTemplate` | Depends on `ClientHttpRequestFactory` | Depends on backend and response extractor | Controlled additionally at adapter/service layer | Spring abstraction does not define unified semantics across backends |
| Spring `WebClient` + Reactor Netty | `HttpClient.responseTimeout` applies while awaiting response, including pre-headers per implementation semantics | Reactor Netty Javadoc describes **max interval between network reads** throughout response | Reactor `Mono.timeout` for completing publishers; separate deadlines needed for long streams | `Flux.timeout` tracks element emissions, distinct from network-read idle |
| Spring Cloud OpenFeign | `connectTimeout`, `readTimeout` via Feign and HTTP backend | Decoder/Feign body lifetime depends on backend; raw `feign.Response` must be closed | Overall deadline/retry handled in adapter/resilience layer | Declarative methods are usually blocking; no portable "whole body" timeout |

This table captures **scope and points to verify**, not a promise that all versions/connectors behave identically. For example, in Apache HC5, `responseTimeout` is not a total SLA, can be exceeded on automatic re-execution, and may be unsupported on multiplexing transports.

## 7. JDK HttpClient: BodyHandler Determines When the Caller Receives the Response

JDK `HttpClient` exposes `HttpClient.Builder.connectTimeout(Duration)` and `HttpRequest.Builder.timeout(Duration)`. The HTTP request timeout is **per-request**; `HttpResponse.BodyHandlers` dictates how the body is received, buffered, or streamed.

### 7.1. Reading the Entire Response as a String

```java
HttpClient client = HttpClient.newBuilder()
    .connectTimeout(Duration.ofMillis(700))
    .build();

HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://catalog.example/api/books/b-42"))
    .timeout(Duration.ofSeconds(4))
    .header("Accept", "application/json")
    .GET()
    .build();

HttpResponse<String> response =
    client.send(request, HttpResponse.BodyHandlers.ofString());

int status = response.statusCode();
String json = response.body();
```

`BodyHandlers.ofString()` needs the body to assemble the string; with synchronous `send`, it typically does not return the string response before body processing finishes. Still, never infer the HTTP response timeout mechanism of every JDK implementation merely from method names.

### 7.2. Reading the Body as an InputStream

```java
HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://files.example/api/files/large"))
    .timeout(Duration.ofSeconds(10))
    .GET()
    .build();

HttpResponse<InputStream> response =
    client.send(request, HttpResponse.BodyHandlers.ofInputStream());

if (response.statusCode() != 200) {
    try (InputStream ignored = response.body()) {
        throw new IOException(
            "Unexpected status: " + response.statusCode());
    }
}

try (InputStream in = response.body();
     OutputStream out = Files.newOutputStream(destination)) {
    in.transferTo(out);
}
```

**Crucial meaning:** `BodyHandlers.ofInputStream()` hands the caller an `InputStream` to keep reading **after `send` has returned**. Receiving `HttpResponse<InputStream>` does not mean the body has finished downloading.

In JDK 17, Javadoc describes `HttpRequest.Builder.timeout` as a timeout for receiving a response; newer JDK contracts clarify that duration runs at least until `HttpResponse` is constructed, with the JDK implementation's timer tied to body subscriber completion. Because semantics depend on JDK version and `BodyHandler`, **do not treat `request.timeout` as an independent read-idle timeout guarding every subsequent `InputStream.read()` call**. If streaming needs a hard duration cap, build explicit orchestration/cancellation and test on the actual runtime.

**Close `InputStream`** when finished or aborting a download. Never retain a reference and read outside the managed lifecycle without cleanup ownership; unconsumed body streams can leak HTTP resources or break connection reuse.

### 7.3. Do Not Mistake sendAsync() for Self-Deadlined Body Streaming

```java
CompletableFuture<HttpResponse<String>> future =
    client.sendAsync(
        request, HttpResponse.BodyHandlers.ofString());

future.orTimeout(5, TimeUnit.SECONDS);
```

`CompletableFuture.orTimeout` completes the future exceptionally after the duration if unfinished, yet **you should not assume it always cancels the underlying HTTP exchange under all circumstances**. To stop a request, invoke HTTP client/future cancellation via the proper API, verify transport behavior, and avoid attaching an outer `orTimeout` and assuming resources are freed.

Explicit cancellation request example:

```java
CompletableFuture<HttpResponse<String>> future =
    client.sendAsync(request, HttpResponse.BodyHandlers.ofString());

// When business deadline arrives or caller no longer needs the result:
future.cancel(true);
```

JDK `sendAsync` handles cancellation per implementation and body handler semantics; a single `cancel` neither guarantees the server skipped processing nor that the socket is reusable. With `ofInputStream`, callers must still close the stream when no longer needed.

### 7.4. When Tighter Body Stream Control Is Needed

- For moderate bodies, read via `ofByteArray`/`ofString` with an operation-level deadline.
- For large files, use `ofInputStream` or `ofFile` per contract and track when reading truly finishes.
- If exact per-network-read idle timeouts are required, consider backends exposing that property explicitly, such as OkHttp or Reactor Netty.
- Enforce size caps, watchdog/progress policies, and cleanup; never rely on `InputStream.available()` to check response completion.
- When `Content-Length` is present, verify received byte count and checksums if the contract provides them.

## 8. OkHttp: Distinguishing readTimeout and callTimeout

OkHttp offers independent properties:

- `connectTimeout`: TCP socket setup timeout.
- `readTimeout`: wait interval for a data read; can apply to response headers and response body reads.
- `writeTimeout`: wait time for write operations.
- `callTimeout`: overall budget for a `Call`, covering DNS, connect, server processing, and response body reading.

### 8.1. Configuring a Shared OkHttpClient

```java
OkHttpClient client = new OkHttpClient.Builder()
    .connectTimeout(Duration.ofMillis(700))
    .readTimeout(Duration.ofSeconds(2))
    .writeTimeout(Duration.ofSeconds(2))
    .callTimeout(Duration.ofSeconds(8))
    .build();
```

Numbers are illustrative; tune to SLOs and response sizes. Never set `readTimeout=2s` on an SSE stream with 30-second heartbeats unless you want it severed after every 2 seconds without bytes.

### 8.2. Reading the Body and Closing the Response

```java
Request request = new Request.Builder()
    .url("https://files.example/api/files/large")
    .get()
    .build();

Call call = client.newCall(request);

try (Response response = call.execute()) {
    if (!response.isSuccessful()) {
        throw new IOException(
            "Unexpected HTTP status " + response.code());
    }

    ResponseBody body = response.body();
    if (body == null) {
        throw new IOException("Missing response body");
    }

    try (InputStream in = body.byteStream();
         OutputStream out = Files.newOutputStream(destination)) {
        in.transferTo(out);
    }
}
```

In OkHttp, `execute()` may return once response headers arrive; the body is consumed afterward via `ResponseBody`. `readTimeout` guards wait gaps on network reads, while `callTimeout` guards total call time **throughout body reading** per OkHttp semantics.

**Do not do this**:

```java
Response response = client.newCall(request).execute();
InputStream in = response.body().byteStream();
// Forgetting close() or returning an unmanaged live stream.
```

If response/body goes unclosed, sockets stay pinned, the pool saturates, and subsequent calls time out waiting for resources.

### 8.3. Proving Read Timeout Is Not a Total Deadline

Suppose `readTimeout=1s` and the server sends 1 byte every 900 ms. If the network layer completes each read before 1 second elapses, read timeout keeps resetting; the total call drags on until the body finishes. `callTimeout=5s` caps the entire call, even as small reads continue.

**However**, HTTP/2 chunking/buffering, TLS, and the OS can cause real read timing to differ from the test server's per-byte write schedule. Assertions must test against a real HTTP client, not merely server byte-write timing.

### 8.4. Cancelling a Call When No Longer Needed

```java
Call call = client.newCall(request);

// Another thread/context can request cancellation:
call.cancel();
```

Cancellation is best-effort on the network exchange; callers/readers may see an `IOException` or cancellation failure. Never treat cancellation as a server-side rollback of POST/PATCH.

With asynchronous `enqueue()`, remember that OkHttp's `Dispatcher` runs async calls, while timeout limits and body lifecycles still require handling inside callbacks. `Response` must be closed even when the callback inspects only the status and ignores the body.

## 9. Apache HttpClient 5: responseTimeout Is Not an Absolute Deadline

In Apache HttpClient 5 classic, common settings include:

- `connectionRequestTimeout`: wait for a pool lease.
- `connectTimeout`: connection setup in `ConnectionConfig` on modern versions.
- `responseTimeout`: time until response arrival per request config; can govern socket timeout during the exchange.
- `socketTimeout`: I/O/socket-level timeout in `ConnectionConfig` or `SocketConfig`; verify exact backend semantics.

Javadoc on `RequestConfig.Builder.setResponseTimeout` explicitly warns: **it is not a deadline** and its absolute value can be exceeded, for example during automatic request re-execution; some multiplexing HTTP transports may not support it. Never refer to `responseTimeout=3s` as "the entire request finishes under 3 seconds".

### 9.1. Practical Configuration

```java
PoolingHttpClientConnectionManager manager =
    PoolingHttpClientConnectionManagerBuilder.create()
        .setMaxConnTotal(40)
        .setMaxConnPerRoute(8)
        .setDefaultConnectionConfig(
            ConnectionConfig.custom()
                .setConnectTimeout(Timeout.ofMilliseconds(700))
                .setSocketTimeout(Timeout.ofSeconds(2))
                .build()
        )
        .build();

RequestConfig requestConfig = RequestConfig.custom()
    .setConnectionRequestTimeout(Timeout.ofSeconds(1))
    .setResponseTimeout(Timeout.ofSeconds(3))
    .build();

CloseableHttpClient apacheClient = HttpClients.custom()
    .setConnectionManager(manager)
    .setDefaultRequestConfig(requestConfig)
    .build();
```

This snippet brings together four levels: 1s pool wait, 700 ms connect, 2s socket-level, and 3s response timeout. `setSocketTimeout`/`setDefaultConnectionConfig` APIs and precedence vary by minor version; follow your project's Maven BOM version.

**Do not sum** these timeouts into a total-duration guarantee. A request with retries, redirects, TLS/proxies, or streamed body reads can run longer than their sum without a shared deadline and execution cancellation.

### 9.2. Reading Streaming Responses with Proper Lifecycles

Apache HC5 recommends response handlers to ensure resource closure after processing. For manual streaming, `executeOpen(...)` with try-with-resources can be used:

```java
HttpGet get = new HttpGet(
    "https://files.example/api/files/large");

try (ClassicHttpResponse response =
         apacheClient.executeOpen(null, get, null)) {

    if (response.getCode() != 200) {
        throw new IOException(
            "Unexpected status " + response.getCode());
    }

    HttpEntity entity = response.getEntity();
    if (entity == null) {
        throw new IOException("Missing response entity");
    }

    try (InputStream in = entity.getContent();
         OutputStream out = Files.newOutputStream(destination)) {
        in.transferTo(out);
    }
}
```

Imports, file cleanup, and checksums are omitted to highlight lifecycle. `executeOpen` is the API when the app **explicitly manages response lifetime**; if holding the response open is unnecessary, a response handler is generally safer.

### 9.3. Retries Multiply Timeouts by Attempt Count

Suppose a library/adapter permits three attempts, each with a 3-second response timeout. Total duration can exceed 9 seconds once pool waits, connects, and backoff are added. A POST request may already have been processed by the server before the response body timed out, so retries require idempotency keys or reconciliation.

## 10. Spring RestClient and RestTemplate: Timeouts Belong to the Request Factory

`RestClient` and `RestTemplate` are synchronous HTTP client abstractions. They do not define a transport-independent set of header/body read-timeout semantics. Behavior varies across `HttpComponentsClientHttpRequestFactory`, `JdkClientHttpRequestFactory`, `SimpleClientHttpRequestFactory`, or other backends.

### 10.1. Wiring a Configured Apache Backend into RestClient

```java
RestClient restClient = RestClient.builder()
    .baseUrl("https://files.example")
    .requestFactory(
        new HttpComponentsClientHttpRequestFactory(apacheClient))
    .build();
```

`apacheClient` is the shared bean/instance from above. Spring handles request construction and response conversion, while the Apache HTTP backend governs pooling, timeouts, and streaming connections. Never instantiate a new `CloseableHttpClient` per method call.

### 10.2. Reading Large Files via the exchange Callback

```java
Path destination = Path.of("/data/downloads/report.bin");

restClient.get()
    .uri("/api/reports/{id}/download", reportId)
    .exchange((request, response) -> {
        if (response.getStatusCode().value() != 200) {
            throw new IOException(
                "Unexpected status " + response.getStatusCode());
        }

        try (InputStream in = response.getBody();
             OutputStream out = Files.newOutputStream(destination)) {

            byte[] buffer = new byte[64 * 1024];
            int n;
            while ((n = in.read(buffer)) != -1) {
                out.write(buffer, 0, n);
            }
        }
        return null;
    });
```

`exchange` receives the raw response once headers arrive and lets your code read the body directly. When the callback returns, Spring may close the response, so **never return an unconsumed InputStream outside the callback**. This illustrative snippet omits partial-file cleanup, byte limits, checksums, and deadlines; add those in production.

**Note:** with `RestClient.exchange(...)`, `retrieve()` status handlers do not run automatically. Handle 4xx/5xx manually before streaming.

### 10.3. Is a Deadline Check Loop Enough?

For example, checking time before each `in.read(buffer)`:

```java
long deadlineNanos =
    System.nanoTime() + Duration.ofSeconds(10).toNanos();

while (true) {
    if (System.nanoTime() >= deadlineNanos) {
        throw new IOException("Business deadline exceeded");
    }

    int n = in.read(buffer); // Can block.
    if (n == -1) break;
    out.write(buffer, 0, n);
}
```

This is **not a hard deadline**: if `read()` blocks longer than the remaining time, the check cannot run until it unblocks. For hard bounds, pair **transport read timeouts**, cancellation/closing from an outer orchestration scope, or a reactive design with proper timeout operators. Checking `System.nanoTime()` in a loop only bounds time **between** completed reads.

For large downloads, combine size caps, checksums, temporary files, and atomic moves to the final path only after completion/verification succeeds.

## 11. WebClient + Reactor Netty: Network Read Timeout and Publisher Timeout

`WebClient` is a reactive/non-blocking HTTP client. With the Reactor Netty connector, `HttpClient.responseTimeout(Duration)` is described in Javadoc as **the maximum time between network-layer read operations for a response**; Reactor Netty installs a `ReadTimeoutHandler` after sending the request and removes it when the response is fully received. This differs from a hard deadline measured from subscription to full body completion.

### 11.1. Configuring the Reactor Netty Connector

```java
ConnectionProvider provider =
    ConnectionProvider.builder("report-pool")
        .maxConnections(20)
        .pendingAcquireMaxCount(40)
        .pendingAcquireTimeout(Duration.ofSeconds(1))
        .build();

HttpClient nettyClient = HttpClient.create(provider)
    .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 700)
    .responseTimeout(Duration.ofSeconds(2));

WebClient reportClient = WebClient.builder()
    .baseUrl("https://reports.example")
    .clientConnector(
        new ReactorClientHttpConnector(nettyClient))
    .build();
```

**Explanation:**

- Waiting for a pooled connection has its own 1-second timeout.
- Connect is capped at 700 ms.
- `responseTimeout(2s)` bounds pauses between response-related network reads, not "download the whole response in under 2 seconds".
- Manually building `WebClient` here keeps the example focused; in Spring Boot, consider injecting the Boot auto-configured builder to retain codecs, observations, and resource policies.
- If creating a custom `ConnectionProvider`, bind its lifecycle/disposal to the Spring context; never dispose it per request.

### 11.2. Timeout for a Bounded Response Body

```java
Mono<byte[]> downloadSmall = reportClient.get()
    .uri("/api/reports/{id}/small", reportId)
    .retrieve()
    .bodyToMono(byte[].class)
    .timeout(Duration.ofSeconds(6));
```

`Mono.timeout(6s)` governs how long until the Mono emits its result or completes. For a response aggregated into `byte[]`, the result usually arrives only after the full body is received; the timeout thus protects **both waiting for headers and body download/decoding** starting from subscription. Without a subscription, the request typically does not run.

This setting **does not replace** network-layer response timeouts: isolating connect/pool/read-idle errors remains crucial for diagnostics. And `bodyToMono(byte[].class)` buffers data in memory, so use it only when payload sizes and buffer/size limits are well understood.

### 11.3. Emission-Based Timeout on Flux

For an NDJSON-streaming API:

```java
Flux<ReportEvent> events = reportClient.get()
    .uri("/api/reports/{id}/events", reportId)
    .accept(MediaType.APPLICATION_NDJSON)
    .retrieve()
    .bodyToFlux(ReportEvent.class)
    .timeout(Duration.ofSeconds(5));
```

Here `Flux.timeout(5s)` typically checks the gap **until the first `ReportEvent` and between subsequent elements**. If the server sends partial bytes short of a complete event, network activity continues while `Flux` emits nothing and still times out. Conversely, if events keep arriving under 5 seconds apart, the Flux can run indefinitely without expiring.

`ReportEvent` is an example DTO. For SSE, use proper `text/event-stream` content negotiation or the dedicated SSE decoder API; do not force `application/x-ndjson` onto every streaming endpoint.

### 11.4. An Overall Deadline for an Unbounded-Duration Flux?

`Flux.timeout(Duration)` does not impose a hard total deadline because it resets per element. `Flux.take(Duration)` **completes normally and truncates the stream** after the duration, without signaling a "truncated file/response" error. Do not use `take(Duration)` for downloads requiring integrity checks unless the application explicitly handles truncated results.

If a hard total time cap is needed on a finite stream:

- Wrap the publisher with an **absolute deadline** managed at the caller/adapter.
- Attach a watchdog capable of cancelling the subscription and tagging outcome `deadline_exceeded`.
- Combine transport idle timeouts, progress policies, and EOF/checksum checks.
- Distinguish legitimately long-lived streams from file downloads requiring completeness.

Never call `block()` on the event loop just to impose a deadline. For imperative code, choose an appropriate boundary and executor or use `RestClient`.

### 11.5. Fast Response Headers with Error Statuses

`retrieve()` defaults to signaling 4xx/5xx (typically `WebClientResponseException`) before returning a success DTO. If a proxy returns 503 headers instantly followed by a very slow `application/problem+json` body, reading the error body can also hit response timeouts or operation deadlines. Do not inspect only happy-path streams; apply timeouts and size caps to **error bodies** as well.

## 12. How to Express a Dedicated "Header Reception Timeout" in WebClient?

Some transports lack a dedicated public API named specifically "response headers timeout". You can measure and enforce it at two levels:

**Transport layer:** Reactor Netty `responseTimeout` limits pauses between network reads while waiting for/receiving the response, including pre-headers per implementation. It continues guarding the body too; **it is not headers-only**.

**Reactive layer:** extract status/headers as a `Mono` and apply a timeout to the **headers milestone**. Example:

```java
Mono<HttpStatusCode> statusMono = reportClient.get()
    .uri("/api/reports/{id}", reportId)
    .exchangeToMono(response ->
        Mono.just(response.statusCode())
    )
    .timeout(Duration.ofSeconds(2));
```

This snippet measures status arrival while **discarding the body**: `exchangeToMono` handles releasing the unconsumed body once the publisher finishes. **Do not use this snippet to download files**, as it intentionally drops the body. To inspect status/headers **and continue streaming the body**, handle everything inside `exchangeToFlux(...)`/`exchangeToMono(...)` with appropriate timeouts; never leak `ClientResponse` outside the callback to read later.

### 12.1. When Separate Header and Body Timeouts Are Needed

Conceptual flow:

```text
subscribed
  -> acquire/connect/write
  -> [header deadline: have status + headers arrived?]
  -> [stream body: idle network reads + minimum progress]
  -> [absolute deadline if operation is finite]
  -> EOF/complete or cancel/error
```

To enforce an independent hard header deadline while allowing the body 10 minutes afterward, you can:

- Use a connector/transport supporting a response-headers-received hook to mark/disarm the header timer.
- Start the timer within subscription scope and **cancel the subscription** if the deadline fires before headers arrive.
- After headers, keep the stream running under read-idle/progress policies and an appropriate total deadline.
- Write an integration test proving the header timer **does not cut off a valid body** once headers have arrived.

Never put `.timeout(Duration.ofSeconds(2))` on the **entire `bodyToMono(file)`** and call it a "header-only timeout": it will abort the request whenever total body reception exceeds 2 seconds.

## 13. HTTP/1.1, HTTP/2, and Stream Cancellation

HTTP/1.1 and HTTP/2 share HTTP-level status/headers/body semantics, yet manage connections differently.

### 13.1. HTTP/1.1

One TCP connection generally serves one active response body at a time. If the caller abandons reading or leaves the response unclosed, the connection stays occupied; pool waiters pile up.

When cancelling mid-body, the HTTP client may have to close the connection if it cannot resynchronize framing/remaining body for safe reuse. Never expect an aborted socket to remain pooled for reuse.

### 13.2. HTTP/2

Multiple HTTP streams can multiplex over one TLS connection. Cancelling a stream typically resets that stream without closing the entire connection, though exact behavior depends on the HTTP implementation, gateway, and error condition.

Consequently:

- One slow download stream does not monopolize the whole TCP connection, yet still consumes HTTP/2 flow-control windows/buffers and business resources.
- A channel-level `readTimeout` could affect sibling streams if scoped improperly; rely on library-documented **per-response/per-request** timeout APIs.
- Never blindly port HTTP/1.1 `Socket.setSoTimeout` assumptions into HTTP/2 without testing.
- Low connection counts do not imply low stream concurrency; measure concurrent streams and byte progress.

### 13.3. Cancellation Means "Stopped Caring", Not Rollback

For an order-creation POST, after the server receives the request and writes to the database, the client may time out waiting for headers/body. Cancelling stops client waiting/network exchange; **it does not guarantee reversing work on the server**.

Retry only when:

- The HTTP method/contract allows safe idempotency.
- An idempotency key/deduplication protects side-effecting commands.
- Attempt budget, backoff, and remaining deadline exist.
- Telemetry clarifies whether the timeout occurred **before sending**, **waiting for headers**, or **mid-body**.
- When server state is uncertain, a status-query API or reconciliation exists.

## 14. Streaming Bodies: Complete, Truncated, and Short Byte Counts

A partially received body is not a successful request. Distinguish:

| Scenario | Signal | Decision |
|---|---|---|
| 200, `Content-Length=100000`, all 100000 bytes received | Clean EOF/completion matching length | Eligible as complete if other checks pass |
| 200, `Content-Length=100000`, reset after 40000 bytes | Premature EOF/connection reset | Download failure; delete/retain temp file per policy |
| Chunked response missing terminating chunk | Incomplete framing | Transport typically reports truncated body; never treat as success |
| HTTP/2 stream reset | Stream-level error | Classify error; never treat partial data as complete |
| 200, body trickles endlessly | No EOF | Overall deadline/progress policy must force termination |
| `204 No Content` or `HEAD` | No body per HTTP semantics | Do not expect to read body bytes |
| Infinite SSE/NDJSON per contract | No early EOF expected | Use heartbeats, cancellation, reconnects, and cursors |

### 14.1. Write to a Temp File, Rename Only After Verification

Safe workflow:

1. Create a temporary file inside an authorized download directory.
2. Begin streaming bytes, tracking byte counts and elapsed time.
3. If `Content-Length` is present and contract permits, verify received bytes match.
4. If the server provides a suitable checksum/ETag, validate using the defined algorithm; never assume `ETag` is always MD5.
5. If incomplete, close stream/file, flag error, and clean up the temporary file.
6. Only when all conditions PASS, move/rename the temporary file to the final target path.

Never write straight to a production data path and allow failed/truncated files to be consumed as valid.

### 14.2. Content-Length Does Not Solve Every Case

Compressed responses (`Content-Encoding: gzip`) cause wire byte counts to differ from decompressed byte counts. `Transfer-Encoding: chunked` bodies have no standard `Content-Length`. HTTP/2 handles framing differently from HTTP/1.1. Size validation must therefore operate at the **right measurement layer** per contract.

A decoder may fail on truncated JSON even when TCP close raises no clear exception; never catch exceptions and return a default object merely to keep "the system error-free".

## 15. Retrying Mid-Body: Can You Resume Where You Left Off?

You cannot automatically resume a GET at 30% of the body by default. Options include:

- **Restart the full request:** fits idempotent GETs and small payloads, though increases traffic and risks seeing mutated data if the resource changed.
- **HTTP Range resume:** if the endpoint supports `Accept-Ranges`, `Range`, and strong `If-Range`/ETag validators, request only the missing tail. Must handle `206 Partial Content`, `Content-Range`, and byte-range verification.
- **Application-level cursor:** for NDJSON/SSE with event IDs/offsets, reconnect via cursor/`Last-Event-ID`, handling duplicates/out-of-order events per contract.
- **Do not retry:** if the request is a write, side-effecting stream, or unsafe to replay.

Pseudo-protocol example:

```http
GET /api/files/42 HTTP/1.1
Range: bytes=40960-
If-Range: "strong-validator-from-server"
```

The server returns `206` only if partial conditions hold; if the resource changed, it may return `200` with the full representation. The client must handle both instead of blindly appending bytes to the old file.

### 15.1. "Retry Storm" Risk from Short Timeouts

Suppose an upstream handles 50 req/s and occasionally takes 2 seconds to return headers. If 500 clients set a 1-second header timeout and retry twice immediately, the upstream suddenly faces nearly triple the request volume, stretching wait times even further.

Use jittered backoff, concurrent retry caps, circuit breakers/bulkheads, and shared deadlines. Retries must rely on **transient fault likelihood**, not retrying every `IOException`.

## 16. Designing a Deadline Across Multiple Layers

Suppose an API gateway SLO requires returning a result within **6 seconds**. The gateway executes a downstream GET and decodes a DTO.

Initial breakdown:

| Phase | Illustrative limit | Rationale |
|---|---|---|
| Pool acquire | 400 ms | Prevent long queues when pool is congested |
| TCP connect | 600 ms | Guard socket establishment |
| TLS handshake | 800 ms | Guard security negotiation |
| Wait for response headers | 2 s | Guard server processing/first response |
| Body read-idle | 1 s | Prevent stalled bodies |
| Total operation | 5 s | Covers phases, decoding, and retries |
| Gateway reserve | 1 s | Error response/cleanup inside 6 s SLO |

**Do not sum** those numbers into a real limit: they are local bounds that may overlap and are not mutually exclusive. The rule is:

\[
T_{\mathrm{operation}} \le T_{\mathrm{business\ budget}}
\]

Start any new attempt only if enough remaining budget exists; sub-timeouts must never be unreasonably long compared to remaining time. For large finite downloads, total budget may scale with size/received bytes and endpoint SLO.

### 16.1. Using a Monotonic Clock to Track Remaining Budget

In Java:

```java
long started = System.nanoTime();
long budget = Duration.ofSeconds(5).toNanos();

long elapsed = System.nanoTime() - started;
long remainingNanos = budget - elapsed;

if (remainingNanos <= 0L) {
    throw new DeadlineExceededException();
}
```

`DeadlineExceededException` is application-defined. `System.nanoTime()` measures **elapsed intervals**, independent of wall-clock/NTP time. Still, checking remaining budget before a request **does not** automatically abort a blocked network read; push the limit into transport/cancellation mechanisms.

### 16.2. Who Owns the Deadline?

Typically, the adapter/gateway layer owns the total deadline and coordinates:

- Connection pool/transport timeouts.
- Upstream HTTP request context cancellation.
- Decode/body size limits.
- Retry/backoff policies.
- Trace/span outcomes and metrics.

A declared deadline that is not propagated down into HTTP attempts and cancellation is merely a promise on paper.

## 17. Exception Classification and Telemetry

Timeouts are symptoms; knowing **which phase timed out** guides remediation.

| Category | Symptom | HTTP status present? | Diagnostic direction |
|---|---|---|---|
| DNS resolution failure | Host fails to resolve | Usually no | DNS, network, host configuration |
| Pool-acquire timeout | Failed to lease a connection | No | Pool pending, leased, max, body leak |
| Connect timeout | Failed to establish TCP connection | No | Network/host/route, firewall, quotas |
| TLS handshake timeout/failure | Failed to finish TLS | No | Certs, proxy, TLS negotiation |
| Wait-for-headers timeout | No response status/headers received | No | Upstream queue/processing, proxy |
| Body read-idle timeout | Headers arrived, lacked network read progress | Status may have been seen | Streaming, server stall, proxy idle |
| Publisher/overall deadline | Operation exceeded budget | May or may not exist | Sum of phases, retries, decode, scheduler |
| Premature EOF/stream reset | Body severed after headers | Possibly | Network, proxy, upstream crash |
| Decode failure | Body failed to map to DTO | Usually has status | Schema, Content-Type, truncated body |

**Caution:** `SocketTimeoutException`, `ReadTimeoutException`, `HttpTimeoutException`, `WebClientRequestException`, or a Spring wrapper does not reveal the exact phase without event traces/stack context. Never infer `status=504` merely because the client threw a timeout; a pre-header timeout has **no upstream HTTP status**. Gateways may return 504 externally per contract, yet internal logs must preserve the original fault.

### 17.1. Milestones Worth Measuring

Record at least:

- `request_started_at`.
- `connection_acquired_at` (when provided by transport).
- `request_headers_sent_at` or end-of-write.
- `response_headers_received_at`.
- `response_body_first_byte_at` (if instrumentable).
- `response_body_last_byte_at` / completion.
- `bytes_received`, `expected_bytes`, `body_complete`.
- `retry_attempt`, `cancel_reason`, and `timeout_phase`.

Never put tokens, cookies, sensitive query strings, or raw bodies into metrics. Use low-cardinality route templates and upstream names.

### 17.2. Where to Measure Headers?

- **OkHttp `EventListener`:** provides callbacks for response headers start/end and response body start/end; great for separating timings.
- **Reactor Netty:** lifecycle hooks such as `doOnResponse` when response headers arrive and `doAfterResponseSuccess` when the response finishes; also track request start timestamp.
- **JDK HttpClient:** with a custom `BodyHandler`, `ResponseInfo` arrives when initial response metadata is ready; timing logs can measure per phase.
- **Apache HC5:** metrics/execution chains/interceptors capture timing; avoid logging bodies in ways that consume the stream.

**Never infer body completion from a "headers received" event.** For streams, metrics ending at headers report artificially low latencies.

## 18. Deterministic Testing Using an HTTP Stub Server

`MockRestServiceServer` helps test Spring converters/statuses, yet **does not** prove real socket timeouts, network delays, or body streaming. Here, use MockWebServer, WireMock, or a stub server with controlled network timing.

### 18.1. Four Core Scenarios

| Scenario | Stub behavior | Assertion |
|---|---|---|
| **Slow headers** | Hold status/headers 2s after receiving request | Header/response timeout triggers properly; no body treated as complete |
| **Fast headers, delayed body** | Send headers immediately, delay first body byte 2s | Header metric stays low; read-idle/body timeout errors |
| **Trickle body** | Fast headers, send 1 byte every 900 ms | 1s read-idle may not fail; overall deadline must stop it |
| **Truncated body** | Large `Content-Length`, server closes after a few bytes | Download fails and temp file is not published |

Tests must have **their own timeout deadline so CI never hangs**, verify request counts, and run cleanup.

### 18.2. MockWebServer: Headers Delay

Example with MockWebServer 4.x:

```java
MockWebServer server = new MockWebServer();
server.start();

try {
    server.enqueue(new MockResponse()
        .setResponseCode(200)
        .addHeader("Content-Type", "text/plain")
        .setHeadersDelay(2, TimeUnit.SECONDS)
        .setBody("ready"));

    OkHttpClient client = new OkHttpClient.Builder()
        .readTimeout(Duration.ofMillis(500))
        .callTimeout(Duration.ofSeconds(3))
        .build();

    Request request = new Request.Builder()
        .url(server.url("/slow-headers"))
        .build();

    assertThrows(IOException.class, () -> {
        try (Response response = client.newCall(request).execute()) {
            Objects.requireNonNull(response.body()).string();
        }
    });
} finally {
    server.shutdown();
}
```

Imports/JUnit boilerplate omitted. `setHeadersDelay` is a MockWebServer API present in many 4.x releases; check your artifact/version API. In production tests, assert specific exception types/elapsed ranges rather than accepting any `IOException` as proof of **header** timeout.

### 18.3. MockWebServer: Trickle Body

```java
server.enqueue(new MockResponse()
    .setResponseCode(200)
    .addHeader("Content-Type", "application/octet-stream")
    .setBody("abcdefghij")
    .throttleBody(1, 900, TimeUnit.MILLISECONDS));

OkHttpClient client = new OkHttpClient.Builder()
    .readTimeout(Duration.ofSeconds(1))
    .callTimeout(Duration.ofSeconds(3))
    .build();

Request request = new Request.Builder()
    .url(server.url("/slow-body"))
    .build();

assertThrows(IOException.class, () -> {
    try (Response response = client.newCall(request).execute()) {
        Objects.requireNonNull(response.body()).bytes();
    }
});
```

Expectation: the body needs over 3 seconds at 1 byte per 900 ms, while each read pause typically stays under 1 second. Hence **call timeout** provides the overall guard. CI TCP/TLS/socket scheduling can destabilize tight thresholds; in real tests widen the gap between idle limit and send cadence—for example, 2s read timeout with chunks every 300 ms and 1.5s total deadline. Never hardcode an assertion that "read timeout definitely never fires" across every environment.

### 18.4. Delayed Body After Headers Arrive

A stub can send headers right away and use `setBodyDelay(...)` or a streaming handler to withhold the body. Tests should record two clear timestamps:

- `headers_received_at` arrives very early.
- `body_first_byte_at` delays past threshold.

If a client guards only connect timeout/header timeout, body reading may hang indefinitely. With a network-layer read-idle timeout, it should error according to backend semantics.

### 18.5. Never Assert Only "response status = 200"

An incompletely received response body **is not** a successful file download. Tests must verify EOF, expected byte count/checksum, resource cleanup, and that temporary files are deleted or marked failed by design.

## 19. Extended Test Matrix

| Test | Setup | What to verify |
|---|---|---|
| Pool wait | Pool max=1, first request holds body | Acquire timeout fires before second request sends on network |
| Slow/failing DNS | Resolver stub or missing host | Classified as DNS separately, not confused with 503 |
| TCP connect refused | Closed port | Connect failure, no HTTP status |
| Stalled TLS handshake | Slow TLS/proxy stub | Handshake timeout/cancellation |
| Slow request body upload | Server reads bytes very slowly | Write timeout, business deadline |
| Slow server processing | Delayed headers | Header/response timeout |
| Server sends headers then stalls | Instant headers, missing body | Body read-idle timeout |
| Trickle bytes | Steady small chunks | Idle does not replace overall deadline |
| NDJSON bytes arrive without full record | Server continuously sends half-JSON | Network reads advance while Flux event times out |
| Truncated HTTP/1.1 chunked | Missing terminating chunk | Truncated response, file not published |
| `Content-Length` short bytes | Server closes early | Incomplete body, size mismatch |
| HTTP/2 stream reset | `RST_STREAM` mid-data | Stream error; no default retry on non-idempotent calls |
| 204/HEAD | No body | No futile waiting for body |
| Very slow 4xx error body | Fast error status, slow Problem Details | Error-body timeout and size cap |
| SSE heartbeat stream | Regular heartbeats, sparse events | Heartbeat policy differs from event emission timeout |
| Slow consumer | Backpressure/slow subscriber | Buffer/memory bounds, cancellation cleanup |
| Cancel during download | Cancel subscription/call mid-body | Resources cleaned up, partial file never published |
| Timeout retry after POST | Upstream writes data then drops response | Idempotency key/dedup prevents duplicate records |
| Multiple pods | Many callers hitting slow upstream | Admission control, pool pressure, timeout storms |
| Client shutdown | Context stops while in-flight | Proper cancellation/draining, no socket/thread leaks |

**Tiered testing:** unit tests for deadline/progress policies; integration tests with real sockets for timeouts and body lifecycles; load tests for pooling, retries, and tail latency. Avoid timing tests relying solely on tight `Thread.sleep(...)` boundaries; use latches/barriers and bounded timeout budgets.

## 20. Common Misconceptions

1. **"A 1-second connect timeout means the server must return headers within 1 second."** No: connecting differs from waiting for a response.
2. **"Receiving 200 OK means the HTTP call is done."** No, the body may still be unsent.
3. **"A 2-second read timeout guarantees the whole file downloads in 2 seconds."** No: usually it bounds a single read/inactivity gap.
4. **"A network read and a Flux element are the same."** No: codecs/parsers may accumulate multiple reads before emitting an element.
5. **"`Flux.timeout(5s)` is a hard 5-second total deadline."** No: it can reset after each `onNext`.
6. **"Reactor Netty `responseTimeout(2s)` only waits for headers."** No: it covers network read gaps across the response, including the body.
7. **"Apache `responseTimeout(3s)` is an absolute deadline."** Javadoc explicitly states it is not.
8. **"JDK `send(..., ofInputStream())` returns only after the entire file downloads."** No: the caller reads the stream afterward.
9. **"`InputStream.available()=0` means EOF."** No, it is not a download completion check.
10. **"Calling `CompletableFuture.orTimeout` definitely stops the network call."** Never assume so; explicit cancellation is required.
11. **"Cancelling a POST means the server did not write data."** No; use idempotency/reconciliation.
12. **"Trickle bytes prove the upstream is healthy."** Not if throughput fails to meet the SLO.
13. **"A truncated file with status 200 can still be published."** No: integrity is broken.
14. **"SSE should have a 10-second total download timeout."** Not if the stream is designed to stay open long-term; use heartbeats/reconnects.
15. **"Only application timeouts are needed, not transport read timeouts."** False when blocking reads cannot be interrupted instantly by timing checks.
16. **"Increasing read timeout fixes all timeouts."** Not if the issue is pool acquire, connect/TLS, or server queueing.
17. **"All GET/POST timeouts can be retried identically."** No: write operations require idempotency, body replay, and deadline checks.
18. **"Mocking `bodyToMono` to return a DTO proves network timeouts."** No: test with real HTTP stubs/network delays.
19. **"Error bodies do not need timeouts."** No: proxies/servers can send error bodies slowly or endlessly too.
20. **"A socket gets reused even if you skip reading the body."** Not guaranteed; body/resource lifecycle determines reuse.

## 21. Production Implementation Checklist

- [ ] Classify each API as finite JSON, finite download, or long-lived streaming.
- [ ] Distinguish pool acquire, DNS/connect, TLS, request write, response headers, and body reads.
- [ ] Emit separate metrics for time-to-headers and complete body reception time.
- [ ] Set transport read-idle timeouts, knowing clearly whether they watch network reads or decoded elements.
- [ ] Enforce an overall deadline for finite operations plus a retry budget.
- [ ] For large downloads, add size caps, minimum-progress policies where needed, and checksum/`Content-Length` checks.
- [ ] Never use `Flux.timeout(Duration)` as a hard total deadline on continuously emitting streams.
- [ ] With JDK `ofInputStream`, manage `InputStream` lifetime/cancellation and test on your exact JDK version.
- [ ] With OkHttp, separate `readTimeout` from `callTimeout`; close `Response`/`ResponseBody`.
- [ ] With Apache HC5, never treat `responseTimeout` as an absolute deadline; set pool acquire separately.
- [ ] With Spring `RestClient`/`RestTemplate`, identify the actual `ClientHttpRequestFactory`.
- [ ] With `WebClient`, identify connector, network timeouts, publisher timeouts, and `DataBuffer` lifecycles.
- [ ] Never return an unconsumed stream out of a callback that already closed the HTTP response.
- [ ] Never publish partial downloads; use temp files, EOF, checksums, and atomic moves where appropriate.
- [ ] Implement cancellation when callers abandon requests; clean up responses, subscriptions, and connections.
- [ ] Never treat cancellation as rollback; protect POST/PATCH with idempotency keys/reconciliation.
- [ ] Cap retries with jitter and remaining business deadline.
- [ ] Apply size limits, timeouts, and log redaction to error bodies too.
- [ ] Distinguish header timeout, body timeout, premature EOF, and overall deadline in metrics.
- [ ] Keep tokens, cookies, sensitive URL queries, and raw bodies out of traces/logs.
- [ ] Test delayed headers, delayed bodies, drip-feeds, truncated streams, HTTP/2 resets, and cancellation.
- [ ] Load-test near connection pool saturation with slow upstream responses.
- [ ] Align timeout units and starting points consistently across docs, code, and dashboards.

## 22. Self-Check Questions

1. A server completes TCP/TLS in 50 ms but takes 10 seconds to return status 200. Does a 1-second connect timeout help? Which timeout is needed?
2. A server returns headers immediately and sends one byte every 0.9 seconds. Why might a 1-second read-idle timeout fail to stop a multi-minute download?
3. Can TTFB mean "first byte of HTTP response" or "first byte of body"? How should metrics be named?
4. If a Flux receives network bytes continuously while the parser emits one JSON record every 30 seconds, can `Flux.timeout(5s)` fire?
5. In OkHttp, how does `callTimeout` differ from `readTimeout`? When are both needed?
6. In JDK HttpClient, how does `BodyHandlers.ofInputStream()` alter body-reading lifecycle compared to `BodyHandlers.ofString()`?
7. Why is `CompletableFuture.orTimeout(...)` insufficient to conclude the network request was cancelled?
8. What does Apache HC5 Javadoc say about `responseTimeout` and absolute deadlines?
9. Does Reactor Netty `responseTimeout(Duration)` mean waiting only for response headers? How does it relate to `ReadTimeoutHandler`?
10. Why do `Flux.timeout(5s)` and `Mono<byte[]>.timeout(5s)` behave differently when a response streams incrementally?
11. Why does checking `System.nanoTime()` before `InputStream.read()` fail to create a hard deadline?
12. Does cancelling one HTTP/2 stream necessarily close the entire TCP connection?
13. If response status is 200 with `Content-Length=100000` yet only 40000 bytes arrive, what should the download status be?
14. With HTTP Range, why verify 206/200 and ETag before appending new bytes to an existing file?
15. When a POST has already written to the server database before the response body breaks, what is required for safe retries?
16. Propose deadline-bounded tests with a stub server for "slow headers" and "fast headers, stalled body".
17. Why should an SSE heartbeat timeout differ from a JSON GET total deadline?
18. List metrics that separate pool-acquire timeout, header timeout, body idle timeout, and client cancellation.
19. If a 422 error response carries a very slow Problem Details body, how should the client bound time and size?
20. Design a 500 MB file download policy combining resume, checksums, read-idle timeout, minimum progress, and final deadline.

## 23. References

- **Reactor Netty HttpClient Javadoc — `responseTimeout`:** describes maximum interval between network read operations and `ReadTimeoutHandler` mechanism. https://projectreactor.io/docs/netty/1.1.26/api/reactor/netty/http/client/HttpClient.html
- **Reactor Netty — HTTP Client Reference:** transport timeouts, lifecycle hooks, and response reception. https://projectreactor.io/docs/netty/release/reference/http-client.html
- **Spring Framework — WebClient Exchange:** `exchangeToMono`/`exchangeToFlux` and releasing unconsumed bodies. https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-exchange.html
- **Spring Framework — WebClient Configuration:** connectors, codecs, Reactor Netty resources, and timeouts. https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-builder.html
- **Spring Framework — REST Clients:** `RestClient`, `RestTemplate`, and request factories. https://docs.spring.io/spring-framework/reference/integration/rest-clients.html
- **Java SE 17 — HttpRequest.Builder:** request timeout and URI/headers. https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html
- **Java SE 26 — HttpRequest.Builder:** further clarifies timer scope until response availability and body subscriber implementation notes. https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html
- **Java SE 17 — HttpResponse.BodyHandlers:** String, file, and InputStream body handling behavior. https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html
- **OkHttp — Calls:** lifecycle, call timeouts, cancellation, and response bodies. https://square.github.io/okhttp/features/calls/
- **OkHttp — OkHttpClient.Builder API:** `connectTimeout`, `readTimeout`, `writeTimeout`, `callTimeout`. https://square.github.io/okhttp/5.x/okhttp/okhttp3/-ok-http-client/-builder/
- **Apache HttpClient 5 — RequestConfig.Builder Javadoc:** `connectionRequestTimeout`, `responseTimeout` is not a deadline. https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5/apidocs/org/apache/hc/client5/http/config/RequestConfig.Builder.html
- **Apache HttpClient 5 — Connection management:** pool leases, connect/socket timeouts, response management. https://hc.apache.org/httpcomponents-client-5.6.x/connection-management.html
- **RFC 9110 — HTTP Semantics:** responses, statuses, `Content-Length`, Range, validators, and method semantics. https://www.rfc-editor.org/rfc/rfc9110
- **RFC 9112 — HTTP/1.1:** message framing and chunked transfer encoding. https://www.rfc-editor.org/rfc/rfc9112
- **RFC 9113 — HTTP/2:** streams, frames, multiplexing, and resets. https://www.rfc-editor.org/rfc/rfc9113

**Takeaway:** Waiting for **response headers**, waiting for each **body read**, and waiting for the **whole operation to finish** are three separate clocks. A read-idle timeout catches silent servers but not necessarily "drip-feed" bodies; an overall deadline catches dragging requests yet does not prove the server rolled back on cancellation. Reliable HTTP clients set proper transport timeouts, drain streams through EOF, verify integrity, cancel/close resources, and test every phase against a real HTTP server.
