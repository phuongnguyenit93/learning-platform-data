# Choosing Connection Counts and Concurrency Limits

## 1. Why Connection Counts to Vault Affect Both Performance and Reliability

A Spring Boot application may concurrently read KV secrets, encrypt data with Transit, fetch dynamic database credentials, and request PKI certificates. All of these can generate HTTP requests to **HashiCorp Vault** via **Spring Vault**. If every request opens a fresh TLS connection, the system wastes time on handshakes and network resources. If the connection pool is too small, worker threads wait for connections; if too many concurrent requests are allowed, the application can overload Vault, raise timeouts, and trigger retry loops.

This lesson belongs to the **Observability and Performance** chapter of the **SPRING_VAULT** module. The focus is **choosing connection counts and concurrency limits** for Java applications using `VaultTemplate`/`VaultOperations`, coordinated with workload authentication, Vault policies, token and lease lifecycles, KV/Transit/PKI operations, observability, and integration testing.

A sound configuration must answer four questions simultaneously:

1. How many **reusable HTTP connections** to Vault does one application instance need?
2. How many **concurrent Vault calls** are permitted?
3. When demand exceeds the limit, will requests **wait with a timeout, fail fast, or queue**?
4. If a request is slow, fails, or retries, can the system protect **login, renewal, and other critical paths**?

There is no magic constant like "every application should open 100 connections." You must measure load, response times, replica scale, and Vault capacity in a production-like environment.

## 2. Distinguishing Connections, Concurrency, Rate, and Threads

These concepts are related but **not equivalent**:

| Concept | Meaning | Control Mechanism |
| --- | --- | --- |
| **TCP/TLS connection** | Network channel to a Vault endpoint or proxy; reusable | HTTP client connection pool, keep-alive |
| **Max connections per route** | Maximum HTTP connections to a specific target/route | HTTP connection manager |
| **Max connections total** | Maximum HTTP connections across one client | HTTP connection manager |
| **In-flight requests / concurrency** | Calls currently executing or awaiting a response simultaneously | Semaphore, bulkhead, worker pool |
| **Request rate / RPS** | New requests dispatched per second | Rate limiter, token bucket, queue |
| **HTTP client thread** | Execution thread waiting on I/O in a synchronous client | Executor/thread pool or virtual threads |
| **Timeout** | Time allowed at each call stage | Client request factory, HTTP client, application |
| **Database connection pool** | JDBC connections to the database, e.g., HikariCP | HikariCP, **not** the Vault HTTP pool |

In synchronous HTTP/1.1 calls, one connection typically handles one in-flight request at a time; keep-alive allows reusing that connection for subsequent requests. With HTTP/2, multiplexing changes the relationship between connection count and concurrent requests. **Base decisions on the actual capabilities of your HTTP client/proxy/Vault deployment**, rather than assuming every connection uses HTTP/2.

**Increasing connection count will not raise RPS** if the bottleneck sits in Vault storage, CPU, network, TLS proxy, or a database used by a secrets engine. Conversely, adding more workers without raising pool limits may simply queue more workers waiting on HTTP connections.

### 2.1. Three Queues You Need to See

~~~mermaid
flowchart LR
    A[HTTP/gRPC requests arriving at app] --> B[Queue or executor]
    B --> C[Semaphore limiting Vault calls]
    C --> D[HTTP client connection pool]
    D --> E[Load balancer / Vault endpoint]
    E --> F[Vault core, auth, secrets engine, storage]
    F --> G[DB/PKI backend if engine needs it]
~~~

A request may wait in the **executor**, then wait for a **permit**, and finally wait for an **HTTP connection**. Without measuring each stage, all latency gets blamed on "Vault is slow." It is far better to design one or two bounded queues than three deep unowned queues.

## 3. Vault Traffic Characteristics in a Spring Boot Application

Not all Vault APIs have the same latency or criticality.

| Operation | Example | Load Characteristics |
| --- | --- | --- |
| **KV read** | `secret/data/orders/config` | Configuration read; cacheable per policy |
| **Transit encrypt/decrypt** | `transit/encrypt/orders` | Scales with business requests; consider batching |
| **Transit rewrap** | `transit/rewrap/orders` | Migration/batch workload; easily creates bursts |
| **Database dynamic credentials** | `database/creds/orders-ro` | Each read can **mint a new credential and lease** |
| **PKI issue/revoke** | `pki/issue/service` | Creates or revokes certificates; retries require caution |
| **Workload authentication** | Kubernetes, AppRole, JWT | Essential to retain Vault access |
| **Token/lease renewal** | Renewing tokens or leases | Time-bounded; starvation triggers cascading outages |

**Crucial difference:** many KV reads or Transit decrypts are read-only or idempotent in intent, whereas PKI issuance or dynamic database credential reads **have side effects** that allocate new resources. Never apply a blanket "retry on any error" policy across all engines.

Besides explicit controller/service calls, Spring Vault or Spring Cloud Vault also calls Vault to **re-login, renew tokens, and renew/revoke leases**. When sizing, account for this traffic and **reserve headroom** for deadline-sensitive tasks. If an encryption job consumes every connection slot and worker thread, tokens/leases can expire before they can be renewed.

## 4. Calculating Initial Connection Counts from Measurements

### 4.1. Little's Law for In-Flight Requests

For a relatively steady system, **Little's Law** states:

\[
L = \lambda \times W
\]

Where:

- \(L\) is the average number of requests in the system.
- \(\lambda\) is the average completion throughput in requests/second.
- \(W\) is the average time a request spends in the system in seconds.

If you measure **60 Vault requests/second per instance** with an average HTTP call duration of **120 ms**:

\[
L_{\mathrm{avg}} = 60 \times 0.120 = 7.2
\]

On average, roughly 7–8 requests are waiting or being served. This is **average concurrency**, not the max connection pool size to configure immediately. Traffic arrives in bursts, and p95/p99 latencies exceed the mean.

### 4.2. Using p95 as a Conservative Sizing Assumption

Suppose the same instance has:

- Target peak throughput: **60 requests/second**.
- Mean Vault call latency: **120 ms**.
- Load-test p95 latency: **250 ms**.
- Illustrative safety headroom: **50%**.

A **capacity estimate** (noting that substituting p95 for mean is an engineering approximation, not strict Little's Law):

\[
C_{\mathrm{estimate}} \approx
  60 \times 0.250 \times 1.5 = 22.5
\]

You might pick a **starting point** like **24 connections per route** per instance, **32 connections total**, and allow **20 business calls** through a semaphore gate so headroom remains for management/renewal requests sharing the HTTP pool.

These numbers are **exercise assumptions**, not default HashiCorp or Spring recommendations. Validate under real load and account for how Spring Vault handles auth/sessions. A 20-permit semaphore does not strictly reserve 4 connections for renewals if other callers use the pool outside the gate; identify every caller sharing the pool and manage priority explicitly.

### 4.3. Scaling Across Replicas

If each Pod allows up to **24 connections** to Vault and you run **6 Pods**:

\[
C_{\mathrm{fleet}} \leq 24 \times 6 = 144
\]

That is just one service; add other workloads, CI jobs, Vault Agent/proxies, and administrative tasks. When HPA scales from 6 to 20 Pods, potential connections rise to **480**, even with unchanged per-Pod config.

**Therefore measure at both instance and cluster levels.** Per-Pod caps do not replace fleet-wide load control if autoscaling can multiply traffic across all Pods simultaneously.

### 4.4. No Single Formula Fixes Every Bottleneck

If the Vault backend is overloaded, raising `maxConnections` will not reduce latency. If the system is starved for pool connections, graphs typically show **pending connection requests** climbing while Vault CPU/storage latency remains low. If failures start at token auth or a database plugin, symptoms differ again.

The right method is **measure -> hypothesize bottleneck -> change one variable -> re-measure**, never tuning connection counts by guesswork.

## 5. Configuring an HTTP Connection Pool for Spring Vault

`VaultOperations`/`VaultTemplate` typically invokes REST APIs through a synchronous HTTP client. Depending on Spring Framework, Spring Vault versions, and configuration, transport may use JDK HTTP or Apache HttpClient. To gain controlled connection pooling, one option is supplying a `ClientHttpRequestFactory` backed by Apache HttpClient with a Vault-specific pool.

### 5.1. Spring Boot 3 / Spring Framework 6 + Apache HttpClient 5 Example

The example below uses **HttpClient 5** and a bounded connection manager. Ensure the dependency matches your Spring version, e.g., `org.apache.httpcomponents.client5:httpclient5`. Never mix Apache HttpClient **4.x** and **5.x** imports.

~~~java
package com.example.vault.config;

import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.http.io.SocketConfig;
import org.apache.hc.core5.util.Timeout;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.ClientHttpRequestFactory;
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;

@Configuration
public class VaultHttpPoolConfiguration {

    @Bean(destroyMethod = "close")
    CloseableHttpClient vaultHttpClient() {
        PoolingHttpClientConnectionManager manager =
                PoolingHttpClientConnectionManagerBuilder.create()
                        .setMaxConnTotal(32)
                        .setMaxConnPerRoute(24)
                        .setDefaultSocketConfig(
                                SocketConfig.custom()
                                        .setSoTimeout(Timeout.ofSeconds(3))
                                        .build())
                        .build();

        RequestConfig requestConfig = RequestConfig.custom()
                .setConnectionRequestTimeout(
                        Timeout.ofMilliseconds(300))
                .setResponseTimeout(Timeout.ofSeconds(3))
                .build();

        return HttpClients.custom()
                .setConnectionManager(manager)
                .setDefaultRequestConfig(requestConfig)
                .evictExpiredConnections()
                .build();
    }

    @Bean
    ClientHttpRequestFactory vaultRequestFactory(
            CloseableHttpClient vaultHttpClient) {
        return new HttpComponentsClientHttpRequestFactory(
                vaultHttpClient);
    }
}
~~~

**Parameters in this example:**

- `setMaxConnTotal(32)`: caps total connections in **one HTTP client**.
- `setMaxConnPerRoute(24)`: caps connections to one route, typically the Vault endpoint/host:port. If traffic goes through a proxy, verify how routes are keyed.
- `setConnectionRequestTimeout(300 ms)`: max time a request waits to **borrow a connection from the pool**.
- `setResponseTimeout(3 s)`: timeout waiting for the HTTP response; does not replace the application's end-to-end deadline budget.
- `setSoTimeout(3 s)`: socket read timeout at the transport layer; exact behavior depends on client/version.
- `evictExpiredConnections()`: cleans up expired connections using the HTTP client's mechanism.

This example **does not show full TLS configuration**: in production you must verify certificate chains, hostnames, truststores, and Vault/LB TLS policies. Never use `TrustAllStrategy` or disable hostname verification to speed up connections.

**Connect timeout note:** TCP connect and TLS handshake limits must be configured separately via the compatible APIs for your HttpClient version (e.g., connection config/manager or request factory). Do not assume `responseTimeout` bounds DNS, TCP connect, TLS handshake, and permit waiting combined. Verify overall timeouts with integration tests.

### 5.2. Wiring the Request Factory into VaultTemplate

Ensure you configure **the exact HTTP client used by `VaultTemplate`**, not just another `RestTemplate` in the app. Example sketch wiring `VaultEndpoint` and workload-configured `ClientAuthentication`:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.http.client.ClientHttpRequestFactory;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultTemplate;

@Bean
VaultOperations vaultOperations(
        VaultEndpoint vaultEndpoint,
        ClientHttpRequestFactory vaultRequestFactory,
        ClientAuthentication workloadAuthentication) {
    return new VaultTemplate(
            vaultEndpoint,
            vaultRequestFactory,
            workloadAuthentication);
}
~~~

This integration snippet highlights **injecting the HTTP factory into the Vault client**, not manual token creation. Depending on Spring Vault version and session manager, supported constructors/configurations may differ. If using **Spring Cloud Vault auto-configuration**, customize the client/factory via that version's extension points rather than creating two competing `VaultTemplate` beans or assuming changing a general `RestTemplate` bean automatically affects Vault.

When configuring workload auth, also account for HTTP calls that perform login, token renewal, and lease management. If they use a separate HTTP client or session manager, measure and configure **each actual call path**.

### 5.3. Connection Pools Need a Lifecycle

Pools hold system resources; give them a bean lifecycle so the client **closes on application shutdown**, rather than creating a new `CloseableHttpClient` per call. Verify connection reuse via metrics or secret-free network traces, and test how Vault/LBs close long-idle connections.

Behind an HA setup or load balancer, backend nodes can rotate. Clients must handle stale connections and new connections cleanly; never pin node IPs or break certificate verification just to avoid DNS/TLS overhead.

## 6. Limiting Concurrency with a Semaphore / Bulkhead

A connection pool protects **connection count**, not necessarily **queued business calls waiting for connections**. If 500 threads call Vault concurrently against a 24-connection pool, the other 476 threads may queue inside the connection manager, tying up app resources and causing cascading timeouts.

The fix is placing a **concurrency gate** outside business-initiated Vault operations. Java 17+ example:

~~~java
package com.example.vault.resilience;

import java.time.Duration;
import java.util.Objects;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import java.util.function.Supplier;

public final class VaultConcurrencyGate {
    private final Semaphore permits;
    private final long maxWaitMillis;

    public VaultConcurrencyGate(
            int maxConcurrentCalls,
            Duration maxWait) {
        if (maxConcurrentCalls <= 0 || maxWait.isNegative()) {
            throw new IllegalArgumentException("Invalid bulkhead config");
        }
        this.permits = new Semaphore(maxConcurrentCalls, true);
        this.maxWaitMillis = maxWait.toMillis();
    }

    public <T> T execute(Supplier<T> operation) {
        Objects.requireNonNull(operation, "operation");

        final boolean acquired;
        try {
            acquired = permits.tryAcquire(
                    maxWaitMillis, TimeUnit.MILLISECONDS);
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            throw new VaultCallInterruptedException(interrupted);
        }

        if (!acquired) {
            throw new VaultBulkheadFullException(
                    "Vault call concurrency limit reached");
        }

        try {
            return operation.get();
        } finally {
            permits.release();
        }
    }

    public static final class VaultBulkheadFullException
            extends RuntimeException {
        public VaultBulkheadFullException(String message) {
            super(message);
        }
    }

    public static final class VaultCallInterruptedException
            extends RuntimeException {
        public VaultCallInterruptedException(Throwable cause) {
            super("Interrupted while waiting for Vault permit", cause);
        }
    }
}
~~~

Example bean wiring capping **20 business calls** with a max permit wait of **200 ms**:

~~~java
@Bean
VaultConcurrencyGate vaultConcurrencyGate() {
    return new VaultConcurrencyGate(
            20, Duration.ofMillis(200));
}
~~~

Using it with `VaultOperations`:

~~~java
VaultResponse response = gate.execute(
        () -> vaultOperations.read(
                "secret/data/orders/config"));

if (response == null || response.getData() == null) {
    throw new IllegalStateException("Missing KV response");
}
~~~

Key points:

- `Semaphore` counts **calls inside the critical section**, not raw physical connections. Keep only the Vault call inside the wrapper; avoid holding permits during lengthy post-response DB or CPU processing.
- When limits are exceeded, **fail fast or apply backpressure** instead of waiting forever. Upper API layers should map the exception to an appropriate response (e.g., 503 with retry guidance) or a bounded queue.
- `finally` ensures permits are released even when calls throw exceptions.
- On `InterruptedException`, restore the interrupt flag and do not proceed to call Vault.
- `fair=true` reduces starvation risk at some throughput cost; benchmark if latency-sensitive.
- The gate must be a **singleton per application instance**, never instantiated per request.
- Never nest `gate.execute()` inside another `gate.execute()` on the same gate; semaphores are not re-entrant and nesting risks deadlocks.
- With reactive stacks or virtual threads, cheaper threads **do not mean Vault handles infinite concurrency**. You still need a bulkhead at the I/O boundary.

**Open caveat:** This gate only constrains calls **passing through it**. If Spring Vault sessions, token renewals, or lease renewals call Vault outside the gate, they still draw from the HTTP pool. That may be intentional to prioritize renewals; verify total load and real capacity reservation.

## 7. Rate Limiting Is Not Concurrency Limiting

A semaphore caps concurrent requests at `N`. Yet if every request finishes in 5 ms, a 20-permit gate still allows very high theoretical RPS. Conversely, a 50 RPS rate limiter can accumulate 50 concurrent waiting requests if latency climbs to 1 second.

| Goal | Technique |
| --- | --- |
| No more than 20 active Vault calls | Semaphore / bulkhead |
| No more than 100 Vault requests per second | Rate limiter / token bucket |
| Prevent unbounded queue growth | Bounded queue + bounded wait time |
| No more than 32 connections in the HTTP client | Connection manager |
| Never exceed SLA wait budget | End-to-end deadline + per-stage timeouts |
| Prevent batch jobs from starving interactive work | Separate gate/worker pool, admission control |

Across multiple Pods, a local `20 concurrent` limit caps only **each Pod** at 20, not the whole service. If a **fleet-wide** RPS limit is required, a distributed rate-limiting or admission-control mechanism may be needed—designed carefully so it does not become a single point of failure.

Never use connection count as a substitute for rate limiting: small connection limits build long queues without capping RPS when responses are fast.

## 8. Prioritizing Deadline-Sensitive Requests: Authentication and Lease Renewal

One operational risk is **starvation**. A batch job calling Transit can monopolize connections and permits, blocking short-deadline token or database lease renewals.

### 8.1. Designing Two Workload Classes

Suppose a service has two activity classes:

| Class | Examples | Requirement |
| --- | --- | --- |
| **Interactive / security-critical** | Re-login, token/lease renewal, reading secrets needed to keep serving | Strict deadlines, minimal starvation |
| **Background / bulk** | Bulk rewrap, encryption sync, data imports | Pausable, batchable, throughput-capped |

You can use **two concurrency gates**: a small gate for batch work (e.g., 8) and a separate gate for latency-sensitive business requests, alongside HTTP connection manager caps. For true isolation, **separate the HTTP client/pool** for renewals vs. batch work or explicitly reserve capacity, rather than merely labeling "priority" while all callers fight over one saturated slot pool.

Before splitting clients, check which Spring Vault/session manager handles renewals and avoid creating two competing token managers. Never renew the same token/lease independently from multiple schedulers without understanding the lifecycle.

### 8.2. Preventing Startup Thundering Herds

If 30 Pods start at once and all of them:

1. Log in to Vault.
2. Read the same KV secrets.
3. Request a dynamic database credential.
4. Initialize a JDBC connection pool.

then Vault and PostgreSQL can absorb a massive burst within seconds. Techniques to consider:

- Rolling deployments with limits on simultaneously starting Pods.
- Small jitter on non-deadline steps, or controlled queuing.
- KV config caching aligned with update policy (never cache expired tokens/credentials).
- Never mint a new dynamic database credential on **every HTTP request**.
- Monitor issued roles/users/leases and connection counts on PostgreSQL.
- Avoid simultaneous retry bursts right as Vault recovers.

**Vault authentication token and lease TTLs are independent of HTTP keep-alive.** An open connection does not keep a token or lease valid; conversely, renewing a token does not guarantee an HTTP connection is healthy.

## 9. Timeout and Retry Budgets Under Load

A single request passes through multiple stages: waiting on semaphore, waiting on HTTP connection, TCP/TLS connect, sending request, awaiting Vault response, JSON decoding, and app processing. If every stage has a large independent timeout with no overall deadline, user latency can exceed SLAs many times over.

Illustrative budget for a direct call:

| Stage | Starting Threshold to Test | Notes |
| --- | --- | --- |
| Semaphore wait | 200 ms | Return backpressure on expiry |
| Connection pool wait | 300 ms | Pool saturation is a signal to measure |
| TCP/TLS connect | 1–2 s | Only paid when opening a new connection |
| Response wait | 3 s | Depends on endpoint and SLA |
| Total call | Per business deadline, including retries | Not an unbounded sum of maximums |

These thresholds are **not** universally reasonable defaults. Transit encrypt, PKI issue, dynamic database credentials, and KV reads all have different latency profiles. Measure p95/p99 separately and set deadlines per service requirements.

### 9.1. Retries Also Consume Connections

Every retry is **a brand-new request** consuming a permit, a connection, and Vault capacity. When Vault is overloaded, unbounded retries trigger a **retry storm**, compounding the outage.

General rules:

- Retry only clear **transient errors**, such as 429/5xx or timeouts allowed by API policy.
- Use **exponential backoff + jitter**, finite attempt counts, and retry budgets.
- Respect `Retry-After` when a backend/proxy returns a valid header.
- Never retry policy 403s, bad-path 404s, invalid-input 400s, or KV CAS mismatches by resending the identical payload.
- For operations with side effects like `database/creds` or `pki/issue`, a timeout can happen **after Vault already created the credential/certificate**; reconcile and limit duplicate issuance before retrying.
- Never raise concurrency to "compensate" for a slow Vault. As latency grows, in-flight requests grow too—you need more backpressure, not less.

### 9.2. Circuit Breakers Do Not Replace Bulkheads

A circuit breaker trips temporarily after repeated failures; a bulkhead caps **concurrent** requests and bounds queues. They solve different problems. If using a circuit breaker, consider letting critical login/renewal paths proceed under separate rules rather than tripping all Vault APIs indiscriminately.

## 10. Metrics to Collect When Choosing Connection Counts

Metrics must cover both the **Vault client** and the **Vault server**. Never conclude Vault is slow from a single Spring Boot API timing chart alone.

| Group | Metrics | What Issue They Pinpoint |
| --- | --- | --- |
| HTTP connection pool | **leased/active, available/idle, pending**, max total/per-route | Pool exhaustion, requests queued waiting for connections |
| Application bulkhead | Active permits, waiting callers, full rejections | Concurrency cap too tight or traffic spike |
| HTTP calls | RPS, p50/p95/p99 latency, timeouts, 429/5xx | Actual capacity and latency |
| Operation mix | KV/Transit/PKI/database/auth/lease renew | Which request type drives bursts |
| Vault tokens/leases | Auth failures, renew successes/failures, remaining TTL | Risk of missing renewal deadlines |
| Vault server | CPU, memory, request latency, storage/backend health | Is Vault or storage the bottleneck? |
| Fleet | Pod count, potential connections, per-Pod RPS | How autoscaling amplifies total load |

Depending on the HTTP client, the pool can expose stats via `PoolingHttpClientConnectionManager.getTotalStats()` and per-route stats. Conceptual example:

~~~java
// Sketch when you retain a reference to HttpClient 5's connection manager.
var stats = connectionManager.getTotalStats();

int leased = stats.getLeased();
int available = stats.getAvailable();
int pending = stats.getPending();
int max = stats.getMax();

// Publish as application gauges; never log secrets.
~~~

In production config, expose the manager as an observable bean/object rather than a local variable inside a factory if you want to bind gauges. **Metric names depend on your instrumentation code and client version**—there is no universal default pool metric set across all Spring Vault setups.

### 10.1. Suggested Application Metrics

~~~text
app_vault_http_requests_total{operation="kv_read",result="success"}
app_vault_http_duration_seconds{operation="transit_encrypt"}
app_vault_bulkhead_active{operation_class="interactive"}
app_vault_bulkhead_rejected_total{operation_class="batch"}
app_vault_pool_leased_connections
app_vault_pool_pending_requests
app_vault_token_renew_failures_total
app_vault_lease_renew_failures_total
~~~

These names are **instrumentation suggestions**, not guaranteed built-in Vault metrics. Never put paths containing customer names, `Vault token`, AppRole SecretID, request bodies, private keys, plaintext, or ciphertext into metric labels.

### 10.2. Safe Tracing and Logging

When HTTP tracing/observability is enabled, a Vault request can carry secrets in responses (KV, database credentials), requests (Base64 Transit plaintext, tokens, PKI private keys depending on flow), or headers (`X-Vault-Token`). **Never store raw HTTP payloads or auth headers** in centralized traces/logs.

Record normalized fields such as:

- `operation_class`: `kv_read`, `transit_encrypt`, `pki_issue`, `token_renew`.
- HTTP status groups `2xx`/`4xx`/`5xx` and exception category.
- Permit wait time, connection wait time, and response time.
- Request count/error rate, Pod count, and secret-free internal correlation IDs.

HashiCorp Vault audit logs can assist investigations, but govern read permissions, retention, and hash/redaction policies; never assume all audit data is safe for broad export.

## 11. Identifying Which Limit Is the Bottleneck

Practical diagnostic patterns:

| Symptom | Primary Hypothesis | Action to Verify |
| --- | --- | --- |
| Pool `pending` climbs while Vault server latency is low | Per-route pool is too small for concurrency | Raise pool slightly or lower gate, re-measure |
| Bulkhead rejects frequently while pool stays idle | Gate/admission queue is too tight, or load exceeds target | Tune gate per SLA or split interactive/batch |
| Vault p99 latency and 5xx rise with concurrency | Vault/backend hit saturation | Lower concurrency; optimize engine/storage or scale appropriately |
| Token/lease renewals time out while batch runs | Starvation or improper slot sharing | Reserve capacity for renewals, throttle batch concurrency |
| New connections incur frequent TLS handshakes | Low keep-alive, aggressive idle eviction, or proxy resets | Check reuse, idle timeouts, health checks, and TLS |
| Rising 403s after running for a while | Token expired, policy/session manager error | Inspect re-login/renewal; do not grow the connection pool |
| 429s rise as Pods scale out | Fleet exceeds server-side limits | Reduce concurrency/rate and stagger rollouts |
| JDBC pool pending high while Vault calls look normal | Database pool/queries are the bottleneck | Tune Hikari/SQL; leave Vault HTTP pool alone |

**Do not confuse the Vault connection pool with HikariCP.** When fetching dynamic database credentials, Spring Vault makes one HTTP call for credentials, while each app opens multiple JDBC connections to the database. Raising Hikari's `maximumPoolSize` does not directly raise HTTP connections to Vault, though it can overload the database backend.

## 12. Load Testing and Fault Injection

To size connection counts, measure in an isolated or production-like test environment. Never send heavy synthetic load to production Vault without an explicit plan and operational approval.

### 12.1. Designing Meaningful Tests

1. **Baseline:** single Pod, low concurrency; measure throughput and p50/p95/p99 per operation.
2. **Step load:** ramp in steps, e.g., 5 -> 10 -> 20 -> 30 concurrent calls, keeping payload and operation mix constant.
3. **Pool sweep:** hold the gate constant, vary per-route pool limits, and observe pending/leased connections.
4. **Replica scaling:** scale Pod count and compute total connections; watch 429/5xx, Vault server latency, and backends.
5. **Mixed workload:** KV reads + Transit encrypts alongside token/lease renewals, not just one trivial fast endpoint.
6. **Burst test:** simulate simultaneous multi-Pod startup and a rewrap batch job during peak traffic.
7. **Fault injection:** inject Vault latency, proxy idle connection closes, 503/429 errors, and disconnects before/after response.
8. **Recovery:** restore Vault and watch retry storms, queue draining, token re-logins, and lease renewals.

The goal is finding the **knee/breaking point**: where raising concurrency stops increasing throughput meaningfully while p99/timeouts/rejections surge. Choose an operating point **below the knee** with headroom rather than maximizing connection counts.

### 12.2. Unit Testing the Concurrency Limit

A unit test can launch 50 tasks against a 20-permit gate, use an `AtomicInteger` to track tasks currently inside the critical section, and assert the peak never exceeds 20.

~~~java
// JUnit pseudocode: executor and latches must be set up by the test.
AtomicInteger active = new AtomicInteger();
AtomicInteger peak = new AtomicInteger();

Runnable task = () -> gate.execute(() -> {
    int now = active.incrementAndGet();
    peak.accumulateAndGet(now, Math::max);
    try {
        simulateVaultLatency();
        return null;
    } finally {
        active.decrementAndGet();
    }
});

// Run tasks concurrently and wait for all Futures to finish.
// Some tasks may be rejected if permit wait times out.
assertThat(peak.get()).isLessThanOrEqualTo(20);
~~~

This test verifies only the **JVM-local limit**; it does not test HTTP client pooling, Vault latency, or fairness across Pods. Integration tests should use a test Vault instance, realistic workload authentication, and short-TTL tokens/leases to observe renewals and real network faults.

### 12.3. Testing Without Leaking Secrets

Load tests can emit thousands of requests/traces, raising accidental leak risk. Use only dummy secrets/test credentials, disable request/response body logging, never dump Vault tokens, and never put PII references into metrics. Clean up test leases, tokens, and certificates per lifecycle.

## 13. Step-by-Step Initial Sizing Process

Follow in order:

1. **Inventory request types:** how many KV, Transit, PKI, database credentials, and auth/renewal calls per second at average and peak.
2. **Measure latency:** mean, p95/p99, and timeouts per operation from realistic load tests.
3. **Calculate reference concurrency** via `L = λ × Wmean`, then add headroom for bursts and p95.
4. **Set HTTP pool limits** per route and total, factoring in endpoint/proxy counts and replica counts.
5. **Size the bulkhead at or below pool capacity**, reserving capacity for deadline-critical calls.
6. **Set per-stage timeouts** and end-to-end deadlines; never allow unbounded queues.
7. **Add separate RPS limits** if the cluster enforces server-side rate limits or multi-Pod bursts aggregate heavily.
8. **Measure metrics:** leased/pending connections, gate waits/rejections, error rates, p95/p99, and token/lease renewal outcomes.
9. **Stress/fault test**, documenting acceptable thresholds and rollback procedures.
10. **Re-evaluate whenever changing** Pod counts, Vault versions, HTTP clients, secrets engines, key policies, or workload mixes.

### 13.1. Example Sizing Decision

Suppose testing shows each Pod hits a peak of **60 Vault RPS** at **250 ms** p95. Start testing with:

~~~yaml
# Application operational config (illustrative, NOT
# built-in Spring Vault properties without custom binding code).
app:
  vault:
    http:
      max-connections-total: 32
      max-connections-per-route: 24
      pool-wait-timeout-ms: 300
      response-timeout-ms: 3000
    bulkhead:
      max-concurrent-calls: 20
      max-wait-ms: 200
~~~

This is **illustrative configuration for the custom beans** above, not built-in `spring.cloud.vault.*` keys. With 6 Pods, potential per-route connections equal 144. Load-test results may call for lowering to 12, raising to 32, or splitting pools depending on the backend—never apply numbers mechanically.

In your test report, record at least: Pod count, peak RPS, endpoint mix, concurrency gate, max per-route/total, leased/pending connections, p95/p99, error rate, retry rate, token/lease renewal success, and behavior when a Vault/LB node fails.

## 14. Hands-On Exercise

**Scenario:** the `orders-api` service runs 6 replicas, using Spring Vault to read KV, encrypt with Transit, and fetch database credentials at startup. The goal is handling steady traffic without letting a batch job break token/lease renewals.

1. Deploy a test Vault and Spring Boot client over TLS, using workload authentication and least-privilege policies.
2. Wire Apache HttpClient 5 pooling into the **actual Vault client**, not an unrelated `RestTemplate`.
3. Start with `maxTotal=32`, `perRoute=24`, and a business bulkhead of `20`, then observe leased/idle/pending connections.
4. Generate mixed KV read / Transit encrypt load from low to peak; measure latency and per-Pod RPS.
5. Add a batch rewrap job; check if renewals slow down, and throttle or isolate batch concurrency.
6. Simulate 429, 503, 403, and timeouts; verify bounded retries and no blind retries on dynamic secret issuance.
7. Scale Pod counts to observe total connections; record results when the Vault server becomes the bottleneck.
8. Verify logs/traces contain no tokens, plaintext, AppRole SecretIDs, database passwords, or private keys.
9. Tune parameters from data and explain why the final configuration outperforms the initial one.

**Self-check questions:**

1. Are HTTP connection counts to Vault the same as HikariCP JDBC connection counts?
2. Why does `maxConnTotal=100` not guarantee 100 Vault requests execute concurrently?
3. Does Little's Law use mean latency or p95, and what caveat applies when using p95 for capacity estimation?
4. If 20 Pods each have `perRoute=24`, how many potential connections can target that route?
5. How do a semaphore and a rate limiter differ?
6. If the HTTP pool is full while tokens/leases need renewal, what design prevents starvation?
7. When Vault returns 403, why are enlarging the connection pool and retrying repeatedly the wrong fixes?
8. On a timeout calling `pki/issue` or `database/creds`, what is the risk of retrying immediately?
9. What signals indicate the bottleneck is in Java's pool rather than the Vault server?
10. What data must never be attached to metric labels or HTTP traces?

## 15. Conclusion

**Choosing connection counts and concurrency limits** is a capacity and reliability decision, not just tweaking a single HTTP client property. With **Spring Vault**, combine **connection pooling**, **bulkheads/semaphores**, **rate limiting when needed**, **budgeted timeouts/retries**, and **two-sided observability**. Base initial sizing on throughput, latency, and replica count, then validate under mixed workloads plus slow/failing Vault scenarios.

**Logins, token/lease renewals, KV, Transit, PKI, and database credentials** carry different side effects, deadlines, and risks. A sound configuration ensures batch jobs never starve auth/renewal resources, prevents retry storms, keeps secrets out of logs, and stays explainable through metrics. That is the foundation for running Java applications connected to HashiCorp Vault efficiently and safely at scale.

**References:** [HashiCorp Vault documentation](https://developer.hashicorp.com/vault/docs), [Spring Vault reference](https://docs.spring.io/spring-vault/reference/), [Apache HttpClient 5 documentation](https://hc.apache.org/httpcomponents-client-5.4.x/), and [Micrometer documentation](https://docs.micrometer.io/micrometer/reference/). Always verify APIs, versions, and real configurations before applying to production.
