# Distinguishing DNS, Pool Acquire, Connect, and TLS Handshake Timeouts

## 1. Why Must We Distinguish Four Types of Timeouts?

Suppose an Orders application sends `GET https://inventory.example.com/v1/stocks/SKU-42`. After three seconds without a result, the log only records: `Inventory request timeout`. This message **is not enough to know where the request ran into a problem**.

An HTTP call may have to wait on:

1. **DNS:** resolving the hostname into an appropriate address.
2. **Pool acquire:** requesting a connection from the pool or waiting for permission to create/use a connection.
3. **TCP connect:** establishing a TCP connection to the server or proxy IP:port.
4. **TLS handshake:** negotiating TLS, verifying certificates, and establishing encryption keys for HTTPS.

After those four phases, the client still has to send the request, wait for response headers, read the body, and close/return the connection. An already-open HTTP connection can **skip most of the connection stages**; another request might get stuck in the pool before any packet ever reaches the server.

This lesson belongs to the **Timeouts and Cancellation** chapter in the **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`** module, with the broader goal of designing reliable HTTP clients for service integration: URIs, headers, methods, authentication, responses, timeouts, retries, connection management, observability, and abnormal network testing. The direct topic is **distinguishing DNS, pool acquire, connect, and TLS handshake timeouts**.

After this lesson, you will be able to:

- Identify the exact slow stage instead of lumping every failure into "HTTP timeout".
- Understand which timeouts apply when reusing a connection and which only occur when creating a new connection.
- Configure the corresponding limits in **Apache HttpClient 5 Classic**, **Reactor Netty/WebClient**, and recognize the configuration limits of **JDK HttpClient**.
- Design an **overall call deadline**, coordinating cancellation, retries, and idempotency.
- Observe network phases and distinguish pre-HTTP-response errors from gateway-returned `502/503/504`.
- Build tests that isolate slow DNS, pool exhaustion, hung connects, and incomplete TLS handshakes.

> **Version and Scope:** Java examples target Java 17+, Apache HttpClient 5.2+ Classic, and Spring Framework 6.x/WebClient with a compatible Reactor Netty. Some timer/connection manager APIs vary by version. Do not apply Apache HttpClient 4.x code verbatim to 5.x; verify your project's dependency/version during implementation.

## 2. Lifecycle Diagram and Where Timeouts Can Take Effect

```mermaid
flowchart TD
    A["Application starts HTTP operation"] --> B["Select route, proxy, connection manager"]
    B --> C["Wait to acquire connection from pool"]
    C --> D{"Reusable connection available?"}
    D -->|Yes| H["Send HTTP request"]
    D -->|No: must create new| E["DNS resolution if needed"]
    E --> F["TCP connect to endpoint / proxy"]
    F --> G["TLS handshake if HTTPS"]
    G --> H
    H --> I["Wait for response headers"]
    I --> J["Read / consume response body"]
    J --> K["Close response, release/reuse connection"]
```

**This is a conceptual diagram, not an absolute order applicable to every implementation.** In some clients, DNS may happen before the pool decides the route; in other stacks, the pool selects a connection first and the resolver is only invoked when a new connection needs to be opened. Proxies, HTTP/2, TLS session resumption, multiple IP addresses, and async connection management also change where events fire.

| Scope | What is being waited on? | When can it be skipped? | Common symptoms |
| --- | --- | --- | --- |
| **DNS resolution timeout** | Can an IP address be obtained from the domain name? | IP is cached, direct address is used, or proxy resolves it | Hostname lookup takes very long, no TCP connect yet |
| **Pool acquire timeout** | Can a connection/slot be obtained from the manager? | No pool is used or pool has capacity immediately available | Pending queue grows, server sees no request |
| **TCP connect timeout** | Does the TCP handshake to IP:port complete? | Connection is already reused | Cannot complete TCP handshake, no HTTP response |
| **TLS handshake timeout** | Do TLS negotiation and required verification finish? | TLS connection is already open and reused, or plain HTTP | TCP is open but no valid HTTP request sent yet |

**No single timeout in this table automatically guarantees the entire business operation finishes on time.** Per-phase timeouts and an overall deadline solve two different questions.

## 3. Quick Cross-Reference Table: Do Not Misuse Timeout Names

| Question | Common name | Stack example |
| --- | --- | --- |
| How long to wait at most for a DNS query? | DNS query/resolve timeout | Reactor Netty DNS resolver `queryTimeout`, if resolver is configured |
| How long to wait at most to borrow a connection from the pool? | Pool acquire/lease timeout | Reactor Netty `pendingAcquireTimeout`; Apache `connectionRequestTimeout` |
| How long to wait at most for TCP connect to an address? | Connect timeout | Netty `CONNECT_TIMEOUT_MILLIS`; Apache `ConnectionConfig.connectTimeout` |
| How long to wait at most for a TLS handshake? | TLS/SSL handshake timeout | Reactor Netty `handshakeTimeout`; Apache 5 `TlsConfig.handshakeTimeout` on supported stacks |
| How long to wait for response/read I/O? | Response/read/socket timeout | Reactor Netty `responseTimeout`; Apache `responseTimeout`/`socketTimeout` |
| How long is the entire operation allowed to take? | Overall deadline/call timeout | Application-level policy; some libraries have request/call timeouts whose scope must be verified |

**The single word "connect" can cover many things in high-level logs**, but at the TCP and TLS layers, **completing TCP connect does not mean an HTTPS session is ready**. To diagnose accurately, you must inspect each event and the specific transport configuration.

## 4. DNS Resolution: What Is Actually Being Waited On?

When an application connects to `inventory.example.com`, the system may need to find an IPv4/IPv6 address. The resolver may have to query a DNS server, use a cache, apply record TTLs, or return results from OS configuration.

```mermaid
sequenceDiagram
    participant C as HTTP Client
    participant R as Resolver/cache
    participant D as DNS server
    C->>R: resolve(inventory.example.com)
    alt Cache hit
        R-->>C: IP from cache
    else Needs DNS lookup
        R->>D: A / AAAA query
        D-->>R: IP or error/timeout
        R-->>C: Resolve result
    end
    Note over C: Only with an IP can TCP connect be attempted
```

**DNS timeout** aims to bound the time spent waiting on a resolve/query operation according to the resolver's mechanism. It differs from TCP connect timeout in that **no specific address is known yet to establish a TCP connection**.

Things to understand:

- DNS queries over UDP/TCP may involve retries, multiple nameservers, and multiple records. A `queryTimeout` value is not necessarily an **absolute deadline** for every resolver variant.
- **DNS cache** can make the first call slow while subsequent calls are fast. Cache TTL, negative caching, and OS/JVM resolvers differ across stacks.
- A hostname can have multiple A/AAAA records: after resolving, the client may try **multiple TCP connect attempts**. A single-attempt timeout does not automatically bound the total time spent trying all addresses.
- If the HTTP client uses a **forward proxy**, the upstream domain name may be resolved by the proxy instead of the client; where DNS occurs depends on proxy mode and configuration.
- Successful DNS **does not mean the server is ready**: the IP may not have the port open, may be unreachable, or the TLS certificate may not match.

### 4.1. Why connectTimeout Does Not Guarantee a DNS Deadline

Not every HTTP library applies `connectTimeout` to the DNS resolver system. For example, a socket-opening API might invoke the resolver before setting a socket connect timeout. When a resolver relies on blocking OS mechanisms, **cancelling the resolve** can have limitations.

**Do not measure DNS time by subtracting connect time from total elapsed time and jumping to a conclusion**: a request may also have waited on the pool, TLS, a proxy, or a queue. Per-stage events/timers or a resolver test double are needed to measure accurately.

## 5. DNS: Caching, IP Changes, and Multiple Connection Paths

Slow DNS is not only caused by an unresponsive DNS server. It also involves **where and for how long the system caches records**.

| Scenario | Possible behavior | Risk if misconfigured |
| --- | --- | --- |
| Positive cache hit | No new DNS query needed | Holds stale IP longer than failover policy allows |
| Negative cache hit | Resolution error may return very quickly | Temporarily fails to see a newly restored record |
| DNS returns multiple A/AAAA | Client tries IPv6/IPv4 or multiple IPs per policy | Total connect time exceeds single-attempt timeout |
| Upstream uses DNS-based load balancing | IP changes according to TTL | Pool/reuse still connects to old IP while connections stay alive |
| Proxy resolves upstream | Client only resolves proxy | Misattributes error to local DNS of target |
| Service discovery replaces DNS | Resolver/registry provides endpoint addresses | Timeout policy must account for discovery as well |

**DNS TTL is not connection pool TTL.** An expired DNS cache entry may cause the hostname to be re-resolved when opening a new connection, but an existing TLS connection reused from the pool **is not automatically closed just because a DNS record changed**.

### 5.1. How to Test Slow DNS

Prefer a **controlled mock resolver** or dedicated DNS test service; do not use an arbitrary Internet domain and wait for timeouts because operating systems cache differently. Verify:

1. Is the resolver actually invoked when no reusable connection exists?
2. Is the delay in A, AAAA, retries, or a specific nameserver?
3. Which **DNS timeout or overall deadline** bounds the HTTP request?
4. Does cancelling the operation stop resource consumption, or is a blocking resolver call left behind?
5. Is the TCP connect attempt count equal to 0 when no IP has been obtained?

## 6. Pool Acquire: Waiting for Permission to Use a Connection

A connection pool retains eligible connections for reuse and caps the number of usable connections. When all connections for a route are leased or there is no capacity to open new ones, new requests may enter a wait queue.

```mermaid
flowchart TD
    A["Request A"] --> P["Connection pool"]
    B["Request B"] --> P
    C["Request C"] --> P
    P --> L["Leased / in use"]
    P --> V["Available / reusable"]
    P --> W["Pending / waiting to acquire"]
    W -.-> T["Pool acquire timeout"]
    L --> S["Upstream / response body"]
    S --> R["Consume or close response"]
    R --> V
```

**Pool acquire timeout** measures how long a request must **wait for the connection manager to allocate a resource** under its policy. It does not describe TCP connect and does not prove the upstream received the request.

For example, a pool limits `maxConnPerRoute = 2`, and two connections are currently occupied by unfinished response bodies. A third request waits at most `700 ms` to lease a connection. If no connection frees up, it can fail **without any new DNS resolution, any new TCP connect, or sending any HTTP request**.

### 6.1. Can Pool Acquire Happen Before or After Resolve?

Depending on the implementation, a pool manages connections by **determined route/key** or additional criteria, while DNS may be performed when a connection needs to be created. Therefore, you should not hardcode an event order stating "DNS always precedes acquire" or "acquire always precedes DNS".

What must be distinguished is the **nature of the work**:

- Pool acquire waits for **resources inside the client/connection manager**.
- DNS waits for **name resolution**.
- TCP connect waits for a **network connection to the endpoint**.
- TLS handshake waits for **secure channel negotiation**.

### 6.2. Pool Acquire Timeout Is Not a Rate Limiter

`maxConnPerRoute = 20` does not mean the upstream only receives 20 requests/second. A connection can serve many sequential requests, and HTTP/2 can multiplex many streams over one connection. To enforce a quota of 100 requests/second, you need a **rate limiter** or another admission control mechanism.

## 7. Why Does a Pool Stall Even When the Server Is Not Slow?

One major reason is that the **response/body is not consumed or closed** according to contract.

| Cause | Symptom | How to check |
| --- | --- | --- |
| Response stream kept open | High `leased`, rising `pending` | Audit success/error/cancel branches |
| Concurrency exceeds capacity | Many callers on the same route | Measure in-flight requests and actual demand |
| Long-running streaming body | Connections held for a long time | Stream duration and workload partitioning |
| Upstream trickle-feeds bytes | Read does not time out, but request drags on | Overall deadline, slow-call metrics |
| Unbounded retries | Multiple attempts contend for the pool | Count attempts at client/gateway |
| One hot route starves total pool | Other routes also struggle to acquire | Per-route quotas, pool isolation/bulkheads |
| New HTTP client created per request | Loses connection reuse, high overhead | Singleton lifecycle, proper shutdown |

### 7.1. Returning Connections Properly

In Apache HttpClient 5 Classic, prefer a response handler or closing the response via the appropriate API. With Spring `RestClient` and `RestTemplate`, let the framework handle normal lifecycle management, ensuring interceptors do not **swallow or retain streams** outside contract.

With `WebClient`, you must **subscribe and consume or release the body properly**, especially when using `exchangeToMono()`/`exchangeToFlux()` or handling `DataBuffer`. Cancellation must be paired with resource release testing.

**Do not increase the pool limit indefinitely when seeing acquire timeouts.** If a leak is unfixed, raising capacity only delays resource exhaustion and can overload the upstream beyond its capacity.

## 8. TCP Connect: The TCP Handshake Stage

Once an IP address is selected and permission to create/lease a new connection is granted, the client must connect to IP:port:

```mermaid
sequenceDiagram
    participant C as Client TCP stack
    participant S as Server / proxy TCP stack
    C->>S: SYN
    S-->>C: SYN-ACK
    C->>S: ACK
    Note over C,S: TCP connection established
```

**Connect timeout** is the time allotted for a single TCP connection attempt. It differs from:

- **Connection refused:** the endpoint rejects rapidly; it may error immediately without waiting for the timeout to expire.
- **DNS failure:** no address is available to connect to.
- **Pool acquire timeout:** no permission to use a connection yet, even if the upstream is healthy.
- **TLS handshake timeout:** TCP connected, but HTTPS has not completed.
- **HTTP 503/504:** only exists after an **HTTP response** has arrived.

Connect timeout is also affected by the client trying multiple IPs, proxies, resolvers, network stacks, and retries. A single `1.5s` attempt does not mean all addresses/routes will finish within `1.5s`.

### 8.1. Reasons Connect Can Be Slow

- Firewall/network policy **drops** SYN without returning TCP RST.
- Stale IP from DNS cache is no longer reachable.
- NAT/routing or network link failures.
- Endpoint is saturated with resource exhaustion.
- Client is connecting to a **proxy** rather than the target directly.
- IPv6 is unreachable, yet the resolver returns AAAA before A, depending on multi-address retry mechanics.

Distinguish **immediate connection refusal** from **connect timeout** using exceptions, packet/transport events, and elapsed time—not just user-facing messages.

## 9. TLS Handshake: After TCP Connect, Before HTTP Application Data

HTTPS does more than open TCP. After TCP is established, both sides must negotiate the TLS version/cipher, verify certificates, and prepare encryption keys.

```mermaid
sequenceDiagram
    participant C as HTTPS Client
    participant S as TLS Server / proxy
    C->>S: TCP SYN
    S-->>C: TCP SYN-ACK
    C->>S: TCP ACK
    Note over C,S: TCP connected, not yet ready to send HTTP
    C->>S: TLS ClientHello
    S-->>C: ServerHello / Certificate / handshake messages
    C->>C: Verify certificate and hostname
    C->>S: Complete required TLS messages
    Note over C,S: TLS session established
    C->>S: HTTP request over TLS channel
```

**TLS handshake timeout** bounds the wait when TLS negotiation fails to complete, per the transport's API. It does not replace `connectTimeout`, because TCP can complete **while the server never sends ServerHello/certificate**.

This is also a **security boundary**: TLS handshake failures can stem from **untrusted certificates, hostname mismatches, invalid client certificates, incompatible protocols/ciphers**, or network stalls. Not every `SSLHandshakeException` is a timeout.

### 9.1. TLS Handshake Timeout vs. SSL Validation Failure

| Scenario | Typical outcome | Correct action |
| --- | --- | --- |
| TCP connect succeeds, server sends no TLS messages | Handshake timeout or I/O timeout | Check proxy, endpoint, TLS server, timers |
| Untrusted certificate chain | Fast TLS validation/handshake error | Fix truststore/CA; do not disable checks |
| Hostname does not match certificate | TLS hostname verification failure | Fix URL/certificate/endpoint |
| Server requires mTLS, client lacks cert | TLS handshake/auth error | Configure proper client key material |
| No common protocol/cipher | TLS negotiation error | Check compatibility and security policy |
| TLS succeeds, API returns 403 | HTTP response 403 | Investigate authorization and API permissions |

**Do not disable TLS certificate/hostname verification to make tests "time out less".** That alters security assumptions rather than fixing the underlying cause.

## 10. TLS Session Resumption and Connection Reuse

There are two distinct concepts:

- **Connection reuse:** the client reuses the **same TCP/TLS connection** from the pool; no new TCP connect or TLS handshake is needed.
- **TLS session resumption:** a **new connection** is created, but the TLS handshake may be abbreviated using prior session state, depending on protocol/server/client. This still involves opening a new TCP connection and performing a new TLS negotiation.

When testing TLS handshake timeout, **do not accidentally reuse an already-open connection**. If a previous request keeps an HTTPS socket alive, the next request may skip the TLS handshake entirely; a "server sends no TLS" test then fails to exercise the intended stage.

With HTTP/2, multiple streams can share one TLS connection, making handshakes fewer than requests. Measure **new connection count**, rather than assuming one request equals one TLS handshake.

## 11. Comparing the Four Phases and Response Timeouts

An HTTP request may pass through:

```text
  [Route selection]
       |
  [Pool lease / acquire]   <-- pool acquire timeout
       |
  [DNS resolution]         <-- DNS resolver/query timeout
       |
  [TCP connect]            <-- connect timeout
       |
  [TLS handshake]          <-- handshake timeout
       |
  [Send request body]      <-- write timeout, if any
       |
  [Wait for response]      <-- response/read timeout
       |
  [Read body]              <-- read/stream timeout + size limits
       |
  [Release connection]
```

**Not everything always runs in this exact order.** Systems with proxies, redirects, or connection reuse may execute phases in different places or skip some phases. This diagram helps remember **what each clock means**, not a mandatory model for every client.

| Timeout | Automatically applies to response body? | Automatically bounds entire operation? |
| --- | --- | --- |
| DNS | No | No |
| Pool acquire | No | No |
| TCP connect | No | No |
| TLS handshake | No | No |
| Response/read | May relate to individual read/wait operations | Usually not a whole-business deadline |
| Overall deadline | Per application-defined scope | Yes, if enforced across the **entire workflow** and cancellation is effective |

## 12. Timeout Budget for the Entire Operation

Suppose the Order API has an internal SLA of at most **1.8 seconds** to return a result from Inventory. An illustrative configuration:

| Item | Local limit | Role |
| --- | --- | --- |
| DNS query | 300 ms | Avoid getting stuck on resolver too long |
| Pool acquire | 250 ms | Avoid excessive queueing |
| TCP connect | 400 ms | Drop slow connect attempts |
| TLS handshake | 500 ms | Avoid stalling on TLS negotiation |
| Response/read | 700 ms | Bound waiting for data |
| **Overall operation deadline** | **1,800 ms** | Covers workflow/attempts and overhead |

**Do not treat the sum of the numbers in the table as the committed duration.** Some stages may be skipped on reuse, while others run out of order or repeat across multiple IPs/redirects. The overall deadline must be measured from when the operation begins, never reset per attempt.

If 200 ms are spent waiting for the pool, 250 ms on DNS, 350 ms on connect, and 300 ms on TLS, then 1,100 ms of the 1,800 ms budget are already consumed; only about **700 ms** remain for sending the request, waiting for/reading the response, processing, and reserve. You cannot grant another 1,800 ms to the next request in the same workflow and still guarantee 1,800 ms total latency.

### 12.1. Which Stage Fires First?

When DNS timeout, connect timeout, and overall deadline are set simultaneously, **whichever timer expires first in an active phase can determine the observed error**. An overall deadline may cancel an operation waiting on TLS before the individual handshake timeout expires. Do not write cause-guessing logic solely from elapsed seconds; combine exceptions and stage telemetry.

### 12.2. Allocating by Percentiles and SLOs

Do not pick the four timeouts simply by dividing the total SLA by four. If 99% of requests reuse connections, connect/TLS latency rarely shows up on the normal path but matters greatly on cold starts. Measure p50/p95/p99 **separately for cold connections and reused connections**, account for proxy/gateway timeouts, and then choose thresholds that protect the system without excessive false timeouts.

## 13. Apache HttpClient 5 Classic: Configuring Pool, TCP, and TLS Separately

Apache HttpClient 5 Classic provides fairly clear configuration areas:

- `RequestConfig.connectionRequestTimeout`: time spent waiting to **lease a connection from the pool**.
- `ConnectionConfig.connectTimeout`: time for **TCP connect** of a new connection.
- `TlsConfig.handshakeTimeout`: time for **TLS handshake** when supported by the connection manager/transport.
- `ConnectionConfig.socketTimeout` and `RequestConfig.responseTimeout`: I/O/response wait policies, **not identical** to the three limits above.

Apache HttpClient 5.2+ (Classic) example:

```java
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.config.TlsConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.util.TimeValue;
import org.apache.hc.core5.util.Timeout;

ConnectionConfig connectionPolicy = ConnectionConfig.custom()
        .setConnectTimeout(Timeout.ofSeconds(2))
        .setSocketTimeout(Timeout.ofSeconds(4))
        .setTimeToLive(TimeValue.ofMinutes(5))
        .setValidateAfterInactivity(TimeValue.ofSeconds(10))
        .build();

TlsConfig tlsPolicy = TlsConfig.custom()
        .setHandshakeTimeout(Timeout.ofSeconds(3))
        .build();

PoolingHttpClientConnectionManager manager =
        PoolingHttpClientConnectionManagerBuilder.create()
                .setMaxConnTotal(80)
                .setMaxConnPerRoute(20)
                .setDefaultConnectionConfig(connectionPolicy)
                .setDefaultTlsConfig(tlsPolicy)
                .build();

RequestConfig requestPolicy = RequestConfig.custom()
        .setConnectionRequestTimeout(Timeout.ofSeconds(1))
        .setResponseTimeout(Timeout.ofSeconds(4))
        .build();

CloseableHttpClient apacheClient = HttpClients.custom()
        .setConnectionManager(manager)
        .setDefaultRequestConfig(requestPolicy)
        .build();
```

**Do not interpret the snippet above as "four independent timeouts mean a call always finishes in at most 10 seconds".** DNS has its own behavior, redirects can trigger multiple request/route attempts, bodies can stream slowly, and an operation-level retry can issue multiple new Apache calls.

### 13.1. Explaining Each Value

| Value | When does it matter? | What does it not solve? |
| --- | --- | --- |
| `maxConnPerRoute(20)` | Maximum managed connections per route | Upstream rate limit/QPS |
| `connectionRequestTimeout(1s)` | Pool has exhausted connections, request must wait | Hung DNS or TCP connect |
| `connectTimeout(2s)` | New connection has not finished TCP handshake | TLS server not sending handshake messages |
| `handshakeTimeout(3s)` | TCP is open, TLS handshake does not complete | Invalid certificate rejected by trust policy |
| `responseTimeout(4s)` | Waiting for response under Classic request policy | Entire workflow deadline |
| `timeToLive(5m)` | Determines connection age eligible for reuse | Per-request time limit |
| `validateAfterInactivity(10s)` | Reduces risk of reusing dead idle connections | Absolute periodic health checking |

### 13.2. DNS in Apache 5 Classic

Apache HttpClient Classic may use a resolver or lookup mechanism depending on the implementation/connection manager. **There is no reason to treat `ConnectionConfig.connectTimeout` as a hard deadline for every DNS lookup**. If a strict DNS timeout is needed, understand where the actual resolver can block and consider a resolver with controlled timeouts/deadlines or operation-wide enforcement.

A resolver returning multiple addresses can lead to multiple TCP connect attempts. Verify the address-trying algorithm in your exact version of Apache 5; do not assume a single shared timer covers all IPs and proxy routes.

### 13.3. TLS Config Belongs to the Actual Manager/Strategy

`setDefaultTlsConfig` applies within the manager configuration in supported versions. If a project uses a custom TLS socket strategy/connection manager or a different Async stack, where handshake timeout is configured may vary.

Do not install a trust-all trust manager just so a TLS handshake test "runs". Handshake timeout **and TLS verification** are two separate policies.

## 14. Reading Responses and Returning Connections in Apache Classic

Keeping a `CloseableHttpResponse` open without consuming its body is an easy way to exhaust the pool. Example using a response handler to manage lifecycle:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;

import org.apache.hc.client5.http.classic.methods.HttpGet;
import org.apache.hc.core5.http.HttpEntity;
import org.apache.hc.core5.http.io.entity.EntityUtils;

HttpGet request = new HttpGet(
        "https://inventory.example.com/v1/stocks/SKU-42");

String body = apacheClient.execute(request, response -> {
    int status = response.getCode();
    if (status != 200) {
        throw new IOException(
                "Inventory API returned HTTP " + status);
    }
    HttpEntity entity = response.getEntity();
    return entity == null
            ? ""
            : EntityUtils.toString(
                    entity, StandardCharsets.UTF_8);
});
```

**Code is illustrative:** `apacheClient` was created earlier in section 13; the `example.com` hostname is not a real upstream. `EntityUtils.toString(...)` reads the entity into memory and is suitable only for small bodies bounded by contract/transport. For files or large bodies, use streaming/size limits and explicit lifecycles.

If the Apache manager frequently shows `pending > 0`, check:

- Are responses/bodies closed across all HTTP 2xx/4xx/5xx branches?
- Are any requests streaming downloads too slowly or encountering slow consumers?
- Are `maxConnPerRoute` and `maxConnTotal` aligned with concurrency and server quotas?
- Are internal retries pushing attempt counts higher than logical requests?
- Are a few "hot" routes consuming the entire total pool limit?

With Apache `PoolingHttpClientConnectionManager`, `getTotalStats()` statistics can show leased, available, pending, and max counts. **A single snapshot is insufficient to conclude a leak**; measure over time and check after requests have actually completed.

## 15. Spring RestClient: Timeouts Live in the Request Factory/Transport

Spring `RestClient` is a synchronous facade. It **does not create a single uniform DNS timeout, pool acquire timeout, or TLS handshake timeout across all HTTP engines**. Each timeout's meaning depends on `ClientHttpRequestFactory`.

With an already configured Apache HttpClient 5:

```java
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

HttpComponentsClientHttpRequestFactory factory =
        new HttpComponentsClientHttpRequestFactory(apacheClient);

RestClient restClient = RestClient.builder()
        .baseUrl("https://inventory.example.com")
        .requestFactory(factory)
        .build();

String body = restClient.get()
        .uri("/v1/stocks/{sku}", "SKU-42")
        .retrieve()
        .body(String.class);
```

Apache's `ConnectionConfig`, `TlsConfig`, `RequestConfig`, and connection manager settings **remain in effect because RestClient actually uses that Apache factory**.

Conversely, if the client uses `JdkClientHttpRequestFactory` or `SimpleClientHttpRequestFactory`, tuning the Apache manager has no effect. Before tuning timeouts, confirm **which request factory is actually attached to RestClient**.

**Lifecycle:** `apacheClient`, the connection manager, and background resources should be created once for reuse and closed on application shutdown—**do not create/close the client inside each business method**.

## 16. JDK HttpClient: Connect Timeout and Request Timeout Differ from Apache Knobs

`java.net.http.HttpClient` provides `connectTimeout(...)` and each `HttpRequest` has `timeout(...)`. However, JDK HttpClient **does not expose the same independent pool acquire and TLS handshake timeout APIs** as the Apache/Netty components shown above.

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
        .uri(URI.create(
                "https://inventory.example.com/v1/stocks/SKU-42"))
        .timeout(Duration.ofSeconds(5))
        .GET()
        .build();

HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());

int status = response.statusCode();
String body = response.body();
```

**Distinctions:**

- `HttpClient.Builder.connectTimeout` pertains to establishing a new connection; a reused connection may skip the TCP connect phase.
- `HttpRequest.Builder.timeout` is a broader **request/response-level** limit than connect timeout per the JDK API, **not synonymous with an independent TLS handshake timeout** or a multi-request workflow cap.
- When a body handler returns an **open stream** such as `BodyHandlers.ofInputStream()`, subsequent stream consumption needs its own lifecycle/deadline management; do not treat the return of `send()` as proof that all bytes have been read.
- DNS, pool/reuse, and TLS-related timeout details must be verified against your JDK version/implementation; do not assume setters exist to directly configure `pendingAcquireTimeout` or `handshakeTimeout` like Netty.

If `HttpClient.send(...)` throws `HttpConnectTimeoutException`, that indicates connecting did not finish within the limit. Another `HttpTimeoutException` may relate to the broader request timeout, while `SSLHandshakeException` may stem from trust/hostname/protocol issues—**not every case is a timeout**.

### 16.1. Do Not Treat Future Timeouts as Proof of Cancelled HTTP I/O

With the asynchronous API:

```java
import java.util.concurrent.CompletableFuture;

CompletableFuture<HttpResponse<String>> pending =
        client.sendAsync(
                request, HttpResponse.BodyHandlers.ofString());

CompletableFuture<HttpResponse<String>> bounded =
        pending.orTimeout(5, java.util.concurrent.TimeUnit.SECONDS);
```

`orTimeout` transitions the future to an error state upon expiration; **it should not be treated as a general guarantee that the underlying TCP/DNS/TLS operation stopped and the server ceased processing**. Use the HTTP client's native timeouts, API-supported cancellation, and verify resource cleanup on your running JDK version.

In particular, do not use `get(5, SECONDS)` or `orTimeout(...)` as the **sole mechanism** for managing sockets; that primarily bounds waiting for a result at the asynchronous computation layer.

## 17. Reactor Netty/WebClient: Full Four-Phase Configuration Example

With Spring `WebClient` backed by **Reactor Netty**, you can explicitly configure DNS resolver, pool wait, TCP connect, and TLS handshake limits at the transport layer:

```java
import io.netty.channel.ChannelOption;
import java.time.Duration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.Http11SslContextSpec;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

ConnectionProvider provider = ConnectionProvider.builder("inventory-http")
        .maxConnections(32)
        .pendingAcquireMaxCount(64)
        .pendingAcquireTimeout(Duration.ofMillis(800))
        .build();

HttpClient nettyClient = HttpClient.create(provider)
        .resolver(resolver -> resolver
                .queryTimeout(Duration.ofSeconds(1)))
        .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 1_500)
        .secure(ssl -> ssl
                .sslContext(Http11SslContextSpec.forClient())
                .handshakeTimeout(Duration.ofSeconds(3)))
        .responseTimeout(Duration.ofSeconds(4));

WebClient webClient = WebClient.builder()
        .baseUrl("https://inventory.example.com")
        .clientConnector(new ReactorClientHttpConnector(nettyClient))
        .build();
```

This is a **Reactor Netty HTTP/1.1 HTTPS** example using modern APIs; TLS context and resolver construction may vary by version. `Http11SslContextSpec.forClient()` uses an appropriate default client TLS configuration; when the system needs a private CA or mTLS, supply managed trust/key material—**do not disable certificate verification**.

### 17.1. Exact Role of Each Setter

| Setting | Scope | Remember |
| --- | --- | --- |
| `maxConnections(32)` | Pool limit | Not QPS |
| `pendingAcquireMaxCount(64)` | Max pending acquisitions per pool policy | Exceeding queue capacity may fail fast |
| `pendingAcquireTimeout(800ms)` | Waiting for connection slot/lease | Not TCP connect |
| `resolver.queryTimeout(1s)` | DNS query via configured resolver | May not be a deadline for the entire resolver/address-attempt chain |
| `CONNECT_TIMEOUT_MILLIS=1500` | TCP socket connect | Not TLS negotiation |
| `handshakeTimeout(3s)` | TLS handshake when needed | Does not fix trust/certificate errors |
| `responseTimeout(4s)` | Response/network-read phase per Reactor Netty | Not an overall service workflow deadline |

**Important:** `pendingAcquireTimeout` only matters when a pool acquisition actually has to wait. A client that does not create a new connection because it reused one may not trigger DNS/connect/TLS. If the pool queue is already full, failure can happen **immediately** instead of waiting the full 800 ms.

### 17.2. Do Not Assume All Timeouts Run Simultaneously

These timers are configured on different components and may not all start when `webClient.get()` is called. With a typical WebClient publisher, the network request starts upon **subscription**. DNS, connect, and TLS only appear if the transport needs to create a new connection.

## 18. Using WebClient and Applying a Pipeline Deadline

Creating the publisher:

```java
import java.time.Duration;
import reactor.core.publisher.Mono;

public record Stock(String sku, int available) {}

Mono<Stock> response = webClient.get()
        .uri("/v1/stocks/{sku}", "SKU-42")
        .retrieve()
        .bodyToMono(Stock.class)
        .timeout(Duration.ofSeconds(6));
```

Reactor's `timeout(Duration)` enforces a time limit at the **reactive pipeline** per operator semantics; it does not replace the connector's DNS/pool/TCP/TLS configuration. For `Mono<Stock>`, it helps avoid waiting too long for a result; on timeout, the subscription may be cancelled and the transport asked to stop work. **It does not guarantee the server has not executed side effects.**

If a workflow makes **multiple HTTP calls** via `flatMap`, `concatMap`, or retry operators, putting a separate timeout on each `Mono` does not automatically bound **total workflow time**. Use an overall deadline at the appropriate calling layer and pass only the remaining time to new attempts.

### 18.1. Flux Streaming Has Different Timeout Semantics

For `Flux<T>`, `timeout(Duration)` typically monitors the gap without signals between emissions, **not an absolute cap on the entire lifetime of a trickle stream that keeps emitting data**. An SSE stream emitting regular heartbeats can run for hours if designed that way. To cancel by an overall deadline, you need a separate cancellation source/policy, not just a read timeout.

### 18.2. Do Not Block on the WebFlux Event Loop

`WebClient` is a reactive client. Calling `.block()` inside a controller/service running on a Reactor event loop can cause thread blocking, resource starvation, or runtime errors. In a reactive architecture, keep `Mono/Flux` throughout the pipeline; if the application is inherently synchronous, pick an appropriate synchronous API or isolate blocking boundaries intentionally.

## 19. DNS, Pool, TCP, and TLS with a Forward Proxy

An HTTPS path through an HTTP forward proxy can differ from a direct path:

```mermaid
sequenceDiagram
    participant C as HTTP Client
    participant P as Forward proxy
    participant S as HTTPS Origin
    Note over C: DNS for proxy if needed
    C->>P: TCP connect to proxy
    C->>P: CONNECT origin.example.com:443
    P->>S: DNS/TCP to origin from proxy side
    P-->>C: HTTP 200 Connection Established
    C->>S: TLS ClientHello through tunnel
    S-->>C: TLS handshake through tunnel
    C->>S: HTTPS request over TLS
```

Here:

- The client's **TCP connect timeout** may measure connecting **to the proxy**, not directly to the origin.
- **Target hostname DNS** may be performed by the proxy, not showing up as a client DNS query.
- The **HTTP CONNECT** step establishes a tunnel, which may be subject to a different timeout depending on transport.
- **TLS handshake** happens over the tunnel; TCP to the proxy succeeding does not prove origin TLS succeeded.
- A TLS-inspecting proxy may terminate TLS and open another TLS connection to the origin per enterprise policy; in that case, multiple trust boundaries exist.

Do not lump proxy `407 Proxy Authentication Required` or `502/504` errors into local connect/TLS timeouts. If the proxy returns an HTTP status, record the **actual status and the originating hop**.

## 20. Gateways, Service Meshes, and Multi-Hop TLS

In microservices infrastructure, a request may traverse:

```text
Application / HTTP client
   -> sidecar / outbound proxy
   -> API gateway / load balancer
   -> inbound proxy / service mesh
   -> upstream application
```

Each hop may have its own DNS, pool, TCP, TLS/mTLS, retries, and timeouts. For example:

- Client TCP connect to the local sidecar is very fast, but the sidecar is **waiting for a pooled connection to the origin**.
- The gateway has a 2-second upstream timeout while the client has a 5-second response timeout -> the client receives `HTTP 504` after 2 seconds.
- Mesh TLS handshake to the backend is slow, while the Java app does not establish TLS directly to the backend -> the TLS timeout appears **in mesh logs**, not in Java TLS timers.
- Both the sidecar and client retry -> attempts reaching the backend exceed the logical call count.

**Timeout metrics from a single hop do not explain the full journey.** Cross-layer tracing and correlation IDs, paired with separate observability from proxies/gateways/meshes, are needed to see where the request is waiting.

## 21. HTTP/2: One Connection, Many Streams

In HTTP/1.1, one connection typically serves requests sequentially or via reuse; in HTTP/2, a single TCP/TLS connection can multiplex **multiple concurrent streams**.

This means:

- The number of **HTTP requests** does not equal the number of **TCP connects** or **TLS handshakes**.
- Pool acquire may involve **stream/connection limits** rather than simply "one connection per request".
- Flow-control stalls or concurrent stream caps can create delays different from waiting to borrow a socket.
- A TLS handshake timeout only affects calls when a **new TLS connection is needed**, not every HTTP/2 stream.

When reading pool metrics or writing acquisition tests, know whether the transport uses HTTP/1.1 or HTTP/2. Do not treat "20 connections = max 20 concurrent requests" as a universal rule across protocols.

## 22. Cancellation: Stopping the Client Does Not Mean the Server Rolls Back

A timeout results in client-side termination, but **cannot prove the server has not processed the request**. This is especially critical for `POST /payments` or `POST /reservations`.

```mermaid
sequenceDiagram
    participant C as HTTP Client
    participant S as Payment API
    C->>S: POST /v1/payments (idempotency key)
    S->>S: Transaction committed
    Note over C,S: Response lost in transit
    C--xS: Client timeout / cancel
    Note over C: Unknown whether transaction committed
```

Cancellation stages carry different risks:

| Cancellation moment | What can be inferred | What cannot be inferred |
| --- | --- | --- |
| Waiting on DNS/pool | Request likely not sent to origin yet | No guarantee a strong enough timeout stops a blocking resolver immediately |
| During TCP connect | No HTTP response received | No business outcome, though proxy/other attempts must be checked |
| During TLS handshake | HTTPS application exchange did not finish on that connection | Does not mean another attempt did not run earlier |
| While uploading request body | Part or all of the body may have been sent | Unknown whether the server committed |
| After sending request, waiting for response | Server may already have processed it | Must not blindly retry POST |
| Reading response body | `200` headers may have arrived, body incomplete | Cannot treat result as fully parsed/committed |

**Cancelling a future is not a transaction rollback.** For write operations, use idempotency keys if the upstream supports them, store operation IDs, and provide lookup/reconciliation APIs for uncertain outcomes. Retries require an overall deadline, attempt caps, and method/contract safety.

## 23. Diagnosing from Errors: Exceptions Are Not Always Enough

The following error categories are often lumped under a "timeout" label:

| Signal | Possibly involved stage | Additional verification |
| --- | --- | --- |
| Unknown host / name resolution error | DNS, resolver, or service discovery | DNS events, cache, hostname, actual resolver |
| Pool acquisition timed out | Pool acquire/queue | Pending/leased/available/max, protocol, response lifecycle |
| Connect timeout | TCP connect | Chosen IP/port, connect attempts, proxy and network route |
| Connection refused | Fast TCP connect failure | Port has no listener, RST, listener health |
| TLS handshake timed out | TLS negotiation after TCP | Did TCP connect succeed, ClientHello/ServerHello, handshake duration |
| `SSLHandshakeException` / certificate path failure | TLS trust/hostname/protocol, not necessarily timeout | Certificate chain, hostname, mTLS, CA policy |
| Read/response timeout | Waiting for headers or body data | Server processing time, proxy timeout, byte events |
| HTTP `504 Gateway Timeout` | Gateway already returned an HTTP response | Status/headers from gateway, upstream tracing |
| HTTP `503 Service Unavailable` | Server/gateway unavailable | Status/error body, `Retry-After`, backend metrics |
| Request deadline exceeded | Whole operation exhausted its budget | Start timestamp, attempt count, duration consumed per phase |

**Classification rule:** if a valid HTTP response with a real status arrived, record the HTTP status; if no response arrived, record the corresponding transport/timeout error type. **Do not fabricate HTTP `500`/`504` statuses** for DNS, TCP, or TLS errors simply because callers expect a status code.

### 23.1. One Error Can Be Wrapped Across Multiple Layers

Spring `RestClient`, `WebClient`, Apache HttpClient, and JDK HttpClient may wrap the root exception across several layers. Checking only `cause.getClass().getSimpleName()` at the outer layer may reveal `ResourceAccessException` or `WebClientRequestException` instead of the underlying cause.

Applications should use a transport-configured **error classifier** combining **cause chain, stage recorded in telemetry, received HTTP response, deadline state, and retry context**. Do not depend on `"timed out"` message strings, as they vary across JDKs, libraries, and locales.

### 23.2. Do Not Detect the Phase by Elapsed Time Alone

A call failing after exactly 1,000 ms could be:

- 1,000 ms pool acquire timeout;
- 1,000 ms DNS query timeout;
- 1,000 ms connect timeout;
- 1,000 ms TLS handshake timeout;
- 1,000 ms overall deadline.

Without an event identifying which phase the request was in, **matching durations cannot determine the root cause**. Therefore, per-stage metrics and tracing are far more valuable than a single `elapsedMs` field.

## 24. Observing Each Stage: Metrics, Traces, and Structured Logs

A reliable system should track these milestones:

```text
operation.start
  route.selected
  pool.acquire.start
  pool.acquire.end / timeout
  dns.resolve.start
  dns.resolve.end / failure
  tcp.connect.start
  tcp.connect.end / timeout
  tls.handshake.start
  tls.handshake.end / failure
  request.headers.sent
  response.headers.received
  response.body.complete / error
  operation.end
```

These events **do not appear on every request**: with connection reuse, DNS/TCP/TLS may not repeat; when the pool rejects an acquisition, DNS/TCP events may not appear. Some implementations emit events in a different order; use the specific instrumentation of your actual stack.

| Metric | Purpose |
| --- | --- |
| `http.client.operation.duration` | Total elapsed time of the logical operation per policy |
| `http.client.pool.acquire.duration` | Time spent waiting on pool; spots local bottlenecks |
| `http.client.pool.pending` | Queue waiting for connections per route/client |
| `http.client.dns.duration` | Resolution latency, distinguishing cache hit/miss when measurable |
| `http.client.tcp.connect.duration` | New TCP connect latency |
| `http.client.tls.handshake.duration` | New TLS handshake latency |
| `http.client.connection.reused` | Explains why many requests lack DNS/TCP/TLS events |
| `http.client.response.duration` | Time waiting for HTTP response, distinct from body download |
| `http.client.timeout.phase` | Count of timeouts by identifiable phase |
| `http.client.retry.attempts` | Detects multi-layer retries |

**Metric names are design suggestions only**, not assertions that Spring, Netty, or Apache automatically emit these exact names. Each library has different instrumentation and conventions; when using Micrometer/Observation/OpenTelemetry, prefer standard stack names before creating duplicate metrics.

### 24.1. Safe Logging

A structured log on timeout might include:

```json
{
  "upstream": "inventory",
  "method": "GET",
  "route": "/v1/stocks/{sku}",
  "phase": "POOL_ACQUIRE",
  "elapsedMs": 803,
  "attempt": 1,
  "connectionReused": false,
  "httpStatus": null,
  "result": "TIMEOUT"
}
```

**Do not log** `Authorization`, `Cookie`, tokens in URIs, sensitive bodies, or full user IDs. Do not use `sku`, request IDs, or user-supplied hostnames as high-cardinality metric labels. The `phase` field here is only trustworthy if the application actually has evidence from instrumentation rather than guessing.

### 24.2. Track Both Cold Paths and Warm Paths

**Warm connection:** can proceed straight from the pool to sending the request. **Cold connection:** requires DNS, TCP, and TLS. If you only measure averages across all requests, high cold-start latency can be masked by a high reuse ratio.

Split metrics by **new vs. reused connections**, protocol, route/proxy, and per-stage errors. Do not force instrumentation to log excessively during traffic spikes or expose sensitive internal addresses.

## 25. Testing DNS Timeouts with Determinism

A proper DNS test must control the **resolver**, not just query a nonexistent Internet domain:

1. Create a mock resolver or DNS test server that can hold A/AAAA queries.
2. Ensure the request **does not reuse a prior connection**.
3. Make the resolver wait longer than the configured query timeout.
4. Start an HTTP operation with a finite overall deadline.
5. Verify the error belongs to the resolution stage, with **zero new TCP connect attempts** before an IP is obtained.
6. Verify the operation is not held indefinitely after cancellation.

When measuring, distinguish **fast NXDOMAIN**, unresponsive DNS server, negative-cached DNS lookups, and resolvers trying multiple nameservers. Testing `unknown.invalid` may return NXDOMAIN rapidly, **which does not prove DNS timeout**.

### 25.1. DNS Timeout vs. Negative Lookup

- **NXDOMAIN:** DNS responded that the name does not exist. This is a **responsive error result**, not a timeout.
- **SERVFAIL:** DNS returned a server error response; still not a timeout in the sense of "no response".
- **No response:** the resolver may wait until timeout, retry, switch nameservers, or fail on deadline.
- **Negative cache:** a subsequent lookup may fail very quickly without sending a new DNS query.

Tests must capture **actual DNS queries issued**, not just compare elapsed times. With proxies, remember to check whether the client actually resolves the target hostname or only resolves the proxy name.

## 26. Testing Pool Acquire Timeouts with HTTP/1.1

To ensure a request waits on **connection lease**, create a busy pool scenario:

```text
Test setup:
  HTTP protocol:        HTTP/1.1
  Pool max connections: 1 (for the test route)
  Pending acquire:      200 ms
  Server A:             returns response body very slowly / does not finish

Execution:
  Request A -> occupies the single connection, body not yet fully read/closed
  Request B -> targets same route, waits on pool

Expectations:
  B reports pool-acquire timeout (or rejection per queue policy)
  Test server has not received request B
  No new DNS/TCP/TLS attempts for B when pool grants no slot
  After A is properly cancelled/closed, pool can serve new requests
```

**Note:** how the server holds a connection depends on transport; an HTTP/2 stream is not equivalent to an exclusive connection as in HTTP/1.1. That is why the test intentionally specifies HTTP/1.1 and should synchronize with a latch/barrier to confirm request A **is currently holding** the resource before starting B.

### 26.1. Distinguishing Acquire Timeout from Pool Capacity Rejection

In some pools, when the pending queue reaches its cap, requests may be **rejected immediately** instead of waiting for `pendingAcquireTimeout`. This is admission control behavior, not a DNS or connect timeout. Metrics should distinguish **pending wait timeout** from **pending queue full** if the implementation provides them.

### 26.2. Testing Response Body Leaks

Repeat requests across these branches:

- HTTP `200` with valid JSON;
- HTTP `404/503` with an error body;
- JSON parsing throwing an exception;
- Truncated body;
- Caller cancelling while reading the stream.

After tasks complete, the count of **leased** connections must drop back down appropriately; if pending keeps climbing, investigate response lifecycles before increasing pool size.

## 27. Testing TCP Connect Timeouts

A proper connect test must establish a condition where **TCP SYN receives no complete response within the limit**, rather than merely calling a port with no server.

| Test | Possible observed result | Explanation |
| --- | --- | --- |
| Localhost port with no listener | Fast `Connection refused` | Connection failure, **does not prove connect timer** |
| Test network intentionally drops SYN | Connect timeout after appropriate threshold | Exercises TCP connect timer |
| Unresponsive DNS server | DNS timeout | Never reaches TCP connect |
| Proxy returns HTTP `502` | HTTP error response | TCP to proxy may have succeeded |
| TCP established, TLS server silent | TLS handshake timeout | TCP connect already completed |
| Connection reused from pool | No new connect attempt | Connect timeout is not triggered |

**Do not use public IPs or production networks as ad-hoc blackholes.** Use namespaces, test proxies, or firewall rules inside a team-controlled test environment with explicit network cleanup.

Measure at least: DNS success timestamp, TCP connect start, TCP connect end/error, elapsed time, and **number of HTTP requests received by the server**. Avoid asserting millisecond-exact timeouts, because kernel TCP retransmissions, schedulers, virtualization, and timer granularity introduce jitter.

## 28. Testing TLS Handshake Timeouts and Certificate Errors

To produce a **TLS handshake stall** without conflating it with TCP connect:

1. Start a test TCP server on loopback to **accept connections**.
2. After accepting, have the server **send no TLS ServerHello** or pause before completing the handshake.
3. Configure the client with HTTPS and a **small, finite TLS handshake timeout**.
4. Verify **TCP connect succeeded** before the handshake error.
5. Verify the client sent no valid HTTP application request over the unestablished TLS channel.
6. Close the socket/test server and verify the connection manager does not leak resources.

A separate test for **TLS security failure**:

- Server uses an expired, untrusted, or wrong-hostname certificate;
- Client keeps validation enabled normally;
- Expect TLS handshake/validation to **fail**, without claiming it is a timeout;
- Do not swap `TrustManager` to "trust all" just to make the test pass.

### 28.1. Why TLS Handshake Timeout Tests Often Go Wrong

| Mistake | Consequence |
| --- | --- |
| Client reuses an HTTPS connection | No new handshake occurs; test does not trigger |
| Server does not accept TCP | Test hits connect timeout/refused before TLS |
| Test uses HTTP instead of HTTPS | No TLS negotiation occurs |
| Certificate is invalid and server responds fast | Sees validation failure, not handshake stall |
| Proxy terminates TLS | Handshake happens with proxy, not origin |
| Test checks only total elapsed time | Fails to prove TCP succeeded before TLS failed |

When testing TLS timeout, **you must prove TCP completed while TLS did not**. Use events/traces, server acceptance logs, and control connection reuse.

## 29. End-to-End Test Matrix

| Scenario | How to induce | Expected classification |
| --- | --- | --- |
| DNS cache hit | Resolve a cached name | May send no new DNS query |
| DNS returns NXDOMAIN | Test DNS service returns NXDOMAIN | Name resolution error, not timeout |
| DNS hangs | Mock resolver/DNS holds query | DNS timeout or operation deadline, no TCP connect |
| DNS multiple addresses | A/AAAA includes bad IP and good IP | Observe multiple connect attempts and total deadline |
| Pool has available connection | Sequential calls, body properly closed | Appropriate reuse, possibly no new DNS/TCP/TLS |
| Pool exhausted | HTTP/1.1 pool size 1, A holds body | B pends and hits acquire timeout |
| Pending queue full | Multiple B/C contend for pool | Fast reject per pool policy, not connect timeout |
| TCP refused | Port has no listener | Connection refused, does not wait for timer |
| TCP SYN dropped | Network harness drops SYN | Connect timeout |
| Silent TLS server | Accepts TCP, sends no handshake | TLS handshake timeout, TCP succeeded |
| Wrong-hostname certificate | HTTPS test server with wrong cert | TLS validation failure, security intact |
| mTLS missing client cert | Server requires mTLS | Handshake/auth failure per configuration |
| Server silent after HTTPS | TLS completes, no response sent yet | Response/read timeout, not handshake timeout |
| Trickle body | Each read receives bytes before limit | Read timeout may not fire; overall deadline must protect |
| Gateway returns `504` | Proxy returns HTTP response | Has HTTP status 504, distinct from local timeout |
| Proxy slow resolving origin | Client connects to proxy fine | DNS/connect issue at proxy, requires proxy logs |
| HTTP/2 multiplexing | Multiple requests share connection | Do not assume 1 request = 1 connect/handshake |
| Operation with retries | Multiple IP/attempts or retry policy | Overall deadline, attempt count, and idempotency |
| Caller cancels while waiting on pool | Cancel pending operation | Pending drops, no new request sent if not acquired |
| POST commits then response lost | Server writes then resets | No blind retry, state requires reconciliation |
| Body leak | Unclosed error branch | Pool leased/pending climbs, fix resource lifecycle |
| Idle connection closed by LB | Test proxy closes idle socket | Safe reconnect/retry, check stale reuse |

**Measure actual requests received**, DNS queries, TCP connects, TLS handshakes, pool pending counts, and per-stage durations. A test does not pass merely because "an exception occurred"; it must prove the exception originated from the **stage under test**.

## 30. Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "DNS timeout and connect timeout are the same." | DNS fetches the address; TCP connect opens the connection to IP:port. |
| "Pool acquire timeout is a server connect timeout." | Acquire waits on client-side resources; no packet may have reached upstream. |
| "TCP connected means HTTPS is ready." | TLS handshake and certificate verification still remain. |
| "TLS handshake timeout fixes bad certificates." | Certificate/trust/hostname failures are security errors, not just wait times. |
| "`connectTimeout=2s` means the whole HTTP request takes at most 2s." | Connect is just one stage; response timeout and overall deadline are needed. |
| "`responseTimeout` automatically covers DNS and pool wait." | Scope varies by stack; never assume it covers the entire operation. |
| "Adding the four timeouts gives the overall deadline." | Phases can be skipped, repeated, or reordered; deadlines must be managed separately. |
| "Every request does DNS resolution and TLS handshake." | Connection reuse can skip those steps. |
| "When DNS TTL expires, all old TCP connections close." | DNS cache and connection pool have separate lifecycles. |
| "Increasing pool size always lowers latency." | Leaks or overloaded upstreams worsen if you only add connections. |
| "A closed localhost port tests connect timeout." | Usually triggers fast connection refused instead. |
| "Server accepts TCP then stays silent is connect timeout." | If the client uses HTTPS, this can be a TLS handshake timeout. |
| "HTTP 504 is a Java connect timeout exception." | 504 is an HTTP response returned by a gateway/upstream. |
| "JDK HttpClient has the same pool acquire and handshake knobs as Netty." | JDK APIs differ; do not assume equivalent setters exist. |
| "Reactor Netty queryTimeout guarantees every DNS resolution finishes in one value." | A query/resolver chain has retries, cache, and multiple addresses; verify implementation. |
| "Cancelling a call guarantees the server did not commit POST." | Server may have processed it; use idempotency and reconciliation. |
| "Future `orTimeout` always closes the socket." | Future timeout alone does not guarantee all network operations stopped. |
| "Every timeout must record an HTTP 500 metric." | Before a response arrives, there is no real HTTP status. |
| "`200` headers means body download is complete." | Body may be truncated or time out afterward. |
| "In HTTP/2, one stream uses one TCP connection." | Multiple streams can multiplex over one TLS connection. |

## 31. Production Configuration Checklist

1. **SLA:** Is there an overall deadline for a logical operation covering queue, DNS, TCP, TLS, response, body, and retries?
2. **Transport:** Does the app actually use Apache 5 Classic, JDK HttpClient, or Reactor Netty? Are you tuning the client actually in use?
3. **DNS:** Which resolver performs lookups, and are query timeout, cache TTL, and failover appropriate?
4. **Pool acquire:** Does the pool have sensible bounds, pending acquisition timeout, queue cap, and per-route metrics?
5. **TCP connect:** Is the single-attempt timeout suitable for network latency, number of IPs tried, proxy routes, and network policies?
6. **TLS handshake:** For HTTPS/mTLS, is handshake timeout configured and truststore/certificate/hostname validation intact?
7. **Connection reuse:** Is it clear when DNS/connect/TLS do not repeat; are stale validation/idle eviction enabled when needed by the stack?
8. **Proxy/gateway/mesh:** Does each hop have its own timeouts/retries, and are 502/503/504 errors attributed to the right source?
9. **Response/read:** Are post-handshake wait limits and body size/stream limits set?
10. **Cancellation:** On deadline expiry, are subscribers/futures/requests cancelled via the right API and resources released?
11. **Retry/idempotency:** Are duplicate-creating POST retries blocked, operation keys preserved, backoff/jitter applied, and max attempts capped?
12. **Resources:** Across all success/error/cancel branches, are response bodies closed/consumed properly so the pool does not drain?
13. **Observability:** Are DNS/pool/TCP/TLS stage timings, reused connections, transport exceptions, and real statuses captured?
14. **Concurrency:** Are threads, pools, HTTP/2 streams, bulkheads, and rate limits matched to peak load and server quotas?
15. **Security:** Is TLS validation kept enabled rather than bypassed; do logs avoid leaking tokens, cookies, or sensitive payloads?
16. **Testing:** Are there dedicated tests for DNS NXDOMAIN/timeout, pending acquire, connect refused/timeout, TLS stall/cert fail, and gateway 504?
17. **Version changes:** Have timeout API semantics been verified against exact dependency/JDK versions without mixing HttpClient 4.x/5.x?

## 32. Summary

**DNS resolution**, **pool acquire**, **TCP connect**, and **TLS handshake** are **four distinct stages** of an HTTP client:

- **DNS timeout:** bounds waiting for **hostname resolution**, depending on resolver and caching mechanisms.
- **Pool acquire timeout:** bounds **waiting for a connection/slot from the connection manager**, which can fail before any packet is sent.
- **Connect timeout:** bounds the attempt to **establish a TCP connection** to an endpoint or proxy.
- **TLS handshake timeout:** bounds the attempt to **negotiate HTTPS/mTLS** after TCP connects, without replacing certificate verification.

In **Apache HttpClient 5 Classic**, pool lease, connect, and TLS handshake can be configured via `RequestConfig`, `ConnectionConfig`, and `TlsConfig` as appropriate. In **Reactor Netty/WebClient**, the counterparts are `pendingAcquireTimeout`, DNS resolver `queryTimeout`, Netty `CONNECT_TIMEOUT_MILLIS`, and TLS `handshakeTimeout`. **JDK HttpClient** has different APIs and timer scopes and should not be assumed to offer the exact same knobs as those two stacks.

The decisive takeaway for the **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`** module is that **each timeout must serve a specific phase**, while **overall deadlines, retries, cancellation, idempotency, and resource release** must be designed together. Only when you can observe whether a request is waiting on **DNS, pool, TCP, or TLS** can you fix the true root cause instead of blindly raising every timeout and shifting risk onto other systems.
