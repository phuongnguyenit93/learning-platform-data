# Connection Leasing, Pending Acquisition Queues, and Wait Bounds

Suppose an integration service calls an inventory API 150 times per second. Each response normally takes 100–250 ms, but when the upstream slows to 3 seconds, new requests begin **waiting to lease a connection from the pool**. Even with zero DNS or TCP errors, the pending request count climbs; many callers expire before ever being sent. If the application immediately retries after every failure, the overload is amplified even further.

This lesson belongs to the **Connections and Pooling** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. Within the module scope, we design reliable HTTP clients for service integration: from URIs, headers, methods, and responses to authentication, timeouts, retries, connection management, observability, and testing abnormal network conditions. The focus here is **connection leasing**, **connection acquisition queues**, and **wait bounds**, rather than merely increasing socket counts.

After this lesson, you will be able to:

- Distinguish **connection acquisition/lease**, **idle**, **leased/active**, **pending**, and total connections.
- Explain the lifecycle: acquire → connect or reuse → send request → read response body → release/close.
- Distinguish **connection request/acquire timeout**, **connect timeout**, **read/response timeout**, and **overall deadline**.
- Configure **Apache HttpClient 5** and **Reactor Netty ConnectionProvider** with bounded pools and queues.
- Understand the differences in **JDK HttpClient**, **OkHttp Dispatcher**, and **HTTP/2 multiplexing**.
- Coordinate pools with bulkheads, rate limiters, retry budgets, cancellation, and response body management.
- Observe pool saturation, diagnose errors, size pools, and test connection exhaustion against real servers.

> **Illustrative versions:** Java 17+, Spring Framework 6.x, Apache HttpClient 5.x, Reactor Netty 1.1/1.2, and common OkHttp APIs. Timeout settings and resource accounting may vary by version and HTTP transport, so always consult the Javadoc of your exact dependencies. Domains such as `api.example.com` are illustrative only.

## 1. What is connection leasing?

In a pooled HTTP client, **connection leasing** is the act of granting a request/exchange permission to use an eligible connection. An idle connection may be reused; if none is available and the pool still has capacity, the client opens a new connection; if the pool has reached its limit, the request may enter a **pending acquisition** state to wait for a connection to be released.

| Term | Meaning | Example |
| --- | --- | --- |
| **Acquire / lease** | Requesting and receiving permission to use a connection. | HTTP/1.1 GET requesting a connection to a host. |
| **Release** | Returning an eligible connection to the pool when an exchange finishes, or discarding it if not reusable. | Reading the full response and closing the body. |
| **Idle / available** | Open connection that is not busy as defined by the pool. | A keep-alive socket waiting for a new request. |
| **Leased / active** | Connection currently serving an exchange or held for one. | A GET receiving a response body. |
| **Pending acquisition** | Request waiting because no connection has been granted yet. | All eligible connections are busy. |
| **Pool capacity** | Limit on connections managed within a scope. | 20 connections for a route. |
| **Connection establishment** | Creating a TCP connection, TLS session, or proxy tunnel when required. | Opening a new HTTPS connection. |
| **Acquire timeout** | Maximum duration to wait for a connection to be granted. | Waiting at most 500 ms in the queue. |

**Leasing does not mean TCP connect.** A lease may reuse an idle connection without opening a new socket. Conversely, if the pool decides to open a new connection, it still has to pass TCP connect/TLS before use.

~~~mermaid
flowchart TD
    R["Request starts"] --> A["Request connection from pool"]
    A --> Q{"Suitable idle connection?"}
    Q -->|Yes| L["Lease and reuse connection"]
    Q -->|No, capacity left| N["Open new TCP/TLS connection"]
    Q -->|Limit reached| P{"Room in pending queue?"}
    P -->|No| F["Queue full / fail-fast error"]
    P -->|Yes| W["Wait for a connection to be returned"]
    W --> T{"Acquire timeout expired?"}
    T -->|Yes| U["Acquire timeout error"]
    T -->|No| A
    N -->|Success| L
    N -->|TCP/TLS error| E["Transport error"]
    L --> H["Send request, receive status and body"]
    H --> D{"Exchange complete, socket healthy?"}
    D -->|Yes| I["Release for reuse"]
    D -->|No / cancel / error| X["Close or discard"]
~~~

This diagram illustrates the core principle, mainly from an HTTP/1.1 perspective. **HTTP/2 supports multiple concurrent streams on one socket**, so an active connection does not necessarily carry only one request; lease/stream details depend on the transport.

### 1.1. Pools can be partitioned by route or remote address

Apache HttpClient typically enforces **max total** and **max per route** limits; Reactor Netty `ConnectionProvider` usually manages pools per **remote endpoint**. A route may depend on host, port, scheme, and proxy/tunnel depending on the implementation. A system with 10 application instances each opening up to 20 connections can create more than 20 total connections to the same upstream.

**Do not compare a per-route limit against total sockets across all hosts** and conclude the pool is broken. First identify the scope and counting unit used by your actual library.

## 2. Distinguishing active, idle, pending, and total

Suppose an HTTP/1.1 pool has a maximum of eight connections for one route:

~~~text
Normal state:
  active / leased:  6   [A A A A A A]
  idle:             2   [I I]
  pending:          0
  total open:       8

A new request can use one of the idle connections.
~~~

When all eight connections are busy:

~~~text
Saturated state:
  active / leased:  8   [A A A A A A A A]
  idle:             0
  pending:          4   [Q Q Q Q]
  total open:       8

Next request: queued if queue capacity remains,
or rejected when the queue is full.
~~~

In the simple model, **total open roughly equals active + idle** at a steady point in time. However, during connection setup/teardown or under HTTP/2 multiplexing, these metrics may carry different semantics. Do not treat that equation as a cross-library invariant.

### 2.1. Pending requests may not have sent a single byte

A pending request may **not have started a TCP connect or sent an HTTP request to the server**. Therefore:

- **Pending acquire timeout** is a client-side resource error, **not an HTTP 503** returned by the upstream.
- An upstream may have no record of this failed request in its access logs.
- Immediately retrying a failed pending request can lengthen the queue further.
- Once the caller's deadline has expired, a pending request must be cancelled so it does not trigger late I/O.

### 2.2. Active does not necessarily mean exchanging bytes

A connection can remain leased while waiting for response headers, slowly reading a large body, serving a long-lived stream, or simply because the application forgot to close the response. Continuously high `active` alone does not prove a connection leak; measure **lease hold duration, response latency, body progress, and cancellation**.

## 3. Acquisition queue: capacity and wait duration

When no connection is ready, the pool decides whether to hold the waiting request. There are two independent limits:

1. **Pending queue capacity**: how many waiting requests at most?
2. **Acquire timeout**: how long may each request wait?

| Policy | Benefits | Risks |
| --- | --- | --- |
| **No waiting, fail-fast** | Protects resources, predictable latency. | Can reject brief micro-bursts even if a connection is about to free up. |
| **Bounded queue, short timeout** | Absorbs small spikes; stops early under overload. | Requires sizing based on SLA rather than guesswork. |
| **Large queue, long timeout** | Fewer immediate acquisition errors. | Stale requests wait long, heap grows, terrible p99. |
| **Unbounded queue** | Appears not to reject requests initially. | Backlog and memory can grow without bound. |

If the incoming rate \(\lambda\) exceeds the service rate \(\mu\) over a sustained period, the queue tends to grow:

\[
\Delta Q \approx (\lambda-\mu)t
\]

For example, 100 requests/second arrive while the pool/upstream only completes around 80 requests/second under current conditions. After 2 seconds, the backlog can grow by nearly 40 requests if there is no rejection, cancellation, or timeout. Increasing pending capacity from 40 to 400 only delays overload reporting if the service rate stays lower than the arrival rate.

### 3.1. Why do oversized queues hurt latency?

A new request can spend most of its lifetime **just waiting for a connection**, before sending any bytes over the network. If wait time is not counted against the caller's deadline, the upstream may receive a request after the business operation no longer needs the result. When the upstream recovers, a large backlog can also unleash a sudden load spike.

Do not try to fix every queue-full error by enlarging the queue. Examine **upstream throughput**, **connection hold duration**, and **retry volume**.

### 3.2. Pending queues do not replace admission control

A system can accumulate multiple layers of queues:

~~~text
Application queue -> Bulkhead queue -> HTTP pool pending queue -> Network
~~~

If each layer allows long waits without propagating a shared deadline, total latency can exceed the SLA many times over. Establish **one or a few intentional admission control points**, bound backlogs, and cancel work that has lost its value.

## 4. Acquire timeout, connect timeout, and response timeout differ

An HTTP request can pass through several stages:

~~~text
T0: logical request starts
    |
    | 500 ms waiting in pool
    v
T1: acquire succeeds
    |
    | 100 ms opening TCP/TLS if needed
    v
T2: send HTTP request
    |
    | 900 ms waiting for response and body
    v
T3: decode + validate 100 ms
    |
T4: finishes after 1,600 ms total
~~~

| Timeout | Stage bounded | What must not be misunderstood |
| --- | --- | --- |
| **Connection request/acquire timeout** | Waiting for the pool to grant a connection. | Not a connect timeout or an HTTP status. |
| **Connect timeout** | Opening a TCP connection to the peer. | Does not bound queue, body, or retry time. |
| **TLS handshake timeout** | TLS handshake. | Does not automatically bound read timeout. |
| **Read/response timeout** | Waiting for response data per transport semantics. | Not necessarily the total duration limit of a long stream. |
| **Overall deadline/call timeout** | Entire logical operation, including attempts/backoff when properly designed. | Does not exist automatically from individual stage timeouts. |

If the SLA is 1,500 ms, a request taking 1,600 ms total has already missed its target even though connect timeout and response timeout each stayed below their individual thresholds. You need an **overall deadline propagated down to cancellation**.

### 4.1. Available idle connections skip certain steps

When reusing an already-open socket, a new TCP connect/TLS handshake typically does not occur, so connect timeout is not the main source of delay. However, an idle socket may already have been closed by the server/proxy; the request can still hit a reset or I/O error on reuse. **A successful lease does not guarantee a successful request.**

### 4.2. Acquire timeout is not HTTP 408/504

**HTTP 408** and **504** are status codes contained in an HTTP response sent by a peer. **Pool acquire timeout** is a local failure to obtain a connection in time, possibly before any HTTP request was sent. If a gateway translates this error into an HTTP status for its caller, it must still preserve the **internal cause** such as `pool_acquire_timeout` for accurate observability.

### 4.3. Time budgets should tie to the SLA

Example of a lookup with a 1,500 ms total SLA:

~~~text
Total SLA:                 1,500 ms
Acquire wait budget:         250 ms
Connect/TLS budget:          200 ms
Response/decode budget:      900 ms
Safety margin:               150 ms
~~~

This illustrates how to allocate a budget rather than a rigid additive formula for timeouts, since some timeout scopes can overlap. If the caller only has 100 ms of deadline remaining, waiting up to 2 seconds on the pool is no longer appropriate for the current request.

## 5. Apache HttpClient 5: leasing via connection manager

In Apache HttpClient 5, **PoolingHttpClientConnectionManager** manages connections and leasing/releasing. **RequestConfig.connectionRequestTimeout** bounds the time spent **waiting to acquire a connection from the pool**.

### 5.1. Configuring max total, per route, and connection request timeout

~~~java
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.util.Timeout;

PoolingHttpClientConnectionManager manager =
        PoolingHttpClientConnectionManagerBuilder.create()
                .setMaxConnTotal(80)
                .setMaxConnPerRoute(20)
                .build();

RequestConfig requestConfig = RequestConfig.custom()
        .setConnectionRequestTimeout(Timeout.ofMilliseconds(500))
        .setResponseTimeout(Timeout.ofSeconds(5))
        .build();

CloseableHttpClient apacheClient = HttpClients.custom()
        .setConnectionManager(manager)
        .setDefaultRequestConfig(requestConfig)
        .build();
~~~

**Configuration breakdown:**

- **maxConnTotal(80)**: overall limit within the manager's scope.
- **maxConnPerRoute(20)**: limit per route; can be reached before the total limit.
- **connectionRequestTimeout(500 ms)**: limit on waiting for a lease from the pool.
- **responseTimeout(5s)**: timeout for the response stage per Apache transport; does not replace an overall deadline.
- Client and manager are long-lived; do not create and close them per request.

In Apache HttpClient 5, **connect timeout** configuration may reside on **ConnectionConfig** and the connection manager depending on version; never confuse connect timeout with connection request timeout.

### 5.2. Integrating into Spring RestClient or RestTemplate

~~~java
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

HttpComponentsClientHttpRequestFactory factory =
        new HttpComponentsClientHttpRequestFactory(apacheClient);

RestClient restClient = RestClient.builder()
        .baseUrl("https://api.example.com")
        .requestFactory(factory)
        .build();
~~~

`RestClient` is the high-level API, while Apache HttpClient via the factory governs connection acquisition. Similarly, `RestTemplate` can use **HttpComponentsClientHttpRequestFactory**. An HTTP Interface proxy backed by **RestClientAdapter** also inherits the pool and timeouts from the underlying `RestClient`.

**Do not close `apacheClient` after each exchange.** When managed as a Spring bean, close `CloseableHttpClient` via its destroy method **close** on application shutdown; the shared pool may still be serving concurrent requests.

### 5.3. Per-route saturation differs from total saturation

Suppose **maxTotal=80** and **maxPerRoute=20**. A host actively using all 20 connections will be throttled even though the manager as a whole has only opened 20 sockets; raising `maxTotal` from 80 to 100 **will not unblock** that route while `maxPerRoute` remains 20.

Conversely, a system accessing ten hosts can hit `maxTotal` before any single route reaches 20. When investigating acquisition timeouts, examine **both total pool stats and per-route pool stats**.

### 5.4. Completing exchanges must return connections properly

An HTTP/1.1 connection is generally only eligible for reuse once the response entity has been **fully read or closed** per contract. If the application uses Apache HttpClient directly or leaves an `InputStream` open, the connection can remain leased. Spring usually manages response closing for standard message conversion paths, but streaming code must clearly track ownership.

Do not return an `InputStream` out of a method whose response was already closed, nor buffer entire large response bodies into RAM just to "free connections faster." Use bounded streaming, consume/close within scope, and verify mid-stream errors.

## 6. Reactor Netty: ConnectionProvider and pending acquisition

For Spring `WebClient` backed by Reactor Netty, **ConnectionProvider** exposes explicit pool and pending queue knobs:

| Setting | Role |
| --- | --- |
| **maxConnections(n)** | Limits connections managed per pool/remote endpoint depending on implementation. |
| **pendingAcquireMaxCount(n)** | Limits the number of requests waiting to acquire a connection. |
| **pendingAcquireTimeout(duration)** | Maximum time a request may wait to acquire. |
| **maxIdleTime(duration)** | Maximum time a connection may remain idle. |
| **maxLifeTime(duration)** | Maximum connection lifetime. |
| **evictInBackground(duration)** | Periodically scans/evicts old or invalid connections. |

### 6.1. Configuring WebClient with a bounded queue

~~~java
import java.time.Duration;
import io.netty.channel.ChannelOption;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

ConnectionProvider provider = ConnectionProvider.builder("inventory-api")
        .maxConnections(24)
        .pendingAcquireMaxCount(48)
        .pendingAcquireTimeout(Duration.ofMillis(750))
        .maxIdleTime(Duration.ofSeconds(30))
        .maxLifeTime(Duration.ofMinutes(5))
        .evictInBackground(Duration.ofSeconds(30))
        .build();

HttpClient transport = HttpClient.create(provider)
        .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 2_000)
        .responseTimeout(Duration.ofSeconds(5));

WebClient webClient = WebClient.builder()
        .baseUrl("https://api.example.com")
        .clientConnector(new ReactorClientHttpConnector(transport))
        .build();
~~~

**24 connections / 48 pending / 750 ms** are illustrative values only. Choose thresholds from your SLA, p95/p99 latency, instance count, and upstream quota; do not copy them blindly across all APIs. When the pool is fully occupied, new requests wait if queue capacity remains; after 750 ms without acquiring a connection, they fail. **responseTimeout** does not replace `pendingAcquireTimeout`.

### 6.2. Managing ConnectionProvider by application lifecycle

~~~java
import org.springframework.context.annotation.Bean;
import reactor.netty.resources.ConnectionProvider;

@Bean(name = "inventoryConnectionProvider", destroyMethod = "dispose")
ConnectionProvider inventoryConnectionProvider() {
    return ConnectionProvider.builder("inventory-api")
            .maxConnections(24)
            .pendingAcquireMaxCount(48)
            .pendingAcquireTimeout(Duration.ofMillis(750))
            .build();
}
~~~

Never create a new provider per `WebClient` request. When multiple `WebClient`s share one provider, clarify who owns disposal; do not dispose the provider while other components still use it. **ConnectionProvider** and **event loop resources** have distinct lifecycles; creating a custom provider does not necessarily require creating a separate event-loop group.

### 6.3. FIFO, LIFO, and idle connections

Reactor Netty can support choosing **fifo()** or **lifo()** for the reuse order of idle connections:

~~~text
Connection A: idle 40 seconds
Connection B: idle 10 seconds
Connection C: idle 1 second

FIFO -> prefers A (longest idle).
LIFO -> prefers C (most recently used).
~~~

This controls the selection order of **idle connections**, and is not automatically a FIFO policy for pending requests. Connections that have been idle for a long time may already have been closed by proxies/servers. Setting **maxIdleTime** lower than the proxy's keep-alive duration typically lowers stale reuse risk, though a race still exists between status checks and peer socket closure.

### 6.4. Oversized pending queues are risky

If an upstream is responding slowly and the queue grows, permitting thousands of pending requests retains numerous subscribers, request contexts, and outbound payloads. When the upstream recovers, that backlog can slam it with a sudden wave of traffic. Choose a **bounded pendingAcquireMaxCount**, apply timeouts, and enforce application-level admission control when needed.

## 7. Comparison with JDK HttpClient and OkHttp

Not every HTTP client exposes leasing APIs like Apache or Reactor Netty:

| Client | Connection management | Relevant limits | Notes |
| --- | --- | --- | --- |
| **Apache HttpClient 5** | `PoolingHttpClientConnectionManager`. | Max total, per route, **connectionRequestTimeout**. | Leasing and releasing are explicit. |
| **Reactor Netty** | `ConnectionProvider`. | `maxConnections`, `pendingAcquireMaxCount`, **pendingAcquireTimeout**. | Reactive, supports HTTP/2 multiplexing. |
| **JDK java.net.http.HttpClient** | Internal connection reuse/pooling. | `connectTimeout`, `HttpRequest.timeout`, app concurrency. | No public API equivalent to Apache `connectionRequestTimeout`. |
| **OkHttp** | `ConnectionPool` + `Dispatcher`. | Dispatcher `maxRequests`/`perHost` for `enqueue`; connect/read/write/call timeouts. | Dispatcher queue is not synonymous with a pool lease queue. |

### 7.1. JDK HttpClient: controlling concurrency at the gateway

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .build();

HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://api.example.com/v1/inventory/SKU-42"))
        .timeout(Duration.ofSeconds(6))
        .GET()
        .build();

HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());
~~~

This snippet does not configure a **pool acquire timeout** like Apache. To protect an upstream, a gateway can place a **semaphore or bounded scheduler** in front of the JDK client, keeping the semaphore wait time within the overall deadline. Release the permit across the **entire response lifecycle**, not as soon as headers arrive if the body is still streaming.

### 7.2. OkHttp Dispatcher coordinates Calls, not just socket leases

~~~java
import okhttp3.Dispatcher;
import okhttp3.OkHttpClient;

Dispatcher dispatcher = new Dispatcher();
dispatcher.setMaxRequests(32);
dispatcher.setMaxRequestsPerHost(8);

OkHttpClient client = new OkHttpClient.Builder()
        .dispatcher(dispatcher)
        .build();
~~~

The dispatcher limits and schedules **async calls via `enqueue()`**, which is not directly equivalent to Apache's **connectionRequestTimeout**. With HTTP/2, multiple requests can share one connection; the number of `Call`s and the number of sockets are not equal. Regardless of client, **ResponseBody must be read/closed** on every branch to release resources.

## 8. When is a connection released?

**Receiving status 200 does not mean the connection is free.** The body may still be downloading, waiting for more data, or blocked on a slow consumer.

~~~text
Lease connection
  -> send request
  -> receive response headers
  -> read response body until EOF or cancel/error
  -> release if eligible for reuse
     or close/discard if unsafe
~~~

### 8.1. Closing responses on error paths too

OkHttp example:

~~~java
import java.io.IOException;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;

public String fetchText(OkHttpClient client, Request request)
        throws IOException {
    try (Response response = client.newCall(request).execute()) {
        if (!response.isSuccessful()) {
            throw new IOException("Upstream HTTP " + response.code());
        }
        if (response.body() == null) {
            throw new IOException("Missing response body");
        }
        return response.body().string();
    }
}
~~~

**try-with-resources** closes the response even when the status is 429/503 or `body.string()` throws an exception. **body.string()** is only suitable for small, bounded payloads; for large files, stream with a size cap and clean up temporary files.

### 8.2. WebClient body lifecycle

~~~java
import reactor.core.publisher.Mono;

Mono<ProductDto> product = webClient.get()
        .uri("/v1/products/{id}", "SKU-42")
        .exchangeToMono(response -> {
            if (response.statusCode().value() == 404) {
                return Mono.empty();
            }
            if (!response.statusCode().is2xxSuccessful()) {
                return response.createException().flatMap(Mono::error);
            }
            return response.bodyToMono(ProductDto.class);
        });
~~~

**exchangeToMono** handles responses by status and manages unconsumed body parts once the publisher callback completes. Do not retain `ClientResponse`/`DataBuffer` references outside their valid lifecycle. If a caller cancels a large stream, cancellation must propagate down to the transport; a cancelled connection may need to be closed rather than reused.

### 8.3. Long-running streams hold resources longer

A multi-gigabyte file download, SSE, or NDJSON stream can hold a connection/HTTP stream for minutes. If the pool only has 8 HTTP/1.1 connections and all eight are downloading files, small JSON GETs will wait. Consider capping download concurrency, isolating pools/bulkheads where justified, never calling `collectList()` on entire files, and closing/cancelling streams once callers no longer need them. For interrupted downloads, resume with **Range/ETag** only when supported by the upstream.

### 8.4. Do not confuse high active counts with a connection leak

High `active` counts can stem from a slow upstream, unclosed response bodies, slow downstream consumers, legitimate streaming, or missing cleanup. Measure **active lease age**, bytes received, body completion, cancellation, and response state before diagnosing a leak.

## 9. HTTP/2 multiplexing changes what a lease means

In HTTP/1.1, picturing one connection serving one active exchange at a time is usually helpful for pool sizing. In HTTP/2, multiple streams can share a single TCP/TLS connection:

~~~text
HTTP/1.1:
  Connection A -> Request #1
  Connection B -> Request #2
  Connection C -> Request #3

HTTP/2:
  Connection A
    Stream 1 -> Request #1
    Stream 3 -> Request #2
    Stream 5 -> Request #3
~~~

Concurrent stream counts depend on **SETTINGS_MAX_CONCURRENT_STREAMS**, flow control, client implementation, proxies, and the server. Therefore:

- **`maxConnections=1` does not necessarily restrict HTTP/2 to a single concurrent request**.
- **Active TCP connection count** is not a substitute for **in-flight requests/streams count**.
- When an HTTP/2 connection serves multiple streams, acquire/lease policies may differ from the HTTP/1.1 model.
- A large request/response can exhaust flow-control windows or downstream resources even when socket count is very low.
- When a proxy translates HTTP/2 to HTTP/1.1 on the next hop, the proxy maintains its own pool and limits.

### 9.1. When should you pin HTTP/1.1 in tests?

If your goal is to test **`maxConnections(1)`** and verify one request holds the entire connection while its response remains unfinished, testing over HTTP/1.1 is easier to control. Under HTTP/2, two requests can share a single connection without violating the socket limit.

Conversely, to test HTTP/2, observe the **actual negotiated protocol**, concurrent stream counts, and multiplexing behavior. Do not merely enable HTTP/2 config and assume traffic actually ran over HTTP/2; TLS ALPN, reverse proxies, or the server may trigger a fallback.

### 9.2. Do not infer upstream capacity from socket count

One HTTP/2 connection carrying 100 streams can place heavier load on an upstream than 10 HTTP/1.1 connections carrying one request each. **Rate limiters and bulkheads based on logical operations** remain essential. The pool manages only one layer of resources in the overall integration chain.

## 10. Sizing pools and pending queues by latency, throughput, and SLA

An estimate of average concurrency from **Little's Law** is:

\[
L \approx \lambda W
\]

Where:

- \(L\): average number of concurrent operations in a relatively stable system.
- \(\lambda\): operations per second.
- \(W\): average duration each operation holds the resource in question, in seconds.

### 10.1. Inventory GET sizing example

An instance serves **80 GETs/second**, and HTTP/1.1 exchanges hold a connection for **0.25 seconds** on average:

\[
L \approx 80 \times 0{,}25 = 20
\]

The figure 20 is the estimated average concurrency, **not the exact `maxConnections` configuration**. Why do you need headroom?

1. P95/P99 response latency can be significantly higher than the mean.
2. Requests arrive in bursts rather than uniformly.
3. Some exchanges reuse idle connections while others must perform TCP/TLS setup.
4. Retries and redirects increase the attempts hitting the upstream.
5. Scaling up instance count increases total connections.
6. Streaming and HTTP/2 change the request-to-socket relationship from the simple model.
7. The upstream may enforce a quota lower than the client's connection capability.

Instead of picking 20 and calling it done, load test several configurations such as **16, 24, 32** under realistic assumptions and measure throughput, acquire p99, response p99, errors, and upstream CPU/connection pressure. Do not enlarge the pool if the upstream has already exceeded its serving capacity.

### 10.2. Choosing acquire timeout based on remaining deadline

A lookup with a **1.5-second** SLA might illustrate its budgets as:

| Stage | Reference budget |
| --- | ---: |
| Acquire wait | 250 ms |
| TCP/TLS when needed | 200 ms |
| Response and decoding | 900 ms |
| Safety margin | 150 ms |
| **Total SLA** | **1,500 ms** |

These budgets are a mental model, not necessarily linearly additive timeouts, because certain timeout scopes can overlap. If the caller only has 100 ms left before its deadline, waiting 2 seconds for the pool makes no sense. Bound the wait time to **minimum(acquire cap, remaining deadline)** or cancel the entire pipeline once the overall deadline expires.

### 10.3. Do not enlarge queues to "fix" latency

~~~text
Suppose the upstream can only sustain 80 requests/second,
while the client is receiving 110 requests/second.

Pool A: max=20, pendingMax=20, acquireTimeout=200ms
  -> Fails fast on part of the excess load.

Pool B: max=20, pendingMax=2000, acquireTimeout=30s
  -> Accumulates callers, high p99, RAM rises,
     work is sent after it has lost value.
~~~

Pool B does not make the upstream process faster. For systems where every piece of work must eventually be processed, place long-duration waiting into a **durable job queue with deadlines/idempotency** rather than using an in-memory connection acquisition queue as a business queueing system.

### 10.4. Sizing across multiple upstreams and multiple instances

If each instance is allowed 24 connections to an upstream and there are 12 instances, the theoretical sum reaches **288 connections** (ignoring auxiliary sockets and runtime specifics). If the partner only grants 100 connections across the entire tenant, individual instances cannot choose independently without capacity partitioning.

Options include:

- Partitioning connection/concurrency quotas across instance counts.
- Enforcing rate limiters or bulkheads at a centralized boundary.
- Tuning autoscaling so total load stays within quotas.
- Monitoring partner 429/503s and latency, not just your own pool metrics.
- Separating critical traffic from background traffic when SLAs differ, while keeping aggregate capacity within shared bounds.

## 11. Backpressure, semaphores, and rate limiters do not replace pools

**Connection pools** control connection resources; **bulkheads/semaphores** limit active logical operations; **rate limiters** cap requests per unit of time.

| Mechanism | What does it limit? | Example |
| --- | --- | --- |
| Pool max connections | Connections in use/managed. | 24 sockets to inventory API. |
| Pending acquire queue | Requests waiting for a connection. | At most 48 pending requests. |
| Semaphore/bulkhead | Simultaneous logical operations within a scope. | At most 12 concurrent lookups. |
| Rate limiter | Requests over time / API key / tenant. | At most 100 requests/second. |
| Circuit breaker | New calls when upstream exhibits abnormal error rates. | Open breaker to shed load temporarily. |
| Retry budget | Additional attempts on failure. | At most 2 retries for safe GETs. |

### 11.1. Bounding concurrency in a reactive pipeline

~~~java
import reactor.core.publisher.Flux;

Flux<ProductDto> result = Flux.fromIterable(productIds)
        .flatMap(id -> webClient.get()
                .uri("/v1/products/{id}", id)
                .retrieve()
                .bodyToMono(ProductDto.class),
                8);
~~~

**flatMap(..., 8)** limits eight concurrent inner publishers within this pipeline, not total requests across every component/instance. If multiple services share one pool, apply a shared bulkhead/rate budget when a global cap is needed.

### 11.2. Bounding concurrent calls in a synchronous gateway

JDK `HttpClient` does not expose Apache-style pool leasing configuration. You can place an external **Semaphore**:

~~~java
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public final class LimitedJdkGateway {
    private final HttpClient client;
    private final Semaphore permits = new Semaphore(12);

    public LimitedJdkGateway(HttpClient client) {
        this.client = client;
    }

    public HttpResponse<String> send(HttpRequest request)
            throws Exception {
        if (!permits.tryAcquire(200, TimeUnit.MILLISECONDS)) {
            throw new TimeoutException("Local concurrency limit");
        }
        try {
            return client.send(
                    request, HttpResponse.BodyHandlers.ofString());
        } finally {
            permits.release();
        }
    }
}
~~~

This is an **application concurrency limit**, not a JDK pool acquire timeout. The code uses **ofString** so the entire body is read before returning; if replaced with **ofInputStream** or **ofPublisher**, retain the permit until the stream/body is actually read/closed or cancelled rather than releasing as soon as headers arrive.

### 11.3. When the upstream responds fast, a small pool can still exceed quotas

An HTTP/1.1 connection can process 200 requests per second if each request is very short (depending on conditions), so **`maxConnections=10` does not mean at most 10 requests/second**. If a partner enforces 100 requests/second, use a contract-aligned rate limiter instead of relying on connection counts.

## 12. Retrying on a saturated pool can create a vicious cycle

~~~mermaid
flowchart LR
    A["Pool saturated"] --> B["Acquire timeout"]
    B --> C["Immediate retry"]
    C --> D["More pending requests"]
    D --> E["Longer queue, more timeouts"]
    E --> B
~~~

An acquire timeout does not mean the server received the request. However, unconditional retries can still trigger load storms on both client and downstream. A GET failing with an acquire timeout may be **conditionally** retried after backoff if deadline remains and the system is not overloaded; never default to immediate retries for all callers.

| Event | Actual HTTP status? | Handling direction |
| --- | --- | --- |
| **Pool acquire timeout** | Usually no. | Investigate local saturation; admission control/fail-fast; retry cautiously. |
| **Connect timeout** | Usually no. | Check network/DNS/transport; bounded retries if safe. |
| **HTTP 429 + Retry-After** | Yes. | Shed load, do not retry before permitted time. |
| **HTTP 503** | Yes. | Evaluate backoff, overall deadline, and upstream capacity. |
| **HTTP 504** | Yes. | Gateway timeout; write requests may already have been processed. |
| **Body read timeout** | Status may exist. | Clean up body, do not treat response as complete. |
| **POST lost response** | Outcome uncertain. | Idempotency/reconciliation before resending. |

### 12.1. Retries and overall timeout with Reactor

~~~java
import java.time.Duration;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

Mono<ProductDto> result = webClient.get()
        .uri("/v1/products/{id}", id)
        .retrieve()
        .bodyToMono(ProductDto.class)
        .retryWhen(
                Retry.backoff(2, Duration.ofMillis(200))
                        .maxBackoff(Duration.ofSeconds(2))
                        .jitter(0.5)
                        .filter(error -> isRetryableGetError(error)))
        .timeout(Duration.ofSeconds(5));
~~~

**isRetryableGetError** must be implemented by the application to select only safe exceptions/statuses; never return `true` for all errors. **Retry.backoff(2)** allows up to two retries beyond the initial attempt. **timeout** is placed after **retryWhen** so it bounds the whole publisher including attempts and backoff.

If `timeout` is placed before `retryWhen`, each retry receives a fresh timeout and total elapsed time can exceed the SLA. This example does not yet handle `Retry-After`; if an upstream returns 429/503 with that header, the retry policy must respect the hint and deadline.

### 12.2. Retry-After does not apply to pre-response errors

**Retry-After** is an HTTP response header, usually accompanying 429 or 503. When pool acquisition fails before an HTTP response exists, there is no `Retry-After` from that attempt. The client can apply local backoff/rate budgets, but should not interpret the error as a server wait directive.

For order-creation or payment POSTs, losing a response after sending may mask an already-committed transaction. Do not retry without an upstream-supported idempotency key or status lookup mechanism.

### 12.3. Circuit breakers and bulkheads must classify error sources

If a circuit breaker counts every local pool saturation as an upstream failure, it can trip simply because the **application's own pool** was sized too small rather than the server failing. Tag errors as **local_capacity**, **connect_failure**, **http_5xx**, **http_429**, **body_failure**, and apply tailored policies to govern breakers, alerts, and retries.

## 13. Observability: measure connection wait, not just HTTP response time

To distinguish pool starvation from slow upstreams, observe multiple layers:

| Metric | Meaning | Signs requiring investigation |
| --- | --- | --- |
| **Active/leased connections** | Connections in use per pool implementation. | Continuously hitting capacity. |
| **Idle/available connections** | Connections eligible for reuse. | Near 0 while active rises. |
| **Pending acquire requests** | Requests waiting for a connection. | Climbing before caller timeouts. |
| **Acquire wait p50/p95/p99** | Time spent waiting to acquire a connection. | p99 spiking during peak traffic. |
| **Acquire timeout / queue rejected** | Local capacity errors. | Failed requests without matching upstream statuses. |
| **Connection create/close rate** | Frequency of socket opening/closing. | Rising churn from misconfigured stale/idle policies or missing reuse. |
| **Response body duration** | Time holding connection to read data. | Long streaming or blocked consumer. |
| **HTTP status/latency** | Upstream health. | 429/503 and rising p99 response times. |
| **Retry attempts** | Extra traffic from retries. | Retry storms amplifying pending queues. |

Reactor Netty provides metrics commonly prefixed with **reactor.netty.connection.provider.***, though exact names/tags vary by version and registry. Apache HttpClient 5 exposes connection manager stats such as **leased, available, pending, max**, which can be instrumented as needed. Never assume missing metrics mean there is no issue if instrumentation has not been enabled.

### 13.1. Normal vs. saturated metric patterns

~~~text
Normal:
  active = 10, idle = 14, pending = 0
  acquire p99 = 2 ms
  response p99 = 250 ms

When upstream slows down:
  active = 24, idle = 0, pending = 45
  acquire p99 = 690 ms
  response p99 = 4.2 s
  acquire timeouts rising
~~~

The second pattern indicates the pool is saturated because **responses hold connections longer**. Enlarging the pool can help if the upstream still has capacity, or cause additional 503s if the server is already overloaded. Correlate server metrics, retry counts, body completion, and pending state.

### 13.2. Tracing a logical request stuck waiting on the pool

~~~text
Operation: fetch inventory SKU-42
  application admission:        10 ms
  pool acquire wait:           680 ms
  TCP/TLS connect:               0 ms  (reuse)
  HTTP response:               120 ms
  decode/validation:            12 ms
  total:                       822 ms
~~~

Measuring only time-to-response-headers (120 ms) misses the 680 ms spent in the pool. Observe the full span from **logical call start** through acquisition to completion. Not all libraries emit a span for pool acquisition automatically; sometimes pool metrics and gateway tracing must be combined.

### 13.3. Distinguishing long-running streams from connection leaks

High active counts can stem from:

- Legitimate active downloads or SSE/NDJSON streams.
- Upstreams not sending EOF or sending very slowly.
- Callers failing to read/close bodies on exception paths.
- Blocked downstream callbacks or full queues.
- Cancelled callers whose cancellation fails to propagate to the transport.
- Active HTTP/2 sockets carrying multiple streams.

Measure lease hold duration and **bytes received**; if no body progress occurs past the deadline, check timeouts, cancellation, and cleanup. **Do not label every long-lived active connection a leak.**

### 13.4. Metric tags must not carry sensitive data

Use **upstream name**, **route template**, **method**, **pool name**, and **failure kind**. Never attach raw URLs with product IDs, query tokens, emails, API keys, or `Authorization` values as metric labels. In multi-tenant systems, high cardinality can overload the monitoring infrastructure itself.

## 14. Testing pool exhaustion over real sockets

A test that merely mocks `RestClient`/`WebClient` to return 503 **creates no real connections** and cannot validate leasing, pending queues, timeouts, or stale sockets. Use an HTTP mock server over real sockets with production-like request factories or connectors.

### 14.1. Reactor Netty test with one held connection

Example using JUnit 5 and Reactor Test `StepVerifier`. The server waits for a signal before completing the first request's body; the next request to the same endpoint must wait on the pool:

~~~java
import static org.junit.jupiter.api.Assertions.assertTrue;
import java.time.Duration;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.Disposable;
import reactor.core.publisher.Sinks;
import reactor.netty.DisposableServer;
import reactor.netty.http.HttpProtocol;
import reactor.netty.http.client.HttpClient;
import reactor.netty.http.server.HttpServer;
import reactor.netty.resources.ConnectionProvider;
import reactor.test.StepVerifier;

class ConnectionLeasingTest {
    @Test
    void pendingAcquireTimesOutWhenConnectionBusy() throws Exception {
        CountDownLatch requestArrived = new CountDownLatch(1);
        Sinks.One<String> gate = Sinks.one();

        DisposableServer server = HttpServer.create()
                .host("127.0.0.1")
                .port(0)
                .protocol(HttpProtocol.HTTP11)
                .handle((req, res) -> {
                    requestArrived.countDown();
                    return res.sendString(gate.asMono());
                })
                .bindNow();

        ConnectionProvider pool = ConnectionProvider.builder("test")
                .maxConnections(1)
                .pendingAcquireMaxCount(1)
                .pendingAcquireTimeout(Duration.ofMillis(150))
                .build();

        Disposable first = null;
        try {
            HttpClient transport = HttpClient.create(pool)
                    .protocol(HttpProtocol.HTTP11);
            WebClient client = WebClient.builder()
                    .baseUrl("http://127.0.0.1:" + server.port())
                    .clientConnector(
                            new ReactorClientHttpConnector(transport))
                    .build();

            first = client.get().uri("/slow")
                    .retrieve()
                    .bodyToMono(String.class)
                    .subscribe(v -> {}, e -> {});

            assertTrue(requestArrived.await(2, TimeUnit.SECONDS));

            StepVerifier.create(client.get().uri("/slow")
                            .retrieve()
                            .bodyToMono(String.class))
                    .expectError()
                    .verify(Duration.ofSeconds(3));
        } finally {
            gate.tryEmitValue("done");
            if (first != null) {
                first.dispose();
            }
            pool.dispose();
            server.disposeNow();
        }
    }
}
~~~

**Why is this test meaningful?** The server pins HTTP/1.1 to avoid multiplexing; the latch confirms the first request reached the server; the first body waits on `gate`, keeping the connection active; the pool allows only one connection with a 150 ms pending timeout. The second request must fail when it cannot acquire in time.

This test illustrates the concept. In project test code, **assert the specific exception type/cause for your Reactor Netty version**, measure pending acquisition, and verify how many requests the server actually received. Keep generous verification margins on slow CI machines; avoid using `Thread.sleep` to assume ordering.

### 14.2. Apache HttpClient 5 scenario

Dedicated test with **PoolingHttpClientConnectionManager `maxTotal=1`, `maxPerRoute=1`**, **`connectionRequestTimeout=200 ms`**:

1. HTTP/1.1 server returns a slow response for request A; hold the response entity/stream incomplete.
2. Confirm A reached the server and is holding the connection.
3. Send request B to the same route.
4. B must fail to lease a connection in time; verify an acquire timeout **with no HTTP status**.
5. Close/consume response A, then send request C.
6. Verify C completes and resources are released.
7. Close Apache `CloseableHttpClient` and the server during teardown.

Do not use `MockRestServiceServer` as proof of real `connectionRequestTimeout` behavior, because the mock factory bypasses Apache sockets and pools. Use a real server and the configured **HttpComponentsClientHttpRequestFactory**.

### 14.3. Essential test matrix

| Scenario | What to verify |
| --- | --- |
| Sequential GETs | Connection is reused when eligible. |
| Concurrent GETs under limit | No abnormal pending count. |
| Concurrent GETs exceeding per-route | Pending rises, sockets stay within limit. |
| Pending queue full | New requests fail fast rather than queuing unboundedly. |
| Pending timeout | Local acquire error, no fabricated HTTP status. |
| Fast response headers, slow body | Lease/stream stays held until body completes or is cancelled. |
| Server returns 200 then drops body | Caller receives body read error, not reported as success. |
| Server closes idle socket | Client detects stale socket, does not reuse indefinitely. |
| Response closed properly | Pool gets the opportunity to reuse the connection. |
| Caller cancels while pending | Expired request is not subsequently sent. |
| Caller cancels mid-download | Active lease is not held indefinitely. |
| HTTP/2 multiplexing | Socket count does not equal stream count. |
| 429/503 under multiple requests | Retry budget/backoff does not cause load storms. |
| Application shutdown | Provider/manager closed once no requests remain. |

### 14.4. Avoiding flaky timing tests

Never write **`Thread.sleep(200)`** assuming request A has surely acquired a connection; use **`CountDownLatch`/`Sinks`** or barriers to synchronize. Verification timeouts in tests should be several times longer than acquire timeouts to avoid scheduler noise. Always clean up sockets/providers in `finally`/teardown.

If request B still hits the server when the test expects it to stay pending, check whether A released early, whether the test negotiated HTTP/2, whether the pool/route keys match, and whether the request actually went through the intended connector.

## 15. Operational scenario: fast lookups vs. long exports

Suppose the same upstream exposes:

~~~text
GET /v1/inventory/{sku}
  - Small JSON, 1-second SLA.
  - High traffic.

GET /v1/exports/{jobId}
  - Large file, streams for several minutes.
  - Around 12 concurrent downloads.
~~~

If both share a pool of 16 HTTP/1.1 connections, 12 long downloads can occupy most of the pool, forcing small lookups to wait and miss their SLA.

| Aspect | Inventory lookup | Export download |
| --- | --- | --- |
| Concurrency | Bulkhead aligned with low SLA. | Bound concurrent downloads. |
| Pool | Can separate if isolation is needed. | Dedicated pool/queue for long streams. |
| Acquire timeout | Short per caller budget. | Can be longer while still bounded. |
| Response timeout | Tuned for small JSON. | Tuned for stream progress and overall job. |
| Body | DTO with size cap. | Streaming/file write with quota/checksum. |
| Retry | GET permitted per 429/503, backoff+jitter. | Resume via Range/ETag if contracted. |
| Metrics | Acquire p99, latency, status. | Stream duration, bytes, cancellation. |

**Splitting pools does not automatically increase the upstream's total quota.** If the server only allows 20 connections per tenant, two independent pools opening 20 sockets each can worsen the problem. Maintain an appropriate global concurrency/rate budget.

### 15.1. Procedure for investigating rising lookup p99

1. Check whether **pending count** and **acquire wait p99** rose before or after end-to-end p99.
2. If pending is high, inspect **active/idle**, per-route limits, and pool total.
3. Check **response/body duration**, streaming, and event-loop/thread blocking.
4. Verify every code path reads/closes responses on 4xx/5xx and exceptions.
5. Count retry attempts and look for retry storms following timeouts/503s.
6. Compare request counts in upstream access logs against client-side logical operations.
7. If the upstream is healthy but the pool is small, increase capacity in controlled increments and re-measure.
8. If the upstream is overloaded, reduce concurrency/rate and retries rather than blindly adding sockets.

Avoid changing `maxConnections`, `pendingMaxCount`, `acquireTimeout`, and retry policies all at once and declaring "optimized"; it makes identifying the true cause very difficult.

## 16. Common misconceptions

| Misconception | Why it's wrong | Right approach |
| --- | --- | --- |
| Acquire timeout is the same as connect timeout. | Waiting for the pool differs from opening a TCP connection. | Configure and observe separately. |
| A 20-connection pool means max 20 requests/second. | One connection serves many requests over time. | Use a separate rate limiter. |
| A 20-connection pool means max 20 concurrent HTTP/2 requests. | One connection can multiplex many streams. | Count streams/logical operations. |
| A very large pending queue is always good. | Backlogs inflate latency, RAM, and stale requests. | Bound queues to SLA/capacity. |
| Raising `maxTotal` immediately fixes a full route. | Per-route limit may still hit its ceiling. | Check both `maxTotal` and `perRoute`. |
| Receiving 200 means the connection is released. | The body may still be downloading or unclosed. | Read/close per lifecycle. |
| Pool acquire timeout is an upstream 503. | The client may not have sent any request. | Classify as local saturation. |
| Retrying immediately after acquire timeout relieves congestion. | Adds more pending work to an already overloaded pool. | Admission control and bounded backoff. |
| JDK HttpClient has Apache-style leasing APIs. | Public API and pool implementation differ. | Throttle at gateway if needed. |
| OkHttp Dispatcher is a pending connection queue. | Dispatcher schedules async Calls, unlike a lease queue. | Understand each setting's scope. |
| High active count guarantees a leak. | Long streams or slow upstreams also hold connections. | Measure lease age, bytes, and completion. |
| Mocking 503 proves pool exhaustion. | Mocks do not create real sockets. | Test against real transport. |
| Growing the pool always helps a failing upstream. | Can overload the server further. | Consider capacity on both sides. |

## 17. Production deployment checklist

1. **Know the underlying client**: Apache HttpClient 5, Reactor Netty, JDK HttpClient, or OkHttp; do not misapply leasing APIs.
2. **Define pool scopes**: global, per-route/remote address, proxy, and per application instance.
3. **Set connection limits** based on SLA, latency, upstream quotas, and actual HTTP/1.1 vs. HTTP/2 usage.
4. **Bound the pending queue** to prevent unbounded accumulation.
5. **Configure acquire timeout from remaining deadline** so expired requests are not dispatched late.
6. **Separate acquire, connect, TLS, response/read, and overall timeouts**; record the true cause.
7. **Read/close response bodies** on every branch, especially streaming, 4xx/5xx, and cancellation.
8. **Cap concurrency and request rate outside the pool** per API key/tenant where needed.
9. **Retry conditionally** respecting method/idempotency, body replayability, `Retry-After`, jitter, and max attempts.
10. **Do not unconditionally retry acquire timeouts** when the pool is saturated.
11. **Monitor active, idle, pending, acquire p99, acquire errors, and response body duration**.
12. **Check HTTP/2 multiplexing** before inferring request concurrency from connection counts.
13. **Manage pools by application lifecycle**; never recreate/close per request.
14. **Test over real sockets** for pool exhaustion, timeouts, cancellation, stale sockets, and held response bodies.
15. **Never place tokens, raw URIs, or dynamic IDs** into metric tags/logs; use stable route templates and upstream names.

### Self-check questions

1. A request waits in the pool for 500 ms before starting TCP connect; which timeout bounds the initial 500 ms?
2. A pool has `maxTotal` 100 and `maxPerRoute` 10; why can a host wait when the whole pool has only opened 10 connections?
3. Why does HTTP 200 not prove a connection is ready for reuse?
4. Does `maxConnections=20` cap requests per second? What changes with HTTP/2?
5. If a caller has 100 ms left on its deadline while acquire timeout is 3 seconds, what is mismatched?
6. When pending queues grow due to a slow upstream, do immediate retries reduce latency?
7. Why can properly closing `ResponseBody` help more than raising `maxConnections`?
8. Why does `MockRestServiceServer` fail to prove real `connectionRequestTimeout` behavior?
9. How do you distinguish a local acquire timeout from a server-returned HTTP 503?
10. If you split lookup and export pools, what limit is still needed so total upstream quota is not exceeded?

**Conclusion:** **Connection leasing** is the process of requesting permission to use a connection from the pool; the **pending acquisition queue** holds requests while waiting to be granted one; **connection request/acquire timeout** bounds that wait. A reliable client does not merely increase pool size—it coordinates **connection capacity, queues, deadlines, response body lifecycle, concurrency, rate limiting, retries/idempotency, and real-network testing**. When these layers are clearly observed and bounded, applications can fail fast under overload and maintain predictable latency.

### References

- [Apache HttpClient 5 — RequestConfig](https://hc.apache.org/httpcomponents-client-5.5.x/current/httpclient5/apidocs/org/apache/hc/client5/http/config/RequestConfig.html) — connection request timeout and response timeout.
- [Apache HttpClient 5 — PoolingHttpClientConnectionManager](https://hc.apache.org/httpcomponents-client-5.5.x/current/httpclient5/apidocs/org/apache/hc/client5/http/impl/io/PoolingHttpClientConnectionManager.html) — leasing, releasing, total/per-route capacity.
- [Apache HttpClient 5 — Connection manager builder](https://hc.apache.org/httpcomponents-client-5.5.x/current/httpclient5/apidocs/org/apache/hc/client5/http/impl/io/PoolingHttpClientConnectionManagerBuilder.html) — pool configuration.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — `RestClient`/`RestTemplate` and request factories.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html) — connector and response lifecycle.
- [Reactor Netty — HTTP Client](https://projectreactor.io/docs/netty/release/reference/http-client.html) — connection pool, timeouts, metrics.
- [Reactor Netty — ConnectionProvider](https://docs.spring.io/projectreactor/reactor-netty/docs/current/api/reactor/netty/resources/ConnectionProvider.html) — pending acquire, `maxConnections`, and disposal.
- [Java SE 21 — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html) — JDK HttpClient API.
- [OkHttp — Connections](https://square.github.io/okhttp/features/connections/) — connection reuse and multiplexing.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — status codes and HTTP connection semantics.
