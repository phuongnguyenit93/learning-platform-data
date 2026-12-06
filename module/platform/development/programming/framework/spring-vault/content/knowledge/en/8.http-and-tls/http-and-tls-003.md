# Connection Reuse, Connection Pools, and Concurrency Limits

## 1. Why Should Connections to Vault Be Reused?

In a Java application using **Spring Vault**, operations such as workload authentication, reading KV secrets through `VaultTemplate`, encrypting with Transit, obtaining PKI certificates, or renewing tokens and leases all make HTTP calls to **HashiCorp Vault**. If every call opened a new TCP connection and set up a fresh TLS session, handshake and socket-management overhead could grow substantially under heavy traffic.

**Connection reuse** lets an HTTP client send multiple requests **sequentially** over a single active connection. A **connection pool** keeps and distributes multiple connections to serve concurrent requests without repeatedly creating new connections.

Three practical goals:

1. **Reduce latency and resource usage** by avoiding repeated TCP/TLS handshakes on every request.
2. **Cap the number of maintained connections** to Vault, proxies, or load balancers.
3. **Control concurrent load** so the application does not flood Vault during incidents or traffic spikes.

A connection pool helps manage resources, but **pool size does not automatically equal the maximum number of business operations**: many threads may be queued waiting for connections, and there may be multiple application instances and distinct HTTP clients.

## 2. HTTP Keep-Alive and Connection Lifecycle

With HTTP/1.1, a TCP connection can stay open after a response completes to serve the next request. When using HTTPS, that TCP connection already holds a TLS session; reusing it avoids a new TLS handshake.

```text
No reuse:
  GET secret A ── new TCP/TLS ──► Vault ── close connection
  GET secret B ── new TCP/TLS ──► Vault ── close connection

With reuse:
  GET secret A ─┐
  GET secret B ─┼── open TCP/TLS ──► Vault
  POST transit ─┘      (executed sequentially on the connection)
```

In the standard HTTP/1.1 model used by synchronous HTTP clients, while one connection is busy handling a request, other requests must borrow another connection or wait; do not assume one connection handles multiple requests in parallel. HTTP/2 uses a different multiplexing mechanism, but **do not assume by default** that `VaultTemplate`'s transport uses HTTP/2.

Conditions for a connection to be reused:

- The connection is still alive and has not been closed by the server, proxy, or load balancer due to an idle timeout.
- The HTTP client permits keep-alive and has not evicted the connection from the pool.
- The response body has been fully read and properly closed so the connection returns to the pool.
- The connection matches the target/route being called.

**TLS session resumption** reduces the cost when a new TLS connection must be established, whereas **connection reuse** continues using the already-open connection. These two concepts are related but not identical.

## 3. How Does a Connection Pool Work?

A pool can hold **available/idle** connections, hand out connections to active requests (**leased**), and track requests waiting for a connection (**pending**).

```text
                     Request from VaultTemplate
                             │
                             ▼
                  ┌───────────────────────┐
                  │ HTTP connection pool  │
                  │ maxPerRoute / maxTotal│
                  └───────────────────────┘
                    │                 │
        free connection available   pool full
                    │                 │
                    ▼                 ▼
                leased          wait in queue
                    │        (pool-acquire timeout)
                    ▼                 │
                Vault API ◄───────────┘ when a connection frees up
                    │
                    ▼
              return connection to pool
```

For example, with a maximum of **8 connections for the route to Vault** and 20 requests arriving at once: at most about 8 requests can hold connections for that route simultaneously under HTTP/1.1; the remaining 12 requests either wait in the pool or fail once the wait timeout expires. Setting the pool size to 8 **does not automatically prevent** the system from spawning 20 threads or 20 business requests.

### 3.1. `maxTotal` and `maxPerRoute`

In Apache HttpClient, two common limits are:

| Parameter | Meaning | Example |
| --- | --- | --- |
| `maxTotal` | Maximum connections across the entire pool. | 32 connections across all routes. |
| `maxPerRoute` | Maximum connections for **a single HTTP route**. | 16 connections to the Vault route. |
| `connectionRequestTimeout` | Maximum time a request **waits for the pool to lease a connection**. | 2 seconds. |
| `connectTimeout` | Wait limit to establish a new connection. | 3 seconds. |
| `responseTimeout` / `socketTimeout` | Wait limits for data in their respective phases; semantics depend on the HTTP client. | 10 seconds illustrative. |

An HTTP route is determined by the endpoint and how the client traverses any proxy, **not by the KV, Transit, or PKI mount**. For instance, two requests both targeting `https://vault.example.internal:8200`—one calling `/v1/secret/...` and another calling `/v1/transit/...`—usually compete for the same per-route limit. If a load balancer sits in front of Vault, the pool sees the route to the load balancer rather than distributing connections directly across backend Vault nodes.

If the application calls only one Vault endpoint, `maxPerRoute` is usually the key limit to watch; raising `maxTotal` to 100 while leaving `maxPerRoute=2` will **not** let that route use 100 concurrent connections.

### 3.2. A Pool Leases Connections; It Does Not Make Retry Decisions

The pool does not know whether a secret `GET` is safe to retry or whether a token-creation/PKI-issue request succeeded on Vault while the response was lost. When a connection closes abruptly or a read timeout occurs, retry logic must weigh **API idempotency** and the overall time budget. Enlarging the connection pool does not fix `403` policy errors, `404` mount errors, or expired tokens.

## 4. Reusing the Right Objects in Spring Vault

In Spring Vault, `VaultTemplate` provides synchronous operations; the underlying HTTP transport sits behind `RestTemplate` and its `ClientHttpRequestFactory`. To reuse connections effectively, an application usually needs to reuse the **HTTP client and connection manager** across calls.

**Do:**

- Instantiate and share `VaultTemplate`/the HTTP client at application scope or as Spring beans with a clear lifecycle.
- Use a pooled HTTP client when the workload sends many concurrent requests.
- Close the HTTP client/pool on application shutdown to release sockets.
- If multiple components call Vault (e.g., authentication/session manager, token/lease renewal), check which HTTP transport each uses and configure limits for every relevant transport.

**Avoid:**

- Creating a new `CloseableHttpClient`, connection manager, and `VaultTemplate` inside **each** user request.
- Closing a shared `CloseableHttpClient` prematurely while other beans still use it.
- Setting `Connection: close` on every request and still expecting keep-alive benefits.
- Blindly increasing pool size without observing Vault latency, queued threads, and overall load limits.

In Spring Cloud Vault, properties such as `spring.cloud.vault.uri`, `connection-timeout`, and `read-timeout` configure the endpoint and timeouts for that integration; they are **not** a universal contract controlling `maxTotal`, `maxPerRoute`, or `poolAcquireTimeout` for every custom HTTP client. Verify the actual HTTP client configured by your Spring Cloud Vault version, or supply your own transport via the extension points of that version.

## 5. Example: Spring Vault with a Pooled Apache HttpClient 5

The configuration below illustrates **Spring Framework 6.x / Apache HttpClient 5.x** paired with Spring Vault using `VaultTemplate`. The project needs compatible dependencies for `spring-web`, `spring-vault-core`, and Apache HttpClient 5. The application must define a workload-appropriate `ClientAuthentication` bean (e.g., AppRole or Kubernetes authentication); the example avoids hardcoding tokens in source code.

```java
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.util.TimeValue;
import org.apache.hc.core5.util.Timeout;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.VaultTemplate;

@Configuration(proxyBeanMethods = false)
public class VaultHttpClientConfiguration {

    @Bean(destroyMethod = "close")
    CloseableHttpClient vaultHttpClient() {
        ConnectionConfig connectionConfig = ConnectionConfig.custom()
                .setConnectTimeout(Timeout.ofSeconds(3))
                .setSocketTimeout(Timeout.ofSeconds(10))
                .setTimeToLive(TimeValue.ofMinutes(5))
                .build();

        PoolingHttpClientConnectionManager pool =
                PoolingHttpClientConnectionManagerBuilder.create()
                        .setMaxConnTotal(32)
                        .setMaxConnPerRoute(16)
                        .setDefaultConnectionConfig(connectionConfig)
                        .build();

        RequestConfig requestConfig = RequestConfig.custom()
                .setConnectionRequestTimeout(Timeout.ofSeconds(2))
                .setResponseTimeout(Timeout.ofSeconds(10))
                .build();

        return HttpClients.custom()
                .setConnectionManager(pool)
                .setDefaultRequestConfig(requestConfig)
                .evictExpiredConnections()
                .evictIdleConnections(TimeValue.ofSeconds(30))
                .build();
    }

    @Bean
    VaultTemplate vaultTemplate(
            CloseableHttpClient vaultHttpClient,
            ClientAuthentication authentication) {
        VaultEndpoint endpoint = new VaultEndpoint();
        endpoint.setScheme("https");
        endpoint.setHost("vault.example.internal");
        endpoint.setPort(8200);

        HttpComponentsClientHttpRequestFactory factory =
                new HttpComponentsClientHttpRequestFactory(vaultHttpClient);
        return new VaultTemplate(endpoint, authentication, factory);
    }
}
```

Meaning of the limits in this example:

1. The pool manages at most **32 connections** across all routes, with at most **16 connections for a single route**.
2. A request waiting longer than **2 seconds** for the pool to grant a connection can fail rather than queueing indefinitely.
3. When a new connection is needed, connect timeout limits connection setup time; socket/response timeouts bound data wait intervals according to Apache HttpClient 5 semantics.
4. Connections have a bounded lifetime; expired and long-idle connections are evicted to reduce the risk of reusing stale sockets.
5. `CloseableHttpClient` is a shared bean closed when the container shuts down.

These are **illustrative values**, not an optimal default for every application. Setting `connectionRequestTimeout`, connect timeout, and response timeout does not create a single overall deadline for the entire business operation. How timeouts—especially connect and socket timeouts—are configured can differ across Apache HttpClient and Spring Framework versions; cross-check the versions used in your project.

**For HTTPS with an internal CA**, you must still configure appropriate trust material/TLS on the client. The snippet above illustrates pooling and timeouts without configuring a custom SSL truststore; never disable certificate verification just to make an example run.

## 6. Application-Level Concurrency Limits

A connection pool bounds HTTP resources **after a request enters the transport**. If you do not want hundreds of threads piling up waiting for connections, you can cap the number of business calls to Vault **before** they reach the HTTP client.

Example of a concurrency gate using `Semaphore`:

```java
import java.util.concurrent.Callable;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

public final class VaultCallLimiter {
    private final Semaphore permits = new Semaphore(12);

    public <T> T execute(Callable<T> operation) throws Exception {
        if (!permits.tryAcquire(250, TimeUnit.MILLISECONDS)) {
            throw new RejectedExecutionException("Vault is overloaded on the client side");
        }

        try {
            return operation.call();
        } finally {
            permits.release();
        }
    }
}
```

Using it with an existing Vault operation:

```java
VaultCallLimiter limiter = new VaultCallLimiter(); // share one instance
var response = limiter.execute(
        () -> vaultTemplate.read("secret/data/app/config"));
```

This example allows at most **12 calls through the limiter concurrently** within the scope of the instance sharing the limiter. Once 12 calls are active, a new request waits at most 250 ms for a permit, then receives a clear error so the business layer can decide how to respond. The `finally` block ensures the permit is released even when Vault returns an error or throws an exception.

This limit applies **only to calls routed through the limiter**, not automatically to a renewal scheduler or another `VaultTemplate`. If token/lease renewal is high-priority, consider a dedicated limit or sufficient pool headroom; leaving 4 connections between a limiter of 12 and a pool of 16 **is not yet** a hard guarantee that renewal always gets a connection.

One layout option:

```text
N business requests
       │
       ▼
Semaphore (12 permits/instance)
       │    over limit -> short wait or fail fast
       ▼
VaultTemplate
       │
       ▼
HTTP pool (16 connections/route, 32 total)
       │
       ▼
Vault endpoint / load balancer
```

The pool caps the connection count; the semaphore manages **concurrent work** before it enters the pool queue. For asynchronous pipelines, the equivalent mechanism may be a bounded queue, bulkhead, or concurrency limit on a reactive operator; pick an approach matching your actual HTTP client.

## 7. Calculating Limits Across Multiple Instances

A connection limit inside a single process is not a cluster-wide limit across all application instances.

Suppose:

- There are **6 replicas** of a Java service.
- Each replica configures a pool with `maxPerRoute = 16` for Vault.
- All 6 replicas call the same Vault hostname.

Then the theoretical ceiling from **these six pools** toward that route is:

```text
6 replicas × 16 connections/replica = up to 96 connections
```

The number 96 only describes the combined cap from those pools. Reality also depends on active open connections, timeouts, load balancers, routing, and other clients (authentication, monitoring, agents, or other services) connecting to Vault simultaneously.

When capacity planning, consider all of these together:

| Factor | Questions to Ask |
| --- | --- |
| Replica count | How many instances can autoscale at peak load? |
| Connections/route per replica | How many connections may each instance hold to the endpoint? |
| Truly concurrent requests | How many Vault calls are executing rather than waiting in the pool? |
| Vault latency | How do p95/p99 latencies differ across KV, login, Transit, and PKI? |
| Vault/proxy limits | How much load can the backend, listener, gateway, and rate limits sustain? |
| Request budget | How much time is available for pool wait, connect, reading the response, and retries? |

Do not size the pool simply to match the web server thread count. One approach is to measure Vault call rate and average/tail processing time; concurrent active requests are roughly **request rate × processing time**, adjusted for bursts, retries, and slow operations. Then tune and load-test with realistic replica counts.

## 8. Idle Connections, Stale Connections, and Vault Topology Changes

An idle connection is not guaranteed to remain valid forever. Servers, ingresses, or load balancers may close sockets after an idle timeout. When Vault HA changes leaders or Pods are replaced, existing connections can also be dropped.

Common safeguards include:

- **Idle eviction:** clean up connections idle beyond a sensible threshold, balancing reuse against holding sockets too long.
- **Connection TTL:** bound a connection's lifetime so connections are periodically recreated.
- **Stale connection validation** if supported by the transport: verify a connection is still usable before leasing it out.
- **Bounded timeouts and retries:** handle transient connection failures without causing a retry storm; base retry choices on whether the API is safe to repeat.
- **Graceful shutdown:** stop accepting new requests, let in-flight requests finish within an allowed window, then close the HTTP client/pool.

**Note on Vault HA:** keep-alive does not guarantee requests are load-balanced across every Vault node; a connection to a load balancer may stay pinned to one backend for its entire lifetime. Do not expect a larger pool to fix a broken cluster or leader-redirect configuration.

**Note on TLS:** reusing connections does not bypass certificate verification when HTTPS connections are established. When Vault or a proxy rotates certificates, existing open connections may stay open until closed; new connections must validate certificates against the active truststore. Ensure DNS, CA, and hostname configurations match the endpoint used by the application.

## 9. Impact on KV, Tokens/Leases, Transit, and PKI

Vault APIs have different load profiles, so a shared pool should be observed **by operation type**, even when requests target the same HTTP route.

| Operation Group | Notable Behavior | Effect When the Pool Saturates |
| --- | --- | --- |
| Workload login | Must obtain a token before calling protected APIs. | Slows authentication or makes startup depend on the pool queue. |
| KV read/write | Many fast operations, potentially called frequently. | Adds latency to business requests if every request hits Vault. |
| Token and lease renewal | Often scheduled close to expiration time. | Waiting too long for a connection can cause renewal failure or credential expiry. |
| Transit encrypt/decrypt | Often sits on a latency-sensitive request path. | Directly impacts business API latency and throughput. |
| PKI issue/revoke | Some requests take longer than KV reads; creates or revokes resources. | Holds connections longer and increases queueing; uncontrolled retries can cause side effects. |

When a dynamic secret or certificate issuance request hits a read timeout, Vault **may still have completed it successfully**. Do not blindly retry every POST just because the client received no response. Assess idempotency, lease duration, and state reconciliation before enabling retries.

If slow operations such as PKI dominate the pool, consider a **dedicated transport for specialized workloads**, or isolate traffic/threads to protect operations with tight deadlines. That increases the number of connections/pools to manage, so include it in the overall system budget.

## 10. Monitoring Connection Pools and Detecting Bottlenecks

With Apache HttpClient 5, `PoolingHttpClientConnectionManager` exposes point-in-time aggregate statistics:

```java
var stats = pool.getTotalStats();
int leased = stats.getLeased();
int available = stats.getAvailable();
int pending = stats.getPending();
int max = stats.getMax();
```

This assumes `pool` is the already-created connection manager whose reference is retained for reading metrics. You can export these gauges to Micrometer or your application's metrics system; avoid creating a new connection manager just to read metrics.

| Metric | When to Investigate |
| --- | --- |
| `leased` stays near `max` | Vault requests are saturating pool capacity; check load and latency. |
| `pending` keeps rising | Requests are queueing; check pool cap and deadlines. |
| High `available` but Vault is slow | The bottleneck may lie in the endpoint, API, retries, or another route rather than the pool. |
| Pool acquire timeouts rising | Waiting for a connection exceeds threshold; reduce pressure, optimize requests, or consider tuning limits. |
| Connect/read timeouts rising | Check network, TLS, Vault latency, and proxy idle timeouts; distinguish from pool wait. |
| Per-API p95/p99 latency rising | Analyze KV, login, renewal, Transit, and PKI separately to avoid wrong conclusions. |

Metrics should use low-cardinality tags, such as operation type `kv_read`, `transit_encrypt`, `pki_issue`, and success/failure outcome. **Never** put tokens, secret paths containing sensitive identifiers, response bodies, or authentication headers into logs or metrics.

Application-observed Vault call duration may include waiting on a semaphore, waiting for a connection, sending the request, and reading the response. Distinguish **client-observed latency** from **Vault server processing latency**.

## 11. Properly Testing Pooling and Concurrency Behavior

An HTTP mock server with controllable latency (or a test Vault environment) helps verify configuration:

1. **Reuse:** send consecutive requests to an endpoint and confirm fewer TCP connections are opened than requests when the server allows keep-alive.
2. **Pool cap:** hold multiple slow responses simultaneously; confirm leased connections never exceed `maxPerRoute`/`maxTotal`.
3. **Pool wait:** send more requests than the pool allows; verify requests wait and hit the configured pool-acquire timeout.
4. **Application overload:** use a limiter with 12 permits and send more concurrent calls than the limit; confirm excess requests fail cleanly in a controlled way and permits do not leak on errors.
5. **Idle close:** let the server/proxy actively close idle connections; verify the client drops stale connections and recovers on the next request per configuration.
6. **Vault HA or proxy backend switch:** verify connections are recreated after failover without infinite retries.
7. **Token/lease renewal:** when the pool is busy, verify the renewal schedule and timeouts do not cause unexpected token/lease expiration.

Tests must run through the **exact `VaultTemplate` and HTTP client used by the application**. A passing standalone `curl` call does not prove the application's pool is configured properly.

### Quick Troubleshooting Table

| Symptom | Likely Cause | First Step |
| --- | --- | --- |
| High `pending`, pool-acquire timeout | Undersized pool or requests holding connections long | Measure leased/pending and latency, optimize concurrency; adjust pool size with evidence. |
| Connect timeout, low `pending` | TCP routing, endpoint, proxy, network | Check DNS, host/port, listener, and firewall. |
| Read/socket timeout, high `leased` | Vault/proxy slow to return data | Check API latency, backend health, timeouts, and socket-holding requests. |
| Error reusing connection after idle | Server/proxy closed socket, stale connection | Check idle TTL, eviction, and appropriate retries. |
| HTTP `403` | Auth, token, policy, namespace | Verify Vault permissions; enlarging the pool will not fix this. |
| HTTP `429` or `5xx` | Rate limit, overload, or Vault/proxy error | Throttle on the client, use jittered backoff, monitor load, and cap retries. |

## 12. Self-Practice Scenarios

**Scenario A — 30 concurrent requests, 8-connection pool:** if all target the same Vault route over HTTP/1.1, at most about 8 concurrent calls hold connections; the rest wait in the pool. If Vault latency increases, pending requests can grow even though the application opens no extra connections.

**Scenario B — Increasing `maxTotal` from 20 to 100 leaves throughput unchanged:** inspect `maxPerRoute`. If there is only one Vault route and the per-route limit stays at 5, raising `maxTotal` does not increase the connection limit for that route.

**Scenario C — 5 replicas all raise pool size from 10 to 50:** the theoretical connection ceiling from those replicas rises from 50 to 250. If Vault or the ingress is already overloaded, this change can make things worse; measure actual load, queued requests, error rates, and SLAs before scaling up.

**Scenario D — Slow renewal during a KV burst:** KV requests occupy the shared pool, forcing token/lease renewal tasks to wait. Evaluate headroom, the renewal schedule, a separate pool/transport for critical tasks, or KV concurrency limits instead of merely extending token TTL.

### Key Takeaway

In Spring Vault, **keep-alive** enables reusing a TCP/TLS connection, a **connection pool** regulates how connections are shared, and **application-level concurrency limits** govern how much work can call Vault at once. To optimize safely, share the HTTP client according to the application lifecycle, configure both `maxTotal`/`maxPerRoute` and pool-acquire timeouts, account for load across all replicas, monitor `leased`/`pending` alongside latency, and test KV, authentication, token/lease, Transit, and PKI flows separately.
