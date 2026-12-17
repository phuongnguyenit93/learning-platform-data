# Checking HTTP Client, JDBC, and gRPC Timeouts and Retries by Actual Library

A Java API calls a payment service and receives `java.net.SocketTimeoutException: Read timed out` after roughly three seconds. One engineer proposes "raising connect timeout to 30 seconds"; another suggests adding five retries. Both proposals lack **evidence**: if TCP and TLS already completed, changing *connect timeout* has zero effect on response wait time. If the operation has side effects (such as debiting money) and already committed server-side before the response dropped, blind retries can **cause duplicate writes**, amplify load, and worsen the outage.

Another case: an API logs `Connection is not available, request timed out after 30000ms` from HikariCP. The database is still reachable with `nc`, yet Java threads fail to borrow a connection from the pool. That points to a **pool acquisition timeout**, completely failing to prove TCP/5432 is blocked. In gRPC, `DEADLINE_EXCEEDED` can occur when the overall request budget expires before or after sending the RPC, not necessarily DNS or SYN timeout.

This lesson belongs to the **Java Applications** chapter in the **NETWORK_TROUBLESHOOTING** module. Approach: **pin down symptoms and actual library/version -> separate DNS, IP/routing, TCP, TLS, and HTTP/gRPC/JDBC stages -> inspect exact timeouts/retries and queues -> correlate PCAPs/logs/metrics -> establish root cause instead of changing settings by guesswork**.

> **Illustrative Scope:** All hostnames (`api.lab.test`, `db.lab.test`), addresses (`192.0.2.10`/`198.51.100.20`), service names, and config parameters in this lesson are simulated examples. Code snippets must be checked for compatibility against your **exact JDK, driver, and library versions**—never copy verbatim into production policies. Probes, JVM debugging, packet captures, timeout/retry tweaks, and DB queries generate load and can expose sensitive data; execute only on authorized systems with proper credential masking, retention, and owner approval.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Trace a Java call across **pool/queue -> DNS -> TCP connect -> proxy/TLS -> write -> server processing -> read/stream response** and identify which timer owns each stage.
2. Distinguish **connection acquisition timeout, connect timeout, socket/read timeout, write timeout, response timeout, request/call timeout, RPC deadline, SQL query timeout, and transaction timeout**.
3. Identify the real library in use: `java.net.http.HttpClient`, Apache HttpClient 4/5, OkHttp, Spring `RestTemplate`/`WebClient`/Reactor Netty, JDBC drivers/pools, and gRPC Java; avoid treating one property name as universal.
4. Audit timeout/retry configuration **by version, unit, scope, defaults, and override source**, never confusing seconds with milliseconds or pool lease wait with TCP connect.
5. Explain why adding retries can trigger **retry storms, double writes, pool exhaustion, queue amplification, deadline exhaustion, and cascading failures**.
6. Design an **end-to-end deadline budget** spanning multiple downstreams with backoff and jitter, retrying only operations proven safe/idempotent.
7. Use stack traces, exception cause chains, request IDs, metrics, thread/JFR diagnostics, connection pool telemetry, and PCAPs to distinguish **network failure, slow server, client pool exhaustion, and TLS policy errors**.
8. Diagnose specifics of **JDBC/HikariCP/PostgreSQL/MySQL** and **gRPC `DEADLINE_EXCEEDED`/`UNAVAILABLE`/`waitForReady`/retry policies**.
9. Write reports stating observations, evidence, limitations, controlled changes, and post-change verification across both business outcomes and system load.

## 2. What Stages Does a Java Request Actually Traverse?

### 2.1. Logical Pipeline

```text
Inbound HTTP request into Java service
         |
         v
Application call + concurrency controls
         |
         v
Get an existing pool connection OR wait for pool lease
         |
         +-- if new connection: DNS lookup -> choose IPv4/IPv6 address
         |                    -> routing -> TCP SYN/SYN-ACK/ACK
         |                    -> proxy CONNECT? -> TLS/mTLS handshake?
         |
         v
Write HTTP request / SQL query / gRPC frames
         |
         v
Load balancer / reverse proxy / network / DB or RPC server
         |
         v
Wait for first response byte / headers / stream frames
         |
         v
Read response body, complete RPC or consume JDBC result
         |
         v
Return connection to pool / release resources
```

This is a *conceptual model*, not a rigid sequential flow. HTTP/2/gRPC **multiplex multiple streams over one TCP connection**, HTTP/1.1 uses keep-alive, DNS uses caches, pools reuse sockets, TLS uses session resumption, and proxies open separate backend connections. Consequently:

- Requests **reusing an existing socket** may trigger zero DNS/TCP/TLS handshakes.
- A request spending 2s in a pool queue and 100 ms on the network appears "2.1 seconds slow" even when ping/traceroute/tcpdump look clean.
- A long-lived gRPC stream can exchange messages for minutes; whole-RPC timeouts differ from idle timeouts or keepalives.
- JDBC pool borrow waits can time out before the driver is even invoked, emitting zero new TCP SYNs toward the database.

### 2.2. Evidence Attribution Matrix

| Stage | Observed Symptom | Differentiating Signal |
|---|---|---|
| Thread/executor queue | Request has not started network I/O; thread waiting | Executor queue depth, stack traces, trace spans |
| Connection pool acquisition | Fails to borrow a pooled connection | Pool active/idle/pending, borrow timer |
| DNS | `UnknownHostException` or slow lookup | Resolver queries/caches, A/AAAA, lookup duration |
| TCP connect | `ConnectException`, connect timed out/refused | SYN, SYN-ACK/RST, route/firewall/LB |
| Proxy tunnel | `CONNECT` response/timeout or proxy auth | Proxy logs, `CONNECT` status, remote address |
| TLS/mTLS | `SSLHandshakeException`, verify failure | SNI/SAN/trust, handshake logs, cert validity |
| Request write | Stalled on socket backpressure, write timeout | Send buffer, write timer, TCP zero window |
| Wait for response | Read/response timeout | Server arrival/processing, TTFB, upstream delay |
| Response body streaming | Partial response then stall | Body read timestamps, chunk/frame intervals |
| Application/business | HTTP 4xx/5xx, SQL error, gRPC non-OK | Status, SQLSTATE, trace/request ID |
| Overall call | Deadline expired, cancellation | End-to-end span, inherited deadline, attempts |

**You cannot infer the failing stage from a generic dashboard "timeout" label.** At minimum, collect error class/cause, library/version, per-stage timings, and termination point.

## 3. Timeout Dictionary: Same Words, Different Clocks

| Timeout | Clock Typically Starts Near | Typically Covers | Typically Does NOT Cover |
|---|---|---|---|
| **Pool acquire / lease** | When requesting a connection from pool | Waiting for free/new connection in pool | Full query/response duration after borrow |
| **DNS resolution** | When resolver starts name lookup | Query/cache/lookup per stack | Not necessarily bounded by TCP connect timeout |
| **TCP connect** | Opening TCP socket to endpoint | Time to establish a new TCP socket | Reused sockets, pool wait, HTTP server processing |
| **TLS handshake** | Starting TLS negotiation | SSL/TLS handshake with peer | HTTP response body; may have separate timer per stack |
| **Socket/read timeout** | Waiting for socket bytes | Single read operation or inter-read gap | Not always total duration of a chunked response |
| **Write timeout** | Writing outbound bytes | One write operation or write phase | Downstream processing after delivery |
| **Response timeout** | Awaiting response per library rules | First byte/headers or read wait window | Not necessarily pool acquire or entire body |
| **Request/call timeout** | Starting an API request/call | Multiple stages by wall-clock/monotonic cap | Exact coverage varies by implementation |
| **gRPC deadline** | Absolute point / remaining budget | Total RPC completion budget, propagatable downstream | Does not guarantee backend aborts immediately on cancel |
| **JDBC query timeout** | Executing SQL statement | Query execution per driver | May not hard-cut every network/transaction phase |
| **Transaction timeout** | Entering transaction boundary | Transaction budget at framework/DB layer | Not identical to individual socket/borrow timeouts |

These definitions are conceptual. **Verify exact semantics against your actual library, driver, and version.** Some read timeouts measure *gaps between reads*, meaning a server trickling 1 byte before timeout keeps a stream alive **indefinitely in wall-clock time** unless an overall call deadline bounds it. Some request timeouts finish only once the body is consumed, while others trigger on headers; verify under controlled testing.

### 3.1. Example of a Misleading Budget

```text
Overall user-facing budget:       2500 ms
Pool acquisition:                  800 ms
DNS:                               120 ms
TCP connect:                       350 ms
TLS handshake:                     300 ms
Server processing:                 900 ms
Response receive:                  200 ms

Nominal sequential sum:           2670 ms > 2500 ms
```

Stages may use caches, overlap, or apply only to fresh connections; this illustration shows that setting **every stage timeout to 2 seconds** never caps total request latency at 2 seconds. Three sequential attempts at 1.5s/attempt plus backoff easily smash a 2.5s SLO. **The outer deadline must govern inner timers**, with each attempt respecting remaining budget.

### 3.2. Timeout = 0 Has No Universal Meaning

In many Java networking APIs, `0` means **infinite** rather than "fail immediately"; in other pools, `0` is rejected or triggers special semantics. Never set `0` assuming "zero wait." Equally critical, never mix units: pgJDBC uses **seconds**, HikariCP uses **milliseconds**, Reactor Netty/OkHttp code takes `Duration` or `TimeUnit`, and gRPC takes `TimeUnit` or deadlines. Unitless YAML/env configs routinely cause production outages.

## 4. Retries Are a Separate Mechanism, Not a Longer Timeout

### 4.1. One Logical Call Can Spawn Multiple Network Attempts

```text
Business operation "create payment"
     |
Attempt #1: call to payment API
     |-- request reaches server and commits payment
     |-- response packet lost -> client sees timeout
     |
Retry #2: call again
     |-- without idempotency key, server may commit again
     |
User sees error or duplicate charge
```

Never assume "client timed out so server never ran it." TCP timeouts, read timeouts, and gRPC `DEADLINE_EXCEEDED` can fire **after the server already executed/committed**. On mutating calls, enforce **idempotency keys or retry-safe business semantics**; if unproven, never auto-retry merely from an exception class.

### 4.2. Seven Required Components of a Retry Policy

1. **Retryable condition:** exact exceptions/HTTP codes/gRPC codes/SQLSTATEs permitted.
2. **Operation safety:** is GET truly read-only? Does POST carry an idempotency key? Did the transaction roll back?
3. **Max attempts:** counts the initial attempt—never confuse `maxRetries=3` with 3 total attempts.
4. **Backoff:** bounded escalating delay preventing tight loops.
5. **Jitter:** randomization preventing synchronized retry waves.
6. **Global deadline:** does sufficient remaining budget exist for backoff + next attempt?
7. **Cancellation and observability:** client disconnect handling, executor shutdown checks, per-attempt traces, retry count/latency metrics.

### 4.3. Retry Amplification

Suppose Service A calls B, B calls C, and **each hop retries three attempts** per logical call. Under systemic errors, C receives up to `3 x 3 = 9` attempts for a single request at A; additional hops multiply exponentially. When C is overloaded, retries drive queues and pools into cascading timeouts. Assign **one layer as retry owner**, bounded with jitter and overload guards; never enable unrestricted retries simultaneously across HTTP client, service mesh, LB, and application code.

### 4.4. Backoff Must Never Exceed Remaining Budget

```text
Total deadline: 2200ms
Attempt #1: 0..800ms -> transient UNAVAILABLE
Backoff: 150ms + jitter
Attempt #2: 950..1800ms -> succeeds OR fails
Remaining budget: ~400ms
Attempt #3: would need 900ms + backoff -> SKIP
```

Simulated timeline: gate retries using **remaining monotonic budget** instead of firing fixed 800ms attempts regardless of elapsed time. Also account for hidden library connect retries, LB retries, and service-mesh retries operating **underneath a single app call**.

## 5. From Symptoms to Evidence: Identify the Actual Library First

A Spring Boot service may inject `RestTemplate` backed by **Apache HttpClient**, or `WebClient` backed by Reactor Netty rather than JDK `HttpClient`; its JDBC datasource may be HikariCP over PostgreSQL or MySQL drivers. Reasoning from framework stereotypes ("Spring defaults to 5s timeout") routinely fails.

### 5.1. Baseline Inventory to Record

| Attribute | Hypothetical Example | Why It Matters |
|---|---|---|
| JDK/runtime | Java 21 LTS, vendor/patch | JVM DNS resolver, TLS, `HttpClient` behavior |
| HTTP stack | `java.net.http.HttpClient` / Apache HC5 / OkHttp | Timeout property names differ completely |
| Spring adapter | `RestTemplate` + `HttpComponentsClientHttpRequestFactory` | Underlying transport defines real semantics |
| JDBC | `HikariCP` + `org.postgresql.Driver` | Pool wait vs. driver connect/socket/query |
| gRPC | `grpc-java` + Netty transport + service config | Deadlines, channel state, retry policy |
| Proxy/mesh | Envoy ingress/egress, corporate proxy, CONNECT | Adds separate hop/TLS negotiation |
| Source & destination | Pod/VM/namespace, resolved IP, source port | Match 5-tuples and endpoints |
| Error | FQCN exception + nested cause + stack | Pinpoint failing stage |
| Latency & attempts | Total elapsed, per-attempt duration, backoff | Identify which timer fired |
| Effective config | Property names, values, units, override source | Avoid mixing defaults/code/env |
| Server outcome | Request ID, DB backend PID, gRPC peer log | Prove receipt and execution status |

### 5.2. Checklist to Verify Versions and Overrides

- Inspect the dependency tree and actual runtime classes **inside the running artifact**; classpaths often carry multiple HTTP/JDBC implementations.
- Record versions of Spring Boot, Spring Framework, HTTP clients/drivers, `grpc-java`, JDBC pools, and JDK. Property names rename or deprecate across minor versions.
- Compare builder code, bean wiring, YAML/env vars, JVM system properties, auto-configuration, and per-request overrides.
- Separate values **committed in repo** from **effective values in the live Pod/process**; hot reloads, profiles, feature flags, and replica env vars can diverge.
- Include proxies, sidecars, DB middleboxes, load balancers, and gRPC client-side LB configs if present.
- Never paste `System.getProperties()` or full environment dumps into tickets: they expose secrets, tokens, proxy credentials, and DB passwords.

## 6. JDK `java.net.http.HttpClient`: Connect vs. Request Timeouts

### 6.1. Java 11+ Example

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class JdkHttpTimeoutDemo {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(1))
                .build();

        HttpRequest request = HttpRequest.newBuilder(
                        URI.create("https://api.example.test/health"))
                .timeout(Duration.ofSeconds(3))
                .GET()
                .build();

        HttpResponse<String> response =
                client.send(request, HttpResponse.BodyHandlers.ofString());
        System.out.println(response.statusCode());
    }
}
```

Use `api.example.test` strictly in authorized labs; this illustrates API behavior, not a live endpoint.

- `HttpClient.Builder.connectTimeout(...)`: bounds establishing a **new TCP connection** per implementation logic. When reusing pooled connections, no new TCP connect occurs; never treat this as a response cap.
- `HttpRequest.Builder.timeout(...)`: **request-level** timeout; expiration typically throws `java.net.http.HttpTimeoutException`. Exact interaction with body streaming, HTTP/2, and internal retries varies by JDK/`BodyHandler` and should be tested.
- `HttpConnectTimeoutException` specifically signals connect-phase timeout, distinct from general `HttpTimeoutException`.
- Synchronous `send(...)` can throw `InterruptedException`; never swallow interrupts or retry blindly. Async `sendAsync(...)` completes a `CompletableFuture` exceptionally—**unwrap `CompletionException`/`ExecutionException`** to see the real cause.
- The client handles proxies, redirects, authentication, and connection reuse per config; never assume a 1:1 request-to-TCP-socket ratio.

### 6.2. Classifying JDK HTTP Failures

| Exception / Signal | Priority Analysis |
|---|---|
| `UnknownHostException` in cause chain | Resolver/cache, DNS A/AAAA, target hostname |
| `ConnectException: Connection refused` | TCP RST, listener, wrong IP/port, active firewall REJECT |
| `HttpConnectTimeoutException` | Connection setup, route/SYN/return path |
| Non-connect `HttpTimeoutException` | Request budget, server/response latency, proxy, pool, TLS, body path |
| `SSLHandshakeException` | TLS SNI, certificate SAN/trust, ALPN, proxy |
| HTTP `429/503/504` response | Reached an HTTP responder; check who returned status and `Retry-After` |
| `InterruptedException`/`CancellationException` | Caller cancellation, shutdown, and interrupt propagation |

**Key takeaway:** when JDK `HttpClient` reuses an existing socket, bumping `connectTimeout` never cures a server stalling after receiving the request. Inspect client spans, socket/HTTP metrics, and server logs.

### 6.3. Measuring Sync and Async Calls

Log **monotonic elapsed duration**, redacted URI host/path, HTTP method, attempt index, exception class/causes, and remote endpoint where visible. For async calls, start timing **when the request enters the pipeline/async executor**, not solely inside `whenComplete` missing upstream wait. Never log bodies, `Authorization` headers, or query tokens.

## 7. Apache HttpClient: Distinguish 4.x from 5.x

### 7.1. "Connection Timeout" Often Means Pool Lease Wait

Apache HttpClient (both 4.x and 5.x) separates at least three timers:

- **Connection request timeout / lease timeout:** waiting to **borrow a connection from the connection manager/pool**. Under pool exhaustion, this fires with zero outbound TCP SYNs.
- **Connect timeout:** establishing a new connection to the remote peer; 5.x moved placement into `ConnectionConfig` on newer releases.
- **Socket/read/response timeout:** waiting on response data per request/connection semantics. HttpClient 4.x uses `socketTimeout`; 5.x uses `responseTimeout` alongside socket-level config. Never treat 4.x and 5.x parameter placements as identical.

### 7.2. Apache HttpClient 4.x: Conceptual Mapping

```java
// Apache HttpClient 4.x - API illustration; confirm dependency/version.
// org.apache.http.client.config.RequestConfig
RequestConfig cfg = RequestConfig.custom()
        .setConnectionRequestTimeout(1000) // milliseconds, pool lease
        .setConnectTimeout(1500)           // milliseconds, new TCP connect
        .setSocketTimeout(3000)            // milliseconds, socket read
        .build();
```

This **does not create a 3-second total wall-clock deadline**. Pool wait + DNS/connect + server/read + retries accumulate, and certain phases fall outside expected timers.

### 7.3. Apache HttpClient 5.x: Common Modern API Style

```java
// Apache HttpClient 5.x classic - 5.2+ API style.
// Confirm exact package/version and deprecations in your build.
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.util.Timeout;

ConnectionConfig connCfg = ConnectionConfig.custom()
        .setConnectTimeout(Timeout.ofSeconds(1))
        .build();

PoolingHttpClientConnectionManager manager =
        PoolingHttpClientConnectionManagerBuilder.create()
                .setDefaultConnectionConfig(connCfg)
                .build();

RequestConfig reqCfg = RequestConfig.custom()
        .setConnectionRequestTimeout(Timeout.ofSeconds(1))
        .setResponseTimeout(Timeout.ofSeconds(3))
        .build();

CloseableHttpClient client = HttpClients.custom()
        .setConnectionManager(manager)
        .setDefaultRequestConfig(reqCfg)
        .build();
```

This is an **illustrative config** requiring `httpclient5`, matching dependencies, and clean shutdown of `client`/manager. Method signatures and deprecations vary across 5.x minor versions; check your build's javadocs. In 5.x, `responseTimeout` does not automatically wrap **pool lease, DNS, full streaming bodies, or retries**. Enforce an outer app-level deadline when SLOs require hard total caps.

### 7.4. Pool Exhaustion Never Looks Like Packet Loss

```text
Pool max connections per route: 20
Concurrent HTTP callers: 100
20 active connections wait on slow backend
80 waiting for connection lease
Pool lease timeout: 1000 ms

Symptoms:
  exceptions "Timeout waiting for connection from pool"
  no TCP SYN for the 80 waiting calls
  backend connections may be healthy but slow
```

Measure pool `leased/available/pending/max`, unclosed response bodies, response times, and concurrency. Never raise `connectTimeout` or widen security groups while callers fail to borrow a handle. Ensure full entity consumption/closure per Apache classic/async contract.

## 8. OkHttp: Connect/Read/Write/Call Timeouts and Built-in Retries

### 8.1. Explicit Configuration Example

```java
// OkHttp 4.x-style Builder API; confirm version before use.
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;
import java.time.Duration;

OkHttpClient client = new OkHttpClient.Builder()
        .connectTimeout(Duration.ofSeconds(1))
        .readTimeout(Duration.ofSeconds(2))
        .writeTimeout(Duration.ofSeconds(2))
        .callTimeout(Duration.ofSeconds(4))
        .retryOnConnectionFailure(false) // Intentionally off here solely to isolate single attempts
        .build();

Request req = new Request.Builder()
        .url("https://api.example.test/health")
        .get()
        .build();

try (Response response = client.newCall(req).execute()) {
    System.out.println(response.code());
}
```

In OkHttp, **`callTimeout`** caps the entire call lifecycle—DNS, connect, request write, processing, and response read as defined by OkHttp—so redirects/internal retries within **that call** share that budget. Conversely, `readTimeout` applies per **socket read gap**, not total download duration if chunks keep arriving periodically.

`retryOnConnectionFailure` controls OkHttp's built-in recovery for specific connection errors; check default state and exact conditions for your version. Setting it `false` above is **not a blanket production recommendation**, just a way to isolate attempts in authorized tests. External app-level retries multiply calls and need a separate outer budget.

### 8.2. Pooling Obscures Failure Boundaries

OkHttp `ConnectionPool` and HTTP/2 multiplexing let 50 calls reuse one socket. When servers close idle sockets or LBs shift backends, OkHttp handles route fallback/retries internally; use **`EventListener`** (where authorized) to log `DnsStart/End`, `ConnectStart/End`, `SecureConnectStart/End`, `RequestHeadersStart/End`, `ResponseHeadersStart/End`, and call completion. `EventListener` also identifies connection reuse when connect events are skipped.

Never enable body-level HTTP logging interceptors in production to debug network faults: they expose tokens, PII, and payloads. Log redacted metadata and event timelines instead.

## 9. Spring `RestTemplate`: Framework Name Hides the Transport Factory

### 9.1. Two `RestTemplate` Beans Can Have Completely Different Timeouts

`RestTemplate` delegates to a `ClientHttpRequestFactory`: `SimpleClientHttpRequestFactory` (JDK), `HttpComponentsClientHttpRequestFactory` (Apache HttpClient), or another adapter depending on dependencies and wiring. Spring Boot auto-configuration/profiles can create separate beans with distinct settings.

Simple JDK-factory example:

```java
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.web.client.RestTemplate;

SimpleClientHttpRequestFactory factory =
        new SimpleClientHttpRequestFactory();
factory.setConnectTimeout(1000); // milliseconds
factory.setReadTimeout(3000);    // milliseconds

RestTemplate template = new RestTemplate(factory);
```

These apply **strictly to that factory**. If your app actually injects a bean backed by Apache HttpClient pooling, tuning an unused `SimpleClientHttpRequestFactory` bean affects nothing. Spring Framework 6.x changed adapters and APIs across minor releases; inspect the actual runtime factory class rather than trusting blog snippets.

### 9.2. Spring Wraps Underlying Exceptions

`RestClientException` / `ResourceAccessException` often wraps `SocketTimeoutException`, `ConnectException`, or `SSLException`. Always read the **nested cause chain** rather than concluding all `ResourceAccessException`s are network drops. Meanwhile `HttpClientErrorException` (**4xx**) and `HttpServerErrorException` (**5xx**) prove an HTTP response arrived from an upstream responder, completely distinct from transport timeouts.

### 9.3. Why Raising Read Timeout Backfires

If a backend slows down due to DB pool exhaustion, raising `readTimeout` from 3s to 30s holds **worker threads and pooled connections** 10x longer. Under constant arrival rate, active concurrency explodes and queues overflow, cascading timeouts elsewhere. Always evaluate **end-to-end SLOs, concurrency limits, backend latency, and cancellation** before raising read timeouts.

## 10. Spring `WebClient` and Reactor Netty: Response Timeout vs. Reactive Timeout

### 10.1. Four Distinct Timers Can Coexist

1. **`ConnectionProvider` pending acquisition timeout:** waiting for an available pooled channel in Reactor Netty.
2. **Netty TCP connect timeout:** establishing new sockets via `ChannelOption.CONNECT_TIMEOUT_MILLIS`.
3. **Reactor Netty `responseTimeout`:** network response wait semantics in Reactor Netty, **not equal** to the full reactive publisher wall-clock duration.
4. **Reactor Core `Mono.timeout(...)` or `Flux.timeout(...)`:** publisher-level signal timeout from subscription down to where the operator sits; on streams it often tracks gaps between emissions rather than whole-body time. Verify whether it sits **before or after `retry`/repeat, pool acquisition, and body assembly**.

### 10.2. Reactor Netty Configuration Example

```java
// Spring WebFlux + Reactor Netty: common API pattern; verify exact version.
import io.netty.channel.ChannelOption;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;

import java.time.Duration;

ConnectionProvider provider = ConnectionProvider.builder("downstream")
        .maxConnections(50)
        .pendingAcquireTimeout(Duration.ofSeconds(1))
        .build();

HttpClient netty = HttpClient.create(provider)
        .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 1500)
        .responseTimeout(Duration.ofSeconds(3));

WebClient webClient = WebClient.builder()
        .clientConnector(new ReactorClientHttpConnector(netty))
        .build();

String body = webClient.get()
        .uri("https://api.example.test/health")
        .retrieve()
        .bodyToMono(String.class)
        .timeout(Duration.ofSeconds(5))
        .block(); // Simple demo only; NEVER call block() on a Reactor event loop.
```

In real WebFlux apps, **never invoke `block()` on an event-loop thread**: it triggers starvation, queue timeouts, and deadlocks. Production reactive pipelines return `Mono`/`Flux` for the runtime to subscribe, and manage `ConnectionProvider` disposal cleanly at shutdown.

### 10.3. Operator Ordering Changes Semantics

```java
// Ordering sketch only — NOT a production retry policy.
Mono<String> source = webClient.get()
        .uri("https://api.example.test/health")
        .retrieve()
        .bodyToMono(String.class);

// Timeout BEFORE retry => each resubscription/attempt gets its own timer.
Mono<String> perAttempt = source.timeout(Duration.ofSeconds(2))
        .retry(2);

// Timeout AFTER retry => outer budget caps the retry sequence relatively.
Mono<String> outerBudget = source.retry(2)
        .timeout(Duration.ofSeconds(4));
```

`retry(2)` triggers **two resubscriptions** after the initial attempt; this snippet omits backoff/jitter and is **unsafe for mutating calls** (like HTTP POST). On streaming `Flux`, `timeout` tracks inter-element gaps; use an **explicit overall budget** when total wall-clock caps are mandatory.

### 10.4. Diagnosing Pool Starvation vs. Event-Loop Stalls

If `WebClient` throws `PoolAcquireTimeoutException` (or version-specific wrapper), inspect `pending/acquired/active` connections, max pool size, backend latency, stream counts, and whether subscribers consume/release bodies. If event-loop threads block on CPU/synchronous I/O, timers and reads stall **inside the local process** despite healthy networking. Pair thread dumps, event-loop lag warnings, and Reactor Netty metrics.

## 11. Feign, Spring Cloud, and Annotation/Framework-Layer Retries

### 11.1. Declarative Interfaces Hide Transport Implementations

`@FeignClient` or declarative clients route through JDK `HttpClient`, Apache HttpClient, or OkHttp plus optional load-balancer wrappers. Core Feign and **Spring Cloud OpenFeign** use **different default `Retryer` settings**; never assume "Feign automatically retries `IOException`" without checking the active `Retryer` bean and version.

Typical Spring Cloud OpenFeign properties:

```yaml
# Illustrative config layout; check exact property names in your version.
spring:
  cloud:
    openfeign:
      client:
        config:
          payment:
            connectTimeout: 1500
            readTimeout: 3000
```

Values here are commonly **milliseconds** in supporting versions, though config bindings, custom `Request.Options`, and beans vary. Before explaining a 3s timeout, confirm **named client `payment`**, underlying transport, `Retryer`, circuit breaker, and LB retries. One service can hold multiple named clients with distinct budgets.

### 11.2. Resilience4j / CircuitBreaker / TimeLimiter Are Not Socket Timeouts

Resilience decorators (`TimeLimiter`, `Retry`, `Bulkhead`, `CircuitBreaker`) can fail or reject calls **before opening a TCP socket**:

| Component | Observable Result | Do NOT Infer |
|---|---|---|
| Bulkhead/semaphore full | Call rejected, zero socket activity | Firewall drop |
| Long thread-pool queue | Delay before transport starts | TCP connect timeout |
| Open circuit breaker | Fails fast, zero outbound traffic | Target necessarily down right then |
| `TimeLimiter` expired | Caller receives timeout/cancel | Underlying task immediately halted |
| `Retry` aspect | Multiple attempts per logical call | One request ID = one TCP attempt |

If `TimeLimiter` cancels the caller yet underlying blocking JDBC/HTTP threads **do not honor interrupts or driver cancellation**, work keeps running, leaking pool capacity. Always verify cancellation propagation and cleanup rather than blindly shortening outer timers.

## 12. Java DNS, Hostname Caching, Proxies, and Multi-IP Endpoints

### 12.1. Check Java's Own DNS Cache Settings

`java.net.InetAddress` caches positive/negative lookups per Java security properties and JDK/runtime configuration:

- `networkaddress.cache.ttl`: positive DNS cache TTL.
- `networkaddress.cache.negative.ttl`: negative lookup cache TTL.
- Some runtimes use legacy/implementation-specific flags, OS resolvers, or custom async DNS clients (like Netty).

Inspect programmatically when permitted:

```java
import java.net.InetAddress;
import java.security.Security;
import java.util.Arrays;

System.out.println(Security.getProperty("networkaddress.cache.ttl"));
System.out.println(Security.getProperty("networkaddress.cache.negative.ttl"));

System.out.println(Arrays.toString(
        InetAddress.getAllByName("api.example.test")));
```

`null` or unset **never means "no caching"**; check exact JDK/vendor/security defaults. Advice like "just pass `-Dnetworkaddress.cache.ttl=0`" fails when set as a JVM system property instead of a **security property**, or under Netty's own resolver. Never force TTL=0 across production without modeling resolver QPS spikes.

### 12.2. Dual-Stack DNS (A/AAAA) and Happy Eyeballs

An FQDN often returns multiple A/AAAA records; Java clients, proxies, or Netty resolvers pick **different address families/endpoints**, with varying fallback behavior across versions. When one backend IP or IPv6 route fails, `UnknownHostException` is not the sole symptom: DNS succeeds while TCP SYN hits an unreachable IPv6 path. Always log the **actual selected remote IP**, not `nslookup` from a laptop outside the container.

### 12.3. HTTP Proxies, `NO_PROXY`, and TLS Termination

Java apps may route via corporate HTTP proxies, JVM proxy properties, `ProxySelector`, `HTTP_PROXY`/`NO_PROXY` env vars (not uniformly honored by every library), or service-mesh sidecars. A `connect timeout` might fail reaching the **proxy IP**, not the origin; HTTPS traverses `CONNECT` tunnels before starting TLS to the origin.

```text
Java application
    |
    | TCP to corporate proxy:3128
    v
HTTP CONNECT proxy
    |
    | CONNECT api.example.test:443
    v
Origin TLS/API
```

If logs show connection refused to `proxy.corp:3128`, check proxy listeners/allowlists/DNS before altering origin security groups. Proxy `CONNECT` returning 407/403 indicates **proxy auth/policy**; TLS failing after `CONNECT 200` indicates **cert/SNI/trust** issues. Inspect outbound sockets/captures, proxy logs, and per-client proxy configs.

## 13. TLS, mTLS, and HTTP Versions: Post-TCP Timeouts Are Not Route Failures

### 13.1. Handshakes Can Fail on Three Different Legs

- Direct Java-to-HTTPS upstream TLS: JVM trust store, SNI, DNS SAN, protocol/cipher compatibility, cert expiry.
- Java-to-gateway/mesh proxy TLS: proxy terminates TLS and initiates separate **backend TLS/mTLS**, surfacing upstream faults as HTTP 502/503 to Java.
- JDBC TLS/SSL to database: drivers enforce their own `sslmode`, trust validation, cert chains, and hostname checks, independent of `java.net.http.HttpClient`'s trust store.

An `SSLHandshakeException: PKIX path building failed` points to trust/chain mismatch; raising socket read timeouts or adding retries never validates an untrusted cert. Conversely, stalled handshakes dropping large Certificate flights can **time out** without clear PKIX errors; use captures/transport logs to separate them.

### 13.2. HTTP/2 Multiplexing and gRPC

HTTP/2 multiplexes streams over one TCP socket. If connection-level flow-control windows, event loops, or upstream reads stall, many concurrent streams slow down simultaneously; never equate each deadline expiration to a separate TCP SYN. Libraries also manage **per-stream timeouts**, idle timeouts, `PING`/keepalives, LB draining (`GOAWAY`), and retries differently.

### 13.3. Safe TLS Debugging

JSSE supports `-Djavax.net.debug=ssl,handshake` on compatible runtimes. Enabling it is **mutating logging configuration**, not a passive read-only check: it explodes log volume, hurts performance, and exposes cert/SNI metadata. Use only with approval on tightly scoped targets/windows with redaction. Never log HTTP bodies, JDBC passwords, or TLS key material during routine incident triage.

## 14. Post-Connect HTTP Errors: Who Returned `408/429/502/503/504`?

| Symptom | Likely Emitter | Evidence to Check |
|---|---|---|
| HTTP `408 Request Timeout` | Server/proxy waiting for inbound request | Ingress logs, slow request body upload, client write behavior |
| HTTP `429 Too Many Requests` | Rate limiter/API gateway | Response headers, quotas, `Retry-After` |
| HTTP `502 Bad Gateway` | Gateway/proxy reaching upstream | Target health, upstream connection/TLS error, request ID |
| HTTP `503 Service Unavailable` | LB/mesh/overloaded backend | Response flags, no healthy upstream, queues/pools |
| HTTP `504 Gateway Timeout` | Gateway/proxy awaiting slow upstream | Gateway timeout policy, server latency |
| `HttpTimeoutException` (no HTTP code) | Client budget expired or transport stall | Client trace/cause + matching server log |

**HTTP 504 is a valid HTTP response**, unlike client-side `HttpTimeoutException` where no response arrived in time. If a gateway enforces 30s while Java's request timeout is 3s, **Java fails first**; never assume the gateway produced 504 just because another caller saw one.

Respect `Retry-After` on 429/503 **only** if the operation is retry-safe, within budget, and non-amplifying. Never auto-retry arbitrary 4xx or side-effecting POSTs.

## 15. JDBC: At Least Four Timeout Layers Coexist

### 15.1. Decomposing `DataSource.getConnection()` and SQL Execution

```text
HTTP request handler
   |
   | getConnection()
   v
HikariCP / DBCP / other DataSource
   |-- wait for free pooled connection ---------------- [pool acquire]
   |-- if create new physical connection:
   |       DNS, TCP connect, optional TLS, authentication [driver]
   v
JDBC Connection
   |
   | prepareStatement / executeQuery / executeUpdate   [SQL execute]
   v
Database server (locks, CPU, IO, query planner)
   |
   | read ResultSet rows / consume stream             [driver socket]
   v
commit/rollback and return connection to pool
```

Seeing **`HikariPool - Connection is not available, request timed out after ...ms`** proves the caller waited on the **pool lease**, never specifying whether DB connect failed, max pool is too low, SQL stalled, handles leaked, or transactions held connections too long. Check active/idle/pending, creation errors, and borrower/holder stacks.

### 15.2. Side-by-Side JDBC Timeouts

| Mechanism | Typical Property / API | Scope |
|---|---|---|
| Pool borrow/lease | Hikari `connectionTimeout` | Waiting to acquire from Hikari |
| Pool validation | Hikari `validationTimeout` | Confirming borrowed handle is alive |
| Driver TCP connect | PostgreSQL `connectTimeout`; MySQL `connectTimeout` | Opening physical socket to DB |
| Driver login/auth | Driver `loginTimeout` or `DriverManager.setLoginTimeout` | Login/auth handshake per driver |
| Driver socket read | PostgreSQL `socketTimeout`, MySQL `socketTimeout` | Socket read stalls talking to DB |
| SQL query | `Statement.setQueryTimeout(seconds)` | Query execution time per driver |
| JDBC network timeout | `Connection.setNetworkTimeout(executor, ms)` | Overall network budget per supporting driver |
| App transaction | Spring `@Transactional(timeout=...)` or DB `statement_timeout` | Transaction/statement budget per ORM/DB |
| Database lock timeout | DB `lock_timeout`/`innodb_lock_wait_timeout` | Row/table lock waits (not networking) |

These timers **do not replace one another**: a query blocked on DB row locks fills the connection pool; callers see Hikari borrow timeouts while root cause sits in **DB locks**.

### 15.3. `DriverManager.setLoginTimeout` Is Not an Overall Call Deadline

`DriverManager.setLoginTimeout(seconds)` configures a global login wait hint where supported. Connection pools frequently call `Driver.connect` with per-DataSource properties; never rely on global `DriverManager` defaults to bound disparate DataSources or queries across multi-tenant apps.

## 16. HikariCP: `connectionTimeout` Is Pool Wait, Not TCP Connect

### 16.1. Minimal Configuration with Explicit Units

```java
import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;

HikariConfig cfg = new HikariConfig();
cfg.setJdbcUrl("jdbc:postgresql://db.lab.test:5432/app");
cfg.setUsername("app_user");
// Password/token supplied via approved secret manager at runtime, never hardcoded.
cfg.setMaximumPoolSize(20);
cfg.setMinimumIdle(5);

cfg.setConnectionTimeout(2000L);   // 2,000 milliseconds: getConnection() wait
cfg.setValidationTimeout(500L);    // 500 milliseconds: validation
cfg.setMaxLifetime(1_800_000L);    // 30 minutes: lifecycle, NOT query timeout

// Example. Keep DataSource scoped to application lifecycle.
// Never instantiate a new HikariDataSource per HTTP request.
HikariDataSource ds = new HikariDataSource(cfg);
```

HikariCP takes milliseconds for `connectionTimeout`, `validationTimeout`, and `maxLifetime`. `maxLifetime` governs **pooled connection retirement**, **not** a 30-minute query cap. `idleTimeout` and `keepaliveTime` manage pool hygiene rather than caller deadlines. Verify version-specific minimums/constraints.

### 16.2. Root Drivers of Pool Exhaustion

- **Connection leaks:** unclosed `Connection`/`ResultSet`/`Statement` handles or runaway transactions.
- **Slow queries/locks:** all 20 active connections waiting on DB locks/CPU/I/O.
- **Connection creation failures:** DB/firewall/DNS/TLS breaking fresh physical connects.
- **Capacity mismatch:** 100 concurrent callers exceeding DB throughput; enlarging the pool worsens DB contention.
- **Uncanceled abandoned calls:** HTTP callers time out while JDBC threads keep running, pinning connections.
- **Long transactions:** app invokes remote HTTP APIs while holding an open DB transaction.
- **Aggregate DB `max_connections`:** sum of pool maximums across replicas exceeds DB limits, causing login rejections and queueing.

### 16.3. Gather Metrics Before Resizing Pools

| Hikari Metric (per Integration) | Question |
|---|---|
| Active connections | How many handles are checked out right now? |
| Idle connections | Are handles returning to idle? |
| Pending threads | How many callers are queued waiting? |
| Total/max connections | Is the pool hitting ceiling? |
| Acquisition latency | Borrow wait p50/p95/p99? |
| Usage duration | Are holds prolonged by SQL/transactions? |
| Connection creation failures | Are driver TCP/TLS/auth calls failing? |
| Timeout counts | When do borrow timeouts cluster? |

Collect simultaneously **per replica**. 10 Pods x max=20 already opens up to 200 DB connections; never scale pool sizes without auditing total DB capacity. Raising `connectionTimeout` never improves throughput—it just lengthens queues before failing.

### 16.4. Releasing Connections Safely with `try-with-resources`

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;

try (Connection connection = ds.getConnection();
     PreparedStatement stmt = connection.prepareStatement(
             "SELECT id FROM orders WHERE id = ?")) {
    stmt.setLong(1, 123L);
    stmt.setQueryTimeout(2); // seconds, driver dependent
    try (ResultSet rs = stmt.executeQuery()) {
        while (rs.next()) {
            long orderId = rs.getLong("id");
            // bounded, required work only
        }
    }
}
// Connection.close() returns handle to pool (does not close physical TCP each time).
```

Always separate **logical handle return** from **physical socket closure**: under healthy Hikari pooling, `getConnection`/`close` calls do not correspond to TCP SYN/FIN events on PCAPs.

## 17. PostgreSQL JDBC: Timeouts Typically Use Seconds

### 17.1. Sample JDBC URL Fields

```text
jdbc:postgresql://db.lab.test:5432/app?connectTimeout=3&socketTimeout=5&loginTimeout=4&tcpKeepAlive=true
```

In common PostgreSQL JDBC (`pgJDBC`) releases:

| Property | Typical Unit | Purpose |
|---|---|---|
| `connectTimeout=3` | **seconds** | TCP connect timeout for new sockets |
| `socketTimeout=5` | **seconds** | Socket read timeout affecting query/result reads |
| `loginTimeout=4` | **seconds** | Driver login/auth timeout |
| `cancelSignalTimeout` | **seconds** per driver | Timeout for cancel packet connection, not query deadline |
| `tcpKeepAlive` | Boolean | Enables TCP keepalive; not a query deadline |
| `sslmode` | Driver enum | TLS encryption/verification mode; not a timeout |

Verify against **your exact `pgJDBC` version docs** and DataSource property bindings, checking overrides. With `socketTimeout=5`, any single stalled socket read fails at 5s, whereas a query streaming rows every second can run far longer without a query/transaction deadline.

### 17.2. Postgres `statement_timeout` vs. `lock_timeout`

```sql
-- Illustrative SQL only; DO NOT mutate production settings without approval.
-- PostgreSQL settings can vary by role/session/statement.
SHOW statement_timeout;
SHOW lock_timeout;
```

Server-side `statement_timeout` cancels long statements per Postgres rules; `lock_timeout` bounds lock waits. When Postgres aborts a query for `statement_timeout`, Java receives SQLSTATE `57014` (`query_canceled`) rather than `SocketTimeoutException`. If client `socketTimeout` fires **before** server `statement_timeout`, the client drops while the backend may keep executing until cancelled/cleaned up; verify server logs and transaction state.

### 17.3. Initial Rows Returning Never Proves Healthy End-to-End Fetching

A `SELECT` returning partial rows before timing out can stem from read stalls, server cursors, network issues, slow JVM row consumption, backpressure, or fetch-size interactions. Measure **time-to-first-row, row count delivered, total fetch time, pool reuse, and server execution time**—never stop at "query started."

## 18. MySQL Connector/J: URL Timeouts Usually Use Milliseconds

### 18.1. Identical Property Names, Different Units from Postgres

```text
jdbc:mysql://db.lab.test:3306/app?connectTimeout=3000&socketTimeout=5000
```

In common MySQL Connector/J versions, `connectTimeout` and `socketTimeout` take **milliseconds**, whereas `pgJDBC` uses **seconds**. Copying bare numbers during migrations creates severe incidents:

```text
Old pgJDBC:
  connectTimeout=3   -> 3 seconds

New MySQL Connector/J, copy same literal "3":
  connectTimeout=3   -> 3 milliseconds (when applied)
```

That causes massive connect timeouts under tiny load spikes. Verify **every driver property's exact name, unit, and version semantics** rather than applying a generic JDBC table across drivers.

### 18.2. JDBC Exceptions vs. Database Errors

- `Communications link failure` can wrap network timeouts, server drops, TLS errors, stale idle sockets, or middlebox resets; read **nested causes** and DB/server logs.
- `SQLTransientConnectionException` hints transience, yet **the driver never guarantees retry safety**.
- `SQLTimeoutException`/`SQLTransientException` reflect API classification, not proof a firewall dropped packets.
- MySQL lock wait timeouts/deadlocks and server `max_execution_time` carry distinct SQL semantics from `socketTimeout`.

Before retrying any write transaction on MySQL, confirm whether the server committed, rolled back, or remains active—especially when triggers/outbox tables/external calls exist. Never blindly retry whole transactions on `CommunicationsException`.

## 19. SQL Server / Oracle JDBC and Other Drivers: Never Guess Units

| Driver | Common Properties | Must Verify |
|---|---|---|
| Microsoft JDBC Driver for SQL Server | `loginTimeout` (seconds), `socketTimeout` (ms), `queryTimeout` (seconds) in common versions | JDBC URL/DataSource builder, driver version, cancel semantics, auth vs. network phase |
| Oracle JDBC Thin | `oracle.net.CONNECT_TIMEOUT`, `oracle.jdbc.ReadTimeout` | **Units and property support vary by version/syntax**, per-address vs. total login wait |
| PostgreSQL pgJDBC | `connectTimeout`, `socketTimeout`, `loginTimeout` | Typically seconds; compare with server `statement_timeout` |
| MySQL Connector/J | `connectTimeout`, `socketTimeout` | Typically milliseconds |
| DB2/MariaDB/third-party | Driver-specific connect/socket/query properties | Never copy numbers across drivers unverified |

In HA multi-host JDBC URLs, per-host connect attempts accumulate into longer total login delays. Drivers may run internal failover/retries; record **which host, attempt index, property source, and total connection tries** occurred. Driver validation pings also have distinct timers.

## 20. JDBC Retries: Understand Transactions, SQLSTATE, and Duplicate Writes

### 20.1. Network Timeout Does Not Mean Uncommitted Transaction

```text
Java client -> DB:
  BEGIN
  INSERT INTO payments(idempotency_key, amount) ...
  COMMIT

DB:
  COMMIT succeeded, WAL flushed

Network:
  COMMIT reply packet lost / connection reset

Java:
  SQLException "I/O error" / timeout

Business status:
  UNKNOWN from client perspective until reconciled
```

**Never blindly retry `INSERT`/`COMMIT` assuming the database failed to execute.** Protect financial/order writes with idempotency keys, unique constraints, reconciliation queries by business ID, or outbox/saga designs. Serialization/deadlock rollbacks allow safer **whole-transaction retries**, provided any external side effects are equally protected.

### 20.2. SQLSTATE Is a Clue, Not Permission to Retry Everything

| Error Pattern | Likely Meaning | Safe Inference |
|---|---|---|
| SQLSTATE class `08` | Connection exception | Check whether server committed statement; never retry non-idempotent writes blindly |
| SQLSTATE `40001` | Serialization failure across many RDBMSs | May retry **whole rolled-back transaction** if business-safe and within budget |
| SQLSTATE `40P01` (Postgres) | Deadlock detected | DB rolled back transaction; bounded retry safe when idempotent |
| SQLSTATE `57014` (Postgres) | Query canceled (e.g., `statement_timeout`) | Verify who canceled and transaction state; do not assume TCP loss |
| JDBC `SQLTimeoutException` | Driver/statement timeout | Check driver docs, nested causes, and DB logs |
| SQLSTATE class `28` | AuthN/AuthZ failure | Never tight-loop retry; fix credentials/permissions without leaking secrets |
| Driver duplicate-key SQLSTATE | Unique constraint violation | Possibly idempotency key already committed; reconcile cleanly |

Retry `40001` only when the transaction rolled back completely and external side effects remain idempotent via outbox/keys. Use backoff + jitter, bounded attempts, and ensure a fresh transaction context rather than retrying inside a rollback-only transaction.

### 20.3. Statement Cancellation Is Not "Instant Server Stop"

`Statement.setQueryTimeout(seconds)` lets drivers issue cancel packets or abort client waits after expiration. Cancellation speed, socket handling, transaction state, and server cleanup differ across drivers/DBs. `Connection.setNetworkTimeout(executor, ms)` is a separate JDBC network budget API—never confuse it with `QueryTimeout` or pool borrow wait.

If an HTTP caller times out while SQL keeps running, trace **was cancel sent? Did the transaction roll back? Did the connection return cleanly?** Never inspect HTTP 504 alone and assume the DB stopped working.

## 21. gRPC Java: Deadlines Differ from Socket Timeouts and Channel State

### 21.1. RPC-Level Deadlines

gRPC does not rely on a standalone `readTimeout=3000` like HTTP/1.1 clients. A **deadline** specifies when the RPC must complete; remaining time propagates automatically across child RPCs when context wiring is preserved. Frameworks notify servers on cancellation/expiry, yet **server app logic must observe cancellation** and halt expensive work.

### 21.2. Java gRPC Unary Call Example

```java
// Assumes channel and PaymentsGrpc are generated from your app protos.
import java.util.concurrent.TimeUnit;
import io.grpc.StatusRuntimeException;

PaymentsGrpc.PaymentsBlockingStub stub =
        PaymentsGrpc.newBlockingStub(channel)
                .withDeadlineAfter(1200, TimeUnit.MILLISECONDS);

try {
    PaymentReply reply = stub.getPayment(
            PaymentRequest.newBuilder().setId("p-123").build());
    System.out.println(reply.getStatus());
} catch (StatusRuntimeException ex) {
    System.out.println("gRPC status = " + ex.getStatus().getCode());
}
```

Conceptual API snippet: `PaymentsGrpc`, `PaymentRequest`, `PaymentReply`, and `channel` come from your app, not JDK classes. Never log raw payment payloads/headers/metadata. Apply `withDeadlineAfter` per stub **for that specific RPC** rather than forcing identical SLOs across every call on a channel.

### 21.3. `DEADLINE_EXCEEDED` Does Not Pinpoint a Network Fault

`io.grpc.Status.Code.DEADLINE_EXCEEDED` occurs when:

- Deadline expired **before the RPC even left the client** due to caller queues/executors.
- Channel unavailable, DNS resolver stalling, or slow TCP/TLS handshakes.
- Server stalled in app logic/DB or slow response streaming.
- Service mesh/LB retries consumed remaining budget.
- Inherited deadline from an incoming RPC was tighter (e.g., parent had only **300 ms left** despite a 5s downstream stub setting).

**gRPC status codes are not packet traces:** inspect spans, inherited remaining deadlines, peer endpoints, and server access logs to confirm whether the RPC reached the server. `CANCELLED` often stems from caller cancellation rather than network failure.

### 21.4. Client Deadlines and Server Deadline Propagation

Under enabled context propagation, downstream work respects the caller's **remaining deadline**. If an inbound RPC has 800ms remaining, Service B must not allow independent 5s DB/HTTP waits creating "zombie requests" long after the caller aborted. Ensure manual executors/futures propagate cancellation cleanly into resource cleanup.

## 22. gRPC: `UNAVAILABLE`, `waitForReady`, Retries, and Hedging

### 22.1. `UNAVAILABLE` Is Not Automatically Retry-Safe

`UNAVAILABLE` signals transport/channel/upstream readiness failures such as connection refused/reset, `GOAWAY`, resolver/LB finding zero healthy backends, or proxy 503s. Yet receiving **`UNAVAILABLE` after the server executed the mutation** still risks duplicate side effects on retry. Enable **gRPC retries strictly on idempotent/safe methods**, or enforce idempotency keys within remaining deadline.

### 22.2. `waitForReady` Is Not a Timeout

`waitForReady()` tells the RPC to queue waiting for the channel to become ready instead of failing fast when temporarily transient-unavailable per gRPC state rules. It **does not replace deadlines**, fix broken DNS/TCP, or guarantee transactional safety. Calling `withWaitForReady()` **without a tight deadline** stalls callers and exhausts resources indefinitely. Always pair it with deadlines and monitor queue/ready latency.

```java
// Java gRPC example: allows waiting for readiness within a strict bounded deadline.
MyServiceGrpc.MyServiceBlockingStub stub =
        MyServiceGrpc.newBlockingStub(channel)
                .withWaitForReady()
                .withDeadlineAfter(1500, TimeUnit.MILLISECONDS);
```

### 22.3. gRPC Retries Often Come from Service Config

Depending on `grpc-java` version and channel builder, gRPC applies transparent retries, explicit retry policies, or hedging via service configs (`maxAttempts`, `initialBackoff`, `maxBackoff`, `backoffMultiplier`, `retryableStatusCodes`, throttling). Always **confirm the live service config enforced by the client**, not just checked-in JSON files.

```json
{
  "methodConfig": [
    {
      "name": [{ "service": "lab.Payments", "method": "GetPayment" }],
      "timeout": "2s",
      "retryPolicy": {
        "maxAttempts": 3,
        "initialBackoff": "0.1s",
        "maxBackoff": "1s",
        "backoffMultiplier": 2.0,
        "retryableStatusCodes": ["UNAVAILABLE"]
      }
    }
  ]
}
```

Illustrative **service config** for a read-only method; exact syntax/availability depends on client version, and service/method names must match protos. `maxAttempts=3` **includes the first attempt**, not "3 extra retries," and remains bounded by the RPC deadline. Never apply blindly to `CreatePayment` or streaming calls without proven replay safety.

### 22.4. Hedging Sends Concurrent Attempts

**Hedging** dispatches duplicate attempts when the first runs slowly, cutting tail latency at the cost of extra load and duplicate-execution risk. Restrict strictly to idempotent RPCs with cancellation and retry throttling; never stack hedging with app-level retries carelessly. Servers may finish an attempt already canceled by callers—log request and attempt IDs.

### 22.5. gRPC Streaming: Track Stream-Wide Lifecycle

Bidirectional streams stay open for minutes or hours; whole-RPC deadlines, keepalive pings, idle timeouts, flow control, and proxy max stream durations are **separate controls**. A sparse stream receiving messages every minute needs keepalive/liveness settings rather than a 2s unary deadline. Monitor `last message received`, stream start/end, channel connectivity, HTTP/2 `GOAWAY`, and proxy/peer logs.

## 23. Aligning Retry Layers: Appoint a Single Retry Owner

### 23.1. Boundary Timeout & Retry Ownership Table

| Boundary | Primary Timeout / Cap | Who Should Own Retries? |
|---|---|---|
| Ingress LB / gateway | HTTP request timeout, upstream timeout | Only safe methods/responses per strict policy |
| Java controller | User-facing deadline/budget | Overall budget coordinator |
| Java HTTP client | Request/call timeout, connect/read | Per business semantics, avoiding framework overlap |
| Resilience4j | `TimeLimiter`, `Retry`, `Bulkhead` | Good candidate as single app retry owner |
| Service mesh proxy | Per-try timeout / attempts | Coordinate tightly to avoid multiplicative retries |
| JDBC pool/driver | Pool lease, connect/socket/query | Never auto-retry non-idempotent transactions |
| gRPC channel/stub | Deadline, `waitForReady`, service config retry | Method-specific idempotent retries |
| DB server | Statement/lock timeout and transaction | Server aborts cleanly; app reconciles state |

### 23.2. Deadline Nesting Order

```text
External client deadline: 2,500 ms
  Ingress budget: 2,300 ms
    Java service total budget: 2,000 ms
      Downstream call budget: 1,500 ms
        Per-attempt cap: <= remaining budget
        Backoff/jitter: within remaining budget
      Final mapping/cleanup: reserve 200-400 ms
```

Illustrative budget—no single fixed numbers fit all systems. Typically **inner timers sit tighter than outer timers** so inner failures abort gracefully before outer proxies drop connections, while accounting for RTT, TLS, DB p99, retries, and peak concurrency.

### 23.3. Cross-Domain Retry Storms

Suppose a bad DNS IPv6 record points to an unreachable backend. If 500 callers/sec try 2s connects with 3 app retries and 2 mesh retries, attempts explode **up to 6x** logical traffic (absent throttling), exhausting conntrack/`TIME_WAIT` and spilling impact onto healthy IPv4 backends. **Fix the broken DNS/route/health and enforce one retry owner**, rather than raising every timeout from 2s to 30s.

## 24. Logs, Spans, and Metrics: Measuring Exact Timelines

### 24.1. One Transaction, Multiple Attempts, Shared Request ID

```text
TraceId = trace-123
  ingress span             0..2500ms
    app controller span     5..2450ms
      pool acquisition     10..910ms     (900ms)
      HTTP downstream #1   920..1520ms   (600ms -> timeout)
      backoff              1520..1640ms  (120ms)
      HTTP downstream #2   1640..2330ms  (690ms -> HTTP 503)
      app fallback         2330..2450ms
```

An HTTP client chart showing `p95=700ms` hides **900ms of pool wait** and **120ms of backoff**, leaving users facing 2.5s latency. Capture at minimum:

- **Logical request ID**, attempt index, and trace/span IDs.
- Source Pod/process, JVM/driver/library/version, resolved remote host/IP:port.
- Timings for **queue/pool borrow, DNS, connect, TLS, write, response headers, body, and backoff** where exposed.
- **Total monotonic elapsed**, effective timeout/deadline, and remaining budget.
- **FQCN exception + cause chain**, HTTP/gRPC status, or SQLSTATE/DB error code.
- Retry rationale, idempotency guarantees, and whether requests hit the server.
- Server arrival timestamp, request ID, commit status, or DB backend PID (when authorized).

### 24.2. Avoid Looking Only at Means

| Metric | Signal |
|---|---|
| End-to-end p50/p95/p99 latency | Tail anomaly vs. broad shift? |
| HTTP/gRPC attempts per logical request | Retry amplification active? |
| DNS failure/latency | DNS spikes matching incident? |
| TCP connect latency/refused/timeout | Routing, listeners, LB/SG/`NetworkPolicy` |
| TLS handshake latency/failure | Cert/trust/proxy/CPU saturation |
| Pool active/idle/pending/acquire duration | Borrow starvation |
| HTTP response TTFB | Slow server/proxy processing |
| gRPC status code distribution | Where `DEADLINE_EXCEEDED`/`UNAVAILABLE` originate |
| JDBC SQLSTATE/query/lock duration | DB contention vs. network |
| Executor queue/thread utilization | App thread starvation? |
| Retry attempts/backoff/circuit-open | Cascading retry loops? |
| Open sockets/conntrack/`TIME_WAIT` | Socket pressure under bursts/fallbacks |

Align **time windows and units**. Never subtract wall clocks between skewed client and server hosts to infer negative RTT; measure durations monotonically and use normalized UTC for log correlation.

### 24.3. Safe Logging Without Exposing Sensitive Headers

For correlation, `method, redacted URL host/path, remote IP, status, exception class, attempt, elapsed, traceId` usually suffice. Never log `Authorization`, `Cookie`, JDBC URLs with passwords, OAuth tokens, private keys/certs, or PII payloads. Protect thread dumps and JFR files with strict ACLs and retention.

## 25. JVM and OS: Bounded Read-Only Comparison Tools

### 25.1. On Authorized Linux Hosts/Pods

```bash
# Record exact host/namespace and clock state
date -Is
hostname

# DNS and routing from EXACT source netns
getent ahosts api.lab.test
ip route get 192.0.2.10

# Open TCP sockets (permission dependent)
ss -tnp

# Socket summary counts
ss -s

# Note: curl/nc generate live traffic; run only when authorized
curl --connect-timeout 2 --max-time 5 -v https://api.lab.test/health

# If authorized to probe DB TCP reachability
nc -vz -w 2 db.lab.test 5432
```

`curl` is a separate client from the JVM: it may use different DNS caches, trust stores, proxy configs, IPv4/IPv6 preferences, and HTTP versions. **Curl passing never proves Java `HttpClient`/JDBC/gRPC pipelines work**; it simply tests one path at that moment. For gRPC, HTTP/1.1 `curl` verifies neither HTTP/2 methods nor deadlines/trailers.

### 25.2. Packet Capture: Verifying SYNs and Return Paths

```bash
# Run only on authorized interface/host; eth0 and IPs are illustrative.
sudo tcpdump -ni eth0 -tttt -c 120 \
  'tcp and host 192.0.2.10 and port 443'

# On DB host/leg when authorized
sudo tcpdump -ni eth0 -tttt -c 120 \
  'tcp and port 5432'
```

Across NAT/LBs/sidecars, source/destination tuples shift between Pod, node, and backend (proxy source IP, targetPort). Derive the exact 5-tuple from runtime telemetry instead of reusing identical BPF filters everywhere. PCAPs expose SNI, metadata, and PII; cap packet counts/snaplen/retention strictly.

### 25.3. Interpreting Packets Without Misattributing Timeouts

| TCP Observation | Likely Reason | Still Must Verify |
|---|---|---|
| Outbound SYN, no SYN-ACK/RST | Route, firewall drop, return path, LB/NAT | Dual-sided captures, cloud flow logs |
| SYN arrives, server returns RST | Port not listening, active REJECT | Server listener, host firewall, `targetPort` |
| Complete SYN/SYN-ACK/ACK | TCP connected at capture point | TLS, HTTP, server processing |
| Immediate TLS alert post-handshake | Cert/trust/SNI/protocol | JSSE/proxy logs, peer cert metadata |
| Clean TCP, no HTTP response headers | Server queue/app/DB, proxy | Request ID and server spans |
| Slow chunked response body | Read/stream timeout mechanics | Per-read timestamps, call budget |
| No fresh SYN despite client timeout | Reused socket, pool borrow, app queue | Pool/HTTP2/channel metrics |
| Post-idle FIN/RST | LB idle timeout, reuse/keepalive, server close | Connection age/reuse, retries |

**Never treat one capture point as complete truth.** TSO/GRO offloads, wrong interfaces, capture drops, iptables/eBPF, TLS encryption, and HTTP/2 multiplexing hide details. Under TLS 1.3, handshake details are encrypted so passive PCAPs omit certificates.

### 25.4. JVM Thread States, JFR, and Metrics

```bash
# Only within authorized scope against exact Java PID.
# Attach adds pause/overhead risk and exposes stacks/metadata.
jcmd <pid> Thread.print
jcmd <pid> JFR.check
```

`jcmd`/JFR distinguish threads blocked on `HikariPool.getConnection`, HTTP pools, blocking socket reads, executor queues, or deadlocks. **`WAITING` alone never proves a network timeout**, and non-blocking event-loop callbacks do not look like per-request socket reads. Pair with Netty/server pool metrics/traces. Never run `JFR.start`/heap dumps unapproved mid-incident.

### 25.5. Kubernetes Sidecars and Proxies Are Separate Hops

Check **Pod network namespace**, sidecars, egress proxies, ClusterIPs, `EndpointSlice`, `targetPort`, and `NetworkPolicy`. A `curl` toolbox Pod in another namespace sees different egress rules/identities and makes a poor control. Gateway codes (`UF`/`UH`/`NR`/`UT`, 503/504) are hints; confirm **upstream transport error reason, endpoint health, and request ID** to separate TLS errors from missing endpoints.

## 26. Time- and Error-Based Diagnostic Procedure

### 26.1. Step 1 — Pin the Incident to One Concrete Flow

```text
Logical call: GET /orders/123 from service checkout
Client: Java 21, Spring WebClient/Reactor Netty version X
Destination FQDN: orders.shop.svc.cluster.local:8080
Resolved address during failure: 10.96.42.10 -> Pod 10.244.2.17:8080
Event: 2026-12-08T03:10:15Z
Observed: reactive TimeoutException at 2,000 ms
Attempts: 1 (source instrumentation)
Expected budget: 2,500 ms total
```

Confirm exact runtime libraries/factories. Spring wrappers mask Reactor timeouts, Hikari wait timeouts, and gRPC codes—**never diagnose without the full cause chain**.

### 26.2. Step 2 — Classify the Layer Before Running Network Probes

1. **Pool acquisition:** rising pending, zero new SYNs -> pool cap/slow downstream/leak/concurrency.
2. **DNS:** `UnknownHostException`, negative cache, bad A/AAAA -> DNS/resolver/cache.
3. **TCP connect:** SYN timeout/refused -> route/firewall/listener/LB/return path.
4. **TLS:** handshake/verify error -> SNI/SAN/CA, mTLS, proxy interception.
5. **Response/read:** TCP connected, slow server/missing headers/body stall -> app/DB/proxy/flow control.
6. **Overall deadline:** stages succeeded yet total expired -> budget/orchestration.
7. **App error status:** valid HTTP/gRPC/SQL status error -> business logic/auth/overload.

### 26.3. Step 3 — Map the Effective Timeout and Retry Chain

```text
User deadline -> ingress proxy -> app executor -> HTTP client pool
  -> DNS/TCP/TLS -> downstream app -> JDBC pool -> DB query
  -> downstream HTTP/gRPC response -> app output

At each boundary:
  actual timeout value + unit + scope + version
  retry attempts/owners
  cancellation behavior
  generated status/error
```

When callers expire at `2s` while downstream JDBC uses `30s`, check whether **downstream work cancels and frees handles**. If proxies and Java each retry 3x, fix attempt multiplication before touching pool sizes.

### 26.4. Step 4 — Controlled Comparison Across Good and Failing Calls

Compare passing vs. failing calls inside the same JVM/Pod/window holding source IP, proxy/TLS, HTTP method, destination host, and load consistent. Failure isolated to one endpoint IP points to DNS/LB target selection; failure across all endpoints with high pool pending points to client starvation; regressions right after driver upgrades point to property units/factory shifts.

### 26.5. Step 5 — State Qualified Conclusions

- **Observed:** Java call took 2s, `cause=PoolAcquireTimeoutException`; pool pending 80, max 20.
- **Inferred:** Caller failed to borrow a connection; outbound TCP failure unproven.
- **Additional evidence:** Server p99 is 8s, 20 connections stay leased continuously; DB locks or unclosed bodies present.
- **Sound verdict:** Pool queueing driven by downstream slow holds/capacity.
- **Next actions:** Trace borrow/return holds, audit body cleanup, check server queues and backpressure.
- **Do not:** Raise connect timeout, disable TLS checks, add infinite retries, or open security groups.

## 27. Decision Flowchart: From Exception to Next Measurement

```mermaid
flowchart TD
    A["Java HTTP/JDBC/gRPC call failed or timed out"] --> B["Identify actual library/version, source, deadline, attempts"]
    B --> C{"Where was time spent?"}
    C -->|"Pool/queue"| D["Pool active/idle/pending, executor, blocked threads"]
    C -->|"DNS"| E["Resolver, Java cache, A/AAAA, selected remote IP"]
    C -->|"TCP connect"| F["Route, SYN/SYN-ACK/RST, firewall/LB, return path"]
    C -->|"TLS"| G["SNI/SAN, trust store, TLS hop, client identity"]
    C -->|"Response/read"| H["Server arrival, TTFB, DB locks, proxy, stream"]
    C -->|"Total deadline"| I["Call budget, backoff, attempts, cancellation"]
    C -->|"HTTP/gRPC/SQL code"| J["Responder identity, status, SQLSTATE, business semantics"]
    D --> K{"Any request actually reached downstream?"}
    E --> K
    F --> K
    G --> K
    H --> K
    I --> K
    J --> K
    K -->|"No"| L["Investigate client/pool/DNS/route/proxy before backend"]
    K -->|"Yes"| M["Correlate server request ID, operation outcome, reply path"]
    L --> N{"Retry safe and within budget?"}
    M --> N
    N -->|"No or unknown"| O["Do not retry writes; reconcile committed outcome"]
    N -->|"Yes"| P["Bounded retry + jitter + one owner + deadline"]
    O --> Q["Incident evidence, controlled change, regression"]
    P --> Q
    Q --> R["Verify latency, error rate, pool load and no duplicate writes"]
```

**Flowcharts narrow investigations rather than proving root cause alone.** Real failures cross multiple boxes: unreachable IPv6 forcing fallback to IPv4, followed by downstream slowdowns saturating pools. Ground verdicts in **per-attempt evidence**, not one blanket label.

## 28. Case Study A — Raising JDK Connect Timeout Cannot Cure Read Timeouts

**Hypothetical Context:** Java `HttpClient` sends calls over reused HTTP/2 sockets to `inventory`. Roughly 5% hit 3s and throw `HttpTimeoutException`. Raising `connectTimeout` from 1s to 10s changes nothing.

```text
Request-level timeout: 3000ms
Reused HTTP/2 connection: true
TCP connect events for failed request: none
Client sends request headers/data: 10:00:00.100
Server receives request:           10:00:00.115
Server processing + DB lock:       ~4,000ms
Client request timeout:            10:00:03.100
```

**Explanation:** `connectTimeout` never fires on reused sockets. Failure occurred in **response/server processing exceeding request budget**, likely driven by DB locks. Gather `HttpClient` event timings, server request IDs, and DB lock metrics; leave routing/firewalls/`connectTimeout` alone.

**Fix:** fix downstream locks or align SLO/budgets cleanly with cancellation propagation and concurrency caps. Verify request p99, timeout rate, DB lock durations, retry counts, and confirm zero zombie threads keep running after caller cancellation.

## 29. Case Study B — Apache HttpClient Pool Lease Timeout With Zero New SYNs

**Context:** 100 threads call one downstream via Apache HttpClient capped at 20 per route. Code forgets to consume/close response bodies, pinning connections indefinitely; after 1s, waiters throw pool timeouts.

| Signal | Hypothetical Data |
|---|---|
| Pool leased | 20/20 constantly |
| Pool available | 0 |
| Pool pending | 80 |
| Connection request timeout | 1000ms |
| New SYNs for 80 callers | None |
| Endpoint health | Healthy from control client |
| Exception | `Timeout waiting for connection from pool` |

**Conclusion:** Callers failed during **connection acquisition**, before DNS/TCP. Audit response entity closure and slow active requests rather than blaming security groups or ports.

**Fix:** enforce proper response consumption/closure, concurrency/backpressure caps, and throughput-matched sizing (never multiplying pools 10x past server capacity). Verify `active/pending/lease latency`, memory, and served throughput.

## 30. Case Study C — `WebClient` `Mono.timeout` Masks Pool Wait Time

**Context:** A service sets Reactor Netty `responseTimeout(3s)` alongside an outer `Mono.timeout(2s)`. A traffic burst creates 1.9s of pool pending wait; requests hit the 2s outer timeout before writing outbound bytes despite 100ms backend latencies.

```text
t=0ms      subscribe / enter reactive pipeline
t=0..1900  pending for pool channel
t=1900     channel allocated
t=1900..2000 DNS/TCP/headers start or reused channel
t=2000     outer Mono timeout fires
Backend app: no matching request or only partial attempt
```

**Conclusion:** Reactive **overall timeout** burned up waiting on the pool, not a 3s server read timeout. Inspect pool pending, operator placement (`Mono.timeout` outside vs. inside `retryWhen`), event-loop health, cancellation, and reuse. **Verify:** total p99, pending acquire times, zero zombie work, healthy event loops, and backend arrivals; never raise `responseTimeout` to treat pool queues.

## 31. Case Study D — OkHttp `callTimeout` Spans Redirects and Retries

**Context:** OkHttp configures `connectTimeout=1s`, `readTimeout=2s`, `callTimeout=4s`. Initial GETs receive HTTP 302 redirects from `api.lab.test` to another region whose DNS/TLS adds latency, exhausting 4s overall.

```text
DNS/connect origin A:  600ms
HTTP 302 redirect:     200ms
DNS/connect origin B: 1100ms
Server response B:    1500ms
Body consume:          800ms
Sum (illustrative):   4200ms > callTimeout 4000ms
```

**Conclusion:** One call spans **multiple legs/redirects**, not 4s per connect. Use OkHttp `EventListener`, redirect chains, and resolved remote IPs to pinpoint latency; `retryOnConnectionFailure` (if active) remains capped inside `callTimeout`. **Verify:** trim unnecessary redirects, optimize backends or SLO budgets cleanly, keep TLS checks on, and avoid blindly bumping `connectTimeout` 1s -> 10s.

## 32. Case Study E — Active `RestTemplate` Uses Apache While `Simple` Bean Config Is Ignored

**Context:** A developer sets `SimpleClientHttpRequestFactory#setReadTimeout(3000)` on a new bean, while callers inject another `RestTemplate` wired with `HttpComponentsClientHttpRequestFactory` and Apache HC5 `responseTimeout=30s`. Calls run well past 3s in production.

```text
Application injected RestTemplate:
  requestFactory=HttpComponentsClientHttpRequestFactory
  underlying client=Apache HttpClient 5
  effective response timeout=30s

Newly configured but unused bean:
  SimpleClientHttpRequestFactory readTimeout=3s

Log:
  app call duration > 3s, no client timeout at 3s
```

**Conclusion:** Configuration **never wired into the active transport**, rather than the JVM "ignoring timeouts" or firewalls breaking. Check DI wiring, profiles, named beans, and runtime request factory classes. **Verify:** controlled slow-backend test, version-matched timeouts, bean isolation, and rollback readiness.

## 33. Case Study F — HikariCP 30s Timeout Is Pool Wait, Not Postgres Socket Timeout

**Context:** Logs show `HikariPool - Connection is not available, request timed out after 30000ms`. `nc db:5432` connects cleanly, yet someone asks networking to inspect firewalls.

```text
Hikari maximumPoolSize=10
Hikari connectionTimeout=30000ms
Active connections=10
Idle connections=0
Pending callers=75
DB queries:
  long-running transaction waiting on row lock
No new TCP SYN for the 75 pending requests
```

**Conclusion:** Immediate failure is failing to borrow within 30s; **underlying root cause** is likely transactions/locks pinning all 10 handles. Inspect thread dumps, spans, pool `active/pending/usage duration`, DBA-provided `pg_stat_activity`/lock waits, and transaction logs. **Action:** fix SQL/locks/transaction boundaries or cap concurrency; never raise `connectionTimeout` to 5m or `poolSize` to 500 blindly.

## 34. Case Study G — Copying Timeout Units Literally from PostgreSQL to MySQL

**Context:** Migrating from PostgreSQL to MySQL, `connectTimeout=3` gets copied directly into Connector/J; burst traffic immediately triggers connect timeouts.

| Driver | Property | Typical Unit | Effect of Literal `3` |
|---|---|---|---|
| PostgreSQL pgJDBC | `connectTimeout=3` | Seconds | ~3s TCP connect budget |
| MySQL Connector/J | `connectTimeout=3` | Milliseconds | ~3ms TCP connect budget |

**Conclusion:** Switching drivers while retaining **unitless numeric literals** silently cuts timeouts 1,000x. Verify effective driver class/version/JDBC URL and compare elapsed packet/connect times. Never copy `socketTimeout=5` blindly to MySQL either (turning 5s into 5ms). **Verify:** apply documented units, validate connect p99, auth/TLS, and pool health without using infinite timeouts.

## 35. Case Study H — JDBC `COMMIT` Can Succeed Despite Client Socket Timeout

**Context:** Java runs a payment transaction and stalls awaiting commit confirmation. The network drops after DB commit; the driver throws an I/O `SQLException`, and a retry interceptor runs the whole method again, charging twice.

```text
Attempt 1:
  BEGIN
  INSERT payment id=p-123
  COMMIT   -> server persisted successfully
  ACK lost -> Java I/O timeout

Attempt 2 (automatic retry):
  INSERT new payment id=p-124
  COMMIT   -> duplicate business action
```

**Key insight:** from the client's perspective, commit state is **ambiguous**, not "uncommitted." Retrying non-idempotent code on exceptions causes duplicate side effects. **Fix:** persistent idempotency keys across retries, unique constraints, reconciliation queries, and outbox patterns; never retry unguarded writes. **Verify:** exactly **one business outcome** even under forced response drops in authorized labs.

## 36. Case Study I — gRPC `DEADLINE_EXCEEDED` When Parent Leaves Only 200ms

**Context:** Service A gets a 1s RPC deadline and spends 800ms queueing/querying DB locally before calling Service B. B's stub specifies `withDeadlineAfter(5s)`, yet propagated context narrows downstream budget to **200ms remaining**.

```text
A incoming deadline:       1000ms
A waits queue/DB:           800ms
A -> B remaining budget:    200ms
B normal p99 latency:       350ms
RPC status:                 DEADLINE_EXCEEDED
B receives request:         yes, may still be processing after client expires
```

**Do not conclude:** 200ms TCP timeout or that B needs a 30s deadline. Check end-to-end traces, context deadlines, B arrival/finish times, and cancellation hooks—caller remaining budget **caps** downstream stub timers. **Verify:** shrink A's local wait, reserve downstream budget, cancel abandoned work, and keep zero duplicates.

## 37. Case Study J — Multi-Layer Retries Amplify gRPC `UNAVAILABLE`

**Context:** Read-only `GetPayment` configures gRPC service-config retry (3 attempts). Java wraps a 3-attempt interceptor on top, and the sidecar proxy retries 2x on upstream errors. During backend issues, 200 RPS logical traffic floods backends.

```text
Logical business calls:         200 / second
App-level attempts:              up to 3
gRPC retry attempts per call:    up to 3 including first
Mesh attempts per upstream call: up to 2

Theoretical multiplier: 3 * 3 * 2 = 18
Potential backend attempts: up to 3600/s (before budgets/circuit breaks)
```

Upper-bound illustration only (throttling, cancellation, and deadlines dampen real bursts). **Primary outage shifts from backend down to retry storm**, saturating connections/CPU. **Action:** pick one visible retry owner, bound attempts with backoff + jitter, shed load when down, and guard writes. Verify attempt-to-logical ratio, CPU/queues, p99, and clean recovery.

## 38. Case Study K — LB Idle Timeout Breaks Reused HTTP Sockets

**Context:** Java's HTTP pool reuses keep-alive sockets past 90s idle while the upstream LB drops idle state at 60s. First requests post-idle throw RST/EOF, whereas fresh connections pass cleanly.

| Evidence | Observation |
|---|---|
| DNS/TCP fresh connections | Succeed reliably |
| Failing calls | Strictly on reused idle sockets |
| LB idle timeout | 60s confirmed by owner |
| Client pool keep-alive | Retains sockets idle >60s |
| Packet trace | RST/FIN/EOF upon socket reuse |
| Retries | GET recovers; POST needs idempotency |

**Conclusion:** **Mismatch between client idle reuse and LB idle eviction**, not blanket firewall drops. Correlate socket age, LB logs, close flags, and reuse telemetry. Never fix by blindly retrying all POSTs or inflating connect timeouts; align pool idle eviction/keepalive/pings with balanced budgets.

## 39. Case Study L — JVM DNS Cache Retains Old IP After Failover

**Context:** `api.lab.test` DNS flips from `192.0.2.10` to `192.0.2.11`. `dig` on a bastion sees the new IP, yet long-running Java Pods time out reaching the old IP while freshly restarted Pods succeed.

```text
Bastion DNS:
  api.lab.test -> 192.0.2.11

Affected Java process:
  cached resolution -> 192.0.2.10
  tries TCP -> SYN timeout

New Java process:
  resolves -> 192.0.2.11
  TCP/TLS/HTTP 200
```

**Conclusion:** Good basis to suspect **stale Java/resolver caching** if confirmed via actual remote IPs, cache settings, security properties, and failover timestamps. Fresh `dig` alone proves nothing about the JVM. Check custom Netty/JDK resolver behavior and `networkaddress.cache.ttl`. **Action:** tune TTLs, connection lifecycles, and failover policies safely without setting TTL=0 fleet-wide.

## 40. Case Study M — TLS Trust Failure Masked by Retries as Generic Timeout

**Context:** Downstream rotates an intermediate CA. Java's truststore omits the new chain so attempts fail with `SSLHandshakeException: PKIX path building failed`, yet an outer 5-attempt retry wrapper burns 10s and throws a generic `TimeoutException`.

```text
Attempt 1: TCP handshake OK -> TLS certificate verify failed
Attempt 2: TCP handshake OK -> TLS verify failed
...
Attempt 5: same SSLHandshakeException
Outer TimeLimiter: total 10s -> generic TimeoutException
```

**Conclusion:** TLS cert/trust mismatch is **deterministic**; retries never fix an untrusted CA. Preserve per-attempt nested causes in logs rather than surfacing only the outer timeout. Never use `trustAll`/`HostnameVerifier -> true`/`curl -k`. **Verify:** inspect peer certs/SNI/SAN/truststore from the real JVM while confirming untrusted peers still reject.

## 41. Case Study N — JDBC Query Timeout Differs from TCP Socket Read Timeout

**Context:** PostgreSQL blocks on a row lock for 12s. Java sets `Statement.setQueryTimeout(3)` and pgJDBC `socketTimeout=30`. At ~3s the caller gets SQLSTATE `57014` via driver query cancel / DB timeout, while the TCP socket remains intact.

```text
TCP:
  Established to PostgreSQL :5432

DB:
  Query waiting for lock
  Driver cancel / server query timeout at ~3s
  SQLSTATE 57014

JDBC socketTimeout=30s:
  Not the timer that caused this 3s query cancellation
```

**Conclusion:** SQL statement/lock budget triggered, not a TCP network drop. Work with DBAs on `pg_stat_activity`, locks, `statement_timeout`, and cancel semantics instead of inflating Hikari pools or opening SGs. Validate connection/transaction health after cancel exceptions.

## 42. Case Study O — Raising Timeouts Deepens Thread and Pool Exhaustion

**Context:** A Java server has 200 workers. Downstream p99 jumps from 500ms to 8s; engineers raise read timeout 2s -> 30s while keeping 3 retries and pool max 30. Pending queues swell, JVM memory and active connections climb, and upstream gateways return 504s.

| Metric | Before | After Raising Timeout |
|---|---|---:|
| Downstream service p99 latency | 8s | 8s (root cause unfixed) |
| Java worker occupied duration | ~2s per failed call | Up to ~30s |
| Pool pending | Moderate | Very high |
| App throughput | Reduced | Drops further |
| End-to-end errors | Fast timeouts | Gateway 504s + queue exhaustion |

Illustrative comparison (**not live measurements**). **Operational fault is overload/queueing**, never fixed by larger timeouts. Capture throughput, queues, pool active/pending, downstream saturation, retry amplification, and failing stages; add backpressure, circuit breaking, and concurrency limits while fixing the bottleneck. Verify improvements in p99/error rates without retry storms—never celebrate "fewer `SocketTimeoutException`s" alone.

## 43. Thirty Misconceptions to Avoid When Inspecting Java Timeouts and Retries

1. **"1s connect timeout means the whole request finishes within 1s."** Usually bounds only new TCP socket establishment.
2. **"Zero SYNs mean no request failed."** Callers may wait in pools, reuse sockets, or captures missed the right interface.
3. **"3s socket read timeout caps total download at 3s."** Many stacks reset on each chunk/read event.
4. **"Increasing connect timeout fixes read timeouts."** Two entirely separate phases.
5. **"HTTP 504 and Java `HttpTimeoutException` are identical."** 504 is a received HTTP reply; the exception often means no reply arrived.
6. **"HTTP 403 proves a firewall blocked TCP."** You reached an HTTP responder; inspect AuthZ/WAF/app rules.
7. **"`RestTemplate` always uses the same request factory."** DI wiring and actual transport beans dictate behavior.
8. **"Apache HC 4/5 and Reactor Netty share identical read timeouts."** APIs, semantics, and versions diverge.
9. **"Feign always auto-retries `IOException`."** Depends on Feign core vs. Spring Cloud OpenFeign and injected `Retryer` beans.
10. **"Hikari `connectionTimeout` is a TCP connect timeout."** It bounds waiting to borrow from the pool.
11. **"Hikari `maxLifetime=30 min` caps SQL queries at 30 minutes."** It bounds pooled socket age.
12. **"Larger pools always cut timeouts."** Oversized pools overload databases and worsen lock contention.
13. **"Every `Connection.close()` sends a TCP FIN."** Pools usually reclaim logical handles without closing physical TCP.
14. **"JDBC `connectTimeout=3` always means 3 seconds."** `pgJDBC` and MySQL Connector/J use different units.
15. **"`Statement.setQueryTimeout(3)` hard-kills sockets at exactly 3s."** Cancel mechanics vary widely across drivers/DBs.
16. **"Transaction timeouts equal socket timeouts."** Framework/DB transactions and TCP sockets are separate layers.
17. **"SQLSTATE `08` means uncommitted, so retry `INSERT`."** Commit status may be ambiguous.
18. **"SQLSTATE `40001` allows replaying external side effects."** Non-DB actions still require dedicated idempotency.
19. **"Client timeout proves the server never got the request."** Servers frequently commit before responses drop.
20. **"Three retries means three attempts total."** `maxRetries` vs. `maxAttempts` differ by one.
21. **"Retrying POST/payment calls after timeout is safe."** Requires idempotency keys or reconciliation first.
22. **"Backoff works fine without jitter."** Synchronized clients cause thundering herds.
23. **"App retries and service-mesh retries are independent."** They multiply attempts and share deadlines.
24. **"gRPC `DEADLINE_EXCEEDED` proves TCP connect timed out."** Deadlines expire in queues or slow servers too.
25. **"gRPC `UNAVAILABLE` makes every RPC safe to retry."** Method idempotency and server execution state decide.
26. **"`waitForReady` guarantees RPC success."** It waits for channel readiness yet still demands a deadline.
27. **"gRPC keepalive acts as a request deadline."** Transport liveness differs from business RPC budgets.
28. **"Bastion `dig` showing a new IP means JVM caches updated."** Resolvers, caches, and source environments differ.
29. **"Just disable hostname verification on TLS trust errors."** Hides real bugs and opens MITM exposure.
30. **"Fewer `SocketTimeoutException`s means healthier users."** Inflated timers frequently raise queues, 504s, and duplicate writes.

## 44. Twenty-Five Practice Exercises with Answers

**Exercise 1.** JDK `HttpClient` sets `connectTimeout=1s` and `HttpRequest.timeout=3s`. Over a reused socket, requests fail at 3s. Will raising `connectTimeout` to 10s help?

*Answer:* Unfounded; `connectTimeout` applies only to new connections while this socket was reused. Inspect request/response timings and backend processing.

**Exercise 2.** How do `HttpConnectTimeoutException` and `HttpTimeoutException` differ?

*Answer:* `HttpConnectTimeoutException` signals connect-phase expiration (subclass of `HttpTimeoutException`); general request timeouts do not imply connect failure.

**Exercise 3.** Apache HC4 configures `connectionRequestTimeout=1000`, `connectTimeout=1500`, `socketTimeout=3000`. Which timer bounds pool borrowing?

*Answer:* `connectionRequestTimeout`, distinct from TCP connect or total call duration.

**Exercise 4.** Apache HC5 shows `leased=max`, `pending=70`, zero new SYNs. Where do you check first?

*Answer:* Pool acquisition, slow responses, leaks, and unclosed response bodies—not firewall rules.

**Exercise 5.** OkHttp uses `readTimeout=2s`, `callTimeout=5s`; backend streams one chunk every 1s for 7s. Can it fail at 5s?

*Answer:* Yes, if `callTimeout` spans body consumption in your version; individual reads stay under 2s yet the overall call budget expires.

**Exercise 6.** Does WebClient `source.timeout(2s).retry(2)` guarantee completion within 2s?

*Answer:* No. `timeout` placed before `retry` applies per resubscription/attempt, multiplying elapsed time; place an outer budget cleanly.

**Exercise 7.** How does `source.retry(2).timeout(4s)` differ from Exercise 6?

*Answer:* Outer `timeout` bounds the whole retry pipeline per signal/stream semantics. Still verify idempotency and backoff.

**Exercise 8.** A developer configures `SimpleClientHttpRequestFactory` timeout=3s, yet the app's injected `RestTemplate` uses Apache `HttpComponents` timeout=30s. Root cause?

*Answer:* Config never applied to the injected bean/request factory; inspect DI wiring and active runtime clients.

**Exercise 9.** Do PostgreSQL `connectTimeout=3` and MySQL `connectTimeout=3` share the same limit?

*Answer:* No. `pgJDBC` typically uses seconds while Connector/J uses milliseconds; check exact driver versions.

**Exercise 10.** Does Hikari `Connection is not available, request timed out after 30000ms` prove a 30s TCP connect timeout?

*Answer:* No. That is a pool borrow timeout; inspect `active/idle/pending` and driver creation logs.

**Exercise 11.** What is Hikari `maxLifetime=1800000`?

*Answer:* Pooled physical connection maximum age policy (ms) for lifecycle retirement, not a query timeout.

**Exercise 12.** `Statement.setQueryTimeout(2)`, JDBC `socketTimeout=30`, query aborts at 2s. Contradiction?

*Answer:* No. SQL query cancellation and socket read timeout are distinct layers.

**Exercise 13.** What does PostgreSQL SQLSTATE `57014` normally signify?

*Answer:* Query canceled (often `statement_timeout` or client/driver cancel)—never jump to firewall drops.

**Exercise 14.** A write transaction ran `COMMIT`, response dropped, and JDBC threw `IOException`. Is retrying the raw `INSERT` safe?

*Answer:* No. Server commit state is ambiguous; enforce idempotency keys, unique constraints, and reconciliation.

**Exercise 15.** At what scope can SQLSTATE `40001` safely retry?

*Answer:* The **entire rolled-back transaction** when business-idempotent, bounded, and guarding external side effects.

**Exercise 16.** gRPC fails with `DEADLINE_EXCEEDED` at 200ms despite stub setting 5s because parent left 200ms. Where do you check first?

*Answer:* Deadline propagation, remaining caller budget, and upstream queueing rather than TCP connect timeouts.

**Exercise 17.** Does `withWaitForReady()` replace `withDeadlineAfter(...)`?

*Answer:* No. `waitForReady` queues waiting for channel readiness and still requires a strict deadline to bound resources.

**Exercise 18.** gRPC service config `maxAttempts=3` paired with 3 app-level retries yields at most how many backend attempts without other hops?

*Answer:* Up to 9 attempts per logical call prior to throttling, cancellation, and deadlines.

**Exercise 19.** Does gRPC `UNAVAILABLE` on `CreatePayment` justify automatic retry?

*Answer:* No. Verify idempotency keys/method safety and reconcile whether the server committed before losing the reply.

**Exercise 20.** Bastion `dig` shows a new IP while the JVM still opens sockets to the old IP. Hypotheses?

*Answer:* Stale Java/custom DNS cache, connection pooling reuse, or proxy caching; verify actual remote IPs, cache TTLs, and runtime contexts.

**Exercise 21.** Java throws `SSLHandshakeException: PKIX path building failed`. Will raising read timeout 3s -> 30s fix it?

*Answer:* No. Verify trust chains, issuers, active JVM truststores, SNI/SAN, and the exact TLS hop.

**Exercise 22.** Reused client sockets hit RST after 90s idle while LB timeout is 60s and fresh connects work. Focus?

*Answer:* Mismatch between client pool idle reuse and LB idle eviction, keepalive/ping settings, and idempotent retry safety—not blanket firewall blocks.

**Exercise 23.** Reactive `Mono.timeout` fires while `pool pending=100` with zero outbound SYNs. Where did the call time out?

*Answer:* Caller overall reactive deadline spent inside pool acquisition queues; check timelines, pool metrics, and cancellation.

**Exercise 24.** HTTP caller times out at 2s while JDBC SQL keeps running for 30s. Risks and checks?

*Answer:* Zombie work pinning DB connections and growing pool queues; measure cancellation propagation, DB active queries, handle releases, and queues.

**Exercise 25.** After raising read timeout 2s -> 30s, user p99 worsens and 504s climb. Initial conclusion?

*Answer:* Prolonged thread/pool/queue occupancy likely worsened overload. Inspect end-to-end pipelines and retry amplification rather than raising timers further.

### 44.1. Synthesis Exercise: Three Similar-Sounding Timeouts

```text
HTTP client pool lease: 1000ms
TCP connect:            1500ms
HTTP response timeout:  3000ms
Application budget:     2500ms
Backend processing:     5000ms
```

*Question:* If the caller waits 800ms in pool, reuses a connection, and the backend takes 5s, which timer likely expires first?

*Answer:* If the 2.5s app budget covers the overall call, it likely fires before the 3s response timeout and 5s backend completion. Exact exception type depends on timer wiring and implementation; `connectTimeout` does not run on reused sockets.

### 44.2. Synthesis Exercise: Payment Retry After Dropped Response

A gRPC `CreatePayment` resets right after server commit, returning `UNAVAILABLE` to the client. App logic runs 3 retries without idempotency keys. Can you claim "retries improved availability"?

*Answer:* No. The server likely committed, turning retries into duplicate payments. Halt unguarded write replays immediately, reconcile status by business ID, implement idempotency keys/reconciliation, and limit automatic retries strictly to proven-safe operations.

## 45. Re-Verifiable Timeout & Retry Incident Report Template

Figures below are **simulated** to model sound reasoning, not from a live system. Record **actual error codes**, clock start/end boundaries, active library verification steps, and whether the server executed the business mutation.

| Field | Example Scenario |
|---|---|
| Incident ID / owner | `INC-JAVA-NET-011`, Checkout + Platform + DB |
| Time / UTC | `2026-12-08T03:10:15Z` to `03:20:00Z` |
| Source / JVM | Pod `checkout-abc`, Java 21 LTS, namespace `shop` |
| HTTP client | Spring `WebClient` + Reactor Netty, artifact version confirmed |
| JDBC | HikariCP + PostgreSQL JDBC, versions noted |
| gRPC | `grpc-java` over Netty channel, exact method & version |
| Business operation | `GET /orders/123`; read-only |
| Remote route | `orders.shop.svc.cluster.local:8080` -> selected endpoint Pod |
| DNS / remote IP | Source process A/AAAA, exact failing remote IP |
| Client timeout | Outer `Mono.timeout(2s)` around publisher |
| HTTP transport config | Reactor Netty `responseTimeout=3s`; `connectTimeout=1.5s` |
| Pool config | Max 50, `pendingAcquireTimeout=1s` |
| Downstream Hikari config | `MaxPoolSize=20`, `connectionTimeout=2s` |
| Error | `java.util.concurrent.TimeoutException` from outer Reactor operator |
| Cause chain | No `ConnectException`/`SSLHandshakeException` on this attempt |
| Client timeline | Pending 1.8s, channel borrow finishes 1.8s; timeout at 2.0s |
| Attempts | 1 attempt; zero gRPC/HTTP proxy retries on this call |
| TCP packet trace | No fresh SYN due to reuse or pre-send abort |
| Server access logs | Request ID absent at backend in window |
| Source pool metrics | Pending surging, `active=max`, `idle=0` |
| Server metrics | Healthy for received traffic; network drop unproven |
| Observation | Caller exhausted reactive budget waiting in pool |
| Deprioritized hypotheses | Route/firewall/TLS, given zero failing connect attempts |
| Scoped root cause | Client-side connection acquisition / queue pressure |
| Missing | Why 50 handles stay held (slow upstream vs. leak) |
| Proposed change | Owner audits body release, concurrency/backpressure, and downstream p99 |
| Security constraint | No bearer tokens logged; TLS validation intact |
| Rollback | Tight scoped change; revert if p99/5xx degrade |
| Post-change verify | Acquire latency, total p99, retries, zero duplicate writes |

### 45.1. Sound Evidence-Based Conclusion Example

> "Between 03:10–03:20Z, Pod `checkout-abc` running Spring `WebClient`/Reactor Netty threw `TimeoutException` near 2s matching outer `Mono.timeout(2s)`. Pool pending hit 80, active connections maxed at 50, `idle=0`; attempt traces show most time elapsed before receiving response headers, while backends saw zero request IDs for failing calls. Pre-existing open connections to the same downstream succeeded. **For inspected calls, signals align with client-side pool acquisition/queue pressure rather than DNS/TCP connect timeouts.** Insufficient evidence yet to explain why 50 handles stayed leased; audit response body lifecycles, slow consumers, downstream p99, and cancellation before changing connect/read timeouts or retries."

If all you have is "`TimeoutException` after 2s" **without pool metrics, traces, or remote endpoints**, write "**stage undetermined**" and list required telemetry instead of inventing pool conclusions.

### 45.2. Report Snippet for Ambiguous JDBC Commit

> "Java sent a payment transaction and caught an I/O error awaiting `COMMIT` acknowledgment. DB server logs show the transaction ID committed, while the caller never received confirmation. **Do not retry create-payment non-idempotently**; query status via idempotency key/unique business ID before proceeding. Required evidence includes DB transaction ID, WAL/transaction state per DBA, and correlated trace IDs (excluding card/account numbers or SQL secrets)."

Never run "the same `INSERT` again" in production as a connectivity check.

### 45.3. Handoff Template for Service Owners and Network Teams

```text
INCIDENT_ID:          <id>
TIME_UTC:             <event time range and clock sync>
SOURCE:               <pod/process/JDK version/namespace>
BUSINESS_OPERATION:   <method/path/RPC/SQL class; redacted>
CLIENT_LIBRARY:       <JDK/HC4/HC5/OkHttp/WebClient/JDBC driver/grpc-java>
CLIENT_VERSION:       <dependency and runtime class>
CONNECTOR_FACTORY:    <Spring request factory / HTTP transport / DB pool>
DESTINATION:          <FQDN, resolved IP, port, IPv4/IPv6, proxy hop>
TIMEOUTS:             <property name=value UNIT and scope>
RETRIES:              <library/middleware owners, max attempts, jitter>
TOTAL_BUDGET:         <deadline inherited + remaining budget>
ATTEMPT_TIMELINE:     <queue, pool, DNS, connect, TLS, write, TTFB, body>
ERROR:                <exception FQCN, nested cause, HTTP/gRPC/SQL code>
SOURCE_NETWORK:       <route/socket state, trace, PCAP refs if permitted>
POOL_METRICS:         <leased/idle/pending; acquisition p99>
DESTINATION_LOG:      <request ID and actual operation outcome>
SECURITY_POLICY:      <TLS/authn/authz requirements>
OBSERVATION:          <facts vs inferences>
UNCERTAINTY:          <what was not captured>
PROPOSED_CHANGE:      <owner, approval, rollback>
REGRESSION:           <latency/errors/attempts and business idempotency>
```

**Security:** Never share raw `Authorization`/`Cookie` headers, DB passwords, pool credentials, JWTs, PII, payment payloads, private keys, or sensitive thread/heap dumps in public tickets. Preserve source/dest/5-tuple relationships inside access-controlled incident logs while keeping external reports properly sanitized.

### 45.4. Regression Matrix After Adjusting Timeouts/Retries

| Check | Expected Outcome |
|---|---|
| Successful fast-backend call | Zero p50/p99 regression from new config |
| Slow-but-permitted backend | Honors SLO timeouts without leaking threads/sockets |
| Totally unavailable upstream | Bounded retries, working backoff/circuit breakers, zero storm |
| Pre-send failure | Retries cleanly if safe and within budget |
| Dropped reply after server commit | Zero duplicate business mutations |
| DNS A/AAAA endpoint change | Re-resolves/reconnects cleanly without DNS floods |
| Deterministic TLS cert/trust fault | Stops immediately without futile retries or disabled verify |
| HTTP 429/503 | Honors policy/`Retry-After` within deadline |
| Saturated JDBC pool | Pending/acquire metrics visible without overloading DB |
| DB lock/deadlock | Cancels queries cleanly and retries whole tx only when safe |
| gRPC `DEADLINE_EXCEEDED` | Respects parent/child deadlines and cleans up canceled work |
| Service mesh + Java retries | Total attempts per logical call strictly bounded |
| Unauthorized source | Firewalls/`NetworkPolicy`/AuthZ still block as designed |
| Rollout / rollback | Old vs. new replica metrics isolated; rollback verified |

## 46. Final Checklist and Summary

- [ ] Lock down **logical operation, source/JVM, target hostname/IP, port, protocol, UTC, and trace ID** before editing configs.
- [ ] Verify runtime **JDK, HTTP/JDBC/gRPC libraries/versions**, Spring `RequestFactory`/connector, and real pool/driver classes.
- [ ] Record **effective value + unit + scope** for every timer along with override/Bean/config sources.
- [ ] Separate **pool acquisition** from DNS, TCP connect, TLS handshake, and response read.
- [ ] Separate **per-read/response timeout** from **end-to-end call deadlines**.
- [ ] Verify **fresh vs. reused connections**, HTTP/1.1 vs. HTTP/2 multiplexing, and proxy/LB/mesh paths.
- [ ] Never equate `HttpTimeoutException` with TCP timeouts lacking SYN/timing evidence.
- [ ] Inspect **nested exception causes**, HTTP codes, gRPC codes, SQLSTATEs, and DB logs at the proper layer.
- [ ] On JDK `HttpClient`, separate `HttpClient.connectTimeout` from `HttpRequest.timeout`.
- [ ] On Apache HC4/HC5, separate `connectionRequestTimeout`, `connectTimeout`, and `socketTimeout`/`responseTimeout` per version.
- [ ] On OkHttp, audit `callTimeout`, `readTimeout`, `writeTimeout`, `connectTimeout`, and built-in retry rules.
- [ ] On `RestTemplate`, inspect the **actually injected factory bean** and transport rather than unreferenced beans.
- [ ] On `WebClient`, inspect Reactor Netty `pendingAcquireTimeout`, TCP connect, `responseTimeout`, and `Mono.timeout`/`retryWhen` ordering.
- [ ] On Feign/Resilience4j, trace retry/`TimeLimiter`/circuit/bulkhead owners and feature flags/beans.
- [ ] Check DNS from the **exact process/source**, Java cache/security properties, and resolved A/AAAA IPs.
- [ ] Separate HTTPS origin/proxy/mesh TLS hops and cert SAN/SNI/trust on `SSLException`.
- [ ] On HikariCP, track `active/idle/pending`, borrow latency, hold durations, and validation/creation errors.
- [ ] On pgJDBC/MySQL, verify **seconds vs. milliseconds** before copying connection string properties.
- [ ] On JDBC, distinguish statement timeouts, driver `socketTimeout`, `networkTimeout`, transaction, and DB lock timeouts.
- [ ] On SQL writes, treat **ambiguous commit state** carefully and require idempotency before retrying.
- [ ] On gRPC, trace inherited/remaining deadlines, channel states, `waitForReady`, and per-method retry configs.
- [ ] Refuse to retry arbitrary `UNAVAILABLE`, `DEADLINE_EXCEEDED`, HTTP 5xx, or SQL errors on side-effecting operations.
- [ ] Audit retry layers across client libraries, service mesh, LBs, interceptors, and app code to stop **retry amplification**.
- [ ] Ensure retries enforce max attempts, backoff, jitter, remaining budget, cancellation cleanup, and overload guards.
- [ ] Correlate server request IDs/DB transaction outcomes—never assume a timeout meant zero server execution.
- [ ] When zero new SYNs appear, inspect pool queues and HTTP/2 reuse before blaming networking.
- [ ] When TCP packets are clean yet TLS/HTTP/SQL fails, pivot to the exact higher layer.
- [ ] Keep debug logs, PCAPs, `jcmd`/`JFR` strictly authorized, scope-limited, overhead-checked, and retention-bound.
- [ ] Strip private keys, tokens, passwords, SQL parameters, and sensitive payloads from all logs.
- [ ] Measure **p95/p99, attempts/logical call, queues, pools, DB load, and user-facing SLOs**.
- [ ] Never inflate timeouts or max pools solely to silence exceptions without modeling throughput/backpressure.
- [ ] Ground incident reports in **observed -> hypothesis -> evidence -> qualified verdict -> owner/rollback**.
- [ ] Verify post-change behavior across fast/slow backends, unavailable downstreams, TLS rejections, budgets, denied sources, zero duplicate writes, and zero retry storms.

### Key Takeaways

**No single "Java timeout" governs all HTTP clients, JDBC pools, and gRPC channels.** The exact word `connectionTimeout` means **pool wait** in HikariCP yet **TCP connect** in HTTP clients/drivers—with differing **units and scopes**. `readTimeout` does not necessarily bound total call duration. gRPC uses **deadlines** carrying inherited remaining budgets. Retries create new execution attempts capable of duplicating side effects, never acting as free timeout extensions.

A trustworthy diagnostic flow runs: **identify live library/version/Bean -> verify effective timeouts/retries and units -> measure each hop (pool, DNS, TCP, TLS, write/read, backend) -> correlate logs/traces/PCAPs -> confirm server outcome -> tune budgets/retries around idempotency and SLOs -> re-verify latency, load, security, and zero duplicate writes**. Never guess network or timeout fixes before confirming **which clock expired first and how far the real request progressed**.
