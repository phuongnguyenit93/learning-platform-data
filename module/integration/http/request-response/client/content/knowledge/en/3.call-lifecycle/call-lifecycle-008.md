# Identifying Each Stage to Place Timeouts and Measure Latency

## 1. Why View an HTTP Call as a Lifecycle?

When an application calls another service, the time from starting the call to receiving usable data can include many stages: preparing the request, waiting on the connection pool, DNS resolution, TCP/TLS setup, sending data, waiting for server processing, receiving the response, and decoding the body. Each stage has distinct causes of slowness and distinct remedies.

If only a single generic timeout is set without knowing what it bounds, operations teams struggle to answer critical questions:

- Was the request slow waiting for an idle connection, waiting on DNS, or waiting on slow server processing?
- Did the server return response headers quickly and stream the body slowly, or send no bytes at all?
- Did a new connection spend time on a TLS handshake, or did the request reuse an existing connection?
- Did one call take 4 seconds due to a single slow request or multiple retries and backoffs?
- Does application-recorded latency include serialization, deserialization, and post-HTTP processing?

This lesson belongs to the **Call Lifecycle** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. The module focuses on designing reliable HTTP clients for service-integration applications, covering URIs, headers, methods, responses, authentication, timeouts, retries, and connection management; hands-on practice with JDK HttpClient, Spring RestClient/WebClient; error handling; observability; and testing abnormal network scenarios.

After this lesson, you will be able to describe the stages of an HTTP call, place timeouts at the right layers, measure meaningful latency, and analyze symptoms when networks or dependencies behave abnormally.

## 2. Lifecycle Map of an HTTP Call

A typical call can be divided into the stages below. Not every request executes every stage: a reused connection can skip DNS, TCP connect, and TLS handshake; requests may go through proxies; HTTP/2 can multiplex multiple streams over one connection.

```mermaid
flowchart TD
    A["Application starts call"] --> B["Queueing / task scheduling"]
    B --> C["Build URI, headers, auth, and body"]
    C --> D["Wait for connection pool"]
    D --> E{"Suitable connection available?"}
    E -->|Yes| J["Send request on reused connection"]
    E -->|No| F["DNS resolution"]
    F --> G["TCP connect"]
    G --> H["TLS handshake if HTTPS"]
    H --> I["Protocol / proxy setup if needed"]
    I --> J
    J --> K["Server / gateway receives and processes"]
    K --> L["Receive response headers: TTFB"]
    L --> M["Read complete response body"]
    M --> N["Decode / deserialize"]
    N --> O["Map result and complete call"]
    K -. "timeout / retryable error" .-> P["Backoff and next attempt"]
    P -. "creates a new attempt" .-> D
```

In practice, stages can overlap or stay hidden inside the HTTP library. The diagram helps frame questions and organize observability; it does not assert that every HTTP client emits a separate event for every step.

### 2.1. Application-Side Queueing and Scheduling

Before the HTTP library sends a single byte, work may have to wait:

- The application's thread pool has no free workers.
- An event loop is busy running blocking operations or heavy CPU work.
- An internal application queue or concurrency limit prevents starting the call yet.
- A semaphore/bulkhead caps concurrent calls.

This time belongs to **queueing/scheduling delay**. It can slow requests down even when both the connection pool and server are healthy. If you only measure from the moment the client submits the request to the transport, application-side queueing delay will be missed.

In reactive applications, never run blocking operations on the event loop. In blocking applications, intentionally bound workers and queues to avoid holding requests indefinitely.

### 2.2. Request Preparation

The client builds the URI, encodes path/query parameters, adds headers, fetches auth tokens, runs interceptors/filters, and serializes the body.

These tasks can consume CPU or wait on another component. For example, fetching a token from an auth service or serializing a large payload can add time before the request is sent.

Distinguish:

- **Request preparation time:** from starting to process the call until the request is ready to send.
- **Transport time:** begins when the HTTP client actually performs the network exchange.
- **Business duration:** may include both pre- and post-transport processing.

To capture user-perceived latency, measure from the start of the business operation. To diagnose network behavior, add transport-layer spans/metrics.

### 2.3. Waiting on the Connection Pool

HTTP clients typically retain and reuse connections. When all eligible connections are in use, a new request must wait for a free connection. This wait is often called **pool acquisition time**, **connection lease time**, or pending acquire time depending on the library.

Signs of pool contention:

- Latency climbs as concurrency rises, even while server processing time stays flat.
- Active connections hit their cap.
- Acquire queues grow or pool-acquire timeouts occur.
- Adding more workers does not improve throughput because all workers wait for connections.

Distinguish **pool acquisition timeout** from **connect timeout**. The first caps waiting for an existing connection in the pool; the second caps establishing a new network connection. A request can time out waiting on the pool before DNS or TCP even begins.

### 2.4. DNS Resolution

When opening a connection to a host, the client or OS must resolve the domain name into an IP address. DNS can be slow due to resolvers, cache misses, network settings, DNS servers, or resolution failures.

DNS usually does not run on every request: reused connections do not re-resolve names on each call. DNS caching and resolver behavior depend on the JVM, OS, and HTTP transport.

Not every client exposes an independent, easily configurable DNS timeout. When suspecting DNS, inspect resolver behavior or use appropriate network measurement tools instead of guessing from connect timeout.

### 2.5. TCP Connect

Once a target address is known, the client establishes a TCP connection (directly or to a proxy). This phase can be slowed by routing, firewalls, packet loss, listen backlogs, or an unresponsive host.

A "connection refused" error typically indicates the target actively rejected the connection; a connect timeout indicates setup did not finish within the limit. These two errors have different operational meanings.

**Connect timeout** applies only when creating a new connection. If a request uses an existing connection, connect timeout does not reflect how long the request waits for the server to respond.

### 2.6. TLS Handshake

With HTTPS, client and server (or the corresponding TLS proxy) negotiate a TLS session, verify certificates, and establish encryption keys. This adds CPU work and network round trips.

Causes of slowness or failure include:

- Frequent new connections due to ineffective keep-alive/pooling.
- Issues with certificate chains, trust stores, or certificate validation.
- Incompatible TLS versions/ciphers.
- Proxy or middlebox interference.
- High CPU load on client or server.

Reused connections can avoid new handshakes. Some transports support session resumption; exact impact depends on the TLS stack. Never disable certificate verification to "reduce timeouts."

### 2.7. Sending Request and Uploading Body

Once connected, the client writes the request line/headers (per HTTP version) and body if present. Large requests, slow uploads, slow source streams on the client, or backpressure can prolong this stage.

For POST/PUT/PATCH, verify whether the body can be replayed before enabling retries. An already consumed stream may not be replayable. Also, if the client times out or the connection drops, the server may have received and processed part or all of the request.

### 2.8. Server, Gateway, and Downstream Services

After the request reaches the destination, response time may include:

- Gateway/load balancer ingestion and routing.
- Server-side queueing or concurrency limits.
- Authentication, authorization, and input validation.
- Business logic.
- Database/cache queries or calls to downstream services.
- Response serialization and writing response headers/body.

The client normally cannot see individual server steps directly without end-to-end tracing. Distributed traces link client outbound HTTP spans with server inbound HTTP spans and downstream work when trace context is propagated and systems are instrumented.

### 2.9. Receiving Response Headers and TTFB

**Time to First Byte (TTFB)** in HTTP client observability typically describes the interval from the start of the exchange until the first response byte or response headers arrive, depending on tool definitions.

High TTFB can stem from network round trips, server queueing, business processing, downstream dependencies, or gateways. Low TTFB does not guarantee a fast complete response: the server might send headers immediately and trickle the body very slowly.

When comparing TTFB across tools, verify start and end measurement points. One tool may start at socket open, another at API invocation; the numbers are not automatically equivalent.

### 2.10. Reading the Response Body

After headers arrive, the client must read the body. Download duration depends on payload size, bandwidth, packet loss, server streaming, consumption speed, and backpressure.

Distinguish:

- **Headers received:** client knows status code and headers.
- **Body complete:** entire body has been read.
- **Body consumed:** application finished consuming the stream; with reactive streams, timing can depend on the subscriber.

A response can deliver headers quickly yet never finish its body. Read/response timeouts and total deadlines must reflect desired body behavior, especially with streaming.

### 2.11. Decoding and Post-HTTP Processing

The client converts bytes into application data: decompression if applicable, selecting message converters, parsing JSON/XML, schema validation, and DTO mapping. Business code may then validate data, write to databases, or construct a response.

This is a major portion of end-to-end latency yet is not always captured in HTTP transport metrics. For instance, an API returns 200 fast, yet a 20 MB JSON payload takes significant time to parse; a dashboard showing only header wait time misses the real user experience.

## 3. Timing Concepts to Distinguish

| Metric | What Interval Does It Measure? | Question Answered |
|---|---|---|
| Queue/scheduling delay | Application waiting for worker, semaphore, or execution turn | Did work start promptly? |
| Pool acquisition time | Waiting to obtain a connection from the pool | Are enough idle connections available? |
| DNS duration | Resolving hostname | Is the resolver slow? |
| Connect duration | Establishing a new TCP connection | Can we reach the peer? |
| TLS handshake duration | Negotiating TLS on a new connection | Is HTTPS handshaking slow? |
| Request write/upload duration | Sending headers/body | Is the payload large or upload source slow? |
| TTFB | From defined start point to first response byte/headers | How long until the first response arrives? |
| Response body duration | Reading the full body | Is server/network content transfer slow? |
| Decode duration | Parsing bytes into objects | Is CPU/serializer the bottleneck? |
| Client call duration | From calling the client to completion per instrumentation definition | How long did the HTTP client call take? |
| End-to-end duration | From starting the business operation until result is ready | How long did the user or caller wait? |

Never compare two metrics sharing a name if their measurement boundaries differ. Document metric name, unit, start point, end point, and whether retries/body decoding are included.

### 3.1. Total Duration of a Single Attempt

For a sequential attempt, one can model:

\[
T_{\text{attempt}} =
T_{\text{queue}} +
T_{\text{prepare}} +
T_{\text{pool}} +
T_{\text{DNS}} +
T_{\text{connect}} +
T_{\text{TLS}} +
T_{\text{upload}} +
T_{\text{remote}} +
T_{\text{download}} +
T_{\text{decode}}
\]

This is a decomposition model for reasoning. Some clients fold multiple stages into one timer; some steps are skipped when reusing connections. With parallel fan-out, total duration is usually governed by the slowest branch rather than the sum of all branches.

### 3.2. Total Duration with Retries

If a call retries multiple times:

\[
T_{\text{call}} =
\sum_{i=1}^{n} T_{\text{attempt},i}
+
\sum_{i=1}^{n-1} T_{\text{backoff},i}
+
T_{\text{caller-overhead}}
\]

Retries increase both latency and load. A dashboard displaying only the final attempt's duration understates how long the caller waited. Observe overall call duration, attempt count, per-attempt duration, and backoff duration.

## 4. Placing Timeouts by Layer

A timeout bounds how long to wait for a specific activity. A reliable setup usually coordinates multiple limits:

| Timeout Type | Bounds | When Expired Usually Means |
|---|---|---|
| Application queue/admission timeout | Waiting for execution permit or worker | Application overloaded or concurrency-capped |
| Pool acquisition timeout | Waiting for a free connection | Pool full or connections held too long |
| DNS timeout | Waiting for name resolution | Resolver or DNS path issue |
| Connect timeout | Establishing TCP connection | Unable to connect within allowed time |
| TLS handshake timeout | Completing TLS handshake | Slow TLS handshake or network path |
| Response/read timeout | Waiting for response data per transport semantics | Peer stopped sending timely data or body stalled |
| Request/overall timeout | Completing a request within client-defined scope | Total exchange exceeded limit |
| Business deadline | Completing the entire business operation | No time budget remains to continue |

Not every library exposes separate settings for every row in this table. For example, DNS or TLS timeouts may not be exposed as standalone APIs; consult the active transport's documentation and verify via tests.

### 4.1. Per-Stage Timeouts and Overall Deadline

Per-stage timeouts isolate causes. An **overall deadline** ensures total work does not exceed the caller's budget.

For example, suppose a business operation has a 2.5-second deadline. A team might allocate target budgets like:

| Component | Illustrative Budget |
|---|---:|
| Queue/admission | 100 ms |
| Pool acquisition | 150 ms |
| DNS + TCP + TLS if new connection needed | 450 ms |
| Server response + body transfer | 1,500 ms |
| Decode and result mapping | 150 ms |
| Margin | 150 ms |
| **Total** | **2,500 ms** |

These numbers illustrate budget allocation, not default values. If retries are enabled, reserve budget for subsequent attempts and backoff; never grant another full 2.5 seconds to every attempt. If a connection is reused, the DNS/connect/TLS portion may be zero for that attempt.

Deadlines should be propagated down to sub-calls as **remaining time** when architecture supports it. A downstream service should not keep working after its caller has already timed out unless an explicit business requirement demands it. HTTP has no universal total-timeout header honored automatically by all servers and clients; if a system uses an internal header to propagate deadlines, define and validate that contract explicitly.

### 4.2. Timeout Does Not Mean the Request Was Not Processed

A client timeout only states that the client did not finish the exchange within budget. It **does not prove** the server never received or executed the operation.

Example: the client sends `POST /payments`, the server records the payment, and the response is lost on the return path. Timing out and retrying the POST can cause duplicate effects if the server lacks idempotency support.

Therefore:

- For write operations, define an idempotency key or duplicate-prevention mechanism.
- Record uncertain outcome state when a connection drops after sending a request.
- Do not translate every timeout into "server did not execute."
- Design reconciliation or status queries for non-repeatable business side effects.

### 4.3. Timeouts and Cancellation

When a timeout fires, the client typically attempts to cancel work or close/cancel the associated stream. How effective cancellation is depends on transport, request state, and server. The server may keep processing if it already received the request and never received a cancellation signal.

In reactive flows, cancellation signals the upstream publisher. It does not guarantee a remote transaction rolls back. Track cancellations, timeouts, and network errors separately when they have distinct operational meanings.

## 5. Configuring Timeouts in Popular HTTP Clients

### 5.1. JDK HttpClient

JDK HttpClient provides two commonly used bounds:

- `HttpClient.Builder.connectTimeout(...)`: bounds time to establish a new connection.
- `HttpRequest.Builder.timeout(...)`: bounds request duration per JDK HttpClient semantics; upon expiration, the request may fail with `HttpTimeoutException`.

Example:

```java
HttpClient client = HttpClient.newBuilder()
    .connectTimeout(Duration.ofMillis(400))
    .followRedirects(HttpClient.Redirect.NORMAL)
    .build();

HttpRequest request = HttpRequest.newBuilder()
    .uri(URI.create("https://catalog.example/api/books/b-42"))
    .timeout(Duration.ofSeconds(2))
    .header("Accept", "application/json")
    .GET()
    .build();

long started = System.nanoTime();

try {
    HttpResponse<String> response =
        client.send(request, HttpResponse.BodyHandlers.ofString());

    long elapsedNanos = System.nanoTime() - started;
    System.out.printf(
        "status=%d durationMs=%.1f%n",
        response.statusCode(),
        elapsedNanos / 1_000_000.0
    );
} catch (HttpTimeoutException ex) {
    long elapsedNanos = System.nanoTime() - started;
    // Record timeout and elapsed duration.
    System.out.printf("timeout after %.1f ms%n",
        elapsedNanos / 1_000_000.0);
}
```

The example uses `BodyHandlers.ofString()`, so `send()` returns after the body is received and converted to a `String`. With streaming body handlers, when headers arrive and when the application finishes consuming the body can differ; measure separately according to goal.

`HttpRequest.timeout` is not an API for independently configuring pool acquire, DNS, TLS, upload, and read timeouts. JDK HttpClient manages connection reuse/pooling internally; do not assume one method sets every transport bound. Check docs for your running JDK version, especially with async or streaming bodies.

### 5.2. Spring RestClient and Request Factory

`RestClient` is a synchronous API; timeouts and connection management are governed by `ClientHttpRequestFactory` and the underlying HTTP transport. An application can use JDK HttpClient via `JdkClientHttpRequestFactory` or choose Apache HttpComponents for tailored pool/transport settings.

Illustrative example using JDK HttpClient as the transport:

```java
HttpClient jdkClient = HttpClient.newBuilder()
    .connectTimeout(Duration.ofMillis(400))
    .build();

JdkClientHttpRequestFactory requestFactory =
    new JdkClientHttpRequestFactory(jdkClient);

requestFactory.setReadTimeout(Duration.ofSeconds(2));

RestClient catalogClient = RestClient.builder()
    .baseUrl("https://catalog.example")
    .requestFactory(requestFactory)
    .build();
```

Check your exact Spring Framework version to verify the API and how `readTimeout` maps to the JDK request. With Apache HttpComponents, configure pool connection-request timeout, connect timeout, and response timeout separately via the API of your HttpComponents version. Property names and timeout types vary across versions.

Do not create a new `RestClient` or request factory per request. Manage client lifecycle at the application scope and share verified configuration.

### 5.3. Spring WebClient with Reactor Netty

With Reactor Netty, you can configure pool wait, TCP connect, and response read limits on the connector, then use Reactor `timeout` to place a deadline on the publisher.

```java
ConnectionProvider pool = ConnectionProvider.builder("catalog-pool")
    .maxConnections(100)
    .pendingAcquireTimeout(Duration.ofMillis(200))
    .build();

reactor.netty.http.client.HttpClient transport =
    reactor.netty.http.client.HttpClient.create(pool)
        .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 400)
        .responseTimeout(Duration.ofSeconds(2));

WebClient catalogClient = WebClient.builder()
    .baseUrl("https://catalog.example")
    .clientConnector(new ReactorClientHttpConnector(transport))
    .build();

Mono<BookDto> book = catalogClient.get()
    .uri("/api/books/{id}", "b-42")
    .retrieve()
    .bodyToMono(BookDto.class)
    .timeout(Duration.ofMillis(2500));
```

Imports and exception handling are omitted in the snippet. `pendingAcquireTimeout` limits connection pool wait time; `CONNECT_TIMEOUT_MILLIS` limits new TCP connections; `responseTimeout` bounds response reads per Reactor Netty semantics; Reactor's `timeout` operator limits publisher inactivity/completion according to its placement in the pipeline.

Multiple timeouts can interact. Define clearly where the overall deadline starts and whether the pipeline includes decoding. For long-lived streaming `Flux` flows like SSE, a short total timeout can kill a healthy active stream; use an inactivity timeout or protocol-appropriate heartbeat policy instead.

## 6. Measuring Latency with the Right Clock

### 6.1. Use a Monotonic Clock for Durations

To measure elapsed time within the same Java process, use `System.nanoTime()`:

```java
long started = System.nanoTime();

try {
    callRemoteService();
} finally {
    long elapsedNanos = System.nanoTime() - started;
    recordDuration(elapsedNanos);
}
```

`System.nanoTime()` is suited for elapsed time differences because it is a monotonic clock for duration measurement. Never use `System.currentTimeMillis()` for accurate durations: the system wall clock can be synchronized or adjusted.

Wall-clock timestamps remain useful for logging events and correlating logs across systems, yet the difference between two wall-clock timestamps on two machines should not be used as an accurate latency measurement without accounting for clock skew.

### 6.2. Measure Across Multiple Boundaries

A practical approach is recording these milestones:

| Milestone | Meaning |
|---|---|
| `operation.started` | Business operation starts |
| `http.call.started` | HTTP client call starts |
| `http.response.headers` | Response headers received |
| `http.response.body.completed` | Response body completely read |
| `http.decode.completed` | Parsing/deserialization completed |
| `operation.completed` | Business operation completed |

From these milestones you can compute:

- `http.client.duration`: from calling the client to client completion under the chosen definition.
- `time_to_first_response`: from calling the client to receiving the first headers/bytes.
- `response_body.duration`: from receiving headers to completing the body.
- `decode.duration`: from having bytes/body to producing application objects.
- `operation.duration`: from business start to business completion.

Not every client API exposes each exact milestone without hooking into the transport. If only total HTTP client time is available, name the metric honestly for what it covers rather than labeling it DNS, TTFB, or server processing.

### 6.3. Use Histograms and Percentiles

Latency should never be summarized solely by averages. An average can hide a small group of very slow requests.

Commonly useful percentiles:

- **p50:** typical median behavior across the distribution.
- **p95:** 95% of requests complete at or below this latency.
- **p99:** exposes the slow tail, often critical in high-load systems.
- **max:** useful for catching extreme outliers, though sensitive to small sample sizes.

Track histograms per upstream and operation with bounded label cardinality. Pair latency with throughput, error rate, timeout count, retry count, active/pending connections, and saturation to isolate causes.

### 6.4. Avoid High-Cardinality Metric Labels

Never use values that vary per request as metric labels:

- Full URLs containing user IDs or order IDs.
- Arbitrary query strings.
- Correlation IDs, trace IDs, or user IDs.
- Exception messages with dynamic content.

Prefer bounded-cardinality labels such as HTTP method, route template, target service name, status class, or error category. Trace IDs belong in traces and logs to correlate events, not as metric labels.

## 7. Observability via Logs, Metrics, and Distributed Tracing

The three observability pillars complement each other:

| Pillar | Answers | Recommended Content |
|---|---|---|
| Logs | What happened to a specific request? | Correlation/trace ID, upstream, method, route template, status or error category, attempt, duration |
| Metrics | How frequently is the issue occurring? | Latency histograms, request rate, error/timeout/retry counts, pool utilization |
| Traces | Which service/span consumed the time in a flow? | Inbound/outbound spans, dependency calls, databases, gateways, per-span durations |

### 7.1. HTTP Client Spans

An outbound HTTP span should typically record enough context to identify:

- HTTP method.
- Target/upstream service or server address per telemetry policy.
- Route template, not URLs containing sensitive data.
- Status code if a response arrived.
- Error/timeout outcome and relevant exception type.
- Span duration and trace context linkage.

W3C Trace Context normally uses `traceparent` and optionally `tracestate` to propagate trace context. Propagate only tracing headers allowed by organizational policy; never put access tokens, cookies, or personal data into baggage or span attributes.

### 7.2. Distinguishing Client Duration from Server Duration

Suppose a trace shows:

- Outbound span from service A to service B: 1.8 seconds.
- Inbound span of service B: 1.2 seconds.
- The difference may include network, proxies, uninstrumented queues, or differing span boundary definitions.

Do not jump to the conclusion that 600 ms is "network latency." There may be unrecorded spans or differing span start/end hooks. Inspect the full trace and transport metrics before assigning blame.

### 7.3. Automatic Instrumentation Does Not Always Provide Full Detail

Spring/Micrometer Observation and OpenTelemetry instrumentation can automatically create HTTP client observations/spans and total duration metrics. However, DNS, pool wait, TCP connect, TLS handshake, TTFB, and body transfer may require connector-specific hooks or metrics.

When deep diagnosis is needed, add instrumentation at the proper layer instead of guessing per-stage splits from one aggregate number. Avoid logging sensitive bodies or headers just to increase visibility.

## 8. Reading Symptoms to Isolate Incidents

| Observed Symptom | Cause Group to Investigate | Verification Step |
|---|---|---|
| Rising pool pending, pool acquire timeouts | Small pool, unconsumed/unclosed response bodies, requests holding connections long | Inspect active/idle/pending, body lifecycle, and concurrency caps |
| Rising DNS duration or resolution failures | DNS resolver, cache, network config | Compare resolution from host/container; check resolver and cache |
| Rising connect timeouts | Routing, firewall, unreachable target, listen backlog | Test TCP to exact host/port, network path, and server listener |
| Slow/failing TLS handshake | Certificates, trust store, proxy, TLS negotiation, CPU | Inspect certificate chain, TLS logs, and handshake duration |
| High TTFB, short body | Server queue/processing, gateway, or downstream | Use distributed traces and server-side latency |
| Low TTFB, high body duration | Large payload, bandwidth, slow streaming, slow server flush | Measure body size, read speed, and inter-chunk timing |
| Rising HTTP 5xx | Application/upstream/gateway failure | Correlate status, server logs, and traces |
| Timeouts rise yet server logs show successful transactions | Slow/lost response or overly short client deadline | Business reconciliation, idempotency, and traces |
| Latency rises with concurrency while CPU stays low | Pool/queue/network saturation | Inspect pool wait, active connections, and concurrency limits |
| Decode duration rises, TTFB steady | Large payload, JSON parsing, converter, or CPU | Profile CPU, measure payload size and parse duration |

A helpful rule: **never label every failure without a response as HTTP 5xx**. DNS failures, TCP connect timeouts, TLS failures, pool acquisition timeouts, and read timeouts normally lack an HTTP status code. Store them under the appropriate transport error category.

## 9. Testing Each Stage and Abnormal Network Conditions

Testing only an endpoint returning immediate 200 proves just the happy path. To verify timeouts and measurements, simulate varied behaviors.

| Test Scenario | How to Simulate | What to Verify |
|---|---|---|
| Pool exhaustion | Small pool limit, hold some responses open, send concurrent requests | Pending acquire grows and pool timeout fires properly |
| DNS failure/slowness | Controllable resolver/test environment or unresolvable host | DNS error classified separately; not mistaken for HTTP status |
| TCP refused | Call a port with no listener in test environment | Connect failure recorded |
| TCP unresponsive | Network fault injection/firewall in isolated environment | Connect timeout and overall deadline take effect |
| Invalid TLS certificate | HTTPS test server with untrusted cert | Client rejects handshake; never disable TLS verification to pass tests |
| Slow server before headers | Stub server delays sending response headers | TTFB/response timeout reflects the delay |
| Fast headers, slow body | Send headers then drip body chunks with delays | Separately measure header arrival and body completion |
| Large body | Return controlled large payload | Measure transfer and decode; verify memory limits |
| Mid-body reset | Drop socket after partial response | Body read fails; response is never treated as complete |
| 429/503 | Return status and appropriate `Retry-After` | Retries honor policy, attempt cap, and total deadline |
| Server finishes work but response lost | Server records operation then drops connection before replying | Client does not retry non-idempotent writes lacking idempotency |
| High concurrency | Step up concurrency while holding payload/rate steady | Locate pool saturation point, tail latency, and error rate |

Tools such as WireMock, MockWebServer, or fault-injection proxies can simulate response delays, throttling, and disconnects. An in-memory mock cannot fully simulate DNS, TCP, TLS, or packet loss; test at the appropriate network layer for those cases.

### 9.1. Timeout Tests Must Check Both Timing and Error Type

A good test does more than assert "an exception was thrown." It verifies:

1. The right exception or error category (pool acquire, connect, response/read, total deadline).
2. Completion time falls within a reasonable window around the configured timeout, accounting for scheduler jitter.
3. Request/attempt count is exact, with no unexpected retries.
4. Response bodies/connections are released cleanly so the pool does not leak.
5. Metrics, traces, and logs record the proper outcome.
6. For write operations, the server is not invoked repeatedly, or the test proves idempotency works.

Do not assert duration against an exact millisecond value; CI, schedulers, and network environments fluctuate. Use an acceptable tolerance range and test policy deterministically.

## 10. Example Analysis of a Slow Call

Suppose a dashboard shows p95 latency for reading product details jumped from 350 ms to 2.2 seconds. Before changing timeouts, inspect the signals:

- `http.client.duration` increased.
- TTFB rose to 1.9 seconds.
- Response body duration stayed around 80 ms.
- Pool pending is near 0; connect failures did not increase.
- Traces show the inbound span on the catalog service lasted about 1.7 seconds.

These signals indicate the time is primarily spent before response headers and inside the catalog service or its dependencies. Enlarging the pool or shrinking connect timeout will not address the root cause. The next step is opening the catalog trace to check server queues, databases, and outbound dependencies.

Another scenario: TTFB is only 100 ms while body duration jumped to 1.8 seconds; the body is larger than before. Here, inspect payload size, streaming, bandwidth, and deserialization time. Looking only at TTFB would miss the primary slowdown.

## 11. Practical Workflow When an HTTP Call Is Slow

Follow this order to avoid changing timeouts by guesswork:

1. **Define measurement boundaries.** Where does call duration start and end; does it include queueing, retries, body decoding, and business mapping?
2. **Inspect distributions.** p50/p95/p99, request rate, status/error rate, and when the spike began.
3. **Check retries.** Attempt counts, backoff, and total wait time; separate a slow attempt from multiple attempts.
4. **Check the pool.** Active/idle/pending, acquire duration, pool timeouts, and body lifecycle.
5. **Separate TTFB from body.** Determine whether the server stalls before headers or streams the body slowly.
6. **Open traces.** Follow gateway, server, database, and downstream dependencies.
7. **Cross-check network layer.** When evidence points there, inspect DNS, TCP, TLS, and packet-level behavior.
8. **Tune timeouts against the deadline.** Set bounds at the right layer, reserving budget for decoding and retries if present.
9. **Re-test.** Simulate slowness, resets, pool saturation, and high concurrency; verify both behavior and telemetry.

## 12. Common Mistakes

- **Using connect timeout as a total timeout.** A request can connect successfully and then hang waiting for the server forever if no other limit exists.
- **Assuming every request runs DNS/TCP/TLS.** Connection reuse and HTTP/2 multiplexing can skip new setup steps.
- **Measuring only until response headers.** The body can transfer slowly or never finish.
- **Using wall-clock time for duration.** System clock shifts can corrupt measurements.
- **Looking only at average latency.** p95/p99 and histograms expose tail latency hidden by averages.
- **Calling a pool timeout a connect timeout.** The two failures point to different resources to inspect.
- **Immediately enlarging the pool when latency rises.** If downstream is overloaded, opening more connections can worsen matters.
- **Retrying after every timeout.** A timeout does not show the server never executed the task.
- **Putting a short total timeout on long-lived streams.** Overall deadlines can kill healthy streams; use inactivity/heartbeat timeouts where appropriate.
- **Recording full URLs/tokens/bodies in metrics or logs.** This risks data leaks and cardinality explosion.

## 13. Design and Operations Checklist

Before taking an HTTP client to production, confirm:

- [ ] Identified all stages that can occur along the request path.
- [ ] Distinguished queue delay, pool acquire, DNS, connect, TLS, TTFB, body read, and decode.
- [ ] Configured timeouts at all transport layers that support them.
- [ ] Defined an overall deadline aligned with the caller's budget.
- [ ] Attempt timeouts and backoff do not exceed the overall deadline.
- [ ] Write requests have idempotency/reconciliation for uncertain outcomes.
- [ ] Connection pool has bounds, active/pending metrics, and acquire timeout.
- [ ] Call duration is measured with a monotonic clock or standard instrumentation.
- [ ] Histograms and p50/p95/p99 are tracked per upstream/route template.
- [ ] Logs, metrics, and traces contain no secrets or high-cardinality labels.
- [ ] Tested pool exhaustion, DNS/TCP/TLS failures, slow headers, slow bodies, and connection resets.
- [ ] Verified cancellation and release of response bodies/connections.

## 14. Self-Check Questions

1. A request takes 2 seconds before receiving response headers, yet the body downloads in 40 ms. Which spans/metrics must you inspect to separate server processing from DNS, pool wait, and connect?
2. Why does connect timeout fail to protect the application from a server that accepted the connection but never sends a response?
3. A response has an 80 ms TTFB, yet the body finishes after 3 seconds. Which indicators should be separated to find the cause?
4. How do pool acquire timeout and TCP connect timeout differ? Give one symptom for each.
5. When a POST times out after the server already wrote data, why can automatic retries be dangerous? What design protects the business operation?
6. Why should an SSE `Flux` not always have a short total timeout applied? What type of limit detects a stalled stream?
7. If an HTTP client metric records only total duration, can you conclude DNS or TLS is slow? What additional evidence is needed?
8. When calling two services in parallel via fan-out, does total latency depend on the sum of both branches or the slower branch? Explain.

## 15. References

- **Java SE — `java.net.http.HttpClient`:** builder, connect timeout, sync/async sending, and response body management. https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html
- **Java SE — `HttpRequest.Builder`:** request timeout and request configuration. https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html
- **Spring Framework — REST Clients:** RestClient, RestTemplate, request factories, and HTTP transport configuration. https://docs.spring.io/spring-framework/reference/integration/rest-clients.html
- **Spring Framework — WebClient:** configuring WebClient and reactive response handling. https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html
- **Reactor Netty — HTTP Client:** connection pool, connect timeout, response timeout, and transport observability. https://projectreactor.io/docs/netty/release/reference/http-client.html
- **Micrometer Observation:** observation model, metrics, and tracing in Spring applications. https://docs.micrometer.io/micrometer/reference/observation.html
- **OpenTelemetry — HTTP semantic conventions:** attributes and conventions for HTTP client/server spans and metrics. https://opentelemetry.io/docs/specs/semconv/http/

Timeout configuration APIs vary across JDK, Spring Framework, Reactor Netty, and connector versions. Always cross-check the documentation for your project's exact dependency versions and test the actual behavior of the running transport.
