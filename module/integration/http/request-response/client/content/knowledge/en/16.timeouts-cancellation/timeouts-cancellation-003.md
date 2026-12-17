# Comparing Timeout Semantics Across JDK, Apache, OkHttp, and Reactor Netty

An HTTP client can be configured with `timeout = 5 seconds` and still take longer than 5 seconds to return a result. The reason is that **timeout is not a single concept**: there is a timeout for opening a TCP connection, a timeout waiting for a connection from the pool, a timeout waiting to read or write a chunk of data, a TLS handshake timeout, and a **deadline** bounding the total time of the entire operation. Four common libraries in Java applications — **JDK HttpClient**, **Apache HttpClient 5**, **OkHttp**, and **Reactor Netty** — name and enforce these limits in different ways.

This lesson belongs to the **Timeouts and Cancellation** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. The goal is to design reliable HTTP clients for service-integration applications: understanding each timeout accurately, handling task cancellation, retries, response streams, pools, and abnormal network conditions. Examples primarily target Java 11+; APIs in libraries outside the JDK must be verified against your project's actual dependency versions.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **connect**, **pool acquire**, **read/write inactivity**, **response**, **TLS handshake**, and **end-to-end call timeouts**.
2. Look up the corresponding APIs in JDK HttpClient, Apache HttpClient 5, OkHttp, and Reactor Netty without mis-mapping semantics.
3. Explain why a response sent slowly in pieces can exceed the read timeout without being cut off.
4. Understand timeout behavior under connection reuse, redirects, retries, and streamed body reading.
5. Allocate an overall time budget for a business operation instead of multiplying per-attempt timeouts unboundedly.
6. Properly cancel a call, release response bodies, and avoid wrongly concluding the server did not process the request.
7. Design tests simulating DNS, TCP, TLS, pool exhaustion, slow headers, slow bodies, and cancellation.

## 2. Timeline of an HTTP Call: Which Stage Does Each Timeout Cover?

Look at the entire span from when the application requests an API call until a DTO can be returned:

~~~text
Caller starts
      |
      v
  [1] Wait for application admission/semaphore
      |
  [2] Wait for connection/stream in pool
      |
  [3] DNS resolution (if needed)
      |
  [4] TCP connect to server or proxy (if creating new connection)
      |
  [5] Proxy CONNECT / TLS handshake / ALPN (route-dependent)
      |
  [6] Send request headers and request body
      |
  [7] Server processes, wait for response headers / first byte
      |
  [8] Read response body, decode JSON/file/stream
      |
  [9] Map to business result
      |
      v
Caller finishes
~~~

**A single timeout may cover only one box in the timeline.** For example, connect timeout usually has no effect when the pool reuses a TCP connection; read timeout only guards waits between data reads; and HTTP-transport timeouts usually exclude subsequent database calls or DTO conversions.

### Six Essential Terms

| Term | What does it bound? | What does it usually not guarantee? |
| --- | --- | --- |
| **Pool acquire timeout** | Time waiting for a connection or resource slot from the pool | Does not bound server processing once a connection is acquired |
| **Connect timeout** | Phase of establishing a new TCP connection | Not a deadline for the entire request; may exclude DNS/TLS |
| **TLS handshake timeout** | TLS negotiation time when creating a secure connection | Does not bound reading the response body after TLS |
| **Read/response inactivity timeout** | Excessive interval without receiving expected network data | Does not bound total download time while data keeps arriving |
| **Write timeout** | Request body write operation stalled too long | Does not bound how long the server takes to compute a result |
| **Overall deadline / call timeout** | Total duration of the logical operation, per API or orchestrator scope | Does not guarantee the server rolled back side effects when the client stops |

Separate **timeouts** from **HTTP statuses**: HTTP 408/504 are responses sent by a server or gateway, whereas connect/read/call timeouts are client-detected errors. A request receiving HTTP 504 may not have violated any local client timeout at all.

## 3. Quick Cross-Reference Across Four Libraries

| Need | JDK HttpClient (Java 11+) | Apache HttpClient 5 (classic) | OkHttp | Reactor Netty HTTP client |
| --- | --- | --- | --- | --- |
| **TCP Connect** | `HttpClient.Builder.connectTimeout(Duration)` | `ConnectionConfig.Builder.setConnectTimeout(Timeout)` | `OkHttpClient.Builder.connectTimeout(...)` | `ChannelOption.CONNECT_TIMEOUT_MILLIS` |
| **Wait for pool** | No equivalent portable public API on `HttpClient.Builder` | `RequestConfig.Builder.setConnectionRequestTimeout(Timeout)` | No identical public concept to classic pools; dispatcher queue is different | `ConnectionProvider.Builder.pendingAcquireTimeout(Duration)` |
| **Wait for response** | `HttpRequest.Builder.timeout(Duration)` — request timeout, not identical to read inactivity | `RequestConfig.Builder.setResponseTimeout(Timeout)` | `readTimeout(...)` — read wait interval | `HttpClient.responseTimeout(Duration)` — interval between response network reads |
| **Wait to write body** | No dedicated write-timeout setter in this public API | I/O/socket timeout; check transport/implementation | `writeTimeout(...)` | Custom Netty pipeline write timeout handler if needed; no OkHttp-style `writeTimeout` setter on standard HttpClient |
| **TLS handshake** | No dedicated TLS-handshake-timeout setter on standard `HttpClient.Builder` | `TlsConfig.Builder.setHandshakeTimeout(Timeout)` | Combined into connect/call timeout and transport behavior; no same-named handshake setter on Builder | `secure(spec -> spec.handshakeTimeout(Duration))` |
| **Whole-call deadline** | No independent `callTimeout` equivalent to OkHttp; request timeout has JDK-defined scope | No single unified call deadline by default; requires orchestration layer | `OkHttpClient.Builder.callTimeout(...)` | Reactor `Mono.timeout(Duration)` placed outside the full operation chain |
| **Cancellation** | Interrupt on `send`, `CompletableFuture.cancel` on `sendAsync` | Depends on classic/async API, execution, and response lifecycle | `Call.cancel()` | Cancellation of `Mono`/`Flux` subscription |

**Do not treat cells above as 1:1 drop-in equivalents.** In JDK, `request.timeout` does not share OkHttp `readTimeout` semantics; in Apache, `responseTimeout` is not an overall deadline; in Reactor Netty, `responseTimeout` is closer to a **network-read inactivity limit** than "total time to finish response".

## 4. JDK HttpClient: connectTimeout Differs from HttpRequest.timeout

The JDK provides its standard HTTP client via `java.net.http`, configured at two levels:

- **HttpClient.Builder.connectTimeout(Duration):** bounds establishing a **new connection**. If a connection can be reused, the connect step does not occur and this limit does not act as a whole-request timer.
- **HttpRequest.Builder.timeout(Duration):** bounds request execution per the `HttpRequest` contract, raising `HttpTimeoutException` if no response arrives within the allotted duration. Documented minimum scope spans from request start until the response is built; body tracking depends on JDK version/implementation and `BodyHandler`.

### Java 11+ GET Example

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class JdkTimeoutExample {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(3))
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://api.example.com/v1/products/42"))
                .timeout(Duration.ofSeconds(8))
                .GET()
                .build();

        HttpResponse<String> response = client.send(
                request,
                HttpResponse.BodyHandlers.ofString());

        System.out.println(response.statusCode());
        System.out.println(response.body());
    }
}
~~~

The meanings of 3 seconds and 8 seconds **are different**: 3 seconds targets creating a new connection; 8 seconds is the JDK request timeout. Do not interpret it as "each response body read must receive data within 8 seconds". Using `ofString()` is appropriate only if response size is bounded; very large responses should use bounded streaming.

### HTTP Timeout Is an Exception, Not a Status

~~~java
import java.io.IOException;
import java.net.http.HttpConnectTimeoutException;
import java.net.http.HttpTimeoutException;

try {
    client.send(request, HttpResponse.BodyHandlers.discarding());
} catch (HttpConnectTimeoutException e) {
    // Exceeded limit for establishing a new connection.
    throw new IOException("Connect timeout", e);
} catch (HttpTimeoutException e) {
    // Request exceeded time limit per JDK.
    throw new IOException("HTTP request timeout", e);
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    throw new IllegalStateException("Call interrupted", e);
}
~~~

Catch order matters because `HttpConnectTimeoutException` is a subclass of `HttpTimeoutException`. `send()` can also throw `IOException` for DNS, TLS, or connection reset; do not coerce every `IOException` into a timeout.

### sendAsync and Cancellation

~~~java
import java.util.concurrent.CompletableFuture;

CompletableFuture<HttpResponse<String>> future = client.sendAsync(
        request, HttpResponse.BodyHandlers.ofString());

// When the caller no longer needs the result:
boolean cancellationRequested = future.cancel(true);
~~~

Cancelling the future requests stopping the exchange and may close/cancel the connection or HTTP/2 stream depending on the implementation. **Immediate cancellation is not guaranteed**, nor does it prove the server has not processed the request. The `true` flag in `cancel(true)` should not be assumed to interrupt a dedicated worker thread per exchange.

### Dangerous Case: BodyHandlers.ofInputStream()

~~~java
import java.io.InputStream;

HttpResponse<InputStream> streaming = client.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

try (InputStream body = streaming.body()) {
    byte[] firstBytes = body.readNBytes(1_024);
    System.out.println("Read " + firstBytes.length + " bytes");
}
~~~

With `ofInputStream()`, `HttpResponse` may be returned **as soon as headers arrive**, while the body has not finished arriving. Afterward, application code reads the `InputStream` itself. Hence, never rely on `HttpRequest.timeout` as the sole substitute for a **deadline covering the entire stream lifecycle**: you need an appropriate reading, cancellation, byte-limiting, and application-level deadline policy. When closed early, the connection might not be cleanly reusable.

**Version note:** JDK APIs after Java 21 clarified that timeout applies from request start at least until `HttpResponse` is constructed; the built-in JDK implementation may keep the timer active until the `BodySubscriber` completes. Because `ofInputStream()` completes the `BodySubscriber` when handing over the stream, that **does not mean the caller has finished reading the body**. Do not rely on non-portable implementation details for stream deadlines.

## 5. Apache HttpClient 5 Classic: Pool Acquire, Connect, Socket, and Response

Apache HttpClient 5 cleanly splits settings across **RequestConfig** and **ConnectionConfig**:

| Name | Configured on | Meaning |
| --- | --- | --- |
| `connectionRequestTimeout` | `RequestConfig` | Waiting to lease a connection from the manager/pool |
| `connectTimeout` | `ConnectionConfig` | Establishing a new connection; distinct from TLS handshake per implementation |
| `socketTimeout` | `ConnectionConfig` | SO_TIMEOUT / socket I/O wait limit |
| `responseTimeout` | `RequestConfig` | Waiting for response from peer, typically applied to govern network read timeout during an exchange |
| `handshakeTimeout` | `TlsConfig` | Waiting for TLS handshake |

**Distinction:** `RequestConfig.Builder.setConnectTimeout(...)` is deprecated in modern Apache HttpClient 5 releases. Set connect timeout on `ConnectionConfig.Builder.setConnectTimeout(...)` when using the modern API.

### Classic Client and Connection Pool Configuration Example

~~~java
import java.nio.charset.StandardCharsets;

import org.apache.hc.client5.http.classic.methods.HttpGet;
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.http.io.entity.EntityUtils;
import org.apache.hc.core5.util.Timeout;

ConnectionConfig connectionConfig = ConnectionConfig.custom()
        .setConnectTimeout(Timeout.ofSeconds(3))
        .setSocketTimeout(Timeout.ofSeconds(5))
        .build();

PoolingHttpClientConnectionManager pool =
        PoolingHttpClientConnectionManagerBuilder.create()
                .setDefaultConnectionConfig(connectionConfig)
                .setMaxConnTotal(40)
                .setMaxConnPerRoute(20)
                .build();

RequestConfig requestConfig = RequestConfig.custom()
        .setConnectionRequestTimeout(Timeout.ofSeconds(2))
        .setResponseTimeout(Timeout.ofSeconds(5))
        .build();

try (CloseableHttpClient client = HttpClients.custom()
        .setConnectionManager(pool)
        .setDefaultRequestConfig(requestConfig)
        .disableAutomaticRetries()
        .build()) {

    HttpGet request = new HttpGet(
            "https://api.example.com/v1/products/42");

    String result = client.execute(request, response -> {
        if (response.getCode() >= 400) {
            throw new java.io.IOException(
                    "HTTP " + response.getCode());
        }
        return response.getEntity() == null
                ? ""
                : EntityUtils.toString(
                        response.getEntity(), StandardCharsets.UTF_8);
    });
    System.out.println(result);
}
~~~

The timeouts in this example do not automatically sum into one hard cutoff. Suppose a request waits 1.5s for the pool, opens a new connection in 2s, and then a slow response keeps trickling data. Having each individual step stay under its limit **does not prove** total elapsed time stays within 5 seconds.

### Response Timeout Is Not an End-to-End Deadline

Modern Apache HttpClient 5 Javadoc highlights two easily overlooked points:

1. `responseTimeout` is a timeout **waiting for response arrival** and can override socket timeout during message exchange; it is **not an overall deadline**. If automatic request re-execution occurs, total time can exceed `responseTimeout`.
2. This timeout **may not be supported by HTTP transports supporting message multiplexing**. When using async HTTP/2, verify transport behavior instead of blindly copying classic settings.

If an API requires "at most 10 seconds total including retries and body reading", place the total budget at the orchestration/task layer with explicit cancellation; do not rely solely on `setResponseTimeout(Timeout.ofSeconds(10))` to guarantee it.

### TLS Handshake and Pool Are Separate Stages

~~~java
import org.apache.hc.client5.http.config.TlsConfig;
import org.apache.hc.core5.util.Timeout;

TlsConfig tlsConfig = TlsConfig.custom()
        .setHandshakeTimeout(Timeout.ofSeconds(4))
        .build();

PoolingHttpClientConnectionManager poolWithTls =
        PoolingHttpClientConnectionManagerBuilder.create()
                .setDefaultConnectionConfig(connectionConfig)
                .setDefaultTlsConfig(tlsConfig)
                .build();
~~~

This is a **standalone snippet** illustrating pool TLS configuration; in real applications, pick one pool and manage its lifecycle. When a connection is reused, no new DNS/TCP/TLS handshake is needed, yet requests can still wait on **pool acquire timeout** if the pool runs out of capacity.

**Apache async note:** Timeout types and HTTP/2 support are not completely identical to classic. If using the async client or multiplexing, check its exact transport, version, and APIs; never assume classic parameters control async H2 identically.

## 6. OkHttp: Four Timeouts and callTimeout Covering Multiple Phases

OkHttp stands out by clearly separating **connect**, **read**, **write**, and **call timeout** on `OkHttpClient.Builder`.

| API | Scope | Common default |
| --- | --- | --- |
| `connectTimeout` | TCP socket establishment for a route attempt | 10 seconds |
| `readTimeout` | Wait duration reading data from socket | 10 seconds |
| `writeTimeout` | Wait duration on socket write operations | 10 seconds |
| `callTimeout` | **Entire call**: DNS, connect, send body, server processing, read response body, including internal redirects/retries | **0 = no total limit** |

These values are common defaults for OkHttp 4.x/5.x, not a universal HTTP standard. Never infer Apache or JDK behavior from defaults remembered from OkHttp.

### Java Example with Four Timeouts

~~~java
import java.io.IOException;
import java.util.concurrent.TimeUnit;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;
import okhttp3.ResponseBody;

public final class OkHttpTimeoutExample {
    public static void main(String[] args) throws IOException {
        OkHttpClient client = new OkHttpClient.Builder()
                .connectTimeout(3, TimeUnit.SECONDS)
                .readTimeout(5, TimeUnit.SECONDS)
                .writeTimeout(5, TimeUnit.SECONDS)
                .callTimeout(8, TimeUnit.SECONDS)
                .build();

        Request request = new Request.Builder()
                .url("https://api.example.com/v1/products/42")
                .get()
                .build();

        try (Response response =
                     client.newCall(request).execute()) {
            ResponseBody body = response.body();
            String text = body == null ? "" : body.string();
            System.out.println("HTTP " + response.code());
            System.out.println(text);
        }
    }
}
~~~

With an 8-second `callTimeout`, OkHttp enforces a **total limit for one call**, where DNS, route attempts, internal redirects/retries, and reading the body share the same budget. Meanwhile, the 5-second `readTimeout` primarily catches a single read waiting too long for data. Call timeout can interrupt a file download even if the server sends data steadily whenever total transfer time exceeds 8 seconds.

**Caution with the snippet:** `body.string()` buffers the entire response in memory and fits only reasonably sized responses. For large files, use streams/sources, byte caps, and ensure response closure. `OkHttpClient` should be a reused object; never create a new client per request.

### Why readTimeout Does Not Bound Total Download

Suppose OkHttp `readTimeout = 5 seconds` and a server returns 1 KB **every 4 seconds** for 10 minutes:

- The wait between reads is always under 5 seconds.
- Read timeout may **never fire** despite a very long total duration.
- If `callTimeout = 20 seconds`, the call will be cut off by the total budget while reading the body.

This is the textbook contrast between an **inactivity timeout** and an **absolute deadline**.

### Cancelling a Single Call

~~~java
import okhttp3.Call;

Call call = client.newCall(request);

// Can be called from an orchestration thread when the result is no longer needed.
call.cancel();
~~~

`cancel()` attempts to cancel the in-flight call; with `execute()`, failure may surface as `IOException`. With `enqueue()`, the `onFailure` callback receives the corresponding error. An executed/enqueued `Call` **cannot be run again on the same object**; every new attempt needs a fresh `Call`. Cancelling the client call does not mean the server rolls back a transaction.

### Customizing Call Timeout for a Single Call

OkHttp lets you adjust the timeout on an individual `Call`:

~~~java
Call call = client.newCall(request);
call.timeout().timeout(12, TimeUnit.SECONDS);

try (Response response = call.execute()) {
    // Consume body within try-with-resources scope.
    System.out.println(response.code());
}
~~~

A per-call limit is useful when a report-download endpoint differs from a health-check endpoint. Do not confuse `Call.timeout()` (which returns the timeout object) with `OkHttpClient.Builder.callTimeout()` (which sets the default for all new calls).

## 7. Reactor Netty and Spring WebClient: Transport Timeouts Differ from Reactive Timeouts

Reactor Netty uses an event-driven model with `HttpClient` in `reactor.netty.http.client`. Spring WebClient can use Reactor Netty via `ReactorClientHttpConnector`. There are three distinct places to set limits:

1. **ConnectionProvider:** waiting to acquire from the pool.
2. **Reactor Netty HttpClient:** TCP connect, TLS, response read inactivity.
3. **Reactor Core publisher:** `Mono.timeout()` for a logical operation and coordination with retries.

### Transport-Layer Configuration

~~~java
import java.time.Duration;
import io.netty.channel.ChannelOption;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

ConnectionProvider provider = ConnectionProvider.builder("catalog")
        .maxConnections(40)
        .pendingAcquireTimeout(Duration.ofSeconds(2))
        .build();

HttpClient transport = HttpClient.create(provider)
        .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 3_000)
        .responseTimeout(Duration.ofSeconds(5))
        .secure(ssl -> ssl.handshakeTimeout(
                Duration.ofSeconds(4)));

WebClient webClient = WebClient.builder()
        .baseUrl("https://api.example.com")
        .clientConnector(new ReactorClientHttpConnector(transport))
        .build();
~~~

Meaning:

- `pendingAcquireTimeout(2s)` guards waiting for the pool to allocate a connection. It is not a connect timeout.
- `CONNECT_TIMEOUT_MILLIS=3000` guards a new TCP connect.
- `handshakeTimeout(4s)` applies to the TLS handshake.
- `responseTimeout(5s)` applies to the **interval between network-level read operations** while receiving the response; it is not a 5-second total timer from when the caller subscribes.

Reactor Netty Javadoc describes `responseTimeout(Duration)` using the parameter `maxReadOperationInterval`. Under the hood, a `ReadTimeoutHandler` is installed for the response phase and removed once the response is fully received. Consequently, a steadily streaming response can outlive `responseTimeout` without being treated as idle.

### Adding a Deadline at the WebClient Layer

~~~java
import java.time.Duration;
import reactor.core.publisher.Mono;

Mono<String> result = webClient.get()
        .uri("/v1/products/{id}", 42)
        .retrieve()
        .bodyToMono(String.class)
        .timeout(Duration.ofSeconds(8));
~~~

`timeout(Duration)` on a Mono starts upon **subscription** and bounds the time until the Mono emits its next signal. For a standard `bodyToMono(String.class)` (which yields the body only after buffering/decoding completes), this enforces a total limit on the **publisher**, including transport and decoding inside that chain. However, if the application spends another 5 seconds processing the DTO **outside the publisher**, these 8 seconds do not cover that external work.

### Order of timeout and retry Changes Meaning

~~~java
import reactor.util.retry.Retry;

// Bounds total time for retries + backoff + send attempts.
Mono<String> bounded = webClient.get()
        .uri("/v1/products/{id}", 42)
        .retrieve()
        .bodyToMono(String.class)
        .retryWhen(Retry.backoff(2, Duration.ofMillis(200))
                .filter(error -> isTransient(error)))
        .timeout(Duration.ofSeconds(8));
~~~

`isTransient(error)` is an application-defined policy. In the snippet above, the `timeout` operator sits **outside retry**, so the 8-second budget encompasses attempts and backoff within the pipeline. Placing `timeout` **before** `retryWhen` grants each attempt a fresh 8 seconds, stretching total duration considerably.

**Flux case:** `Flux.timeout(Duration)` by default signals a timeout if the gap waiting for the next element is too long. For a stream continuously emitting items, this operator **is not an absolute overall deadline for the entire stream**. If a hard stream deadline is needed, design a separate deadline/cancellation mechanism tailored to the requirement.

### Do Not Block the Event Loop

Never call `block()` inside a filter or operator running on Reactor Netty's event loop. A blocking call can prevent the event loop itself from handling I/O on time, causing spurious timeouts and degrading throughput. If you must integrate a blocking library, use an appropriate scheduler and define thread, cancellation, and backpressure boundaries explicitly.

## 8. Comparison Matrix by Network Scenario

| Scenario | JDK HttpClient | Apache HttpClient 5 classic | OkHttp | Reactor Netty |
| --- | --- | --- | --- | --- |
| TCP fails to connect in allowed time | `connectTimeout`; may throw `HttpConnectTimeoutException` | `ConnectionConfig.connectTimeout` | `connectTimeout` | `CONNECT_TIMEOUT_MILLIS` |
| Pool full, long wait | No equivalent public setter to isolate stage | `connectionRequestTimeout` | Dispatcher/pool per call type; no Apache-style acquire setter | `pendingAcquireTimeout` |
| Server slow sending headers | `HttpRequest.timeout` may time out | `responseTimeout` and socket timeout per exchange | `readTimeout`; `callTimeout` if total exceeded | `responseTimeout` for read wait; `Mono.timeout` for publisher |
| Server drip-feeds small DATA periodically | Does not turn `request.timeout` into read-idle | Read/response inactivity may not trigger | `readTimeout` may not fire; `callTimeout` caps total | `responseTimeout` may not fire; dedicated Mono deadline needed |
| Large upload with stalled socket write | Public API lacks separate `writeTimeout` | Depends on socket/I/O transport | `writeTimeout` | Netty write timeout handler if truly needed |
| TLS handshake too slow | No dedicated handshake setter API | `TlsConfig.handshakeTimeout` | No dedicated Apache-style handshake setter | `secure(...handshakeTimeout(...))` |
| Whole call with retries exceeds SLA | Outer budget needed (request timeout has its own scope) | Orchestration deadline needed | `callTimeout` includes internal bounds | `timeout` placed after/outside `retryWhen` for Mono |

**Several error classes occur before any HTTP response exists.** They cannot be classified via `statusCode()` or `getCode()` because no status was ever received.

## 9. Four Stages Commonly Confused with One Another

### 9.1. Waiting for a Pool Connection Is Not Waiting for TCP Connect

Suppose all 20 connections in an Apache pool are busy serving requests, so the 21st request waits for **a slot**. It can exhaust `connectionRequestTimeout` even though the server and network are completely healthy. Increasing `connectTimeout` will not cure pool capacity starvation.

Likewise, Reactor Netty has `pendingAcquireTimeout`. When this timer expires, inspect **active connections**, **pending connections/streams**, body read duration, and resource closure. Do not conclude DNS failed or the server socket is closed.

### 9.2. Connect Timeout Is Not a General DNS Timeout

Domain resolution may go through multiple DNS lookups; a hostname may have multiple IPv4/IPv6 addresses or proxy routes. `connectTimeout(3s)` typically targets **one TCP connect attempt**, not a commitment that the whole DNS-and-connect chain finishes in 3 seconds.

For an end-to-end SLA, you need a sufficiently comprehensive deadline. When explicit DNS control is required, pick a resolver/option supported by your specific implementation; do not assume every library exposes a `dnsTimeout` setter.

### 9.3. TLS Handshake Can Fail After TCP Connect Succeeds

The TCP socket is connected, yet TLS negotiation may stall waiting on certificates, key exchange, proxy inspection, or validation steps. `SSLHandshakeException` differs from HTTP 503 and **must never be "fixed" by disabling hostname verification**.

### 9.4. HTTP Headers Arriving Does Not Mean the Body Is Done

In JDK `BodyHandlers.ofInputStream()` or OkHttp `execute()`, the caller can receive the response object while the body is still streaming. In WebClient, `ClientResponse` can also be ready before the body is decoded. Measure **body completion time** separately whenever the SLA includes reading the full response.

## 10. Timing Scenario: Why Can Individual 5-Second Timeouts Still Total 18 Seconds?

Suppose a client sets component limits offered by the library:

| Phase | Actual duration |
| --- | ---: |
| Pool wait | 3 seconds |
| DNS/TCP connect | 2 seconds |
| TLS handshake | 3 seconds |
| Send request body | 1 second |
| Server processing to response headers | 4 seconds |
| Read response body | 5 seconds |
| **Total** | **18 seconds** |

No single phase exceeded its limit, yet the caller waited 18 seconds. If the business deadline is **10 seconds**, there must be a **10-second total budget** covering all necessary stages.

In OkHttp, `callTimeout(10s)` comes closest to this intent because it encompasses DNS, connect, sending the request, server processing, reading the body, plus redirects/retries of one call.

In Reactor, place `Mono.timeout(10s)` **outside** the pipeline to be bounded and ensure every critical step lives inside that publisher.

In JDK/Apache classic, an orchestration layer with deadlines and cancellation capability may be required; setting request timeout/response timeout alone does not replicate OkHttp `callTimeout` semantics.

### Absolute Deadlines Across Multiple Services

Suppose an API gateway receives a request with **1.2 seconds** of deadline left. It needs to call Catalog and Inventory. If you give each client a 5-second timeout, the overall workflow can exceed the caller's deadline.

A better approach:

1. Determine the **deadline timepoint** from the upstream request or SLA.
2. Before each call, compute **remaining budget** from a monotonic clock.
3. Do not issue a new request if too little budget remains to finish safely.
4. Give each attempt sensible connect/read limits **not exceeding remaining budget**.
5. On retry, keep backoff inside the same deadline.
6. When the deadline expires, cancel downstream work as supported by the transport and issue **no** additional retries.

**Do not mix system wall-clock time with monotonic clocks** when measuring elapsed intervals: NTP adjustments or host clock changes can skew wait times. In Java, `System.nanoTime()` fits in-process elapsed intervals; when propagating deadlines across distributed systems, establish timestamp conventions and account for clock skew.

## 11. How Do Retries Multiply Timeouts?

Suppose a request has a response timeout of **4 seconds**, at most **2 retries** (3 attempts total), and backoffs between attempts of **0.2 seconds** and **0.5 seconds** respectively.

If every attempt waits the full 4 seconds, the approximate maximum total time under this model is:

\[
T \approx 3 \times 4 + 0.2 + 0.5
   = 12.7 \text{ seconds}
\]

This **still excludes** DNS/TLS/pool/serialization phases if the timeout applies only to responses. With libraries performing implicit retries, real elapsed time can be even longer.

If an overall deadline of **8 seconds** is set, the third attempt may start only if reasonable budget remains. For write requests:

- **GET/HEAD** can typically consider retrying transient errors with backoff/jitter.
- **PUT/DELETE** have HTTP idempotent semantics if the server obeys the contract, though side effects and state data still matter.
- **Payment/order-creation POSTs** must use idempotency keys or business reconciliation before retrying.
- **PATCH** is not safe to retry by default.
- Request body publishers/streams must be **replayable** if a request is to be re-sent.

**A timeout is not proof the server failed to process the request.** For instance, the server may have persisted an order while the network dropped before the response reached the client; retrying without idempotency creates duplicate orders.

## 12. Cancellation Differs from Timeout

**Timeout** is a policy detecting that a time limit was exceeded. **Cancellation** is an operation requesting processing stop because the result is no longer needed (user left the page, workflow failed, overall deadline expired, etc.).

| Library | Typical cancellation method | Things to note |
| --- | --- | --- |
| **JDK HttpClient** | Interrupt on `send()` or `CompletableFuture.cancel(...)` after `sendAsync()` | Does not ensure server stops processing; cancellation may affect transport/connection |
| **Apache HttpClient 5 classic** | `HttpUriRequestBase.cancel()`/`abort()` depending on API and version | Classic cancellation can close the underlying connection; response must still be released |
| **OkHttp** | `Call.cancel()` | A Call object can only be executed/enqueued once; errors arrive via IOException/onFailure |
| **Reactor Netty** | Cancel subscription (`Disposable.dispose()` or operator propagation) | Avoid manual `subscribe()` in filters; cancellation must propagate to the HTTP transport |

**Do not confuse:** A successful `cancel()` call only confirms a client-side cancellation request, **not** a server-side transactional rollback. On HTTP/2, cancelling may send `RST_STREAM`; on HTTP/1.1, it may abort or close the connection. Exact execution depends on timing, transport, and version.

**Specifically for Apache HttpClient 5:** `RequestConfig.setHardCancellationEnabled(...)` affects cancellation behavior in the **async client**; per Javadoc, this option has no effect on the classic client, where cancelling a request can abort the underlying connection. On HTTP/2, cancellation follows stream-reset mechanics rather than HTTP/1.1 socket-closing rules. Never use `client.close()` or close a shared connection manager to cancel a single request.

### WebClient Cancellation Can Be Defeated by Manual Subscribe

~~~java
// Discouraged: running an HTTP request outside the caller lifecycle.
webClient.get()
        .uri("/v1/products/42")
        .retrieve()
        .bodyToMono(String.class)
        .subscribe(body -> System.out.println(body));
~~~

The snippet shows a "fire-and-forget" subscribe without lifecycle ownership. If the upstream workflow is cancelled, this subscription **will not be automatically cancelled**. In reactive services, **return the Mono/Flux to the caller** or attach the subscription to an owner that disposes it at the right time.

~~~java
// Recommended: return the publisher for the calling layer or framework to subscribe.
Mono<String> fetchProduct(WebClient webClient) {
    return webClient.get()
            .uri("/v1/products/42")
            .retrieve()
            .bodyToMono(String.class)
            .timeout(Duration.ofSeconds(8));
}
~~~

## 13. Streaming: Overall Timeout and Idle Timeout Must Be Deliberate

Streaming exposes semantic differences starkly:

### Server-Sent Events (SSE)

An SSE endpoint may stay open for hours, emitting a heartbeat every 15 seconds. Setting a 10-second overall call timeout will constantly sever healthy streams. Instead, use:

- Sensible connect/TLS timeouts to detect unreachable endpoints.
- **Idle timeout** long enough to allow valid heartbeats.
- A separate stream lifetime limit if operations require periodic reconnection.
- Cancellation when the client loses its subscriber.
- Explicit backpressure, buffer limits, and reconnect handling.

### Large File Downloads

Downloading 500 MB can take over 2 minutes while data flows steadily. If business requirements permit, set a shorter read-inactivity timeout paired with an overall deadline wide enough for slower networks; also enforce file size caps, disk quotas, and max lifetime.

### Small JSON for Interactive Requests

For a 20 KB JSON GET backing a user screen, a **short overall deadline** usually makes more sense than letting a drip-feed response linger indefinitely. Combining connect timeout, read inactivity timeout, and overall deadline allows accurate root-cause classification.

### Closing Bodies Is an Obligation Independent of Timeouts

- JDK: close `InputStream` from `BodyHandlers.ofInputStream()` or streams from `ofLines()`.
- Apache classic: use a response handler that consumes the entity; if taking raw responses, close response/body per contract.
- OkHttp: always close `Response` in try-with-resources or close the response body.
- Reactor Netty/WebClient: let decoders consume the body or use proper release APIs; with manually managed `DataBuffer`s, release them even on errors/cancellation.

An **unclosed stream** can hold onto a connection/HTTP/2 stream slot, causing pool pending waits and timeouts for other requests even when the network is fast. Raising `maxConnections` here merely hides the symptom.

## 14. HTTP/2, Proxies, and Multiple Routes Complicate Timeout Semantics

One HTTP/2 connection can carry many concurrent streams. Therefore:

- **One connect timeout** relates to opening the TCP/TLS connection, not multiplied per stream when the connection is reused.
- A slow **stream** does not necessarily own a dedicated socket; connection-level read inactivity and stream-level responses must be handled properly by the implementation.
- Multiplexing transports may not support certain classic API timeouts; Apache explicitly documents this caveat for `responseTimeout`.
- HTTP CONNECT proxies add a negotiation step; DNS may resolve at the client or proxy depending on route.
- Redirects may require opening a different connection and repeating TLS handshakes.
- Multiple IP addresses or route attempts can push total connect time past a single-attempt timeout, especially without an overall deadline.

If the requirement is "every REST call finishes within 8 seconds", setting a 3-second TCP connect timeout and max pool size 20 **is not enough**. You must enforce a deadline covering redirects, retries, body reading, and decoding at the layer owning the whole operation.

## 15. Classifying Errors Accurately to Drive Decisions

| Signal/error | Detection source | HTTP status present? | Handling |
| --- | --- | --- | --- |
| `HttpConnectTimeoutException` | JDK connect timeout | Usually no | Check route/connectivity; may retry GET within budget |
| `HttpTimeoutException` | JDK request timeout | Usually no | Check total elapsed; do not infer server didn't process |
| Apache pool lease timeout | Apache connection manager | No | Inspect active/pending pool and body leaks |
| Apache socket/response timeout | Apache transport | Usually no | Inspect response inactivity and retry policy |
| `SocketTimeoutException` / `InterruptedIOException` | OkHttp or I/O | Usually no | Identify connect/read/write/call phase via telemetry |
| Reactor Netty `PoolAcquireTimeoutException` | Connection pool | No | Inspect pending acquisitions and pool saturation |
| Netty `ReadTimeoutException` | Response/network read inactivity | No | Determine whether response stalled or body went unconsumed |
| Reactor Core `TimeoutException` | `Mono.timeout`/`Flux.timeout` | No | Inspect operator placement and deadline |
| HTTP **408** | Server | Yes, status 408 | Handle per contract/rate/retry budget |
| HTTP **429** | Server/gateway | Yes, status 429 | Check `Retry-After` and rate limiting |
| HTTP **504** | Gateway | Yes, status 504 | Check upstream/proxy timeout; retry cautiously |

In Spring WebClient, HTTP 4xx/5xx usually surface as `WebClientResponseException` when using `retrieve()`, whereas transport failures become `WebClientRequestException` or an underlying cause. Never map every exception to "HTTP 500" when no response was actually received.

**Note:** Exact Apache/Netty exception names vary across versions and wrapper layers. It is better to track the **timeout phase** via instrumentation than to build retry logic solely around `getMessage()` strings.

## 16. Principles for Configuring a Reliable Client

A timeout policy should never be four numbers copy-pasted from an example. Instead:

1. Identify the **caller's SLA**: a 2-second interactive API differs from a 2-minute batch job.
2. Measure **P50/P95/P99** for DNS, connect, TLS, TTFB, body, and pool acquire.
3. Set connect timeout tight enough to catch unreachable endpoints without falsely dropping valid routes.
4. Set pool acquire timeout to avoid unbounded queueing when upstreams degrade.
5. Set read/write inactivity timeouts based on payload sizes and streaming needs.
6. Set an **overall deadline** including retries and backoff; with OkHttp consider `callTimeout`; with Reactor Mono place `timeout` outside the entire target pipeline.
7. Define **cancellation** and response cleanup on every branch.
8. Align **idempotency**, retry budgets, and unknown-outcome handling.
9. Ensure sufficient metrics distinguish timeouts by stage.
10. Verify behavior using a mock server/proxy, not just builder unit tests.

### Illustrative Policy Example for Small JSON GETs

This is a **benchmarking starting point**, not a standard preset for every environment:

| Limit | Example value |
| --- | ---: |
| Admission / queue | 500 ms |
| Pool acquire | 1 second |
| TCP connect | 2 seconds |
| TLS handshake | 3 seconds |
| Response/read idle | 3 seconds |
| **Overall business deadline** | **6 seconds** |

Component limits can **sum to more than the overall deadline**, because they protect individual phases and only trigger if those phases occur. The 6-second overall deadline must cancel work when reached, even if no single phase exceeded its individual limit. With retries, total duration of all attempts and backoff must still stay inside 6 seconds.

## 17. Testing Timeouts and Cancellation with Controlled Network Faults

Do not rely solely on fast-200 endpoints. Mock HTTP servers, test proxies, or controlled environments can simulate various conditions. In every case, assert the **error category and bounded step**, rather than exact millisecond counts, since OS/scheduler jitter exists.

| Scenario | Simulation technique | What to confirm |
| --- | --- | --- |
| Unresponsive DNS | Controlled resolver/test host | Overall deadline remains effective |
| Hung TCP connect | Controlled address/route, avoid random public hosts | Connect timeout triggers |
| TCP refused | Server not listening on test port | Fails fast, distinct from timeout |
| Slow proxy CONNECT | Mock proxy delays tunnel | Separate proxy/TCP/TLS timing |
| Delayed TLS handshake | Mock TLS endpoint or test proxy | Handshake timeout/overall deadline |
| Pool exhausted | Keep multiple responses open | Pending acquire timeout and body release |
| Server holds connection without headers | Delay first byte | Response/read timeout fires |
| Headers arrive, body stalled | Delay DATA after headers | Response body read timeout differs from TTFB |
| Body sends 1 byte every 4 seconds | Throttled/mock server | 5s idle timeout may not fire; overall deadline still needed |
| Very large body | Return bounded test payload | Does not load unboundedly onto heap |
| Multiple redirects | 302/307 chain | Overall deadline covers redirects |
| Call retries repeatedly | Controlled 503/rate limit errors | Total retry budget does not breach SLA |
| Cancel mid-download | Cancel future/Call/subscription | Body/connection cleaned up properly |
| Timeout after server receives POST | Server saves state then drops response | Retries do not duplicate transactions |
| HTTP 408, 429, 504 | Server returns matching status | HTTP responses distinguished from client timeouts |

### Testing Two Distinct "Slow Server" Patterns

**Case A — Slow first byte:** the server waits 7 seconds before sending response headers. A 5-second read/response timeout can fire if the transport is waiting for data. With a 4-second overall deadline, the operation must stop even sooner.

**Case B — Slow drip-feed:** the server sends response headers immediately, then emits a tiny chunk every 4 seconds for 60 seconds. A 5-second read-inactivity timeout may never fire because data arrives steadily; a 10-second overall deadline stops the operation. Both cases are mandatory tests before comparing read timeouts across libraries.

## 18. Observability: What Must Be Measured to Know Which Timeout Fired?

Logging only "request timeout" is insufficient. Capture:

- **Client library + version**: JDK, Apache classic/async, OkHttp, Reactor Netty.
- **Normalized method/route**: omit sensitive query parameters or raw URLs containing tokens.
- **Connection reuse**: new or existing connection, same route or redirect.
- **Time to acquire**, DNS resolution, TCP connect, TLS handshake, request write, TTFB, body read.
- **Overall elapsed time** and remaining deadline at failure.
- **Retry attempt**, backoff, per-attempt error type, redirect count.
- **Pool metrics**: active/idle/pending connections, plus streams under HTTP/2.
- **HTTP status** if the server actually returned one, or network exception category if no response arrived.
- **Cancellation reason**: client disconnected, deadline exceeded, shutdown, caller cancelled.

Measure latency using a **monotonic clock** per process. With JDK and Apache, instrumentation wrappers around each phase can be used where supported. In OkHttp, **EventListener** provides callbacks for DNS, connect, and request/response milestones. In Reactor Netty and Spring, leverage built-in metrics/observability instead of adding dynamic-ID tags that explode cardinality.

When logging, **redact Authorization, Cookie, Proxy-Authorization, Set-Cookie**, and personal body data. Timeouts are not a valid excuse to enable full body logging in production.

## 19. Misconceptions to Avoid

| Misconception | Accurate understanding |
| --- | --- |
| "`connectTimeout=3s` means every request finishes in 3s" | Only guards creating a new connection, not the entire call |
| "`readTimeout=5s` means download takes at most 5s" | Usually a read-wait gap; downloads can drag on while data keeps arriving |
| "Apache `responseTimeout=5s` is a 5s SLA" | Not a deadline; can be exceeded on re-execution or streaming |
| "JDK `request.timeout` is identical to OkHttp `callTimeout`" | The two APIs differ in scope and BodyHandler lifecycle |
| "OkHttp `callTimeout` only measures until response headers arrive" | Covers reading the response body and call retries/redirects |
| "Reactor `responseTimeout` measures the whole Mono" | It is a network-read interval timeout, not covering every stage |
| "`Mono.timeout` is always a deadline for an infinite Flux" | `Flux.timeout` tracks signal gaps; steady streams may never end |
| "Pool timeout means upstream TCP cannot connect" | Pool slots may be exhausted by slow responses/body leaks |
| "Seeing 504 means client socket timeout" | 504 is a gateway status |
| "Timeout proves POST was not saved by server" | Proves nothing; use idempotency or reconciliation |
| "Cancelling a future means the server rolled back" | Cancellation is a client request, not a transactional guarantee |
| "A few more retries won't affect overall timeout" | Every attempt and backoff can sharply expand total duration |
| "Disabling TLS verification avoids timeouts" | Breaks security without fixing protocol or network issues |

## 20. Checklist for Reviewers and Operators

- [ ] Know the HTTP client API in use and its exact version/transport.
- [ ] Separate connect timeout, pool acquire, TLS, read/write, and overall deadline.
- [ ] Do not copy the same timeout name across the four libraries without comparing semantics.
- [ ] Specify what happens when a connection is reused and skips TCP/TLS handshakes.
- [ ] Enforce a total cap for a business operation covering retries, redirects, and body decoding.
- [ ] For long-lived streams, set idle timeout and cancellation policies rather than arbitrary short deadlines.
- [ ] Side-effecting request bodies have idempotency keys or reconciliation plans when responses are lost.
- [ ] Bodies are consumed/closed/released properly on success, error, and cancellation.
- [ ] Retries stay within attempt and time budgets, use backoff/jitter, and honor `Retry-After` when appropriate.
- [ ] Monitoring distinguishes HTTP 408/429/504 from client-side timeout exceptions.
- [ ] Telemetry exposes pool wait, connect, TLS, TTFB, and body read duration.
- [ ] Tests cover slow first byte, drip-feed, connection reset, pool exhaustion, and cancellation.
- [ ] Logs never expose tokens, cookies, secrets, or sensitive bodies during diagnosis.
- [ ] Timeout values are validated against observed P95/P99 metrics and real SLAs.

## 21. Self-Check Questions

1. Does a 3-second connect timeout apply when the client uses an already-available connection from the pool?
2. Why might a response sending one chunk every 4 seconds fail to be interrupted by a 5-second read timeout?
3. Is JDK's `HttpRequest.Builder.timeout` completely identical to `OkHttpClient.Builder.readTimeout`?
4. In Apache HttpClient 5, which stage does `connectionRequestTimeout` guard and which config object holds it?
5. Why do modern Apache versions recommend `ConnectionConfig.setConnectTimeout` instead of setting it in `RequestConfig`?
6. Does OkHttp's `callTimeout` include internal redirects and retries?
7. Does Reactor Netty `responseTimeout(Duration)` measure total body download time or network-read wait intervals?
8. How does placing `Mono.timeout` before versus after `retryWhen` differ?
9. Does `Flux.timeout(Duration)` guarantee the entire stream finishes within that Duration?
10. After calling `CompletableFuture.cancel(true)` or `Call.cancel()`, can you conclude the server has not created the order?
11. How do an HTTP 504 from a gateway and a `SocketTimeoutException` differ?
12. Why can an unclosed response body cause other requests to hit pool acquire timeouts?
13. With a 5-second read timeout, 3-second connect timeout, and three retries, why can total time still exceed 8 seconds?
14. How can timeout semantics be tested without relying on real Internet wait times?

**Suggested Answers:** (1) No, connect timeout only applies to new connections. (2) Each read waits less than 5 seconds, so the idle-read limit is never tripped. (3) No. (4) Waiting for a connection lease from the pool, configured on `RequestConfig`. (5) Because connect timeout on `RequestConfig` is deprecated; transport connections are governed by `ConnectionConfig`. (6) Yes, within the scope of one call. (7) Wait intervals between response network reads. (8) Before retry typically limits each attempt; after retry encompasses the entire pipeline. (9) No, not for a Flux with continuous signals. (10) No. (11) One is an HTTP status; the other is a client-side I/O failure. (12) The body holds onto the connection or stream slot. (13) Component timeouts and backoffs add up without an overall deadline. (14) Use a mock HTTP server/proxy with delays, throttling, pool holding, and stream resets, asserting exceptions and cancellation.

## 22. Official References

- [JDK 21 — HttpClient.Builder](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.Builder.html): `connectTimeout` and shared client settings.
- [JDK 21 — HttpRequest.Builder](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html): per-request timeout.
- [JDK 21 — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html): body lifecycle, especially `ofInputStream()`.
- [Apache HttpClient 5.6 — RequestConfig.Builder](https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5/apidocs/org/apache/hc/client5/http/config/RequestConfig.Builder.html): connection lease timeout, `responseTimeout`, and deadline/multiplexing caveats.
- [Apache HttpClient 5.6 — ConnectionConfig](https://hc.apache.org/httpcomponents-client-5.6.x/connection-management.html): connect/socket timeouts.
- [OkHttp — OkHttpClient.Builder API](https://javadoc.io/doc/com.squareup.okhttp3/okhttp/latest/okhttp3/OkHttpClient.Builder.html): connect/read/write/call timeouts.
- [Reactor Netty — HTTP Client Reference, Timeout Configuration](https://projectreactor.io/docs/netty/release/reference/http-client.html): pool acquire, connect, response, TLS, and proxy timeouts.
- [Reactor Netty — HttpClient.responseTimeout Javadoc](https://projectreactor.io/docs/netty/release/api/reactor/netty/http/client/HttpClient.html): `maxReadOperationInterval`.
- [Project Reactor — Error Handling](https://projectreactor.io/docs/core/release/reference/coreFeatures/error-handling.html): retries, timeouts, and error propagation.

**Takeaway:** Similar names do not guarantee **identical timeout semantics**. JDK has connect and request timeouts; Apache classic separates pool, connection, and response timeouts; OkHttp has `callTimeout` spanning the whole call; Reactor Netty combines transport timeouts with publisher deadlines. A reliable HTTP client must separate **inactivity** from **overall deadline**, cancel and release bodies properly, and avoid blindly retrying requests the server may already have processed.
