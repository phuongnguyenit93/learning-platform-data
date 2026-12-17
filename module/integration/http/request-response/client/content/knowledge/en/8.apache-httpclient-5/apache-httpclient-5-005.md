# Connection Request Timeout, Connect Timeout, and Response Timeout

When an application calls an external service using Apache HttpClient 5, a request can end up waiting at several points: **waiting for an available connection in the pool**, **waiting to open a new connection to the server**, or **waiting for the server to send a response**. Lumping all of these into a single “3-second timeout” makes it hard to tell which resource is held, which stage of the upstream is slow, and how failures should be handled.

This lesson belongs to the **Apache HttpClient 5** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` module. We distinguish the three primary timeouts of Apache HttpClient 5 classic, configure them using `RequestConfig` and `ConnectionConfig`, combine them with connection pooling, apply per-request overrides, integrate with Spring Framework 6.1, and test abnormal network scenarios. These decisions must align with the application's business deadlines, retries, authentication, observability, and connection lifecycles.

## 1. Three timeouts protect three distinct stages

Suppose `OrderService` calls `GET /v1/stock?sku=ABC-123` on the Inventory API. A pooled HTTP client may go through three steps before returning a response:

1. **Connection request timeout:** waiting for the connection manager to lease a suitable connection from the pool.
2. **Connect timeout:** if no reusable connection exists, opening a new connection to the target.
3. **Response timeout:** after sending the request, waiting for the server's response within the configured limit.

| Timeout | Apache HttpClient 5 API | Stage bounded | Diagnostic question |
|---|---|---|---|
| **Connection request timeout** | `RequestConfig.setConnectionRequestTimeout(Timeout)` | Waiting to lease a connection from the connection manager, usually a pool | Is the pool exhausted or are connections held too long? |
| **Connect timeout** | `ConnectionConfig.setConnectTimeout(Timeout)` | Establishing a new connection to the endpoint | Can TCP/the new connection path be established in time? |
| **Response timeout** | `RequestConfig.setResponseTimeout(Timeout)` | Waiting for a response on a request per transport semantics | Is the server/gateway responding in time? |

The three limits do not replace each other. If the pool is exhausted, a request can hit connection request timeout **before any new connection is opened**. If the pool allocates a new connection slot, establishing it can hit connect timeout. If the connection succeeds yet the server stays silent, response timeout becomes directly relevant.

```mermaid
sequenceDiagram
    participant A as Application
    participant P as Connection pool
    participant N as Network / Server
    A->>P: Request connection lease
    alt Pool has no suitable connection free
        P-->>A: Wait up to connection request timeout
        P-->>A: Grant free connection
    else Reusable connection granted
        P-->>A: Grant connection
    end
    opt New connection required
        A->>N: Open TCP/TLS connection
        Note over A,N: Connect timeout
    end
    A->>N: Send HTTP request
    N-->>A: Response headers / body
    Note over A,N: Response timeout and socket I/O policy
```

This diagram shows the conceptual flow of the classic client. Actual timer start/stop points also depend on transport, route, proxy, and request type. Do not mechanically add the three timeouts and treat the sum as an exact business deadline.

## 2. Connection request timeout: waiting for the pool to grant a connection

### 2.1. What does the pool solve?

A pooled connection manager retains established connections so subsequent requests can reuse them. Under concurrent load, each request needs a connection matching its route (target/network path). If every connection for that route is in use, a new request must **wait for a connection to be returned to the pool**.

For example, a pool capped at 10 connections for the Inventory API:

```text
10 requests holding 10 connections
             │
             ▼
11th request asks for a connection
             │
             ▼
Wait for a connection to return to pool
             │
       ┌─────┴─────┐
       ▼           ▼
Connection      Connection request timeout expires
returned        → request fails before connect/send
       │
       ▼
11th request proceeds
```

If a response body is not consumed/closed properly, the connection may not return to the pool promptly. Connection request timeouts then rise even while the server is healthy. Another cause is setting `maxConnPerRoute` too low for legitimate traffic.

### 2.2. Configuring via RequestConfig

`RequestConfig` is where you configure how long to wait for a connection from the connection manager:

```java
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.core5.util.Timeout;

RequestConfig requestConfig = RequestConfig.custom()
        .setConnectionRequestTimeout(Timeout.ofMilliseconds(300))
        .build();
```

Here, 300 ms is the maximum time the client waits to be granted a connection. When the pool cannot satisfy the request within that window, the call can fail with a connection request timeout exception (such as `ConnectionRequestTimeoutException` in HC5). This is a **pool/lease resource error**, not the server returning HTTP `503` and not a connect timeout.

If a pooling connection manager is not used, pool-lease waiting may not apply in the same way. Always inspect the actual connection manager, pool limits, and call path.

### 2.3. Increasing the pool is not always the fix

When connection request timeouts occur, examine:

- Concurrent requests per route.
- Whether `maxConnPerRoute` and `maxConnTotal` fit the workload.
- Whether response bodies are fully read/closed, or holding connections too long.
- Whether slow upstreams keep each connection occupied longer.
- Whether aggressive retries are inflating pool wait queues.
- Whether long-running endpoints/file uploads monopolize connections and starve short calls.

Making the pool too large pushes more concurrent requests downstream, overloading the upstream and lengthening processing times. Pair pool sizing with concurrency limits, bulkheads, timeouts, and downstream capacity.

## 3. Connect timeout: bounding new connection setup

Connect timeout applies when the client must establish a new connection. With HTTPS, connection setup may also involve proxy tunneling and TLS handshakes depending on architecture; do not assume one timer covers every step identically without checking the transport.

In Apache HttpClient 5 classic, the connect timeout is set on `ConnectionConfig`:

```java
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.core5.util.Timeout;

ConnectionConfig connectionConfig = ConnectionConfig.custom()
        .setConnectTimeout(Timeout.ofMilliseconds(700))
        .build();
```

Then attach it as the default configuration on the connection manager:

```java
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;

PoolingHttpClientConnectionManager connectionManager =
        PoolingHttpClientConnectionManagerBuilder.create()
                .setDefaultConnectionConfig(connectionConfig)
                .setMaxConnTotal(100)
                .setMaxConnPerRoute(20)
                .build();
```

`ConnectionConfig` applies at the connection manager/connection layer. It also holds options such as socket timeout and TTL as needed; connect timeout is not a request-processing timeout.

### Connect timeout only matters when a new connection is needed

If the pool already holds a valid reusable connection, the request does not open a new TCP connection. In that case, connect timeout does not limit server processing time. A call can wait much longer for a response even with connect timeout set to 300 ms.

### Connection refused vs. connect timeout

| Observation | Evidence | Initial classification |
|---|---|---|
| TCP rejected immediately | Target actively refuses new connection | Connect/network error, usually fails fast |
| Opening connection fails to finish in time | New connection waits past configured limit | Connect timeout |
| DNS fails to resolve | Host address cannot be found | DNS/network error; not a connect timeout by default |
| Invalid TLS certificate | Trusted channel cannot be established | TLS/security configuration error |
| Reused connection, slow server | Connection already open, response delayed | Response timeout or socket I/O timeout depending on situation |

Never disable TLS certificate validation to bypass connect failures. Fix the CA/truststore, hostname, mTLS, proxy, and route configuration at the root cause.

## 4. Response timeout: waiting for a reply after sending the request

`RequestConfig.setResponseTimeout(Timeout)` sets the response wait limit for a request. Example:

```java
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.core5.util.Timeout;

RequestConfig requestConfig = RequestConfig.custom()
        .setConnectionRequestTimeout(Timeout.ofMilliseconds(300))
        .setResponseTimeout(Timeout.ofSeconds(2))
        .build();
```

Response timeout differs from connect timeout in that a connection has been granted and the request may already be sent. If the Inventory API takes too long, the client should not hold resources indefinitely.

### Response timeout is not the overall business deadline

A request may go through pool lease, connection setup, body transmission, response wait, and body processing. A business flow may also call multiple endpoints and retry. A single request's response timeout **does not automatically set a deadline for all those other steps**.

### Response timeout and socket timeout

Apache HttpClient 5 also provides `ConnectionConfig.setSocketTimeout(Timeout)` to set a default socket I/O timeout on connections. The two configurations have different scopes:

| Configuration | Initial meaning | Where it lives |
|---|---|---|
| `RequestConfig.setResponseTimeout(...)` | Response wait limit for a request | `RequestConfig`, configurable globally or per request |
| `ConnectionConfig.setSocketTimeout(...)` | Default socket I/O timeout for connections | `ConnectionConfig` on the connection manager |

Socket timeout typically limits waiting for data between read operations, not a single timer covering the entire body regardless of byte count. Nor should response timeout be treated as an end-to-end SLA for parsing, DB persistence, or stream processing after the response is handed off. Check the specific minor version and transport docs if you need exact guarantees on whether timeouts govern headers alone or body reads too.

Example setting a default socket timeout:

```java
ConnectionConfig connectionConfig = ConnectionConfig.custom()
        .setConnectTimeout(Timeout.ofMilliseconds(700))
        .setSocketTimeout(Timeout.ofSeconds(4))
        .build();
```

If a specific request needs a distinct response timeout, override it in that request's `RequestConfig`. Avoid scattering multiple timers with unclear precedence that make failures hard to diagnose.

## 5. Complete Apache HttpClient 5 classic setup with connection pool

The following example combines all configuration pieces:

- Pool with total and per-route limits.
- Connect timeout for new connections.
- Default socket timeout on connections.
- Connection request timeout for waiting on a lease.
- Response timeout for requests.
- Reused client with explicit connection manager lifecycle.

```java
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.util.Timeout;

public final class ApacheClientFactory {
    public static CloseableHttpClient create() {
        ConnectionConfig connectionConfig = ConnectionConfig.custom()
                .setConnectTimeout(Timeout.ofMilliseconds(700))
                .setSocketTimeout(Timeout.ofSeconds(4))
                .build();

        PoolingHttpClientConnectionManager connectionManager =
                PoolingHttpClientConnectionManagerBuilder.create()
                        .setDefaultConnectionConfig(connectionConfig)
                        .setMaxConnTotal(100)
                        .setMaxConnPerRoute(20)
                        .build();

        RequestConfig requestConfig = RequestConfig.custom()
                .setConnectionRequestTimeout(Timeout.ofMilliseconds(300))
                .setResponseTimeout(Timeout.ofSeconds(2))
                .build();

        return HttpClients.custom()
                .setConnectionManager(connectionManager)
                .setDefaultRequestConfig(requestConfig)
                .evictExpiredConnections()
                .build();
    }
}
```

The values 700 ms, 4 seconds, 300 ms, and 2 seconds are **illustrative only**, not universal recommendations. Choose values based on p95/p99 latency, pool contention, upstream processing times, and business deadlines.

The client should live across the application lifecycle. Example in a short-lived program:

```java
try (CloseableHttpClient client = ApacheClientFactory.create()) {
    // Execute needed requests using the same client.
}
// Client closes when the program exits.
```

In Spring applications, create the client/connection manager as a singleton bean and close it when the application context stops. Never call `ApacheClientFactory.create()` per request; doing so destroys connection reuse, increases TLS/TCP overhead, and pressures system resources.

## 6. Setting per-request timeouts

One client often calls multiple endpoints with different SLAs. Keep defaults on the client and override `RequestConfig` for a specific request.

```java
import java.net.URI;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.classic.methods.HttpGet;
import org.apache.hc.core5.util.Timeout;

RequestConfig fastRequestConfig = RequestConfig.custom()
        .setConnectionRequestTimeout(Timeout.ofMilliseconds(150))
        .setResponseTimeout(Timeout.ofMilliseconds(500))
        .build();

HttpGet healthRequest = new HttpGet(
        URI.create("https://inventory.example.com/health"));
healthRequest.setConfig(fastRequestConfig);
```

A health check endpoint might have a 500 ms response timeout, while large reports are allowed longer waits. However, a longer timeout does not mean an endpoint should monopolize the connection pool; isolate workloads or cap concurrency if slow endpoints interfere with fast calls.

`RequestConfig` instances should come from explicit policies. Avoid scattering ad-hoc numbers across callers where tuning becomes inconsistent and hard to align with business deadlines.

## 7. Sending requests and distinguishing statuses from timeout/transport errors

Example using Apache HttpClient 5 classic's response handler to process status and consume the body inside the same callback:

```java
import java.io.IOException;
import org.apache.hc.client5.http.classic.methods.HttpGet;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.core5.http.HttpEntity;
import org.apache.hc.core5.http.io.entity.EntityUtils;

public final class InventoryApacheGateway {
    private final CloseableHttpClient client;

    public InventoryApacheGateway(CloseableHttpClient client) {
        this.client = client;
    }

    public String getStockJson(String uri) throws IOException {
        HttpGet request = new HttpGet(uri);

        return client.execute(request, response -> {
            int status = response.getCode();
            HttpEntity entity = response.getEntity();
            String body = entity == null
                    ? ""
                    : EntityUtils.toString(entity);

            if (status == 404) {
                throw new ProductNotFoundException();
            }
            if (status < 200 || status >= 300) {
                throw new DownstreamHttpException(status, body);
            }
            if (status == 204) {
                return "";
            }
            if (body.isEmpty()) {
                throw new IllegalStateException(
                        "Response body is missing");
            }
            return body;
        });
    }

    static final class ProductNotFoundException
            extends RuntimeException {}

    static final class DownstreamHttpException
            extends RuntimeException {
        final int status;
        DownstreamHttpException(int status, String body) {
            super("Downstream HTTP " + status + ": " + body);
            this.status = status;
        }
    }
}
```

This example focuses on **HTTP status codes only being handled once a response is received**. In production:

- Validate `Content-Type` before parsing JSON and validate the schema.
- Bound response body size; never read an unbounded payload onto the heap.
- Never put raw error bodies containing tokens or personal data into exceptions or logs.
- Use distinct error types for lease timeout, connect, response, and decode failures; inspect the root cause of `IOException`.
- For `404`, map to “product not found” only when the endpoint contract defines that exact meaning.

The response handler lets the client process/consume the response and release resources according to the execution lifecycle. If using an API that returns a response/stream directly, make sure the body is consumed or closed so the connection can be reused.

### Distinguishing common errors

| Situation | Error category | HTTP status? | Diagnostic action |
|---|---|---|---|
| Pool wait took too long | Connection request timeout | No | Inspect pool stats, response body lifecycle, max per route |
| Opening new connection took too long | Connect timeout | No | Inspect DNS, route, TCP, proxy/TLS |
| Request sent but no response arrived | Response timeout | No complete response for caller | Inspect upstream latency, gateway, and request ID if present |
| Server returned `504 Gateway Timeout` | HTTP error | **Yes: 504** | Preserve status and error body/headers |
| Server returned `503 Service Unavailable` | HTTP error | **Yes: 503** | Check `Retry-After` and retry policy |
| Response body truncated | I/O/response read failure | Headers may have arrived, but body is incomplete | Do not parse partial body as success |
| Malformed JSON | Decode error | Possibly status 2xx | Preserve response status and classify parser error |
| Valid JSON violating schema | Contract/validation error | Possibly status 2xx | Report integration data error; do not retry verbatim |

Do not label every timeout exception as HTTP `504`. `504` is a status actively sent by a gateway; a local timeout means the client ran out of wait time and may have no response.

## 8. Integrating with Spring Framework 6.1 and Spring Boot 3.3

Spring `RestClient`/`WebClient` are application-level APIs; Apache HttpClient 5 can serve as the underlying transport in certain setups. With Spring Framework 6.1, `HttpComponentsClientHttpRequestFactory` bridges Spring's blocking client to Apache HttpClient 5 classic.

Example creating an Apache client and wiring it into `RestClient`:

```java
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

@Configuration
public class InventoryRestConfiguration {
    @Bean(destroyMethod = "close")
    CloseableHttpClient apacheHttpClient() {
        return ApacheClientFactory.create();
    }

    @Bean
    RestClient inventoryRestClient(CloseableHttpClient apacheHttpClient) {
        HttpComponentsClientHttpRequestFactory factory =
                new HttpComponentsClientHttpRequestFactory(apacheHttpClient);

        return RestClient.builder()
                .baseUrl("https://inventory.example.com")
                .requestFactory(factory)
                .build();
    }
}
```

The `CloseableHttpClient` bean is lifecycle-managed; when the application stops, Spring invokes its close method per bean configuration. If a factory also manages closing a client independently, avoid double-closing or closing the client early while requests are active.

**Note:** effective timeouts in Spring depend on the request factory and transport. When wiring Apache HttpClient 5, the timeouts in Apache's `RequestConfig`/`ConnectionConfig` are what need inspection. Do not assume a `setReadTimeout` property on a factory maps identically to all three Apache timeouts.

For `WebClient`, the transport is typically a reactive connector (such as Reactor Netty); you cannot plug in an Apache **classic blocking client** and expect reactive non-blocking semantics. Apache HttpClient 5 has its own async API, requiring the corresponding async connection manager/client and configuration. Select the transport by execution model, not merely by library name.

## 9. Connection pool: total and per-route limits

Pooling reduces connection setup cost while creating a finite shared resource. Apache HttpClient 5 classic can configure:

- `maxConnTotal`: maximum connections across the entire pool.
- `maxConnPerRoute`: maximum connections for a single route.
- `connectionRequestTimeout`: time spent waiting for a connection when none is available in the pool.
- `connectTimeout`: time to establish a new connection.
- `responseTimeout`: request response wait limit.
- `socketTimeout`: default socket I/O timeout from connection config.

Example pool with 100 total connections and at most 20 per route:

```text
Route Inventory API: 20 connections
Route Pricing API:   20 connections
Route Payment API:   20 connections
Route Other APIs:    use remaining capacity, subject to route limits
Pool total:          max 100 connections
```

Per-route limits keep one upstream from monopolizing the whole pool. Still, if the application has 500 concurrent requests to one route capped at 20 connections, the remaining requests wait for a lease. Too short a connection request timeout creates errors even when the upstream is healthy; too long a timeout grows queues and memory.

### Signs the pool is the bottleneck

- Connection request timeouts rise while connect timeouts stay flat.
- Pool leased connections remain near max.
- Pending requests rise while upstream latency is normal or only slightly elevated.
- Unclosed/unconsumed response bodies hold connections open.
- One high-volume route causes other calls to wait.

Collect pool stats per route alongside request durations and concurrency. Do not blindly raise max connections; determine how much concurrency the downstream can sustain and whether the application has resources to process it.

## 10. Overall deadline and retries are not provided automatically by the three timeouts

Suppose a business operation has a 1,500 ms deadline and a request experiences:

```text
Pool lease wait:         150 ms
New connect:             300 ms
Response wait:           500 ms
Retry backoff:           100 ms
Second attempt:          500 ms
Internal processing:     150 ms
                        -------
Illustrative total:    1,700 ms  → exceeds 1,500 ms deadline
```

The three individual timeouts do not guarantee this sum stays below the deadline. When retrying, the application must:

1. Use a monotonic clock (such as `System.nanoTime()`) to track remaining time.
2. Before requesting a connection or starting the next attempt, verify enough budget remains.
3. Cap per-attempt request/response timeouts to the remaining budget per policy.
4. Account for backoff, serialization, body reads, and business processing.
5. Never retry side-effecting requests whose previous outcome is undetermined.

A request can hit a response timeout after the server already finished processing. For `POST /payments`, require an idempotency key or a status-reconciliation API. For `GET /stock`, bounded retries are usually safer, yet still bound by deadline and quotas.

### Retries do not fix misconfiguration

| Error group | Can retries help? | Caveat |
|---|---|---|
| Pool lease timeout under traffic spike | Possibly, if concurrency drops and deadline remains | Immediate retry can lengthen queues |
| Transient connect timeout | Possibly, with bounded count and backoff | Do not infinitely retry persistent TLS/DNS misconfigurations |
| Response timeout on GET | Possibly, if upstream is briefly slow and budget remains | Watch upstream latency and attempt count |
| Response timeout on POST | Only when idempotency/reconciliation is guaranteed | Side effects may already have occurred |
| HTTP `400`/`415` | Usually no | Fix request/contract |
| HTTP `429`/`503` | Possibly per `Retry-After` and contract | Bound load and deadline |
| JSON/schema decode error | Usually no | Retrying identical data rarely fixes a deterministic bug |

## 11. Timeout values must come from operational targets

No single set of numbers fits every downstream. Measure:

- Upstream p50/p95/p99 latency per operation.
- Rate of new connects versus connection reuse.
- Pool leased/pending/max per route.
- Upload/download duration and body sizes.
- Per-phase timeouts, retry counts, and total business duration.
- Concurrency limits and quotas published by the partner.

For example, a fast inventory lookup API might set connection request timeout 100–200 ms, connect timeout 300–500 ms, and response timeout 500–800 ms **if real measurements justify them**. A large report endpoint may need a longer response timeout, yet should use a dedicated route/pool or concurrency budget so it does not starve short calls.

Watch out for special values:

- `Timeout.ofMilliseconds(0)` or zero duration can mean infinite/unlimited depending on Apache Core 5 API and configuration; never use 0 intending “fail immediately.”
- Negative timeouts are not valid configuration values under normal circumstances.
- When fast failure is desired, pick an explicit small positive timeout or reject before queuing per policy; do not infer semantics from zero.
- Defaults can change across minor versions, so configure critical integrations explicitly.

## 12. Testing the three timeouts separately

A single “server sleeps 2 seconds” test cannot verify all three timeout types. Each stage must be exercised explicitly.

| Scenario | Test setup | Expectation |
|---|---|---|
| **Connection request timeout** | Pool allows 1 connection; first request holds connection; second requests lease | Second request hits lease timeout before sending |
| **Connect timeout** | Use network fault injection/proxy so new connection never completes | Connect stage fails appropriately; not confused with lease timeout |
| **Connection refused** | TCP port has no listener | Fast connection error, not mistaken for timeout |
| **Response timeout** | Server accepts connection/request but deliberately withholds response past limit | Request response timeout fires |
| **Connection reuse** | Send multiple requests on same route through pool; subsequent server response is slow | Do not mistake connect timeout for a response limit |
| **Socket read inactivity** | Server drips response slowly or stalls mid-body | Verify socket timeout and response timeout per transport |
| **Truncated body** | Server sends headers and partial body then closes socket | I/O error; never use partial payload |
| **HTTP 504** | Mock server returns status 504 in time | HTTP error with status, not a local timeout |
| **Multi-route pool saturation** | Saturate one route while monitoring another | Per-route/bulkhead isolation works properly |
| **POST timeout after processing** | Server commits transaction then delays response | No duplicate transaction created on retry |

### 12.1. Testing connection request timeout

A test can use a pool capped at one connection:

1. Request A acquires the connection and holds its response body unconsumed/unclosed for a controlled interval.
2. Request B targets the same route and requests a second connection.
3. The pool cannot grant a connection because max per route is 1.
4. Request B must terminate per `connectionRequestTimeout`.
5. Close/consume response A; verify the connection returns to the pool and a subsequent request succeeds.

When writing tests, coordinate ordering with latches/barriers rather than unreliable `Thread.sleep()` calls. A response handler that reads the whole body may return the connection too fast; to hold the lease, the test must deliberately hold the response/stream and release it in a `finally` block.

### 12.2. Testing connect timeout

A server handler sleeping after receiving a request **does not test connect timeout**, because the TCP connection already succeeded. You need a proxy or network fault injection that stalls new connection establishment. Verify the test truly opens a new connection rather than reusing an old pooled one.

### 12.3. Testing response timeout

Have a mock server accept the connection, read the request, and delay response headers longer than the response timeout. The client has then passed pool acquisition and connection setup, isolating the response wait stage. Another test should send headers promptly yet trickle the body slowly to observe your transport's body-read/socket timeout behavior.

## 13. Observability: recording the right timeout stage

A single metric `http_client_timeout_total` cannot pinpoint the cause. Classify at least:

| Attribute | Example | Meaning |
|---|---|---|
| `downstream.service` | `inventory` | Target service |
| `operation` | `get-stock` | Templated endpoint |
| `timeout.phase` | `pool_lease`, `connect`, `response`, `business_deadline` | Stage where budget expired |
| `http.status_code` | `503` or absent | Record only when an HTTP response was truly received |
| `pool.leased` | `20` | Connections currently in use |
| `pool.pending` | `15` | Requests waiting for a connection |
| `pool.max_per_route` | `20` | Per-route limit |
| `duration_ms` | `420` | Duration measured by monotonic clock |
| `retry.attempt` | `1`, `2` | Attempt count |

Never tag `http.status_code=504` on a connection request timeout or connect timeout. When no response exists, explicitly record **no HTTP status** and use the appropriate failure kind.

Logs/traces should include request ID, route template, relevant pool stats, and exception cause chain. Never log access tokens, cookies, sensitive raw bodies, or URLs containing customer identifiers. Avoid dynamic routes as high-cardinality metric labels.

## 14. Spring RestClient integration and facade boundaries

In Spring Framework 6.1, `HttpComponentsClientHttpRequestFactory` enables `RestClient` to use Apache HttpClient 5 classic:

```java
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

@Configuration
public class DownstreamConfiguration {
    @Bean(destroyMethod = "close")
    CloseableHttpClient apacheClient() {
        return ApacheClientFactory.create();
    }

    @Bean
    RestClient inventoryClient(CloseableHttpClient apacheClient) {
        HttpComponentsClientHttpRequestFactory factory =
                new HttpComponentsClientHttpRequestFactory(apacheClient);

        return RestClient.builder()
                .baseUrl("https://inventory.example.com")
                .requestFactory(factory)
                .build();
    }
}
```

In this model, `RestClient` provides the synchronous calling API, while the pool and timeouts in the example are managed by Apache HttpClient 5. Avoid setting a separate set of timeouts on the factory without understanding precedence and how they are applied. Verify the exact minor versions of Spring and Apache in dependency management.

With `WebClient`, never use a blocking Apache classic client as a reactive connector. If Apache HttpClient 5 async is needed, configure the corresponding async client/connection manager or choose another reactive transport. Reactor Netty, Reactor pipelines, and Apache async client timeouts have separate APIs and semantics; do not transfer classic settings verbatim.

## 15. Synthesis scenario: three timeouts in an ordering flow

Suppose an ordering system has these dependencies:

- Inventory API: `GET /stock`, requires fast responses.
- Pricing API: `GET /prices/{sku}`, may be slower.
- Payment API: `POST /payments`, has side effects and supports an idempotency key.

The entire flow has a **1,500 ms** deadline. An illustrative policy:

```text
Inventory route:
  connection request timeout: 150 ms
  connect timeout:             300 ms
  response timeout:            450 ms

Pricing route:
  connection request timeout: 200 ms
  connect timeout:             400 ms
  response timeout:            600 ms

Payment route:
  connection request timeout: 150 ms
  connect timeout:             400 ms
  response timeout:            650 ms
  idempotency key:             required by contract
```

These numbers must not be added together to claim each request can take at most the sum of all three. They cap distinct phases, and a phase might not happen at all (e.g., connection reuse). Furthermore, multiple calls may run in parallel or sequentially. The 1,500 ms deadline must be coordinated at the business layer.

If Inventory hits connection request timeouts, inspect the pool/concurrency before raising connect timeout. If connect timeout occurs, inspect route/network. If response timeout occurs, check server latency and body transfer. If Payment hits a response timeout after sending the request, treat the transaction state as unknown and reconcile via the idempotency key. Each failure calls for a different recovery strategy.

## 16. Self-check questions

1. At which stages do `connectionRequestTimeout` and `connectTimeout` differ?
2. Why can an exhausted pool cause an error before the client opens a new TCP connection?
3. How does `responseTimeout` differ from `socketTimeout`, and why should neither be treated as a deadline for the entire body or business flow?
4. If a server handler sleeps after receiving a request, which timeout is that test exercising?
5. Why might rising connection request timeouts alongside low connect timeouts point to pool saturation?
6. How does an HTTP `504` response differ from a response timeout exception?
7. Why must `maxConnPerRoute` be bounded alongside `maxConnTotal`?
8. Why should you not create a new Apache HttpClient per request?
9. When a response body is not consumed/closed, what can happen to the pool?
10. If `POST /payments` hits a response timeout, which idempotency key may be used for a retry and under what contract guarantees?
11. Why do three individual timeouts not guarantee a business deadline?
12. When integrating Apache HttpClient 5 into Spring `RestClient`, which layer manages the actual timeouts?
13. Why cannot an Apache classic client be treated as a reactive `WebClient` connector?
14. When is testing with a proxy/network fault injection necessary rather than just a mock server handler?
15. Which metrics help distinguish pool lease timeouts, connect timeouts, and response timeouts?

**Remember:** **Connection request timeout** bounds waiting for the pool to grant a connection; **connect timeout** bounds opening a new connection; **response timeout** bounds waiting for a request's response per transport semantics. They do not replace business deadlines, stream read limits, retry policies, or idempotency. Configure all three at their proper layers, reuse the pool, track waiting/active connections, and test each stage individually so you always know where the application is waiting.
