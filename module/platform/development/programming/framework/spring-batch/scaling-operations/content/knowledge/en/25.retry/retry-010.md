# Limiting Retries to Prevent Request Storms

## 1. Context: Retries Can Make Incidents Worse

In the **Retry** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module, we study how to operate Spring Batch at scale with multi-threaded steps, parallel steps, partitioning, and distributed workers. Retry is an essential tool when an API, database, or broker hits a transient failure. Yet if many workers retry immediately together, **retries can turn a minor blip into a request storm (retry storm)**.

For example, a job normalizing 4 million transactions calls a risk-lookup API. Normally the API replies in 200 ms. When the API becomes overloaded, 80% of requests receive HTTP 503, each worker retries three more times with no pause, and the broker also redelivers chunks when replies slow down. Right when the API needs load shedding to recover, generated traffic spikes sharply. Typical consequences:

- HTTP 429/503s rise continuously, P99 latency degrades, and more requests time out.
- Threads, connection pools, queues, and transactions stay pinned; useful throughput drops.
- The manager sees slow workers, times out, and re-dispatches work, spawning competing attempts.
- The database writes more `StepExecution` metadata, rollbacks, and retries, escalating lock contention.
- Workers crash from heap exhaustion or queued tasks, causing the broker to keep redelivering.
- When the API processed a POST yet the client lost the response, retries can also **produce duplicate side effects**.

**Limiting retries** is not merely setting `retryLimit(3)`. A reliable design must coordinate **attempt counts, timeouts, backoff intervals, total deadlines, concurrency levels, request rates, error classification, and idempotency** across multiple layers.

### Learning Objectives

After this lesson, you will be able to:

1. Explain retry storm mechanics and how requests amplify across layers.
2. Distinguish retries across items, chunks, HTTP clients, message delivery, step restarts, and job restarts.
3. Use `retryLimit`, `BackOffPolicy`, and exception classification in Spring Batch 5.x.
4. Apply exponential backoff with jitter, enforce total time budgets, and honor `Retry-After`.
5. Coordinate concurrency limits, rate limiting, circuit breakers, bulkheads, and backpressure.
6. Design safe retries for HTTP APIs, JDBC, remote chunking, and remote partitioning.
7. Ensure retries never create duplicate side effects or corrupt checkpoints.
8. Measure retry amplification, retry rates, queue age, downstream saturation, and recovery time.
9. Plan chaos/fault-injection tests to verify the system **recovers instead of sustaining a request storm**.

> **Principle:** Retry helps only when errors are likely to resolve on their own and another try has an explicit **budget, delay, and safety contract**. When downstream is overloaded, unbounded retries are simply **self-inflicted load amplification**.

## 2. Mechanics of a Retry Storm

### 2.1. Herd Effect When Many Workers Retry Together

```mermaid
flowchart TD
    M["Manager dispatches 16 partitions"] --> W["64 concurrent worker requests"]
    W --> API[("Downstream API<br/>finite QPS capacity")]
    API --> E["HTTP 429 / 503 / timeout"]
    E --> IMM["All retry immediately"]
    IMM --> LOAD["Load rises, queues grow,<br/>P99 climbs"]
    LOAD --> E
    E --> TIME["Manager timeout / broker redelivery"]
    TIME --> W
```

If all workers receive 503 at the same moment and all sleep for exactly 1 second, they wake up **in lockstep** one second later. This is *synchronized retries* or the *thundering herd* problem. Backoff without jitter can still produce repeating traffic spikes.

### 2.2. Retry Storms Can Happen Even When Each Layer "Only Tries a Few Times"

Suppose:

- Spring Batch fault-tolerant step allows up to 3 attempts for a logical operation.
- The internal HTTP client also tries up to 2 attempts.
- The broker can redeliver the same unit of work up to 4 deliveries per policy.

If all these layers nest on one item, HTTP call counts **can approach**:

\[
A_{\max}=3\times 2\times 4=24
\]

for **one logical item** during a prolonged outage. This is an **illustrative worst-case model**, not a formula Spring Batch guarantees automatically. In reality, brokers typically redeliver chunks/requests rather than one exact item, and not every failure triggers every layer.

With 64 items executing concurrently, the illustrative worst case could emit:

\[
64\times24=1536\text{ HTTP attempts}
\]

while only 64 logical requests actually needed service. High attempt counts alone do not directly dictate QPS since timeouts/backoff and execution times matter; however, they prove **you must never treat per-layer retry budgets as independent**.

**Solution:** designate a single layer to orchestrate retries for a specific error, suppress "hidden" retries in other layers, and enforce an **overall budget** per operation/job/downstream.

### 2.3. Three Common Storm Patterns

| Pattern | Mechanism | Symptom |
| --- | --- | --- |
| **Immediate retry storm** | 503/timeout followed by zero-wait retry | RPS surges, downstream overloads further |
| **Synchronized retry storm** | Everyone uses identical deterministic backoff | Periodic RPS spikes at 1 s, 2 s, 4 s |
| **Nested retry storm** | Item retry + SDK retry + broker redelivery + job restart | Severe amplification, hard to trace one logical request |

Additionally, a redeploy restarting thousands of workers simultaneously can trigger a *recovery storm* even when per-worker retry logic is sensibly bounded.

## 3. Which Errors Deserve Retries and Which Must Fail?

Retry policies must be based on **error recoverability**, not merely whether an exception extends `RuntimeException`.

| Situation | Retry? | Limits and Conditions |
| --- | --- | --- |
| Temporary downstream HTTP 503/502 | Usually yes | Bounded backoff, timeouts, circuit breaker; honor server hints |
| HTTP 429 Too Many Requests | Conditionally | Honor `Retry-After`, shared quota, and deadline |
| HTTP connect/read timeout | Conditionally | Auto-retry side effects only if idempotent/keyed or status known |
| JDBC deadlock victim | Usually yes | Retry rolled-back transaction with limits; measure DB contention |
| JDBC connection pool timeout | Cautiously | May indicate local saturation; adding retries can worsen congestion |
| HTTP 400/422 validation | Usually no | Fix data or quarantine per policy |
| HTTP 401/403 | Usually no | Fix config/permissions; immediate retries do not help |
| Resource not found 404 | API-dependent | Retry only if eventual consistency is explicitly contracted |
| Bad payload/schema/serialization | Not by default | Fail or DLQ/quarantine; avoid poison loops |
| `NullPointerException` bug | No | Fail step and fix code |
| Worker JVM/process crash | Not an in-process retry | Recover via `JobRepository` and ownership |
| Broker misses ACK | May redeliver | Consumer business effects must be idempotent |
| HTTP POST processed by server, response lost | **Never retry blindly** | Stable idempotency key or effect status lookup |

**Never use `.retry(Exception.class)`** as a "catch-all against any error." Nor should you use `.skip(Exception.class)`: skipping infrastructure failures can mark a job `COMPLETED` with missing data.

### 3.1. Retryable Does Not Mean Safe-to-Retry

A timeout can occur **after the server has already committed the effect**:

```mermaid
sequenceDiagram
    participant W as Worker
    participant API as Payment API
    participant DB as API Database
    W->>API: POST charge(invoice=123)
    API->>DB: Write transaction
    DB-->>API: COMMIT OK
    Note over W,API: Response lost / client read timeout
    W->>W: Sees timeout (outcome unknown)
    W->>API: POST charge(invoice=123) a 2nd time?
    Note over API,DB: Risk of double-charging without dedup
```

For side-effecting APIs, require **server-enforced idempotency keys**, a `GET status`/lookup by business key, or a reconciliation workflow. Never treat an HTTP timeout as proof the server did nothing.

## 4. Retry Layers in a Spring Batch Architecture

| Layer | Retried Unit | Coordinator | Consequence If Unbounded |
| --- | --- | --- | --- |
| **HTTP SDK/client** | Single HTTP request | HTTP library/custom interceptor | Hidden amplification inside each item |
| **Spring Batch fault-tolerant step** | Read/process/write failures of chunk/item per policy | `FaultTolerantStepBuilder`/Spring Retry | Ties up workers/transactions, retries many items |
| **Database driver/pool** | Connect/query | Driver/pool/database | Long waits, connection pool exhaustion |
| **Message broker** | Message/chunk/partition request | ACK/nack, retry topic, delivery policy | Redelivery storms, duplicate side effects |
| **Remote worker handler** | Single chunk/step request | Handler/consumer service | Checkpoint/ownership contention |
| **Spring Batch job restart** | `JobExecution` for same `JobInstance` | Job operator/scheduler | Chunk replays, job storms if scheduler re-launches rapidly |
| **Process/orchestrator restart** | JVM/container | Kubernetes/systemd/process supervisor | Cold-start storms, mass request bursts |

### 4.1. In-Chunk Retries Differ from Message Replays

In a Spring Batch chunk step, when read/process/write fails, the framework can roll back and re-execute part of the work according to `retry` and `skip`. In remote chunking, the broker can redeliver **an entire chunk** after a worker already committed some side effects. These two **do not share a single automatic retry counter** unless explicitly designed by the application.

A `retryLimit(3)` on a worker does not make the broker stop redelivering after three tries. A `maxRedeliveries=5` on the broker does not cap internal HTTP client attempts while the worker processes each delivery. Define an end-to-end policy and measure **physical attempts per logical business effect key**.

### 4.2. Time-Based vs. Count-Based Retry Budgets

Coordinate three budgets:

1. **Attempt budget:** max tries per failure/item/logical request.
2. **Elapsed-time budget:** measured from the first try, how much deadline remains for retries to remain useful.
3. **Capacity budget:** max concurrent requests and max requests/second toward a downstream dependency.

For instance, a business partition must finish in 15 minutes. If an item is already at 14 minutes 55 seconds, scheduling three more retries with 4-second delays **no longer fits the deadline**; the worker should fail/escalate per policy instead of drifting past SLA.

## 5. Calculating Retry Budgets and Request Amplification

Let:

- `L`: number of layers capable of retrying the same logical request.
- `a_i`: max attempts at layer `i` (including initial attempt).
- `C`: number of logical requests **actively executing concurrently**.

Theoretical amplification cap when layers genuinely nest:

\[
A_{\max}=\prod_{i=1}^{L}a_i,\qquad
N_{\text{attempt, peak-window}}\lesssim C A_{\max}.
\]

Here `\lesssim` describes **cumulative attempts over a window long enough for all tries**, not instantaneous QPS. Backoff, timeouts, queues, cancellations, and failure modes determine real numbers.

### 5.1. Quantitative Example

A cluster has:

| Component | Illustrative Value |
| --- | ---: |
| Worker JVMs | 16 |
| Concurrent chunk/HTTP calls per JVM | 4 |
| Total in-flight logical HTTP calls | 64 |
| Spring Batch max attempts | 3 |
| HTTP SDK max attempts | 2 |
| Broker max deliveries of same chunk | 4 |
| Worst-case amplification per logical item | 24 |

Instead of letting all three layers retry, you can:

- Set SDK max attempts = 1 for operations orchestrated by Spring Batch.
- Use Spring Batch max attempts = 3 with backoff/jitter.
- Bound broker deliveries to transport failures and route to DLQ/escalation on repeat errors.
- Enforce a **global rate limit** and avoid re-dispatching partitions while workers may still be alive.

Choosing 3 worker attempts and 2 broker deliveries drops the illustrative upper bound to 6 per logical item (when both layers fire). Even so, 6 can still be too high for non-idempotent POSTs or a downed downstream service.

### 5.2. System-Wide Retry Budget

A downstream service has a 500 RPS quota for the whole cluster. If the batch already sends 400 initial requests/second, headroom is only 100 RPS (assuming cleanly split quota). Adding 200 RPS of retries will **exceed the quota**, even if each worker retries at most twice.

Manage a **global permit/token bucket** per service/tenant/API operation when multiple JVMs call together. `Semaphore(4)` on each worker only limits **in-flight concurrency** for that worker; it **does not enforce 500 RPS across the cluster**.

## 6. Backoff with Jitter: Flattening Synchronized Peaks

### 6.1. Exponential Backoff

A basic delay progression:

\[
d_k=\min(d_{\max},d_0\times 2^k),
\]

where `k=0` is the wait before the first retry, `d_0` might be 200 ms, and `d_{\max}` is 8 seconds.

| Retry Number | Delay Without Jitter |
| ---: | ---: |
| 1 | 200 ms |
| 2 | 400 ms |
| 3 | 800 ms |
| 4 | 1,600 ms |
| 5 | 3,200 ms |
| 6 onward | Capped at 8,000 ms |

Actual request duration also includes **connect timeouts, read timeouts, retry processing, queue/pool waits, and GC pauses**. Never sum delays alone to claim total retry duration.

### 6.2. Full Jitter

A variant that uniformly spreads retry timing:

\[
d_k^{\text{full-jitter}}
\sim U\left(0,\min(d_{\max},d_0\,2^k)\right).
\]

Full jitter can pick very small delays, even near 0; if an API requires a minimum pause, enforce a floor or honor `Retry-After`. Multiple jitter strategies exist (equal jitter, decorrelated jitter, exponential random multiplier); **they are not identical**.

```mermaid
flowchart TD
    subgraph NO["Retries with fixed delay"]
        F0["A, B, C all receive 503"] --> F1["All wait 1 second"]
        F1 --> F2["A, B, C retry simultaneously"]
    end
    subgraph YES["Retries with jitter"]
        J0["A, B, C all receive 503"] --> JA["A retries after 0.7 s"]
        J0 --> JB["B retries after 1.1 s"]
        J0 --> JC["C retries after 1.6 s"]
    end
```

The diagram only visualizes **spreading out retry timestamps**. In real implementations, random delays must be generated independently per request or worker attempt, paired with caps/deadlines and tracked in metrics.

### 6.3. Why Never Sleep Indefinitely Inside a Worker?

If `ItemProcessor` calls an API inside a chunk transaction and total backoff spans 30–60 seconds, the transaction may hold database resources while the worker merely waits. With 64 workers doing the same:

- JDBC connections may remain pinned or exhaust pools, depending on how transactions/readers use connections.
- Database locks can stay held if SQL writes already ran in the transaction.
- The task executor loses slots for other work.
- The manager assumes the job is hung because `StepExecution` has no fresh checkpoints.

For slow HTTP I/O workloads, consider **separating fetch/enrichment from write transactions**, staging/outboxes, or splitting steps into stages so retries never pin business transactions too long. When keeping chunk fault tolerance, inspect **transaction span** and how clients/backoffs are invoked in your implementation.

## 7. Retry-After, 429, and Deadline Limits

HTTP `429 Too Many Requests` may carry `Retry-After`, specifying seconds to wait or an HTTP date. Not every server sends this header, and clients should never blindly trust absurdly distant dates or invalid values.

A sound policy:

1. If the response is 429/503 with a valid `Retry-After`, treat it as a **minimum hint** per API contract.
2. Compare against **remaining deadline**; if you cannot wait that long, fail/defer rather than retrying early and violating quota.
3. Enforce an operational cap, though capping does not grant permission to **ignore server guidance** and send earlier.
4. If no header is present, apply exponential backoff + jitter.
5. A shared rate limiter still governs permit issuance even after `Retry-After` expires.

### 7.1. Cases to Handle Explicitly

| Response | Suggested Handling |
| --- | --- |
| 429 with `Retry-After: 10` | Do not retry before ~10 seconds, if deadline permits |
| 429 with HTTP date | Convert per clock/clock-skew policy, bounded by deadline |
| 503 without header | Backoff + jitter, bounded retries |
| Repeated 503 after N attempts | Open circuit / stop per policy; do not loop |
| 401 from all workers | Fail/escalate; likely bad credentials |
| 400 validation on same item | Quarantine/skip per policy; no retry |

**A standard exponential `BackOffPolicy` does not automatically read and enforce `Retry-After`.** If the API requires honoring that header, build a custom wrapper/exception classifier/handler or integrate a suitable resilience library and test it explicitly.

## 8. Spring Batch 5.x: Bounded Retry Configuration

Spring Batch configures fault tolerance on chunk-oriented steps via `FaultTolerantStepBuilder`. The example below uses **Java 17+, Spring Batch 5.x**, an `ItemReader` reading invoices, an `ItemProcessor` calling a lookup API (with no business side effects), and an `ItemWriter` writing to the database.

### 8.1. Start with a Narrow Exception Policy

Illustrative exception types:

- `ResourceAccessException`: Spring Web HTTP transport failure; inspect specific causes.
- `HttpServerErrorException.ServiceUnavailable`: HTTP 503.
- `HttpClientErrorException.TooManyRequests`: HTTP 429; also inspect `Retry-After`.

Never configure `retry(Exception.class)`, as it will retry validation errors, authorization errors, or bugs that never self-resolve.

### 8.2. Bounded BackOffPolicy

```java
import org.springframework.context.annotation.Bean;
import org.springframework.retry.backoff.BackOffPolicy;
import org.springframework.retry.backoff.ExponentialRandomBackOffPolicy;

@Bean
BackOffPolicy riskRetryBackoff() {
    ExponentialRandomBackOffPolicy backoff =
        new ExponentialRandomBackOffPolicy();
    backoff.setInitialInterval(250);   // milliseconds
    backoff.setMultiplier(2.0);
    backoff.setMaxInterval(4_000);      // cap 4 seconds
    return backoff;
}
```

`ExponentialRandomBackOffPolicy` applies randomness in its multiplier; **do not claim it is identical to the full jitter formula** in section 6. If your system has strict jitter or `Retry-After` requirements, test the delay distribution and pick or customize the policy accordingly.

### 8.3. Chunk Step with retryLimit

```java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemReader;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.ItemWriter;
import org.springframework.context.annotation.Bean;
import org.springframework.retry.backoff.BackOffPolicy;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.web.client.HttpClientErrorException;
import org.springframework.web.client.HttpServerErrorException;
import org.springframework.web.client.ResourceAccessException;

@Bean
Step riskEnrichmentWorker(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        ItemReader<Invoice> invoiceReader,
        ItemProcessor<Invoice, ScoredInvoice> riskProcessor,
        ItemWriter<ScoredInvoice> invoiceWriter,
        BackOffPolicy riskRetryBackoff) {

    return new StepBuilder("riskEnrichmentWorker", jobRepository)
        .<Invoice, ScoredInvoice>chunk(100, transactionManager)
        .reader(invoiceReader)
        .processor(riskProcessor)
        .writer(invoiceWriter)
        .faultTolerant()
        .retry(ResourceAccessException.class)
        .retry(HttpServerErrorException.ServiceUnavailable.class)
        .retry(HttpClientErrorException.TooManyRequests.class)
        .retryLimit(3)
        .backOffPolicy(riskRetryBackoff)
        .build();
}
```

In Spring Batch/Spring Retry 5.x under standard policies, `retryLimit(3)` grants **at most three attempts for the retried operation, including the initial attempt**, not three extra retries after the first failure. However, observed invocations of `ItemProcessor` or `ItemWriter` across **an entire chunk** can differ due to rollbacks, stateful retries, item filtering, and transaction reprocessing. **Measure and test directly** rather than multiplying `retryLimit` naively to claim exact method invocation counts.

`Invoice`/`ScoredInvoice` types and reader/processor/writer beans are application DTOs/business services; the snippet illustrates **step configuration**, not a self-running program without datasource, job, metadata schema, and matching beans.

### 8.4. Do Not Auto-Skip When Retries Exhaust

The example above **omits `skip(...)`**, because skipping unscored invoices during an API overload can violate business contracts. When attempts exhaust, the matching exception fails the step so it can restart after downstream recovers.

If business rules genuinely allow "risk score unavailable":

1. Define a meaningful fallback state and auditing mechanism.
2. Never conflate **temporary unavailability** with **invalid input**.
3. Use a dedicated replay step/queue for items needing backfill, or persist a durable `PENDING_SCORE` outcome.
4. Publish data only when a quality gate approves; never equate `COMPLETED` automatically with "every score present."

In particular, **never toss in `noRollback(...)` or `skip(...)` casually** to avoid job failures without understanding business write atomicity and checkpoints.

## 9. HTTP Timeouts: Cap Each Attempt Before Counting Retries

If a single attempt can wait forever, `retryLimit(3)` is practically useless: the worker never even reaches retry number two.

### 9.1. RestClient with Connect/Read Timeouts

Spring Framework 6.1+ example:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

@Bean
RestClient riskRestClient() {
    SimpleClientHttpRequestFactory factory =
        new SimpleClientHttpRequestFactory();
    factory.setConnectTimeout(1_500);
    factory.setReadTimeout(3_000);

    return RestClient.builder()
        .baseUrl("https://risk.example.internal")
        .requestFactory(factory)
        .build();
}
```

The URL here is an **illustrative** internal endpoint, not a real service. `SimpleClientHttpRequestFactory` demonstrates simple timeouts; production systems may use Apache HttpClient, JDK HttpClient, or another client supporting connection pooling, request deadlines, TLS, and tracing.

**Distinguish clearly**:

- **Connect timeout:** connection setup took too long.
- **Read/response timeout:** waiting for data/response took too long per client semantics.
- **Pool acquisition timeout:** waiting to borrow a connection from the pool.
- **Overall request deadline:** total duration a request is allowed to run, which not every client exposes with identical semantics.
- **Retry budget deadline:** total duration across **all attempts + backoff**.

A 3-second read timeout **does not guarantee an item finishes in 3 seconds**. Across three attempts, pauses between attempts, and pool waits, one item can exceed 9 seconds even excluding processing/DB commits.

### 9.2. Illustrative Processor Calling the API

```java
import java.math.BigDecimal;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.context.annotation.Bean;
import org.springframework.web.client.RestClient;

record Invoice(long id, BigDecimal amount) {}
record RiskResponse(String grade) {}
record ScoredInvoice(long id, BigDecimal amount, String grade) {}

@Bean
ItemProcessor<Invoice, ScoredInvoice> riskProcessor(
        RestClient riskRestClient) {

    return invoice -> {
        RiskResponse response = riskRestClient.get()
            .uri("/scores/{invoiceId}", invoice.id())
            .retrieve()
            .body(RiskResponse.class);

        if (response == null || response.grade() == null) {
            throw new IllegalStateException(
                "Risk API returned invalid response schema");
        }
        return new ScoredInvoice(
            invoice.id(), invoice.amount(), response.grade());
    };
}
```

This is a **read-only GET** under the assumed API contract, making retries simpler than side-effecting POSTs. Even so, GETs still consume quota/cost and may face cache/consistency issues if server data mutates over time. `IllegalStateException` for invalid schemas **is not in the step's retry list**.

### 9.3. HTTP 429 and 503 Are Not Identical

`RestClient.retrieve()` throws exceptions for 4xx/5xx statuses. The Spring Batch config in section 8 permits retrying both 429 and 503; however, its generic backoff **does not honor `Retry-After`**. For strictly quota-enforced APIs, handle status/headers at the client or retry-coordinator layer with a global limiter and deadline.

If downstream enforces per-tenant quotas, never lump all tenants into one global bucket if doing so lets tenant A exceed quota or starves tenant B; key quotas per contract (service, endpoint, tenant, operation).

## 10. Concurrency Limits, Rate Limits, Bulkheads, and Backpressure

Increasing retry delays is not enough if hundreds of workers still send 1,000 new requests/second.

### 10.1. Limiting Concurrency

With local partitioning:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.core.task.TaskExecutor;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Bean
TaskExecutor boundedPartitionExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(4);
    executor.setQueueCapacity(12);
    executor.setThreadNamePrefix("risk-worker-");
    executor.initialize();
    return executor;
}
```

If each worker `StepExecution` runs sequentially, this executor permits at most four concurrent worker tasks in one JVM. **It does not mean at most four HTTP requests across the whole cluster**: with 12 such JVMs, roughly 48 worker tasks can run concurrently (before counting async/concurrent clients inside each worker).

`gridSize` is a partition count hint passed to `Partitioner`; it is **not a QPS limiter**, does not replace executor pools, and does not guarantee concurrent task counts.

### 10.2. Semaphore vs. Token Bucket

| Mechanism | Limits | Example | Does Not Guarantee |
| --- | --- | --- | --- |
| `Semaphore(8)` | At most 8 **in-flight** requests | Prevents excessive open API connections | 8 requests/second |
| Token bucket 100 tokens/s | Average rate + burst capacity | 100 RPS quota | Max 100 concurrent calls |
| Bounded queue | Queued tasks/requests | Prevents unbounded queue growth | Downstream RPS |
| Circuit breaker | Halts calls past error threshold | API returning mass 503s | Replacement for rate limits |
| Per-endpoint bulkhead | Isolates resources per dependency | Slow risk API does not starve payment DB | Idempotency |

An ultra-fast request finishing in 10 ms allows `Semaphore(8)` to sustain **hundreds of requests/second**, not 8 RPS. Conversely, a 100 RPS token bucket can issue permits rapidly while 1,000 requests hang waiting for responses if no concurrency cap exists.

### 10.3. Cluster-Wide Rate Limits

In remote partitioning, each worker JVM has its own semaphore. If an API enforces **200 RPS cluster-wide**, quotas must be enforced where all workers can be coordinated, such as:

- An API gateway/service mesh with shared quotas.
- A distributed token bucket/lease on Redis or an equally reliable system.
- A centralized permit issuer with bounded batch prefetching and coordinator failure handling.
- Static quota allocation across worker pools/tenants if topology is fixed and simplicity is desired.

A typical rate limiter key looks like:

```text
downstream = risk-service
operation  = GET /scores/{id}
tenant     = vendor-A
quota      = 200 req/s across the deployment
```

**Never use a non-atomic Redis `GET` followed by `SET` counter** to coordinate hundreds of workers. When using Lua/transactions or a distributed limiter library, test races, clock drift, TTLs, failure modes, and how the limiter behaves when Redis is unavailable.

### 10.4. Rate Limiting Before Retrying

Sensible order of checks:

```text
Reader -> validate item
       -> deadline and retry tokens remaining?
       -> circuit breaker permits call?
       -> acquire global rate-limit permit
       -> acquire local concurrency permit / HTTP connection
       -> call downstream with per-attempt timeout
       -> success / bounded retry + backoff
       -> write business result / controlled fail
```

Avoid holding connections or DB locks long while waiting for permits whenever design permits. If the limiter cannot grant a permit within the deadline, **defer/fail per contract** rather than bypassing the limiter to "save the job."

### 10.5. Backpressure Between Manager and Workers

A manager with 100,000 pending chunks should not publish all of them immediately if workers can only handle 20 in-flight chunks. Depending on topology:

- **Remote chunking:** cap outstanding chunks, consumer prefetch, queue depth, and broker TTL/DLQ. Without manager backpressure, backlogs grow and reply timeouts trigger extra redeliveries.
- **Remote partitioning:** cap active workers/partitions; as broker backlogs rise, throttle dispatch and worker concurrency. Each partition processes many chunks; do not confuse message count with item count.
- **Local partitioning:** use bounded executor queues and monitor saturation; never hide congestion inside unbounded queues.

Backpressure means **slowing work production before systems fill up**, not merely raising timeouts to tolerate bigger queues.

## 11. Circuit Breakers and Bulkheads Do Not Replace Retry Budgets

A circuit breaker transitions across three logical states:

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Errors/failure rate exceed threshold
    OPEN --> HALF_OPEN: Wait timer expires
    HALF_OPEN --> CLOSED: Sufficient probe calls succeed
    HALF_OPEN --> OPEN: Probe fails
```

When the circuit is `OPEN`, workers should **stop sending real requests** downstream for a cooldown window. However:

- If every worker keeps its own local circuit, hundreds of workers can go half-open together and cause a **probe storm**.
- Limit half-open probes cluster-wide or add proper jitter/coordination.
- An open circuit does not finish chunks/checkpoints automatically; steps must retry/defer/fail per policy.
- Circuit breakers do not prevent duplicate business effects from message replays.
- Never "retry" a `CallNotPermittedException` repeatedly right away: the circuit explicitly told you to stop calling.

**Bulkheads** isolate resources per dependency: if the scoring API stalls, it must not exhaust connections/threads needed by `JobRepository`, broker ACKs, or database writers. In Java, use separate thread pools/semaphores for HTTP calls, separate listener containers, proper JDBC pool sizing, and bounded queues.

## 12. Retries and Transactions: Avoid Holding Locks Too Long

### 12.1. Chunk Transactions Can Wrap I/O

In a typical chunk step, the framework manages chunk-level transactions. If `ItemProcessor` calls HTTP and backs off, depending on reader/writer/transaction manager wiring, the transaction may stay open. When many partitions retry concurrently, connection pools/DB locks can become a bigger bottleneck than the original API failure.

Measure:

- Chunk transaction duration P95/P99.
- Active/pending JDBC connections, lock waits, deadlocks, and timeouts.
- HTTP latency/connection pool waits and backoff time.
- `COMMIT_COUNT`/`ROLLBACK_COUNT` and intervals between checkpoints.

When HTTP work is independent of business transactions, splitting stages into **fetch/enrich → staging → validate/write** avoids pinning transactions during slow I/O. Ensure staging preserves idempotency and source identity on restarts.

### 12.2. A JDBC Error Requires Retrying the Whole Transaction

Suppose a writer runs:

```sql
BEGIN;
INSERT INTO item_dedup(effect_key) VALUES (:key)
    ON CONFLICT DO NOTHING;
UPDATE account_balance SET balance = balance + :amount
WHERE account_id = :accountId;
COMMIT;
```

**This is only a structural sketch and is unsafe as written** because `UPDATE` still runs even when the dedup `INSERT` conflicts. A correct implementation **runs `UPDATE` only when the ledger `INSERT` succeeds**, both inside the same transaction. On a database deadlock, retry must replay the **entire** transaction—not merely resend the `UPDATE` after the transaction rolled back.

### 12.3. Retries Do Not Automatically Guarantee Exactly-Once Effects

| Failure Window | What Can Happen | Safeguard Needed |
| --- | --- | --- |
| HTTP timeout before reaching server | No side effect occurred | Bounded retry |
| HTTP timeout after server commit | Side effect occurred, client unaware | Server-side idempotency key / status lookup |
| JDBC deadlock before commit | Transaction rolled back | Retry transaction, same effect key |
| Business DB commits, `JobRepository` metadata missed due to separate datasource | Replays chunk even though effect exists | Item ledger/unique key and reconciliation |
| Worker commits DB, reply lost | Broker may redeliver | Idempotent consumer + reply correlation |
| Manager times out while remote worker is still alive | Two attempts may race | Claim/lease/fencing and stop/recovery |

In multi-chunk batches, a **partition-level key** does not replace an item-level business key. If a partition commits 40 of 100 chunks and crashes, replays may re-execute committed chunks; every effect needs idempotency or tightly coupled checkpoints+transactions.

## 13. Retry Budgets by Error Source and Layer Ownership

To avoid "everyone retries everything," operational docs should specify **which layer owns retrying which failure**.

| Failure | Primary Owning Layer | What Other Layers Should Do |
| --- | --- | --- |
| Transient HTTP 503 during item processing | Worker retry coordinator / Spring Batch | HTTP SDK must not silently retry N extra times |
| Per-tenant HTTP 429 | Global rate limiter + worker policy | Broker must not immediately redeliver same chunk |
| JDBC deadlock in writer | Chunk transaction / Spring Batch | Do not add unbounded retries in underlying DAO |
| Broker consumer lost before ACK | Broker delivery + consumer idempotency | Manager must not spawn parallel partition attempts |
| Worker JVM crash | Process supervisor + Batch recovery | Do not equate process restart with `JobInstance` restart |
| Manager reply timeout | Remote handler/runbook | Verify worker/repository/commits before re-dispatching |
| Business validation failure | Validator/quarantine policy | Never burn network/HTTP retries |
| Prolonged API outage | Circuit breaker + job scheduler | Pause/defer job cleanly; avoid launch storms |

A sample budget policy:

```text
Logical operation: risk-lookup(invoiceId)
  total wall-clock deadline : 15 seconds
  HTTP SDK max attempts     : 1
  Spring Batch max attempts : 3 (including initial try)
  per-attempt HTTP timeout  : connect 1.5s, read 3s
  backoff                   : exponential random, 250ms..4s
  global quota              : 200 RPS
  concurrent calls          : 48 across cluster
  broker redelivery         : for transport failures, bounded
  outage action             : fail/defer step, do not drop invoice
```

**These numbers are examples, not guarantees enforced automatically by the code in sections 8–10.** To enforce a real 15-second deadline, implement a **deadline coordinator** or elapsed-time-aware policies; `retryLimit` and `BackOffPolicy` alone are insufficient.

## 14. Remote Partitioning: Retries Must Never Create Two Concurrent Writers

In **remote partitioning**, the manager `PartitionStep` creates worker `StepExecution`s, dispatches execution requests over middleware, and gathers results via `PartitionHandler`. When a worker fails to reply or misses heartbeats, the manager may not know whether the worker stopped or is still writing.

### 14.1. Dangerous Scenario

```mermaid
sequenceDiagram
    participant M as Manager
    participant Q as Broker
    participant A as Worker A
    participant B as Worker B
    participant DB as Business DB
    M->>Q: Dispatch partition P
    Q->>A: Deliver P
    A->>DB: Commit chunks 1..10
    Note over A,M: Slow reply / lost heartbeat
    M->>M: Timeout; assumes A died
    M->>Q: Re-dispatch P
    Q->>B: Deliver P
    A->>DB: May still write chunk 11
    B->>DB: May write chunks 1..11
    Note over DB: Risk of duplicates / conflicts
```

**Retrying an old `StepExecutionRequest` is not automatically equivalent to a valid Spring Batch restart.** A worker handler may load `StepExecution` from the repository, check status, and run per lifecycle; duplicate-request behavior depends on version, handler/transport, and configuration. If two workers update the same `StepExecution` metadata simultaneously, `VERSION`/optimistic locking conflicts may arise, yet **optimistic locking failures do not replace side-effect idempotency**.

### 14.2. Sensible Recovery Policy

1. Manager dispatches requests carrying a stable **logical partition identity**.
2. Workers claim processing ownership via an atomic protocol whenever duplicate delivery is possible.
3. Claims carry an owner and **generation**; lease renewal failures are handled, never ignored.
4. On stale heartbeats or reply timeouts, the manager marks the worker **SUSPECT**, not automatically dead.
5. Transfer ownership only once the old worker has stopped **or** the sink enforces fencing rejecting stale generations.
6. Committed side effects must carry business idempotency keys independent of `StepExecutionId`.
7. Reconcile `JobRepository`, input snapshots, and outputs before restarting the same `JobInstance`.

This does not prevent every duplicate handler invocation, yet protects **write ownership** and **business effects**. If the downstream sink is an API lacking fencing or idempotency, never trigger automatic failover on timeout alone.

### 14.3. Controlling Load When One Partition Is Slow

A partition holding 500,000 items may legitimately run for minutes. If the manager's request/reply timeout is just 30 seconds, the manager can misclassify healthy partitions as failed and start a retry loop. Distinguish clearly:

- **Dispatch timeout:** request never entered the queue or no worker claimed it.
- **Worker liveness timeout:** no fresh heartbeats.
- **Progress deadline:** worker is alive yet unusually stalled with no commits.
- **Total partition SLA:** time budget derived from data volume.
- **Reply wait timeout:** missing transport reply, which does not prove the worker failed to commit.

Never lump all of these into one `timeout=30s` setting. Each needs its own metrics, actions, and retry caps.

## 15. Remote Chunking: Chunk Redelivery Can Multiply HTTP Calls

In **remote chunking**, the manager reads items, builds `ChunkRequest`s, and sends them to workers; workers process/write chunks and return `ChunkResponse`. Each request contains many items, and **there is no dedicated `StepExecution` per chunk by default**.

### 15.1. Storm-Causing Loop

```text
Manager -> ChunkRequest #42 (100 items)
Worker -> calls API for 100 items
  50 items succeed
  50 items get 503, each item retries 3 times
Worker/handler slows down -> manager misses ChunkResponse #42
Broker / app -> redelivers ChunkRequest #42
New worker -> calls API again for many or all 100 items
```

**When can an entire chunk be retried?** Only when business effects replay safely and manager/worker protocols preserve correlation properly. For quota-bound GET APIs, replaying 100 GETs may avoid duplicate business effects yet still overload downstream. For side-effecting POST APIs, stable per-item idempotency keys or reconciliation are mandatory.

### 15.2. Limits to Coordinate

| Limit | Unit | Purpose |
| --- | --- | --- |
| Worker step/handler `retryLimit` (if applicable) | Failing item/chunk per framework config | Bounds local retry loops |
| HTTP SDK attempts | Single HTTP operation | Prevents hidden nested retries |
| Broker redelivery limit | Single message | Stops poison chunks looping forever |
| Outstanding chunk cap | Unanswered chunks | Applies backpressure from manager |
| Consumer concurrency/prefetch | In-flight requests/chunks | Prevents worker resource exhaustion |
| Global API RPS | Calls across all worker JVMs | Stays under downstream quota |
| Retry total deadline | Logical business operation | Prevents exceeding SLA |
| DLQ/quarantine | Requests exceeding threshold | Enables investigation and replay after fixes |

### 15.3. Correlation Must Not Mutate on Retry

A `ChunkRequest` carries correlation/sequence per the Spring Batch Integration protocol. Across retries/redeliveries, the app must preserve **logical request identity** and distinguish truly new messages from re-attempts. If the manager creates a brand-new logical request with a brand-new idempotency key for the same item, consumers can re-apply side effects.

**Never alter internal `ChunkRequest` payloads/headers with custom ad-hoc formats** without verifying your Spring Batch version's protocol. Routing layers may attach application headers/registries without breaking `ChunkMessageChannelItemWriter` and `ChunkProcessorChunkHandler` assumptions.

### 15.4. When 100 Items Contain 1 Poison Record

If a permanent schema/validation error sits in one item, retrying the whole chunk 20 times will never make that record valid. You must:

1. Classify errors deterministically: validation vs. transient.
2. Apply skip/quarantine with source identity when business rules allow.
3. Prevent poison chunks from creating infinite redelivery loops.
4. Cap consumer and broker retries, routing to DLQ/escalation cleanly.
5. Replay only after **fixing data or code**, never endlessly re-sending the same bad payload.

## 16. Job Restarts and Process Restarts Can Trigger Macro Retry Storms

When a job hits HTTP 503 and ends `FAILED`, a scheduler might relaunch it immediately. If the job holds 16 partitions × 200,000 items, restarting the entire job can spin up waves of workers reading data and calling the API before the service recovers.

### 16.1. Restarting the Right JobInstance

A `JobInstance` is identified by job name and identifying `JobParameters`. A valid restart creates a new `JobExecution` under **the same `JobInstance`** when status permits. Never append `run.id=now()` as an identifying parameter just to "re-run it," because that creates a **different `JobInstance`** and replays all data from scratch.

When restarting a job:

- Keep identical manifests, snapshots, and partition keys.
- Check which worker `StepExecution`s are `COMPLETED` and which remain failed.
- Never arbitrarily edit `BATCH_JOB_EXECUTION.STATUS`/`VERSION` via SQL when `STARTED` rows remain after a crash.
- Never start new workers while old owners might still be writing.
- Add delay/backoff **between job restart attempts** with alerts/escalation—never a 1-second scheduler loop.
- During a global downstream outage, **wait for service recovery** before relaunching rather than treating job restarts as a circuit breaker.

### 16.2. Process Supervisors and Kubernetes

Container restarts do not equate to Batch restarting from accurate checkpoints. When many pods restart together:

- **Startup surges** occur: connection pools, consumer registrations, and API calls spike suddenly.
- Queue backlogs can drain too fast, triggering 429s.
- Stale reply messages may still linger in the broker.
- Workers may need to re-acquire ownership/leases and verify generations.

Consider worker startup jitter, progressive rollout/canary deploys, consumer concurrency ramp-up, and cluster-wide rate limiters. Integrate these with your real orchestrator; Spring Batch `retryLimit` does not govern pod startup.

### 16.3. Job Deadlines vs. Item Deadlines

A 60-minute job SLA does not mean each item can retry for 60 minutes. Allocate budgets:

| Scope | Example Budget | Why Necessary |
| --- | --- | --- |
| Single HTTP attempt | 3 s read timeout | Prevents long stalls per call |
| Single logical item | 12 s total attempts/backoff | Prevents pinning workers |
| Single chunk | 60 s progress alert | Detects stalls / slow APIs |
| Single partition | 15 min expected + threshold | Evaluates skew / stragglers |
| Single job | 60 min SLA | Drives hold/escalation decisions |
| Service outage | Circuit open 30 s then bounded probes | Avoids crushing a recovering service |

These figures are illustrative and must be benchmarked against volume, P99 latency, database/broker capacity, and business contracts.

## 17. Correctness: Idempotency Keys Must Survive Every Attempt

Retrying a GET is relatively simple, yet real batches write databases, publish messages, and call POSTs. One of the strongest safeguards for safe retries is a **stable key per business effect**, not a random key per retry.

### 17.1. Three Key Categories to Keep Separate

```text
Partition key:
  riskJob|snapshot-v7|ids:0000001-0025000
  -> Identifies one logical partition

Attempt/generation:
  workerA-try4 / fencing generation 18
  -> Identifies current owner, changes on failover

Business effect key:
  invoice:INV-1024|operation:POST_RISK_RESULT_V1
  -> Stable across retry, worker replacement and replay
```

If the business effect key includes `JobExecutionId` or a per-attempt random UUID, restarts bypass deduplication. If a key uses only `partitionKey` across thousands of POSTs in a partition, the receiver may **erroneously deduplicate all items into one effect**.

### 17.2. Ledger and Business Write in the Same Transaction

For JDBC side effects sharing the same database:

```sql
CREATE TABLE batch_effect_ledger (
    dataset_version TEXT NOT NULL,
    effect_key      TEXT NOT NULL,
    payload_hash    CHAR(64) NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (dataset_version, effect_key)
);
```

Within **one transaction**:

```text
INSERT effect ledger ON CONFLICT DO NOTHING
if inserted:
    apply business effect
else:
    verify same key has same canonical payload hash
    same hash -> no-op
    different hash -> fail
COMMIT both together
```

Never insert into the ledger in transaction A and call a business write in transaction B: if a worker crashes between them, retries see the ledger entry and **drop the effect**. For non-DB targets, enforce server-side idempotency contracts or a **transactional outbox + idempotent consumer**—never claim an ACID transaction across HTTP/JMS/S3 simply because you use Spring Batch.

### 17.3. Concurrent Retries with the Same Key

If two workers process the same item simultaneously, target unique constraints and transactions can guarantee only one effect commits. Yet they **do not replace claim/fencing for file writers, non-idempotent remote APIs, or shared `StepExecution` metadata**. Retry storms frequently trigger this exact race, so test concurrent duplicate deliveries alongside `retryLimit`.

## 18. Observing Retry Storms and Operational Queries

A system cannot optimize retries without separating **initial** requests, **retry** requests, and **committed** business effects.

### 18.1. Minimum Metrics Set

| Metric | Scope | Meaning |
| --- | --- | --- |
| `original_requests_total` | Endpoint/operation | Count of new logical requests |
| `retry_attempts_total` | Exception/status/downstream | Retries caused by errors |
| `physical_http_calls_total` | HTTP client | Total real requests hitting the API |
| `retry_exhausted_total` | Worker operation | Items exhausting retry budget |
| `retry_wait_seconds` | Worker | Time spent waiting on backoff |
| `rate_limit_wait_seconds` | Downstream/tenant | Time waiting for permits |
| `circuit_open_rejections_total` | Downstream | Requests blocked by open circuit |
| `http_status_total` | Endpoint/status class | 429/503/5xx trends |
| `http_latency_seconds` | Endpoint | P50/P95/P99 latency |
| `jdbc_pool_pending` | Worker/DB | Whether DB pool is saturating |
| `broker_redeliveries_total` | Consumer queue | Messages redelivered |
| `broker_oldest_message_age` | Queue | Whether backlog is aging/growing |
| `step_commit_rollback_total` | Step/partition group | Whether chunks commit or roll back |
| `unique_business_effects_total` | Business sink | Unique committed business effects |

One amplification ratio to compute:

\[
\text{retryAmplification} =
\frac{\text{physical downstream attempts}}
     {\text{unique logical downstream requests}}.
\]

Over short observation windows, numerator and denominator can skew **because requests started in a prior window and retried in the next**. Exact calculation requires logical-key correlation and sufficiently long windows; mark aggregate dashboard ratios as **estimates**.

For example, 1,000 invoices need risk lookup yet the HTTP client sends 2,700 attempts for that dataset: amplification is roughly **2.7x**. If business throughput stalls while attempts/s climb, that is a clear retry-storm warning.

### 18.2. Querying StepExecution in JobRepository

```sql
SELECT
    STEP_EXECUTION_ID,
    JOB_EXECUTION_ID,
    STEP_NAME,
    STATUS,
    EXIT_CODE,
    READ_COUNT,
    WRITE_COUNT,
    READ_SKIP_COUNT,
    PROCESS_SKIP_COUNT,
    WRITE_SKIP_COUNT,
    COMMIT_COUNT,
    ROLLBACK_COUNT,
    START_TIME,
    END_TIME,
    LAST_UPDATED
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = ?
ORDER BY STEP_EXECUTION_ID;
```

**There is no standard `RETRY_COUNT` column tracking every HTTP retry** in `BATCH_STEP_EXECUTION`. `ROLLBACK_COUNT` reflects step rollbacks, yet HTTP retries/attempts can occur without a 1:1 rollback mapping; to observe real retries, instrument application/Spring Retry metrics, interceptors, or tracing.

In partitioning, the manager `StepExecution` can aggregate worker counters; **never sum manager counters with worker counters** to deduce unique items. Across restarts, historical `JobExecution`s may re-read/re-write items, requiring source/business key reconciliation.

### 18.3. Finding Slow Partitions

```sql
SELECT
    STEP_NAME,
    STATUS,
    READ_COUNT,
    WRITE_COUNT,
    COMMIT_COUNT,
    ROLLBACK_COUNT,
    START_TIME,
    END_TIME,
    LAST_UPDATED
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = ?
  AND STEP_NAME LIKE 'riskEnrichmentWorker:%'
ORDER BY ROLLBACK_COUNT DESC, LAST_UPDATED ASC;
```

This query is only a starting point. `LAST_UPDATED` is not a fixed heartbeat; a chunk blocked for 90 seconds on HTTP may not have updated metadata even while the process is healthy. Inspect worker liveness, API metrics, pool saturation, and retry counts outside the repository.

### 18.4. Watching Queues and APIs Together

If:

- 503s rise,
- retry attempts/s rise,
- queue age rises, and
- useful commits/s fall,

then **retries are almost certainly no longer helping**. Reduce concurrency, open circuits/defer, inspect downstream, and re-evaluate budgets. Conversely, as the API recovers, 503s fall, and useful commits rise, you can gradually step worker concurrency back up under observation.

**Never attach high-cardinality fields like `invoiceId`, `partitionKey`, or full URI queries as metric labels.** Use service, operation, tenant tier, status class, and exception class; keep correlation IDs inside access-controlled logs/traces.

## 19. Testing Retry Budgets, Backoff, and Recovery

A system cannot be considered safe merely because `retryLimit(3)` looks right in code. Tests must prove **bounded attempts**, **immediate failure on non-retryable errors**, **policy-compliant pauses**, **cluster quota enforcement**, and **zero missing/duplicate business outputs**.

### 19.1. Spring Retry Unit Test Verifying Attempts

The test below uses `RetryTemplate` and `NoBackOffPolicy` for speed and determinism. It tests **Spring Retry `maxAttempts` semantics**, not Spring Batch chunk step lifecycles.

```java
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import org.springframework.retry.support.RetryTemplate;
import org.springframework.retry.policy.SimpleRetryPolicy;
import org.springframework.retry.backoff.NoBackOffPolicy;

import static org.junit.jupiter.api.Assertions.*;

class RetryBudgetTest {

    @Test
    void maxAttemptsIncludesInitialInvocation() {
        RetryTemplate template = new RetryTemplate();
        template.setRetryPolicy(new SimpleRetryPolicy(3));
        template.setBackOffPolicy(new NoBackOffPolicy());

        AtomicInteger invocations = new AtomicInteger();

        assertThrows(IllegalStateException.class,
            () -> template.execute(context -> {
                invocations.incrementAndGet();
                throw new IllegalStateException("temporary failure");
            }));

        assertEquals(3, invocations.get());
    }
}
```

Testing with `NoBackOffPolicy` **does not prove production has backoff/jitter**. Its purpose is removing wait delays while verifying attempt budgets. Pair it with dedicated tests for real `BackOffPolicy` behavior (using fake clocks/testable schedulers where possible) and chunk-step integration tests verifying downstream call counts.

### 19.2. Testing That Validation Errors Are Not Retried

When a processor encounters a malformed or business-invalid record:

1. Configure the test step to `retry` only specific transient exceptions.
2. Have an item throw `IllegalArgumentException` or a defined validation exception.
3. Assert the processor is not retried under the transient policy; the step fails or quarantines/skips **if validly configured**.
4. Assert zero HTTP requests reach downstream for data already flagged invalid.

A common bug is wrapping every failure in a generic `RuntimeException`, blinding the classifier between 503s and validation errors. Preserve root causes or map exceptions per taxonomy to avoid accidentally retrying permanent errors.

### 19.3. Testing Retry-After

Spin up a mock HTTP server returning:

```text
Response 1:
  HTTP/1.1 429 Too Many Requests
  Retry-After: 5

Response 2:
  HTTP/1.1 200 OK
```

Verify:

- The retry coordinator **does not fire the second call before the minimum wait** required by contract.
- If only 2 seconds remain before the deadline, it **does not sleep 5 seconds and blow the SLA**, instead deferring/failing per policy.
- If the header is an HTTP date, the parser computes remaining wait accurately accounting for clock skew.
- If `Retry-After` is huge or unparseable, the app uses a documented fallback/cap and **never violates server quota**.
- Request rates after retries remain subject to the global rate limiter.

If using standard `ExponentialRandomBackOffPolicy` from section 8 without a custom handler, **this test should fail** on `Retry-After` expectations: that is a valuable finding revealing missing integration before production.

### 19.4. Testing Retry Storms Against a Simulated Downstream

Configure a fault-injection server:

```text
From second 0 to second 20:
  80% requests -> 503
  20% requests -> 200, P95 latency 200 ms
  simulated capacity 100 RPS

From second 20 onward:
  100% requests -> 200
  capacity 100 RPS
```

Compare two setups:

| Scenario | Retries | Backoff/Jitter | Global Quota | Expectation |
| --- | --- | --- | --- | --- |
| **Bad baseline** | Unbounded across layers | Immediate | None | Amplifies load, P99 spikes |
| **Bounded** | Finite total attempts | Exponential random | 100 RPS | Stays within defined bounds and recovers cleanly |

**Never run storm tests against production endpoints.** Use mock servers/brokers and isolated test quotas. Keep inputs/snapshots and seeds/load constant when comparing; measure **physical attempts/s**, queue age, latency, useful commits/s, pending items, and final output.

Success is not "both eventually reached `COMPLETED`," but that the **bounded policy avoided sustained overload and processed all data once the service recovered**. If recovery takes too long for the SLA, controlled fail/defer is also a valid passing outcome.

### 19.5. Testing Nested Two-Layer Retries

Configure an HTTP client with 2 internal attempts and Spring Batch with 3 attempts:

1. Have the API always return 503.
2. Record **actual** HTTP requests on the mock server.
3. Compare against processor invocation counts.
4. Confirm up to ~6 HTTP attempts can occur for one logical item on this error path (depending on implementation/cancellation).
5. Disable internal HTTP client retries and verify requests drop to at most ~3 attempts on the test path.

**Never use `JobRepository` rollback counts as HTTP attempt counts.** One chunk rollback can include many HTTP calls; one HTTP client can retry multiple times inside one processor invocation.

### 19.6. Testing Concurrent Global Rate Limits

Run 4 worker JVMs, each handling up to 8 concurrent HTTP calls. With an 80 requests/s downstream quota:

- Assert total outbound requests/s **across all JVMs** stays within the designed limiter contract, accounting for burst capacity.
- Measure rejected/waited permits, latency, and worker starvation.
- Intentionally kill a worker while holding a local semaphore permit; verify lifecycle cleanup.
- Take the distributed limiter offline; verify fail-open/fail-closed matches **policy** rather than silently bypassing quotas.
- Restart all 4 JVMs together to test startup surges.

If the limiter permits a 40-token burst, **instantaneous peaks can exceed the 80 RPS average quota**; write assertions matching token-bucket semantics rather than naive 1-second fixed-window request counts.

### 19.7. Testing Crashes and Broker Redeliveries

```mermaid
sequenceDiagram
    participant T as Test controller
    participant W as Worker JVM
    participant DB as DB + ledger
    participant MQ as Broker
    T->>MQ: Publish logical request K
    MQ->>W: Deliver K
    W->>DB: Commit business effect K
    DB-->>T: Durable commit marker visible
    T-xW: Kill worker before reply/ACK
    MQ->>W: Redeliver K to new worker
    W->>DB: Detect K already committed
    DB-->>W: No-op / same result
    W-->>MQ: ACK/reply per protocol
    T->>DB: Verify exactly one business effect
```

Never substitute an exception thrown **before commit** for `SIGKILL` and claim you tested "crash after commit." The test controller should wait for a **durable marker** committed alongside the business effect, then kill the JVM via a test-only post-commit hook. Actually observe broker redelivery; if the message never re-arrives due to unexpected ACK config, mark the test **`INCONCLUSIVE`/config FAIL**, never PASS.

### 19.8. Testing Restarts of the Same JobInstance

Run a job with fixed identifying parameters, make one worker end `FAILED` after a few chunks while other partitions finish `COMPLETED`. Restart through the valid Spring Batch path:

- Completed partitions are not reprocessed against policy.
- Failed partitions use the exact same input manifest and saved checkpoints.
- Already-committed business effects are not duplicated when the reader reprocesses.
- All valid items/source keys appear in final output.
- No new `JobInstance` is created solely from restarting.
- Retry attempts and recovery latency stay within operational limits.

If a worker was `SIGKILL`ed leaving `STARTED` in the repository, run **controlled metadata recovery after verifying the old worker stopped**, never manual SQL edits on `STATUS`/`VERSION` to bypass restart guards.

## 20. Runbook When Detecting a Retry Storm in Production

### Phase 1 — Confirm the Phenomenon

1. **Locate error source:** which downstream has 429/503/timeouts, which tenant/endpoint, and since when.
2. **Compare traffic:** original requests/s, physical attempts/s, retry amplification, successful business commits/s.
3. **Check resources:** worker threads, HTTP/JDBC pool waits, CPU/GC, DB lock waits, broker queue age, DLQ depth.
4. **Isolate active jobs from stale requests:** inspect `JobInstance`, `JobExecutionId`, worker `StepExecution`, partition ownership, and backlogs.

### Phase 2 — Shed Load Without Dropping Data

5. **Enable or tighten rate limiters** to downstream quotas if tested operational controls exist.
6. **Lower consumer/worker concurrency** safely; avoid restarting all pods simultaneously.
7. **Pause new dispatches** or defer new jobs during downstream outages; never delete queues/messages/inputs.
8. **Circuit breakers** can pause HTTP calls; cap half-open probes to avoid synchronized retry waves.
9. **Never manually ACK/drop items** just to shrink queues without a durable fallback and business approval.

### Phase 3 — Controlled Recovery

10. Verify API/DB recovery and quota headroom before raising load.
11. Step worker concurrency up in small increments while watching P95/P99 latency and useful commits/s.
12. Preserve business idempotency keys across retries, redeliveries, and restarts.
13. Reconcile outstanding chunks, partition statuses, and reply correlations; never blindly re-dispatch while old workers might still be alive.
14. Once the job finishes, reconcile source keys, skips/quarantines, business effects, and outputs.

### Phase 4 — Prevent Recurrence

15. Audit for hidden retries in HTTP clients, DB driver wrappers, brokers, and schedulers.
16. Add elapsed-time budgets and `Retry-After` handling where APIs require them.
17. Benchmark global quotas/backpressure in fault-injection staging environments.
18. Alert when `retryAmplification` rises while useful throughput drops.
19. Update runbooks: who is authorized to stop jobs, trip circuits, replay DLQs, or recover post-crash.
20. Test phased service recovery scenarios, not just constant-503 API stubs.

> **Note:** `JobOperator.stop(jobExecutionId)` requests cooperative stopping; it **does not immediately kill** a worker blocked on I/O or a disconnected remote JVM. Before reassigning work to another owner, verify the old worker stopped or enforce fencing/side-effect guards. This is a data-safety step, not just retry-traffic reduction.

## 21. Common Misconceptions

| Misconception | Consequence | Right Approach |
| --- | --- | --- |
| "`retryLimit(3)` means the whole system calls the API three times." | SDK/broker/job restarts multiply attempts | Budget across layers; measure physical requests |
| "Retrying immediately makes jobs faster." | Overloads downstream further | Backoff, jitter, quotas, and circuits |
| "Exponential backoff without jitter is enough." | Periodic synchronized thundering herds | Pick proper jitter and benchmark |
| "A 3 s HTTP read timeout means 3 s total retry time." | Attempts + delays + pool waits accumulate | Per-attempt timeouts and overall deadlines |
| "`Semaphore(8)` limits traffic to 8 RPS." | Semaphores cap concurrency, not rate | Token buckets / distributed rate limiters |
| "100 RPS per JVM means 100 RPS cluster-wide." | 16 JVMs blow right past quota | Global limiters / quota allocation |
| "Retry every `Exception` for resilience." | Wastes retries on validation/schema/bugs | Narrow classifier for transient errors |
| "HTTP 429 is just like 503; retry after 200 ms." | Violates `Retry-After`, stays throttled | Read header, enforce global quota and deadline |
| "Circuit OPEN means keep retrying until it closes." | Probe storms, pinned tasks | Defer/stop per policy; cap probes |
| "Broker redelivery has nothing to do with `retryLimit`." | Two budgets multiply together | Separate scopes and correlation |
| "Manager timeout means worker is dead." | Two concurrent writers | Ownership/fencing and repository reconciliation |
| "`@StepScope` creates a separate bean per chunk thread." | Mutable reader/writer gets shared | Scope per `StepExecution`; enforce thread safety |
| "`JobRepository` makes POST retries safe." | HTTP side effects do not roll back with JDBC | Server idempotency keys / status lookups |
| "Inserting and committing ledger before side effect is enough." | Drops effects on crash | Atomic ledger+business TX or outbox |
| "Adding `run.id` restarts the job." | Creates a new `JobInstance`, replays all input | Restart with exact identifying parameters |
| "Watching `ROLLBACK_COUNT` alone is enough." | HTTP retries may not produce matching rollbacks | Dedicated HTTP/retry metrics |
| "More workers always improve retry throughput." | DB/API/queue saturation and retry storms | Benchmark bottlenecks; bound concurrency |
| "Once service recovers, restore full concurrency immediately." | Recovery surge crashes service a second time | Monitored ramp-up and jitter |
| "Job `COMPLETED` means zero missing/duplicate output." | Skips, filters, non-TX side effects | Business reconciliation and quality gates |

## 22. Hands-On Lab: Designing Retry Limits for a Spring Batch Cluster

**Scenario:** A job processes 3.2 million records split across 32 partitions. There are 8 worker JVMs, each running up to 4 partition tasks concurrently. Each item calls a risk-score API; downstream normally sustains 120 RPS, occasionally returning HTTP 429/503 for 20–90 seconds. The broker can redeliver requests. The system must never trigger request storms and must never drop data.

### Tasks

1. **Calculate concurrency:** establish at most 32 active worker tasks, then explain why concurrent HTTP calls can differ if workers use async clients or separate semaphores.
2. **Classify errors:** build a classifier for 429/503/transient I/O, validation 400/422, 401/403, and schema errors; define which retry, skip/quarantine, or fail.
3. **Disable nested retries:** audit HTTP SDK, Spring Batch, broker, and scheduler. Designate one primary owning layer per error category.
4. **Configure chunk step:** use `retryLimit(3)`, `ExponentialRandomBackOffPolicy`, chunk size 100; verify invocation counts with tests.
5. **Set I/O timeouts:** connect 1.5 s, read 3 s; determine an overall logical item deadline and justify it from SLA.
6. **Global quota:** design a 120 RPS distributed token bucket (or conditional static quota split), local concurrency caps, and bounded queues.
7. **`Retry-After`:** mock server returns 429 with `Retry-After: 10`; verify workers never retry early, never breach total deadlines, and never bypass global quotas.
8. **Jitter:** run 32 workers hitting errors simultaneously; compare retry timestamp histograms between fixed delay and jitter.
9. **Circuit breaker:** simulate 60 seconds of continuous 503s, measuring retry attempts and half-open probes; prevent all workers from probing at once.
10. **Transactions:** write invoice results via JDBC inside the chunk transaction; verify whether slow HTTP calls prolong DB transactions/pool waits.
11. **Remote chunking:** simulate a lost reply after worker commit and broker chunk redelivery. Verify business effect keys/idempotency and actual HTTP call counts.
12. **Remote partitioning:** force a manager timeout while the worker is still alive; attempt re-dispatching the same partition. Verify claims/fencing or document why manual recovery is required.
13. **Crashes:** kill one worker JVM after business commit yet before ACK/reply; verify zero duplicate data and no storm from retry policies.
14. **Job restarts:** let the job end `FAILED` during an outage; once the API recovers, restart the same `JobInstance` and manifest without generating a new `run.id`.
15. **Quota tests:** use a mock downstream with 120 RPS capacity returning 429 past limit; measure attempts/s across **the entire cluster**.
16. **Bottleneck tests:** benchmark 8, 16, 32, and 64 worker tasks; measure DB/HTTP pool waits, chunk duration, `ROLLBACK_COUNT`, physical attempts/s, and useful commits/s.
17. **Poison items:** inject a permanently invalid item; verify zero infinite retries and proper quarantine if policy permits.
18. **Quality gate:** reconcile all source records against business outputs, intentional filters, and quarantine; never declare success from `JobExecution.COMPLETED` alone.
19. **Runbook:** draft load-shedding steps when retry amplification spikes, circuit re-opening procedures, and post-recovery ramp-up.
20. **Conclusion:** explain latency vs. durability vs. resource cost trade-offs, selecting settings from measurements rather than hardcoded numbers.

### Self-Check Questions

1. What is a retry storm and why can immediate retries drive HTTP 503s higher?
2. How can three retry layers (`3×2×4`) amplify a single logical request?
3. Why cannot multiplied attempt counts serve directly as instantaneous QPS?
4. How many attempts does Spring Batch `retryLimit(3)` allow under standard policies?
5. Why can a processor be invoked more times than expected from the retry count in config?
6. When is an HTTP timeout transient, and when is a side-effect outcome indeterminate?
7. How do connect/read timeouts, pool acquisition timeouts, and total deadlines differ?
8. What synchronization flaw can exponential backoff without jitter cause?
9. How does full jitter differ from `ExponentialRandomBackOffPolicy`?
10. For HTTP 429 with `Retry-After`, what happens if the remaining deadline is too short to wait?
11. Why is `Semaphore(8)` not an 8 RPS rate limiter?
12. Why is a cluster-wide limiter needed with multiple worker JVMs?
13. What two different problems do circuit breakers and rate limiters solve?
14. Why does a chunk transaction wrapping long HTTP retries hurt DB load?
15. Why must ledger and business writes be atomic when using JDBC deduplication?
16. Worker A loses heartbeats yet remains alive; may the manager immediately retry the partition?
17. How can remote chunking retrying an entire `ChunkRequest` multiply HTTP calls?
18. Why is creating a new `JobInstance` not equivalent to restarting a failed execution?
19. Is `BATCH_STEP_EXECUTION.ROLLBACK_COUNT` the total HTTP retry count?
20. Is a test returning constant 503s sufficient to prove recovery after an outage?
21. How do you verify broker redelivery genuinely happened after commit?
22. Which metrics moving together signal a retry storm?
23. When should you fail/defer a step instead of retrying further just to keep jobs "green"?
24. What must be reconciled before publishing outputs after multiple retries/crashes?

## 23. References

- [Spring Batch 5.2 — Configuring Retry Logic](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/retry-logic.html).
- [Spring Batch 5.2 — Configuring Skip Logic](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/configuring-skip.html).
- [Spring Batch 5.2 — Chunk-oriented Processing](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing.html).
- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html).
- [Spring Batch 5.2 — JobRepository](https://docs.spring.io/spring-batch/reference/5.2/job/configuring-repository.html).
- [Spring Batch 5.2 — Batch Meta-Data Schema](https://docs.spring.io/spring-batch/reference/5.2/schema-appendix.html).
- [Spring Batch 5.2 — Externalizing Batch Process Execution](https://docs.spring.io/spring-batch/reference/5.2/spring-batch-integration/externalizing-execution.html).
- [Spring Retry — Reference](https://docs.spring.io/spring-retry/docs/current/reference/html/).
- [Spring Framework — RestClient](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html).
- [Spring Integration — AMQP Support](https://docs.spring.io/spring-integration/reference/amqp.html).
- [Spring Integration — JMS Support](https://docs.spring.io/spring-integration/reference/jms.html).
- [HTTP Semantics — Retry-After](https://www.rfc-editor.org/rfc/rfc9110.html#section-10.2.3).
- [PostgreSQL — INSERT ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html).

**Remember:** Limiting retries to prevent request storms is a **multi-layer problem**, not just `retryLimit`. Classify errors accurately, bound attempts and total duration, apply backoff with jitter, honor `Retry-After`, control concurrency and request rates **across the entire cluster**, and deploy circuit breakers/backpressure when downstream overloads. When workers crash or brokers redeliver, **idempotency, checkpoints, and ownership** protect business correctness. Measure physical attempts and useful commits side by side; if attempts climb while useful effects drop, shed load and recover cleanly rather than retrying harder.
