# HTTP Client Connection Pools When Scaling Spring Batch

A Spring Batch job enriching data over HTTP may run smoothly for 1,000 records, yet start timing out when scaled to millions of records or multiple workers. At that point, the bottleneck may not be processor CPU, but **the number of HTTP connections allowed**, time spent waiting to borrow connections from the pool, target service limits, or creating a new HTTP client for every item.

The lesson **HTTP Client Connection Pool** belongs to the **Resource pool** chapter of the `SPRING_BATCH_SCALING_OPERATIONS` module. Its goal is to scale Spring Batch via multi-threaded steps, parallel steps, partitioning, and distributed workers in a **measurable and bounded** manner: configuring connection pools properly, sizing concurrency to downstream capacity, ensuring thread safety, controlling retries/restarts, diagnosing failures, and operating jobs under real load.

Examples focus on **Spring Batch 5.x**, **Spring Framework 6.x** (`RestClient`), and **Apache HttpClient 5.x classic/blocking**. Use compatible versions and verify APIs against your actual dependencies; illustrative configurations are **not an SLA or universal defaults suitable for every system**.

## 1. What Is an HTTP Client Connection Pool?

A **connection pool** manages a set of reusable connections when an application calls an HTTP server. Instead of opening a TCP socket and performing a TLS handshake for every item, a shared HTTP client can **lease** an existing connection, complete the request, **release** the connection back to the pool, and reuse it for the next item.

```mermaid
flowchart LR
    subgraph B["Spring Batch process"]
        T1["Processor thread 1"] --> C["Shared HTTP client"]
        T2["Processor thread 2"] --> C
        T3["Processor thread 3"] --> C
        T4["Processor thread 4"] --> C
        C --> P[("Connection pool")]
    end
    P -- "Lease / reuse" --> H["HTTP API endpoint"]
    H -- "Response" --> P
```

A pool helps:

- **Reduce overhead:** fewer new TCP/TLS connections, typically lower latency.
- **Bound resources:** caps active sockets/connections to each upstream.
- **Throttle load:** requests exceeding pool capacity wait or time out instead of opening unbounded connections.
- **Safely reuse clients across threads:** with implementations carrying a thread-safe contract, one shared client can serve multiple processors.
- **Monitor bottlenecks:** leased/available/pending metrics reveal where requests are spending time.

A pool **does not** increase the HTTP server's own capacity, does not replace a rate limiter, does not guarantee idempotency for POST requests, and does not make a stateful `ItemReader` or `ItemWriter` thread-safe.

## 2. What Stages Does a Request Go Through?

```mermaid
sequenceDiagram
    participant S as Batch processor
    participant P as HTTP connection pool
    participant N as TCP/TLS network
    participant U as Upstream API
    S->>P: Lease connection for route
    alt Suitable idle connection exists
        P-->>S: Grant reused connection
    else None idle and capacity remains
        P->>N: Open new socket/TLS
        N-->>P: Connection ready
        P-->>S: Grant connection
    else Capacity exhausted
        Note over S,P: Wait up to connectionRequestTimeout
        P-->>S: Slot granted or timeout
    end
    S->>U: Send HTTP request
    U-->>S: Response headers + body
    S->>S: Read/close response body
    S->>P: Release connection
```

In Apache HttpClient 5 classic, the pool typically manages connections per **route**. A route involves scheme/host/port and can include proxies/tunnels; it is not simply a business service name. If all requests pass through an API gateway on the same route, the **per-route limit** can become the real ceiling even while the total pool has spare slots.

**Critical point:** if the response body is not properly read or closed in low-level code, the connection may remain stuck in the **leased** state, causing subsequent requests to wait indefinitely or time out. Use safe response-handling APIs and lifecycles; for streaming responses, ensure streams are closed even when exceptions occur.

## 3. Do Not Confuse Pool Types in a Batch Job

| Resource | Example | Where Is the Limit? | When Saturated |
| --- | --- | --- | --- |
| Thread pool | `TaskExecutor`, listener executor | Threads running steps/chunks | Tasks queue up or get rejected |
| HTTP connection pool | Apache HttpClient 5 | Sockets/connections to routes | Requests wait to lease, time out |
| JDBC connection pool | HikariCP | Connections to the database | DB operations wait for connections |
| Broker consumer/prefetch | RabbitMQ/JMS listener | In-flight requests at workers | Queues/unacked messages grow |
| Remote API concurrency/rate | Upstream quota, gateway | Requests/sec or in-flight limit | HTTP 429, 503, timeouts |
| File descriptors/ephemeral ports | OS/container | Handles/sockets | Socket creation failures, resets |

For example, a worker has 32 threads, but the HTTP pool allows only **4 connections/route**. If each item requires a blocking request, many threads will **wait for connections** rather than issuing 32 concurrent HTTP requests. If you raise the pool to 64 while the API allows only 10 concurrent requests, failures shift from "pool pending" to "upstream 429/503."

**Design rule:** batch concurrency, HTTP pool, DB pool, consumer count, and API quotas must be calculated **together**, not tuned independently one parameter at a time.

## 4. Key Apache HttpClient Pool Parameters

| Setting | Meaning | Common Misconception |
| --- | --- | --- |
| `maxConnTotal` | Maximum connections the pool holds across **all routes** | Not the maximum per host |
| `maxConnPerRoute` | Maximum connections for **one route** | Can block all requests if the workload calls a single API |
| `connectionRequestTimeout` | Maximum time **waiting to borrow** a connection from the pool | Not the TCP connect timeout |
| `connectTimeout` | Limit for establishing a new transport connection | Does not guarantee the whole request finishes within that time |
| `responseTimeout` | Limit related to waiting for a response from the endpoint | Not necessarily an end-to-end deadline; multiplexing has exceptions |
| `socketTimeout` | Transport-level socket I/O limit | Not the same as total job elapsed time |
| Connection time-to-live | Maximum age of a connection eligible for reuse | Not a message TTL or DNS TTL |
| `validateAfterInactivity` | Verifies an idle connection before reuse | Does not replace retries for socket resets |
| Idle eviction | Closes connections unused for a period | If too short, increases connect/TLS overhead |

Timeouts can overlap depending on configuration layers. For example, `responseTimeout` in HttpClient 5 bounds waiting for a response, **not a guarantee that every HTTP call takes less total time** once retries/redirects or other transport steps occur. TLS handshakes, DNS, proxies, and retry policies must be evaluated against the actual client.

## 5. Sizing Problem: Concurrency Does Not Equal Pool Size

Suppose a Spring Batch cluster:

```text
Worker processes (P):                8
Concurrent processor threads/worker: 12
Blocking HTTP requests/item:         1
Actual routes:                       1 API host
maxConnPerRoute/worker:              16
maxConnTotal/worker:                 32
```

Maximum concurrent HTTP requests **by nominal configuration** if each thread makes one HTTP request at a time:

```text
Per worker <= min(12 threads, 16 per-route, 32 total) = 12 requests
Cluster    <= 8 workers x 12 = 96 concurrent requests
```

This is **not requests/sec** and does not mean the API can handle 96 concurrent requests. With an **average request duration of 250 ms**, an estimate via Little's law in steady state is:

```text
Theoretical throughput ~= inflight requests / avg response time
                       ~= 96 / 0.25 s
                       ~= 384 requests/second
```

This figure is only an **illustrative estimate**, excluding other processor time, network errors, queue waits, GC, downstream rate limits, or tail latency. Never treat theoretical throughput as an SLA.

If the API can sustain only 200 requests/s, you need **rate limiting or per-worker quota allocation**, not just smaller max connections. A large pool can sustain few or many requests/s depending on latency. A small pool can still overload an API when responses are very fast.

### 5.1. General Mental Model

For each worker `i` and a given route:

```text
inflight_i <= min(active HTTP callers_i,
                  perRouteLimit_i,
                  totalPoolSlotsAvailable_i)

cluster_inflight = SUM(inflight_i)

required_inflight ≈ desired_RPS × mean_service_time_seconds
```

If an item makes **multiple concurrent HTTP calls** (async fan-out), or an HTTP/2 client multiplexes multiple streams over one connection, you cannot assume "one connection = one request" as in classic blocking HTTP/1.1. Measure actual in-flight calls, stream limits, and pool implementation behavior.

## 6. Choosing the Right HTTP Library for the Execution Model

Spring Framework offers several ways to invoke HTTP:

| Client | Characteristics | When Appropriate |
| --- | --- | --- |
| `RestClient` + Apache HttpClient 5 classic | Synchronous/blocking, fluent API, explicit pooling config | Blocking `ItemProcessor`/`ItemWriter` |
| `RestTemplate` + `HttpComponentsClientHttpRequestFactory` | Older synchronous API, still seen in codebases | Legacy systems; can share the same managed HTTP client |
| Java `java.net.http.HttpClient` | Has keep-alive/HTTP2, connection settings differ from Apache | When preferring the JDK client; do not copy Apache pool params |
| `WebClient` + Reactor Netty | Non-blocking/reactive; different pool/event loop | Heavy HTTP loads with explicit backpressure/async design |
| Apache HttpClient 5 async | Separate async connection manager | Needing high I/O concurrency without blocking hundreds of threads |

This lesson chooses **`RestClient` + HttpClient 5 classic** for transparent pool configuration. `RestClient` from Spring Framework 6.1 is a synchronous client safe for sharing across threads once built; on Boot 3.x, ensure a compatible Spring Framework version. Do not assume every `RestClient` uses Apache: you must specify `HttpComponentsClientHttpRequestFactory` to control the specific pool.

**Do not mix Apache HttpClient 4.x and 5.x APIs:** Spring Framework 6 uses HttpComponents 5 in the corresponding request factory; packages like `org.apache.hc.client5...` differ from 4.x's `org.apache.http...`.

## 7. Configuring a Shared HTTP Pool in Spring Boot / Spring Batch

Example using **Java 17+, Spring Framework 6.1+**, and **Apache HttpClient 5.2+**. The classes in this configuration are organized into a singleton HTTP client serving all processor threads in **one worker JVM**.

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
import org.springframework.web.client.RestClient;

@Configuration
public class BatchHttpClientConfiguration {

    @Bean(destroyMethod = "")
    PoolingHttpClientConnectionManager pricingConnectionManager() {
        ConnectionConfig connectionConfig = ConnectionConfig.custom()
                .setConnectTimeout(Timeout.ofSeconds(3))
                .setSocketTimeout(Timeout.ofSeconds(15))
                .setTimeToLive(TimeValue.ofMinutes(2))
                .setValidateAfterInactivity(TimeValue.ofSeconds(5))
                .build();

        return PoolingHttpClientConnectionManagerBuilder.create()
                .setMaxConnTotal(32)
                .setMaxConnPerRoute(16)
                .setDefaultConnectionConfig(connectionConfig)
                .build();
    }

    @Bean(destroyMethod = "close")
    CloseableHttpClient pricingHttpClient(
            PoolingHttpClientConnectionManager pricingConnectionManager) {
        RequestConfig requestConfig = RequestConfig.custom()
                .setConnectionRequestTimeout(Timeout.ofSeconds(2))
                .setResponseTimeout(Timeout.ofSeconds(10))
                .build();

        return HttpClients.custom()
                .setConnectionManager(pricingConnectionManager)
                .setDefaultRequestConfig(requestConfig)
                .evictExpiredConnections()
                .evictIdleConnections(TimeValue.ofSeconds(30))
                .disableAutomaticRetries()
                .build();
    }

    @Bean
    RestClient pricingRestClient(CloseableHttpClient pricingHttpClient) {
        return RestClient.builder()
                .baseUrl("https://pricing.internal.example")
                .requestFactory(
                        new HttpComponentsClientHttpRequestFactory(
                                pricingHttpClient))
                .build();
    }
}
```

**This is a reference configuration, not universally recommended values.** The 2/3/10-second timeouts and 32/16 limits must be replaced using load-test data, upstream SLAs, and cluster configuration. `pricing.internal.example` is a **hypothetical endpoint**; real TLS, auth, DNS, and firewall setup are omitted.

### 7.1. Why Does the Pool Bean Have an Empty destroyMethod?

`CloseableHttpClient` is configured with an **unshared** manager (default); when the client closes, it is responsible for shutting down the connection manager and eviction thread. The manager bean is declared with `destroyMethod=""` to prevent Spring from closing the manager separately a second time via an inferred destroy method. **Never** reuse that same manager for another HTTP client with unclear ownership.

If a real application requires **one pool shared across multiple HTTP clients**, choose an ownership strategy with `setConnectionManagerShared(true)` and a manager bean closed **once** at shutdown; when shared, client eviction helpers do not manage the manager the same way, so idle/expired eviction must be arranged separately. Do not copy a shared configuration while keeping the assumption that closing one client closes the entire pool.

### 7.2. Why Disable Automatic Retries in the Example?

`disableAutomaticRetries()` places retry responsibility in one controlled layer (e.g., Step fault tolerance or a service-level retry policy). If **HttpClient retries + Spring Batch retries + broker redelivery** all operate independently, a minor glitch can multiply request volume severalfold.

An idempotent GET can reasonably be retried, whereas a **side-effecting POST** must carry an operation idempotency key when retried after an ambiguous result. Choose retries based on error type and upstream contracts.

## 8. An ItemProcessor Reusing a Singleton RestClient

Suppose a job reads invoices and calls an API for exchange rates. Immutable DTOs:

```java
import java.math.BigDecimal;

public record Invoice(
        long id,
        String currency,
        BigDecimal amount) {}

public record RateResponse(BigDecimal rate) {}

public record EnrichedInvoice(
        long id,
        BigDecimal normalizedAmount) {}
```

Processor:

```java
import org.springframework.batch.item.ItemProcessor;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.client.RestClient;

@Configuration
class InvoiceEnrichmentConfiguration {

    @Bean
    ItemProcessor<Invoice, EnrichedInvoice> invoiceEnrichmentProcessor(
            @Qualifier("pricingRestClient") RestClient pricingRestClient) {

        return invoice -> {
            RateResponse response = pricingRestClient.get()
                    .uri("/v1/rates/{currency}", invoice.currency())
                    .retrieve()
                    .body(RateResponse.class);

            if (response == null || response.rate() == null) {
                throw new IllegalStateException("Invalid exchange rate");
            }

            return new EnrichedInvoice(
                    invoice.id(),
                    invoice.amount().multiply(response.rate()));
        };
    }
}
```

The processor **holds no mutable per-request state on the instance**, so it can be used by multiple threads provided other dependencies are thread-safe. `RestClient` and the HTTP client/pool are shared; do not call `new HttpClient()` inside every `process` invocation.

**Correctness under retry/restart:** if exchange rates change between calls, the same invoice can produce different outputs even though the HTTP call is a GET. For financial jobs, define a **rate snapshot/version** keyed by `JobParameters` or input snapshot so replaying the same business run yields deterministic results. Set cache/expiry durations consistently with correctness rather than trading accuracy for latency using unacceptable stale data.

## 9. Connecting the Pool to Step and Transaction Boundaries

An illustrative chunk-oriented step:

```java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.ItemReader;
import org.springframework.batch.item.ItemWriter;
import org.springframework.context.annotation.Bean;
import org.springframework.transaction.PlatformTransactionManager;

@Bean
Step enrichInvoicesStep(
        JobRepository repository,
        PlatformTransactionManager transactionManager,
        ItemReader<Invoice> reader,
        ItemProcessor<Invoice, EnrichedInvoice> invoiceEnrichmentProcessor,
        ItemWriter<EnrichedInvoice> writer) {
    return new StepBuilder("enrichInvoicesStep", repository)
            .<Invoice, EnrichedInvoice>chunk(100, transactionManager)
            .reader(reader)
            .processor(invoiceEnrichmentProcessor)
            .writer(writer)
            .build();
}
```

This method belongs inside a `@Configuration` class; readers/writers, models, datasources, `Job`, and infrastructure must be defined separately to run. **Do not add a `TaskExecutor` arbitrarily** just to parallelize HTTP calls: you must verify that the reader, writer, transaction state, and step implementation are concurrency-safe.

An important limitation: in a chunk-oriented step, **HTTP calls may occur inside the chunk transaction duration**. If each request takes 5 seconds, database transactions/locks/connections may be held longer depending on configuration. Measure transaction duration and consider separating enrichment/staging from the transactional write step if needed; do not automatically blame the pool for slow HTTP calls.

If the processor calls a **read-only** API, retries are generally safer. If the writer calls an API that **mutates** external resources, Spring Batch rolling back its database transaction **does not roll back** an already succeeded HTTP request; in that case, use idempotency keys/outbox and design compensation.

## 10. Pool Sizing by Spring Batch Scaling Model

### 10.1. Single-Threaded Step

One thread runs the processor, and each item makes one blocking HTTP request. Even if the pool sets `maxConnPerRoute=100`, typically only **one** request is active from that step. A large pool does not create parallelism; the bottleneck may be API latency and sequential execution.

### 10.2. Multi-Threaded Step

If `TaskExecutor` has 16 worker threads and each thread performs a blocking request:

```text
active HTTP callers <= 16
pool per-route        = 8
waiting requests      can reach 8 or more
```

When pool pending is high, raising threads from 16 to 32 **does not increase HTTP throughput** unless capacity is increased appropriately and upstream allows it. Also verify carefully that `ItemReader`/`ItemWriter` do not share unsynchronized state.

### 10.3. Parallel Steps

Two concurrent flows calling an API through a **shared singleton client** share the pool inside the JVM. If each flow creates its own client/manager, they form **two independent pools** and total sockets can double. Sizing must account for **all concurrently running steps**, not just one step in isolation.

### 10.4. Local Partitioning

Multiple `StepExecution` instances in the same JVM share the same singleton client bean when injected properly. Total HTTP callers come from multiple concurrent partitions. A `@StepScope` reader can isolate per-partition state **without requiring each partition to create its own HTTP connection pool**.

### 10.5. Remote Partitioning and Remote Chunking

Each worker process typically maintains its **own in-process** HTTP pool. If 10 workers × 20 connections/route per pool run concurrently, the cluster can open up to roughly 200 connections to that route (excluding the manager and other apps). Worker restarts also create new pools; connections from a dead process are reclaimed by the OS/server per TCP lifecycle rather than transferred to a new worker.

Remote chunking must account for **multiple workers concurrently processing chunks**; remote partitioning must account for **active `StepExecution` count**. If the manager itself also calls the API, the manager needs its own budget. `gridSize` or message counts **do not equal** actual HTTP connections.

## 11. Pool Size and Downstream HTTP Quotas

Two common limit types:

- **Concurrency limit:** upstream allows at most `K` requests being processed simultaneously.
- **Rate limit:** upstream allows at most `Q` requests/sec or enforces a token bucket.

Pool limits control concurrency fairly well at **one JVM and one route**, but cannot enforce a **cluster-wide** quota. For example, 8 workers each using `maxConnPerRoute=16` allow up to 128 sockets while upstream permits only 40 concurrent requests. When all run together, requests can receive 429/503 even with zero pool pending.

Solutions:

1. Measure actual limits/quotas per API and tenant.
2. Allocate budgets across active workers/pods; consider a **distributed rate limiter** if workers autoscale dynamically.
3. Cap in-flight calls using a semaphore/bulkhead at the HTTP service layer alongside the pool.
4. Use jittered backoff and honor `Retry-After` when provided by upstream.
5. Never treat 429 as a signal to "enlarge the pool"; you typically need to **slow down request dispatch**.

**Rate limiters and pools are two different layers:** the pool manages sockets, while the rate limiter manages request throughput; you may need both.

## 12. Using a Semaphore to Limit In-Flight Requests Per Worker

To enforce a cap directly at the business layer (e.g., allowing only 8 active HTTP requests per process), you can wrap the call in a singleton `Semaphore`. Example:

```java
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

@Component
public final class PricingGateway {
    private final Semaphore inFlight = new Semaphore(8, true);
    private final RestClient client;

    public PricingGateway(
            @Qualifier("pricingRestClient") RestClient pricingRestClient) {
        this.client = pricingRestClient;
    }

    public RateResponse getRate(String currency) throws InterruptedException {
        boolean acquired = false;
        try {
            acquired = inFlight.tryAcquire(2, TimeUnit.SECONDS);
            if (!acquired) {
                throw new IllegalStateException(
                        "Pricing bulkhead full: retry per policy");
            }
            return client.get()
                    .uri("/v1/rates/{currency}", currency)
                    .retrieve()
                    .body(RateResponse.class);
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            throw interrupted;
        } finally {
            if (acquired) {
                inFlight.release();
            }
        }
    }
}
```

**Scope of the semaphore:** process/JVM only, not a cluster-wide limit. `Semaphore` itself is thread-safe, but it must live inside a **singleton** gateway bean—never instantiate a new semaphore inside each `process()` or `@StepScope` if you intend a worker-wide limit.

When saturated, throw, back off, or record errors cleanly. Never block threads indefinitely in `acquire()`, as doing so can hold chunk transactions/DB connections open too long. Dedicated bulkhead/rate-limiter libraries may fit better, provided you understand the exact budgets instead of stacking unobservable limits.

## 13. Timeouts: Distinguishing Pool Waits from Network Errors

Configuration example from Section 7:

```text
connectionRequestTimeout = 2 s
connectTimeout           = 3 s
responseTimeout          = 10 s
socketTimeout            = 15 s
```

Different failure scenarios:

| Scenario | Likely Symptom | Where to Inspect |
| --- | --- | --- |
| 20 threads need one route with pool max 4 | High lease timeouts/pending | `connectionRequestTimeout`, pool stats |
| Host fails TCP handshake | Connect timeout/refused | DNS, network, routing, firewall |
| Server accepts connection but fails to respond in time | Response timeout | API latency, server thread pool |
| Idle connection closed by LB | Connection reset / stale connection | Idle eviction, validate after inactivity, server keep-alive |
| Slow/failing TLS handshake | SSL/TLS exception/timeout | Certificates, truststore, TLS config |
| API returns HTTP 429 | `TooManyRequests` / error response | Quotas, retries, per-cluster rate |
| Entire job times out while HTTP calls seem short | Job/step timeout or manager reply timeout | Batch lifecycle, not just HTTP timeouts |

Do not treat the naive sum `2+3+10=15 seconds` as a **guaranteed deadline** per HTTP call. DNS, redirects, reading the response body, retries, handshakes, and client implementation details can alter wall-clock duration. If a hard deadline is required, implement an **overall call budget/cancellation** suited to your client and test it under realistic failure modes.

### 13.1. Do Not Unthinkingly Set Timeouts to 0

In many HTTP libraries, zero means **infinite**, not "fail immediately." Use infinite values only with explicit justification and an outer deadline layer ensuring the job cannot hang indefinitely. For SLA-bound jobs, every resource wait path needs **a stopping point and observability**.

## 14. Retries and Pools: Why Retry Storms Happen Easily

Suppose one request slows down. The system might retry at:

1. Apache HttpClient automatically retrying I/O errors.
2. Spring Batch step `faultTolerant().retry(...)`.
3. Retries in a Spring service/gateway.
4. Broker redelivery in remote chunking/partitioning.
5. Operator restarting the `JobInstance`.

If each layer independently retries 3 times, HTTP attempts can grow **multiplicatively**, not just 3x. During an outage, retries further congest pools/DBs/brokers and prolong recovery.

**Minimum design safeguards:**

- Designate **one primary layer responsible for HTTP retries**; other layers must respect when retries are permitted.
- Bound attempt counts, apply exponential backoff + jitter, and enforce an overall time budget.
- Do not blindly retry HTTP 400/401/403 caused by payload/auth errors.
- Treat 429 and 503 as conditional retry candidates, honoring `Retry-After` and quotas.
- A timeout after POST has an **ambiguous outcome**: upstream may have committed while the response was lost. Retries must carry a business idempotency key.
- Before retrying, ensure the previous attempt's response/stream is closed or aborted properly to **return the connection** to the pool.

**Do not use retries to mask pool leaks:** if `leased=max` continuously while downstream sees no matching active requests, adding retries will only drive `pending` higher.

## 15. Side-Effecting HTTP Calls: Idempotency Matters More Than Pooling

A GET for exchange rates typically has no side effects, whereas a POST submitting a payment or sending an email may **succeed even though the client timed out**. Example:

```text
T1 Worker sends POST /payments with operationKey=invoice:101:pay
T2 Server records payment successfully
T3 Response lost on network
T4 HTTP client times out
T5 Spring Batch retries/restarts item 101
```

If T5 resends the request without an idempotency contract, it may **charge twice**. The pool only transports connections; it has no knowledge of whether the business operation completed.

For APIs that support it:

- Generate a **durable idempotency key** derived from business identity (invoice + operation type/version).
- Pass the identical key on every retry/restart of the same logical operation.
- Upstream must store/check the key under contract with a sufficiently long retention window.
- If the API lacks idempotency support, consider outbox, reconciliation, and compensation designs; never claim exactly-once delivery.

**Never use `UUID.randomUUID()` per HTTP attempt as an idempotency key**, because every retry turns into a brand-new operation.

## 16. Connection Leaks and Client Lifecycle

In a Spring Batch application running for hours, a pool leak can steadily grind the job to a halt:

```text
pool max:       16
leased:         16
available:       0
pending:        22
upstream active:  2
```

If 16 connections stay leased while the server sees only 2 actual requests, suspect **unclosed response bodies, hung threads, unconsumed request streams, or client code holding connections too long**.

Required practices:

1. Reuse one singleton `CloseableHttpClient` when sharing a pool.
2. Close the client **once at application shutdown**, not after every item/chunk.
3. For low-level HTTP response streaming, use auto-close mechanisms or try-with-resources.
4. With `RestClient.retrieve().body(...)`, responses are handled by the request factory abstraction; if using custom `exchange(...)`, verify resource-release contracts and never leak the stream outside the callback.
5. Do not instantiate a new HTTP client inside `ItemProcessor.process()`, `ItemWriter.write()`, listeners, or `@BeforeStep` per execution without explicit justification.
6. Control background eviction threads; never spawn an eviction thread per request/step.

### 16.1. Should a Step Restart Reset the Pool?

**Not by default.** Restarting a `JobInstance` in the same process can continue using the existing pool; restarting the JVM creates a fresh pool. If the pool suffers stale connection errors, fix them at the lifecycle/network/client layer rather than "creating a new client on every job retry" to hide the cause. If a client/pool is verified broken, manage **controlled lifecycle recreation** while avoiding races with other `StepExecution` threads still using the old client.

## 17. Idle Timeout, TTL, DNS, and Load Balancers

A pool holding sockets for a long time can encounter:

- **Server or LB closing idle connections** before the client; the next request reuses a half-closed socket.
- **Backend IP changes** after deployments or autoscaling, while existing connections still point to old endpoints.
- **DNS TTL changes** ignored by open sockets, because DNS resolution occurs only when opening new connections.
- **Proxy/TLS configuration** updates invalidating older connections under policy.

Remediation:

1. Configure finite connection TTLs so connections do not live forever.
2. Evict idle/expired connections on an appropriate cadence.
3. Enable `validateAfterInactivity` where supported by the client to curb stale reuse.
4. Consider a client idle timeout shorter than the proxy/LB timeout, but **not so short** that TLS handshakes become a bottleneck.
5. Monitor connection reset rates, new connects/s, TLS failures, and DNS/network behavior.
6. Test rolling upstream deployments and network partitions before finalizing retry policies.

**Caveat:** connection manager TTL is **different** from DNS cache TTL, HTTP cache TTL, `Retry-After`, or queue TTL. Each governs a different lifecycle.

## 18. Pool Metrics: Leased, Available, Pending, and Max

Apache HttpClient 5 exposes `PoolingHttpClientConnectionManager.getTotalStats()`. Java example:

```java
import org.apache.hc.core5.pool.PoolStats;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;

void logPool(PoolingHttpClientConnectionManager manager) {
    PoolStats stats = manager.getTotalStats();
    System.out.printf(
            "HTTP pool leased=%d available=%d pending=%d max=%d%n",
            stats.getLeased(),
            stats.getAvailable(),
            stats.getPending(),
            stats.getMax());
}
```

Also measure `manager.getStats(HttpRoute)` when inspecting a **specific route**, as total stats can mask starvation on route A while route B sits idle. Avoid logging stats per dynamic URL if route cardinality is high.

| Metric | Interpretation |
| --- | --- |
| `leased` persistently near `max` | Pool connections are fully utilized; inspect active requests and pending |
| `available` high, `leased` low | The pool is not the current bottleneck |
| Sustained `pending > 0` | Callers are waiting for leases; possibly too many threads or small per-route limit |
| High lease wait p95/p99 | Heavy pool waiting even when service responses are fast |
| High connects/new TLS handshakes/s | Poor reuse, overly short TTL, too many client creations |
| High API p95/p99 latency | Upstream may be slow; distinguish from pool wait |
| 429/503 rising when adding workers | Downstream overload or quota hit |
| 5xx/timeouts rising after retries | Retry storm / saturation / failure propagation |

**Watch the semantics:** `getPending()` reports requests waiting for a connection at the HTTP pool level, not pending RabbitMQ messages or remaining items in `JobRepository`.

## 19. Exporting Pool Metrics to Micrometer

If the application already uses Spring Boot Actuator/Micrometer, you can create a `MeterBinder` registering gauges from the manager. Example:

```java
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.binder.MeterBinder;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.springframework.context.annotation.Bean;

@Bean
MeterBinder pricingPoolMeters(
        PoolingHttpClientConnectionManager pricingConnectionManager) {
    return registry -> {
        Gauge.builder("batch.http.pool.leased", pricingConnectionManager,
                manager -> manager.getTotalStats().getLeased())
                .register(registry);

        Gauge.builder("batch.http.pool.available", pricingConnectionManager,
                manager -> manager.getTotalStats().getAvailable())
                .register(registry);

        Gauge.builder("batch.http.pool.pending", pricingConnectionManager,
                manager -> manager.getTotalStats().getPending())
                .register(registry);

        Gauge.builder("batch.http.pool.max", pricingConnectionManager,
                manager -> manager.getTotalStats().getMax())
                .register(registry);
    };
}
```

This snippet is a method placed inside a `@Configuration` class; it requires Micrometer and a metrics backend. When running multiple workers, attach **low-cardinality tags** like `client=pricing`, `job_type=enrichment`, or `worker_pool=invoice`—never attach individual `itemId`/`jobExecutionId` values as metric tags.

These are **custom pool metrics**; Spring Batch does not auto-create these names by default. Combine them with business-layer timers to separate **lease wait**, HTTP response latency, and overall item processing time.

## 20. Identifying Bottlenecks from Observability Signals

| Symptom | First Hypothesis | Check Before Fixing |
| --- | --- | --- |
| High `pool.pending`, `leased=max`, healthy API responses | Per-route pool too small for callers | CPU/DB pool, route limits, throughput |
| High `pool.pending` alongside huge API p99 | Slow API holding connections open | Upstream traces, 429/503, server concurrency |
| Pool has idle slots, job still slow | Reader/DB/CPU or too few processor threads | Read/process/write durations, `TaskExecutor` |
| Enlarging pool raises API 429s | Downstream overload | Quotas/rate limiters, backoff |
| `TIME_WAIT`/sockets spike at job start | Creating new clients or poor reuse | Client bean scopes, idle TTL, connection closes |
| `leased` stays high after items finish | Response leak or hung threads | Thread dumps, response closing, network call stacks |
| Errors rise after API rolling deployment | Stale sockets/DNS/LB | TTL, validation, bounded retries |
| HTTP times out while business DB is locked | Holding DB transaction during slow HTTP call | Chunk boundaries/transaction isolation |
| Throughput drops when adding remote workers | Shared HTTP/DB quota saturated | Total pool across **the entire cluster**, not just per worker |

### Measurement Methodology

Within a load test, keep the **dataset and snapshot** identical. Adjust one parameter at a time:

1. 4 processor threads, pool per-route 4.
2. 8 threads, pool per-route still 4.
3. 8 threads, pool per-route 8.
4. 12 threads, pool per-route 12.
5. Hold threads/pool fixed, add worker processes.

Record **items/s, requests/s, pool pending, HTTP p95/p99, 429s, CPU, DB pool wait, memory, and valid side-effect counts**. If in step 3 HTTP throughput rises while DB write throughput stays flat, the bottleneck may have shifted to the writer/DB.

## 21. Circuit Breakers, Bulkheads, and Rate Limiting

A pool is a **connection-layer limit**, whereas production jobs often also need:

- **Bulkhead:** bounds concurrent business requests, especially when one worker calls multiple APIs.
- **Rate limiter:** keeps total requests/s under quota, potentially splitting budgets across processes.
- **Circuit breaker:** when upstream fails broadly, fails fast temporarily rather than tying up connections/threads.
- **Timeouts and retry budgets:** prevents a chunk from stretching indefinitely.
- **Backpressure:** avoids pulling excess items/chunks/messages when downstream is congested.

```mermaid
flowchart LR
    I["Item/Chunk"] --> R["Rate limit + bulkhead"]
    R --> C{"Circuit breaker allows?"}
    C -- No --> F["Fail/retry per batch policy"]
    C -- Yes --> P["HTTP connection pool"]
    P --> H["Upstream HTTP API"]
    H --> O{"Response?"}
    O -- "2xx" --> S["Business result"]
    O -- "429/503/timeout" --> T["Retry with backoff + budget"]
    T --> R
```

You do not need every mechanism enabled at once. If you cannot measure **which limit rejected a request**, stacked bulkheads can make errors hard to explain. Assign one primary retry layer, return consistent error codes to Spring Batch, and maintain a runbook distinguishing "API rejected load" from "client exhausted connections."

## 22. Controlling API Errors During Retry/Restart

When HTTP is called inside `ItemProcessor`, an error can roll back the chunk. After retries or restarts, an item may re-invoke the API, and some items get called **multiple times** even though the final business output is written only once.

For read-only APIs, consider:

1. If values must remain stable, query by **business snapshot/version** rather than always fetching "current rate."
2. Cache with appropriate TTL and keys, avoiding caching invalid responses.
3. Do not let a single-process cache act as the sole source of truth when the job restarts on a new process.
4. Measure responses/timeouts per status and retry rates.
5. Bound total retry duration so the job SLA is not breached.

For mutating APIs, require idempotency or outbox/reconciliation as in Section 15. Connection pooling reduces network latency; **it does not mean side-effect correctness is guaranteed**.

## 23. Data Safety and Security with a Shared HTTP Client

Sharing an HTTP client across threads is valid when the implementation is thread-safe, but **never share mutable per-request state**:

- Never store item A's bearer token, tenant ID, or request body in a shared mutable global field reused by item B.
- Attach headers per request; if token refresh is needed, use a properly synchronized provider.
- Configure TLS truststores/client certificates properly; never disable certificate verification to "fix pool errors."
- If the API returns PII, never log raw responses, bearer tokens, or query strings containing sensitive data.
- Cap response sizes/streaming to avoid loading huge payloads per item.
- Isolate clients/pools for upstreams with different **quotas, SLAs, auth, or failure domains** when isolation helps, trading off socket and connection overhead.
- Apply controlled timeouts, redirect policies, and proxy settings; prevent SSRF when host URLs come from untrusted input.

**Design tip:** configure the client's base URL from trusted configuration; items should supply only validated paths/queries, never letting raw CSV data choose the entire target host.

## 24. Common Configuration Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Creating `HttpClient` in `process()` | No socket reuse, rising TLS overhead and FDs | Use a singleton bean |
| Leaving `maxConnPerRoute` small | One API route stalls despite a large total pool | Size per-route to concurrency and quotas |
| Raising `maxConnTotal` without per-route | Hot route stays pending | Inspect `HttpRoute`/pool stats |
| Raising only the thread pool | Threads wait for leases, memory/transaction holds grow | Measure leased/pending and tune together |
| Making the pool too large | 429/503s, API overload | Quotas/rate limits/bulkheads |
| Missing lease timeout | Threads wait on pool too long | Finite `connectionRequestTimeout` |
| Treating response timeout as total deadline | Retries/redirects push calls over SLA | Separate overall deadline budget |
| Not closing response streams | `leased` climbs and slots never return | Close/consume responses cleanly |
| Closing the client after every chunk | Pool is destroyed, losing reuse | Close at application shutdown |
| Treating per-worker pool size as global | Actual sockets multiply across pods/JVMs | Calculate cluster budget |
| Unnecessarily using `@StepScope` for HTTP client | One pool per partition, exploding sockets | Singleton client; reader may be step-scoped |
| Unbounded HTTP + Batch + broker retries | Retry storm | One primary retry layer, backoff/jitter |
| Retrying POST with a new key every time | Duplicate side effects | Durable business idempotency key |
| Ignoring per-route metrics | Missing a single stalled route | Monitor total and hot routes |
| Pool idle TTL too short | TLS/connection churn | Align keep-alive with LB/server |
| Using `synchronized` to throttle cluster HTTP | Does not span multiple JVMs | Distributed quota/budget or rate limiter |

## 25. Lab: Properly Measuring Connection Pool Effectiveness

### Data and Environment

Prepare an isolated test environment:

- 10,000 invoices with unique IDs and known currencies.
- An HTTP mock server or upstream test endpoint supporting configurable **delays, 429, 503, connection resets, and idle closes**.
- A Spring Batch job with a GET processor as in Section 8 and a writer persisting results by invoice ID.
- Shared HTTP pool via singleton bean; `leased/available/pending` metrics enabled.
- Single or multiple worker processes, varying concurrency per scenario.

### Test Cases

1. **Reuse baseline:** run multiple requests on the same input; verify fewer TCP/TLS handshakes than HTTP calls and connection reuse when permitted by the server.
2. **Undersized pool:** set 8 caller threads, per-route 2, inject 500 ms latency; confirm `pending` or lease wait rises instead of the pool opening 8 connections.
3. **Matched pool:** raise per-route to 8, holding latency/quota constant; measure throughput increasing up to what upstream allows.
4. **API quota:** upstream allows only 4 concurrent requests; test pools of 8 and 16, observe 429/503s; add a bulkhead or rate limiter.
5. **Lease timeout:** hold two connections busy with overly slow requests; confirm the third request hits `connectionRequestTimeout` and fails cleanly.
6. **Server idle close:** mock LB closes idle sockets; wait past idle period, send new requests; measure resets/reconnects and validate/evict behavior.
7. **Response leak:** in test environment, intentionally omit closing low-level responses; observe `leased=max` and verify recovery after fixing code.
8. **Timeout retry:** upstream returns 503 then succeeds; verify attempt count matches budget without multiplication across retry layers.
9. **Mutating HTTP request:** simulate server completing POST while response is lost; retry with the same operation key and confirm no duplicate side effect.
10. **Remote worker scaling:** scale worker processes 1→2→4 keeping pool/worker fixed; measure total requests/s and downstream quota usage.
11. **Worker crash/restart:** kill a worker while requests are in-flight; verify no pool leaks in the new process and verify checkpoint/data idempotency.
12. **Long run/stress:** run for hours with realistic payloads and item counts; verify FDs/memory/leased/available do not grow unboundedly.

### Experiment Results Table

| Case | Workers | Threads/Worker | Per-Route Limit | HTTP p95 | Pool Pending p95 | 429/503 | Committed Items/s |
| --- | ---: | ---: | ---: | --- | --- | --- | --- |
| A: baseline | 1 | 2 | 2 | Measure | Measure | Measure | Measure |
| B: pool bottleneck | 1 | 8 | 2 | Measure | Measure | Measure | Measure |
| C: pool matched | 1 | 8 | 8 | Measure | Measure | Measure | Measure |
| D: scale out | 4 | 8 | 8 | Measure | Measure | Measure | Measure |

This is a **table template**, not an executed benchmark. Keep input, simulated API latency, resource quotas, and other bounds stable for fair comparisons.

### Correctness Invariants

```text
Input unique invoice IDs             = 10,000
Output unique invoice IDs            = 10,000
Missing business IDs                 = 0
Duplicate committed business effects = 0
Final job status                     = COMPLETED (when no intentional failure)
```

Pool tuning is considered successful only when **throughput increases without violating business invariants**. If the enrichment API returns time-varying values, snapshot inputs so outputs can be reconciled.

## 26. Runbook When a Job Hits HTTP Bottlenecks

**Step 1 — Scope the issue.** Identify `JobExecution`, step, worker pool, endpoint, and when throughput dropped. Simultaneously inspect CPU, DB pool, broker queues, and HTTP error rates.

**Step 2 — Read pool stats.** If `pending > 0` and `leased=max` continuously, pinpoint the hot route; inspect response latency, active requests, and leak indicators.

**Step 3 — Classify errors.** Lease timeouts differ from connect timeouts, HTTP 429 differs from 503, and DNS/TLS failures differ from application 5xx. Each demands a different action.

**Step 4 — Prevent retry storms.** Lower concurrency/rate if upstream is saturated; curb simultaneous redeliveries/retries. Do not blindly enlarge pools before knowing quotas.

**Step 5 — Fix the root cause.** For example, raise per-route if the pool is the genuine bottleneck; fix response leaks; tune TTL for stale sockets; request higher upstream quota if appropriate; optimize queries/jobs if the DB is the true bottleneck.

**Step 6 — Recover the batch.** Verify whether the execution is still running or failed; if restarting, preserve identifying job parameters/checkpoints and idempotency for side-effecting HTTP calls. Never manually edit `BATCH_*` metadata to force a rerun.

**Step 7 — Reconcile and document.** Compare business IDs, retries, before/after metrics, RTO, and changed resource limits; add matching failure-injection tests to your regression suite.

## 27. Self-Check Questions

**Question 1.** 16 processor threads concurrently call one HTTP route, while `maxConnPerRoute=4`. Are 16 HTTP connections active?

**Answer:** With Apache HttpClient classic HTTP/1.1 where one request uses one connection, typically at most 4 connections are active for that route. Remaining callers wait or time out in the pool; other constraints may keep the actual count even lower.

**Question 2.** `maxConnTotal=100` yet `maxConnPerRoute=5`, and the batch calls only one API host. Will increasing total to 200 resolve pending waits?

**Answer:** No, if the bottleneck is the per-route limit. Measure route stats and upstream limits before tuning.

**Question 3.** Why should you avoid creating a new `RestClient` and connection manager inside every `ItemProcessor.process()` call?

**Answer:** It prevents TCP/TLS reuse, creates extra sockets/FDs, raises latency, causes resource churn, and removes effective shared pool limits.

**Question 4.** How do `connectionRequestTimeout` and `connectTimeout` differ?

**Answer:** The first bounds time waiting to **borrow a connection from the pool**; the second bounds **establishing a new connection** per transport configuration.

**Question 5.** There are 8 worker processes, each with `maxConnPerRoute=20`. Can the cluster-wide connection quota be treated as just 20?

**Answer:** No. Each JVM has its own pool, so the cluster can open up to roughly 160 connections for that route, excluding other apps, if thread concurrency is high enough to use them.

**Question 6.** The API returns HTTP 429 after enlarging the pool. Should you keep increasing the pool?

**Answer:** Usually no. 429 indicates an upstream rate/quota limit; reduce in-flight/rate, honor `Retry-After`, and apply backoff.

**Question 7.** The pool stays at `leased=max`, yet upstream reports very few active requests. What is a likely suspect?

**Answer:** Unclosed response streams, hung HTTP calls, or a lifecycle bug holding connections without returning them to the pool. Inspect thread dumps and response closing.

**Question 8.** After a payment POST, the worker times out even though the server committed. Does retrying with a fresh random UUID guarantee avoiding double payment?

**Answer:** No. You need a **stable idempotency key per logical operation**, and upstream must enforce the deduplication contract.

**Question 9.** Should `@StepScope` be used on the HTTP client pool so each partition gets its own connections?

**Answer:** Not by default. A shared singleton pool is normally appropriate and reduces socket overhead; `@StepScope` is for `StepExecution`-stateful components like readers. Split pools only when deliberately isolating quotas, auth, or failure domains.

**Question 10.** Does a larger pool always increase batch throughput?

**Answer:** No. When the bottleneck is the remote API, DB, CPU, rate limit, or thread count, enlarging the pool only wastes connections or increases errors. Measure before and after on the same workload.

## 28. References

- [Spring Batch — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): multi-threaded steps, partitioning, remote processing, and thread-safety requirements.
- [Spring Batch — Chunk-oriented Processing](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing.html): transaction/chunk lifecycle when processors invoke HTTP.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): `RestClient`, request factories, `WebClient`, and thread-safety characteristics.
- [Spring Framework 6.2 — HttpComponentsClientHttpRequestFactory API](https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/http/client/HttpComponentsClientHttpRequestFactory.html): integrating Apache HttpComponents 5 with `RestClient`/`RestTemplate`.
- [Apache HttpComponents 5 — Connection Management](https://hc.apache.org/httpcomponents-client-5.6.x/connection-management.html): classic vs. async pools, per-route/total, lifecycle.
- [Apache HttpClient 5 — PoolingHttpClientConnectionManagerBuilder API](https://hc.apache.org/components/httpcomponents-client-5.4.x/5.4.4/httpclient5/apidocs/org/apache/hc/client5/http/impl/io/PoolingHttpClientConnectionManagerBuilder.html): `setMaxConnTotal`, `setMaxConnPerRoute`, and manager configuration.
- [Apache HttpClient 5 — ConnectionConfig.Builder API](https://hc.apache.org/httpcomponents-client-5.6.x/5.6/httpclient5/apidocs/org/apache/hc/client5/http/config/ConnectionConfig.Builder.html): connect, socket, TTL, and validate-after-inactivity.
- [Apache HttpClient 5 — RequestConfig.Builder API](https://hc.apache.org/httpcomponents-client-5.6.x/5.6/httpclient5/apidocs/org/apache/hc/client5/http/config/RequestConfig.Builder.html): lease timeout and response timeout.

**Remember:** An **HTTP client connection pool** is a **connection-layer limit inside a single client/process**, not a job limit, thread limit, or cluster-wide HTTP quota. To scale Spring Batch safely, **reuse a singleton HTTP client, set bounded per-route/total capacities and finite timeouts, monitor leased/available/pending, sum concurrency across all workers, control retries/rates/bulkheads, release responses cleanly, and preserve idempotency for HTTP side effects**. Optimization succeeds when the job runs faster while final data has **zero missing and zero duplicate records**.
