# Distinguishing Connection, Request, and Socket Configuration

## 1. Why does an HTTP client need multiple configuration layers?

Suppose the Ordering service calls the Inventory API via Apache HttpClient 5. Three failures look identical from the business perspective:

1. A thread must **wait to acquire a connection from the pool** because all connections are in use.
2. The client obtained permission to use a connection, yet **could not establish a TCP connection** to the upstream.
3. The connection is active and the request was sent, but **the server did not send response data within the expected time**.

If you set a single `timeout = 3 seconds` without specifying which stage it governs, misconfiguration is easy. Moreover, a single TCP connection typically serves multiple HTTP requests over its lifetime, so properties of the **connection**, the **socket**, and the **request** cannot be treated as one and the same.

In the **Apache HttpClient 5** chapter of the **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`** module, the goal is to design reliable HTTP clients for service integration: URIs, headers, methods, responses, authentication, timeouts, retries, connection management, observability, and network fault testing. This lesson focuses on answering: **Which setting goes where, at which stage does it take effect, and what happens when they combine?**

After this lesson, you will be able to:

- Distinguish `ConnectionConfig`, `RequestConfig`, and `SocketConfig` in Apache HttpClient 5.
- Explain **pool lease timeout**, **connect timeout**, **response timeout**, and **socket I/O timeout**.
- Configure `PoolingHttpClientConnectionManager`, create a reusable `CloseableHttpClient`, and tune individual requests.
- Avoid misconceptions around end-to-end wait times, stale connections, TTL, retries, and TLS.
- Observe pool metrics and write controlled tests for pool exhaustion, connect failures, slow server responses, and interrupted body reads.

> **Version scope:** Examples focus on **Apache HttpClient 5.x Classic API**, particularly configuration APIs present in the 5.2+ line. Some setters moved or changed deprecation status across 5.x releases; when implementing, verify against the Javadoc of **the exact version pinned by your project**. Apache HttpClient 4.x uses different packages and APIs—do not copy 4.x code to 5.x.

## 2. Request lifecycle and where each timeout sits

An HTTP request using a connection pool may pass through these steps:

```mermaid
flowchart LR
    A["App calls execute"] --> B["Wait to lease connection from pool"]
    B --> C{"Reusable connection available?"}
    C -->|No| D["DNS / TCP connect / TLS"]
    C -->|Yes| E["Send HTTP request"]
    D --> E
    E --> F["Wait for response headers"]
    F --> G["Read response body"]
    G --> H["Consume/close response"]
    H --> I["Return or evict connection from pool"]
```

| Stage | Typically relevant configuration | Explanation |
| --- | --- | --- |
| Waiting to lease a connection from pool | `RequestConfig.connectionRequestTimeout` | How long a request may wait when the pool has not yet granted a connection |
| Establishing a new TCP connection | `ConnectionConfig.connectTimeout` | How long to wait to establish a new connection to the endpoint |
| Socket settings | `SocketConfig` and socket settings in `ConnectionConfig` | Socket-level I/O properties, such as read timeout and TCP_NODELAY |
| Waiting for response after sending | `RequestConfig.responseTimeout` | Request-level response wait limit; not automatically a deadline for the entire operation |
| Reading/consuming the response | Socket timeout, body handling, data limits | Depending on Classic transport, response timeout can affect socket I/O; streams must still be managed |
| Reusing or expiring connections | `ConnectionConfig.timeToLive`, `validateAfterInactivity`, keep-alive/eviction | Determines connection eligibility across multiple requests |

**Note:** the table above is a mental model for **Classic I/O**, not a guarantee that every stage always has an independent timer. DNS lookup, TLS handshake, proxy CONNECT, connection reuse, body streaming, and HTTP/2 can alter when timers apply. Individual timeouts do not create an **end-to-end deadline** propagated automatically across proxies or retries.

## 3. Quick comparison of the three configuration types

| Type | Question answered | Example properties | Usually placed on |
| --- | --- | --- | --- |
| **`ConnectionConfig`** | How is an **HTTP connection** established, kept alive, and revalidated? | `connectTimeout`, `socketTimeout`, `timeToLive`, `validateAfterInactivity` | `PoolingHttpClientConnectionManagerBuilder.setDefaultConnectionConfig(...)` |
| **`RequestConfig`** | How long should **this request execution** wait, and what HTTP policies apply? | `connectionRequestTimeout`, `responseTimeout`, redirects, expect-continue | Default on `HttpClientBuilder` or overridden per request |
| **`SocketConfig`** | What **socket-level properties** should the TCP socket have? | `soTimeout`, `tcpNoDelay`, `soKeepAlive`, socket buffers, `soLinger` | `PoolingHttpClientConnectionManagerBuilder.setDefaultSocketConfig(...)` |

All three configuration layers can coexist in a single HTTP client. There is **no design conflict** when one client has:

- A shared `ConnectionConfig` for connections to a partner API;
- A shared `SocketConfig` for sockets created by the manager;
- A default `RequestConfig`, while specific requests attach their own custom `RequestConfig`.

However, **do not sprinkle arbitrary numbers across every timeout field**. Establish a clear policy and measure behavior to explain which threshold took effect in each situation.

## 4. `ConnectionConfig`: connection-level policy

`ConnectionConfig` represents characteristics of connections created or managed by the connection manager. In modern Apache HttpClient 5.x releases, its builder typically includes:

| Property | Meaning | Easily confused with |
| --- | --- | --- |
| `setConnectTimeout(Timeout)` | Timeout when establishing a new connection | `connectionRequestTimeout`: merely the time *waiting for the pool to grant a connection* |
| `setSocketTimeout(Timeout)` | Socket I/O timeout at the connection-config level | `responseTimeout`: configured per request and may govern waiting for responses in Classic |
| `setTimeToLive(TimeValue)` | Configured maximum lifespan for a connection | Keep-alive idle timeout or request deadline |
| `setValidateAfterInactivity(TimeValue)` | How long a connection may sit idle before revalidation before reuse becomes necessary | Periodic pinging or guaranteeing the connection stays alive |

Example:

```java
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.core5.util.TimeValue;
import org.apache.hc.core5.util.Timeout;

ConnectionConfig connectionConfig = ConnectionConfig.custom()
        .setConnectTimeout(Timeout.ofSeconds(2))
        .setSocketTimeout(Timeout.ofSeconds(4))
        .setTimeToLive(TimeValue.ofMinutes(5))
        .setValidateAfterInactivity(TimeValue.ofSeconds(10))
        .build();
```

**What must not be inferred:** `connectTimeout(2s)` does not mean *the entire HTTP call* finishes in two seconds. The request may have waited in the pool before connecting; TLS may have separate handshake behavior; the response may arrive many seconds later.

### 4.1. TTL differs from idle timeout

**Time-to-live (TTL)** bounds the **age of a connection** from creation, regardless of whether it was busy or idle during that time. The connection manager checks eligibility, though a connection already leased may need to finish its work per its lifecycle; TTL is not a kill switch that aborts an active response at the exact moment the age expires.

**Idle timeout** refers to closing connections unused for a period of time. That is a separate concern, typically handled by eviction/keep-alive policies or dedicated configuration. For example, a connection with a 5-minute TTL can still be closed by a server or load balancer after 30 seconds of idleness.

### 4.2. validateAfterInactivity is not an active health check

If a connection sits in the pool for 15 seconds and `validateAfterInactivity` is 10 seconds, the manager may check the connection before leasing it again, depending on the implementation's policy and capabilities. It **does not** send pings every 10 seconds and **cannot** completely prevent the peer from closing the connection right after validation.

With long-lived TCP connections, a “stale connection” is normal: load balancers, proxies, or servers may have closed the socket before the client notices. The client must know **not to treat every reset as a business error**, and only retry when the operation is safe.

## 5. `SocketConfig`: I/O properties at the TCP socket layer

`SocketConfig` configures socket-level behavior. Common options:

| Property | Role | Limits to remember |
| --- | --- | --- |
| `setSoTimeout(Timeout)` | Timeout waiting for a socket read operation in Classic I/O | Not an absolute bound for downloading the entire body |
| `setTcpNoDelay(boolean)` | Enables/disables TCP_NODELAY (Nagle's algorithm) | Does not change the HTTP contract; evaluate by workload |
| `setSoKeepAlive(boolean)` | Controls OS-level TCP keepalive option | Not HTTP keep-alive and does not replace retries/timeouts |
| `setRcvBufSize(int)`, `setSndBufSize(int)` | Hints socket buffer sizes | OS may adjust or clamp values |
| `setSoLinger(TimeValue)` | Sets SO_LINGER behavior on socket close (if supported by API/version) | Not a request-processing timeout |

Example focusing on common properties:

```java
import org.apache.hc.core5.http.io.SocketConfig;
import org.apache.hc.core5.util.Timeout;

SocketConfig socketConfig = SocketConfig.custom()
        .setSoTimeout(Timeout.ofSeconds(4))
        .setTcpNoDelay(true)
        .setSoKeepAlive(true)
        .build();
```

**`SocketConfig.soTimeout` does not mean the socket closes automatically four seconds after creation.** On a blocking socket, a single read operation may block up to the configured interval when no data arrives. A server trickling a few bytes before each timeout expires can keep a response alive significantly longer. If the system needs an **8-second overall deadline**, an end-to-end control mechanism beyond socket read timeout is required.

### 5.1. Why do both `ConnectionConfig.socketTimeout` and `SocketConfig.soTimeout` exist?

The two APIs govern closely related aspects from **two configuration layers**. `SocketConfig` supplies settings when the manager creates/prepares a socket; `ConnectionConfig` can set a socket timeout tied to connection management policy; `RequestConfig.responseTimeout` can adjust the response wait time per **request execution**.

**Do not memorize an absolute precedence rule across every 5.x version, transport, and lifecycle point.** Actual behavior depends on the Apache HttpClient 5 version, connection manager type, Classic vs. Async transport, and whether the socket timeout is reapplied on lease or execution.

In practice, keep **socket-level and connection-level values consistent**, then test per-request overrides explicitly. If a timeout occurs, inspect the exception, actual elapsed timing, and proxy/server configuration to confirm which threshold fired.

## 6. `RequestConfig`: policy for a single request execution

`RequestConfig` configures options at the **request execution** level. In this lesson, the two most important fields are:

| Property | When is it checked? | Example |
| --- | --- | --- |
| `connectionRequestTimeout` | When the request tries to **lease** a connection from the connection manager/pool | Pool hit `maxConnPerRoute`; new request waits at most 1 second |
| `responseTimeout` | When the client awaits the response during request execution | Partner API responds slowly; fail rather than waiting forever |

Request config can also govern redirects, authentication, expect-continue, and other HTTP behaviors depending on version.

```java
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.core5.util.Timeout;

RequestConfig defaultRequestConfig = RequestConfig.custom()
        .setConnectionRequestTimeout(Timeout.ofSeconds(1))
        .setResponseTimeout(Timeout.ofSeconds(3))
        .setRedirectsEnabled(false)
        .build();
```

### 6.1. Connection request timeout differs from connect timeout

Suppose a pool allows **2 connections per route**. Both are busy downloading large bodies when a third request starts:

- The third request **does not yet have a socket**.
- It must **wait for the manager to grant/lease a connection**.
- If `connectionRequestTimeout` is one second and no connection frees up, the request can fail **before performing TCP connect or sending a single byte to the server**.

Raising `connectTimeout` from 2 to 10 seconds **will not solve** pool lease waiting. The proper investigation examines **leased**, **available**, and **pending** counts, pool limits, and response consumption/closing.

### 6.2. Response timeout differs from overall business deadline

`responseTimeout` typically bounds waiting for a response from the endpoint. In the **Classic blocking implementation**, it may be realized through the socket timeout while waiting for/reading the response. Therefore:

- It does not automatically cover total pool lease wait + DNS + TLS + body upload + retries.
- It **does not replace** body size limits, streaming cancellation, and business deadlines.
- On multiplexed transports such as HTTP/2, response timeout enforcement can differ; HttpClient 5 API docs note that some multiplexed transports do not support this mechanism identically.
- If request A needs a different wait time than request B, applying a per-request override via a dedicated `RequestConfig` is cleaner than mutating shared config across threads.

## 7. Connection pool is an additional management layer, not one of the three configs

`PoolingHttpClientConnectionManager` manages reusable connections and allows **multiple requests to contend for resources**. Settings such as `maxConnTotal` and `maxConnPerRoute` are **pool limits**; they do not belong to `RequestConfig`, `SocketConfig`, or `ConnectionConfig`.

```mermaid
flowchart TD
    R1["Request A"] --> P["Connection pool"]
    R2["Request B"] --> P
    R3["Request C"] --> P
    P --> L["Lease connection"]
    P --> Q["Pending / waiting for lease"]
    L --> S["Upstream API"]
    S --> X["Read/consume/close response"]
    X --> P
```

| Pool setting | Meaning | Consequence |
| --- | --- | --- |
| `maxConnTotal` | Caps total connections managed by the pool | Prevents unbounded connection growth across routes |
| `maxConnPerRoute` | Caps connections per route | A slow API can queue requests targeting the same route |
| Close/consume response | Returns resource appropriately to pool | Failing to close/read body can exhaust the pool |
| Evict idle/expired | Cleans up connections that should not remain open | Prevents buildup of expired or unused sockets |
| Pool statistics | Observe leased/available/pending/max | Distinguishes pool saturation from slow upstream |

**A route is not necessarily just the logical API's hostname.** Proxies, target hosts, schemes, ports, and transport routing affect route identity. Do not assume `maxConnPerRoute = 20` means every backend behind a load balancer receives at most 20 requests.

### 7.1. Pool limits are not rate limiting

A pool limits the number of connections in use; it does not enforce **20 requests/second**. One connection can serve many sequential requests, and HTTP/2 multiplexing carries multiple streams on one connection in supporting stacks. If a partner permits 100 requests/second, you need a dedicated **rate limiter**/concurrency policy beyond pool limits.

## 8. Combined Apache HttpClient 5 Classic example

The code below uses **Apache HttpClient 5.2+ Classic** to illustrate configuration across all three layers and the pool. Add the appropriate Apache HttpClient 5 dependency to your project. URLs are **example addresses**, not live APIs.

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;

import org.apache.hc.client5.http.classic.methods.HttpGet;
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.http.HttpEntity;
import org.apache.hc.core5.http.io.SocketConfig;
import org.apache.hc.core5.http.io.entity.EntityUtils;
import org.apache.hc.core5.util.TimeValue;
import org.apache.hc.core5.util.Timeout;

public final class InventoryClientExample {
    public static void main(String[] args) throws IOException {
        // 1. Connection lifecycle configuration.
        ConnectionConfig connectionConfig = ConnectionConfig.custom()
                .setConnectTimeout(Timeout.ofSeconds(2))
                .setSocketTimeout(Timeout.ofSeconds(4))
                .setTimeToLive(TimeValue.ofMinutes(5))
                .setValidateAfterInactivity(TimeValue.ofSeconds(10))
                .build();

        // 2. Basic socket properties.
        SocketConfig socketConfig = SocketConfig.custom()
                .setSoTimeout(Timeout.ofSeconds(4))
                .setTcpNoDelay(true)
                .setSoKeepAlive(true)
                .build();

        // 3. Default policy per request execution.
        RequestConfig requestConfig = RequestConfig.custom()
                .setConnectionRequestTimeout(Timeout.ofSeconds(1))
                .setResponseTimeout(Timeout.ofSeconds(3))
                .setRedirectsEnabled(false)
                .build();

        PoolingHttpClientConnectionManager manager =
                PoolingHttpClientConnectionManagerBuilder.create()
                        .setMaxConnTotal(100)
                        .setMaxConnPerRoute(20)
                        .setDefaultConnectionConfig(connectionConfig)
                        .setDefaultSocketConfig(socketConfig)
                        .build();

        // Client and connection manager are created once.
        try (CloseableHttpClient client = HttpClients.custom()
                .setConnectionManager(manager)
                .setDefaultRequestConfig(requestConfig)
                .build()) {

            HttpGet get = new HttpGet(
                    "https://inventory.example.com/v1/stocks/SKU-42");
            get.setHeader("Accept", "application/json");
            get.setHeader("X-Client-Name", "order-service");

            // This request has its own response wait time.
            get.setConfig(RequestConfig.copy(requestConfig)
                    .setResponseTimeout(Timeout.ofSeconds(2))
                    .build());

            String json = client.execute(get, response -> {
                int status = response.getCode();
                if (status != 200) {
                    throw new IOException("Inventory API returned HTTP " + status);
                }

                HttpEntity entity = response.getEntity();
                return entity == null
                        ? ""
                        : EntityUtils.toString(entity, StandardCharsets.UTF_8);
            });

            System.out.println("Received " + json.length() + " characters");
        }
    }
}
```

**How to read the example:**

1. `ConnectionConfig` and `SocketConfig` are supplied to the **connection manager**; requests do not spawn a new pool.
2. `maxConnTotal = 100` and `maxConnPerRoute = 20` govern the pool and **do not** replace timeouts.
3. `setDefaultRequestConfig` sets the default execution policy; `get.setConfig(...)` overrides `responseTimeout` only for **this request** using a copy without mutating shared config.
4. `client.execute(get, responseHandler)` ties response consumption to the client-managed lifecycle. When using APIs that return an open response directly, you must **close the response** and ensure the entity is handled properly.
5. The example maps `status != 200` to a technical error only for brevity; production code must inspect error bodies, `Retry-After`, request IDs, and the API contract.
6. Long-running applications should keep `CloseableHttpClient` as a **lifecycle-managed singleton/bean**, closing it only on shutdown. Never create and close the client on every request.

**Do not run examples against illustrative URLs to evaluate real networking.** Substitute a test server or an authorized endpoint with valid TLS certificates.

## 9. Request overrides: avoid mutating shared config across threads

Suppose APIs share one client:

| Endpoint | Suggested request config | Reason |
| --- | --- | --- |
| `GET /v1/stocks/{sku}` | Short response timeout | Lookup endpoint needs fast responses |
| `GET /v1/reports/{id}` | Response timeout suited to API profile | Report generation can be slow; overall deadline still needed |
| `POST /v1/payments` | Dedicated timeout and retry policy | Avoid uncertain outcomes and duplicate submissions |

**Never change a shared client's default config per request by mutating a shared object.** Builder-created configs like `RequestConfig` are policy objects; to vary one setting, derive a **new request config from the default**:

```java
RequestConfig reportRequestConfig = RequestConfig.copy(requestConfig)
        .setResponseTimeout(Timeout.ofSeconds(10))
        .build();

HttpGet report = new HttpGet(
        "https://inventory.example.com/v1/reports/R-42");
report.setConfig(reportRequestConfig);
```

In this snippet, `requestConfig` is the pre-built default policy. Retry behavior, body length limits, and overall deadline still need design outside `setResponseTimeout(...)`. A continuously streaming report cannot be bounded overall by a simple socket/read timeout.

## 10. Per-route configuration and multi-upstream traits

When one connection manager serves multiple APIs, each upstream may require:

- Different connect timeouts due to network latency;
- Different TTL policies because proxies/load balancers close idle connections differently;
- Dedicated concurrency limits so one slow upstream cannot exhaust the whole pool;
- Separate TLS, proxy, or authentication settings per contract.

Apache HttpClient 5 supports configuring certain policies **per route** on compatible connection managers; exact builder hooks and capabilities vary by version. Do not force a single `ConnectionConfig` everywhere just for convenience: a low-latency internal API and a cross-region partner API have different profiles.

**Distinguishing defaults from per-route/per-request:**

```text
Connection manager:
  default ConnectionConfig -> most routes
  route-specific policy    -> routes with special requirements
  SocketConfig             -> socket properties on creation/setup

HttpClient:
  default RequestConfig    -> requests without overrides

HttpRequest:
  custom RequestConfig     -> a specific call or endpoint type
```

With a pool shared across hosts, watch total leased, pending, and per-route connection counts together. If one slow API consumes nearly the entire total quota, consider per-route limits, bulkheads, or a separate client/pool for sensitive APIs. Do not blindly increase `maxConnTotal`, as that may merely shift overload onto the upstream.

## 11. How does Apache HttpClient 5 Classic differ from Async?

Apache HttpClient 5 includes both a **Classic blocking API** and an **Async API**. The classes in our examples use `CloseableHttpClient`/`PoolingHttpClientConnectionManager` from **Classic**. The Async client uses its own connection components and I/O config; do not mechanically copy Classic configuration to Async assuming identical semantics and capabilities.

| Aspect | Classic | Async |
| --- | --- | --- |
| Model | Synchronous calls, thread waits on I/O execution | Asynchronous I/O, completion callbacks/futures |
| Client | `CloseableHttpClient` | `CloseableHttpAsyncClient` |
| Connection management | Classic pooling manager | Async connection manager / I/O reactor |
| Socket timeout | Classic socket settings | Inspect Async stack's reactor timeouts and protocol handling |
| HTTP/2 multiplexing | Do not infer from Classic examples | Can use Async stack supporting HTTP/2 per version/config |

**When learning `SocketConfig`, check the package import too.** Seeing “socket” in both client models does not mean all setters or enforcement points behave identically. Under HTTP/2, one connection can carry multiple streams, making “timeout on a socket” different from “timeout per response.”

## 12. Integrating Apache HttpClient 5 into Spring RestClient

Spring MVC applications using `RestClient` can select Apache HttpClient 5 as the **HTTP transport** via Spring's `HttpComponentsClientHttpRequestFactory`. `RestClient` handles the fluent API, while the Apache connection manager owns the pool and connection/socket policies:

```java
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;

// apacheClient is a CloseableHttpClient already created/configured
// with the connection manager from the previous section.
HttpComponentsClientHttpRequestFactory factory =
        new HttpComponentsClientHttpRequestFactory(apacheClient);

RestClient restClient = RestClient.builder()
        .requestFactory(factory)
        .baseUrl("https://inventory.example.com")
        .build();

String body = restClient.get()
        .uri("/v1/stocks/{sku}", "SKU-42")
        .retrieve()
        .body(String.class);
```

**`apacheClient` is assumed to be already initialized**; the snippet is not standalone. With Spring Boot, components can be registered as beans so the framework manages their lifecycle. If multiple beans share a single manager/client, clearly establish **who closes the resource on shutdown**, avoiding one component closing the pool while another still uses it.

Adding a Spring layer **does not erase** Apache's timeouts; conversely, timeouts set on `HttpComponentsClientHttpRequestFactory` (if used) can interact with the underlying execution config. Do not assume setters with identical names across Spring versions map to the exact same Apache 5.x layer. **Verify your Spring version and integration layer** so values are not unexpectedly overridden or ignored.

## 13. Common misconceptions about timeouts

### 13.1. “A 2-second connect timeout means the whole request takes at most 2 seconds”

False. The client may wait for the pool, connect, complete TLS, send the request, wait for the response, read the body, and retry; each phase has its own duration. An overall 2-second deadline must be **coordinated at the business/operation level** and propagated across attempts where the API supports it.

### 13.2. “A 3-second response timeout guarantees the body finishes in 3 seconds”

There is no such guarantee. In Classic implementations, the timeout generally governs **waiting for I/O data/response**, not necessarily a wall-clock cap for downloading every byte of the body. A large body can arrive across many reads; streaming particularly requires an explicit deadline and size limit.

### 13.3. “Socket keepalive replaces HTTP keep-alive and stale validation”

No. TCP `SO_KEEPALIVE` is an OS-level option to detect certain dead connections; probe parameters may be controlled by the OS. **HTTP keep-alive** is connection reuse per HTTP and client/server policy. `validateAfterInactivity` checks idle connections prior to reuse; all three serve different purposes.

### 13.4. “Raising maxConnTotal makes every request faster”

Only when the actual bottleneck is connection scarcity and the upstream has spare capacity. If the server is overloaded or rate-limited, growing the pool can push more requests and trigger `429`/`503` or timeouts. Examine `leased`, `pending`, per-stage latency, and partner quotas together.

### 13.5. “A request timeout makes POST safe to retry”

No. If the server already processed `POST /payments` but the response was lost, the client can see a timeout even though the transaction succeeded. Retries must rely on idempotency, contracts, limits, and business state checks—never solely on a timeout exception.

## 14. Classifying errors by stage

| Symptom | Stage to investigate | Configuration / telemetry to inspect |
| --- | --- | --- |
| Many requests wait even though server responds quickly | **Pool lease** | `connectionRequestTimeout`, `maxConnPerRoute`, `getTotalStats().getPending()` |
| Cannot connect to IP/port | **TCP connect** | `connectTimeout`, route, DNS, firewall |
| SSL handshake fails | **TLS** | Truststore, hostname, TLS policy, proxy CONNECT, handshake timeout if configured |
| Server does not return response in time | **Waiting for response** | `responseTimeout`, application latency, gateway timeout |
| Slow or interrupted body read | **Socket read / entity streaming** | Socket timeout, body consumption, payload size, network reset |
| Request after idle period resets | **Connection reuse** | TTL, stale validation, LB idle timeout, connection eviction |
| `429 Too Many Requests` | **HTTP application/gateway policy** | Rate limits, quotas, `Retry-After`, concurrency |
| `502`/`503`/`504` | **HTTP intermediary/upstream** | Gateway/mesh logs, status, per-hop timeouts |

**Distinguish HTTP errors from I/O errors:** Receiving HTTP `503` means a server or intermediary **actually returned a response with a status**. If DNS/TCP/TLS fails before a response arrives, there is **no HTTP status** to read; never log “HTTP 500” as if the server responded. For clients using response handlers, application policy decides which statuses become exceptions.

Apache HttpClient may surface Java networking exceptions or HttpComponents-specific classes. Exact exception classes can depend on the scenario and version; base error classification on **phase, whether a response was received, and safe context**, rather than catching one exception class and attributing everything to one cause.

## 15. Observing the connection pool and request behavior

The connection manager provides diagnostic statistics. With `PoolingHttpClientConnectionManager`:

```java
import org.apache.hc.core5.pool.PoolStats;

PoolStats stats = manager.getTotalStats();

System.out.println("leased=" + stats.getLeased());
System.out.println("available=" + stats.getAvailable());
System.out.println("pending=" + stats.getPending());
System.out.println("max=" + stats.getMax());
```

`manager` and the pool were created as in the combined example. Export these values as properly named metrics with clear units rather than only printing them while debugging.

| Metric | Explanation |
| --- | --- |
| **Leased** | Number of connections currently borrowed/in use |
| **Available** | Connections in the pool eligible to be granted again |
| **Pending** | Connection lease requests currently waiting |
| **Max** | Current capacity limit of the pool |
| **Connect latency** | Duration of the connection phase when creating a new connection |
| **Request/response latency** | Call latency; separate per-attempt and total operation duration |
| **Status/error class** | Separate HTTP responses, transport errors, decode errors, and timeouts |

If `pending` repeatedly rises while `leased` sits near its limit, the pool is likely the bottleneck. If `pending = 0` while response latency is high, investigate the network, proxy, server processing, or body streaming. Also inspect per-route metrics and backend concurrency rather than concluding from a single snapshot.

Never log `Authorization`, `Cookie`, or raw response bodies when debugging timeouts. Tag metrics by normalized route, method, and status; avoid full URIs with user IDs as high-cardinality labels.

## 16. Connecting through proxies, TLS, and service meshes

In real systems, Apache HttpClient may connect through a **forward proxy**, an **API gateway**, or a service mesh instead of reaching the destination application directly. This changes how timeouts behave:

- **Connect timeout** may apply to the network hop the client directly connects to—such as a proxy—rather than the ultimate destination service.
- **HTTP CONNECT** for HTTPS over a forward proxy introduces a tunneling step; check proxy authentication policies and tunnel timeouts against your actual stack/version.
- **TLS handshake** may require its own timeout alongside TCP connect; **never** disable certificate/hostname verification to work around handshake failures.
- **Gateway upstream timeout** may return `504` **before** the client's response timeout fires.
- A **service mesh** may retry, load-balance, or terminate mTLS at each hop. If the application also retries, actual backend attempts can exceed business calls.

For example, suppose the client waits 5 seconds for a response while the gateway has a 2-second upstream timeout. After 2 seconds, the client may receive **HTTP `504`**, not a 5-second socket timeout. That is a valid HTTP response from the gateway and should be classified using status and tracing.

**Remember:** Apache HttpClient governs client-side wait times, not every timer inside proxies, gateways, load balancers, and servers. Build an end-to-end timeout budget, then tune each hop's timeout accordingly.

## 17. Testing matrix for the three configuration layers

Use an HTTP test server and, when needed, a mock proxy or gateway. Count how many requests actually reached the backend, inspect pool stats, and verify exceptions/statuses. **Do not assert solely using `Thread.sleep` wall-clock timings**, because results depend on the OS scheduler; use deterministic synchronization with reasonable tolerances.

| Scenario | How to reproduce | Expected verification |
| --- | --- | --- |
| **Pool lease timeout** | `maxConnPerRoute=1`; hold response A open while request B arrives | B waits and fails per `connectionRequestTimeout`; may never reach server |
| **Connect timeout** | Target fails to complete TCP connect within limit | Connect stage fails appropriately; not confused with lease timeout |
| **Response timeout** | Server accepts request but delays response | Request fails per timeout policy unless an intermediary replies sooner |
| **Socket read timeout** | Server sends headers/part of body then stops sending | Body read does not hang forever; resources closed |
| **Slow response still sending bytes** | Server trickles chunks steadily | Verifies read timeout is not a wall-clock cap for the entire body |
| **Request override** | Default response timeout 3 s; request A overrides to 1 s | A behaves differently from B without mutating shared config |
| **Connection reuse** | Two sequential requests on the same route | Verify pool reuse; do not open a new connection per request |
| **Connection TTL expired** | Keep pool running past TTL then send next request | Expired connections are not reused beyond policy |
| **Stale connection** | Proxy/LB closes idle connection | Client handles error/reconnect cleanly; retries only when safe |
| **Leaked pool** | Omit consuming/closing response on an error branch | Observe `leased`/`pending` rising; fix lifecycle |
| **HTTP `429`** | Test server returns `429` + `Retry-After` | Parse status/header, throttle rate, enforce retry policy |
| **Gateway `504`** | Proxy returns `504` before client response timeout | Distinguish HTTP response from proxy vs. timeout exception |
| **TLS failure** | Invalid certificate or wrong hostname | Fail securely without bypassing TLS |
| **POST processed then response lost** | Backend records transaction then resets connection | No duplicate send without idempotency/reconciliation |

### 17.1. Verifying the pool got its connection back

Once a request completes and the response is consumed/closed properly, `leased` decreases accordingly and `available` can rise if the connection remains eligible for reuse. Tests should cover:

1. Small successful response;
2. Error status response;
3. Large or partially read body;
4. Exception during body parsing;
5. Timeout/disconnect while receiving the body.

Do not conclude there is a leak from a single snapshot; check after synchronous work completes while accounting for any asynchronous eviction or cleanup tasks.

## 18. Checklist for choosing values and placement

When implementing an Apache HttpClient 5 Classic client, answer:

1. **Are you strictly on Apache HttpClient 5.x?** Import `org.apache.hc.client5...` and `org.apache.hc.core5...`, never mixing HttpClient 4.x APIs.
2. **Who owns the connection manager?** Application-wide shared pool or separate per upstream/domain? How is shutdown cleanup wired?
3. **Pool limits:** Are `maxConnTotal`/`maxConnPerRoute` grounded in load and upstream quotas? Are pending/leased tracked?
4. **ConnectionConfig:** What connect timeout, TTL, validate-after-inactivity, and connection-level socket timeout are needed?
5. **SocketConfig:** Do you actually need to customize `SO_TIMEOUT`, TCP_NODELAY, or SO_KEEPALIVE? Have you verified impact and overrides?
6. **RequestConfig:** What are the lease timeout and response timeout? Are redirects and expect-continue aligned with the contract?
7. **Per-request overrides:** Do endpoints needing different timeouts build `RequestConfig.copy(default)` attached to the request instead of mutating shared config?
8. **Overall deadline:** Does total allowed time from call start to result account for DNS, TLS, queuing, retries, and body reads?
9. **Retry/idempotency:** If a request reached the server but the response was lost, does the app know the safe next step?
10. **Observability and testing:** Have you tested pool saturation, connect failures, read stalls, stale connections, 429/503/504, and body lifecycles?

## 19. Summary

**`ConnectionConfig`**, **`RequestConfig`**, and **`SocketConfig`** address three different scopes of an HTTP client:

- **`ConnectionConfig`:** connection setup and lifecycle policies, such as connect timeout, TTL, post-idle validation, and connection-level socket timeout.
- **`RequestConfig`:** per-request execution behavior, notably waiting to **lease a connection from the pool** and **waiting for a response**, plus other HTTP options.
- **`SocketConfig`:** TCP socket properties such as read timeout, TCP_NODELAY, and TCP keepalive.

The **connection pool** is a fourth layer to consider separately because `maxConnTotal`/`maxConnPerRoute` govern connection counts and lease contention. In Spring projects, `RestClient` can use Apache HttpClient 5 via `HttpComponentsClientHttpRequestFactory`, keeping transport configuration inside the Apache manager/client.

A reliable HTTP client does not come from raising every timeout or connection limit. Place configurations at the right **lifecycle stage**, design an overall deadline, handle response/body lifecycles properly, coordinate safe retries, and test hard-to-reproduce faults with an HTTP test server. Only when you know whether a request is **waiting for the pool, connecting, awaiting a response, or reading the body** can you fix the true root cause.
