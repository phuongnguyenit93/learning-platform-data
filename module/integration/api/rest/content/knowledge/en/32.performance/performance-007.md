# Connection Pooling and Reusing Connections to Downstream Systems

## 1. The Problem: A REST API Slowed by Connection Setup, Not Just Business Logic

A Shop API endpoint `GET /api/orders/{id}` queries PostgreSQL, calls Inventory API for stock, and calls Pricing API for prices. If every request constructs a new HTTP client, opens a new TCP connection, completes a TLS handshake, and closes it after reading JSON, latency climbs even when Inventory itself responds quickly. As load grows, sockets, file descriptors, TLS CPU, and target connection counts climb too.

On the database side, opening a fresh JDBC connection per request instead of borrowing from HikariCP repeats connection and authentication overhead on every call. Yet **an oversized pool is dangerous too**: 20 pods with 40 max connections each can open up to 800 simultaneous connections, potentially exceeding PostgreSQL's connection budget.

**Connection pooling** manages a set of reusable connections while enforcing **resource limits, queuing, and wait timeouts**. A pool is not a magic "enable to make everything faster" switch: it must align with the protocol, real traffic, downstream capacity, timeouts, network topology, and instance count.

This lesson belongs to the **Performance** chapter of the **INTEGRATION_API_REST** module. It applies when designing REST resources/URIs, downstream calls, pagination, caching, idempotency, authentication/authorization, HTTP statuses, Java/Spring services, and performance tests.

### Objectives

1. Explain how HTTP/1.1 persistent connections, HTTP/2 multiplexing, and JDBC pools differ.
2. Reuse HTTP clients across the application lifecycle; configure max total/per-route limits, pending/acquire timeouts, and response body handling.
3. Configure HikariCP, size total connections across pods, and avoid holding DB connections while waiting on HTTP calls.
4. Identify stale connections, connection leaks, DNS/TLS rotation effects, retry storms, and pool starvation.
5. Distinguish pool exhaustion, timeouts, and quotas with HTTP 429/503/504; handle retries and idempotency safely.
6. Measure effectiveness via metrics, traces, and load tests, and write Java/Spring verification tests.

## 2. Anatomy of an Outbound HTTP Call

~~~text
Controller -> Business service -> HTTP client/connection manager
                                      |
                         acquire slot/connection
                                      |
                          reusable available? -- No
                               |                  |
                              Yes           DNS + TCP + TLS
                               |                  |
                               +--------+---------+
                                        |
                              send HTTP request
                                        |
                              receive & read response
                                        |
                             release/close resource
~~~

Creating a new connection can involve DNS resolution, TCP handshake, TLS handshake, and protocol negotiation. Open connections can be reused to amortize those costs, though even idle sockets still consume resources. A connection manager typically tracks:

| Term | Meaning |
|---|---|
| HTTP client | Java object holding configuration, executor, connection manager, and TLS settings |
| Connection | TCP/TLS transport channel to a route/origin; not synonymous with a single HTTP request |
| Leased/active | Connection or slot currently checked out for use |
| Idle/available | Open connection ready for reuse |
| Pending/waiting | Request waiting for a connection/slot because the pool is at limit |
| Eviction/expiry | Reclaiming connections that are idle too long, past max lifetime, or unhealthy |
| Request/stream | One HTTP exchange; multiple HTTP/2 streams can share one connection |

**Critical rule:** Always **fully consume or close the response body** properly so the library releases resources. A forgotten `InputStream` can keep a connection leased indefinitely, draining the pool without any spike in request rate.

### 2.1. One Connection Does Not Equal One Identity

Pools reuse **network connections**, without isolating user/tenant permissions automatically. If a shared client stores User A's default `Authorization` header and is reused on behalf of User B, that is a security vulnerability. Credentials and tenant context must come from the verified request and be applied per-call according to policy. With mTLS, clients/pools using distinct client certificates may need separate pools per identity.

## 3. HTTP/1.1 Keep-Alive and HTTP/2 Multiplexing

### 3.1. HTTP/1.1 Persistent Connections

HTTP/1.1 allows keeping a TCP connection open after sending a response. In the common model, one connection handles **sequential** requests, so concurrent requests to an origin require multiple connections:

~~~text
Inventory route, HTTP/1.1:
  socket 1: GET /stock/A -> response -> GET /stock/D
  socket 2: GET /stock/B -> response -> GET /stock/E
  socket 3: GET /stock/C -> response -> idle
~~~

If the pool caps connections at 3 and 20 calls arrive simultaneously, the excess wait in a bounded queue or fail on acquisition timeout. HTTP/1.1 pipelining exists in the spec, yet should not be assumed supported by real clients/proxies.

You normally **do not need to add `Connection: keep-alive`** to every request: HTTP/1.1 defaults to persistent semantics managed by the client. Servers and load balancers may still close connections at any time; clients must handle errors when reusing a closed socket.

### 3.2. HTTP/2 Stream Multiplexing

HTTP/2 permits multiple request/response **streams** to share a single connection concurrently. Consequently:

- 1 TCP/TLS connection does not imply at most 1 active request.
- Max concurrent streams, flow control, and server processing capacity still cap load.
- An HTTP/2 connection does not grant infinite downstream concurrency.
- HTTP/2 over TLS is typically negotiated via ALPN; a client configured to "prefer HTTP/2" may fall back to HTTP/1.1.
- Connection-specific headers such as `Connection: keep-alive` are invalid in HTTP/2.

HTTP/3 uses QUIC instead of TCP; do not transfer TCP socket counts or HTTP/1.1 assumptions directly to HTTP/3. For capacity calculations with HTTP/2, track **in-flight streams/requests** alongside physical connection counts.

### 3.3. Comparison

| Aspect | Typical HTTP/1.1 | HTTP/2 |
|---|---|---|
| Concurrent requests on one connection | Practically one active request at a time | Multiple multiplexed streams |
| Primary pool concerns | Connection count, acquire queues, idle closes | Connection lifetime **and** stream/concurrency limits |
| TLS handshake | Amortized via reuse | Amortized via reuse, plus multiplexing |
| Remaining bottlenecks | Socket counts, upstream concurrency | Max streams, bandwidth, flow control, upstream concurrency |
| What to monitor | Leased/idle/pending/timeouts | Physical connections, active streams, pending/timeouts |

## 4. Pool Design: Bounds, Timeouts, and Lifecycles

| Setting | Rule | Risk if omitted |
|---|---|---|
| Max total connections | Caps client-wide socket resources | Exhausted file descriptors and memory |
| Max per-route | Prevents one host/route from starving the whole pool | Noisy neighbor across downstreams |
| Pending acquisition limit | Caps queued waiters for a slot | Unbounded queues, OOM, high latency |
| Acquisition timeout | Max time waiting for a pool slot | Requests wait even after business deadline passed |
| Connect timeout | Caps establishing a new TCP/TLS connection | Does not protect against stalled response bodies on open sockets |
| Response/read timeout | Caps waiting on target data, library-dependent | Does not equal full workflow deadline |
| End-to-end deadline | Total budget for the business operation | Multiple retries push requests past SLO |
| Max idle time | Reclaims connections idle too long | LB/NAT/firewall silently drops connections |
| Max connection lifetime | Proactively cycles aging connections | Pins old IPs/certs, resets during server drains |
| Eviction/validation | Detects and retires unhealthy connections | Broken sockets reused |
| Connection release | Read/close body, return lease | Pool leaks or starvation |

A **full** pool is not automatically an incident if throughput is healthy and pending is zero. However, `leased == max` paired with growing pending queues, acquisition timeouts, and rising p99 warrants investigation. Do not immediately raise max limits: the cause may be a leak, slow downstream, long transaction, or saturated service.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant O as Orders API
    participant P as HTTP Pool
    participant I as Inventory API
    C->>O: GET /orders/101
    O->>P: Acquire slot/connection
    alt Connection/stream available
        P-->>O: Lease
        O->>I: GET /stocks/101
        I-->>O: 200 JSON
        O->>P: Consume body + release
        O-->>C: 200
    else At capacity
        P-->>O: Wait in bounded queue
        alt Acquisition timeout expires
            O-->>C: Controlled error/degrade
        else Slot freed before deadline
            P-->>O: Lease
        end
    end
~~~

## 5. Java 17+ `java.net.http.HttpClient`: Share a Single Instance

JDK `HttpClient` manages connection resources internally per instance. Never call `HttpClient.newHttpClient()` inside every controller request. Expose a shared `@Bean`:

~~~java
import java.net.http.HttpClient;
import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class HttpClientConfig {
    @Bean
    HttpClient inventoryHttpClient() {
        return HttpClient.newBuilder()
            .version(HttpClient.Version.HTTP_2) // Preferred, may fall back.
            .connectTimeout(Duration.ofSeconds(2))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();
    }
}
~~~

`connectTimeout` covers opening new connections. `HttpRequest.timeout` below bounds individual requests; the business service still needs an overarching deadline across multiple hops or retries.

~~~java
import java.io.IOException;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import org.springframework.stereotype.Service;

@Service
class InventoryAdapter {
    private final HttpClient client;

    InventoryAdapter(HttpClient inventoryHttpClient) {
        this.client = inventoryHttpClient;
    }

    HttpResponse<String> stock(String sku)
            throws IOException, InterruptedException {
        String encoded = URLEncoder.encode(
            sku, StandardCharsets.UTF_8);
        // Fixed host; never accept arbitrary URLs from callers.
        URI uri = URI.create(
            "https://inventory.example.test/api/stocks?sku=" + encoded);

        HttpRequest request = HttpRequest.newBuilder(uri)
            .header("Accept", "application/json")
            .timeout(Duration.ofSeconds(4))
            .GET()
            .build();

        return client.send(request,
            HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
    }
}
~~~

With `BodyHandlers.ofString`, the client finishes reading the body before returning. Callers of the adapter must map HTTP statuses per Inventory's contract rather than treating 200/404/429/503 identically. If catching `InterruptedException`, restore the interrupt flag via `Thread.currentThread().interrupt()`. `URLEncoder` here is **for query parameters**, not path segments.

**When streaming bodies, always close the stream:**

~~~java
HttpResponse<java.io.InputStream> response =
    client.send(request, HttpResponse.BodyHandlers.ofInputStream());

try (java.io.InputStream stream = response.body()) {
    // Stream via a buffer, enforcing size caps before parsing.
    // Never leave the stream open across long scopes or omit close().
}
~~~

Closing an unread stream early may prevent reusing that underlying connection, yet still properly frees resources. For huge responses, avoid unbounded `readAllBytes()`. Never attach a default `Authorization` header for one tenant onto a client shared across tenants.

JDK `HttpClient` manages connections internally, yet lacks public configuration knobs like `maxPerRoute` and explicit pending queues provided by Apache HttpClient 5. When strict per-target capacity bounds are needed, use a connection manager exposing them or add a bulkhead/concurrency limiter.

## 6. Spring `RestClient` + Apache HttpClient 5: Explicit Bounded Pools

In Spring Framework 6.1+ (commonly paired with Spring Boot 3.2+), `RestClient` is the synchronous HTTP client API. Pairing it with Apache HttpClient 5 via `HttpComponentsClientHttpRequestFactory` allows setting max total, max per-route, and acquisition timeouts.

Add dependencies matching your project BOM/versions:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.apache.httpcomponents.client5:httpclient5'
}
~~~

~~~java
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.core5.util.TimeValue;
import org.apache.hc.core5.util.Timeout;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

@Configuration
class DownstreamClientConfig {
    @Bean(destroyMethod = "close")
    CloseableHttpClient inventoryApacheClient() {
        var manager = new PoolingHttpClientConnectionManager();
        manager.setMaxTotal(80);
        manager.setDefaultMaxPerRoute(30);

        manager.setDefaultConnectionConfig(ConnectionConfig.custom()
            .setConnectTimeout(Timeout.ofSeconds(2))
            .setTimeToLive(TimeValue.ofMinutes(5))
            .build());

        var requestConfig = RequestConfig.custom()
            .setConnectionRequestTimeout(Timeout.ofMilliseconds(700))
            .setResponseTimeout(Timeout.ofSeconds(3))
            .build();

        return HttpClients.custom()
            .setConnectionManager(manager)
            .setDefaultRequestConfig(requestConfig)
            .evictExpiredConnections()
            .evictIdleConnections(TimeValue.ofSeconds(30))
            .build();
    }

    @Bean
    RestClient inventoryRestClient(
            CloseableHttpClient inventoryApacheClient) {
        return RestClient.builder()
            .baseUrl("https://inventory.example.test")
            .requestFactory(new HttpComponentsClientHttpRequestFactory(
                inventoryApacheClient))
            .build();
    }
}
~~~

Meaning: at most 80 total managed connections; 30 per route by default; max ~700 ms waiting to acquire a slot, 2 s connect timeout, 3 s response timeout under Apache semantics; 5-minute connection TTL, and 30 s idle eviction. **These numbers are illustrative**—tune from real measurements. Apache's response timeout does not replace a full operation deadline covering acquisition + retries + parsing + business logic. Minor versions vary slightly in API/property names; verify against your build's version.

Using the bean:

~~~java
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestClient;

record StockView(String sku, long available) {}

@Service
class StockService {
    private final RestClient inventoryRestClient;

    StockService(RestClient inventoryRestClient) {
        this.inventoryRestClient = inventoryRestClient;
    }

    StockView getStock(String sku) {
        return inventoryRestClient.get()
            .uri(b -> b.path("/api/stocks")
                .queryParam("sku", sku)
                .build())
            .retrieve()
            .body(StockView.class);
    }
}
~~~

With `retrieve().body(StockView.class)`, the framework reads and closes the response per client contract. Lower-level streaming/downloads require explicit response-body cleanup. `@Bean(destroyMethod="close")` closes the HTTP client and eviction threads cleanly on Spring context shutdown. Never construct a new `RestClient` or connection manager per request.

**Why does acquisition timeout matter?** With 30 connections per route and hundreds of concurrent callers, pending waiters must not outlive the REST caller's deadline. A timeout during **acquisition** means the request never even reached the target; a **response** timeout after sending means side effects may already have happened. Logging and retry rules differ sharply between the two.


## 7. `WebClient` / Reactor Netty for Asynchronous Calls

Spring WebFlux apps typically use `WebClient` backed by Reactor Netty. `ConnectionProvider` configures max connections, pending acquisition bounds, idle limits, and lifetimes. Never confuse **nonblocking** with **no concurrency limits needed**.

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-webflux'
}
~~~

~~~java
import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

@Configuration
class ReactiveDownstreamConfig {
    @Bean(destroyMethod = "dispose")
    ConnectionProvider inventoryConnectionProvider() {
        return ConnectionProvider.builder("inventory-http")
            .maxConnections(40)
            .pendingAcquireMaxCount(80)
            .pendingAcquireTimeout(Duration.ofMillis(500))
            .maxIdleTime(Duration.ofSeconds(30))
            .maxLifeTime(Duration.ofMinutes(5))
            .build();
    }

    @Bean
    WebClient inventoryWebClient(
            ConnectionProvider inventoryConnectionProvider) {
        HttpClient http = HttpClient.create(inventoryConnectionProvider)
            .responseTimeout(Duration.ofSeconds(3));
        return WebClient.builder()
            .baseUrl("https://inventory.example.test")
            .clientConnector(new ReactorClientHttpConnector(http))
            .build();
    }
}
~~~

This is a sample configuration; Reactor Netty APIs and metrics vary by version. Spring Boot also manages global Reactor Netty resources, so avoid creating extra providers/event loops unintentionally. The provider disposes on context shutdown.

`maxConnections=40` **does not guarantee** at most 40 concurrent requests across all protocols, especially HTTP/2 streams. If the downstream handles only 20 heavy operations concurrently, add a bulkhead capping request concurrency too. Never call `.block()` on WebFlux event-loop threads: blocking stalls other responses even when socket pools have spare capacity. Handle `timeout`, cancellation, and backpressure across the reactive chain rather than letting queues grow without bound.

## 8. JDBC Connection Pooling with HikariCP

Spring Boot defaults to HikariCP for `DataSource` with JDBC/JPA starters. Hikari manages **physical JDBC connections to the DB**, not HTTP sockets. Connections are borrowed for SQL work, held for the transaction, and **returned to the pool** on close.

Sample `application.yml` (inject URL, username, and password from secure environment config; never hard-code secrets):

~~~yaml
spring:
  datasource:
    hikari:
      pool-name: orders-db
      maximum-pool-size: 12
      minimum-idle: 4
      connection-timeout: 1000
      validation-timeout: 500
      idle-timeout: 600000
      max-lifetime: 1500000
      keepalive-time: 300000
~~~

Hikari time values in this configuration are in **milliseconds**:

| Property | Example | Purpose |
|---|---:|---|
| `maximum-pool-size` | 12 | Upper limit on open/in-use connections in this pool |
| `minimum-idle` | 4 | Target number of idle connections the pool tries to maintain |
| `connection-timeout` | 1000 ms | Wait time to borrow a connection before timing out |
| `validation-timeout` | 500 ms | Timeout when validating a connection |
| `idle-timeout` | 600000 ms | Retires idle connections above `minimum-idle` when eligible |
| `max-lifetime` | 1500000 ms | Proactively recycles connections at max age; never kills in-use connections |
| `keepalive-time` | 300000 ms | Periodically tests idle connections to prevent infrastructure drops |

These numbers are not universally optimal. Set `max-lifetime` shorter than any connection lifetime limit enforced by the database, proxy, or HA layer. Never set `keepalive-time` so short that it floods the DB with probe queries. When `minimumIdle` equals `maximumPoolSize`, the pool behaves as fixed-size and `idleTimeout` has limited effect.

### 8.1. `close()` on a Pooled JDBC Connection Returns It to the Pool

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.UUID;
import javax.sql.DataSource;

class OrderJdbcReader {
    private final DataSource dataSource;

    OrderJdbcReader(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    long countOrders(UUID tenantId) throws SQLException {
        String sql = "SELECT count(*) FROM orders WHERE tenant_id = ?";
        try (Connection conn = dataSource.getConnection();
             PreparedStatement ps = conn.prepareStatement(sql)) {
            ps.setObject(1, tenantId);
            try (ResultSet rs = ps.executeQuery()) {
                rs.next();
                return rs.getLong(1);
            }
        }
    }
}
~~~

On a pooled `DataSource`, `conn.close()` normally returns the **logical connection** to Hikari rather than closing the underlying physical socket immediately. Use `try-with-resources` for `Connection`/`Statement`/`ResultSet` and parameterize SQL to prevent injection. `tenantId` must come from a verified principal/membership; pooling does not prevent BOLA.

### 8.2. Avoid Holding DB Connections While Waiting on Downstream HTTP

Starvation-prone pattern:

~~~java
@Transactional
public OrderView updateThenAskInventory(...) {
    Order order = repository.findById(...).orElseThrow();
    order.setStatus("PROCESSING");

    // HTTP takes 3 seconds: DB connection and locks may remain held.
    StockView stock = inventoryClient.getStock(...);
    return mapper.toView(order, stock);
}
~~~

Once SQL runs inside a transaction, the ORM/driver typically retains the JDBC connection until the transaction finishes. If Inventory slows down, requests **hold DB connections while doing zero SQL work**. Twelve concurrent requests like this occupy all 12 Hikari connections, causing even simple read-only endpoints to fail on acquisition timeouts.

A safer structure:

~~~text
1. Short transaction: authorize and persist order/intent/outbox.
2. Commit, releasing the DB connection.
3. Call downstream HTTP with dedicated timeout/concurrency budget.
4. Another short transaction: check version/state and persist outcome.
~~~

Splitting transactions requires **optimistic locking, state machines, outbox/idempotency, or compensation** to protect business invariants. Never just drop `@Transactional` and ignore races. For Payment POSTs, if the response is lost, the state may be UNKNOWN: reconcile and retry with the same key per contract rather than initiating a new charge.

## 9. Estimating Pool Size and Total Connection Budgets

### 9.1. Start from Little's Law

In relatively steady state:

\[
L \approx \lambda W
\]

- \(\lambda\): average throughput (requests/second).
- \(W\): **average time** a request holds the resource/stage under consideration (seconds).
- \(L\): average concurrent in-flight requests.

If a system calls Inventory **240 times/second** and holds an HTTP/1.1 connection for **125 ms** on average:

\[
L \approx 240 \times 0.125 = 30
\]

On average ~30 calls are in-flight; this **does not** mean a pool of 30 suffices for bursts. During a 2× peak or when downstream latency rises under contention, required concurrency climbs. Measure bursts, queuing, p95/p99, error rates, and Inventory capacity; never plug p95 into the formula in place of mean duration and still call it Little's Law.

With **HTTP/2**, \(L\) reflects concurrent requests/streams rather than physical connections. With **JDBC**, \(W\) is actual DB connection hold time—not entire HTTP latency if connections are acquired late or released early.

### 9.2. Multiply by Maximum Instance Count

Suppose 12 pods each configure a Hikari max pool of 12:

\[
C_{\text{DB,potential}} = 12 \times 12 = 144
\]

Add connections from migrations, schedulers, batch jobs, replicas, and other services, plus headroom for admin/HA. During rolling deployments with **surge pods**, temporary pod counts exceed steady-state counts.

For outbound HTTP to Inventory, 12 pods × 30 max per route = **360 potential HTTP/1.1 connections**. If Inventory handles only ~180 concurrent requests well, callers can overwhelm it even while local pools look "not full". Before raising `maxConnections`, inspect the upstream's CPU, queues, thread limits, and database.

### 9.3. Undersized vs. Oversized Pools

| Symptom | Pool too small | Pool too large |
|---|---|---|
| Acquire queue | Grows, timing out even with spare upstream capacity | May appear low on caller side |
| Sockets / FDs / heap | Low consumption | Risk hitting OS/process limits |
| Upstream utilization | May be underutilized | Can overload upstream, dropping useful throughput |
| Latency | High due to slot waiting | High due to locks, CPU, and upstream queuing |
| Fix | Measure wait + capacity, then raise carefully | Cap concurrency, add bulkheads and backpressure |

Pool size is not a success metric. **Successful throughput, p99 latency, error rate, and cluster-wide resource usage** guide sizing. When multiple routes share one HTTP manager, cap **per-route** limits so one hot target cannot starve others.

## 10. Stale Connections, DNS, and TLS Rotation

### 10.1. Idle Connections Closed by Load Balancers or Firewalls

Load balancers, NAT gateways, or servers may silently close idle TCP connections after a timeout. A pool still holding the socket may try reusing it, hitting EOF, connection reset, `NoHttpResponseException`, or transport errors.

Mitigations:

- Set `maxIdleTime` shorter than infrastructure idle timeouts where sensible.
- Configure connection TTL / max lifetime to refresh aging sockets.
- Enable stale-connection validation or keepalives where supported and cost-effective.
- Apply **bounded** retries for GET/idempotent requests; never blindly retry side-effecting POSTs with unknown outcomes.
- Monitor resets relative to idle duration, LB logs, and connection churn before tweaking timeouts.

A reset on the first request after 10 idle minutes often points to a stale socket rather than Inventory being down. If resets recur continuously and push up p99, investigate promptly because user experience suffers.

### 10.2. DNS IP Changes and Rolling Deployments

Existing connections to an old IP stay pinned even after DNS returns a new IP. DNS TTL expiry does not migrate live TCP sockets to new hosts. Pair graceful shutdown / connection draining on the target with finite max connection lifetimes on callers. Monitor connect errors, endpoint distribution, and connection turnover during rolling deploys.

Do not assume every HTTP client re-resolves DNS on the same schedule, or that max lifetime guarantees instant IP migration: DNS caches, connection managers, and load balancers all interact.

### 10.3. TLS, mTLS, and Security

Reusing TLS sessions/connections amortizes handshakes, yet TLS/mTLS identities, certificate rotations, and CA trust require bounded connection lifetimes. Never use `trust-all` or disable hostname verification to work around handshake errors. When using multiple mTLS identities, isolate pools by identity or design session/context boundaries carefully: a socket authenticated with certificate A must never serve identity B.

Additional security guardrails:

- **SSRF:** never let callers supply raw URLs/hosts to an outbound client; enforce destination allowlists, URL validation, and block untrusted redirects.
- **Credential scope:** never bind Tenant A's API key/token as a default on a client shared with Tenant B. On redirects, never forward `Authorization` to unauthorized hosts.
- **Never log secrets:** keep `Authorization` headers, cookies, token-provider payloads, and sensitive bodies out of metrics, logs, and traces.
- **Tenant isolation:** isolate cached responses and data per user/tenant; socket reuse is never business caching or authorization.
- **TLS inspection:** outbound proxies may terminate TLS; verify trust boundaries instead of assuming "HTTPS" alone suffices.

## 11. Pool Timeouts, Retries, and HTTP Statuses Must Match the Root Cause

| Failure | Reason | Crucial distinction |
|---|---|---|
| Acquire timeout | Pool/route slots full; caller never got a connection | Request likely **never left the caller** |
| Connect timeout | Failed to open a new socket in time | Network, DNS, or target unreachable |
| TLS handshake failure | Certificate, trust, or protocol mismatch | Never fixed by infinite retries |
| Response/read timeout | Connected, target did not finish responding in time | Target **may have executed side effects** |
| Request deadline exceeded | Total business time budget exhausted | Accumulated across queue + connect + response + retries |
| Gateway timeout | Gateway timed out waiting on upstream | HTTP 504 often originates at the gateway |

**Do not automatically return 429 when an outbound HTTP pool fills up.** `429 Too Many Requests` applies when the **caller exceeded its rate quota**. An exhausted outbound pool to Inventory usually indicates temporary service capacity shortage or misconfiguration; in appropriate architectures, the API can return **503 Service Unavailable**. When genuinely acting as a gateway whose upstream timed out, **504 Gateway Timeout** may fit better. Map statuses from the contract and fault boundary; never collapse every `IOException` into 503 and hide bugs or security issues.

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/inventory-unavailable",
  "title": "Service Unavailable",
  "status": 503,
  "code": "INVENTORY_UNAVAILABLE",
  "requestId": "req-72b3"
}
~~~

`Retry-After` is optional on 503 when there is a credible recovery estimate; do not hard-code 5 seconds blindly when an overloaded server has no known recovery time.

### 11.1. Retry Amplification

Suppose the browser retries 3 attempts and Orders also retries 3 attempts per Inventory call. One user action can hit Inventory with **9 attempts** when every layer retries. Large pools amplify retry storms further, prolonging outages.

Remedies:

1. Pick one primary retry owner where possible, capping attempts and overall deadline.
2. Use exponential backoff + jitter, honoring valid `Retry-After` headers.
3. Distinguish **pre-send** failures from **post-send** timeouts where the target may have committed.
4. Retry payment/order POST/PATCH calls only with provider-supported idempotency keys or explicit deduplication.
5. Enforce bulkheads, bounded queues, circuit breakers, and capacity-based load shedding.
6. Measure retry attempts reaching targets, not just incoming browser requests.

`Connection pools` manage transport resources, **circuit breakers** shed failing targets, **bulkheads** cap concurrency, **rate limiters** enforce consumer quotas, and **caches** reduce call volume. They complement rather than replace one another.

### 11.2. Deadline Propagation

If a client sets a 2-second deadline while Orders configures a 700 ms pool acquire timeout, 2-second response timeout, and 2 retries, work keeps running long after the client gave up. Compute **remaining time** before each attempt, shrink per-call timeouts to fit, and stop once the deadline expires. In blocking Java, verify cancellation/interruption handling; in reactive chains, test cancellation propagation and response-body cleanup.

## 12. Observing HTTP Pools and HikariCP to Pinpoint Bottlenecks

### 12.1. Essential Metrics

| Source | Metrics / dimensions | Question answered |
|---|---|---|
| Outbound HTTP | RPS, status codes, p50/p95/p99 latency, target/route | Is the downstream slow? |
| HTTP pool | Leased/active, idle/available, pending, max total/per-route | Is the pool full or only the target slow? |
| Acquire | Wait duration, timeout count | How long are callers waiting for slots? |
| Connection lifecycle | Opens/closes, resets, TLS failures, TTL/idle evictions | Are stale sockets, churn, or rotations hurting us? |
| HTTP/2 | Active streams, concurrency/flow control if exposed | How many requests share 1 connection? |
| HikariCP | Active, idle, pending, total, acquire timeouts | Is the DB pool starving? |
| PostgreSQL | Connection count, CPU/IO, lock waits, slow queries | Is the DB itself overloaded? |
| Reliability | Retries, circuit state, bulkhead rejects, deadline exceeded | Is there a retry storm or overload? |
| Runtime | Thread pools, event-loop lag, file descriptors, heap, GC | Are pools leaking resources? |
| Business | Order completion rate, 202 pending, duplicate effects | Is "fast" still accurate? |

Spring Boot Actuator/Micrometer exposes Hikari pool metrics when enabled. Prometheus series and label names vary by version; inspect `/actuator/metrics` or your exporter. Apache HttpClient 5 exposes `PoolingHttpClientConnectionManager.getTotalStats()` and per-route stats; JDK `HttpClient` does not expose equivalent pool statistics. Enable Reactor Netty metrics according to your version/config.

### 12.2. Traces Separating Pool Wait from Target Wait

~~~text
Trace A: GET /orders/101, total ~1,000 ms
  acquire Inventory connection:  760 ms
  outbound Inventory HTTP:       200 ms
  JSON mapping:                   10 ms

Trace B: GET /orders/102, total ~1,000 ms
  acquire Inventory connection:    1 ms
  outbound Inventory HTTP:       950 ms
  JSON mapping:                   10 ms
~~~

Trace A points to sizing, queuing, or leaks; Trace B points to downstream latency or the network. Pair traces with pool acquire metrics/histograms when clients do not emit separate acquire spans; never assume an outbound span separates every phase automatically.

### 12.3. Spotting Connection Leaks

~~~text
Before deploy:
  hikari.active=2  idle=10  pending=0
After deploy:
  hikari.active=12 idle=0   pending=35
  DB CPU remains low, request rate unchanged
  acquisition timeouts rise steadily
~~~

This could be a connection leak, long transactions, or DB locks; do not conclude from one metric alone. Inspect thread dumps, transaction durations, slow-query/lock waits, traces, and `try-with-resources` usage. Hikari `leakDetectionThreshold` aids investigation of long-held connections, though **not every warning proves a leak**.

With HTTP streaming, forgetting to close response bodies creates an identical leased/pending signature. Never use raw user IDs, order IDs, tokens, or tenant UUIDs as metric labels; stick to bounded-cardinality route templates, targets, and error enums.


## 13. Testing: Proving Reuse, Pool Bounds, and Zero Leaks

### 13.1. Organizing Tests by Purpose

| Test layer | Dependencies | Invariants to verify |
|---|---|---|
| Unit | Fake clock, fake adapter | Timeout budgets, retry policies, status mapping, target selection |
| HTTP integration | Local fake HTTP server or WireMock | Response bodies, HTTP statuses, timeouts, cancellation, redirects, TLS where feasible |
| HTTP pool integration | Delay/connection-controlled fake target | Max per-route, acquire timeout, leased/available/pending, release |
| JDBC integration | PostgreSQL Testcontainers + Hikari | Concurrency, transactions, SQL locks, DB pool starvation |
| Component test | App + DB + downstream fake | REST → DB → HTTP → error mapping, idempotency/rollback |
| Load/staging | Multi-instance + controlled targets | Peak throughput, p99, resource budgets, recovery, autoscaling |

**Do not equate "sharing one `HttpClient`" with "proving one TCP connection was reused".** Functional tests with one instance prove code reuses the client object; proving socket reuse requires connection stats on both ends, server-side peer connection IDs, or packet captures. Asserting identical remote ports across environments often flakes because LBs/servers may close connections intentionally.

### 13.2. Java JUnit 5 with a Real Localhost HTTP Target

Use JDK's `com.sun.net.httpserver.HttpServer` for a lightweight local HTTP server whose lifecycle the test controls:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class HttpClientReuseIT {
    @Test
    void sharedClientCanServeManyRequests() throws Exception {
        AtomicInteger handled = new AtomicInteger();
        HttpServer target = HttpServer.create(
            new InetSocketAddress("127.0.0.1", 0), 0);

        target.createContext("/ping", exchange -> {
            handled.incrementAndGet();
            byte[] body = "ok".getBytes(StandardCharsets.UTF_8);
            exchange.getResponseHeaders().set(
                "Content-Type", "text/plain");
            exchange.sendResponseHeaders(200, body.length);
            try (var output = exchange.getResponseBody()) {
                output.write(body);
            }
        });

        target.start();
        try {
            String url = "http://127.0.0.1:"
                + target.getAddress().getPort() + "/ping";

            HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(2))
                .build();

            for (int i = 0; i < 20; i++) {
                var request = HttpRequest.newBuilder(URI.create(url))
                    .timeout(Duration.ofSeconds(3))
                    .GET()
                    .build();
                var response = client.send(
                    request, HttpResponse.BodyHandlers.ofString());
                assertEquals(200, response.statusCode());
                assertEquals("ok", response.body());
            }

            assertEquals(20, handled.get());
        } finally {
            target.stop(0);
        }
    }
}
~~~

**Test limitation:** 20 HTTP calls succeed through **one `HttpClient` instance**, yet they could still open multiple sockets depending on server/runtime behavior. To verify pooled reuse, track server TCP connections or inspect Apache connection manager `getTotalStats()`. For JDK HTTP/2, use a genuine HTTP/2-capable target to verify negotiated versions and stream behavior; the JDK server here is a basic HTTP/1.1 test server.

### 13.3. Testing Acquisition Timeout with Apache Max Per Route = 2

Build a fake Inventory server holding **two HTTP/1.1 requests** open via a `CountDownLatch`. Configure per-route pool max 2 and `connectionRequestTimeout=300ms`.

~~~text
Given:
  target accepts GET /slow but blocks response until latch releases
  client pool maxTotal=2, maxPerRoute=2
  acquisition timeout=300ms

When:
  request A and request B run concurrently, occupying both connections
  request C calls the same route while A/B are still waiting

Then:
  C fails with acquisition timeout when no slot frees in time
  target never received request C
  release latch so A/B complete and read/close bodies
  subsequent request D succeeds
  at test end pool leased == 0, zero resource leaks
~~~

Use barriers/latches and bounded deadlines instead of blind `Thread.sleep`. Assert how many requests **actually reached the target**, not just caller status codes. For error mapping, services may return `503` per contract when pools exhaust; if an API enforces per-user quotas and the caller exceeded quota, use `429` per quota policy. Never hard-code "every acquire timeout = HTTP 429".

### 13.4. Testing JDBC Pool Starvation Against Real PostgreSQL

Use Testcontainers PostgreSQL (matching production migrations/driver) with Hikari max 2:

1. Have two workers/transactions hold JDBC connections deliberately via a latch.
2. Have a third request call `dataSource.getConnection()`, verifying it times out near `connection-timeout`.
3. Release both connections in `finally` / `try-with-resources`.
4. Execute a new query and confirm the pool recovers without data loss.
5. Compare a service variant holding a DB connection across a slow fake HTTP call against a split-transaction variant; measure `Hikari active` and `pending` durations.
6. With `@SpringBootTest(webEnvironment=RANDOM_PORT)`, remember HTTP requests run on server threads/transactions: `@Transactional` on the test method does not roll back commits made by HTTP requests.

H2 tests fail to prove PostgreSQL locking, isolation, and connection limits. When using RLS/session tenant contexts, verify pooled JDBC connections **do not retain prior tenant session state** across requests; use `SET LOCAL` inside transactions and test across multiple tenants.

### 13.5. Fault Injection and Regression Matrix

| Scenario | Expectation / evidence |
|---|---|
| Cold vs. warm calls to same host | Warm calls cut setup cost when reused; measure opened sockets rather than guessing |
| Per-route pool hits max | Bounded pending/acquire timeouts, zero OOM |
| Downstream slow while pool has idle slots | Request/deadline timeout triggers cleanly, trace pinpoints target |
| Target closes idle socket | Client detects/resets and retries safely if method permits |
| Target changes IP after rolling deploy | Connection lifetime/draining shifts traffic smoothly to new targets |
| HTTP/2 multiple streams | Do not assume 1 request = 1 socket; monitor max streams/latency |
| Aborted streaming response | Closing frees resources; pool does not stay leased |
| JDBC transaction waits 4s on HTTP | Hikari pending climbs; splitting transactions shrinks hold time |
| Scale from 4 to 16 pods | Total DB/outbound connections stay within budget |
| GET timeout followed by retry | Backoff+jitter, deadline never exceeded |
| POST payment timeout after send | Outcome may be UNKNOWN; zero double-charges |
| Tenant A token on client shared with Tenant B | Headers/responses never leak credentials or data |
| Pool shutdown | No leaked eviction threads, sockets, or timers |

### 13.6. Load Testing Without Artificially Pretty p99s

A controlled performance test should record:

- **Offered** RPS and **achieved/successful** RPS, 2xx/4xx/5xx counts, timeout counts.
- p50/p95/p99 **including both acquire wait and response time**, not service time alone.
- Active/idle/pending HTTP connections, HTTP/2 streams, Hikari pool stats, and upstream capacity.
- CPU, memory, sockets/FDs, GC, thread/event-loop lag, and TCP resets if visible.
- Actual **retries reaching targets**, timeout budgets, pod counts, and fan-out ratios.
- Negotiated protocol version, TLS termination, LB idle timeouts, DNS/lifetimes, and runtime versions.

Ramp load in steps, measure steady state after warmup, enforce stop thresholds, and isolate staging resources. If a load generator waits for each request to finish before sending the next, it hides tail latency during stalls (**coordinated omission**). Use appropriate arrival-rate generators and report all errors/rejections rather than filtering out timed-out requests from percentiles.

## 14. Do Not Overlook Caching, Pagination, and Fan-Out

Connection pooling lowers transport setup overhead, yet cannot make an overly chatty API fast:

- **N+1 HTTP calls:** querying Inventory once per order turns a 100-order page into 100 outbound calls. If the target offers a batch API, collapse 100 calls into a few.
- **N+1 DB queries:** JPA lazy loading triggers excessive SQL round-trips. Fix query/fetch plans and bound page sizes before enlarging Hikari pools.
- **Public read caches:** valid caching eliminates downstream calls; enforce tenant/user authorization, `Cache-Control`, freshness, and invalidation properly.
- **ETag/conditional requests:** trims payload transfers when unchanged, provided status codes, proxies, and API semantics align.
- **Fan-out:** `GET /orders` calling Inventory + Pricing + Shipping multiplies downstream concurrency per incoming request; in parallel, p99 tracks the slowest hop.
- **Idempotency:** retries issue extra HTTP calls for one logical operation; enforce keys and deduplication at the proper boundary.

**Optimize call patterns first, then connection counts.** If every request triggers 100 redundant downstream calls, opening 200 more connections only pushes the bottleneck onto Inventory. Balance concurrency, batching/caching, and business consistency requirements.

## 15. Anti-Patterns and Fixes

| Mistake | Consequence | Fix |
|---|---|---|
| Creating `HttpClient` or manager per request | Repeated TCP/TLS handshakes, socket churn | Singleton bean/client per target and identity |
| Forgetting to close streaming bodies or JDBC connections | Leased counts climb, pending timeouts | `try-with-resources` / explicit lifecycle |
| Pooling without an acquisition timeout | Unbounded waiting queues | Bounded pending + acquire timeout |
| Increasing `maxConnections` when slow | Overloads DB or downstream | Measure pending, CPU, locks, upstream capacity |
| Single pool without per-route limits | One hot target starves others | Per-route budgets or isolated pools |
| Holding JDBC transactions across HTTP calls | Pins Hikari/locks during network waits | Short transactions, outbox/versioning |
| Setting only connect timeout | Reused sockets can still hang forever | Response timeouts and operation deadlines |
| Retrying every `IOException` | Retry storms, duplicate side effects | Retry budgets, jitter, idempotency |
| Setting user token as default on shared client | Cross-tenant credential leakage | Per-request auth, credential isolation |
| Ignoring LB idle timeouts | Resets on first call after idle periods | Idle eviction, max lifetime, validation |
| Confusing HTTP/2 max streams with socket counts | Mis-sized capacity | Track active streams and backpressure |
| Each pod opening hundreds of DB connections | Exceeds cluster DB connection budget | Size for max autoscale pods and DB limits |
| Taking downstream URLs straight from requests | SSRF, credential exfiltration | Destination allowlists, disable open redirects |
| Watching HTTP status while ignoring pool metrics | Blind to acquire waits and leaks | Combine traces, pool stats, upstream health |
| Spawning unbounded per-tenant clients | Too many tiny pools, socket/memory bloat | Isolate by identity only when needed, with upper bounds |

## 16. Practice Exercises

### Exercise 1 — Concurrency and Pool Budgets

Orders API calls Inventory 240 times/second. Average HTTP/1.1 connection hold time is **125 ms**. There are 8 pods, max 20 connections/pod to Inventory. Inventory handles around 100 concurrent requests comfortably.

Compute cluster-wide average concurrency and potential connections; evaluate doubling peak load plus rising latency. Explain why **physical connection** math does not map directly to HTTP/2.

**Reference:** \(240 \times 0.125 = 30\) average in-flight requests, 8 × 20 = 160 potential connections; never treat 160 as needed or safe capacity. Load-test, measure queues, and cap concurrency to upstream limits.

### Exercise 2 — Refactor Per-Request HTTP Client Creation

Legacy code:

~~~java
@GetMapping("/api/stock")
String stock(@RequestParam String sku) throws Exception {
    var client = HttpClient.newHttpClient();
    var request = HttpRequest.newBuilder(
        URI.create("https://inventory.example.test/stock?sku=" + sku))
        .GET().build();
    return client.send(
        request, HttpResponse.BodyHandlers.ofString()).body();
}
~~~

Refactor to inject an `@Bean HttpClient` into an adapter, encode the query parameter, add connect/request timeouts, check HTTP status, and avoid returning error JSON as a Shop API 200. Write tests against a fake target.

**Criteria:** no per-call client instantiation; callers cannot specify target URLs; bodies and errors follow contract.

### Exercise 3 — Apache Pool Saturation

Configure Apache HttpClient 5 with `maxTotal=4`, `maxPerRoute=2`, and acquisition timeout 300 ms. Have a fake target stall the first two requests with a latch. Send three concurrent requests to that target.

Describe the third request's outcome, release the two connections, verify subsequent calls succeed, and inspect `leased/available/pending`. Distinguish acquisition timeout from response timeout.

**Criteria:** test uses barriers/latches and deadlines, proving the third request never reached the target prior to acquiring a slot.

### Exercise 4 — HikariCP Starvation

Orders API handles 20 concurrent requests with Hikari max 10. Each transaction queries the DB and then waits 4 seconds on Payment API. Predict Hikari `active/idle/pending` metrics and the impact on endpoints unrelated to Payment. Redesign with short transactions, outbox, and idempotency.

**Criteria:** minimize DB connection hold time without losing payment invariants on UNKNOWN timeout outcomes.

### Exercise 5 — HTTP/2 Streams

Inventory supports HTTP/2 with a bounded max concurrent streams limit. Over one TLS connection, the caller fires hundreds of concurrent requests. Why do queues and latency still appear? Design tests measuring negotiated protocol, active streams, timeouts, and concurrency bulkheads, comparing with HTTP/1.1.

**Criteria:** clearly separate physical connections, streams, and upstream capacity.

### Exercise 6 — Stale Sockets After Deploy

The first request after 10 idle minutes hits connection reset, while subsequent calls succeed. The LB idle timeout is shorter than client retention. Propose idle eviction, max lifetime, metrics, and a test simulating target socket closure. Why must `POST /payments/capture` never be blindly retried?

**Criteria:** safe handling backed by metrics, with zero double-charges.

### Exercise 7 — Debugging Rising p99 Despite Low 5xx

After a deploy, p99 jumps from 150 ms to 2 seconds. Hikari `active=max`, `pending=35`, DB CPU is low, and traffic is unchanged. State at least three hypotheses, metrics to inspect, how to distinguish leaks vs. locks vs. HTTP-in-transaction, and a post-fix benchmark plan.

**Criteria:** do not blindly raise max pool size; measure connection hold durations, lock waits, and acquire times.

### Exercise 8 — Total Connections Under Autoscaling

Production runs 16 pods, each with Hikari `maximumPoolSize=20`; PostgreSQL allows 250 connections, reserving 50 for admin/other apps. Calculate Orders API's potential connections and set a max/pod budget for 16 active pods. Discuss surge pods, schedulers/migrations, and shared DB poolers.

**Reference:** 16 × 20 = 320 > 200 available. With strictly 16 pods and no other app connections, 12/pod yields 192 connections; leave **extra headroom** for surge pods and background workers.

## 17. Self-Check Questions, Checklist, and References

### Quick Questions

1. **Does one `HttpClient` always equal one TCP connection?** No; one instance can manage multiple connections and/or streams.
2. **Does HTTP/1.1 support persistent connections by default?** Yes, though servers/LBs may close them.
3. **Does HTTP/2 allow unlimited concurrent requests?** No; max streams, flow control, and upstream capacity still apply.
4. **How does acquisition timeout differ from connect timeout?** One waits for a pool slot; the other waits to establish a new socket.
5. **Does response timeout equal the full business deadline?** No; pool waiting, parsing, retries, and multiple hops also take time.
6. **What does `close()` on a Hikari-managed JDBC `Connection` do?** Usually returns the logical connection to the pool.
7. **Why are HTTP calls inside `@Transactional` hazardous?** They can hold DB connections and locks across network waits.
8. **Is plugging \(\lambda \times p95\) into Little's Law valid?** No; use the average residence time of the stage under study.
9. **Does increasing max connections per pod always raise throughput?** No; it can overload the DB or downstream.
10. **Can multiple tenants share one underlying socket pool?** Possibly if protocol/identity permits, yet never share tokens, cookies, caches, or skip authorization.
11. **Can a pool safely auto-retry POSTs?** No; side effects require explicit idempotency contracts.
12. **How do you detect pool saturation?** Combine leased/idle/pending counts, acquire wait times, timeouts, and traces.
13. **Why configure max idle time and max lifetime?** To retire stale sockets, stale IPs/certs, and long-lived resource bloat.
14. **Does pooling replace batching/caching for N+1?** No; eliminate redundant calls directly.

### Operational Checklist

- Is the HTTP client reused across requests with a shutdown lifecycle and guaranteed body consumption/closure?
- Are the negotiated protocol (HTTP/1.1 vs. HTTP/2) and stream/request limits known?
- Are max total/per-route limits, pending queues, and acquire/connect/response/deadline timeouts explicitly configured?
- Are idle TTL, max lifetime, and DNS/LB/TLS rotation aligned with infrastructure?
- Is HikariCP sized against **maximum pod count** and the DB's total connection budget?
- Are DB transactions kept short without holding connections across network waits?
- Do retries enforce budgets, jitter, deadlines, `Retry-After`, and idempotency for side effects?
- Do pool metrics and traces separate acquire wait from upstream wait without leaking sensitive data?
- Are saturation/leak/stale-socket tests, cross-tenant credential tests, resource exhaustion tests, and bounded load tests in place?
- Were batching, caching, and fan-out reduction considered before raising connection counts?

### References

- **RFC 9110 — HTTP Semantics:** https://www.rfc-editor.org/rfc/rfc9110
- **RFC 9113 — HTTP/2:** https://www.rfc-editor.org/rfc/rfc9113
- **JDK 17 `HttpClient`:** https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html
- **Spring Framework — REST Clients:** https://docs.spring.io/spring-framework/reference/integration/rest-clients.html
- **Apache HttpComponents Client 5:** https://hc.apache.org/httpcomponents-client-5.4.x/
- **Reactor Netty HTTP Client:** https://projectreactor.io/docs/netty/release/reference/http-client.html
- **HikariCP configuration:** https://github.com/brettwooldridge/HikariCP#configuration-knobs-baby
- **Spring Boot DataSource:** https://docs.spring.io/spring-boot/reference/data/sql.html
- **Spring Boot Metrics:** https://docs.spring.io/spring-boot/reference/actuator/metrics.html
- **OWASP SSRF Prevention Cheat Sheet:** https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html

**Remember:** connection pooling eliminates repeated setup costs and enables transport reuse, yet real effectiveness depends on **resource limits, response/transaction lifecycles, concurrency budgets, and target capacity**. High-performing REST systems coordinate HTTP keep-alive/HTTP2 streams, HikariCP, timeouts/retries/idempotency, TLS, security, observability, and load testing—not just raising socket counts.
