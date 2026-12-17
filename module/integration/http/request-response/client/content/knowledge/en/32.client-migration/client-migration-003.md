# Migrating Apache HttpClient 4 to 5 and Checking Configuration Differences

## 1. Scenario: Dependency Upgraded, Yet HTTP Behavior Changes Unexpectedly

A Java application integrating with a payment gateway uses Apache HttpClient 4.5.x via `RestTemplate`. The team upgrades Spring Framework to 6.x and replaces the `httpclient` dependency with `httpclient5`. The code is patched enough to compile; the health API returns 200. However, after rollout, reports arrive:

- Request p99 rises: the client **waits to lease a connection** longer even though the connect timeout was configured.
- Some GET requests automatically retry more than expected; the HTTP attempt count differs from the operation count.
- HMAC-signed requests are rejected: query/path encoding changed in certain cases.
- Session authentication fails: cookie policy or auth context changed.
- TLS certificates/private CAs or proxy settings are no longer applied to the actual transport.
- Pool metrics under old names disappear, leading on-call to think there are no connections.

**This is not merely swapping package imports.** HttpClient 5 restructures configuration from the message-exchange layer down to connection/TLS, defines timeouts using `Timeout`/`TimeValue` types, and changes how managers and retry strategies are built. If you move to 5.x while keeping 4.x assumptions, the application may run yet **no longer behave equivalently** under abnormal network conditions.

This lesson belongs to the **Client Migration** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module—designing reliable HTTP clients from URIs, headers, methods, and responses to authentication, timeouts, retries, pooling, and observability; practicing JDK HttpClient, Spring RestClient/WebClient, error handling, and testing abnormal network conditions. Direct topic: **Migrating Apache HttpClient 4 to 5 and checking configuration differences**.

### Learning Objectives

After this lesson, learners can:

1. Identify whether a client/runtime uses HttpClient 4.x, 5.x Classic, or 5.x Async and avoid choosing the wrong backend when configuring Spring.
2. Distinguish Maven coordinates/Java packages `org.apache.http.*` from `org.apache.hc.client5.*` and `org.apache.hc.core5.*`.
3. Follow the **4.x Classic → 5.x Classic** migration path to preserve the blocking processing model before moving to async.
4. Migrate connection managers, limits, lease/connect/socket/response timeouts, TTL, strict/lax pool policies, and metrics.
5. Migrate TLS/mTLS, proxy, DNS, auth credentials/cookies, redirects, request/response entity APIs, and interceptors.
6. Recognize URI normalization/encoding changes—especially for signed URLs, signature headers, and request target bytes.
7. Control internal retry policies, idempotency, replayable bodies, 429/503, and nested retries when upgrading libraries.
8. Integrate HttpClient 5 with `RestTemplate`/`RestClient` on Spring Framework 6 while preserving timeouts, TLS, pooling, auth, and lifecycle.
9. Write regression tests verifying **HTTP bytes**, endpoints, status/body, network failures, connection leases, retry attempts, and side effects.
10. Plan dual-run/canary/rollback with telemetry, validating outcomes against business SLOs.

**Technical scope:** Java 17; Apache HttpClient **4.5.x** → **5.x Classic** (referencing 5.6.x docs for certain APIs), Spring Framework 6.x/Boot 3.x; Async/HTTP/2 is only discussed as a separate conditional step. Code uses `partner.example.invalid` as a documentation-only unreachable hostname. Align HttpClient–HttpCore versions via BOM/dependency management and cross-check Javadocs for your project's **exact minor version**.

## 2. Safe Roadmap: Upgrading Library Version Differs from Changing the I/O Model

Official Apache documentation recommends migrating to **Classic first**, before evaluating async streaming/HTTP/2. Visualized:

```mermaid
flowchart TD
  A["Apache HttpClient 4.5.x Classic"] --> B["Inventory actual behavior + baseline contract tests"]
  B --> C["Add HttpClient 5 coordinates; isolate imports"]
  C --> D["Migrate to HttpClient 5 Classic"]
  D --> E["Parity tests: URI, TLS, auth, pool, timeout, retry"]
  E --> F{"Equivalent behavior confirmed?"}
  F -->|No| G["Fix config/rollback with evidence"]
  G --> E
  F -->|Yes| H["Controlled canary and monitored cutover"]
  H --> I{"Need Async/HTTP2?"}
  I -->|No| J["Retain Classic for blocking integration"]
  I -->|Yes| K["Separate design/test migration to 5 Async"]
```

### 2.1. Do Not Mix Three Changes in One PR

- Upgrading **Apache 4 → 5**: changes packages, APIs, config mapping, and behavior validation.
- Migrating **RestTemplate → RestClient**: changes the application facade, error handlers, conversion, and status mapping.
- Switching **blocking Classic → async HTTP/2**: changes the concurrency model, body publishers/consumers, and resource lifecycle.

If you do all three at once, a regression could stem from transport, the Spring facade, or the reactive/async scheduler. **Prioritize one axis of change at a time**, using invariant contract tests. If a Spring 6 upgrade must happen simultaneously for compatibility, it is even more critical to capture baseline tests on the old build before making changes.

### 2.2. Minimum Acceptance Criteria

A migration is sufficiently safe when:
- The same business request produces **equivalent method, authority, encoded path/query, headers, and body**.
- The same status/response headers/body are handled per the legacy contract.
- TLS hostname verification, trusted CAs, and mTLS client certs remain enforced; wrong certificates must **FAIL**.
- Credential scope (origin/proxy), cookies, and redirects are no broader than the old design.
- Total/per-route concurrency, connection lease timeout, connect/read timeouts, and body cleanup stay within budget.
- Retry eligibility, max attempts, backoff, and idempotency **do not silently increase send counts**.
- Metrics/tracing distinguish **logical operation vs. HTTP attempt vs. network send**.
- Production rollback does not require rolling back unrecoverable side-effecting data.

## 3. Maven Module and Java Namespace Map

| Topic | HttpClient 4.x | HttpClient 5.x |
|---|---|---|
| Maven client artifact | `org.apache.httpcomponents:httpclient` | `org.apache.httpcomponents.client5:httpclient5` |
| Maven core artifact | `org.apache.httpcomponents:httpcore` | `org.apache.httpcomponents.core5:httpcore5` |
| Classic client package | `org.apache.http.impl.client.*` | `org.apache.hc.client5.http.impl.classic.*` |
| Classic request methods | `org.apache.http.client.methods.*` | `org.apache.hc.client5.http.classic.methods.*` |
| Classic manager | `org.apache.http.impl.conn.*` | `org.apache.hc.client5.http.impl.io.*` |
| Request config | `org.apache.http.client.config.*` | `org.apache.hc.client5.http.config.*` |
| Core HTTP types | `org.apache.http.*` | `org.apache.hc.core5.http.*` |
| Core utilities | `org.apache.http.util.EntityUtils` | `org.apache.hc.core5.http.io.entity.EntityUtils` |
| `HttpHost` | `org.apache.http.HttpHost` | `org.apache.hc.core5.http.HttpHost` |
| `Timeout` | many `int` milliseconds | `org.apache.hc.core5.util.Timeout` |
| `TimeValue` | `long` + `TimeUnit` patterns | `org.apache.hc.core5.util.TimeValue` |

Both major versions **can coexist on the same classpath** because coordinates and packages differ. That helps with staged migration tests, though **it does not mean they are binary compatible**. A 4.x `org.apache.http.client.HttpClient` is not a 5.x `org.apache.hc.client5.http.classic.HttpClient`; you cannot pass a 4.x instance to a Spring 6 factory expecting 5.x.

### 3.1. Maven Dependency via BOM

```xml
<!-- Version managed by platform BOM / Spring Boot dependency management. -->
<dependency>
  <groupId>org.apache.httpcomponents.client5</groupId>
  <artifactId>httpclient5</artifactId>
</dependency>
```

If the project does not use a BOM, **explicitly specify a managed HttpClient 5.x version compatible with HttpCore 5.x**; do not paste a random separate version for `httpcore5`. `httpcore5-h2` may be needed per transport/protocol dependencies, yet **Classic does not automatically become HTTP/2 Async** simply because the H2 module is on the classpath.

Gradle sample when a platform manages versions:

```gradle
dependencies {
    implementation("org.apache.httpcomponents.client5:httpclient5")
}
```

Gradle projects without version management must provide compatible versions via a catalog/platform/constraint.

### 3.2. Dependency Graph and Runtime Verification

When preparing to migrate, inspect the Maven/Gradle dependency graph in a **CI step run by Prime or the project owner**; this lesson only shows example commands and **does not run builds**:

```bash
mvn dependency:tree -Dincludes=org.apache.httpcomponents:*,org.apache.httpcomponents.client5:*,org.apache.httpcomponents.core5:*

# Gradle:
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency httpclient5 --configuration runtimeClasspath
```

Check the full classpath/BOM/version conflicts; Bash/Maven `-Dincludes` uses commas, though some shells need quoting around selector patterns—adjust in practice. Do not remove the 4.x dependency "by intuition" if other libraries still use it; first identify owners, transitive consumers, and whether coexistence causes resource leaks or duplicate network clients.

## 4. Key API Migration Table: Compiling Is Only Step One

| 4.x | 5.x Classic / Core 5 | Testing Notes |
|---|---|---|
| `HttpClients.custom()` | `HttpClients.custom()` in new namespace | Same method name, **different type** |
| `CloseableHttpClient` | New `CloseableHttpClient` | Not interchangeable |
| `HttpGet`, `HttpPost` | New `HttpGet`, `HttpPost` | Test body/method semantics |
| `HttpRequestBase` | `HttpUriRequestBase` | Request/interceptor casts change |
| `HttpEntityEnclosingRequest` | `HttpEntityContainer` | 5.x supports entities on any method if caller sets one |
| `HttpResponse.getStatusLine().getStatusCode()` | `HttpResponse.getCode()` | Do not build business parsers on reason phrases |
| `HttpResponse.getStatusLine()` | `new StatusLine(response)` | Legacy logging must be updated |
| `HttpRequest.getRequestLine()` | `new RequestLine(request)` | Raw request target encoding may change |
| `HttpMessage.getAllHeaders()` | `MessageHeaders.getHeaders()` | Multi-value/order header contract |
| `BasicHttpContext` | `HttpCoreContext`/`HttpClientContext` | Context scopes change |
| `HttpClients.custom().setRetryHandler(...)` | `setRetryStrategy(...)` | Retry behavior must be verified |
| `closeExpiredConnections()` | `ConnPoolControl.closeExpired()` | Manager maintenance |
| `closeIdleConnections(...)` | `ConnPoolControl.closeIdle(...)` | Unit/time semantics |
| `RequestConfig.setConnectTimeout(...)` | `ConnectionConfig.setConnectTimeout(Timeout)` | 5.x setter on `RequestConfig` is deprecated |
| `RequestConfig.setSocketTimeout(...)` | `ConnectionConfig.setSocketTimeout(Timeout)` | Distinguish from response timeout |
| `RequestConfig.setConnectionRequestTimeout(...)` | `RequestConfig.setConnectionRequestTimeout(Timeout)` | Lease wait |
| `HttpClients.custom().setDefaultSocketConfig(...)` | Manager builder `setDefaultSocketConfig` | Config layer moved |
| `URIUtils.normalizeSyntax(...)` | `URIBuilder.optimize()` in newer 5.x | Behavior **not byte-for-byte equivalent** |

Cross-reference [Apache migration-to-classic](https://hc.apache.org/httpcomponents-client-5.6.x/migration-guide/migration-to-classic.html). Some builder API names change by version (e.g., `setTlsSocketStrategy` in newer releases vs. `setSSLSocketFactory`/`setTlsStrategy` in earlier ones), so reference docs for **the exact pinned artifact** rather than mixing code from 5.0 and 5.6 milestones.

### 4.1. Do Not Search-and-Replace Every `org.apache.http` With One Prefix

For example, `HttpHost` belongs to **Core 5**, not `client5`; `Timeout` and `TimeValue` live in `org.apache.hc.core5.util`. Automated rewrites can produce plausible-looking class names that fail to compile. Categorize every import by `client5`/`core5`/`classic`/`async` package.

### 4.2. Backward Compatibility Tests Verify Behavior, Not Reflection

Two 4/5 types share names like `HttpGet` yet are different classes. If reflection-based interceptors, serializers, or plugins cache class names, migrate them separately. Verify runtime via executed tests and dependency injection, not just by grepping imports.

## 5. 5.x Configuration Layers: Put Parameters at the Right Layer

HttpClient 5 cleanly separates layers:

| Layer | Config Class | Example Scope | Key Settings |
|---|---|---|---|
| **Connection/socket** | `ConnectionConfig`/`SocketConfig` | Per-route/connection | connect, socket I/O timeout, TTL, idle timeout |
| **TLS** | `TlsConfig` and `ClientTlsStrategyBuilder`/`TlsSocketStrategy` | Host/handshake | TLS protocols/ciphers/verify/`SSLContext` |
| **Pool** | `PoolingHttpClientConnectionManagerBuilder` | Per-route/total | `MaxTotal`, `DefaultMaxPerRoute`, `STRICT`/`LAX`, `FIFO`/`LIFO` |
| **Message request** | `RequestConfig` | Per request/client | Connection request (lease), response timeout, redirects, cookies |
| **Execution chain** | `HttpClientBuilder` | Per client | Retry, redirect, auth, proxy, interceptors |
| **Logical integration** | Spring `RestClient`/`RestTemplate` | Per dependency | URI templates, conversion, status mapping, tracing |

In **5.x, `RequestConfig#setConnectTimeout` may still exist yet is deprecated** in 5.6; move to `ConnectionConfig.Builder#setConnectTimeout`. Do not equate connect timeout with `setConnectionRequestTimeout` or `setResponseTimeout`.

### 5.1. Timeouts Are Typed Values

```java
import org.apache.hc.core5.util.Timeout;
import org.apache.hc.core5.util.TimeValue;

Timeout lease = Timeout.ofMilliseconds(400);
Timeout connect = Timeout.ofSeconds(2);
Timeout response = Timeout.ofSeconds(5);
TimeValue ttl = TimeValue.ofMinutes(5);
```

Factory methods encode units more clearly than `int 2000`, reducing milliseconds/seconds mix-ups. However, **typed values do not automatically enforce an overall deadline**: redirects, retries, body decoding, and pool acquisition can push a business operation past any single timeout.

## 6. HttpClient 4.x Baseline: Classic Pattern Before Migration

Working 4.5.x reference code with explicit bounds:

```java
// Apache HttpClient 4.5.x imports:
import org.apache.http.client.config.RequestConfig;
import org.apache.http.impl.client.CloseableHttpClient;
import org.apache.http.impl.client.HttpClients;
import org.apache.http.impl.conn.PoolingHttpClientConnectionManager;

PoolingHttpClientConnectionManager manager =
    new PoolingHttpClientConnectionManager();

manager.setMaxTotal(100);
manager.setDefaultMaxPerRoute(20);

RequestConfig requestConfig = RequestConfig.custom()
    .setConnectionRequestTimeout(400) // milliseconds
    .setConnectTimeout(2000)         // milliseconds
    .setSocketTimeout(5000)          // milliseconds
    .setRedirectsEnabled(false)
    .build();

CloseableHttpClient oldClient = HttpClients.custom()
    .setConnectionManager(manager)
    .setDefaultRequestConfig(requestConfig)
    .disableAutomaticRetries()
    .build();
```

The timeouts above are **illustrative**; 4.x `setSocketTimeout` bounds socket I/O inactivity, not total response/body deadline. The connection manager must be closed on application shutdown. Do not place this block in the same Java source file as 5.x imports sharing class names; use separate modules/classes for parity tests.

### 6.1. Baseline Tests Before Changing Dependencies

Record test observations for:
- Exact scheme/authority/port, raw URI path/query (including `%2F`, `+`, spaces/Unicode), and order/duplicate query fields.
- Multi-value headers, auth, cookies, request entity/content-type/transfer encoding.
- TLS truststore/hostname verification/mTLS/proxy.
- Connection lease wait, connect/read behavior, pool max total/per route, and response closing.
- Redirect policy, retry policy, idempotent methods/POST, and 429/503.
- Exception class and cause chain, HTTP status conversion, and logical operation results.
- Metrics/tracing tags, attempt counts, and resource footprints under burst.

**Do not just capture sample `curl` output**: it does not prove which bytes the 4.x client actually sent. Use an HTTP stub/fixture receiving the real request and run the same test vectors after migration.

## 7. HttpClient 5 Classic: Intentional Equivalent Configuration

**Apache HttpClient 5.6.x Classic** pattern (align imports with your selected version):

```java
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.pool.PoolConcurrencyPolicy;
import org.apache.hc.core5.pool.PoolReusePolicy;
import org.apache.hc.core5.util.TimeValue;
import org.apache.hc.core5.util.Timeout;

PoolingHttpClientConnectionManager manager =
    PoolingHttpClientConnectionManagerBuilder.create()
        .setMaxConnTotal(100)
        .setMaxConnPerRoute(20)
        .setPoolConcurrencyPolicy(PoolConcurrencyPolicy.STRICT)
        .setConnPoolPolicy(PoolReusePolicy.LIFO)
        .setDefaultConnectionConfig(
            ConnectionConfig.custom()
                .setConnectTimeout(Timeout.ofSeconds(2))
                .setSocketTimeout(Timeout.ofSeconds(5))
                .setTimeToLive(TimeValue.ofMinutes(5))
                .build())
        .build();

RequestConfig requestConfig = RequestConfig.custom()
    .setConnectionRequestTimeout(
        Timeout.ofMilliseconds(400))
    .setResponseTimeout(Timeout.ofSeconds(5))
    .setRedirectsEnabled(false)
    .build();

CloseableHttpClient newClient = HttpClients.custom()
    .setConnectionManager(manager)
    .setDefaultRequestConfig(requestConfig)
    .disableAutomaticRetries()
    .build();
```

**This is not copy-paste "guaranteed parity"**: 4.x `socketTimeout` and 5.x `responseTimeout`/`SocketConfig` have nuanced semantic differences across backends, connection reuse, and message framing. This sample sets both connection-level socket timeout and request-level response timeout to state intent clearly; you must separately test header wait timeouts, slow body reads, chunked streaming, proxy/TLS, and pool leases.

### 7.1. Sample Configuration Comparison Table

| Desired Behavior | 4.x | 5.x |
|---|---|---|
| Total pool slots | `manager.setMaxTotal(100)` | `builder.setMaxConnTotal(100)` |
| Per-route slots | `setDefaultMaxPerRoute(20)` | `setMaxConnPerRoute(20)` |
| Lease wait | `setConnectionRequestTimeout(400)` | `setConnectionRequestTimeout(Timeout.ofMilliseconds(400))` |
| TCP connect | `RequestConfig.setConnectTimeout(2000)` | `ConnectionConfig.setConnectTimeout(Timeout.ofSeconds(2))` |
| I/O idle | `RequestConfig.setSocketTimeout(5000)` | `ConnectionConfig.setSocketTimeout(Timeout.ofSeconds(5))` |
| Per-message response | 4.x socket/read model | `RequestConfig.setResponseTimeout(Timeout.ofSeconds(5))` |
| Connection age | TTL in manager constructor or socket config | `ConnectionConfig#setTimeToLive(TimeValue)` |
| Redirects | `setRedirectsEnabled(false)` | `setRedirectsEnabled(false)` |
| Automatic retries | `disableAutomaticRetries()` | `disableAutomaticRetries()` |
| Pool strict cap | 4.x manager behavior | Explicit `PoolConcurrencyPolicy.STRICT` |

### 7.2. 5.x Configurations Should Have a Lifecycle Owner

Never create a new `CloseableHttpClient`/manager per HTTP request: it destroys keep-alive/pooling and wastes handshakes/FDs/threads. Create a reusable client bean per dependency/transport policy; close the client/manager per ownership on application shutdown. If a manager is shared across clients, understand `setConnectionManagerShared` and who owns closing—do not let two beans close the same manager while another client still uses it.

## 8. Pool Manager: STRICT/LAX and FIFO/LIFO Are Not Minor Tweaks

HttpClient 5 exposes explicit **pool concurrency policies**:

- `PoolConcurrencyPolicy.STRICT`: strictly enforces hard max connections per contract.
- `PoolConcurrencyPolicy.LAX`: may exceed per-route/total limits under load to favor concurrency; unsuitable if partner quotas or FD budgets require a hard cap.
- `PoolReusePolicy.LIFO`: favors reusing the most recently active connection, allowing less-used connections to go idle and expire.
- `PoolReusePolicy.FIFO`: cycles connections more evenly, reducing the chance an idle group is reclaimed.

### 8.1. Two Policies Differ and Both Must Be Tested

Neither pool policy "automatically guarantees good p99." When migrating:
- If the 4.x baseline had a hard cap to preserve, set `STRICT`.
- If using `LAX`, check actual socket counts in load tests and upstream quotas.
- With `LIFO`/`FIFO`, measure TLS handshakes/sockets/idle expiry/latency under spiky traffic.
- Do not confuse ``strict cookie policy`` with `PoolConcurrencyPolicy.STRICT`—they are independent concepts.
- Measure HTTP/1.1 Classic as one-response-per-connection; do not automatically apply HTTP/2 multiplexing formulas.

### 8.2. PoolStats and Defining Metric Scopes

```java
import org.apache.hc.core5.pool.PoolStats;

PoolStats snapshot = manager.getTotalStats();

int leased = snapshot.getLeased();
int pending = snapshot.getPending();
int available = snapshot.getAvailable();
int max = snapshot.getMax();
```

This is a **snapshot**; it does not explain why connections are held. Track total/per-route stats, response hold duration, outstanding callers, and pool lease timeouts in the same window. Never use raw untrusted hosts in metric labels; approved route/partner aliases suffice. For `getStats(HttpRoute)`, use the **actual route key** (including proxy/tunnel when applicable) rather than assuming just the hostname.

## 9. TTL, Idle Timeout, Stale Validation, and Connection Pool Cleanup

When moving 4.x → 5.x, "how long a connection can be reused" is an **operational and performance contract**, not just an optional parameter.

### 9.1. TTL and Idle Timeout Differ

- **Connection time-to-live (TTL):** maximum lifetime of a connection before retirement per pool policy, even if active/kept alive.
- **Idle timeout:** how long a connection sits unused before eviction.
- **Validate after inactivity:** after an idle interval, check for a stale socket before leasing.
- **Keep-alive response hint:** server/proxy may advertise a connection hold duration, yet the pool still needs local bounds.
- **Idle/expired eviction:** mechanism closing excess/expired connections on a schedule or at lease time.

5.x sample:

```java
ConnectionConfig connectionPolicy = ConnectionConfig.custom()
    .setConnectTimeout(Timeout.ofSeconds(2))
    .setSocketTimeout(Timeout.ofSeconds(5))
    .setTimeToLive(TimeValue.ofMinutes(5))
    .setIdleTimeout(TimeValue.ofMinutes(1))
    .setValidateAfterInactivity(TimeValue.ofSeconds(2))
    .build();

PoolingHttpClientConnectionManager manager =
    PoolingHttpClientConnectionManagerBuilder.create()
        .setDefaultConnectionConfig(connectionPolicy)
        .setMaxConnTotal(100)
        .setMaxConnPerRoute(20)
        .build();
```

**In practice:** the pool does not necessarily close an expired connection at the exact millisecond of expiry without maintenance or a new lease. Use an owned eviction task and test connection reuse/closed sockets. Reference [Apache 5.6 Connection management](https://hc.apache.org/httpcomponents-client-5.6.x/connection-management.html).

### 9.2. Zero TTL Is a Migration Trap

Apache migration preparation notes that **since HttpClient 5.0, zero TTL means not reusing connections** in the documented context; in 4.x the same value on legacy overloads could mean something else. Do not blindly migrate `timeToLive=0` assuming "0 = infinite." Use an explicit **finite positive TTL** and inspect connection/handshake counts, or configure per the exact version Javadoc if the contract requires unlimited TTL.

### 9.3. Stale Connections After Proxy/LB Idle Expiry

A long-idle keep-alive socket can be closed remotely by a proxy/LB. If 4.x and 5.x have different validate-after-inactivity/idle policies, the first request after idle easily hits `NoHttpResponseException`/`ConnectionClosedException` and triggers a retry. Test:
1. Server handles request A and keeps the connection open.
2. Local server/proxy closes the idle connection after timeout.
3. Client sends request B; observe reuse/reconnect/retry.
4. Assert no duplicate side-effecting requests.
5. Observe handshake counts/connection usage.

Do not just increase retries globally, as the root cause may be a stale socket/idle mismatch.

### 9.4. Eviction Has Its Own Lifecycle

An eviction scheduler must be **owned by an application bean** and stopped on service shutdown. Calling `closeExpired()`/`closeIdle(...)` on the manager does not guarantee an in-flight HTTP response body completes. Do not run maintenance so frequently that it causes lock contention. Never spawn a dedicated eviction thread **per request**.

### 9.5. 5.6 Async Connection Lease Timeout Caveat

In 5.6.x/HttpCore 5.4.x there is a caveat **specific to the async pool**: pending lease timeouts may be checked when connections are returned or when `closeExpired()` is invoked; in some `STRICT` versions, behavior also depends on the HttpCore patch level. This **is not a default bug in the Classic pool**. If migration requires Async, read [Apache connection management](https://hc.apache.org/httpcomponents-client-5.6.x/connection-management.html) for your **exact pinned artifact versions** and write real integration tests for pending lease deadlines—never assume a timeout API is checked at the same point in Classic and Async.

## 10. Connection Lease, Connect, and Response Timeout: Three Separate Tests

```mermaid
sequenceDiagram
    participant C as Calling thread
    participant P as Apache connection manager
    participant N as TCP/TLS transport
    participant S as Partner server
    C->>P: request connection for route
    alt pool full
      P-->>C: lease timeout before HTTP send
    else lease available
      P-->>C: connection available or new slot
      C->>N: DNS/TCP/TLS if new
      alt connect fails
        N-->>C: connect timeout / I/O failure
      else connected
        C->>S: HTTP request
        alt server slow
          S-->>C: read/response timeout
        else response arrives
          S-->>C: HTTP status + body
        end
      end
    end
```

| Budget | 4.x Typical Config | 5.x Recommended Layer | Expected Test Evidence |
|---|---|---|---|
| Pool acquire | `RequestConfig.connectionRequestTimeout(int)` | `RequestConfig.connectionRequestTimeout(Timeout)` | Request B never reaches local stub while A holds route slot |
| TCP connect | `RequestConfig.connectTimeout(int)` | `ConnectionConfig.connectTimeout(Timeout)` | Destination not accepting TCP; no HTTP status |
| Socket read/I/O | `RequestConfig.socketTimeout(int)` | `ConnectionConfig.socketTimeout(Timeout)` | Stalled body/header read |
| Response waiting | 4.x read/socket behavior | `RequestConfig.responseTimeout(Timeout)` | Server deliberately delays response |
| TLS handshake | `SSLSocket`/socket-level settings | `SocketConfig`/`TlsConfig`/transport policies | Slow handshake test, not assumed equal to connect timeout |
| Business operation | Application/Resilience policy | Application deadline including all attempts | Overall end-to-end bound |

**Important:** HC5's response timeout **is not an overall deadline**; automatic request re-execution/retries can exceed it, and some multiplexed transports do not support identical semantics. Test at least: waiting for headers, early headers with slow body chunks, no body completion, slow proxy `CONNECT`, saturated pool, and multiple retries.

### 10.1. Do Not Set Lease Timeout Larger Than Total Deadline

If a service requires an operation to finish in 2s, yet lease timeout is 30s and remote read timeout is 30s, the client can tie up a servlet worker long after the caller aborted. Enforce a total deadline/cancellation and set sensible per-phase budgets. Even if a version defines `timeout 0` as infinite, never use it to "avoid timeout errors."

### 10.2. Pattern to Saturate the Pool Using a Local HTTP Server

With `maxConnPerRoute=1`:
- HTTP server accepts request #1 and intentionally holds the response body open.
- Request #2 sent from another thread must hit **lease timeout** per `connectionRequestTimeout`.
- The HTTP stub received **exactly one** request before release.
- Releasing/cancelling request #1 lets request #3 succeed normally.
- Measure `manager.getStats(route).getPending()`/`getLeased()`; verify the route key.
- Do not rely strictly on exception **messages**, which vary across packages/provider versions.

If test #2 reports a connect timeout instead of a lease timeout, the setup is not holding request #1's connection; fix the fixture rather than loosening the assertion to "any `IOException`."

## 11. TLS in 5.x: Never Turn Trust Policy into Trust-All

HttpClient 4.x commonly uses `SSLConnectionSocketFactory` or `SSLContexts.custom()` with `Registry<ConnectionSocketFactory>`. 5.x separates **TLS strategies**, and some legacy classes still exist yet are deprecated in newer 5.x releases; migration must choose the right **Classic** vs. **Async** TLS builder.

### 11.1. 5.6 Classic TLS With a Partner-Specific SSLContext

```java
import javax.net.ssl.SSLContext;
import org.apache.hc.client5.http.ssl.ClientTlsStrategyBuilder;
import org.apache.hc.client5.http.ssl.TlsSocketStrategy;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;

// SSLContext loaded by the app from trusted CA/mTLS test keystores.
// Never use TrustAllStrategy/NoopHostnameVerifier.
SSLContext partnerContext =
    loadPartnerSslContextFromTrustedStores();

TlsSocketStrategy tls = ClientTlsStrategyBuilder.create()
    .setSslContext(partnerContext)
    .buildClassic();

PoolingHttpClientConnectionManager cm =
    PoolingHttpClientConnectionManagerBuilder.create()
        .setTlsSocketStrategy(tls)
        .setMaxConnTotal(100)
        .setMaxConnPerRoute(20)
        .build();
```

`loadPartnerSslContextFromTrustedStores()` is an **application helper**, not an Apache API. The helper must construct `KeyStore`/`TrustManagerFactory`/`KeyManagerFactory` per certificate policy; never write an empty `X509TrustManager.checkServerTrusted`. `buildClassic()`/`TlsSocketStrategy` in the example reference HttpClient 5.5+/5.6; older 5.x releases use different APIs—**select the exact runtime BOM**.

### 11.2. Mandatory Certificate Chain and Endpoint Identity Checks

- The server cert chain must validate up to a trusted CA.
- The client must verify the URL hostname matches `Subject Alternative Name`/service identity.
- TLS protocols/ciphers must conform to policy; never enable TLS 1.0/1.1 to fix a handshake.
- For mTLS, the client holds a **private key + client certificate** and the server trusts the client CA.
- Proxy TLS interception, if permitted, must have a security owner and explicit trust boundaries.
- Never switch to `NoopHostnameVerifier`, `TrustAllStrategy`, or `TrustSelfSignedStrategy` as a "migration fix."

### 11.3. Trap of Copying 4.x TLS Code

A 4.x file using `SSLConnectionSocketFactory` might be ported to an identically named 5.x class whose constructor/registry/manager wiring changed. It might compile via deprecated APIs yet fail to apply the new `SSLContext`, especially if Spring Boot builds a different request factory. **Negative tests with a wrong CA/wrong SAN must fail** using the actual outbound client and proper truststore; a positive TLS handshake is not enough.

### 11.4. Security Caveats With `setSystemProperties`/`useSystemProperties`

If the HttpClient builder calls `useSystemProperties()` or the TLS builder invokes similar behavior, global JVM proxy/TLS properties may apply depending on the library. During migration, verify:
- `javax.net.ssl.trustStore`/`keyStore` and certificate sources.
- `https.protocols`/`https.cipherSuites`.
- `http.proxyHost`/`https.proxyHost`, `nonProxyHosts`.
- Default trust anchors (JDK) vs. partner-specific CAs.

Do not assume every Java HTTP client reads the `HTTPS_PROXY` environment variable like `curl`. **Prefer per-client explicit configuration** to reduce differences across laptops, CI, and production.

## 12. mTLS, Keystores, and Cert Selection Must Be Tested Separately

An outbound mTLS service typically involves:
- **Client truststore:** CAs verifying the server.
- **Client keystore:** client cert/private key authenticating the caller to the server.
- **Server truststore:** CAs verifying the client (on the partner side).
- Certificate alias, key password, validity, EKU, trust chain, and SAN are assumptions to preserve.

### 12.1. Creating an SSLContext From JSSE KeyManagerFactory and TrustManagerFactory

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.SecureRandom;
import javax.net.ssl.KeyManagerFactory;
import javax.net.ssl.TrustManagerFactory;
import javax.net.ssl.SSLContext;

static SSLContext mtlsContext(
        Path clientIdentityP12,
        char[] clientStorePassword,
        Path serverCaTrustP12,
        char[] trustPassword) throws Exception {

    KeyStore identity = KeyStore.getInstance("PKCS12");
    try (InputStream in =
            Files.newInputStream(clientIdentityP12)) {
        identity.load(in, clientStorePassword);
    }

    KeyManagerFactory kmf =
        KeyManagerFactory.getInstance(
            KeyManagerFactory.getDefaultAlgorithm());
    kmf.init(identity, clientStorePassword);

    KeyStore trust = KeyStore.getInstance("PKCS12");
    try (InputStream in =
            Files.newInputStream(serverCaTrustP12)) {
        trust.load(in, trustPassword);
    }

    TrustManagerFactory tmf =
        TrustManagerFactory.getInstance(
            TrustManagerFactory.getDefaultAlgorithm());
    tmf.init(trust);

    SSLContext ssl = SSLContext.getInstance("TLS");
    ssl.init(
        kmf.getKeyManagers(), tmf.getTrustManagers(),
        new SecureRandom());
    return ssl;
}
```

This snippet uses the **same password to open the keystore and recover the private key**; if the key password differs, pass a separate parameter. Never read arbitrary paths from users; load from a secret manager/approved volumes. Pass this context to `ClientTlsStrategyBuilder#setSslContext`. **A client cert is not sent unless the server requests it**, and the server cert must still be verified—do not treat mTLS as a replacement for hostname validation.

### 12.2. Negative Test Suite

| Case | Expected Outcome |
|---|---|
| Correct CA, correct SAN, valid client cert | Handshake PASS |
| Client trusts wrong CA | TLS fails before HTTP response |
| Server cert has wrong SAN | TLS hostname verification fails |
| Client keystore missing private key | Initialization/handshake fails |
| Expired client leaf / wrong EKU | Server rejects TLS |
| Server does not request client cert | mTLS policy test must detect (not silently PASS) |
| Client cert trusted but app unauthorized | TLS PASS, possibly HTTP 403 |
| Cert rotation with pooled old connection | Force new handshake to verify new cert |

If a TLS exception is wrapped inside Spring `ResourceAccessException`, inspect the cause chain; never map it to HTTP 503 from the partner.

## 13. Proxy Routing: Changing Managers Can Change Route Keys

HttpClient 5 supports proxies via `HttpHost`/`HttpRoutePlanner`, `SystemDefaultRoutePlanner`, and related policies. When migrating:
- Verify **whether proxy is used or bypassed** per partner.
- Verify HTTP `CONNECT` for HTTPS and `407` proxy auth.
- Verify where the proxy name itself is DNS-resolved; destination DNS may occur at the proxy.
- Per-route connection limits use the actual `HttpRoute`, which may differ from the intuitive hostname.
- Never send origin `Authorization` to the proxy, and never send `Proxy-Authorization` to the origin.
- TLS SNI/hostname remains bound to the URL hostname even when TCP routes through a proxy.
- System property `http.proxyHost` is not equivalent to the shell `HTTPS_PROXY` environment variable.

### 13.1. HttpHost in Core 5

API-form example:

```java
import org.apache.hc.core5.http.HttpHost;
import org.apache.hc.client5.http.impl.classic.HttpClients;

HttpHost proxy = new HttpHost(
    "http", "proxy.corp.example.invalid", 8080);

CloseableHttpClient apache = HttpClients.custom()
    .setProxy(proxy)
    .setConnectionManager(cm)
    .build();
```

`cm` is the constructed 5.x manager. This is an **API illustration**; do not connect to `example.invalid`. In production, credentials providers, proxy exclusions, or route planners may be more complex; test actual proxy `CONNECT`/407/redirect scenarios rather than only asserting `setProxy` was called.

### 13.2. Proxying in Spring RestClient Differs from a Browser

`RestClient` with Apache `HttpComponentsClientHttpRequestFactory` only uses proxies configured on Apache/route planner or intentional defaults. Do not assume `HTTP_PROXY`/`NO_PROXY` environment variables have identical semantics across JDK/Apache/OkHttp/WebClient. Test outbound routes with a local proxy server that counts requests and redacts authorization properly.

## 14. Authentication: Basic/Digest/Bearer and Credential Scope

In 4.x there are `CredentialsProvider`/`AuthScope` and auth schemes. 5.x has corresponding concepts in different packages, with changed constructor/`char[]` credential APIs; **do not keep a 4.x auth provider** and pass it into a 5.x client.

### 14.1. BasicCredentialsProvider in 5.x

```java
import org.apache.hc.client5.http.auth.AuthScope;
import org.apache.hc.client5.http.auth.UsernamePasswordCredentials;
import org.apache.hc.client5.http.impl.auth.BasicCredentialsProvider;

BasicCredentialsProvider credentials =
    new BasicCredentialsProvider();

credentials.setCredentials(
    new AuthScope(
        "https", "partner.example.invalid", 443,
        null, null),
    new UsernamePasswordCredentials(
        "sandbox-user",
        sandboxPasswordCharArray));
```

Code illustrates the 5.x API; `sandboxPasswordCharArray` comes from a secret provider, never hardcoded production passwords. `AuthScope` should constrain **scheme, host, port, and realm** per policy rather than wildcarding all hosts unless genuinely required by contract. HTTP Basic must only be sent over a verified TLS endpoint. For OAuth2 Bearer tokens, applications usually use a dedicated interceptor/filter; do not expect `BasicCredentialsProvider` to perform OAuth refresh/token caching.

### 14.2. Auth Cache and Preemptive Authentication

Switching from challenge-based auth (server sends 401 `WWW-Authenticate` first) to preemptive Basic saves a round trip but increases leakage risk. Test:
- Does the first request send `Authorization` immediately or after a challenge?
- Do same-origin/cross-origin redirects forward credentials?
- Does proxy 407 use proper `Proxy-Authorization` and credential scope?
- Can the auth cache be shared improperly across tenants/partners?
- Does TLS hostname verification always run before sending secrets?
- Do retries or resends multiply auth headers/requests beyond expectations?

### 14.3. NTLM/Kerberos/SPNEGO Carry Specific Migration Risks

Some schemes/chains used in HttpClient 4.x have changed support or deprecation status in newer 5.x releases (such as legacy NTLM). **Do not claim every 4.x auth mechanism has an equivalent drop-in replacement**; check the exact 5.x minor version, server negotiation, corporate SSO/proxy policies, and integration tests. If unsupported, design an explicit transport/auth replacement rather than bypassing security.

## 15. Cookie Policy and CookieStore Can Alter Login Behavior

Cookie handling changed across major versions, especially `SameSite`/domain/path/expiry, strict vs. relaxed parsing, and date handling. For stateless server-to-server APIs, **disabling cookie management is often preferable**; for stateful legacy APIs, cookie persistence must be tested.

### 15.1. 5.x Strict Cookie Policy

```java
import org.apache.hc.client5.http.cookie.StandardCookieSpec;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.cookie.BasicCookieStore;
import org.apache.hc.client5.http.protocol.HttpClientContext;

RequestConfig config = RequestConfig.custom()
    .setCookieSpec(StandardCookieSpec.STRICT)
    .build();

HttpClientContext context = HttpClientContext.create();
context.setCookieStore(new BasicCookieStore());
context.setRequestConfig(config);
```

`CookieStore`/`HttpClientContext` above can be scoped **per session/request context**, rather than being a global singleton. Apache guides recommend strict policy; however, if a legacy partner sends non-standard cookies, choose behavior per contract and **do not relax all validation just because of one unusual cookie**.

### 15.2. Session Isolation and Concurrency

- A shared global `CookieStore` in a multitenant client can leak tenant A's session to tenant B.
- Overly narrow per-request contexts can lose sessions between calls if the app truly relies on cookies.
- Cookie path/domain/secure rules and redirects must be tested through a local HTTP stub.
- Check `Set-Cookie`/`Cookie` **on the wire**, not just `CookieStore` entry counts.
- `Cookie` data is secret: never log full headers during wire debugging or incident reports.
- Do not retry session-creating or CSRF-token POSTs when the body is not replayable.

## 16. Request URI Normalization and Encoding: Special Risk for HMAC

Apache notes **5.x has differences in URL normalization/encoding**. 4.x had `RequestConfig.normalizeUri`; that setting was removed in 5.x. `URIUtils.normalizeSyntax` (4.x) has no identical public API in 5.x. In Core 5 `URIBuilder`, `normalizeSyntax` in 5.3 shifted/deprecated in favor of `optimize` with tighter RFC 3986 encoding semantics.

### 16.1. When Even a Single Byte Matters

If the application computes HMAC signatures over canonical method/path/query/headers, changing how one character is encoded can trigger `401 Signature mismatch`. Inputs worth testing:

| Logical Input | Wire Target/Encoding to Compare | Risk |
|---|---|---|
| ID with space | `space` → `%20` vs. `+` | Differs from form/query encoding |
| Slash in path segment | `a/b` vs. `a%2Fb` | Changes route/authorization |
| Literal plus sign | `a+b` vs. `a%2Bb` | Decoded as space if form-style |
| Percent-encoded | `%2F` vs. `%252F` | Double encoding |
| Unicode | NFC/NFD/UTF-8 percent bytes | Signature/canonical mismatch |
| Dot segments | `/x/../y` vs. `/y` | Path normalization |
| Repeated query names | `a=1&a=2` | Order/cardinality |
| Empty vs. absent | `?a=` vs. no `a` | Different canonical query |
| Query parameter order | `b=2&a=1` vs. `a=1&b=2` | Signature algorithm may care |
| Reserved characters | `?`, `#`, `&`, `=`, `;` | URI parser changes |
| Raw path with trailing slash | `/items` vs. `/items/` | API route differs |
| IDN hostname | Unicode label vs. punycode | TLS SAN/Host verification |

**Do not perform ad-hoc "string normalization" before or after signing**, and do not build URIs by concatenating raw untrusted path segments. Choose a **URI builder/canonicalization algorithm with a versioned contract**, testing from logical inputs all the way to exact request target bytes.

### 16.2. Real Comparison on an HTTP Stub

For request:
```text
GET /v1/items/a%2Fb?tag=x%20y&tag=x%2By&empty=
```

Tests must verify:
- Exact request method and raw path/query.
- `Content-Type`/`Accept` and `Host`/authority, percent-encoding.
- Duplicate `tag` values and their order if required by the signature contract.
- `%2F` is not normalized to `/` causing a different route.
- Signature header computed from the canonical request matches the algorithm and is accepted by the stub verifier.

An HTTP server framework may decode paths before reaching a controller; if you need **raw wire bytes**, choose an HTTP test server/recording layer that saves the raw request line or Netty pipeline before decoding. Sanitize request bodies/headers/logs.

## 17. Body Entities and Request Methods: Beyond Fixing HttpEntityEnclosingRequest

HttpClient 4.x had `HttpEntityEnclosingRequest` and `HttpPost`/`HttpPut` classes carrying entities; 5.x `ClassicHttpRequest`/`HttpEntityContainer` allows attaching an entity to methods via a broader API. **Just because the library allows sending an entity on GET/DELETE does not mean upstreams/gateways accept it.**

### 17.1. JSON Body in HC5 Classic

```java
import org.apache.hc.client5.http.classic.methods.HttpPost;
import org.apache.hc.core5.http.ContentType;
import org.apache.hc.core5.http.io.entity.StringEntity;

HttpPost post = new HttpPost(
    "https://partner.example.invalid/v1/invoices");

post.setEntity(new StringEntity(
    "{\"amount\":1000,\"currency\":\"VND\"}",
    ContentType.APPLICATION_JSON));
```

The string literal in the demo contains no private account info. `StringEntity` generally has replayable content, unlike `InputStreamEntity` which may **not** be replayable. Preserve charset, `Content-Type`, `Content-Length`/`Transfer-Encoding`, request compression, and idempotency contracts during migration.

### 17.2. Multipart and File Uploads

Builders may live under `org.apache.hc.client5.http.entity.mime.MultipartEntityBuilder` with APIs differing from 4.x. Test:
- Multipart boundary/CRLF, `Content-Disposition`, field names, repeated file parts.
- Filename/UTF-8, per-part `Content-Type`, and content length.
- Streaming behavior vs. heap buffering.
- Replayability during auth challenges/redirects/retries.
- Server parsing contract and large upload sizes.
- Timeouts/cancellation and `InputStream`/file handle cleanup.

Do not compare random multipart **boundary strings** byte-for-byte across requests unless required by contract; parse semantic multipart parts while asserting key raw header/body properties. Never close a file stream before Apache transport finishes reading the body.

## 18. Response API: Code, Entity, Message Handler, and Connection Release

HttpClient 4.x commonly read responses like:

```java
// 4.x:
try (CloseableHttpResponse response =
         oldClient.execute(new HttpGet(endpoint))) {
    int status = response.getStatusLine()
        .getStatusCode();

    String body = EntityUtils.toString(
        response.getEntity(), StandardCharsets.UTF_8);
}
```

HttpClient 5 Classic favors **`execute` with a response handler** so the framework closes the response and releases the connection per contract:

```java
import org.apache.hc.client5.http.classic.methods.HttpGet;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.core5.http.HttpEntity;
import org.apache.hc.core5.http.io.entity.EntityUtils;

String text = newClient.execute(
    new HttpGet("https://partner.example.invalid/health"),
    response -> {
        int code = response.getCode();

        if (code != 200) {
            throw new IllegalStateException(
                "Upstream status " + code);
        }

        HttpEntity entity = response.getEntity();
        return entity == null
            ? ""
            : EntityUtils.toString(entity);
    });
```

Note `EntityUtils.toString` is only appropriate for **small, bounded bodies**. For large files or streaming JSON, use a handler that processes the streaming `InputStream` inside the callback scope and closes properly; do not materialize the whole payload onto the heap.

### 18.1. Why the Response Handler Matters for the Pool

A request that receives 200 headers while the application abandons the body unclosed can keep holding the connection or prevent reuse. After migration, `lease timeout` errors appear under load even though the upstream responds quickly. Test many 4xx/5xx and cancellation/exception paths to prove `leased` returns to baseline.

### 18.2. Do Not Use StatusLine Parsing as a Contract

5.x provides `getCode()` directly. `StatusLine(response)` helps with log compatibility; do not parse reason phrases or compare strings like `"HTTP/1.1 200 OK"`, as reason phrases may be absent or differ across protocols/gateways.

### 18.3. Exceptions Are Not HTTP Statuses

`HttpResponseException`, `ClientProtocolException`, `ConnectTimeoutException`, `ConnectionRequestTimeoutException`, or TLS `SSLHandshakeException` appear across different packages/versions. In Spring they are typically wrapped in `ResourceAccessException`/HTTP status exceptions. Test semantic categories/cause chains rather than exact messages. **Never** record `http.response.status_code=503` when a connection lease failed before any response arrived.

## 19. Retry Policy: Frightening Default Differences

HttpClient 4.5.x has `DefaultHttpRequestRetryHandler`; its default constructor used **retry count 3** for eligible I/O exceptions under specific constraints. HttpClient 5.6 has `DefaultHttpRequestRetryStrategy` defaulting to **max retry count 1**, a 1s default interval, and also evaluates **HTTP statuses 429/503** per policy. They are **not equivalent**.

### 19.1. Compare Defaults, Not Just Method Names

| Topic | 4.x | 5.x |
|---|---|---|
| Interface | `HttpRequestRetryHandler` | `HttpRequestRetryStrategy` |
| Builder | `setRetryHandler` | `setRetryStrategy` |
| Default retries | 4.5 `DefaultHttpRequestRetryHandler` default retry count 3 | 5.6 `DefaultHttpRequestRetryStrategy` default max retries 1 |
| HTTP status retries | Check 4.x execution strategy/separate hooks | Default 5.x strategy includes 429/503 status logic |
| Retry interval | Handled by 4.x/custom handler | `TimeValue` interval, 429 `Retry-After` per strategy |
| Automatic retries off | `disableAutomaticRetries()` | `disableAutomaticRetries()` |
| Custom callback | 4.x `retryRequest(IOException,int,HttpContext)` | Overloads for `HttpRequest` + `IOException`/`HttpResponse` + `execCount` |

Sources: [HC4 DefaultHttpRequestRetryHandler](https://hc.apache.org/httpcomponents-client-4.5.x/current/httpclient/apidocs/org/apache/http/impl/client/DefaultHttpRequestRetryHandler.html), [HC5 DefaultHttpRequestRetryStrategy](https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5/apidocs/org/apache/hc/client5/http/impl/DefaultHttpRequestRetryStrategy.html).

**Implication:** Merely swapping dependencies and keeping defaults can **reduce I/O retries while adding HTTP 429/503 attempts**. Hence a migration cannot claim "same defaults" based on the happy path.

### 19.2. Simplest Control When Application-Level Retries Already Exist

If the application uses Resilience4j Retry or an orchestration-layer retry policy, you can **disable automatic retries in Apache** to avoid nested retries (after verifying the contract):

```java
CloseableHttpClient apache = HttpClients.custom()
    .setConnectionManager(manager)
    .setDefaultRequestConfig(requestConfig)
    .disableAutomaticRetries()
    .build();
```

That stops the client from resending via Apache's automatic strategy; **proxies/gateways/meshes** can still retry, and application retries still need testing. Do not disable retries and assume the entire stack never resends.

### 19.3. When You Want an Explicit Retry Strategy

```java
import org.apache.hc.client5.http.impl.DefaultHttpRequestRetryStrategy;
import org.apache.hc.core5.util.TimeValue;

DefaultHttpRequestRetryStrategy retryStrategy =
    new DefaultHttpRequestRetryStrategy(
        1, TimeValue.ofSeconds(1));

CloseableHttpClient apache = HttpClients.custom()
    .setRetryStrategy(retryStrategy)
    .build();
```

This is an **illustrative configuration** locking retry count, **not** a safe choice for every POST. `maxRetries=1` means one additional retry—so up to **two executions** at the client layer; request replayability/idempotency and status eligibility are still governed by the strategy. Compare defaults for 429/503, `Retry-After`, exceptions, and HTTP methods against a stub.

### 19.4. Nested Attempts Multiply

If Apache allows **1 extra retry** (up to 2 HTTP executions) and Resilience4j has `maxAttempts=3` (3 facade calls total), an eligible operation can emit **up to 6 HTTP executions**, not counting proxy/mesh retries. Never conflate `business_operation_total` with `http_attempt_total`. Enforce deadlines/retry budgets, jitter, concurrency, and rate limits against actual wire sends.

## 20. Idempotency, Replayable Bodies, and Unknown Outcomes

A read-only GET can be retried under certain transient conditions; a transaction-creating POST cannot. Body buffering/repeatability and HTTP semantics are **two independent conditions**.

| Scenario | Body Replayable? | Remote Side Effect Known? | Rule |
|---|---|---|---|
| Pool lease fails before send | Yes/no irrelevant for this attempt | No network send | May retry when capacity + deadline allow |
| DNS lookup fails | Body not sent | No remote side effect on that attempt | Fix config/transient DNS classifier |
| Connect fails before HTTP write | Body not sent | Usually no HTTP side effect, verify with evidence | Bounded retry if eligible |
| POST body sent, read timeout | Possibly | **Unknown whether remote committed** | Reconcile/idempotency |
| POST with one-shot `InputStream` | **No** | Indeterminate | Do not auto-resend |
| 429 `Retry-After` after POST | Possibly | Depends on contract | Retry only if API contract allows |
| 503 after server received POST | Possibly | **Unknown** | Do not auto-retry without idempotency |
| GET response headers OK, body truncated | Incomplete response | Not necessarily remote mutation | Bounded retry/read semantics |

### 20.1. Idempotency-Key Alone Is Not a Guarantee

`Idempotency-Key` only works when **supported by the server** with documented scope, retention, and replay semantics. The client must reuse the same key across retries of the **same business operation**, never generating a new key per HTTP attempt. The backend must prevent duplicate effects; verify with a fake server storing keys and counting HTTP requests.

### 20.2. Apache Automatic Retries and Application Retries Need One Owner

Map out retries in Apache, Spring Retry, Resilience4j, Feign, gateway, and service mesh. There should be **only one owner of the logical retry budget**; lower layers may still perform internal transport recovery that must be checked, but never configure "3 retries at every layer just to be safe."

### 20.3. Compression/Redirects/Auth Challenges Can Also Trigger Replay

It is not only 503 retries. HTTP 307/308, proxy `CONNECT` auth challenges, 401 Basic/Digest negotiation, and stale-connection re-execution can require replaying the entity. Test that one-shot streaming bodies **are not** automatically resent or silently buffered beyond memory limits; preserve `Content-Length`/chunked semantics.

## 21. Interceptors, Execution Chain, and HTTP Message Processing

4.x has `HttpRequestInterceptor`/`HttpResponseInterceptor` and builder `addInterceptorFirst/Last`; 5.x distinguishes **protocol-level request/response interceptors** from **execution chain interceptors** (which see the full execution, retries, redirects, and compression depending on placement).

### 21.1. Why Interceptor Ordering Causes Data Leaks

A logging interceptor placed too close to raw entities/headers may log `Authorization`, `Cookie`, `Set-Cookie`, bearer tokens, signed URL queries, or raw request bodies. When migrating, `addExecInterceptorFirst("name", handler)` may observe a different layer than 4.x `addInterceptorLast(...)`, so **do not copy blindly** without understanding its lifecycle.

### 21.2. Official Mapping Notes for 5.x

The Apache migration guide provides a recipe mapping 4.x `addInterceptorLast(<logging>)` → 5.x `addExecInterceptorFirst("...", <logging>)` when observing payloads before compression. **This is a conditional guideline**; verify for every interceptor:
- Is it called once per logical operation or once per wire execution?
- Does it see retries/redirects?
- Does it mutate `Host`/`Content-Length`/`Transfer-Encoding` outside the contract?
- Does it read a stream entity without resetting it for transport?
- Is it invoked on TLS/proxy routes?
- Does it leak sensitive headers/bodies into logs/traces?
- Does it hold per-request `HttpContext` or shared mutable state?

### 21.3. Do Not Ad-Hoc Mix Auth Into Logging Interceptors

Auth/signature interceptors need clear canonicalization logic, must run in the right order relative to URI encoding/compression, must never share mutable tokens across tenants, and must handle retries/redirects per origin. A signature computed before URI normalization can be invalid on the wire. Test raw request targets and the server verifier rather than only comparing client debug logs.

## 22. Compression and Content-Length/Transfer-Encoding

During migration, bodies/headers can differ:
- `Accept-Encoding`: `gzip`/`br`/`deflate` support depends on artifacts/transports/runtimes.
- Automatic decompression: response body bytes seen by the application differ from compressed wire bytes.
- `Content-Encoding`/`Content-Length` headers may be transformed by the library after decoding.
- `Transfer-Encoding: chunked` vs. fixed length during streaming.
- HTTP entity `isRepeatable` and send/retry eligibility differ.
- Compression/interceptor order affects HMAC over bodies.
- Proxies/gateways may reject unsupported content encodings.

### 22.1. Observe Both Wire and Decoded Payloads

Test servers should record `Content-Encoding`/`Accept-Encoding`/raw bytes; the client asserts the decoded DTO body. A gzip 200 response may auto-decompress properly in 4.x yet fail in 5.x due to missing dependencies or a new `disableContentCompression()` setting. Never log raw compressed payloads or bearer secrets in production.

### 22.2. Disabling Compression Is Not a Universal Fix

`HttpClients.custom().disableContentCompression()` can serve special contracts or isolate tests, though it increases bandwidth and latency. Apply it only after verifying the partner interface, wire signing/canonicalization, and decompression failures. Never use it to mask `Content-Type`/charset discrepancies.

## 23. Redirect Policy: Crossing Origins Can Change Auth/Cookies

Both 4.x and 5.x support redirect policies, yet logic for 301/302/303/307/308, method/body replay, header forwarding, and protocol downgrades can differ across versions/custom strategies.

### 23.1. Choose an Explicit Policy

```java
RequestConfig noRedirect = RequestConfig.custom()
    .setRedirectsEnabled(false)
    .build();

CloseableHttpClient client = HttpClients.custom()
    .setDefaultRequestConfig(noRedirect)
    .disableRedirectHandling()
    .build();
```

You can configure one or both layers per the API, though you should **pick one clear source of truth**; `disableRedirectHandling()` disables redirect handling on the builder, whereas `setRedirectsEnabled(false)` lives in request config. Do not configure conflicting settings across contexts/request-specific overrides and expect obvious behavior.

### 23.2. Mandatory Redirect Test Cases

| Source | Location | Expected |
|---|---|---|
| Approved partner | Relative same-origin | Follow only if contract permits |
| Approved partner | Absolute different host | Reject if outside allowlist |
| HTTPS | HTTP downgrade | Reject per security policy |
| POST | 307/308 same-origin | Replay only if body repeatable/idempotent |
| GET | Loop A↔B | Fail within bounded redirects |
| Request with `Authorization` | Cross-origin | Never leak bearer token |
| Cookie session | Same-origin vs. cross-origin | Per domain/path/Secure rules |
| Proxy auth | 407 | Never forward `Proxy-Authorization` to origin |

### 23.3. An API 200 After Redirect Is Not Enough

An HTTP 200 HTML login page from SSO can replace a partner's 200 JSON response; tests must verify the final origin, `Content-Type`, expected DTO, and service identity. Redirect history/attempt counts should be observable if the business requires route verification.

## 24. DNS and Routes: 5.x DnsResolver for Isolated Tests

Apache HttpClient 5 still supports the `DnsResolver` interface to override name resolution per manager/transport test. This fits testing:
- Mapping custom local hostnames to loopback.
- Failing unknown hosts before HTTP send.
- Multiple A/AAAA records and address selection.
- DNS rebinding/internal host protection in egress policy.
- Wrong proxy resolution vs. direct destination.
- Connection reuse after DNS record changes.

However, **do not rely on DNS resolver injection as your sole security mechanism**. Applications need host/scheme/port allowlists, connect-time IP/egress checks per trust boundary, redirect validation, and TLS hostname verification.

### 24.1. Migration Tests Must Never Edit Global `/etc/hosts`

Use a local server/route test and a dedicated resolver for **one** Apache client; do not mutate the JVM global DNS cache or hosts file, which affects parallel tests. If running HTTPS against a synthetic hostname, the server must present a test cert with that hostname in its SAN; never disable TLS verification.

### 24.2. DNS Cache and Pooled Sockets Are Independent

After migration, a DNS change A→B does not guarantee the next request goes to B if the 5.x pool retains an existing connection to A. TTL/idle/lifetime and connection draining must be tested on **new connections**; if migration adds a proxy/route planner, client-side resolution may differ from proxy DNS.

## 25. Spring Framework 5.x/6.x: Same Factory Name, Major Constructor Change

A common migration pitfall is seeing `HttpComponentsClientHttpRequestFactory` still in `org.springframework.http.client` and assuming it still accepts an HttpClient 4 instance. **It cannot** on Spring Framework 6.

| Spring/Transport | Apache Compatibility |
|---|---|
| Spring Framework 5.x `HttpComponentsClientHttpRequestFactory` | HttpClient 4.x (per 5.x API version) |
| Spring Framework 6.x `HttpComponentsClientHttpRequestFactory` | Apache HttpComponents **5.1+** |
| Spring Framework 6.1+ `RestClient` | Spring HTTP facade; choose request factory/transport explicitly |
| Spring Boot 3.x | Spring Framework 6.x; BOM governs managed HC5 versions |

Spring 6.2 Javadoc confirms the constructor takes `org.apache.hc.client5.http.classic.HttpClient`. A 4.x `org.apache.http.impl.client.CloseableHttpClient` is not a subtype, even though both are named `HttpClient` and both are blocking.

### 25.1. RestTemplate on Spring 6 Using Apache 5

```java
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestTemplate;

HttpComponentsClientHttpRequestFactory requestFactory =
    new HttpComponentsClientHttpRequestFactory(newClient);

RestTemplate restTemplate =
    new RestTemplate(requestFactory);
```

`newClient` is the HC5 `CloseableHttpClient` from Section 7, not 4.x. Spring's `HttpMessageConverter`s, `ResponseErrorHandler`, interceptors, and `UriTemplateHandler` still need regression tests; **they are not automatically guaranteed simply because the 5.x transport runs**.

### 25.2. Spring 6.1+ RestClient Can Also Use Apache 5

```java
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

RestClient billing = RestClient.builder()
    .baseUrl("https://partner.example.invalid")
    .requestFactory(
        new HttpComponentsClientHttpRequestFactory(newClient))
    .build();

String status = billing.get()
    .uri("/health")
    .retrieve()
    .body(String.class);
```

`RestClient` is a synchronous facade; connections remain **Apache Classic blocking**, not Reactor Netty Async. `baseUrl` can be bypassed by an absolute `uri(...)`; test fixed destination policy and redirect authorization.

### 25.3. Spring Auto-Selection Can Switch the Backend

Adding `httpclient5` to the classpath can cause Spring/Boot to select a different default request factory depending on version/conventions; furthermore, `RestClientSsl`/Boot SSL bundles can replace a configured request factory. When verifying Apache 5 parity, **attach `requestFactory` explicitly** and test the actual `getHttpClient()`/bean wiring. Do not just see the dependency in the Maven graph and assume outbound code uses it.

## 26. Spring Factory Timeouts and Request Body Buffering in Migration

In Spring 6.2, `HttpComponentsClientHttpRequestFactory` provides:
- `setConnectionRequestTimeout(Duration)`: maps to the underlying Apache `RequestConfig` lease timeout.
- `setReadTimeout(Duration)` (Spring 6.2): maps to `RequestConfig.responseTimeout`, not an overall deadline.
- `setConnectTimeout(Duration)` was deprecated in **Spring 6.2.13** in favor of configuring `ConnectionConfig` on the manager.
- `setBufferRequestBody(boolean)` was deprecated in **Spring 6.1**, and since 6.1 requests are **no longer buffered internally** in the old way.
- `setHttpContextFactory(...)` can supply per-request context (such as user-token/client-cert sessions) when needed.

### 26.1. Beware Overlapping Timeout Sources

```java
HttpComponentsClientHttpRequestFactory factory =
    new HttpComponentsClientHttpRequestFactory(newClient);

factory.setConnectionRequestTimeout(
    Duration.ofMillis(400));

factory.setReadTimeout(
    Duration.ofSeconds(5));
```

This snippet targets Spring **6.2** (in 6.1, an equivalent `setReadTimeout` may not exist). If `newClient` already sets default `RequestConfig` values, the factory may **merge** per-request config. Pick a single source of truth and test effective timeouts rather than letting a 400ms factory setting silently override a 2s client value that operations assumed remained active.

### 26.2. Body Streaming Since Spring 6.1 Differs from Legacy Settings

When upgrading Spring alongside Apache:
- A 4.x `RestTemplate` request that used to buffer its body could replay on auth challenges/retries.
- Since Spring 6.1+, the factory no longer buffers via the old `setBufferRequestBody(true)`.
- An `InputStreamResource`/streaming publisher may be one-shot; replaying requests after redirects/auth/retries may fail.
- Large uploads can save heap yet increase backpressure and body lifecycle demands.
- Test multipart, JSON/file POSTs, response body read/close, and retries on the actual factory.

**Do not "fix" this by setting `setBufferRequestBody(true)` in Spring 6.2**, as Javadoc explicitly marks the flag as non-functional; repeatable bodies require an explicitly replayable source or application-level buffering **with safe bounds**.

## 27. Spring Boot SSL Bundles and Request Factory Replacement

In Spring Boot 3.x supporting SSL bundles, `RestClientSsl.fromBundle("partner")` applies trust material to a client. Per Boot 3.5 Javadoc, applying a bundle can **replace the request factory** and discard custom settings not carried by the factory's own settings.

### 27.1. Migration Failure Mode

```java
RestClient.builder()
    .requestFactory(
        new HttpComponentsClientHttpRequestFactory(newClient))
    .apply(restClientSsl.fromBundle("partner"))
    .build();
```

**Warning:** the ordering above may cause the custom Apache factory to be **replaced** by the bundle-applied factory; pool/TLS/timeout/observability policies you assumed were active could vanish. Do not copy this untested to production. To combine Boot SSL bundles with a custom Apache manager, use a supported factory builder/customizer or extract `SSLContext` from the bundle and pass it to the Apache TLS strategy/factory per your exact Boot version and API, testing the actual transport.

### 27.2. Less Surprising Migration Approach

- Build an HC5 Classic manager with verified TLS trust material and hostname verification.
- Build an HC5 `CloseableHttpClient` with pool, timeout, proxy, and retry policies.
- Wire it **explicitly** into Spring `HttpComponentsClientHttpRequestFactory`.
- Ensure bean lifecycle properly closes the manager/client.
- Regression-test the factory backend, wrong CA/SAN TLS, pool lease, redirects, and retries.
- If using Boot SSL bundles, check version docs regarding factory replacement and configure via supported APIs.

## 28. Classic to Async/HTTP/2 Is Not an Automatic Part of the Upgrade

Apache HttpClient 5 offers two I/O models:

| Item | 5.x Classic | 5.x Async |
|---|---|---|
| Client | `CloseableHttpClient` | `CloseableHttpAsyncClient` |
| Builder | `HttpClients.custom()` | `HttpAsyncClients.custom()` |
| Manager | `PoolingHttpClientConnectionManager` | `PoolingAsyncClientConnectionManager` |
| TLS | `ClientTlsStrategyBuilder.buildClassic()` | `buildAsync()` |
| API completion | Caller thread blocking | Futures/callbacks, event-driven I/O |
| Body | `HttpEntity`, `InputStream` | Simple buffered or streaming producers/consumers |
| HTTP/2 | Does not automatically become HTTP/2 | Supported via Async transport and negotiated protocol |
| Lifecycle | Close manager/client | Start Async client, then close/shutdown |

**Migrating 4.x Classic → 5.x Classic first** isolates migration bugs. Only after behavior stabilizes should you evaluate Async, HTTP/2, and full-duplex streaming; that is a separate change with requirements around concurrency, backpressure, memory, and cancellation. Adding `httpcore5-h2` does not turn Apache Classic `RestClient` into HTTP/2.

### 28.1. Do Not Force an Async Client Into a Spring Blocking Factory

`HttpComponentsClientHttpRequestFactory` requires `org.apache.hc.client5.http.classic.HttpClient`, not `CloseableHttpAsyncClient`. Spring `WebClient` offers `HttpComponentsClientHttpConnector` for Apache Async depending on version, with different lifecycle/buffering semantics; if migrating to `WebClient`, treat it as a separate architectural change.

### 28.2. Async Simple Is Not Automatically Safe for Large Files

Async Simple handlers can **materialize the full message** in memory. For large uploads/downloads, use async streaming APIs with backpressure, buffer ownership, HTTP/2 flow control, and cancellation tests. A future timing out does not mean network I/O was cancelled.

### 28.3. Constrained Async Execution Example

```java
// Illustrates HC5 Async Simple; match imports to your pinned version.
CloseableHttpAsyncClient async = HttpAsyncClients.createDefault();
async.start();

try {
    SimpleHttpRequest req = SimpleRequestBuilder
        .get("https://partner.example.invalid/health")
        .build();

    Future<SimpleHttpResponse> pending =
        async.execute(req, null);

    SimpleHttpResponse response =
        pending.get(5, TimeUnit.SECONDS);
    int code = response.getCode();
} finally {
    async.close();
}
```

This snippet illustrates types only; **never call `future.get()` on a WebFlux event loop**. For timeouts and cancellations, coordinate `Future.cancel(...)`/client lifecycle per exact version contracts, and never claim a remote POST was not processed. Simple bodies fit only known bounded payloads.

## 29. Managing 4/5 Dependency Coexistence

You may encounter both simultaneously:

```text
org.apache.httpcomponents:httpclient:4.5.x
org.apache.httpcomponents:httpcore:4.4.x
org.apache.httpcomponents.client5:httpclient5:5.x
org.apache.httpcomponents.core5:httpcore5:5.x
```

Coexistence works because packages differ, yet it can create:
- Two sets of pools, network threads, and FD consumption.
- A Spring gateway using HC5 while a third-party SDK still uses HC4.
- Two different proxy/TLS/cookie/retry configs for the same partner.
- HC5 dashboards missing HC4 traffic.
- Multiplied HTTP attempts if both layers retry.
- Security scanners still flagging CVEs in transitively included HC4.

**Never remove the HC4 dependency before finding its owner**: a third-party SDK/Feign/integration client might still require HC4. Maintain a source-of-truth dependency graph inventory; drop HC4 only when no runtime consumers remain.

### 29.1. Keep Apache Types Out of the Domain Boundary

```java
public interface PartnerGateway {
    InvoiceResult createInvoice(CreateInvoiceCommand command);
    InvoiceResult findInvoice(String externalId);
}
```

`InvoiceResult`/`CreateInvoiceCommand` are application-defined domain DTOs. Adapters can implement this with HC4 or HC5. The domain layer should not expose `HttpGet`, `HttpResponse`, or `EntityUtils`, enabling shared contract tests and rollback via dependency injection. If dual implementations exist solely for migration, define a sunset plan to avoid maintenance/security debt.

## 30. Behavior Matrix: What Must Be Preserved vs. Allowed Changes

| Contract | Must Preserve | May Change If Approved |
|---|---|---|
| Scheme/origin | Approved HTTPS host, no unsafe redirects | Port/route only per contract |
| URI path/query | Raw encoded bytes if HMAC-signed | Header order if server does not require it |
| HTTP method | Safe/idempotent semantics | Reason phrase needs no parity |
| Request body | Content-Type/charset/replay semantics | Random multipart boundary |
| Authentication | No credential leakage, same audience | Auth challenge timing if approved |
| TLS | Chain/SAN/mTLS identity policy | Stronger supported cipher suites |
| Pool | Per-route/total quotas, reuse lifecycle | LIFO/FIFO if SLO does not degrade |
| Timeout | Lease/connect/response and overall budgets | Internal exception text |
| Retry | Eligibility, max sends, idempotency | Backoff details if policy is versioned |
| Error handling | HTTP status vs. no-response classification | Internal exception package |
| Metrics | Operation, attempt, connection scopes | Meter naming with a migration bridge |
| Resource cleanup | Close on all success/error/cancel paths | Implementation-specific disposal |

**Parity does not mean every wire byte is identical:** header order, content compression, boundaries, and reason phrases may differ when permitted by contract. For signing/HMAC, *canonicalized request bytes* must match the server's algorithm, so do not relax raw path/query assertions simply because 5.x encodes differently.

## 31. Local HTTP Test: Asserting Raw Path, Headers, and Execution Counts

A unit test mocking `execute` does not test URL encoding, HTTP headers, or retries. Use a **real local HTTP listener** such as OkHttp MockWebServer 4.x or WireMock. JUnit 5 example:

```java
@Test
void apache5PreservesRequiredRawRequestTarget() throws Exception {
    try (MockWebServer server = new MockWebServer()) {
        server.enqueue(new MockResponse()
            .setResponseCode(200)
            .setBody("{\"ok\":true}"));

        server.start();

        String url =
            server.url("/v1/items/a%2Fb").toString()
            + "?tag=x%20y&tag=x%2By&empty=";

        HttpGet req = new HttpGet(URI.create(url));

        int code = newClient.execute(
            req, response -> response.getCode());

        RecordedRequest wire =
            server.takeRequest(2, TimeUnit.SECONDS);

        assertNotNull(wire);
        assertEquals(200, code);
        assertEquals("GET", wire.getMethod());
        assertEquals(
            "/v1/items/a%2Fb?tag=x%20y&tag=x%2By&empty=",
            wire.getPath());
        assertEquals(1, server.getRequestCount());
    }
}
```

`newClient` is an HC5 client **with managed lifecycle** from the test fixture. Use version-matched JUnit/OkHttp MockWebServer/HC5 imports; this snippet fits inside a JUnit class with setup. The test is designed **to fail if the raw request target changes**, allowing you to tune the canonical URI builder to the server contract. Never weaken the assertion to `contains("/v1/items")` if the API uses HMAC/raw URL signing.

### 31.1. Cross-Version Adapter Test

```java
interface PartnerTransport extends AutoCloseable {
    ResponseSnapshot exchange(RequestVector request);
}

record RequestVector(
    String method,
    URI uri,
    Map<String, String> headers,
    byte[] body) {}

record ResponseSnapshot(
    int statusCode,
    Map<String, List<String>> headers,
    byte[] body) {}
```

These are **team-defined test abstractions**, not Apache built-ins. Implement `Apache4Transport`/`Apache5Transport` adapters and run the same vectors against a stub: status/body, raw URI, content type, duplicate headers, redirects, retries, auth, TLS, and pending leases. A generic `200` from a stub is insufficient; assert **the server received exactly one request and exact bytes**.

## 32. Controlled Pool Lease Timeout Test Using a Local Server

To verify `ConnectionConfig.connectTimeout` differs from `RequestConfig.connectionRequestTimeout`:
1. Configure an HC5 pool with `maxConnTotal=1` and `maxConnPerRoute=1`.
2. Local HTTP stub accepts request #1 and **keeps the response incomplete**.
3. Send request #2 from another thread with a short lease timeout (e.g., 200ms).
4. Request #2 must fail in the **lease phase** while the server has received only **one request**.
5. Release/cancel request #1; send request #3 to verify pool recovery.
6. Verify `manager.getTotalStats()` leased/pending return to baseline, cleaning up in `finally`.

### 32.1. Latch Fixture Preventing Timing Flakiness

```java
CountDownLatch entered = new CountDownLatch(1);
CountDownLatch release = new CountDownLatch(1);

MockWebServer server = new MockWebServer();
server.setDispatcher(new okhttp3.mockwebserver.Dispatcher() {
    @Override
    public MockResponse dispatch(RecordedRequest request)
            throws InterruptedException {
        entered.countDown();
        release.await(5, TimeUnit.SECONDS);
        return new MockResponse()
            .setResponseCode(200)
            .setBody("ok");
    }
});
server.start();

// Test executor A sends #1 and holds the pool slot.
// entered.await(3, TimeUnit.SECONDS) confirms #1 arrived.
// Test executor B sends #2, verify lease timeout, not HTTP 503.
// assertEquals(1, server.getRequestCount()) before release.
// finally: release.countDown(), cancel futures,
//         close HC5 client/manager, shutdown mock server.
```

This is a **blueprint** (not a standalone compilable method); executor setup/`finally` still need to be written. Never use `Thread.sleep` on event loops or random sleeps to "wait for the queue to fill." If the test reports a connect timeout, the fixture may not be holding the lease properly—**fix the setup before loosening the assertion**.

### 32.2. Distinct Timeout Tests

| Case | Fixture | Expectation |
|---|---|---|
| Lease timeout | Route slot held | Fails **before** HTTP send |
| Connect timeout | TCP cannot establish | No HTTP status, typed connect error |
| Slow TLS handshake | Test TLS server | TLS/handshake error, not HTTP 503 |
| Response wait | Server accepts then delays headers | Response timeout |
| Slow chunks | Early headers then stalled body | Read/response timeout per HC5 |
| Deadline | Retries/backoff/lease | Operation bounded |
| Retry 503 | 503 then 200 | Exact HTTP request count |
| Redirect | 302 to second local server | Validate origin and auth scope |

## 33. Negative TLS/mTLS and Proxy Integration Tests

Create test CA R1, server cert S1 with matching SAN, and a truststore trusting only R1. Positive HTTPS must pass. Negative cases:
- Server cert signed by untrusted R2.
- Cert signed by R1 whose SAN does not match the hostname.
- Expired CA-signed server leaf.
- Server requires mTLS while client lacks cert/private key.
- Client cert from untrusted CA or wrong EKU.
- Proxy `CONNECT` HTTP 407 or gateway TLS interception per policy.

**Never** use `TrustAllStrategy`/`NoopHostnameVerifier` to make tests pass. If changing the manager's `SSLContext` lets a wrong CA/SAN test pass, that is a **security regression**. When rotating certificates while a pool holds old connections, force a new handshake to verify rotation.

### 33.1. Proxies and Redirects Can Change the Actual Destination

Set up two local HTTPS origins: A (approved) and B (unapproved). A returns `302 Location: https://B/...`. Tests must prove:
- The client does not auto-follow to B if policy forbids it.
- Origin `Authorization`/cookies are not forwarded to B.
- No HTTPS→HTTP downgrade occurs.
- Proxy `407` stays distinct from origin `401`.
- TLS SNI/SAN remains verified across `CONNECT`.
- HTTP `Host`/authority stays accurate.
- Total retries/redirects stay within deadline.

## 34. Retry Parity Tests Must Inspect Request Counts on the Wire

| Scenario | Stub Responses | What Must Be Asserted |
|---|---|---|
| GET 200 | 200 | 1 execution |
| GET 503→200 | 503, 200 | 1 or 2 per pinned policy |
| GET 429 | 429 `Retry-After`, 200 | Wait/attempt count/deadline |
| POST 503 | 503, 200 | No unsafe duplicate |
| POST read timeout | Body read, response stall | Unknown remote outcome |
| PUT idempotent | 503, 200 | Replay per contract |
| POST one-shot stream | 401/307/503 | No unsafe body resend |
| DNS fail | No resolution | Zero requests reached stub |
| TLS fail | Wrong SAN/CA | Pre-response failure |
| Pool lease fail | Route capacity exhausted | No second HTTP request |
| Redirect loop | 302 A↔B | Bounded hops, no secret leakage |

### 34.1. Separating Two Retry Layers

If Apache's internal `maxRetries=1` yields up to **2 executions** and Resilience4j `maxAttempts=3` yields **3 invocations**, one operation can hit **6 executions** when both policies apply. Never merge `business_operation_count` with `http_attempt_count`. Use a shared retry budget, jitter, rate limiter per HTTP attempt, and an idempotency key preserved across the logical operation.

### 34.2. Do Not Check Only the Final Response

GET 503→200 ends in 200 yet the server received two requests. A test doing only `assertEquals(200)` misses retry amplification, quota burn, or duplicate writes. `MockWebServer.getRequestCount()` and `RecordedRequest`s are essential evidence.

## 35. Spring Integration Regression: Running HC5 or Another Factory?

Build `RestClient` explicitly with `new HttpComponentsClientHttpRequestFactory(newClient)`. Test:
- The actual request factory holds the HC5 instance and monitored manager.
- TLS trust + hostname verification are enforced.
- Connection request/read timeouts are effective.
- Interceptors/status handlers/converters did not silently change.
- `RestClientSsl.fromBundle(...)`, if present, did not unexpectedly replace the factory.
- Post-Spring-6.1 body streaming matches one-shot/repeatability expectations.
- Absolute `uri(...)` cannot bypass `baseUrl` and approved destination policy.
- Client/manager close properly at application shutdown.

For Spring 6 `RestTemplate`, the same factory uses HC5; never confuse 4.x `org.apache.http.impl.client.CloseableHttpClient` with 5.x `org.apache.hc.client5.http.impl.classic.CloseableHttpClient`.

## 36. Observability Before/After: Operations, Attempts, and Connections

| Metric | Purpose | Notes |
|---|---|---|
| `integration.operation.total` | Business SLO denominator | One per logical operation |
| `integration.operation.duration` | End-to-end p95/p99 | Includes lease, retries, decode |
| `integration.http.attempts` | Retry/redirect amplification | Counts executions, not just facade calls |
| `integration.http.retries.executed` | Actual retry sends | Not scheduled-only |
| `apache.pool.leased` | Active connections | From `PoolStats` per approved pool/route |
| `apache.pool.available` | Idle reusable | Snapshot gauge |
| `apache.pool.pending` | Lease backlog | Snapshot gauge |
| `apache.pool.max` | Pool capacity | Snapshot |
| `integration.http.errors` | DNS/TLS/connect/lease/HTTP class | Low-cardinality taxonomy |
| `integration.http.redirects` | Cross-origin/hops | Never log signed `Location` |
| `integration.credential_leak.blocked` | Security policy | Audit count, not token |

The `integration.*`/`apache.pool.*` names are **application instrumentation suggestions**, not metrics emitted automatically by Apache. Expose `PoolStats` via Micrometer gauges using fixed pool/route enums; never put raw URLs, tenant IDs, tokens, or arbitrary remote hosts into labels.

### 36.1. Business Outcomes Differ from HTTP Attempt Outcomes

Given 100 operations, 20 retries, 99 final successes, and 1 failure:
- Business success rate: `99/100 = 99%`.
- HTTP attempts may be 120.
- Attempt error ratio does not equal operation failure rate.
- Sampled tracing must not be used as an exact SLO denominator.

### 36.2. OpenTelemetry Scopes After Migration

HC4/HC5 HTTP client spans can differ across instrumentation agents/versions. Verify **client instrumentation compatible with the 5.x namespace**, parent-child spans, and attempt/redirect visibility in a test exporter. `http.response.status_code` exists only once an HTTP response is received; DNS/pool lease/TLS failures must not be assigned a fake 503. Logs/spans should contain approved URI templates/partner aliases while redacting queries/bodies/credentials.

## 37. Phased Migration Plan: Baseline, Canary, and Retirement

A migration succeeds when the new client preserves **correctness, security, performance, and rollback capability**, not merely when the build is green.

```mermaid
flowchart TD
    A["Inventory HC4 dependencies & behavior"] --> B["Baseline tests on HC4"]
    B --> C["HC5 Classic adapter/configuration"]
    C --> D["Parity + negative security + load tests"]
    D --> E{"Pass acceptance criteria?"}
    E -->|No| F["Fix mapping; hold rollout"]
    F --> D
    E -->|Yes| G["Small, controlled canary"]
    G --> H{"SLO, auth, retries, pool healthy?"}
    H -->|No| I["Rollback canary, reconcile effects"]
    H -->|Yes| J["Gradual traffic expansion"]
    J --> K["Remove HC4 when all consumers migrated"]
```

### 37.1. Phase 0: Inventory Before Touching Dependencies

Document for each partner adapter:
- Owner, use cases, traffic/QPS, HTTP methods, side effects, partner quotas.
- Maven/Gradle HC4/HttpCore4 consumers (including transitive SDKs), Spring request factory, and actual runtime client.
- Base URL, URI signing/encoding, credentials, cookies/sessions, redirects, proxy, TLS/mTLS.
- Pool total/per-route limits, idle/TTL/stale validation, close/eviction lifecycle.
- Lease/connect/read/overall timeouts and retries across Apache/app/mesh.
- Content compression, JSON/multipart/file streaming, and request repeatability.
- Error classification, response body consumption, HTTP metrics/trace instrumentation.
- Security risks if endpoint/auth behavior shifts.

**Do not** read a single YAML property and assume it took effect; use tests/diagnostics on the actual client/factory.

### 37.2. Phase 1: 4.x Baseline Using Repeatable Request Tests

Measure wire requests, request counts, status/body, TLS/proxy, pool stress, timeout scenarios, cookies, and signed URLs. Existing security flaws in 4.x (such as trust-all or unsafe POST retries) **should not be preserved**; document intentional security fixes and add new tests for the safe behavior.

### 37.3. Phases 2–3: HC5 Classic and Pre-Deployment Parity

- Pin HC5/HttpCore versions via BOM; never pick disjoint module versions.
- Update imports to the proper `client5`/`core5` namespaces.
- Configure manager, `RequestConfig`, `ConnectionConfig`, and TLS at the layers where they take effect.
- Compare 4.x/5.x via the same versioned HTTP fixtures/contracts.
- Test wrong TLS certs, wrong URIs/redirects, 429/503 retry counts, non-replayable POSTs, pool leases, and streaming cleanup.
- Check JDK/GC/FD/CPU, Spring factory/observation, and total deadlines.
- Verify exact protocol; do not accidentally switch to Async/HTTP/2 during Classic parity.

### 37.4. Phases 4–5: Canary

Canary isolates controlled traffic cohorts; compare **business operation success/p95/p99**, error classes, HTTP sends, 401 signature failures, 429/503s, pool pending/FD count/heap, and HTTP retry amplification. **Never shadow/mirror side-effecting POSTs** to both old and new clients and risk duplicate invoices. Shadowing fits only approved read-only/idempotent operations while still protecting PII/tokens/quotas.

### 37.5. Phase 6: Retirement

Remove HC4 only once all adapter/SDK owners are done; verify runtime classpath and dependency graph. Remove old configs/interceptors/cookie stores, retain regression suites, and update security patch ownership. If legitimate transitive HC4 usage remains, document its owner and mitigation rather than adding blind Maven exclusions that trigger `ClassNotFoundException`.

## 38. Rollback Does Not Undo Remote Side Effects

A rollback may mean redeploying a tested HC4 artifact or toggling a feature flag selecting the `PartnerGateway` implementation—yet you must analyze:

- Dual-running two clients/pools can raise FD/thread/SSL session usage.
- Each logical operation must follow one consistent policy; never switch clients mid-attempt after a timeout without idempotency.
- Cookie sessions, client certificates, and proxy credentials must never leak across scopes.
- Gracefully drain in-flight HTTP bodies/connections during cutover.
- Reconcile if a payment/invoice was created twice; rolling back code does not reverse side effects.
- The rollback artifact must remain secure and operable, not an indefinitely kept vulnerable build.

| Signal | Action |
|---|---|
| TLS validation bypass / credential leak | Stop affected traffic immediately, security containment |
| Duplicate POST effects | Stop writes, reconcile idempotency keys |
| HMAC signature failures | Halt signed endpoint rollout, fix canonical bytes |
| Wrong proxy/redirect origin | Block destination, roll back routing |
| Sharp rise in pool lease timeouts | Freeze canary, inspect effective caps/hold time |
| 503 retry amplification | Disable unsafe retries or roll back |
| Business SLO p99/error regression | Compare cohorts + rollback threshold |
| Legitimate header order change | Document if contract unaffected; not an automatic blocker |
| Transitive HC4 dependency | Assign remediation owner; does not automatically fail canary |

**Archive before/after evidence:** deployment IDs, exact HC4/HC5/HttpCore versions, traffic cohort, counts, p99, TLS identity, tracing, cleanup, and action owner. Redact credentials and signed query strings.

## 39. Post-Upgrade Failure Runbook

| Symptom | Primary Hypothesis | Required Evidence |
|---|---|---|
| `NoSuchMethodError` in `org.apache.hc.*` | HC5/HttpCore mismatch | Actual runtime dependency tree |
| `ClassNotFoundException org.apache.http.*` | Remaining HC4 consumer | Caller stack + transitive graph |
| Spring constructor type mismatch | Passed HC4 to Spring 6 HC5 factory | Exact imported types |
| Pool acquire timeout | Route limit, held connection, changed request factory | `PoolStats` leased/pending, request count |
| Slow p99 with fast partner | Queue/retry/body cleanup | Lease vs. response timeline |
| HTTP 401 with HMAC | Raw URI path/query/body encoding changed | Wire bytes + signature test |
| HTTP 401 Basic/Digest | Credential scope/challenge/auth scheme | Redacted 401 flow + headers |
| Lost session | Strict cookie scope/path/domain | `Set-Cookie`/`Cookie` exchange |
| Duplicated POST | Retry defaults or nested app policy | Server received attempts + key |
| TLS PKIX | Missing trust CA / wrong `SSLContext` | CA chain/truststore |
| TLS wrong hostname | SNI/SAN/URL/redirect | HTTPS certificate fixture |
| mTLS rejected by server | Missing client keypair/cert alias | `CertificateRequest`/client cert |
| Proxy 407 | Proxy credentials/route planner | `CONNECT` and proxy logs |
| HTTP 404/421 | Wrong Host, URI path, virtual host, redirect | Gateway route + raw request |
| Stuck upload | One-shot body/length/framing | Streaming fixture + resource state |
| HTTP 200 gzip gibberish | Content decompression behavior | Raw vs. decoded bytes |
| Idle connection closed | TTL/stale validation/keep-alive changed | Timed reuse test |
| FD/heap growth | Leaked responses or per-request clients | Pool/threads/OS FD trends |
| Missing traces | Instrumentation still targets HC4 | HC5 span hooks/agent version |

### 39.1. Local Transport Failures Are Not HTTP 503

DNS, TCP connect, TLS handshake, and pool lease can fail **before an HTTP response arrives**. Record `error_type` as a bounded enum and `status=none`; record HTTP status 503 only when the origin/proxy actually returned 503. Inspect the typed cause inside Spring `ResourceAccessException` rather than labeling every I/O error "partner down."

### 39.2. Multiple Root Causes Can Chain Together

For example, HC5 retrying HTTP 503s increases sends; a per-route cap of 20 causes pending leases, followed by secondary timeouts. Increasing the pool masks the symptom while hammering a 503 upstream. Analyze the timeline **attempts → pool pending → upstream statuses → business latency** to fix the root chain.

## 40. On-Call Decision Tree

```mermaid
flowchart TD
  A["HC5 canary errors/p99 differ"] --> B["Verify Spring actual HC5 backend + versions"]
  B --> C{"HTTP response received?"}
  C -->|No| D{"DNS/connect/TLS/lease failure?"}
  C -->|Yes| E{"HTTP contract matches?"}
  D -->|TLS| F["Truststore/SAN/SNI/mTLS/proxy"]
  D -->|Lease| G["Per-route pool + body cleanup"]
  D -->|Connect| H["DNS/proxy/TCP/phase timeout"]
  E -->|401| I["URI HMAC, credentials/cookies"]
  E -->|3xx| J["Redirect/secret scope"]
  E -->|429 or 503| K["Default retry amplification"]
  E -->|200 but bad DTO| L["Body decoding/charset/endpoint"]
  F --> M["Reproduce with local fixture"]
  G --> M
  H --> M
  I --> M
  J --> M
  K --> M
  L --> M
  M --> N{"Parity/security/SLO PASS?"}
  N -->|No| O["Rollback and reconcile"]
  N -->|Yes| P["Increase canary gradually"]
```

**Action order:** isolate risky writes → verify backend/versions → classify phase/response → inspect effective config and `PoolStats` → reproduce locally → change one variable → test positive/negative cases → canary/rollback → write postmortem. Never hit production payment APIs to force 503s or pool starvation.

## 41. Regression Test Matrix Before Enabling HC5

Run these cases on the actual **Apache HC5 Classic transport**, without mocking `CloseableHttpClient.execute()`.

| ID | Check | Pass Criteria |
|---|---|---|
| DEP-01 | HC4 + HC5 coexistence test | No class-linking conflicts |
| DEP-02 | HC4 transitive consumers | Clear owners and retirement phase |
| DEP-03 | HC5/HttpCore version conflict | CI fails on version mismatch |
| API-01 | 4.x status line → 5.x code | Business status mapping matches contract |
| API-02 | Query encode `%2F`, `%20`, `+` | Exact raw request target/signature |
| API-03 | Unicode NFC/NFD | Explicit, consistent canonicalization |
| API-04 | Duplicate query fields/order | Preserved where required |
| API-05 | Multi-value HTTP headers | Proper set/order semantics |
| API-06 | JSON charset/`Content-Type` | Decoded/parsed properly |
| API-07 | GZIP response | Properly decoded body and headers |
| API-08 | Chunked request body | Server accepts and reads |
| API-09 | Multipart multiple files | Accurate part metadata |
| API-10 | One-shot stream POST | No unsafe replay on auth/redirect |
| API-11 | 100MB streaming upload | Bounded heap, cleanup |
| API-12 | 1000 error response bodies | Pool `leased` returns to baseline |
| API-13 | HTTP 200 with bad DTO | Business operation failure |
| POOL-01 | Max per route=1, 2 callers | Second waits/hits lease timeout |
| POOL-02 | Max total across routes | Total cap respected (`STRICT`) |
| POOL-03 | `LAX` policy under burst | Relaxed caps explicitly observed |
| POOL-04 | `LIFO`/`FIFO` policy | Behavior and reuse measured |
| POOL-05 | Idle stale connection | Reconnect/validation without duplicate POST |
| POOL-06 | 0 TTL in migrated config | No unintended no-reuse |
| POOL-07 | Connection lifetime/idle | Proper turnover under load |
| POOL-08 | Pool shared across clients | No premature close |
| POOL-09 | Many `RestClient` instances | No unbounded pools/FDs |
| TIME-01 | Lease pending timeout | Zero HTTP sends for timed-out attempt |
| TIME-02 | TCP connect timeout | Distinct from lease |
| TIME-03 | Slow TLS handshake | Bounded and classified |
| TIME-04 | Slow response headers | Response timeout |
| TIME-05 | Slow response body chunks | Read semantics match backend |
| TIME-06 | Total retries/backoff/deadline | Operation bounded |
| RETRY-01 | GET 503 then 200 | Exact expected sends and interval |
| RETRY-02 | GET 429 `Retry-After` | Within overall deadline |
| RETRY-03 | POST read timeout | No unsafe duplicate |
| RETRY-04 | PUT repeatable/idempotent | Retry only per contract |
| RETRY-05 | Resilience4j plus Apache | No nested storm |
| RETRY-06 | Caller cancels during backoff | No subsequent request |
| TLS-01 | Trusted CA + matching SAN | HTTPS passes |
| TLS-02 | Untrusted CA | Pre-response failure |
| TLS-03 | Wrong SAN | Endpoint verification fails |
| TLS-04 | mTLS valid client key | Handshake passes |
| TLS-05 | mTLS client key absent | Server rejects |
| TLS-06 | Certificate rotation | Fresh TLS handshake |
| AUTH-01 | Basic challenge | Proper credential scope |
| AUTH-02 | Proxy 407 | No origin credential leak |
| AUTH-03 | Cookie session | Proper cookie policy |
| AUTH-04 | Tenant A/B sessions | No cross-tenant `CookieStore` leak |
| AUTH-05 | Cross-origin redirect | No bearer/cookie forwarding |
| AUTH-06 | 307 POST replay | Only if safe/repeatable |
| SPR-01 | Spring 6 HC5 factory | Instance identity confirmed |
| SPR-02 | `RestClient`/`RestTemplate` status/error mapping | Contract parity |
| SPR-03 | Spring 6.1 body streaming | Expected repeatability |
| SPR-04 | Boot SSL bundle apply | Custom factory not silently lost |
| OBS-01 | Logical operation vs. HTTP attempts | Accurate denominators |
| OBS-02 | `PoolStats` gauges | Accurate route and lifecycle |
| OBS-03 | OTel HC5 instrumentation | Spans visible and redact secrets |
| OPS-01 | Canary p95/p99 and QPS | Within approved SLO |
| OPS-02 | Rollback artifact | Successful reversion without duplicate effects |
| OPS-03 | Dependency scanner | Managed HC5/security patches |

### 41.1. Separate Deterministic Tests from Load Tests

Deterministic:
- Latch holding pool slot and server request counts.
- Stub returning sequence `503→200`, `429 Retry-After`.
- TLS wrong SAN/CA with fixtures.
- Signed URL raw path/query.
- Redirect A→B and credentials capture.
- One-shot/replayable request bodies.

Load/performance:
- Burst QPS, p95/p99, pool leased/pending.
- Multiple routes and `STRICT`/`LAX`.
- Idle stale connections, time-to-live, and token refresh concurrency.
- Streaming large bodies, memory/FD over time.
- Long-running canary to detect resource leaks.

Never substitute arbitrary `Thread.sleep` for controlled latches in deterministic tests; use capped timeouts and clean up in `finally`. Load tests need an isolated environment—never send thousands of requests to payment production.

### 41.2. Negative Security Tests Are Release Gates

- Wrong CA/hostname must fail; never trust-all.
- Redirects to unapproved origins must block or strip secrets.
- OAuth token audience/scope must not mix across partners.
- mTLS certificate alias/key must be accurate.
- Caller URLs must not bypass `baseUrl` for SSRF.
- Auth challenge/HTTP 401 must remain distinct from TLS handshake errors.
- Raw signed queries must not be mis-normalized.

## 42. Common Misconceptions and Anti-Patterns

1. **"4.x → 5.x is just changing packages."** Connection/TLS/timeout/retry/encoding all change.
2. **"Spring 6 HttpComponents factory still accepts HC4."** Spring 6 requires HC5.
3. **"HC4 and HC5 cannot share a classpath."** They can, though types are not interchangeable.
4. **"Adding `httpclient5` makes the runtime adapter use HC5 automatically."** The Spring factory must be verified.
5. **"Adding `httpcore5-h2` switches `RestClient` to HTTP/2."** Classic stays Classic.
6. **"Switching Classic to Async is a free migration."** Threading/body/lifecycle differ.
7. **"Async Simple always streams files without buffering."** It can materialize bodies.
8. **"Classes named `HttpGet` in both versions are the same type."** Different packages.
9. **"Every `org.apache.http` moves to `org.apache.hc.client5`."** Core5 types live in the `core5` package.
10. **"`HttpResponse.getStatusLine().getStatusCode()` works as-is in 5."** Use `getCode()`.
11. **"Status reason phrase is a hard business contract."** Never rely on reason phrases.
12. **"4.x `RequestConfig.connectTimeout` is still the best place in 5.x."** Newer 5.x uses `ConnectionConfig`.
13. **"Lease timeout and TCP connect timeout are the same."** Different phases.
14. **"Response timeout is the whole operation deadline."** Retries/queues/bodies can exceed it.
15. **"Timeout 0 always means infinite in every API."** Semantics vary by parameter; 5.x TTL 0 is special.
16. **"TTL 0 in 5.x keeps connections forever."** It can mean no reuse.
17. **"`maxTotal=100` means one partner gets 100 slots."** Per-route cap might be 20.
18. **"`LAX` pool still hard-caps total."** It may relax limits.
19. **"`STRICT` pool means strict cookie policy."** Two separate policies.
20. **"`FIFO`/`LIFO` only changes performance, not reuse/idle expiry."** It can shift them substantially.
21. **"`leased == max` proves the pool is too small."** Body leaks or partner latency also cause this.
22. **"Connection TTL expires to the millisecond without maintenance."** Eviction lifecycle has specific details.
23. **"4.x and 5.x share the same stale validation defaults."** Inspect config and actual behavior.
24. **"Once headers return, the connection is released."** Unconsumed bodies can keep holding it.
25. **"No need to close `HttpEntity`/response on exceptions."** Clear lifecycle ownership is required.
26. **"`EntityUtils.toString` works for 5GB files."** No, it buffers the full body.
27. **"Spring 6.2 `setBufferRequestBody(true)` enables legacy buffering."** Removed since 6.1.
28. **"`InputStreamEntity` is always replayable."** It can be one-shot.
29. **"A POST with a JSON `StringEntity` is always safe to retry."** Replayable != idempotent.
30. **"HTTP 503 after POST proves it did not commit."** Outcome may be unknown.
31. **"Apache 4.5 and 5.6 retry defaults match."** 4 defaults to 3 I/O retries; 5 differs and includes 429/503.
32. **"`maxRetries=1` means one execution total."** It allows 1 extra retry.
33. **"Retrying on status does not need attempt counting."** Easily amplifies quota burn.
34. **"Resilience4j and Apache retries are independent and don't interact."** Multiplicative attempts.
35. **"Authorization may be forwarded across any redirect."** Credential leak risk.
36. **"`Proxy-Authorization` and origin `Authorization` share scope."** Different trust boundaries.
37. **"HTTPS via `CONNECT` needs no server hostname verification."** TLS still mandates SAN checks.
38. **"TLS test passes if using trust-all."** Security assurance is lost.
39. **"`NoopHostnameVerifier` is just convenient for tests."** Negative TLS tests will miss bugs.
40. **"Changing keystore path makes mTLS work automatically."** Requires `KeyManager`s, key aliases, and server requests.
41. **"Client truststore must hold server private keys."** Only public trust material.
42. **"Passing mTLS means HTTP 403 app auth errors cannot happen."** Authorization remains separate.
43. **"URI normalization cannot break signatures."** A single byte change invalidates HMAC.
44. **"`+` and `%20` are always equivalent in raw URLs."** Not across all canonicalizers.
45. **"`%2F` and `/` in path segments are identical."** Can alter routing.
46. **"Duplicate query params do not matter."** May be part of the signature contract.
47. **"Multipart boundaries must be fixed for parity."** Usually only semantics must match.
48. **"Content compression does not affect bodies/HMAC."** Wire vs. decoded bytes differ.
49. **"Strict cookie policy accepts all legacy cookies."** It may reject non-standard values.
50. **"Sharing `CookieStore` in a multitenant app is harmless."** Session leakage.
51. **"No Apache metrics means no Apache pool."** Instrumentation may simply be missing.
52. **"`PoolStats.getPending` is an HTTP status code."** It is a queue gauge.
53. **"One HTTP 200 in canary proves migration is complete."** Fault/negative/load cases are needed.
54. **"Default client proxy definitely reads `HTTPS_PROXY` env."** Varies by runtime/library.
55. **"Spring `RestClientSsl` only adds TLS and cannot replace the request factory."** Has a known caveat.
56. **"JDK/Apache/Netty response timeouts share identical semantics."** Transport-dependent.
57. **"`ResourceAccessException` is always DNS."** Can be lease/TLS/connect/read.
58. **"Map `UnknownHost` to fake partner HTTP 503."** DNS produces no HTTP response.
59. **"HC5 Async lease timeout matches Classic on every HttpCore version."** Has version caveats.
60. **"Copying HC5 5.6 TLS builder imports into 5.1 always compiles."** Versions matter.
61. **"Default auto-retry is safe for POST bodies."** Side-effect outcomes are unknown.
62. **"Java async `Future.get` timeout guarantees remote POST didn't run."** False.
63. **"4.x packages still in dependencies are always a bug."** An unmigrated SDK consumer may need them; identify the owner.
64. **"Deleting HC4 transitives needs no runtime test."** Can trigger `ClassNotFoundException`.
65. **"Tests mocking `HttpClient.execute` prove wire URI encoding."** False.
66. **"Comparing only DTO bodies proves redirect/attempt counts."** False.
67. **"Pool upgrade should raise total/per-route/retries endlessly at once."** Destroys causal clarity.
68. **"Canary mirroring POST to both stacks is harmless."** Can duplicate writes.
69. **"Rolling back the binary reverses duplicate invoices."** Reconciliation is required.
70. **"After migration, drop all HC4 test vectors."** Retain parity regression/golden contracts.

## 43. Pre-Production Configuration Verification Checklist

### 43.1. Dependencies & Client Selection

- [ ] Inventoried direct/transitive 4.x consumers.
- [ ] Spring Framework 6 factory uses HC5 5.1+ compatible version.
- [ ] Chose HC5 Classic before Async when running blocking workloads.
- [ ] Locked HC5 and HttpCore versions via BOM/constraints.
- [ ] Zero `NoSuchMethodError`/class-linkage failures in runtime tests.
- [ ] `RestClient`/`RestTemplate` actual backend verified via assertions.
- [ ] No mixing of HC4/HC5 types in Spring config/DI.
- [ ] No creating a new `HttpClient`/manager per request.
- [ ] Clear owner closing client/manager, especially shared pools.
- [ ] Sunset plan exists for remaining transitive HC4 consumers.

### 43.2. Connection, Timeout, and Resilience

- [ ] Max total/per-route align with upstream quotas and bursts.
- [ ] `PoolConcurrencyPolicy` (`STRICT`/`LAX`) chosen intentionally.
- [ ] `PoolReusePolicy` (`FIFO`/`LIFO`) measured.
- [ ] Positive connection TTL and clear idle timeout/stale validation/eviction.
- [ ] Lease timeout set in `RequestConfig`, connect timeout in `ConnectionConfig`.
- [ ] Response/socket timeouts tested with slow bodies/headers.
- [ ] Overall operation deadline covers retries/backoff/lease.
- [ ] Automatic Apache retry policy explicit (usually disabled when app owns retries).
- [ ] 429/503 `Retry-After` and max request count verified.
- [ ] POST/multipart/one-shot `InputStream` never retried blindly.
- [ ] Idempotency key/reconciliation in place for unknown outcomes.
- [ ] Response entities closed/released even on 4xx/5xx/cancel.
- [ ] `PoolStats` leased/available/pending/max have bounded gauges.

### 43.3. TLS, Credentials, URI, and Proxy

- [ ] TLS server cert chain and SAN verified.
- [ ] Wrong CA/wrong SAN negative tests FAIL as expected.
- [ ] mTLS `KeyManager`/truststores/aliases migrated accurately.
- [ ] No `TrustAllStrategy`/`NoopHostnameVerifier`.
- [ ] Proxy route planner, `CONNECT` 407, and `nonProxyHosts` tested.
- [ ] No leaking `Proxy-Authorization`/`Authorization` to wrong origins.
- [ ] Redirect allowlist and downgrade policy enforced.
- [ ] URI `%2F`, `+`, `%20`, Unicode, and duplicate params accurate.
- [ ] Signed URL/HMAC canonical request bytes matched against fixtures.
- [ ] Strict/relaxed cookie policy chosen per contract.
- [ ] `CookieStore`/auth context never leaks sessions across tenants.
- [ ] Request/response compression and body framing tested.
- [ ] Spring 6.1+ body streaming and repeatability tested.

### 43.4. Verification, Rollout, and Cleanup

- [ ] Local `MockWebServer`/WireMock/HTTPS/proxy contract tests exist.
- [ ] Pool saturation lease timeout and full cleanup tested.
- [ ] No unintended retry duplication, including nested policies, tested.
- [ ] Cross-origin redirect credential isolation tested.
- [ ] 1000 error response paths tested for memory/FD stability.
- [ ] Actual HC5 tracing/metrics instrumentation tested.
- [ ] Separate dashboards for operation SLO vs. HTTP attempts.
- [ ] Representative canary cohort with guardrail-gated ramp-up.
- [ ] Clear rollback artifact, owner, triggers, and pending reconciliation.
- [ ] No shadowing of side-effecting POSTs across both implementations.
- [ ] Version changes, deprecations, and selected HTTP protocol documented.
- [ ] HC4 retirement roadmap, vulnerability management, and owner have deadlines.

## 44. Self-Assessment Questions and Exercises

1. Why is migrating Apache HttpClient 4.x to 5.x more than changing imports?
2. Why does Apache recommend migrating Classic before Async?
3. How do Maven coordinates for `httpclient` 4.5 and `httpclient5` 5.x differ?
4. Distinguish Java packages `org.apache.http`, `org.apache.hc.client5`, and `org.apache.hc.core5`.
5. Why can Spring 6 `HttpComponentsClientHttpRequestFactory` not accept an HC4 `HttpClient`?
6. Can both versions share a classpath? What operational risks remain?
7. Which SDKs/Feign clients might retain HC4 transitively, and how do you audit owners?
8. How do you manage HttpClient and HttpCore versions via a BOM?
9. What does `NoSuchMethodError` in `org.apache.hc.*` suggest checking?
10. Which API replaces `getStatusLine().getStatusCode()`?
11. What is the role of `new StatusLine(response)`?
12. What class replaces 4.x `HttpRequestBase`?
13. How does `HttpEntityEnclosingRequest` differ from `HttpEntityContainer`?
14. Why does library support for a GET body not mean gateways support it?
15. Should you search-and-replace the entire 4.x namespace with `client5`?
16. What unit errors do `Timeout` and `TimeValue` prevent?
17. How do `ConnectionConfig`/`SocketConfig` and `RequestConfig` differ in scope?
18. Why was `RequestConfig.setConnectTimeout` deprecated in newer HC5?
19. How does connection lease wait differ from TCP connect timeout?
20. Does response timeout guarantee a deadline across three retries?
21. How do you test request B's lease timeout before HTTP send?
22. When pool lease fails, did the partner return HTTP 503?
23. How do `maxConnTotal` and `maxConnPerRoute` differ?
24. How do `STRICT` and `LAX` pools differ regarding hard caps?
25. How do LIFO and FIFO affect connection reuse?
26. Why is `TTL=0` dangerous when copied from older versions?
27. How does TTL differ from idle timeout and validate-after-inactivity?
28. Does periodic eviction require a lifecycle owner?
29. Can you assume Async lease timeout behaves like Classic across all versions?
30. Once response headers arrive before the body is fully read, is the connection idle?
31. Why is handler-based `execute` safer than holding unclosed raw responses?
32. Is `EntityUtils.toString` appropriate for multi-GB response files?
33. When is `InputStreamEntity` one-shot?
34. Why do retry default differences between 4.5 and 5.6 matter?
35. Which 5.x API replaces 4.x `setRetryHandler`?
36. How many total executions can `maxRetries=1` produce?
37. Which HTTP statuses can the default 5.x strategy retry?
38. Why can Resilience4j and Apache retries multiply attempts?
39. Does a POST read timeout after sending the body indicate a certain remote outcome?
40. How must `Idempotency-Key` be preserved across attempts?
41. How do a TLS server truststore and an mTLS client keystore differ in role?
42. When do you use `buildClassic()` vs. `buildAsync()`?
43. Why are `TrustAllStrategy`/`NoopHostnameVerifier` unacceptable?
44. Must a trusted CA with the wrong SAN still fail?
45. Does proxying HTTPS via `CONNECT` remove the need for TLS hostname verification?
46. What trust boundaries separate `Proxy-Authorization` from `Authorization`?
47. Should you assume Apache reads `HTTPS_PROXY` env like `curl`?
48. How should `AuthScope` restrict host/port/realm?
49. What risk does a shared `CookieStore` pose in a multitenant app?
50. How can strict cookie policy affect legacy APIs?
51. Can turning raw `%2F` into a slash break HMAC?
52. How are literal plus signs and spaces percent-encoded?
53. How can duplicate query params and ordering affect signatures?
54. Is `URIBuilder.optimize` a byte-for-byte replica of 4.x URI normalization?
55. How can compression alter wire bytes relative to decoded bodies?
56. How did Spring 6.1+ change request buffering?
57. Why is `RestClient` still blocking when backed by HC5 Classic?
58. When can applying a Boot SSL bundle replace a custom request factory?
59. Does adding the HTTP/2 module turn Classic into Async HTTP/2?
60. What memory risk does the Simple Async body handler carry?
61. Does mocking `execute` prove raw URL wire encoding?
62. Does testing a final 200 detect an earlier 503 retry?
63. How should a 429 `Retry-After` exceeding the total deadline be handled?
64. Why should you not shadow side-effecting POSTs to both HC4 and HC5?
65. Does a binary rollback automatically undo duplicate invoices?
66. What is `PoolStats.getPending` a gauge of?
67. How can a TLS rotation test on a pooled old connection produce a false positive?
68. When SSL configuration changes, how should the actual Spring bean/factory be tested?
69. Why are sampled tracing spans not an exact business SLO denominator?
70. Name five signals indicating a migration is safe enough for cutover.

### 44.1. Exercise A — Migrating Timeouts and Pooling

**HC4 Baseline:**

```java
PoolingHttpClientConnectionManager cm =
    new PoolingHttpClientConnectionManager();
cm.setMaxTotal(80);
cm.setDefaultMaxPerRoute(10);

RequestConfig cfg = RequestConfig.custom()
    .setConnectionRequestTimeout(300)
    .setConnectTimeout(1500)
    .setSocketTimeout(4000)
    .build();
```

**Requirements:** rewrite using HC5 Classic with `setMaxConnTotal`, `setMaxConnPerRoute`, `ConnectionConfig`/`RequestConfig`, `Timeout`, and `TimeValue`; set `STRICT`, TTL=3 minutes, idle=30s. Use a local HTTP stub to build three separate tests for lease/connect/response timeouts without collapsing all three into a single read timeout. Calculate the impact if the partner caps concurrent requests at 10.

### 44.2. Exercise B — HMAC and Raw URI

```text
Baseline: GET /v1/items/a%2Fb?name=x%20y&name=x%2By
Migrated: GET /v1/items/a/b?name=x+y&name=x%2By
```

Write a JUnit `MockWebServer` test capturing raw path/query and comparing against the canonical string allowed for signing. Add vectors for literal `%252F`, `%2F`, `+`, spaces, Unicode, and duplicate parameters. **Never** relax signature verification just to make the migration return 200.

### 44.3. Exercise C — Default Retries and Duplicate POSTs

Design a local stub returning 503 after recording a fake invoice. HC5 retry count 1 means up to two executions; Resilience4j `maxAttempts=3` means up to three outer invocations. Compute the **maximum 6 HTTP executions if both policies apply**, assert request counts, keep one idempotency key across retries, and avoid creating two invoices. Add a test for POST read timeout after the body is received before the response returns.

### 44.4. Exercise D — TLS and mTLS

Create a test CA, an HTTPS server cert with SAN `localhost`, and an HC5 client using `ClientTlsStrategyBuilder.buildClassic()`. Verify positive 200, wrong CA, wrong SAN, expired server leaf, server `NEED`-client-cert with missing client keypair, and valid mTLS with business HTTP 403. Do not use `TrustAllStrategy`/`NoopHostnameVerifier`; force a new handshake on rotation.

### 44.5. Exercise E — Spring 6 Actual Request Factory

A Spring 5 app uses an HC4 custom manager with `RestTemplate`. Migrate to Spring 6 and HC5, wiring `HttpComponentsClientHttpRequestFactory(newClient)` explicitly for `RestTemplate` and `RestClient`. Check Spring 6.2 `setReadTimeout`, Spring 6.1+ body streaming, Boot SSL bundle apply ordering, and manager lifecycle. When testing wrong CA or a saturated pool, observe errors/metrics from the **actual HC5 manager**, not an unused bean.

### 44.6. Exercise F — Canary and Rollback

Post-cutover dashboard:

```text
Business success:    99.9% → 98.3%
Operation p99:       450ms → 2.8s
HTTP sends/operation: 1.01 → 1.38
Pool pending/route:   0 → 25
HTTP 503 count:       +35%
HMAC 401 failures:    +0.5%
Upstream p95 headers: stable
```

Build a table of **time — evidence — hypothesis — experiment — mitigation/rollback**. Explain why 503 retry amplification increases p99/lease pending even while partner p95 stays flat, and why HMAC 401s can stem from URI bytes. Propose freezing canary, testing signed URLs, disabling unsafe retries, inspecting `PoolStats`, keeping the rollback artifact, and reconciling affected writes.

### 44.7. Exercise G — Separating the Async/HTTP/2 Step

Write an ADR for a service needing 1000 concurrent long polls: why Classic cannot meet it, Async streaming vs. Simple buffer choice, `buildAsync()` TLS/manager, HTTP/2 protocol and stream limits, cancellation/backpressure, Async pool timeout version caveats, load tests/observability, and rollback. Do not bundle this unprompted into a PR meant solely for Apache 4→5.

## 45. Official References and Sources

### 45.1. Apache HttpComponents 4.x → 5.x

- **HttpClient 5.6 Migration Guide:** choose Classic first, then Async Simple/Streaming/HTTP/2. https://hc.apache.org/httpcomponents-client-5.6.x/migration-guide/index.html
- **Apache Migration Preparation 4.x:** finite timeouts, TLS policy, client reuse, zero TTL. https://hc.apache.org/httpcomponents-client-5.6.x/migration-guide/preparation.html
- **Migration to 5.x Classic:** package map, pool, TLS, timeouts, URI normalization/encoding, and response handlers. https://hc.apache.org/httpcomponents-client-5.6.x/migration-guide/migration-to-classic.html
- **Connection Management:** per-route/total limits, idle/TTL, validate-after-inactivity, pool concurrency policy, and Async timeout caveats. https://hc.apache.org/httpcomponents-client-5.6.x/connection-management.html
- **Configuration Guide:** `SocketConfig`, `ConnectionConfig`, `TlsConfig`, and `RequestConfig` scopes. https://hc.apache.org/httpcomponents-client-5.6.x/configuration.html
- **HC5 RequestConfig.Builder:** `setConnectionRequestTimeout`, `setResponseTimeout`, deprecated `setConnectTimeout`. https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5/apidocs/org/apache/hc/client5/http/config/RequestConfig.Builder.html
- **HC5 ConnectionConfig.Builder:** connect/socket timeouts, TTL, idle, stale validation. https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5/apidocs/org/apache/hc/client5/http/config/ConnectionConfig.Builder.html
- **PoolingHttpClientConnectionManagerBuilder:** route/pool policies and TLS socket strategy. https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5/apidocs/org/apache/hc/client5/http/impl/io/PoolingHttpClientConnectionManagerBuilder.html
- **ClientTlsStrategyBuilder:** `buildClassic` vs. `buildAsync` version-specific APIs. https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5/apidocs/org/apache/hc/client5/http/ssl/ClientTlsStrategyBuilder.html
- **HC5 HttpClientBuilder:** `setRetryStrategy`, `disableAutomaticRetries`, auth/proxy/redirect/interceptor settings. https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5/apidocs/org/apache/hc/client5/http/impl/classic/HttpClientBuilder.html
- **HC4 DefaultHttpRequestRetryHandler:** 4.5 default 3 retries. https://hc.apache.org/httpcomponents-client-4.5.x/current/httpclient/apidocs/org/apache/http/impl/client/DefaultHttpRequestRetryHandler.html
- **HC5 DefaultHttpRequestRetryStrategy:** 5.x default 1 retry, 429/503, and intervals. https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5/apidocs/org/apache/hc/client5/http/impl/DefaultHttpRequestRetryStrategy.html
- **HC5 HttpRequestRetryStrategy interface:** callbacks for I/O failures and HTTP statuses. https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5/apidocs/org/apache/hc/client5/http/HttpRequestRetryStrategy.html
- **Async Simple migration:** differences in message handlers/buffering. https://hc.apache.org/httpcomponents-client-5.6.x/migration-guide/migration-to-async-simple.html
- **Apache project status:** branch support/maintenance. https://hc.apache.org/status.html

### 45.2. Spring Framework and Spring Boot

- **Spring Framework 6.2 HttpComponentsClientHttpRequestFactory:** HC5 5.1+ requirement, constructors, timeout/body buffering semantics. https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/http/client/HttpComponentsClientHttpRequestFactory.html
- **Spring Framework Upgrade 6.x:** `RestTemplate` factory switches to HC5. https://github.com/spring-projects/spring-framework/wiki/Upgrading-to-Spring-Framework-6.x
- **Spring Framework REST clients:** `RestTemplate`/`RestClient` factory, URI, and error handling. https://docs.spring.io/spring-framework/reference/integration/rest-clients.html
- **Spring Boot SSL bundles:** explicit truststore/keystore lifecycle. https://docs.spring.io/spring-boot/reference/features/ssl.html
- **Spring Boot 3.5 REST clients:** `RestClientSsl` and applying SSL bundles. https://docs.spring.io/spring-boot/3.5/reference/io/rest-client.html
- **Spring WebClient reactive connectors:** Async path as a separate decision. https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-builder.html

### 45.3. HTTP, TLS, Observability, and Testing

- **RFC 3986 — URI:** percent-encoding and normalization. https://www.rfc-editor.org/rfc/rfc3986
- **RFC 9110 — HTTP Semantics:** idempotency, redirects, auth, `Retry-After`. https://www.rfc-editor.org/rfc/rfc9110
- **RFC 9113 — HTTP/2:** streams/flow control. https://www.rfc-editor.org/rfc/rfc9113
- **RFC 5280 — X.509:** trust chains, expiry. https://www.rfc-editor.org/rfc/rfc5280
- **RFC 9525 — TLS Service Identity:** SAN/hostname verification. https://www.rfc-editor.org/rfc/rfc9525
- **OkHttp MockWebServer:** local HTTP integration testing. https://square.github.io/okhttp/
- **JUnit 5 User Guide:** test assertions/fixtures/timeouts. https://junit.org/junit5/docs/current/user-guide/
- **Micrometer metrics concepts:** gauges/timers/cardinality. https://docs.micrometer.io/micrometer/reference/concepts.html
- **OpenTelemetry HTTP semantic conventions:** HTTP client spans, error/status semantics. https://opentelemetry.io/docs/specs/semconv/http/http-spans/
- **OWASP SSRF prevention:** outbound URLs, redirects, egress. https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html
- **OWASP TLS cheat sheet:** certificate verification and protocol policy. https://cheatsheetseries.owasp.org/cheatsheets/Transport_Layer_Security_Cheat_Sheet.html

**Read the right version:** HC5 5.6 Javadoc has different TLS builder/timeout APIs from 5.1 milestones; Spring 6.2 adds `setReadTimeout` on the factory, with deprecations not identical to Spring 6.0. Migration decisions must be verified against the **running dependency versions** and contract tests on the actual transport.

## 46. Conclusion: Verify Outbound Behavior Rather Than Counting Changed Imports

A reliable **Apache HttpClient 4.x to 5.x** migration requires:

1. **Inventory:** identify HC4 consumers, Spring/SDK request factories, partner contracts, and side-effect risks.
2. **Classic first:** use HC5 Classic to preserve the blocking model; Async/HTTP/2 is a separate initiative.
3. **Correct layering:** `ConnectionConfig` for connect/socket/TTL, `RequestConfig` for lease/response/cookie/redirect, manager for total/per-route, and TLS strategy for trust/mTLS.
4. **Correct semantics:** URI encoding/HMAC, credentials/cookies/proxy, redirects, compression, JSON/multipart/streaming, response release, and **differing 4.x/5.x retry defaults**.
5. **Correct tests:** real HTTP stubs capturing raw URIs, headers, bodies, and request counts; negative HTTPS cert tests, lease saturation, delayed headers/bodies, replay/idempotency, and resource cleanup.
6. **Correct operations:** separate operation vs. HTTP attempt vs. connection metrics, deadline/retry budgets, low-cardinality telemetry, rollback/reconciliation, and secret protection.
7. **Correct rollout:** HC4 baseline → HC5 parity → canary → business SLO and security guardrails → legacy retirement once all owners finish.

**Key Takeaway:** *"HttpClient 5 compiles" does not mean "the HTTP client still behaves reliably."* Proof of migration lies in **exact endpoints and bytes, proper TLS/auth, accurate timeouts/retries/pooling, clean body lifecycle, and accurate business outcomes**. Only when those are verified by real tests and controlled operations is the migration complete.
