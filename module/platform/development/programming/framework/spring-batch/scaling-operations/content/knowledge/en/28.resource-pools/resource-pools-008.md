# Connection Limits to External Systems When Scaling Spring Batch

A Spring Batch job initially runs with four threads and calls a partner API smoothly. After scaling up to 32 threads, the job begins hitting `connection acquisition timeout`, HTTP `429`, `503`, database `too many connections` errors, and prolonged retries. Application CPU still has spare capacity, yet **committed item** throughput drops. The root cause is usually not CPU count: **external system resources are finite**, and batch concurrency is exceeding the connection, request, or transaction budget that external system can serve.

**Connection limits to external systems** involve designing openable connections, allowed concurrent calls, wait queues, and maximum traffic per endpoint/tenant across **all worker JVMs**. In Spring Batch, this arises whenever `ItemReader`, `ItemProcessor`, or `ItemWriter` invokes REST/gRPC, JDBC, SFTP, message brokers, or storage services.

This lesson belongs to the **Resource pool** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module, within the context of scaling multi-threaded steps, parallel steps, partitioning, and distributed topologies. The focus is establishing a measurable resource budget to speed up batch processing while preserving **thread safety, retry/restart capability, idempotency, and SLA compliance**. Configurations below illustrate Java 17, Spring Batch 5.x, and Spring Framework 6.x; confirm dependency versions and real infrastructure traits before applying them.

## 1. Four Limits to Distinguish From the Start

Never lump every barrier under "connection limit." There are at least four distinct concepts:

| Limit | Unit | Example | What It Does *Not* Guarantee |
| --- | --- | --- | --- |
| **Connection count** | Managed or openable TCP/JDBC/HTTP connections | Max 16 HTTP/1.1 connections to a host | Does not inherently cap requests/second |
| **In-flight concurrency** | Concurrently executing calls | Max 12 unfinished API requests | Does not inherently throttle rate when requests are very fast |
| **Rate limit** | Calls or work units per second/minute | 200 requests/second for an API key | Does not cap long-held connections if requests are slow |
| **Queue/backlog** | Tasks waiting for a resource | Max 100 items waiting on a bulkhead | Creates zero upstream capacity; only absorbs bounded bursts |

With a **synchronous** HTTP/1.1 client, each connection typically serves at most one active request at a time; pool size closely approximates the client's in-flight ceiling. With HTTP/2 multiplexing, **one connection can carry multiple concurrent requests**, so connection limits and request limits must be controlled separately. gRPC likewise has stream multiplexing and flow control, so TCP connection count cannot serve as the entire budget.

**Practical formula:** Clearly separate:

- `C_conn` — maximum openable connections.
- `C_inflight` — concurrently executing operations.
- `Q_rate` — quota in requests/second or units/second.
- `Q_wait` — bounded number of waiting tasks.
- `T_deadline` — maximum time one attempt/operation is allowed to occupy.

A stable system configures **all relevant limits together**, rather than merely raising `maximumPoolSize`.

## 2. Why More Threads Do Not Automatically Mean Higher Throughput

Suppose 20 worker threads each wait 300 ms per item for an API call. If one thread executes only one call at a time, ideal throughput is latency-bound:

\[
R_{\mathrm{ideal}}\approx\frac{C_{\mathrm{inflight}}}{L}
\]

Where `L` is average latency in seconds, excluding processing, queuing, and rollbacks.

With `C_inflight = 20` and `L = 0.3` seconds:

\[
R_{\mathrm{ideal}}\approx\frac{20}{0.3}\approx66.7\text{ requests/second}
\]

If the API allows only 50 requests/second, increasing from 20 to 60 threads can trigger more throttling, more retries, and even lower useful throughput. If the API sustains at most 8 concurrent requests, a 20-connection pool will not help either.

A simple ceiling for synchronous systems is:

\[
R_{\mathrm{useful}}\lesssim
\min\left(
\frac{C_{\mathrm{inflight}}}{L},
Q_{\mathrm{rate}},
R_{\mathrm{upstream\ capacity}}
\right)
\]

This formula is only a **capacity estimate**, not an SLA guarantee; P95/P99 latency, transactions, batch windows, and retries can push real results lower.

## 3. Resource Map from One Chunk to External Systems

```mermaid
flowchart LR
    A["JobLauncher / JobRepository"] --> B["Step + TaskExecutor"]
    B --> C["ItemReader / Processor / Writer"]
    C --> D["Application bulkhead / rate limiter"]
    D --> E["HTTP/JDBC/SFTP client pool"]
    E --> F["External API / DB / SFTP"]
    C --> G["Broker producer / consumer"]
    G --> H["Broker connection / channel / partitions"]
    B --> I["Transaction + checkpoint"]
    I --> A
```

Where queues can form:

1. Tasks waiting in `TaskExecutor` when the worker pool is busy.
2. Tasks holding a worker thread while waiting on a semaphore/bulkhead.
3. Clients waiting for an HTTP or JDBC connection.
4. Requests reaching the external system and waiting on upstream thread pools/connections/locks.
5. Responses returned while the worker waits to write to the DB or checkpoint.
6. Retries generating extra attempts right after upstream failures.

**Never place unbounded queues across multiple layers.** If the Executor queue, semaphore waiters, HTTP pending-acquire queue, and broker all allow unbounded backlogs, the system can exhaust heap or miss its batch window before seeing timeouts.

## 4. Categorizing by External System

| System | Resources to Bound | Common Errors |
| --- | --- | --- |
| REST HTTP/1.1 | Total/per-route connections, pending acquire, in-flight, requests/s | Pool exhausted, 429/503, connection reset |
| HTTP/2 / gRPC | Connections, streams/in-flight RPCs, deadlines, per-service quotas | Concurrent stream limit, flow control, deadline exceeded |
| RDBMS via JDBC | Connections, active transactions, lock waits, query concurrency | Pool checkout timeout, too many clients, deadlocks |
| SFTP/SSH | Sessions, channels, file handles, remote server max sessions | Session/channel closed, too many sessions |
| Kafka | Producer lifecycle, in-flight sends, buffer memory, partitions; consumer threads | Buffer exhaustion, timeouts, lag; consumer not thread-safe |
| RabbitMQ/JMS | Connections, channels/sessions, consumer concurrency, prefetch, acknowledgments | Channel closed, unacked backlog, redelivery |
| Object storage / cloud API | HTTP connections/in-flight, quotas, multipart concurrency | Throttling, socket/port exhaustion, retries |
| Multi-tenant SaaS | Quotas per API key/tenant, requests/s, tenant-wide concurrency | 429, quota exceeded, throttled account |

One physical connection does not equal one "work slot" in every client. For instance, `KafkaProducer` normally supports multi-threaded calls and manages I/O/buffering internally, whereas `KafkaConsumer` is not thread-safe for arbitrary sharing; `JMS Session` should likewise never be shared uncontrolled across threads. Follow each driver/broker's contract.

## 5. Connection Budgets Must Be Calculated Cluster-Wide

Suppose an API permits at most **120 HTTP/1.1 connections** from your system. There are 6 pods, each configuring its HTTP client with `maxConnPerRoute=20`:

\[
C_{\mathrm{total,configured}}\le6\times20=120
\]

If HPA scales to 10 pods while keeping that config, the total ceiling becomes **200**, exceeding the budget—excluding canary pods during rolling deployments, separate schedulers, or other jobs calling the same API.

| Application Group | JVMs | Per-Route Max/JVM | Theoretical Ceiling |
| --- | ---: | ---: | ---: |
| Batch manager calling API | 2 | 10 | 20 |
| Partition workers | 8 | 12 | 96 |
| Canary/rolling pods | 2 | 12 | 24 |
| **Total** | **12** | | **140** |

If upstream allows 120 connections, this configuration can already breach the ceiling. **The ceiling is not always-open connections**: pools create connections on demand and evict idle ones. Still, budget for peak load rather than average snapshots.

Formula to verify:

\[
C_{\mathrm{configured,cluster}}=
\sum_{i=1}^{n}\left(
\mathrm{replicas}_{i}\times
C_{\mathrm{perInstance},i}
\right)
\]

For a **global API-key concurrency limit** rather than per-client limits, per-pod semaphores/pools **cannot enforce a cluster-wide hard cap** if autoscaling changes replica counts. In that case, use a distributed rate limiter/bulkhead, a service gateway with shared quotas, or operational limits on replicas and concurrency.

## 6. Connection Count, Thread Count, and Partitions Need Not Be Equal

A local partitioning example:

- `gridSize=40`; the partitioner creates 40 partitions.
- `ThreadPoolTaskExecutor` runs up to 8 partitions concurrently.
- Each partition processes chunks sequentially and makes one synchronous API call.
- The HTTP pool allows at most 6 connections to this endpoint.

Maximum possible concurrent requests will be constrained by **6 HTTP connections** (assuming one active request per connection), not 40 partitions or 8 threads. Two threads may **wait to acquire** while still holding executor slots.

In remote partitioning, `gridSize` defines work slices; total worker concurrency depends on worker instances and each worker's executor. An HTTP pool of 6/worker across 20 workers creates a 120 concurrent request ceiling, not 6 across the entire job.

In remote chunking, the manager reads and dispatches `ChunkRequest`s while workers process chunks. Concurrency depends on **in-flight chunks, worker consumers, and HTTP pools** together; you cannot simply tune `gridSize` like local partitioning to enforce a cluster-wide limit.

## 7. Use an HTTP Connection Pool Instead of Creating a Client Per Item

Anti-pattern:

```java
// ANTI-PATTERN: repeatedly creating HTTP client/network resources per item.
@Override
public Output process(Input item) {
    RestClient client = RestClient.create(
            "https://partner.example.invalid");
    return callPartner(client, item);
}
```

This should never be the HTTP pool strategy for large workloads. Depending on default request factories/clients, you may get neither intentional pooling/connection caps nor clean observability over resources, timeouts, or reuse.

**Better design:** Create **one pool-configured client** in the Spring context and inject it into processors/writers; configure total/per-route limits, connection-request timeout, connect timeout, and response timeout. A thread-safe client can serve multiple worker threads per its implementation contract.

**One client for the whole application is not mandatory:** You may need **separate pools per critical upstream** so one slow service does not starve connections for another. However, too many separate pools inflate sockets, FDs, and TLS sessions; measure before splitting.

## 8. Spring Framework 6.x + Apache HttpClient 5 Example: Bounded HTTP/1.1 Pool

The example below illustrates a synchronous `RestClient` backed by Apache HttpClient 5. It requires an `httpclient5` dependency compatible with Spring Framework 6.x. This is an *outbound client*, separate from JDBC `JobRepository`.

```java
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.util.TimeValue;
import org.apache.hc.core5.util.Timeout;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

@Configuration
public class PartnerHttpPoolConfiguration {

    // HttpClient owns and closes the manager; do not close the manager twice.
    @Bean(name = "partnerConnectionManager", destroyMethod = "")
    public PoolingHttpClientConnectionManager partnerConnectionManager() {
        ConnectionConfig connectionConfig = ConnectionConfig.custom()
                .setConnectTimeout(Timeout.ofSeconds(2))
                .build();

        return PoolingHttpClientConnectionManagerBuilder.create()
                .setMaxConnTotal(32)
                .setMaxConnPerRoute(16)
                .setDefaultConnectionConfig(connectionConfig)
                .build();
    }

    @Bean(name = "partnerHttpClient", destroyMethod = "close")
    public CloseableHttpClient partnerHttpClient(
            @Qualifier("partnerConnectionManager")
            PoolingHttpClientConnectionManager manager) {

        RequestConfig requestConfig = RequestConfig.custom()
                .setConnectionRequestTimeout(Timeout.ofMilliseconds(500))
                .setResponseTimeout(Timeout.ofSeconds(3))
                .build();

        return HttpClients.custom()
                .setConnectionManager(manager)
                // HttpClient closes the manager when the client bean is destroyed.
                .setDefaultRequestConfig(requestConfig)
                .disableAutomaticRetries()
                .evictExpiredConnections()
                .evictIdleConnections(TimeValue.ofSeconds(30))
                .build();
    }

    @Bean
    public RestClient partnerRestClient(
            @Qualifier("partnerHttpClient")
            CloseableHttpClient client) {

        return RestClient.builder()
                .baseUrl("https://partner.example.invalid")
                .requestFactory(
                    new HttpComponentsClientHttpRequestFactory(client))
                .build();
    }
}
```

**Limits actually enforced:**

- `setMaxConnTotal(32)`: max 32 connections in the manager across **all routes** it manages.
- `setMaxConnPerRoute(16)`: max 16 connections for **one route** (path to an endpoint per HttpClient semantics, potentially involving proxies/target hosts).
- `setConnectionRequestTimeout(500 ms)`: wait limit to borrow a connection from the manager; fails on expiry instead of waiting forever.
- `setConnectTimeout(2s)`: connection-establishment timeout per transport implementation.
- `setResponseTimeout(3s)`: response/read inactivity limit per client mechanics; **not an absolute total end-to-end deadline** for every request.
- `disableAutomaticRetries()`: avoids hidden lower-layer HTTP retries when Spring Batch also retries.
- `evictIdleConnections(...)`/`evictExpiredConnections()` help purge connections that should not stay open forever; monitor churn/TLS overhead when lowering idle TTL.

**Operational note:** The manager is exposed as its own bean for metrics inspection, yet **HttpClient owns and closes the manager** when the client bean is destroyed; `destroyMethod = ""` on the manager prevents Spring from inferring an independent second close. Do not enable `setConnectionManagerShared(true)` in this pattern: with a shared connection manager, `HttpClientBuilder`'s automatic `evictExpiredConnections()` and `evictIdleConnections(...)` helpers may not apply. If a system genuinely needs a manager shared across multiple HttpClients, design explicit eviction tasks and manager lifecycles per your exact library version.

Examples intentionally use `.invalid` domains; substitute real URLs, DNS, TLS, and egress policies in deployment environments.

## 9. Adding an In-Flight Bulkhead: Connection Pooling Alone Is Not Enough

Even with an HTTP pool capped at 16, tasks can tie up worker threads waiting on connections. For sensitive upstreams, place a **bulkhead semaphore** ahead of HTTP so only a reasonable number of operations enter the client.

Example allowing at most 12 concurrent requests **per JVM**:

```java
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

import org.springframework.context.annotation.Bean;

@Bean
public Semaphore partnerBulkhead() {
    return new Semaphore(12, true);
}
```

Usage inside a gateway:

```java
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import org.springframework.web.client.RestClient;

record PartnerProfile(String tier) {}

class PartnerCapacityException extends RuntimeException {
    PartnerCapacityException(String message) {
        super(message);
    }
}

public final class PartnerGateway {
    private final RestClient client;
    private final Semaphore gate;

    public PartnerGateway(RestClient client, Semaphore gate) {
        this.client = client;
        this.gate = gate;
    }

    public PartnerProfile loadProfile(String customerId) {
        boolean acquired;
        try {
            acquired = gate.tryAcquire(300, TimeUnit.MILLISECONDS);
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new PartnerCapacityException("Worker interrupted");
        }

        if (!acquired) {
            throw new PartnerCapacityException(
                "Partner in-flight budget exhausted");
        }

        try {
            PartnerProfile profile = client.get()
                    .uri("/v1/customers/{id}/profile", customerId)
                    .retrieve()
                    .body(PartnerProfile.class);

            if (profile == null) {
                throw new IllegalStateException("Empty partner response");
            }
            return profile;
        } finally {
            gate.release();
        }
    }
}
```

**Properties of this example:**

- The semaphore is injected as a **singleton in the Spring context**, never instantiated per item.
- All code paths calling the same upstream must go through this gateway for the cap to hold; bypassing the gateway still creates requests.
- The permit is held from before the request until the body is read; `finally` guarantees release even on exceptions.
- `tryAcquire(300 ms)` prevents blocking threads indefinitely. When no permit is free, the application needs a sensible fail-fast/backoff/delay/requeue policy rather than immediately retrying 100 times.
- Placing the semaphore in front of the HTTP pool limits tasks contending for connections.
- A **12/JVM limit is not 12/cluster**. With 10 worker JVMs, active calls can reach 120.
- The semaphore limits concurrency on this code path only; **it does not cap requests/s** if individual requests complete very fast.

**Transaction note:** If the processor runs *inside the chunk transaction*, waiting on the semaphore and HTTP response can stretch the transaction and hold checked-out DB resources. For slow APIs, consider separating enrichment and writing via staging or appropriate transaction boundaries; never blindly hold DB locks while waiting on external systems.

## 10. Cluster-Wide Rate Limits Differ from Per-JVM Bulkheads

Suppose a partner API limits an **API key to 500 requests/s**, while 10 worker JVMs allow 12 in-flight calls each. If service time is 50 ms, in an ideal model:

\[
R\approx\frac{10\times12}{0.05}
=2,400\text{ requests/s}
\]

Thus **a bulkhead does not protect a 500 rps quota**. You need a token bucket/leaky bucket or distributed rate limiter governing **all workers sharing that API key**.

Decision table:

| Upstream Constraint | Primary Solution |
| --- | --- |
| Max 100 TCP connections | Per-route/pool limits + cluster budget |
| Max 20 concurrent operations | Bulkhead/in-flight gate; distributed if quota is cluster-wide |
| Max 500 requests/s account-wide | Distributed rate limiter / token bucket |
| Burst 1,000 with average 200 rps | Rate limiter with burst capacity per contract |
| One tenant exhausts another's quota | Per-tenant rate limit/bulkhead plus global cap |
| Sustained upstream outage | Circuit breaker, fail-fast, backoff retries |
| Large backlog exceeds batch window | Backpressure, bounded queues, and deadlines |

Distributed solutions can live in an API gateway, a dedicated rate-limit service, or a shared-state store using atomic operations. Account for **lease timeouts, node crashes, clocks, availability, and fail-open/fail-closed modes**; a non-atomic Redis counter is not a safe rate limiter.

Do not deploy a distributed rate limiter unless genuinely needed: if total concurrency is coordinated by a single manager and quotas are simple, manager-level throttling may suffice. For independent remote workers, autoscaling, and multiple jobs sharing a key, cluster-level guardrails are needed.

## 11. Bounded TaskExecutor: Limiting Both Running and Waiting Work

Configuring a bounded HTTP pool while letting the task executor spawn thousands of threads or keep an unbounded queue merely shifts the bottleneck elsewhere.

Example bounded executor for partition workers:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.core.task.TaskExecutor;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Bean(name = "partitionExecutor")
public TaskExecutor partitionExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(6);
    executor.setMaxPoolSize(12);
    executor.setQueueCapacity(24);
    executor.setThreadNamePrefix("partner-partition-");
    executor.initialize();
    return executor;
}
```

Key behaviors:

- Up to **12 threads** execute once the executor scales to max.
- Queue holds **24 waiting tasks**; queuing before expanding past core follows `ThreadPoolExecutor` semantics.
- Once queue and active threads are full, tasks **reject** per the executor's policy. Handle failures/backpressure cleanly—never drop a partition and report success.
- If each active worker runs one synchronous HTTP call, 12 threads match a semaphore of 12, though that does not prove downstream accepts 12 in-flight calls.
- A **fixed** pool with a small queue can be more predictable than an elastic pool for strict batch deadlines; benchmark both.

With Spring Batch local partitioning, wire the executor via `.taskExecutor(partitionExecutor)` on the partition manager step. `gridSize` hints how many partitions to create, **not** the executor's active thread cap. For multi-threaded chunk steps, also verify concurrency limits and reader/writer thread safety.

## 12. Timeouts Must Be Separated Per Stage

An HTTP call can stall at multiple stages:

```mermaid
sequenceDiagram
    autonumber
    participant W as Batch worker
    participant B as Bulkhead
    participant P as HTTP client pool
    participant S as Remote service
    W->>B: Acquire permit
    B-->>W: Granted / timeout
    W->>P: Lease connection
    P-->>W: Connection / acquire timeout
    W->>S: Connect + send request
    S-->>W: First response bytes
    S-->>W: Read body / stream
    W->>B: Release permit
```

| Timeout | Protects Against | Does Not Replace |
| --- | --- | --- |
| Semaphore acquire timeout | Waiting too long for an in-flight permit | HTTP connection wait |
| Pool connection-request timeout | Waiting to borrow an HTTP/JDBC connection | TCP connect timeout |
| TCP connect timeout | Failing to establish a connection within time limit | Response/read timeout |
| Response/read timeout | Response/reading stalling past client deadline | Absolute total request deadline |
| Total operation deadline | Overall budget for one attempt or item | Handling ambiguous side effects post-timeout |
| Chunk/job deadline | Overall step/job batch window | Idempotency/restart policy |

If connection lease timeout is 500 ms, connect timeout is 2 seconds, and response timeout is 3 seconds, **do not naively sum them as "5.5 seconds max per request"** because clients, DNS, TLS, redirects, streaming, and response handling carry distinct semantics. Implement an explicit total deadline/cancellation when the business requires a strict end-to-end cap.

A timed-out call **does not prove upstream never processed the request**. For side-effecting POSTs, use operation IDs/idempotency/reconciliation before replaying.

## 13. Connection Reuse, Idle TTL, maxLifetime, and TLS

A pool does not just cap connections; it **reuses** them to amortize TCP handshakes, TLS, and authentication overhead.

Factors to balance:

- **Idle timeout/eviction:** purges long-unused connections; setting too low raises reconnect/TLS churn.
- **Maximum lifetime:** avoids holding overly aged connections that LBs/proxies/DBs silently drop; never leave dead connections sitting in the pool.
- **Keepalive:** protocol/client-dependent mechanism to detect broken connections; does not replace request timeouts.
- **DNS/caching/load balancing:** pools can retain connections to stale backends after DNS/failover shifts; set proper TTLs and policies.
- **File descriptors and ephemeral ports:** constant connect/close churn spikes `TIME_WAIT` and consumes NAT/SNAT ports.
- **TLS handshakes and certificates:** new connections cost CPU/latency; never disable TLS verification to "speed up."

In JDBC HikariCP, `maxLifetime`, `idleTimeout`, `minimumIdle`, and `keepaliveTime` have specific semantics. In Apache HttpClient, lifetime/idle eviction belong to the connection manager/client. **Never copy TTL values verbatim across technologies** without knowing server/LB timeouts.

If logs show rising `connection reset by peer` after idle periods, check keepalive/idle eviction settings on proxies and clients before increasing `retryLimit`.

## 14. JDBC DataSources for External Systems: Separate from JobRepository

Many batch jobs read from a **partner database** and write to a **business database**, while `JobRepository` uses a metadata database. Clearly distinguish **three connection sources**:

```text
Batch JobRepository -> metadata DataSource / metadata pool
ItemReader          -> source DataSource   / source pool
ItemWriter          -> target DataSource   / target pool
```

If all share one DataSource/pool, chunk writers and metadata updates can contend for connections. If separated, sum connection ceilings per DB server and check transaction boundaries.

Example HikariCP setup for an **external source database**:

```java
import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;
import javax.sql.DataSource;

public DataSource buildSourceDataSource(
        String jdbcUrl, String user, String password) {

    HikariConfig config = new HikariConfig();
    config.setJdbcUrl(jdbcUrl);
    config.setUsername(user);
    config.setPassword(password);
    config.setPoolName("batch-external-source");
    config.setMaximumPoolSize(8);
    config.setConnectionTimeout(1_000);
    config.setValidationTimeout(500);
    config.setMaxLifetime(1_500_000);
    return new HikariDataSource(config);
}
```

This is an illustrative factory; in Spring, register the `DataSource` as a bean and **close the pool at shutdown**—never call the factory per item read. Obtain secrets and JDBC URLs from secure configuration management.

**Note:** With streaming/cursor JDBC sources, a reader can hold a connection across a long transaction or read phase. A pool of 8 does not guarantee eight parallel readers if the database enforces its own cursor/query/lock limits. Configuring `fetchSize`, transaction isolation, paged queries, and snapshot consistency often matters more than adding connections.

**Do not tune the metadata pool to "fix" source DB errors:** Watch the exact pool name and SQL on the right server. If the source DB reports `too many clients`, enlarging the application pool usually makes things worse.

## 15. Per-Service and Per-Tenant Limits: Preventing Noisy Neighbors

Suppose the same batch calls two upstreams:

- `Risk API`: 150 ms per item, quota 100 requests/s.
- `Profile API`: 20 ms per item, quota 500 requests/s.

If both share a single 40-connection HTTP pool and one upstream suffers an outage, slow calls can consume most of the pool, starving the healthy upstream. Options:

1. Dedicated pools/bulkheads for critical services, **or**
2. One shared pool with per-service semaphores and a global budget, **or**
3. A gateway managing quotas across multiple clients/pods.

You do not necessarily need a separate physical pool per tenant: thousands of tenants × dedicated pools would explode sockets and memory. Use **logical per-tenant concurrency/rate limiters** over a shared physical pool with a global cap.

| Limit Scope | Prevents |
| --- | --- |
| Application-wide | Total sockets/FDs/threads exceeding host capacity |
| Per upstream | A degraded API starving all resources |
| Per tenant/API key | One tenant exhausting another tenant's quota |
| Per operation type | Long reports blocking short transactions |
| Per job/partition | One huge batch starving high-priority jobs |
| Cluster-wide | HPA/remote workers multiplying concurrency past quota |

**Fairness warning:** Fair semaphores reduce starvation yet can lower throughput on certain workloads. If critical jobs need priority, implement verified priority queues/weighted admission rather than just flipping `fair=true`.

## 16. How Do Retries, 429s, and Backoff Affect Connections?

Retries can escalate brief glitches into a **retry storm**. Suppose 200 workers send requests concurrently and upstream returns `503`. If the client/step retries immediately three times, the service gets hit with hundreds of extra attempts while already overloaded.

Follow three retry rules:

1. **Classify errors:** `502/503/504`, connection resets, or `429` may be retryable per contract; `400/422` payload errors normally are not.
2. **Enforce finite budgets:** attempts, backoff, and total duration must fit inside the batch window.
3. **Respect downstream:** use exponential backoff + jitter; honor `Retry-After` if upstream provides it; count retries against quotas.

With independent per-attempt failure probability `p` and max `A` attempts:

\[
E[\mathrm{attempts}]=
\sum_{k=0}^{A-1}p^k
=\frac{1-p^A}{1-p}\quad(p\ne1)
\]

If `p=0.1` and `A=3`, then `E=1.11`: ~11% more requests on average. During an outage, however, failures correlate and attempts approach 3x per item with nearly zero successes.

**Critical point:** Never hold a semaphore permit or HTTP connection **while sleeping during backoff** once an attempt finishes and resources can be released safely. A poorly placed retry wrapper holding permits across sleeps collapses throughput. In Section 9's gateway, permits release when the method finishes each attempt; step-level retries re-acquire fresh permits. Verify this whenever adding `RetryTemplate`/Resilience4j/circuit breakers.

## 17. Spring Batch Fault-Tolerant Retries and Resource Pool Limits

Example step calling a Partner API from a processor:

```java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.ItemReader;
import org.springframework.batch.item.ItemWriter;
import org.springframework.context.annotation.Bean;
import org.springframework.retry.backoff.ExponentialBackOffPolicy;
import org.springframework.transaction.PlatformTransactionManager;

@Bean
public Step enrichPartnerStep(
        JobRepository repository,
        PlatformTransactionManager businessTransactionManager,
        ItemReader<InputItem> reader,
        ItemProcessor<InputItem, OutputItem> processor,
        ItemWriter<OutputItem> writer) {

    ExponentialBackOffPolicy backOff = new ExponentialBackOffPolicy();
    backOff.setInitialInterval(250);
    backOff.setMultiplier(2.0);
    backOff.setMaxInterval(2_000);

    return new StepBuilder("enrichPartnerStep", repository)
            .<InputItem, OutputItem>chunk(100, businessTransactionManager)
            .reader(reader)
            .processor(processor)
            .writer(writer)
            .faultTolerant()
            .retry(TemporaryPartnerException.class)
            .retryLimit(3)
            .backOffPolicy(backOff)
            .build();
}
```

`InputItem`, `OutputItem`, and `TemporaryPartnerException` are application-defined types; this snippet illustrates retry wiring only. `retryLimit(3)` normally allows up to **3 attempts including the first** per framework retry semantics. When a bulkhead rejects due to full slots, give it a distinct exception and policy—never blindly retry every `RuntimeException`.

With `chunk(100)`, one item waiting 3 seconds × 3 attempts can stretch chunk execution dramatically if many items fail. **Chunk size, thread concurrency, pool size, timeouts, and retries** must be benchmarked as a unified system rather than tuned independently.

For side-effecting POSTs, idempotency keys must stay deterministic by operation ID across retries and restarts. A Spring Batch local DB rollback **does not undo** remote service side effects.

## 18. Reader, Processor, and Writer Need Different Policies

Not every external call shares the same constraints:

| Location | Example | What to Protect |
| --- | --- | --- |
| `ItemReader` | Paginated API or JDBC cursor reads | Cursor/session lifetime, checkpoints, pagination consistency |
| `ItemProcessor` | REST/gRPC enrichment | Concurrent calls, timeouts, backoff, pure transforms or idempotency |
| `ItemWriter` | POSTing results, bulk inserts to external DB | Partial commits, duplicate retries, transaction boundaries |
| `StepExecutionListener` | Monitoring/notification calls | Never let listeners stall commits or job lifecycles too long |
| Remote chunking worker | Processing/writing chunk messages | In-flight chunks + broker redelivery + external pools |
| Remote partitioning worker | Step runs full read/process/write | Per-JVM pool + total HPA/partition concurrency |

**Reader:** If a paginated API has low quotas, adding partitions can cause workers to scan pages independently and breach quotas. Partition by key/snapshot ranges and keep page cursors restartable instead of retrying endlessly with shifting offsets.

**Processor:** Read-only profile APIs may be cached by business version, provided TTL/version semantics prevent uncontrolled drift across restarts.

**Writer:** Writing a 100-item chunk to a bulk endpoint that times out after persisting 70 items can cause chunk retries to duplicate those 70. Use per-item/operation ID idempotency, atomic batch APIs, or reconciliation.

## 19. Remote Partitioning: Connections Multiply by JVM Count

In remote partitioning, each worker runs its partition `StepExecution`, typically accessing a shared `JobRepository` while calling external sources/targets.

```mermaid
flowchart TD
    M["Manager: Partitioner + JobRepository"] --> Q["Partition request broker"]
    Q --> W1["Worker JVM 1"]
    Q --> W2["Worker JVM 2"]
    Q --> WN["Worker JVM N"]
    W1 --> P1["External pool 1 + bulkhead"]
    W2 --> P2["External pool 2 + bulkhead"]
    WN --> PN["External pool N + bulkhead"]
    P1 --> API["External partner system"]
    P2 --> API
    PN --> API
    W1 --> REPO["Shared metadata DB"]
    W2 --> REPO
    WN --> REPO
```

Key takeaways:

- Each JVM has its own pool. `maxConnPerRoute=12` across 20 JVMs ⇒ configured ceiling of **240** connections for one route.
- HPA/rolling deployments change JVM counts; budget for **peak replicas**, not averages.
- Workers may hold both metadata pools **and** external pools; sum capacities per server/route accurately.
- Non-overlapping source partitions can still hit the same upstream and share one quota.
- If upstream allows only 100 requests/s account-wide, coordinate throttling cluster-wide.
- When a worker dies/restarts, old connections may linger on servers/LBs briefly before cleanup; never assume slots free up instantaneously.

**Do not raise `gridSize` to cure pool exhaustion.** Slicing more partitions adds zero upstream capacity; it only adds waiting tasks and metadata executions for the manager to track.

## 20. Remote Chunking: Bound Both the Broker and External APIs

In remote chunking, the manager reads items and sends chunks to workers over middleware. Workers call APIs or write to DBs, then return `ChunkResponse`. Beyond HTTP pools, factor in:

- Broker consumer concurrency.
- Prefetch / unacknowledged message counts.
- In-flight `ChunkRequest`s allowed by the manager.
- Worker threads and pending outbound calls.
- Reply/correlation timeouts.
- Redelivery/DLQs when workers or message processing fail.

**Never scale broker consumers from 5 to 100 without checking HTTP/JDBC pools.** If each consumer pulls a chunk and blocks on external connections, the broker accumulates unacked messages while workers burn heap and threads.

Losing a reply after a worker commits can cause the chunk to reprocess depending on middleware/recovery. Properly sized HTTP pools **do not provide exactly-once semantics**; idempotent writers and correlation/duplicate detection remain mandatory.

When the manager reader is the bottleneck, raising worker HTTP connections does nothing for throughput. Measure **read rate, in-flight chunks, worker processing latency, broker message age, and committed output** together.

## 21. Backpressure: Establish Clear Rejection or Delay Points

A system with connection limits yet **no overload policy** develops hidden queues.

```text
Input queue (bounded)
  -> TaskExecutor (bounded)
     -> Bulkhead (bounded wait)
        -> HTTP pool (bounded acquire)
           -> Remote service (quota/rate)
```

At every layer, define:

1. Is waiting allowed? For how long or how many tasks at most?
2. When full, do we fail fast, block with a deadline, requeue, or stop the job?
3. Who owns retries? Step, client, broker, or scheduler?
4. What happens if a worker is killed after a side effect?
5. Does maximum backlog still fit inside the SLA/batch window?

**Never treat `TaskRejectedException` as a successful item skip.** If the executor refuses more partition/chunk tasks, handle the failure and recover per Spring Batch lifecycles. For mandatory items, controlled failure is far safer than silent drops.

During prolonged API outages, a better option than "raise connection limits and retry forever" is **halting new dispatches**, persisting durable progress, and resuming once upstream recovers. That curtails retry storms and protects `JobRepository`.

## 22. Thread Safety and Connection/Session Ownership

For parallel steps, know which objects may be shared:

| Component | Shareable Across Threads? | Warning |
| --- | --- | --- |
| Immutable `RestClient` config + pooled Apache HttpClient | Typically yes, per implementation contract | Never retain shared mutable response streams/sessions |
| Singleton `Semaphore` | Yes | Per-JVM; every path must use the same gate |
| `HikariDataSource` | Yes, thread-safe pool | Never share raw JDBC `Connection`s arbitrarily across threads |
| JDBC `Connection`/`ResultSet` | Should not be shared | Clear per-transaction/thread ownership required |
| Stateful cursor `ItemReader` | Not by default | Use `@StepScope`/per-partition readers with proper checkpoints |
| Kafka producer | Generally thread-safe per client API | Never create per item; bound buffers/in-flight sends |
| Kafka consumer | **Not thread-safe** | Dedicated consumer per consumer thread per contract |
| JMS `Session` | Never share arbitrarily | Follow thread ownership/transaction/session policies |
| SSH/SFTP channel/session | Library-dependent | Do not assume one channel supports concurrent multi-thread I/O |

Spring `@StepScope` creates per-`StepExecution` readers/beans for partitioning, yet **does not make stateful objects thread-safe** if one step uses multi-threaded chunks. Never store raw JDBC connections or HTTP responses in `ExecutionContext`; store only serializable checkpoints/values needed for restart.

## 23. Metrics to Monitor Per External Service

A dashboard should not plot only "open HTTP connections." Trace the path from **items to business outcomes**:

| Metric | Interpretation | Action |
| --- | --- | --- |
| `active/idle/leased/pending/max` on external HTTP pool | Pool usage and connection waits | Separate pool saturation from network/upstream latency |
| HTTP pool acquire P95/P99 | Wait time to borrow connections | Lower concurrency or reassess pool size |
| In-flight gate permits/waiters | Where the bulkhead is queuing | Control queue depth and fairness |
| Outbound requests/s, 429/503/timeouts | Quotas/outages | Rate limits, backoff, circuit breakers |
| Upstream latency P50/P95/P99 | Remote service speed | Tune timeouts and capacity plans |
| Retries attempted/exhausted | Are retries helping? | Prevent retry storms |
| DB Hikari active/pending/acquire | Source/target/metadata JDBC pools | Separate per database/pool |
| Broker unacked/redelivered/DLQ | Remote chunking/partitioning pressure | Tune concurrency/prefetch/recovery |
| Completed items/s, `StepExecution` rollbackCount | Useful throughput and failure cost | Judge SLA viability |
| Unique business operations committed | Accurate output without duplicates | Verify idempotency/restarts |

With Apache HttpClient 5, `PoolingHttpClientConnectionManager.getTotalStats()` exposes manager-wide `leased/available/pending/max`. Expose them via Micrometer gauges.

Simple registration example assuming the `PoolingHttpClientConnectionManager` bean from Section 8:

```java
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;

@Bean
public MeterBinder partnerPoolMetrics(
        @Qualifier("partnerConnectionManager")
        PoolingHttpClientConnectionManager pool) {

    return registry -> {
        Gauge.builder("external.http.pool.leased",
                        pool, p -> p.getTotalStats().getLeased())
                .tag("target", "partner-api")
                .register(registry);

        Gauge.builder("external.http.pool.pending",
                        pool, p -> p.getTotalStats().getPending())
                .tag("target", "partner-api")
                .register(registry);
    };
}
```

**Code example note:** `MeterBinder` is auto-bound by Spring Boot when metrics auto-configuration is active; with manual Micrometer setup, invoke `bindTo(registry)` or equivalent. Avoid duplicate gauge registrations and keep tag cardinality low. `leased` alone does not mean requests succeeded; high `pending` can reflect slow downstream or an undersized pool.

HikariCP can also export Micrometer metrics when integrated; names like `hikaricp.connections.active`, `hikaricp.connections.pending`, and `hikaricp.connections.acquire` are commonly helpful. Exact Prometheus metric names vary by exporter; verify against yours.

## 24. Diagnosing Pool Shortage vs. Upstream Outage

| Symptom | First Cause to Check |
| --- | --- |
| HTTP `connection-request timeout`, rising pending, normal upstream latency | Per-route pool smaller than real concurrency |
| Rising HTTP pending, spiking upstream P99 | Connections held by slow downstream; enlarging pool may worsen it |
| Rising 429s despite unfilled pool | Key/tenant-wide rate limit quota exceeded |
| Rising 503s and sharp spike in retries/s | Service outage / retry storm; apply backoff / circuit breaker |
| High Hikari pending and DB lock waits | DB transactions holding connections/locks too long; not just pool size |
| High TCP resets / `TIME_WAIT` / NAT ports | Connection churn, idle TTL/LB mismatch, or network limits |
| Low job throughput, HTTP `leased` near 0 | Reader/manager/broker/DB is the bottleneck, not external pool |
| Low worker CPU yet high thread count | Blocking I/O, queue waits; adding threads may only grow backlogs |
| Remote chunk replies delayed after worker commits | Broker/manager correlation, not necessarily HTTP connections |
| Duplicate records after restart | Idempotency/checkpoint flaw, unfixable via pooling |

**Investigation order:** Inspect `acquire wait → in-flight/leased → upstream latency/status → DB/broker/resource budgets → committed throughput`. If enlarging the pool raises upstream latency and lowers request success rates, roll back the setting and reduce concurrency.

## 25. Testing Connection Limits and Failure Windows

A single-request happy-path test proves nothing about pool behavior under load. Include at least these test suites:

| Scenario | How to Generate Load | Expected Outcome |
| --- | --- | --- |
| Per-route pool cap | Send 50 parallel requests to a latch-held stub with max=16 | Never exceeds route's **active leased connections** in HTTP/1.1 client |
| Pending acquire timeout | Hold entire pool busy >500 ms, send new request | Waiting request fails cleanly within timeout, never hangs forever |
| Bulkhead cap | 50 threads calling through semaphore of 12 | Concurrent operations through gateway never exceed 12/JVM |
| Cluster-wide rate limit | Multiple workers/pods sharing an API key | Total requests/s stays under quota across test window |
| 429 + `Retry-After` | Stub emits 429 then recovers | Retries follow policy without hammering immediately |
| Prolonged 503 | Stub fails for several minutes | Bounded attempts, backoff/jitter, no heap/thread exhaustion |
| Slow API spiking P99 | Delay responses, holding connections | Measurable pending/latency increase, backpressure engages |
| Connection reset after server commit | Server persists then drops response | Idempotency key prevents duplicate side effects |
| Worker crash | Kill worker after remote commit before checkpoint/reply | Restart/redelivery does not duplicate outputs |
| Remote partition autoscale | Scale pods from 4 to 20 | Total connections/quotas remain under budget |
| Network/proxy idle timeout | Leave pool idle past infrastructure timeout | Client recovers cleanly without retaining broken connections |
| DB source/target pools | Multiple readers/writers querying together | Clear Hikari pending/timeouts while metadata remains valid |

For HTTP pool tests, use WireMock/MockWebServer or custom stubs; measure **server-side in-flight counts**, client-side `leased/pending`, and framework errors together. Remember for HTTP/2 multiplexing, request counts can exceed connection counts; test against the real protocol/driver.

**Never rely on random `Thread.sleep` as your sole timing mechanism:** latches/barriers and tight timeouts produce reproducible contention. Run failure-injection tests in isolated environments—never trigger synthetic 429s or deadlocks against live partner services.

## 26. Capacity Case Study: 2.4 Million Items in 30 Minutes

A nightly job enriches **2,400,000 items** via a Partner API. The SLA is **30 minutes**; the API contract specifies:

- Rate limit **1,600 requests/second** per API key.
- Concurrent in-flight limit **300 operations** account-wide.
- P50 latency 80 ms, P95 220 ms when healthy.
- System runs **12 worker JVMs**; each worker processes items sequentially across up to 20 threads.
- Each worker's HTTP client sets `maxConnPerRoute=20` and semaphore limit 16.
- Retry policy allows max 3 attempts; assumed independent transient failure probability 5% per attempt.

### Question 1: Minimum Business Throughput?

\[
R_{\mathrm{business}}=
\frac{2,400,000}{30\times60}
\approx1,333.3\text{ items/second}
\]

The SLA is met only if the entire system sustains above 1,333 items/s, leaving headroom for startup, retries, and stragglers.

### Question 2: How Many API Attempts/Second Are Needed?

With attempt failure probability `p=0.05` and max `A=3`:

\[
E[\mathrm{attempts}]=1+0.05+0.05^2
=1.0525
\]

Expected API requests/s demand:

\[
R_{\mathrm{API}}\approx1,333.3\times1.0525
\approx1,403.3\text{ requests/second}
\]

Below the 1,600 requests/s quota under ideal conditions, yet with slim headroom. Outages and HTTP 429s break the independence assumption across attempts.

### Question 3: Total Configured Connections / In-Flight Cap?

Per worker: 20 max HTTP connections per route, yet the semaphore admits at most 16 operations into the gateway.

\[
C_{\mathrm{conn,max}}=12\times20=240
\]

\[
C_{\mathrm{inflight,max}}\le12\times16=192
\]

The 192-operation limit sits under upstream's 300 concurrent operations quota; however, this is only a **theoretical cap assuming every call goes through the same gateway**.

### Question 4: Maximum Average Latency Needed to Meet the SLA?

With 192 in-flight operations aiming for ~1,403 attempts/s under a sequential-per-slot model:

\[
L_{\mathrm{target}}\lesssim
\frac{192}{1,403}\approx0.137\text{ s}
\]

That requires average latency **around 137 ms or lower** (excluding overhead). A 220 ms P95 alone does not confirm the mean, so measure empirically; adding workers without raising quotas can trigger 429s and worsen throughput.

### Question 5: What If Autoscaling Scales to 20 JVMs?

Keeping semaphore at 16 pushes total max in-flight to 320, **exceeding the 300 concurrent limit**. Per-route HTTP ceilings hit 400 connections while the 1,600 rps rate limit stays unchanged. Cap total JVMs, lower per-worker concurrency, or add a distributed limiter—never scale replicas purely on CPU.

### Question 6: What If the API Returns 503 for 10 Minutes?

No pool configuration guarantees an SLA when downstream goes dark for too long. Use fail-fast/circuit breakers/bounded backoff, safe checkpoints, and recovery windows; reconcile committed items and prevent duplicates across restarts. SLAs must be negotiated against real dependency availability.

## 27. Runbook When External Systems Overload Due to Connections

1. **Pinpoint the specific upstream.** REST host/route, source/target DB, SFTP server, or broker? Shared API key/tenant?
2. **Measure at the right scope.** Single JVM pool or entire cluster? How many replicas/rolling pods? Shared gateway/quota?
3. **Check all four budgets.** Connections, in-flight operations, requests/s, and pending queues/deadlines.
4. **Read true symptoms.** HTTP 429/503, connection-request timeouts, Hikari pending, JDBC lock waits, broker unacked, API P95/P99.
5. **Avoid raising threads and connection max together.** If upstream is saturated, lower concurrency/rate; prevent retry storms.
6. **Find long-held resources.** Slow HTTP responses, JDBC transactions, unclosed streams, SFTP channels, unacked messages, connection leaks.
7. **Relieve pressure temporarily.** Cap active partitions/consumers, apply cluster-wide rate limits, bounded queues, circuit breakers/backoff.
8. **Verify side effects.** A timeout after commit does not prove unexecuted work; rely on operation IDs/idempotency/reconciliation.
9. **Tune methodically.** Pool sizes, bulkheads, retry policies, HTTP idle TTL, HPA max, or source query design; change one variable per turn.
10. **Recover per Spring Batch lifecycle.** Restart the exact `JobInstance` without wiping `JobRepository` metadata to "reset"; verify old workers/in-flight messages.
11. **Reconcile and report.** Committed business keys, missing/duplicate items, SLA status, remote requests/s, pool pending, and exhausted retries.
12. **Lock in guardrails.** Document upstream quotas, cluster budgets, alerts, and periodic load-test triggers whenever worker counts change.

If downstream provides no way to inspect whether a committed request succeeded, prefer manual/business reconciliation over blindly replaying a side-effecting call.

## 28. Anti-Patterns That Commonly Destabilize Systems

1. **Setting a 100-connection pool per worker** while forgetting 30 workers = 3,000 connection ceiling.
2. **Increasing thread count upon seeing 429s** when the quota is requests/s rather than CPU.
3. **Confusing HTTP pool size with HTTP/2 in-flight calls**, ignoring stream concurrency.
4. **Using unbounded executor queues**, hiding failures until heap or latency explodes.
5. **Retrying immediately when permits are unavailable**, creating busy-spin CPU loops and growing queues.
6. **Holding semaphore permits across backoff sleeps**, shrinking useful slots while waiting.
7. **Creating HTTP/JDBC clients per item**, causing connection churn and resource-closing leaks.
8. **Leaving response streams/SSH channels/`ResultSet`s unclosed**, leaking or holding connections too long.
9. **Bounding connections only on the manager** while letting remote workers multiply pools per replica.
10. **Enabling retries across client, step, and broker simultaneously** without tracking total attempts.
11. **Omitting deadlines**, letting a single hung request hold threads/connections forever.
12. **Confusing `connectionTimeout` with total request timeout**, overlooking slow responses.
13. **Holding DB transactions while waiting on external bulkheads/APIs**, triggering cascading lock waits and pool exhaustion.
14. **Sharing stateful readers/`KafkaConsumer`/JMS `Session` across threads**, violating thread safety.
15. **Creating unbounded per-tenant pools**, opening thousands of wasteful sockets.
16. **Assuming Hikari active near max ⇒ raise max**, even when the database is saturated.
17. **Overlooking HPA rollouts**, where canary pods temporarily breach quotas.
18. **Treating timeouts as proof the server never committed**, leading to duplicate POSTs.
19. **Dropping items on executor rejection**, leaving `StepExecution` `COMPLETED` with missing data.
20. **Measuring only total job runtime without tracking external attempts/leased/pending**, hiding the true bottleneck.
21. **Raising `gridSize` to cure manager/reader bottlenecks**, adding zero item supply or upstream capacity.
22. **Load-testing only the happy path**, skipping outages, lease timeouts, lost replies, and restarts.

## 29. Production Checklist for External Connection Limits

- [ ] Listed every external system called by readers, processors, writers, listeners, and workers.
- [ ] Obtained explicit quotas for connections, in-flight requests, rates, and concurrent sessions per upstream.
- [ ] Understood connection-limit semantics for the exact HTTP/1.1, HTTP/2, JDBC, SFTP, and broker clients used.
- [ ] Identified singleton HTTP/JDBC clients with reusable pools and clean shutdown lifecycles.
- [ ] Configured per-route/total connection caps, pool acquisition timeouts, and connect/response timeouts.
- [ ] Placed concurrency bulkheads and bounded waits ahead of client pools where needed.
- [ ] Deployed cluster-wide rate limiters when API-key/account quotas are not partitioned per worker.
- [ ] Budgeted across all worker JVMs, managers, max replicas, and canary/rollout pods.
- [ ] Verified no unbounded executor queues, HTTP pending queues, or broker backlogs exist.
- [ ] Separated Hikari metadata, source, and target pools with accurate transaction manager wiring.
- [ ] Avoided holding DB connections/locks across long remote I/O where architecture allows.
- [ ] Restricted retries to transient errors with backoff/jitter and total attempt/time budgets.
- [ ] Eliminated hidden multi-layer retries that multiply attempt counts.
- [ ] Enforced operation IDs/idempotency or reconciliation on remote writes/POSTs across timeouts/restarts.
- [ ] Aligned reader/processor/writer state and thread ownership with concurrency levels.
- [ ] Exposed metrics for `leased/available/pending/max`, request rates, 429/503/timeouts, and P95/P99 latencies.
- [ ] Built dashboards for committed throughput, `JobRepository` checkpoints, and broker redeliveries.
- [ ] Tested pool exhaustion, rate limits, API outages, worker crashes/lost replies, and restarts.
- [ ] Verified SLAs with representative datasets/loads rather than ideal throughput math.
- [ ] Prepared runbooks for throttling workers/rates, reconciling business data, and recovering jobs.
- [ ] Prohibited manual `BATCH_*` status edits to mask resource failures.

## 30. References

- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): multi-threaded steps, local/remote partitioning, and remote chunking.
- [Spring Batch Reference — Configuring a Step](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing.html): chunk size, transactions, and fault tolerance.
- [Spring Batch Reference — Configuring Retry](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/configuring-retry.html): retry limits and error classification.
- [Spring Batch Reference — JobRepository](https://docs.spring.io/spring-batch/reference/job/configuring-repository.html): metadata repository, transactions, and restarts.
- [Spring Framework Reference — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): `RestClient`, HTTP request factories, and client configuration.
- [Apache HttpClient 5 — PoolingHttpClientConnectionManager](https://hc.apache.org/httpcomponents-client-5.4.x/current/httpclient5/apidocs/org/apache/hc/client5/http/impl/io/PoolingHttpClientConnectionManager.html): HTTP route connection pooling.
- [Apache HttpClient 5 — RequestConfig](https://hc.apache.org/httpcomponents-client-5.4.x/current/httpclient5/apidocs/org/apache/hc/client5/http/config/RequestConfig.html): connect/acquire/response timeouts.
- [HikariCP — Configuration](https://github.com/brettwooldridge/HikariCP#configuration-knobs-baby): JDBC pool limits, timeouts/lifetimes, and metrics.
- [HikariCP — About Pool Sizing](https://github.com/brettwooldridge/HikariCP/wiki/About-Pool-Sizing): harm of oversized pools.
- [Spring Framework — ThreadPoolTaskExecutor](https://docs.spring.io/spring-framework/reference/integration/scheduling.html): executors, queues, and rejection policies.
- [Micrometer — Gauges](https://docs.micrometer.io/micrometer/reference/concepts/gauges.html): exposing pool stats with low tag cardinality.
- [Spring Kafka Reference](https://docs.spring.io/spring-kafka/reference/): producer/consumer concurrency and lifecycles.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/): RabbitMQ connections/channels/concurrency.
- [Reactor Netty — Connection Pool](https://projectreactor.io/docs/netty/release/reference/http-client.html#_connection_pool): considerations when moving to reactive clients and HTTP/2.
- [HTTP Semantics RFC 9110](https://www.rfc-editor.org/rfc/rfc9110.html): HTTP statuses, `Retry-After`, and idempotent methods.

> **Remember:** **Limiting connections to external systems does not mean plugging a big number into an HTTP/JDBC pool.** You must simultaneously govern connections, in-flight operations, requests/s, bounded queues, and deadlines; calculate the **total budget across all manager/worker JVMs**, including autoscaling. Retries/backoff help only if they do not turn outages into retry storms. Use reusable pools, properly scoped bulkheads/rate limits, monitor leased/pending/latency alongside **committed business throughput**, and maintain idempotency and safe checkpoints across connection timeouts or worker restarts. Only when data is accurate and the job finishes within SLA is scaling truly successful.
