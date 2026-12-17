# Distinguishing Response Timeout, Read Timeout, and Whole-Call Deadline

> **Chapter:** Timeouts and Cancellation  
> **Module:** `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` — Designing reliable HTTP clients for service-integration applications, from URIs, headers, methods, and responses to authentication, timeouts, retries, connection management, observability, and abnormal network testing.  
> **Context:** Java HTTP clients using JDK HttpClient, Apache HttpClient 5, OkHttp, or Spring RestClient/WebClient. API signatures and configuration locations may differ by version; illustrative examples must be checked against the libraries pinned in your application.

## 1. The Problem: Setting a 5-Second Read Timeout While a Request Takes 2 Minutes

An application calls an HTTP endpoint to download a report. The author sets `readTimeout = 5s` assuming **the entire request is guaranteed to finish within five seconds**. Yet the server sends a tiny trickle of data every four seconds; every read succeeds before expiring. After two minutes, the application is still receiving the body. In another case, the request waits three seconds for a pool connection, two seconds to connect, four seconds for the response, and then performs multiple body reads: `readTimeout = 5s` alone does not control that total duration.

This is the fundamental difference:

- **Response timeout:** bounds **a response-waiting phase** as defined specifically by the HTTP client/transport, which may cover waiting for a response or read operations during the response phase.
- **Read timeout:** typically bounds **the time blocked in each socket/stream read** or the duration with no readable data. It is not the total time to read the entire body.
- **Whole-call timeout / overall deadline:** bounds **an entire logical call** within the scope defined by the library or application, potentially including DNS, connection, sending the request, receiving the response, reading the body, and redirects/retries.

**Do not treat the three concepts as synonyms.** Naming across JDK, OkHttp, Apache HttpClient 5, Reactor Netty, and Spring request factories is not strictly uniform. Read the semantics of the *exact transport, exact API, and exact version*, then test it.

### 1.1. Three Scenarios Leading to Three Outcomes

| Scenario | What might a standalone response/read timeout do? | What must a whole-call deadline do? |
| --- | --- | --- |
| Server takes 10 seconds to send the first response byte | Times out waiting for response/read if a 3-second threshold applies to this phase | Aborts the whole call once the budget is exceeded |
| Server sends 1 byte every 2 seconds for 5 minutes | A 3-second read-idle timeout **may never trigger** | Stops when the whole-call time expires even though trickle data continues |
| Pool wait 4s, connect 2s, body read 5s | Individual per-phase timeouts may all stay under their thresholds | Prevents accumulating 11 seconds if the total budget is 8 seconds |

### 1.2. Learning Objectives

After this lesson, you will be able to:

1. Draw the timeline of an HTTP call and identify **which timeout applies to which phase**.
2. Distinguish connection request timeout, connect timeout, TLS handshake, write, response/read timeout, call timeout, and business deadline.
3. Understand the specific behavior of JDK HttpClient, OkHttp, Apache HC5, Spring RestClient, and WebClient/Reactor Netty.
4. Carry **remaining time budget** across multiple HTTP calls, retries, backoff, and token refreshes.
5. Recognize that **timeout/cancel does not prove the server did not process the request**, especially for POSTs with side effects.
6. Write fault-injection tests with slow headers, slow bodies, trickle data, pool contention, and connection resets.
7. Design useful metrics/logging without leaking tokens or sensitive payloads.

## 2. Timeline: An HTTP Call Traverses Many Phases

```mermaid
flowchart LR
    A["Prepare request"] --> B["Wait for pool lease"]
    B --> C["DNS / route selection"]
    C --> D["TCP connect"]
    D --> E["TLS / proxy CONNECT"]
    E --> F["Send headers + body"]
    F --> G["Wait for response headers"]
    G --> H["Read / stream response body"]
    H --> I["Close body / release connection"]
```

On this timeline, limits have different scopes:

```text
Time ---------->

|queue|pool lease|DNS|TCP|TLS|write|wait headers|read chunk|read chunk|...|
      [lease timeout]
                 [connect timeout]
                          [handshake policy]
                               [write timeout]
                                      [response/read timeout(s)]
        <------- whole-call timeout (per library, not necessarily pre-call queue) ------->
<---------------------- business/workflow deadline ---------------------->
```

Note: this is a **conceptual model**, not a guarantee that every client implements phases and timeouts identically to these brackets. For instance, DNS might not be governed purely by `connectTimeout`; one transport's response timeout may be implemented as a socket read timeout rather than waiting solely for the first byte.

### 2.1. Total Time Does Not Equal a Single Phase Timeout

If a call spends:

```text
pool lease        1.5 s
DNS               0.2 s
TCP connect       0.6 s
TLS handshake     0.4 s
send body         1.1 s
wait headers      2.0 s
read body         3.7 s
-----------------------
total             9.5 s
```

Per-phase limits of 2–5 seconds **may all be respected**, yet a business SLA of 6 seconds is still violated. An appropriate **whole-call deadline or workflow deadline** is needed.

## 3. Terminology: Defining Scope Precisely

| Concept | Typical start/condition | Usually excludes or does not guarantee |
| --- | --- | --- |
| **Pool lease / connection-request timeout** | Waiting for an idle connection to be allocated from the pool | Does not replace connect/response/whole-call timeouts |
| **DNS resolution timeout** | Waiting for domain name resolution | Not every client exposes a dedicated knob; DNS may depend on the OS |
| **Connect timeout** | Establishing a TCP socket to origin or proxy | Typically does not guarantee bounding DNS, proxy CONNECT, TLS, and full body |
| **TLS handshake timeout** | Establishing TLS after connect / over CONNECT | Scope depends on transport; may use a differently configured timeout |
| **Write timeout** | Request bytes/body sending is slow | Does not determine how fast the server replies |
| **Response timeout** | Waiting for response per transport semantics | Not automatically total time from start to end of body |
| **Read / socket timeout** | Waiting for data in a read operation or period of silence | Trickle data can repeatedly reset the wait timer |
| **Call timeout** | One call managed by the HTTP client | Does not inherently cover app-level queueing before the call or multi-call workflows |
| **Reactive operator timeout** | Period without Reactor signals per operator | Does not inherently cancel server side effects or out-of-scope blocking I/O |
| **Overall/workflow deadline** | Business-granted budget for the whole action | Must be propagated across steps; not auto-generated from a single timeout property |

**The term "response timeout" is especially easy to misunderstand.** In some HTTP clients it is the timeout waiting for a response/response-phase I/O, while in others it is the time without network reads during the response. Do not write a blanket rule equating "response timeout = time to get headers" across all libraries.

### 3.1. Three Independent Dimensions

A well-defined timeout must specify:

1. **Scope:** TCP connect, a single read, one HTTP Call, or a multi-call operation?
2. **Measurement:** when does it start, does it reset on bytes/signals, or count down once?
3. **Consequence:** throw an exception, cancel subscription, close socket, retry, return an error response, or trigger a fallback?

Writing only "timeout = 5s" without specifying all three dimensions produces ambiguous configuration.

## 4. Response Timeout Does Not Necessarily End When Status 200 Arrives

Some assume response timeout means "waiting for the server to return response headers". That may match **one specific measurement** like time to first byte (TTFB), but it is not the universal definition of an API named `responseTimeout`.

Consider a server:

```http
HTTP/1.1 200 OK
Content-Type: application/octet-stream
Transfer-Encoding: chunked

4
AAAA
... wait 2 seconds ...
4
BBBB
... wait 2 seconds ...
4
CCCC
... repeats ...
```

If a transport applies a **3-second response/read idle timeout** during body reading, a trickle every 2 seconds can keep the call alive for a very long time. If the application must finish within 10 seconds, a **whole-call deadline** or an appropriate overall limit mechanism is required.

### 4.1. First Byte, Complete Headers, and Complete Body Are Three Different Events

| Milestone | What is known |
| --- | --- |
| TCP/TLS complete | Network path can exchange HTTP; no response yet |
| First byte received | Upstream started sending data; headers not necessarily complete |
| Status/headers fully received | Status, content type, expected length known; body may still be very long |
| Body fully read and closed | Response fully consumed or stream ended per policy |
| Business operation complete | May be **later than the HTTP response**, e.g., `202 Accepted` |

Depending on APIs like JDK's `BodyHandlers.ofInputStream()`, the caller may receive the response object containing a stream **before the body is completely read**. Thus "the `send` method returned" does not mean the entire response was downloaded or all deadlines were enforced on downstream stream-reading code.

## 5. Read Timeout: Bounding Silence, Not Total Time

### 5.1. Slow Trickle Example

```text
t = 0s   client starts reading response
t = 2s   server sends byte A
t = 4s   server sends byte B
t = 6s   server sends byte C
t = 8s   server sends byte D
t = ...  continues

readTimeout = 3s
```

With an implementation that bounds **each socket read / period of silence**, every new wait is shorter than three seconds. The call can drag on for minutes even though `readTimeout = 3s` is never violated. This is why "just configure socket timeout" fails to stop slow-response trickles.

### 5.2. Do Not Equate Read Timeout with Application Idle Timeout

A socket read timeout sees bytes at the network layer. By contrast, Reactor's `Flux.timeout(Duration)` usually observes **operator `onNext`/`onComplete` signals**. A server can send a few bytes insufficient for the decoder to produce a JSON object/SSE event. In that case:

- The network timeout may be reset by incoming bytes.
- The Reactor timeout may still fire because **no `onNext` item has been emitted**.

The two layers do not share the same unit of progress. Test with chunked bodies smaller than one decoded item to avoid misunderstandings.

### 5.3. Who Owns an Incomplete Stream Read?

When a caller receives an `InputStream` or streaming publisher, determine:

- Who closes the stream/body when the deadline expires?
- If partially read before timeout, is temporary data deleted or kept for resumption?
- Is the connection reused, or closed because the body was not drained?
- Are checksums and `Content-Length` verified?
- Are there quotas on memory, byte count, and total stream time?

Do not handle large responses by unconditionally calling `body.string()` or `bodyToMono(byte[].class)`. A good deadline pairs with size limits and proper cleanup.

## 6. Whole-Call Timeout: Summing Within One HTTP Call

A **call timeout** aims to bound the entire lifecycle of one HTTP call per library policy. For example, **OkHttp `callTimeout`** covers DNS, connect, write, server processing, response reading, and redirects/retries managed by OkHttp within a single `Call` per its API documentation.

Even so:

- Not every HTTP library shares the same `callTimeout` API.
- A call timeout does not automatically bound work **before creating/starting the Call**, such as waiting in an app queue or fetching a token via a separate client.
- Two independent HTTP Calls each with a 5-second call timeout can add up to 10 seconds (excluding backoff).
- Local cancellation does not guarantee stopping an operation already started at the origin.
- With streaming bodies or async calls, verify the timeout and resource lifecycle of the transport in use.

### 6.1. Whole-Call Timeout vs. Workflow Deadline

Order-sync example:

```mermaid
sequenceDiagram
    participant B as Business operation
    participant A as Identity provider
    participant I as Inventory API
    participant O as Orders API
    B->>A: 1) Fetch access token
    A-->>B: Token
    B->>I: 2) GET stock
    I-->>B: 200
    B->>O: 3) POST order
    O-->>B: 202 Accepted
    B->>O: 4) GET operation status
    O-->>B: RUNNING
    B->>O: 5) GET operation status
    O-->>B: SUCCEEDED
```

If each request has a 5-second call timeout, the workflow can take over 20 seconds. If the business SLA is **12 seconds**, you need an operation deadline set **before step 1**, passing remaining time into each step.

### 6.2. Absolute Deadline vs. Relative Timeout

A **duration** such as "3 seconds" placed individually on each attempt can accidentally reset on retry. A **deadline** is the final point in time for the operation: later attempts may only use the **remaining time**.

```text
Operation begins at t0, budget 10s:

attempt #1: 4s  -> failure
backoff:     1s
attempt #2: remaining budget = 5s, not a fresh 10s
backoff:     1s
attempt #3: remaining budget = 4s
...
```

Giving each retry a fresh 10-second timeout allows increased attempt counts to exceed the SLA multiple times over.

## 7. Time Budget Must Include Queueing and Backoff

An HTTP call passes through multiple layers:

```text
inbound request
  -> wait for bulkhead/semaphore
  -> wait for executor/scheduler
  -> fetch/refresh token
  -> wait for connection pool
  -> DNS, connect, TLS
  -> send request, receive response body
  -> retry backoff
  -> call another HTTP endpoint
  -> map business result
```

If you only configure timeouts on the HTTP socket, **waiting for bulkheads, schedulers, and backoff** may sit outside that limit. Establish a **business deadline** before the first step is scheduled, and check remaining budget across stage transitions.

### 7.1. Pattern for Computing a Deadline with a Monotonic Clock

For a local deadline within one JVM, `System.nanoTime()` is suitable for measuring elapsed intervals because it is a relative monotonic clock, immune to system time jumps from NTP or operators.

```java
import java.time.Duration;
import java.util.concurrent.TimeoutException;

public final class TimeBudget {
    private final long startedAtNanos;
    private final long maxElapsedNanos;

    public TimeBudget(Duration total) {
        if (total.isZero() || total.isNegative()) {
            throw new IllegalArgumentException("Positive deadline required");
        }
        this.startedAtNanos = System.nanoTime();
        this.maxElapsedNanos = total.toNanos();
    }

    public Duration remaining() throws TimeoutException {
        long elapsed = System.nanoTime() - startedAtNanos;
        long left = maxElapsedNanos - elapsed;
        if (left <= 0) {
            throw new TimeoutException("Operation deadline exceeded");
        }
        return Duration.ofNanos(left);
    }

    public Duration limitBy(Duration perCallCap)
            throws TimeoutException {
        Duration left = remaining();
        return left.compareTo(perCallCap) <= 0 ? left : perCallCap;
    }
}
```

This is an **illustrative core for relative timeouts**. Production code must consider overflow on huge budgets, unit conversion, safety padding, and how deadlines cross service boundaries. `System.nanoTime()` is only for elapsed time **within the same process**; never serialize raw values to another service because different JVMs have different `nanoTime` origins.

### 7.2. Attaching Remaining Time to a Request

```java
import java.time.Duration;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.concurrent.TimeoutException;

public final class InventoryLookup {
    private final HttpClient http;

    public InventoryLookup(HttpClient http) {
        this.http = http;
    }

    public String fetch(URI uri, TimeBudget budget)
            throws Exception {
        Duration remaining =
                budget.limitBy(Duration.ofSeconds(3));

        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(remaining)
                .GET()
                .build();

        HttpResponse<String> response = http.send(
                request, HttpResponse.BodyHandlers.ofString());
        if (response.statusCode() != 200) {
            throw new IllegalStateException(
                    "Inventory returned HTTP " + response.statusCode());
        }
        return response.body();
    }
}
```

In this example, `TimeBudget` is created **before the workflow**; a single request gets at most 3 seconds or the remaining time if shorter. **Setting `HttpRequest.timeout` alone does not ensure every part of the workflow cuts off on time**: token acquisition, scheduling, result processing, and retries must also check the deadline. Only adopt this in production code after verifying timeout semantics on your target JDK HttpClient version.

### 7.3. Deadlines Across Network Boundaries

If service A calls B and B calls C, you can propagate **remaining relative budget** or a standardized deadline per contract/tracing policy, accounting for inter-machine clock skew and transit latency. Do not transmit `System.nanoTime()` across JVMs. Do not let external clients pass an arbitrary "10-year deadline" header as a resource policy; the server must apply an internal cap.

## 8. Practical Examples with JDK HttpClient

### 8.1. Connect Timeout on Client, Timeout on Request

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://inventory.example.test/v1/items/P-42"))
        .timeout(Duration.ofSeconds(5))
        .header("Accept", "application/json")
        .GET()
        .build();

HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());
```

Distinguish:

- `HttpClient.Builder.connectTimeout` applies during **connection establishment** per JDK semantics.
- `HttpRequest.Builder.timeout` sets a request/response limit per JDK; **do not interpret it as a per-chunk socket read timeout like OkHttp**.
- `BodyHandlers.ofString()` collects the body into a string, carrying different memory costs and completion behavior than `BodyHandlers.ofInputStream()`.
- Request timeout does not mean an entire multi-call business operation is bounded.
- Disabling automatic redirects here avoids leaking credentials to another origin; if redirects are enabled, test same-origin/cross-origin behavior and deadlines.

### 8.2. Classifying Timeout Exceptions

```java
import java.net.http.HttpConnectTimeoutException;
import java.net.http.HttpTimeoutException;
import java.net.http.HttpResponse;
import java.io.IOException;

try {
    HttpResponse<String> r = client.send(
            request, HttpResponse.BodyHandlers.ofString());
    // Handle actual HTTP status.
} catch (HttpConnectTimeoutException ex) {
    // Connection did not succeed within connect timeout threshold.
} catch (HttpTimeoutException ex) {
    // HTTP request timeout, not yet received successfully.
} catch (IOException ex) {
    // DNS/TLS/reset and other I/O errors; do not treat as HTTP 504.
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt(); // Preserve interrupt flag.
    throw ex;
}
```

`HttpConnectTimeoutException` is a subtype of `HttpTimeoutException`, so catch the **more specific type first**. Do not write access tokens or sensitive raw bodies into exceptions/logs. Nor should you claim a single exception class always cleanly separates DNS, TLS, and socket phases across every implementation.

### 8.3. A Warning About Streaming Bodies

```java
HttpResponse<java.io.InputStream> response = client.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

try (java.io.InputStream in = response.body()) {
    // Read with byte/time limits, save to file or process as stream.
    // Do not treat send() returning as proof the body was fully read.
}
```

With a stream-returning body handler, the response object may arrive before the entire stream completes. You need a separate deadline for stream processing, byte limits, and cancellation/closing upon expiration per JDK and caller contracts. Relying solely on a request timeout without testing long stream reads is unsafe.

## 9. OkHttp: readTimeout and callTimeout Differ Markedly

OkHttp is a classic illustration of the difference between **read timeout** and **call timeout**.

```java
import java.io.IOException;
import java.util.concurrent.TimeUnit;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;

OkHttpClient http = new OkHttpClient.Builder()
        .connectTimeout(2, TimeUnit.SECONDS)
        .readTimeout(3, TimeUnit.SECONDS)
        .writeTimeout(3, TimeUnit.SECONDS)
        .callTimeout(7, TimeUnit.SECONDS)
        .followRedirects(false)
        .build();

Request request = new Request.Builder()
        .url("https://inventory.example.test/v1/items/P-42")
        .build();

try (Response response = http.newCall(request).execute()) {
    if (!response.isSuccessful()) {
        throw new IOException("HTTP " + response.code());
    }
    if (response.body() != null) {
        String body = response.body().string(); // Small body example.
        System.out.println(body);
    }
}
```

| OkHttp timeout | Purpose | Case to remember |
| --- | --- | --- |
| `connectTimeout` | Waiting for TCP connect | Does not implicitly cover all DNS/TLS/proxy |
| `readTimeout` | Wait interval on socket read operations; bounds **silence between data** | A steadily trickling server may not trigger it |
| `writeTimeout` | Wait interval on socket write operations | Large body uploads can stall |
| `callTimeout` | Total limit for an OkHttp-managed `Call` | Covers multiple phases and Call redirects/retries; excludes work before Call |

**Important note:** `execute()` may return `Response` once headers arrive, before the full body is read. OkHttp's `callTimeout` covers the Call lifecycle including reading the response body; always close `Response` in `try-with-resources`. For long streaming responses, still test deadlines, cancellation, and actual data caps.

### 9.1. Why readTimeout = 0 Does Not Mean Safe

In many timeout APIs, a value of 0 is interpreted as **unlimited**, not "time out immediately". Do not pass `readTimeout(0, ...)` or `callTimeout(0, ...)` thinking 0 is the strictest setting. Verify documented semantics by version.

### 9.2. Multiple `Call`s in a Workflow

```java
// Conceptual example:
// 1) Token Call has callTimeout 5s.
// 2) GET inventory Call has callTimeout 5s.
// 3) POST order Call has callTimeout 5s.
// 4) Another retry GET has callTimeout 5s.
//
// Workflow can exceed 15-20s without a shared deadline.
```

Setting call timeout on each `newCall` does not automatically govern app-level queueing, retry orchestration, or total business duration.

## 10. Apache HttpClient 5: Response Timeout and Connection Manager

In Apache HttpClient 5 Classic, connection pool and response settings are typically configured via `RequestConfig`, `ConnectionConfig`, and the connection manager; exact APIs evolve across minor releases.

### 10.1. Example Configuring Pool Lease, Connect, and Response Timeouts

```java
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.core5.util.Timeout;

ConnectionConfig connection = ConnectionConfig.custom()
        .setConnectTimeout(Timeout.ofSeconds(2))
        .build();

PoolingHttpClientConnectionManager manager =
        PoolingHttpClientConnectionManagerBuilder.create()
                .setMaxConnTotal(80)
                .setMaxConnPerRoute(20)
                .setDefaultConnectionConfig(connection)
                .build();

RequestConfig requestConfig = RequestConfig.custom()
        .setConnectionRequestTimeout(Timeout.ofSeconds(1))
        .setResponseTimeout(Timeout.ofSeconds(3))
        .build();

CloseableHttpClient apache = HttpClients.custom()
        .setConnectionManager(manager)
        .setDefaultRequestConfig(requestConfig)
        .build();

// apache and manager are managed by a bean/lifecycle owner.
```

In this example:

- `setConnectionRequestTimeout` controls **how long to wait for a connection to be leased from the pool**.
- `setConnectTimeout` in `ConnectionConfig` controls the **connection establishment phase** per Apache HC5 implementation.
- `setResponseTimeout` configures HTTP/socket response waiting in HC5; **do not treat it as a whole-call deadline** covering arbitrary retries or body reads.
- Pool sizes 80/20 are illustrative only. Balance against concurrency, upstream SLAs, and actual resources.

### 10.2. Response Timeout Differs from an Absolute Deadline

Suppose the application issues 60 HTTP requests:

```text
Pool per-route max connections: 20
Pool leased:                    20
Pool pending:                   40
Connection-request timeout:     1s
Response timeout:               3s
```

**Pending** requests may expire on connection-request timeout before sending a single byte over the network. Raising `responseTimeout` will not help them acquire a connection. Conversely, if a response body trickles continuously without pausing past the socket response/read timeout, total duration can still breach SLA. Pool metrics and an overall deadline are both required.

### 10.3. Resource Lifecycle Affects Timeouts

If a response stream is not closed, the connection may fail to be released/reused. Subsequent calls wait for a pool lease and time out, resembling "slow upstream" errors when the root cause is a **client-side resource leak**.

Use a response handler or `try-with-resources` on responses per the Classic API; close `CloseableHttpClient` and the connection manager **under the application owner**, not per request. Avoid storing response entities in global variables and reading them after the response scope has ended.

## 11. Spring RestClient / RestTemplate: Timeouts Are Determined by the Request Factory

`RestClient` and `RestTemplate` are high-level APIs; timeout behavior depends on the underlying `ClientHttpRequestFactory`: `SimpleClientHttpRequestFactory`, `HttpComponentsClientHttpRequestFactory`, `JdkClientHttpRequestFactory`, or another version-appropriate factory.

### 11.1. RestClient Example with Simple Factory

```java
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

SimpleClientHttpRequestFactory factory =
        new SimpleClientHttpRequestFactory();
factory.setConnectTimeout(2000);
factory.setReadTimeout(3000);

RestClient restClient = RestClient.builder()
        .baseUrl("https://inventory.example.test")
        .requestFactory(factory)
        .build();
```

The snippet illustrates **factory-level timeouts** (in Spring releases that provide millisecond setters). `SimpleClientHttpRequestFactory` is not the optimal pooling/transport choice for every production workload; method support and timeout behavior may differ from an Apache HC5 factory. Do not infer "RestClient has readTimeout" without knowing the factory.

### 11.2. Spring with Apache HC5

```java
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

HttpComponentsClientHttpRequestFactory springFactory =
        new HttpComponentsClientHttpRequestFactory(apache);

RestClient partner = RestClient.builder()
        .baseUrl("https://inventory.example.test")
        .requestFactory(springFactory)
        .build();
```

The `apache` variable comes from the Apache HC5 section. With this transport, Apache HC5's lease/connect/response settings govern actual timing; `RestClient.retrieve().toEntity(...)` does not automatically add a workflow deadline. Manage factory, client, and connection manager lifecycles as appropriate Spring beans.

### 11.3. Migrating from RestTemplate to RestClient Does Not Auto-Fix Timeouts

When migrating:

1. Document the **old factory/transport**, not just numeric connect/read timeouts.
2. Preserve proxy, TLS, pool, DNS/route policies, and redirect settings appropriately.
3. Verify 401/403/429/503 mappings and error bodies.
4. Use identical fault-injection fixtures before and after to compare latency and exception types.
5. If the app needs a business deadline, enforce it at the operation/orchestration layer rather than expecting the fluent API to invent one.

## 12. WebClient and Reactor Netty: responseTimeout Is Not Mono.timeout

`WebClient` is a reactive API. With the **Reactor Netty connector**, `HttpClient.responseTimeout(Duration)` controls waiting during the **response/network read phase** per Reactor Netty semantics. It is not an absolute deadline covering every business step.

### 12.1. Combining Network Timeouts and Pipeline Timeouts

```java
import java.time.Duration;
import io.netty.channel.ChannelOption;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;
import reactor.netty.http.client.HttpClient;

HttpClient netty = HttpClient.create()
        .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 2000)
        .responseTimeout(Duration.ofSeconds(3));

WebClient api = WebClient.builder()
        .baseUrl("https://inventory.example.test")
        .clientConnector(new ReactorClientHttpConnector(netty))
        .build();

Mono<String> call = api.get()
        .uri("/v1/items/{sku}", "P-42")
        .retrieve()
        .bodyToMono(String.class)
        .timeout(Duration.ofSeconds(7));
```

In this example:

- `CONNECT_TIMEOUT_MILLIS` applies to Netty's TCP connect phase.
- Reactor Netty's `responseTimeout` sets a timeout tied to **network reads while receiving the response**; check your exact version/connector for precise start and reset points.
- `Mono.timeout(7s)` applies until the Mono pipeline emits a signal per the Reactor contract; with `bodyToMono(String.class)`, an incomplete body prevents the Mono from emitting `onNext`.
- Subscription normally initiates the WebClient request; constructing the `call` variable has not sent the request yet.
- If the operation includes a token-refresh `Mono` outside `call`, placing a timeout only on `call` **does not cover the refresh**; place the deadline on the overall pipeline.

### 12.2. Difference Between Mono and Flux

```java
Mono<String> body = api.get()
        .uri("/v1/full-report")
        .retrieve()
        .bodyToMono(String.class)
        .timeout(Duration.ofSeconds(10));

Flux<EventDto> stream = api.get()
        .uri("/v1/events")
        .retrieve()
        .bodyToFlux(EventDto.class)
        .timeout(Duration.ofSeconds(10));
```

For a `Mono` receiving an aggregated body, the timeout spans waiting for the signal/completion per the operator. For `Flux`, the standard `timeout(Duration)` overload measures **the interval without signals between elements**, not **total stream lifetime**. An SSE stream emitting an event every 9 seconds can stay alive for hours despite `timeout(10s)`.

To stop a stream after one hour **regardless of incoming data**, design an overall deadline/cancellation source (such as `take(Duration)` with appropriate semantics, or timer composition) and manage cleanup. Do not blindly use `timeout` as a total lifetime limit.

### 12.3. Byte-Layer Read Timeout vs. Item-Layer Timeout

A server might send:

```text
t=1s: '{"id":"'
t=2s: 'A42","'
t=3s: 'state":"'
t=4s: 'DONE"}\n'
```

The network connector sees steady bytes, yet `bodyToFlux(EventDto.class)` cannot emit a complete event until `t=4s`. Operator timeouts depend on **decoded signals**, which do not measure the same unit of progress as socket read timeouts. Test both **slow chunks** and **slow decoded events**.

### 12.4. Do Not Call block() on the Event Loop

```java
// Anti-pattern inside a WebFlux event-loop callback:
String body = call.block(); // May block or be rejected by Reactor.
```

`Mono.block()` creates a subscription and waits. It does not make `WebClient` safe on an event loop. In WebFlux controllers, **return the Mono** for the framework to subscribe; for legacy blocking code, evaluate dedicated schedulers/boundaries instead of blocking event-loop threads.

## 13. Retries and Backoff Must Use Remaining Time

A flawed design:

```java
// Conceptual anti-pattern:
for (int attempt = 1; attempt <= 3; attempt++) {
    // Each attempt gets a fresh 10 seconds, ignoring the 12s operation SLA.
    callWithTimeout(Duration.ofSeconds(10));
    sleepBackoff(Duration.ofSeconds(2));
}
```

With 3 attempts, the operation can take 34 seconds or longer. Better: pass **the same TimeBudget** across attempts and backoff:

```java
TimeBudget budget = new TimeBudget(Duration.ofSeconds(12));

for (int attempt = 1; attempt <= 3; attempt++) {
    Duration remaining = budget.remaining();
    Duration perAttempt = budget.limitBy(Duration.ofSeconds(4));

    // Use perAttempt to configure the cap for this specific attempt.
    // Issue HTTP call via system transport; verify idempotency.

    // If a retryable error occurs:
    Duration backoff = backoffForAttempt(attempt);
    if (backoff.compareTo(budget.remaining()) >= 0) {
        throw new java.util.concurrent.TimeoutException(
                "Insufficient budget for another attempt");
    }
    // Wait backoff using an appropriate cancellation-aware mechanism;
    // avoid Thread.sleep on a Reactor event loop.
}
```

`backoffForAttempt` and the HTTP call body are pseudocode to implement. The point is not to build a complete retry helper, but to show **each attempt must re-check remaining budget** and retry only when contractually allowed.

### 13.1. Retry Amplification

Suppose an application retries three times, the gateway retries twice, and the service mesh retries twice more. A single logical operation can turn into far more network attempts than expected when layers multiply.

```text
application attempts = 3
gateway attempts per app attempt = 2
mesh attempts per gateway attempt = 2
----------------------------------------
possible network attempts = 3 x 2 x 2 = 12
```

Overall deadlines, retry budgets, and observing **attempts per logical operation** help prevent storms when upstreams overload. Do not retry 401/403/422 like 503. For 429 with `Retry-After`, check whether it **fits within the remaining budget**.

### 13.2. 408 and 504 Are Not Client-Side Timeout Exceptions

| Observation | HTTP response received? | Classification |
| --- | --- | --- |
| `408 Request Timeout` | Yes, from server/gateway over HTTP | **HTTP status 408**, not a socket read timeout exception |
| `504 Gateway Timeout` | Yes, from gateway | **HTTP status 504**, not "client callTimeout expired" |
| `429 Too Many Requests` | Yes | Rate limit; inspect `Retry-After` |
| `SocketTimeoutException` | Usually no corresponding complete response | Transport/socket I/O error |
| `HttpTimeoutException` (JDK) | Client-side timeout per JDK API | Do not turn into HTTP 504 when no response arrived |
| `java.util.concurrent.TimeoutException` from Reactor `timeout` | Not an HTTP status itself | Pipeline deadline/idle timeout |

**Do not inject fake HTTP 504 statuses into logs/metrics just because Java threw a timeout exception.** If an internal API chooses to return 504 to its caller as a **boundary mapping**, distinguish it from the actual origin status.

## 14. Cancellation: Stopping Waiting Does Not Mean Cancelling the Remote Operation

At the client, a timeout may **cancel a `Call`**, close a socket, dispose a subscription, or throw an exception. Yet the server may already have:

1. Received the request headers.
2. Read the POST body.
3. Started a transaction.
4. Written data or dispatched commands to downstream systems.
5. Only afterward detected the closed connection.

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant S as Order service
    C->>G: POST /orders + Idempotency-Key
    G->>S: POST /orders
    S->>S: Persist order-8431
    Note over C,G: Call timeout / cancel expires
    C--xG: Close call / stop waiting
    S-->>G: 201 Created (arrives late)
    G--xC: Cannot forward response
    Note over C,S: Client knows outcome is unknown,<br/>not that the order wasn't created
```

### 14.1. Cancelling an HTTP Call vs. Cancelling Business Work

- Cancelling a client subscription: **does not automatically** roll back a transaction on the server.
- Closing a response stream: frees client resources, does not necessarily instruct the server to abort a job.
- Cancelling a future/`Call`: effects on threads, sockets, and transports depend on the library.
- **Business cancellation:** requires a dedicated cancel endpoint or protocol, authorization, idempotency, and state confirmation.

With `202 Accepted`, the server may continue a job for minutes after the HTTP call succeeded. Do not use HTTP call timeout to decide whether a job was cancelled.

### 14.2. A Timed-Out POST Has an Unknown Outcome

Example:

```http
POST /v1/payments HTTP/1.1
Content-Type: application/json
Idempotency-Key: payment-op-2026-001

{"orderId":"O-42","amount":129900}
```

If the caller's deadline expires before a response arrives, **you must not conclude the payment was not processed**. Safe plan:

1. Keep a **stable** operation/idempotency key across all attempts of the same operation.
2. If the provider supports it, query payment/order status via a lookup endpoint.
3. If retrying, honor idempotency retention and server semantics; do not generate a new key.
4. If determinability is absent, represent `OutcomeUnknown` and reconcile later.
5. Do not emit full payloads or secrets into logs.

### 14.3. HTTP Method Idempotency Does Not Guarantee Exception Safety

GET is normally safe in HTTP semantics, and PUT/DELETE are idempotent in **intended effect**, yet callers must still verify contracts and auxiliary side effects. POST typically requires explicit idempotency support. Even when GET is retried, unbounded retries can trigger overload or rate limits.

## 15. Choosing Timeout Values Using a Latency Budget

No single set of numbers like "connect 1s, read 3s, total 5s" fits every service. You must consider:

- Operation SLA and per-step latency allocation.
- Observed p50/p95/p99 for DNS/connect/TLS/response.
- Network distance, proxies/gateways, and LB idle terminations.
- Request/response sizes and minimum supported network speeds.
- Concurrency, pool sizing, and queue waiting.
- Retry/backoff, 429 `Retry-After`, and circuit breaker strategy.
- Priority of failing fast versus accepting late results.

### 15.1. Example 8-Second Budget Breakdown

A GET operation targets 8 seconds, with a planned budget:

| Phase | Example budget | Notes |
| --- | ---: | --- |
| Wait for capacity/bulkhead | 0.5 s | Can fail fast instead of queueing |
| Pool lease | 0.5 s | If pool is saturated, do not wait too long |
| DNS/connect/TLS | 1.0 s | Varies by region/path; not always a single timeout knob |
| Wait for headers + body | 4.5 s | Depends on size and transport |
| Parse/validate result | 0.5 s | CPU/buffers can take time |
| Reserve/cleanup | 1.0 s | Headroom for necessary processing |
| **Total** | **8.0 s** | Illustrative allocation, not a universal recommendation |

**Do not mechanically sum per-phase timeouts and assume the total holds**, because phases can overlap or transport timers start and reset differently. An overall deadline remains the final control.

### 15.2. Avoid Timeouts Smaller Than Normal Network Conditions

If proxy TLS handshake p99 is 1.8 seconds while connect timeout is 500 ms under a mechanism excluding handshake, increasing connect timeout will not cure TLS handshake timeouts. Inspect **phase measurements** rather than tweaking a value arbitrarily named "connect".

### 15.3. Do Not Spend the Entire SLA on Retries

If the SLA is 3 seconds, do not allow 3 seconds per attempt plus 2 seconds of backoff. Allocate attempts from remaining budget, lower attempt counts, or fail fast when time runs out.

## 16. Fault Injection: Testing Slow Headers, Slow Trickle, and Pool Saturation

A reliable timeout test should **observe real requests** against a local HTTP server, rather than merely mocking HTTP client return values. The cases below expose **distinct timeout mechanisms**.

### 16.1. Test Matrix

| Simulated scenario | What server/network does | Timeout/condition to verify |
| --- | --- | --- |
| Slow headers | Accepts request then waits long before sending status/headers | Response/request timeout triggers within budget |
| Slow body | Sends headers immediately, pauses 10s mid-body | Read/response idle timeout per transport |
| Trickle body | Sends one byte every 0.5–2 seconds | Read idle timeout may not trigger; **total deadline must stop it** |
| Very large body | Streams MB/GB or never-ending body | Byte cap, memory/disk limits, and deadline |
| Pool exhausted | Holds all connections; next request waits on lease | Pool lease timeout and bulkhead; do not confuse with origin response timeout |
| DNS failure | Host fails to resolve | Network error classification and budget; avoid external DNS in tests |
| TCP connect failure | Port not listening or test blackhole route | Connect timeout/refused, no fabricated HTTP status |
| TLS handshake stall | TLS server/proxy never finishes handshake | Appropriate per-transport timeout |
| HTTP `408` | Server actually returns 408 | Client receives status, not confused with exception |
| HTTP `504` | Gateway actually returns 504 | Status 504, preserve source attribution |
| `429` + `Retry-After` | Temporary rate limit | Backoff only if enough remaining budget |
| Reset after POST | Server receives body, persists operation, cuts socket | Outcome unknown and no blind retry |
| Cancellation mid-upload | Caller cancels after server receives partial body | Cleanup, resumable/idempotency policy |
| Redirect loop | Repeated 301/302/307/308 | Redirect cap and deadline; prevent credential leaks |

### 16.2. Testing JDK HttpClient with Slow Headers

The example below uses **JDK `com.sun.net.httpserver.HttpServer`** and JUnit Jupiter. The server waits longer than the request timeout before sending a response. Do not call external Internet URLs; use loopback to avoid turning tests into external infrastructure checks.

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;
import org.junit.jupiter.api.Test;

class JdkHttpTimeoutTest {

    @Test
    void slowHeadersExceedRequestTimeout() throws Exception {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);

        server.createContext("/slow-headers", exchange -> {
            try {
                Thread.sleep(2_000); // Test server only.
                byte[] body = "ok".getBytes(
                        java.nio.charset.StandardCharsets.UTF_8);
                exchange.sendResponseHeaders(200, body.length);
                try (var out = exchange.getResponseBody()) {
                    out.write(body);
                }
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            } catch (java.io.IOException ex) {
                // Client may have cancelled/closed connection due to timeout.
            } finally {
                exchange.close();
            }
        });
        server.start();

        try {
            HttpClient client = HttpClient.newHttpClient();
            URI uri = URI.create(
                    "http://127.0.0.1:" + server.getAddress().getPort()
                    + "/slow-headers");
            HttpRequest request = HttpRequest.newBuilder(uri)
                    .timeout(Duration.ofMillis(300))
                    .GET()
                    .build();

            assertThrows(HttpTimeoutException.class,
                    () -> client.send(request,
                            HttpResponse.BodyHandlers.ofString()));
        } finally {
            server.stop(0);
        }
    }
}
```

The test demonstrates **request timeout** when the server delays before headers. It does not prove read timeout for trickle bodies, does not test proxies/TLS, and does not replace load tests. To prevent flaky CI, keep a generous gap between slow delay and timeout, clean up server and client resources, and enforce an appropriate test-runner timeout.

### 16.3. Testing OkHttp: Trickle Does Not Violate Read-Idle but Exceeds callTimeout

Example using OkHttp 4.x `MockWebServer` and JUnit Jupiter, with a response sending bytes periodically. OkHttp 5 may use different test artifacts/packages; check project dependencies.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.io.IOException;
import java.util.concurrent.TimeUnit;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;

class OkHttpDeadlineTest {

    @Test
    void trickleHitsCallTimeoutDespiteContinuedReads()
            throws Exception {
        MockWebServer server = new MockWebServer();
        server.enqueue(new MockResponse()
                .setBody("0123456789ABCDEF")
                .throttleBody(1, 200, TimeUnit.MILLISECONDS));
        server.start();

        OkHttpClient client = new OkHttpClient.Builder()
                .readTimeout(600, TimeUnit.MILLISECONDS)
                .callTimeout(900, TimeUnit.MILLISECONDS)
                .build();

        try {
            Request request = new Request.Builder()
                    .url(server.url("/slow-stream"))
                    .build();
            assertThrows(IOException.class, () -> {
                try (Response response =
                        client.newCall(request).execute()) {
                    if (response.body() != null) {
                        response.body().string(); // Read full body to test deadline.
                    }
                }
            });
            assertEquals(1, server.getRequestCount());
        } finally {
            server.shutdown();
        }
    }
}
```

Meaning: bytes arrive 200 ms apart, shorter than the 600 ms read timeout, yet 16 bytes take longer overall than the 900 ms call timeout; hence only the **whole-Call deadline** prevents slow trickle from dragging on. Timing tests need ample margin since CI/scheduling jitter can affect them; repeat runs in the real environment to verify stability.

### 16.4. Testing WebClient: timeout Operator Against a Slow Server

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Duration;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.test.StepVerifier;

class WebClientPublisherTimeoutTest {
    @Test
    void delayedHeadersTriggerMonoTimeout() throws Exception {
        MockWebServer server = new MockWebServer();
        server.enqueue(new MockResponse()
                .setHeadersDelay(2, TimeUnit.SECONDS)
                .setBody("ok"));
        server.start();
        try {
            WebClient client = WebClient.create(
                    server.url("/").toString());
            var publisher = client.get()
                    .uri("/delayed")
                    .retrieve()
                    .bodyToMono(String.class)
                    .timeout(Duration.ofMillis(300));

            StepVerifier.create(publisher)
                    .expectError(java.util.concurrent.TimeoutException.class)
                    .verify(Duration.ofSeconds(5));
            assertEquals(1, server.getRequestCount());
        } finally {
            server.shutdown();
        }
    }
}
```

`StepVerifier` subscribes to the pipeline. `timeout` produces a Reactor error signal; it does not automatically prove token refresh, forward proxies, TLS, or resource cancellation follow desired semantics. To test `Flux`, emit multiple events spaced shorter/longer than the timeout and verify the difference between **idle timeout and lifetime deadline**.

## 17. Diagnosing Production Timeouts: Do Not Fix the Wrong Layer

A service reports 2% API call timeouts, but the cause is unknown. Before raising every number, classify:

| Observation | Suspect | Verification step |
| --- | --- | --- |
| Long wait before connect even begins | Bulkhead/executor/pool lease | Queue age, pool pending, active workers |
| Connect fails fast | Port/proxy/network route | Connection refused, routing, DNS |
| Connect frequently slow | TCP handshake/route, proxy | Connect latency by destination |
| TLS handshake fails | Certificate, SNI, trust, mTLS | Safe TLS logs and cert chain |
| High TTFB p99 | Server processing/gateway queue | Server traces, request ID, response time |
| Body reads slowly but continuously | Slow streaming/trickle | Bytes/s throughput and call deadline |
| Read timeout after headers | Upstream/proxy stops sending chunks | Chunk arrival timeline |
| Rising 408/504 | Server/gateway returning HTTP status | HTTP status metrics, gateway access logs |
| Client-side TimeoutException rises while server still processes | Client-side deadline/cancellation | Reconcile operation IDs, idempotency |
| Raising timeouts reduces errors but queues/hang rates climb | Masking upstream or pool contention | Concurrency, queues, request rate, and SLA |

### 17.1. Metrics You Should Have

- `http.client.attempts` and **logical operation count** separately, never mixing retry attempts.
- p50/p95/p99 latency for HTTP calls and end-to-end workflows.
- DNS/connect/TLS/TTFB/body-read latencies where instrumentation permits.
- Pool leased/available/pending, queue age, bulkhead rejections.
- `timeout_total` with a bounded reason set: `pool_lease`, `connect`, `response_read`, `call_deadline`, `workflow_deadline`.
- Retry counts, backoff durations, `429/503` responses, and `Retry-After` handling.
- Count of POSTs with unknown outcomes requiring reconciliation.
- Cancelled requests, and unclosed response bodies / unreleased connections if measurable.

Do not attach raw URLs with sensitive query params, access tokens, user IDs, correlation IDs, or payloads to metric labels. Timeout logs must redact `Authorization`, `Cookie`, `Proxy-Authorization`, client secrets, and uncontrolled error bodies.

### 17.2. Not Every High p99 Latency Is a Slow Server

Causal flowchart:

```mermaid
flowchart TD
    A["HTTP client p99 latency increases"] --> B{"Request sent on the wire?"}
    B -- "No" --> C["Admission/worker queue,<br/>pool lease, DNS, connect"]
    B -- "Yes" --> D{"Response headers arrived?"}
    D -- "No" --> E["TLS/proxy/connect wait,<br/>upstream TTFB"]
    D -- "Yes" --> F{"Body complete?"}
    F -- "No" --> G["Slow body, streaming,<br/>read idle/whole-call deadline"]
    F -- "Yes" --> H["Parsing, mapping, workflow,<br/>retry/polling/backoff"]
```

Putting a timeout at the **wrong layer** can shift the symptom into a different exception without fixing load. For example, if the pool is exhausted, increasing response timeout holds each leased connection longer, making pending queues grow worse.

## 18. Scenario Exercises and Guided Solutions

### Exercise 1 — 3-Second Read Timeout While Download Lasts 10 Minutes

The server sends 1 KB every 2 seconds. The HTTP client has a 3-second read timeout. The download never stops.

**Explanation:** With a silence-based socket read timeout, every read receives data under 3 seconds. There is no contradiction; you need a **total download/call deadline**, byte limits, and stream/connection cleanup upon budget exhaustion.

### Exercise 2 — Three Steps Each Have a 5-Second Call Timeout Under an 8-Second SLA

Workflow: fetch token, GET inventory, POST order. Each call has a 5-second timeout, plus 1-second backoff on retry.

**Explanation:** Call timeout applies only per HTTP Call, not to the whole workflow. Start `TimeBudget(8s)` before the first step, check remaining budget before each call and backoff, and pass the minimum of the per-step cap and remaining budget.

### Exercise 3 — Apache Pool Has 20 Connections While 50 Requests Wait Together

`maxConnPerRoute=20`, `connectionRequestTimeout=1s`, `responseTimeout=10s`. Under load spikes, requests 21–50 fail after 1 second.

**Explanation:** They time out **waiting for a lease**, likely without sending any request. Increasing `responseTimeout` will not help; measure leased/available/pending, body leaks, concurrency, and upstream capacity. Add bulkheads, tune the pool, and enforce an overall deadline.

### Exercise 4 — Reactor Flux Emits an Event Every 9 Seconds with a 10-Second Timeout

An SSE stream stays alive for two hours despite `.timeout(Duration.ofSeconds(10))`.

**Explanation:** With the standard `Flux.timeout(Duration)` overload, timeout tracks silence between signals rather than total stream lifetime. To cancel after 60 minutes regardless of events, add a dedicated lifetime deadline/cancellation, and verify cleanup and cursor recovery.

### Exercise 5 — Payment POST Times Out Yet Money Was Deducted

The client calls POST payment with `callTimeout=3s`. Origin records success at second 2, but the response arrives at second 4. The client reports a timeout; the operator immediately retries with a different key.

**Explanation:** The server may already have processed it; retrying with a different key creates a duplicate transaction. Mark the outcome unknown, query payment status by operation ID, keep a stable idempotency key, and retry only when the provider guarantees idempotency.

### Exercise 6 — WebClient responseTimeout Is 5 Seconds While Mono.timeout Is 2 Seconds

The API returns headers at second 3. Reactor Mono receives no value before second 2 and throws `TimeoutException`.

**Explanation:** The 2-second pipeline-level timeout expires before the 5-second transport response timeout ever gets a chance to fire. This does not prove the connector is broken; the two timers have different scopes. Log the right reason and align budgets without confusing this with HTTP 504.

### Exercise 7 — Timeouts Disappear After Raising readTimeout, Yet Throughput Drops

After deployment, the team increases read timeout from 5 to 60 seconds. Timeouts drop, but pool pending and p99 latency surge.

**Explanation:** The client holds connections longer when the origin slows down. Examine upstream capacity, pool saturation, retry amplification, and read-idle vs. total deadlines. Failing fast/circuit breaking and overall limits may be needed instead of widening every timeout.

### Exercise 8 — JDK send Returns InputStream Quickly While Body Processing Hangs

The app uses `BodyHandlers.ofInputStream()`. `send` returns the response almost immediately, yet the stream-reading loop takes several minutes.

**Explanation:** Having the response object does not mean the body has finished reading. Read with a deadline/byte limit, close the stream in `try-with-resources`, and test slow chunks/slow trickles on your target JDK version.

## 19. Production Checklist for Response/Read/Call Timeouts

### Understanding Semantics Correctly

- [ ] Distinguish **pool lease**, **DNS/connect**, **TLS**, **write**, **response**, **read**, **call**, and **workflow** timeouts.
- [ ] Verify the specific transport and version before concluding what `responseTimeout` or `readTimeout` measures.
- [ ] Know that socket read timeouts typically bound **periods of silence**, not total body read time.
- [ ] Know that `Flux.timeout(Duration)` usually controls **gaps between signals**, not total SSE stream lifetime.
- [ ] Do not confuse HTTP 408/504 with client-side timeout exceptions.
- [ ] Do not treat `202 Accepted` or a completed HTTP response as completion of the business job.

### Time Design

- [ ] Maintain an end-to-end business/workflow deadline starting before queueing/token refresh.
- [ ] Each retry/HTTP Call uses **remaining time budget**, never resetting the full SLA.
- [ ] Timeouts connect cleanly to cancellation, cleanup, and clear error classification.
- [ ] Enforce byte/body limits, memory/disk quotas, and stream lifecycles.
- [ ] Use bulkheads, pool lease timeouts, and queue caps to avoid unbounded pre-network waiting.
- [ ] Enforce retry budgets, backoff/jitter, and deadline-aware `Retry-After` policies.
- [ ] Never retry side-effecting POSTs without idempotency/reconciliation; distinguish unknown outcomes.

### Per-Client Configuration

- [ ] **JDK HttpClient:** distinguish `HttpClient.connectTimeout` and `HttpRequest.timeout`; test streaming body handlers.
- [ ] **OkHttp:** configure `connectTimeout`, `readTimeout`, `writeTimeout`, `callTimeout`, and close `Response` properly.
- [ ] **Apache HC5:** separate `connectionRequestTimeout`, connect config, response timeout, and pool ownership.
- [ ] **Spring RestClient/RestTemplate:** identify the actual `ClientHttpRequestFactory` and its underlying transport timeout behavior.
- [ ] **WebClient/Reactor Netty:** distinguish connector `responseTimeout` from Reactor `Mono/Flux.timeout`; keep pipelines non-blocking.
- [ ] For all clients: test TLS, proxy/CONNECT, DNS, and redirects along production network paths.

### Testing and Operations

- [ ] Have tests for slow headers, slow body, trickle body, very large responses, socket resets, and pool saturation.
- [ ] Keep tests independent of the public Internet and overly tight timings that cause flaky CI.
- [ ] Track HTTP attempts separately from logical operations, plus latency, pool pending/leased, and timeout reasons.
- [ ] Capture metrics/debug info without leaking Authorization, Cookie, PII, or raw error bodies.
- [ ] Verify cleanup on cancel/timeout: never leave response streams/connections/workers held indefinitely.
- [ ] Provide a reconciliation path when timeouts happen after a POST is sent.
- [ ] Maintain a playbook distinguishing **request not sent**, **sent without headers yet**, **reading body**, **parsing**, and **waiting on workflow**.

**Conclusion:** `response timeout`, `read timeout`, and `whole-call timeout` share only the broad goal of avoiding infinite waits; **their measurement scopes and trigger conditions differ greatly**. Read timeouts usually catch silence between reads, response timeouts depend on the transport and are not universal total deadlines, and call timeouts only cover a single library-managed Call. For a truly reliable HTTP client, you need an **overall deadline for the business operation**, remaining budget per attempt, pool/queue bounds, genuine cancellation, and tests with intentionally slow networks—while remembering that **a client-side timeout does not prove the server did not process the request**.
