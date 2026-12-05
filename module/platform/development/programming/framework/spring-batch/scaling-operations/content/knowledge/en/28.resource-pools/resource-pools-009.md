# Pool Exhaustion and Backpressure in Spring Batch: Controlling Overload Before System Collapse

When scaling Spring Batch from one thread to dozens of threads, partitions, or remote workers, we naturally expect the job to finish faster. However, if a **database connection pool, HTTP connection pool, executor queue, or broker capacity** hits its ceiling, the opposite happens: hundreds of threads stall waiting for resources, connection checkouts time out, APIs return `429`, retries surge, the job fails to write checkpoints, and ultimately fails. This state is **pool exhaustion** — depleting available resources in a pool.

**Backpressure** is **regulating the flow of incoming work ahead of the bottleneck**, so the system accepts only as much work as it can process within its concurrency, queue, and deadline budgets. It is not merely enlarging pool sizes or calling `Thread.sleep()` after accepting millions of tasks.

This lesson belongs to the **Resource pool** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module, aimed at scaling Spring Batch across multi-threaded steps, parallel steps, partitioning, and remote chunking/remote partitioning. We will identify exhaustion per pool type, design admission control, retries/backoff, cluster-wide limits, and protect transactions and restarts; then measure, load-test, and build a runbook.

**Goal:** When a batch job slows down or fails due to resource scarcity, pinpoint the exact bottlenecked layer; place bounded limits at intake; never lose items or duplicate side effects; and base scaling decisions on **committed throughput and SLAs**.

## 1. What Is Pool Exhaustion?

A *pool* reuses or allocates a bounded set of expensive resources such as worker threads, JDBC connections, HTTP connections, SSH sessions, or broker consumers. **Exhaustion** occurs when active utilization hits the ceiling while new requests still arrive trying to borrow them.

Example with HikariCP for a metadata database:

1. The pool has `maximumPoolSize=8`.
2. Eight transactions occupy all eight connections.
3. A ninth transaction requests a connection and must wait in the pool.
4. If no connection returns before `connectionTimeout`, the ninth request fails.
5. If callers above retry immediately, a wave of new requests arrives while the pool remains empty.

Pool exhaustion typically shows up as **rising wait times before errors appear**. Having `active == max` does not automatically signal an outage: a pool may hit 100% during a brief burst without sustained queuing, timeouts, or SLA degradation.

| Pool | What "Exhausted" Means | Signals |
| --- | --- | --- |
| JDBC HikariCP | No connection available to check out | `active=max`, `pending>0`, acquire timeouts |
| HTTP/1.1 pool | No connection available for the target route | `leased=max`, pending acquires, lease timeouts |
| Executor/thread pool | Active threads + queue both full | Task rejections, rising queue age |
| Broker consumer capacity | Consumers/workers cannot keep up with incoming deliveries | Unacked count, lag, oldest-message age |
| SFTP/SSH pool | Out of valid sessions/channels | Acquire/session timeouts, server quota hits |
| Semaphore/bulkhead | No permits left for operations | Waiters, rejections/timeouts |

**Distinguish carefully:** HTTP/2 can multiplex multiple requests over one connection; TCP connection counts do not directly equal in-flight requests. Kafka producers and JMS sessions likewise carry distinct contracts; never apply a 1-request-1-connection formula blindly across all protocols.

## 2. How Backpressure Differs from Throttling, Rate Limiting, and Circuit Breakers

These mechanisms often work together without replacing one another:

| Mechanism | What It Controls | Example |
| --- | --- | --- |
| **Backpressure** | Rate of accepting/dispatching work to match consumer capacity | Pausing partition/chunk dispatch when workers overload |
| **Bulkhead** | Allowed **concurrent** operations | At most 12 HTTP requests executing at once |
| **Rate limiter** | Operations per time interval | At most 200 requests/second across an API key |
| **Bounded queue** | Number of waiting tasks | At most 32 tasks waiting in the executor |
| **Timeout/deadline** | Duration allowed to wait for or hold a resource | Wait 500 ms for pool then fail |
| **Circuit breaker** | Stops calling an upstream systematically failing | Open circuit when error rate breaches threshold |
| **Retry + backoff** | Bounded, spaced retries for transient errors | Max 3 attempts, jittered backoff |
| **Load shedding** | Actively refusing work during overload | Returning busy signals so schedulers hold queues |

Key insight: **backpressure must propagate back to whatever produces/dispatches work**. If a worker has a semaphore of 8 while the manager dumps unlimited chunks into a broker, you merely shifted the backlog into the broker rather than regulating the full pipeline.

For batch workloads requiring complete item coverage, *load shedding* must never mean **dropping items**. It means pausing dispatch, safely requeuing, failing cleanly, or holding checkpoints for later execution, depending on design.

## 3. Diagram of a Cascading Bottleneck Chain

```mermaid
flowchart LR
    SRC["Source / Job scheduler"] --> MAN["Manager / Reader"]
    MAN --> Q["Bounded task queue or broker"]
    Q --> W["Workers / chunk threads"]
    W --> G["Bulkhead permits"]
    G --> P["HTTP / JDBC connection pool"]
    P --> U["External DB / API"]
    W --> R["JobRepository checkpoint"]
    R --> MDB["Metadata DB"]
    U -.->|Latency rises| P
    P -.->|Pending acquire| G
    G -.->|Waiting for permit| W
    W -.->|Queue grows| Q
```

Suppose an external API slows from 100 ms to 2 seconds:

- HTTP connections are held longer, driving up `leased`.
- Threads stall waiting on connections or bulkheads instead of processing next items.
- Executor queues and brokers accumulate waiting work.
- Transactions or checkpoints stall if the design holds DB resources across HTTP calls.
- Timeouts fire and retries multiply attempts right while downstream is weak.
- Eventually `JobRepository` suffers secondary failures as DB pools suffer contention too.

**The root cause may be the API**, even though the last log line reads "Hikari pool exhausted." Before enlarging a pool, locate **the first resource that saturated**.

## 4. Metrics to Measure Which Pool Is Exhausted

A snapshot showing `CPU=30%` does not rule out exhaustion: I/O-bound workloads burn little CPU while hundreds of threads block.

| Component | Priority Metrics | Diagnostic Signal |
| --- | --- | --- |
| HikariCP | `active/idle/pending/max`, `acquire P95`, timeouts, `usage P95` | Waiting at checkout or holding connections too long? |
| Apache HttpClient | `leased/available/pending/max` per route and total | One hot endpoint or the entire pool full? |
| `TaskExecutor` | active thread count, pool size, queue size, task rejections | Arrival rate exceeding completion rate? |
| Downstream API | requests/s, in-flight, P95/P99, 429/503, `Retry-After` | Throttling, outage, or latency spike? |
| Broker | consumer concurrency, lag, unacked/prefetch, DLQ, redelivery | Are messages pulled faster than processing slots free up? |
| `JobRepository` | metadata update latency, rollbacks, retry/restart errors | Are checkpoints delayed or failing? |
| Business output | committed items/s, duplicate/missing operations | Did raising concurrency genuinely boost output? |

Tag metrics by **pool name, upstream category, and job/step type** with bounded cardinalities. Never attach every item ID or `StepExecution` ID to histogram labels; use structured logs/traces to inspect individual executions.

## 5. Queueing Theory: Why Latency Skyrockets Near Saturation

By Little's Law in steady state:

\[
L=\lambda W
\]

Where `L` is average work units inside the system, `λ` is average completion throughput (units/second), and `W` is time a work unit spends inside the system (seconds).

If an upstream averages 0.2 seconds/request with 20 concurrent requests:

\[
R_{\mathrm{ideal}}\approx\frac{20}{0.2}=100\text{ requests/second}
\]

When upstream slows to 0.5 seconds while concurrency stays 20:

\[
R_{\mathrm{ideal}}\approx\frac{20}{0.5}=40\text{ requests/second}
\]

If the manager keeps producing 100 requests/second, **60 requests/second cannot be served** at the new capacity. After 60 seconds, backlog grows by roughly:

\[
B_{60}\approx(100-40)\times60=3,600\text{ requests}
\]

This is a **simplified** model assuming steady averages without rejections or retries. In reality, rates, latencies, server queues, and retries fluctuate; backlog growth can be even steeper.

### Utilization and Tail Latency

In basic queueing models, as utilization `ρ` approaches 1, queue wait time becomes hypersensitive to variance. There is no magic "80% is always broken" cutoff, yet **never run a system pinned near 100% indefinitely with zero headroom for bursts, retries, and failures**.

**Practical consequence:** A `maximumPoolSize=40` pool does not make an API handle 40 concurrent calls if upstream supports only 12. Oversized pools **shift the queue** from the JVM to the API, spiking P99 and widening the overload blast radius.

## 6. Resource Budgets Must Span Every JVM

A pool or semaphore inside a Spring bean governs **one process/JVM only**. When remote partitioning deploys across multiple pods:

\[
C_{\mathrm{cluster,max}}=
\sum_{i=1}^{n}
(\mathrm{replicas}_i\times C_{\mathrm{perInstance},i})
\]

Example:

| Group | Replicas | HTTP In-Flight/JVM | Ceiling |
| --- | ---: | ---: | ---: |
| Manager calling partner API | 2 | 6 | 12 |
| Partition workers | 8 | 12 | 96 |
| Canary workers during rollout | 2 | 12 | 24 |
| **Total** | | | **132** |

If the API contract permits only **100 concurrent requests account-wide**, this configuration can exceed the limit. **A per-JVM semaphore cannot enforce a cluster-wide hard cap** when replica counts change; allocate fixed shares against max replicas or use distributed admission control.

A production budget must also include:

- HPA max replicas and rolling deployments (canary/blue-green).
- Other jobs sharing the same API key.
- Schedulers, dashboards, or application services sharing the database.
- Whether the metadata DB and business DB share the same physical DB server.
- Headroom for DBA/admin work, failovers, health checks, and background jobs.
- Lingering connections on LBs/servers briefly after a pod dies.

Budget total **connections** and total **in-flight operations** separately. With HTTP/2 multiplexing, one connection can carry many streams.

## 7. Where to Place Backpressure: As Close to Load Generation as Possible

Effective backpressure limits **new work entering the system**, rather than letting downstream collapse first.

| Control Point | Batch Example | Consideration |
| --- | --- | --- |
| Scheduler/job admission | Allow at most 2 heavy `JobExecution`s simultaneously | Cross-job priorities/SLAs |
| Manager/partition dispatch | Cap active partitions instead of dispatching unboundedly | Never confuse `gridSize` with thread count |
| Reader | Read per chunk/page as consumers keep up | Reader must be restartable with accurate checkpoints |
| Executor | Bounded threads + bounded queue, explicit rejection | Never drop partitions/chunks silently |
| Worker gateway | Semaphore + rate limiter + timeout | Avoid holding DB locks while waiting for slots if possible |
| HTTP/JDBC pool | Max connections + acquisition timeout | Bounds resources, yet is not full end-to-end backpressure |
| Broker | Prefetch/in-flight/consumer concurrency, acknowledgments | Redelivery and durability |

**There is no universal `StepBuilder` "backpressure API"** that regulates all these layers automatically. For local steps, use bounded executors and concurrency limits; for remote chunking, design message/in-flight caps; for reactive pipelines, rely on demand propagation only when every component genuinely supports it.

A `Semaphore` ahead of the HTTP client **protects downstream**, yet if the manager already stuffed millions of items into an unbounded queue, **the backlog problem remains unsolved**.

## 8. Bounded ThreadPoolTaskExecutor Example for Local Partitioning

In Spring Batch 5.x, one way to cap concurrent slices is a `ThreadPoolTaskExecutor` with **bounded core/max threads and bounded `queueCapacity`**.

```java
import java.util.concurrent.ThreadPoolExecutor;
import org.springframework.context.annotation.Bean;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Bean(name = "boundedPartitionExecutor")
public ThreadPoolTaskExecutor boundedPartitionExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(8);
    executor.setQueueCapacity(16);
    executor.setThreadNamePrefix("partition-worker-");
    executor.setRejectedExecutionHandler(
            new ThreadPoolExecutor.AbortPolicy());
    executor.setWaitForTasksToCompleteOnShutdown(true);
    executor.setAwaitTerminationSeconds(30);
    executor.initialize();
    return executor;
}
```

**Critical semantics:**

- `corePoolSize=4`: core worker threads.
- `maxPoolSize=8`: thread ceiling when the executor expands.
- `queueCapacity=16`: bounded waiting queue. Standard `ThreadPoolExecutor` **queues once core is busy before expanding to max**, so do not assume 8 tasks immediately run on 8 threads.
- Once both active threads and the queue are full, `AbortPolicy` rejects rather than blocking forever or running on caller threads.
- `waitForTasksToCompleteOnShutdown(true)` aids graceful shutdown; wait timeouts do not "safely kill" long-running tasks.
- Rejections can fail the partition manager/step. **Let errors flow through Spring Batch's lifecycle**; never catch and discard tasks.

**Never apply `CallerRunsPolicy` mechanically** to batch jobs: a partition/chunk task might run directly on the manager/dispatcher thread, altering transactions, timing, throughput, and status tracking. It can provide backpressure in some executors, yet requires thorough testing before use in Spring Batch.

## 9. Wiring a Bounded Executor into the Partition Manager

Spring Batch 5.x example:

```java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;

@Bean
public Step partitionManagerStep(
        JobRepository jobRepository,
        Partitioner partitioner,
        @Qualifier("orderWorkerStep") Step workerStep,
        @Qualifier("boundedPartitionExecutor")
        ThreadPoolTaskExecutor executor) {

    return new StepBuilder("partitionManagerStep", jobRepository)
            .partitioner("orderWorkerStep", partitioner)
            .step(workerStep)
            .gridSize(12)
            .taskExecutor(executor)
            .build();
}
```

This is an infrastructure snippet; `orderWorkerStep`, `Partitioner`, `Job`, readers/writers, and transaction managers must be provided by the application. If the partitioner emits more partitions than executor capacity, extras queue up. **Never emit an enormous partition count expecting a 16-slot queue to hold them all**; `TaskExecutorPartitionHandler` and dispatch mechanics must be tested for rejections and recovery.

**Essential test:** have the partitioner emit 100 partitions against an executor with max 8 and queue 16, then confirm the job **fails and recovers properly** when admission overflows—never let the step mark `COMPLETED` while partitions went unexecuted.

### Multi-Threaded Chunk Steps Face the Same Problem

In Spring Batch 5.x, legacy `throttleLimit` is deprecated; do not rely on it for future tuning. Use `taskExecutor(...)` and configure executors/`RepeatOperations` appropriate for your version. Remember that **multi-threading inside one `StepExecution`** imposes thread-safety demands on readers/writers and metadata; a bounded queue cannot cure races on shared mutable state.

## 10. Protecting HTTP with a Bulkhead Ahead of the Connection Pool

To prevent 50 worker threads from all hammering 8 HTTP connections simultaneously, place a semaphore gate before leasing connections.

```java
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import org.springframework.web.client.RestClient;

record PartnerProfile(String tier) {}

class ResourceBusyException extends RuntimeException {
    ResourceBusyException(String message) { super(message); }
    ResourceBusyException(String message, Throwable cause) {
        super(message, cause);
    }
}

public final class PartnerProfileGateway {
    private final RestClient restClient;
    private final Semaphore permits = new Semaphore(8, true);

    public PartnerProfileGateway(RestClient restClient) {
        this.restClient = restClient;
    }

    public PartnerProfile getProfile(String customerId) {
        boolean acquired = false;
        try {
            acquired = permits.tryAcquire(
                    200, TimeUnit.MILLISECONDS);
            if (!acquired) {
                throw new ResourceBusyException(
                        "No partner request capacity");
            }

            PartnerProfile response = restClient.get()
                    .uri("/profiles/{id}", customerId)
                    .retrieve()
                    .body(PartnerProfile.class);

            if (response == null) {
                throw new IllegalStateException(
                        "Empty partner response");
            }
            return response;

        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new ResourceBusyException(
                    "Interrupted while waiting for permit", ex);
        } finally {
            if (acquired) {
                permits.release();
            }
        }
    }
}
```

Proper usage:

1. Register the gateway as a **singleton bean**. Creating a new gateway per item gives every instance 8 permits and destroys JVM-wide capping.
2. The underlying HTTP client must have **bounded pools/timeouts** and a valid thread-safety contract.
3. All call paths to that upstream must pass through this gateway; bypassing the gate breaks the budget.
4. Every attempt acquires a permit and releases it in `finally`, even on HTTP failures or timeouts.
5. When no permit is free, **never spin-retry immediately in a tight loop**; back off or pause dispatch per SLA.
6. `Semaphore(8)` bounds concurrency for this gateway inside one JVM—**it does not cap requests/s** and is not a cluster-wide hard cap.

If a processor calls the gateway inside a chunk transaction, waiting on permits stretches transactions. Consider **admission before opening transactions or separating the enrichment step** when business rules allow; never slice transactions carelessly at the expense of consistency.

## 11. HTTP Pools, Bulkheads, and Rate Limiters Must Work Together

A system may layer controls as follows:

```text
TaskExecutor: max 12 worker threads, queue 16
  -> Partner bulkhead: max 8 in-flight/JVM
     -> HTTP/1.1 per-route pool: max 8 connections/JVM
        -> Distributed rate limiter: max 500 req/s/API key
           -> Partner API
```

Each limit addresses a **distinct phenomenon**:

- Pool of 8 protects route connection counts.
- Bulkhead of 8 protects active gateway operations, including body handling.
- Distributed rate limiter of 500 req/s protects the **account-wide API key quota** regardless of JVM count.
- Executor queue of 16 protects memory and waiting work ahead of the gateway.
- Deadlines cap how long any single operation can tie up resources.

If HTTP/2 multiplexes multiple requests per connection, a pool of 8 will not cap in-flight calls at 8; treat the bulkhead as the primary concurrency guard.

**Do not oversize pool max far beyond useful concurrency "just in case."** Combined connections across pods can exhaust server/LB/NAT quotas. Conversely, do not force every limit to the exact same number if API calls use multiple connections or clients issue internal redirects/retries.

## 12. When JDBC Pools Exhaust: Separate Source, Target, and Metadata

A job can involve three DataSource groups:

| DataSource | Consumer | Risk When Exhausted |
| --- | --- | --- |
| **Metadata** | `JobRepository`, `JobExplorer`, `StepExecution`/`ExecutionContext` | Cannot checkpoint, update status, or restart |
| **Source** | `ItemReader`, cursor/page queries | Cannot read items; workers stall |
| **Target** | `ItemWriter`, business DB transactions | Chunks fail to commit; deadlocks/rollbacks climb |

If all three point to the same physical database, separate pools still share **CPU, locks, and session limits**. If sharing one pool, writers can starve `JobRepository` metadata updates. Splitting pools sometimes helps, yet **two independent DataSources/transaction managers do not provide global ACID**: business commits can succeed while metadata checkpoints fail.

### Illustrative HikariCP Configuration

```yaml
spring:
  datasource:
    hikari:
      pool-name: batch-database-pool
      maximum-pool-size: 12
      connection-timeout: 1500
      validation-timeout: 500
      max-lifetime: 1500000
```

These properties illustrate **Spring Boot's single default Hikari DataSource**. With multiple DataSources, configure separate beans/prefixes and verify wiring into `JobRepository` and steps. Do not assume this YAML creates an isolated metadata pool on its own.

- `maximum-pool-size=12`: JDBC connection ceiling **per JVM** for that pool.
- `connection-timeout=1500`: max **1.5 seconds waiting at checkout**, not SQL execution duration.
- `validation-timeout=500`: deadline for validating connection health.
- `max-lifetime=1500000`: ~25-minute connection max age; tune to match actual DB/proxy/network timeouts.

If the database already has long `idle in transaction` sessions or heavy lock waits, enlarging the pool just lets more transactions contend for locks. Find what **holds connections open** before scaling up.

## 13. Why Retries Can Turn Pool Exhaustion into a Major Incident

How failures cascade:

```mermaid
sequenceDiagram
    autonumber
    participant M as Manager
    participant W as Worker threads
    participant P as Connection pool
    participant U as Upstream
    M->>W: Dispatch more chunks/items
    W->>P: Lease connection
    P->>U: In-flight requests
    Note over U: Latency climbs / service overloaded
    W->>P: Many new requests wait for connections
    P-->>W: Acquire timeout
    W->>W: Retry immediately, no backoff
    W->>P: Request lease again
    Note over M,U: Retry storm + backlog + resource saturation
```

If 100 items time out simultaneously and each allows 3 attempts, one failure window spawns nearly **300 attempts**. If the client retries twice per Spring Batch attempt, real requests multiply further. Broker redelivery adds yet another multiplier.

**Safer policy:**

- Retry only well-defined transient errors; never retry every `RuntimeException`.
- Enforce finite `retryLimit`, **backoff + jitter**, and a total time budget.
- Honor `429 Retry-After` and published upstream quotas.
- Distinguish *local capacity rejections* from *remote transient errors*. When local pools stay full, curb admission instead of hammering the same items at full rate.
- During broad service outages, circuit-break or fail fast to avoid growing queues.
- Never hold semaphore permits or connections while sleeping in backoff if an attempt ended and resources can be released.
- Reconcile outcomes when remote writes time out after server-side commits.

**Retries are not a fix for a chronically under-provisioned service.** They are a recovery tool for genuinely transient failures.

## 14. Spring Batch's Retry Limit Is Not Cluster-Wide

Chunk step configuration (Spring Batch 5.x):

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
public Step enrichStep(
        JobRepository repository,
        PlatformTransactionManager transactionManager,
        ItemReader<SourceRecord> reader,
        ItemProcessor<SourceRecord, EnrichedRecord> processor,
        ItemWriter<EnrichedRecord> writer) {

    ExponentialBackOffPolicy backoff = new ExponentialBackOffPolicy();
    backoff.setInitialInterval(250);
    backoff.setMultiplier(2.0);
    backoff.setMaxInterval(2_000);

    return new StepBuilder("enrichStep", repository)
            .<SourceRecord, EnrichedRecord>chunk(100, transactionManager)
            .reader(reader)
            .processor(processor)
            .writer(writer)
            .faultTolerant()
            .retry(TemporaryPartnerException.class)
            .retryLimit(3)
            .backOffPolicy(backoff)
            .build();
}
```

`SourceRecord`, `EnrichedRecord`, `TemporaryPartnerException`, and the reader/processor/writer beans are application-defined types. This is a **configuration template**, not a complete job.

Notes:

- `retryLimit(3)` normally means **up to three attempts including the initial try** within the retry context, not three extra retries on top.
- It **does not** cap requests/second, concurrent HTTP calls, JVM counts, or broker redeliveries.
- If the writer fails mid-chunk, transaction rollback can replay multiple items; never promise any SQL/API call occurs at most three times across the job's entire lifetime.
- After a JVM crash/restart, prior retry counts do not automatically persist as a **global budget** per business operation.
- During prolonged capacity exhaustion, raising `retryLimit` can cause SLA breaches while piling extra load on remote systems.

Measure **actual client/API attempts** rather than treating `StepExecution.readCount` as request volume.

## 15. Backpressure in Multi-Threaded Steps

A multi-threaded step processes multiple chunks concurrently inside **one shared `StepExecution`**. When readers/processors/writers or listeners retain shared mutable state, capping threads alone does not guarantee correctness.

Risks:

- Non-thread-safe readers → duplicated or skipped items.
- Writers sharing mutable buffers → cross-chunk data corruption.
- Shared JDBC pool exhaustion → blocked threads, long transactions, rising rollbacks.
- One API timeout tying up a worker slot for seconds while queues keep growing.
- Complex checkpoint/`ExecutionContext` state due to out-of-order chunk commits.

**Recommendations:**

1. Use thread-safe readers or **partition by key/range** so each `StepExecution` gets its own reader when suitable.
2. Cap active chunk threads to source/target capacity, not just CPU.
3. Combine bounded executors with rate/bulkhead limits and test task rejection behavior.
4. Never manually mutate checkpoints or `JobRepository` updates to "boost throughput."
5. Track committed items/s and duplicate/missing keys after errors and restarts.

In Spring Batch 5.x, multi-threaded step `throttleLimit` is deprecated; use version-appropriate concurrency guards and evaluate `RepeatOperations` when changing orchestration strategy. **Never rely on a deprecated API as your sole safety guardrail.**

## 16. Parallel Steps: One Flow Can Starve Another

Two flows may be logically independent yet still share a DB or API:

```text
flow A: read customers -> call Partner API -> write customers
flow B: read payments  -> call Partner API -> write payments

Same Partner API key, same HTTP pool, and same quota.
```

If flow A emits heavier requests, it can consume the entire HTTP pool and starve flow B even though each flow has its own executor.

Design practices:

- Enforce a **global concurrency cap** and per-flow budgets to prevent starvation.
- When SLAs differ, use priority/fairness queues or measured dedicated resources.
- Never split into two pools per flow while forgetting combined connections to the same upstream.
- Avoid parallel steps hitting the same business tables with opposing lock orders when redesign is possible.
- Sum concurrency across **all parallel flows**, not just one step.

Example: an API permits 40 concurrent requests; if flow A allows 30 and flow B allows 30, you **must enforce a combined cap ≤40** or schedule them non-overlappingly. Two independent semaphores of 30 are insufficient.

## 17. Local Partitioning and gridSize: Do Not Confuse Partition Count with Throughput

In partitioning:

- `Partitioner.partition(gridSize)` creates slices per partitioner logic; `gridSize` is an input hint, not necessarily the exact partition count produced.
- `ThreadPoolTaskExecutor` governs how many partitions actually run **concurrently** inside one JVM.
- Each partition can have its own reader/processor/writer and state.
- Excess partitions wait in the executor queue; if the queue fills, submissions reject.

For example, `gridSize=40` with executor `core=4/max=8/queue=16`:

- Does not mean 40 partitions run concurrently.
- Does not mean all 40 partitions fit safely in the queue.
- Does not mean slicing into 40 partitions increases source/target capacity.

Over-partitioning into thousands of tiny slices adds heavy **`JobRepository`/`StepExecution` overhead**, while huge partitions create stragglers. Size partitions from benchmarks on real data and worker slots, keeping input ranges stable across restarts.

## 18. Remote Partitioning: Cluster-Wide Backpressure

In remote partitioning, the manager dispatches partition step requests to workers. Each worker JVM has its own pools/executors:

```mermaid
flowchart TD
    MAN["Manager / Partition handler"] --> BROKER["Partition request broker"]
    BROKER --> A["Worker A: executor + pool"]
    BROKER --> B["Worker B: executor + pool"]
    BROKER --> C["Worker C: executor + pool"]
    A --> API["External API / DB"]
    B --> API
    C --> API
    A --> META["Shared JobRepository DB"]
    B --> META
    C --> META
```

Coordinate simultaneously:

1. **Cluster-wide active partitions** and worker replica counts.
2. Broker queues, prefetch, and concurrent consumers.
3. Metadata and business/external connection pools on every worker.
4. Upstream quotas and account-level concurrency.
5. Retries/restarts and worker crashes leaving `StepExecution` in `STARTED`.

Adding pods does not magically add upstream capacity. If the source DB allows only 50 sessions, 20 workers × 8 connections create a 160-connection ceiling, far above budget.

Backpressure here can combine reducing active workers, throttling dispatch, tuning broker consumer concurrency/prefetch, or a distributed admission service. Coordinate manager/workers so **the same partition** never runs on two workers after timeouts without valid ownership/recovery.

## 19. Remote Chunking: Broker Prefetch and In-Flight Chunks

Remote chunking differs from remote partitioning: the manager reads items, groups chunks, and sends `ChunkRequest`s; workers process/write and return `ChunkResponse`. When workers slow down, the broker/manager accumulates waiting chunks.

Key knobs:

- Worker instances and consumer threads.
- Prefetch (or equivalent) and unacknowledged message counts.
- In-flight request/reply correlation and timeouts.
- Worker external JDBC/HTTP pools.
- Middleware queue limits.
- ACK/reject/redelivery/DLQ policies.

**`Prefetch=100` does not mean a worker processes 100 chunks concurrently.** It lets a worker pull messages ahead of time, holding them in JVM memory waiting on connections or sitting unacked, hurting fair distribution.

```mermaid
sequenceDiagram
    autonumber
    participant M as Manager
    participant Q as Broker
    participant W as Worker
    participant P as External pool
    M->>Q: ChunkRequest 1..N
    Q->>W: Deliver, possibly prefetched
    W->>P: Process chunk and borrow connection
    Note over P: Pool exhausted, worker slows
    Q-->>Q: Backlog/unacked climbs
    Note over M,Q: Backpressure must curb dispatch/in-flight
    W-->>M: ChunkResponse after processing and commit
```

Depending on middleware, ACKs and replies can occur at different moments; **never assume receiving `ChunkResponse` proves broker/DB/metadata share one atomic transaction**. When replies are lost after worker commits, redelivery can replay chunks; writers must be idempotent.

If manager dispatch cannot naturally back off from backlog, build explicit window/credit/flow-control mechanisms suited to your integration rather than hoping the broker queue is large enough.

## 20. Backpressure and Transactions: Avoid Holding Locks While Waiting on Pools

A design prone to cascading failures:

```java
// CONCEPTUAL ANTI-PATTERN:
// If connections/locks are already acquired in the transaction,
// waiting on an external API prolongs the transaction.
@Transactional
public void settleAndNotify(long accountId) {
    accountDao.lockAndUpdate(accountId);
    externalGateway.notifyPartner(accountId); // May wait for permit/HTTP.
    auditDao.append(accountId);
}
```

If `lockAndUpdate` acquires a DB connection and row lock, and `notifyPartner` then blocks for 10 seconds, the transaction holds locks far too long. Consequences: other batches stall on locks, Hikari active climbs, DB transaction duration spikes, and timeouts/retries cascade.

Mitigations depending on business invariants:

1. **Admission before transaction:** verify capacity before entering lock-holding sections if doing so introduces no dangerous race.
2. **Separate enrichment before writing:** call read APIs in an earlier step and write enriched data in a later step.
3. **Transactional outbox:** record intent/events inside the business transaction and publish post-commit via a rate-limited worker.
4. **Bulk endpoints:** cut remote calls per item without holding locks item-by-item.
5. **Idempotency + reconciliation:** when side effects must occur outside transactions, ensure retries/restarts never duplicate them.

Never split a critical transaction into two commits when that breaks invariants like dual-account transfers; design consistently and test failure windows.

## 21. Why Is Exhausting the JobRepository Pool Dangerous?

`JobRepository` persists `JobExecution`/`StepExecution` state and `ExecutionContext` for restarts. When the metadata connection pool runs dry:

- Jobs cannot create new executions or start steps.
- Steps fail to update counters, status, or checkpoints.
- Managers fail to aggregate partition results/replies even after workers finished data processing.
- Business transactions may commit to another DB while metadata commits fail.
- Restarts may read stale checkpoints and **reprocess already-written items**.

**Never** catch repository errors, log a warning, and mark the job successful anyway. When metadata and business DBs differ, idempotent writers or operation ledgers are essential to handle replays safely.

**Never manually edit `BATCH_STEP_EXECUTION.STATUS`/`VERSION`** to "free up" resources: doing so breaks lifecycles and optimistic locking. Investigate pools/DBs, verify whether old workers are still alive, and follow official application restart/recovery workflows.

## 22. Metrics: Spotting Overload at Every Layer

Sample dashboard for Spring Batch + HikariCP + HTTP clients:

| Layer | Metrics / Observations | Conclusion to Check |
| --- | --- | --- |
| Job/step | Duration, `readCount`, `writeCount`, `commitCount`, `rollbackCount` | Is business throughput rising or falling? |
| Worker executor | `activeThreads`, queue size/age, rejected tasks | Is task backlog accumulating? |
| Bulkhead | Available permits, waiters, wait time, rejections | Is in-flight capacity exhausted? |
| JDBC Hikari | `hikaricp.connections.active/idle/pending/max` | Is the pool waiting on checkouts? |
| Hikari timers | `hikaricp.connections.acquire/usage/timeout` | Waiting to acquire vs. holding connections too long? |
| HTTP pool | `leased/available/pending/max` per route | Connection starvation or slow upstream? |
| HTTP service | requests/s, P95/P99, 429/503, timeouts | Quota hit or service outage? |
| Broker | unacked, lag, oldest age, DLQ, redelivered | Dispatching faster than processing? |
| Metadata DB | SQL update duration, lock waits, connections | Are checkpoints blocked by DB? |
| Business DB | Lock waits, deadlocks, transaction P95 | Are writers hitting contention? |
| Correctness | Unique operations committed, duplicates/missing | Are retries/restarts safe? |

For Hikari metrics, watch the **exact pool**: metadata, source, and target pools can differ. For remote workers, dashboards need both per-instance **and cluster-wide totals**, since per-pod ceilings tell an incomplete story under autoscaling.

### Registering Low-Cardinality Executor Metrics

```java
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.binder.MeterBinder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Bean
public MeterBinder boundedExecutorMetrics(
        @Qualifier("boundedPartitionExecutor")
        ThreadPoolTaskExecutor executor) {

    return registry -> {
        Gauge.builder("batch.executor.active", executor,
                        ThreadPoolTaskExecutor::getActiveCount)
                .tag("pool", "partition-worker")
                .register(registry);

        Gauge.builder("batch.executor.queue.size", executor,
                        ex -> ex.getThreadPoolExecutor()
                                .getQueue().size())
                .tag("pool", "partition-worker")
                .register(registry);
    };
}
```

This uses Micrometer and assumes the executor is initialized when gauges read it; Spring Boot auto-binds `MeterBinder` when metrics infrastructure is enabled, while manual `MeterRegistry` setups require explicit `bindTo(registry)`. Never place item IDs or `JobExecution` IDs in tags, and avoid duplicate meter registrations on bean creation.

## 23. Diagnosis: Undersized Pool, Connection Leak, or Overloaded Downstream?

All three can raise `pending`, yet their fixes differ completely.

| Signal | Pool Too Small for DB/Upstream Capacity | Connection Leak / Overly Long Hold | Downstream Slow / Saturated |
| --- | --- | --- | --- |
| Active/leased near max | Yes | Yes | Yes |
| Pending rising | Yes | Yes | Yes |
| Connection usage P95 rising | Not necessarily | Often abnormally long | Usually tracks API/SQL latency |
| High SQL/API P95 | Not necessarily | May be low | Usually high |
| High DB CPU/locks | May be low | Possible | Typical if DB is downstream |
| Does enlarging pool help? | Possible when upstream has capacity | Masks temporarily | Usually makes things worse |
| How to confirm | Load-test pool sizes 4/8/12, measure throughput | Thread dumps, open resources, long transactions | API metrics, DB locks, 429/503, P99 |

**Diagnostic flow:**

```mermaid
flowchart TD
    A["Queue/pending rising or checkout timeout"] --> B{"Is usage/leased time rising?"}
    B -->|"Not significantly"| C["Check pool concurrency & upstream headroom"]
    B -->|"Yes"| D{"Are upstream latency/locks rising?"}
    D -->|"Yes"| E["Throttle admission, locate SQL/API bottleneck"]
    D -->|"No"| F["Check resource leaks / long transactions / streams"]
    C --> G["Benchmark bounded pool increase"]
    E --> H["Backpressure / circuit breaker / rate limit"]
    F --> I["Fix lifecycle, close resources cleanly"]
    G --> J["Measure committed throughput and SLA"]
    H --> J
    I --> J
```

If a connection never returns due to an unclosed stream, enlarging the pool only **delays failure**. If a service returns 429 due to rate quotas, enlarging the pool fixes nothing.

## 24. Pool Exhaustion Must Never Become Data Loss

Whenever an executor rejects a task, an HTTP acquire times out, or a JDBC checkout fails, define explicitly **where the item goes**.

| Situation | Dangerous Mistake | Intended Design |
| --- | --- | --- |
| `TaskRejectedException` during partition dispatch | Catch and treat partition as finished | Propagate failure / controlled dispatch retry, preserve ownership |
| Semaphore timeout when processor calls API | Return `null` to avoid failing | Classify as capacity error; fail/retry with backoff, never filter items |
| HTTP connection timeout | Retry POST immediately without idempotency | Operation key, verify upstream state when outcome is unclear |
| JDBC pool exhausted | Skip failing items while incrementing `readCount` | Roll back chunk, retry/restart per policy |
| Excessive broker prefetch | ACK before processing to clear queue | ACK per delivery/processing contract; preserve durability and DLQ |
| Metadata DB unavailable | Manually flip job status to `COMPLETED` | Reconcile business data, restore repository, valid restart |

**A Spring Batch processor returning `null` means *filter* the item**, not "transient error, retry later." For mandatory records, throw an appropriately classified exception or route to a durable quarantine queue.

When retrying a chunk, out-of-transaction side effects may already have happened on the earlier attempt. That demands **idempotency**, especially for remote writes and message redeliveries.

## 25. Backpressure Tests Must Verify Both Limits and Data Correctness

Tests should reproduce real contention, not just a single happy-path request.

| Scenario | Setup | What to Assert |
| --- | --- | --- |
| JDBC pool exhaustion | 2-connection pool, hold both, third thread checks out | Waits up to deadline, finite timeout; never hangs |
| HTTP pool exhaustion | Per-route 4, send 20 latch-held requests | Never exceeds leased connections for HTTP/1.1 client |
| Bounded executor | Active 2, queue 2, submit extra tasks | Explicit rejection; zero silent task loss |
| Semaphore bulkhead | 20 threads calling 4-permit gateway | Max 4 in-flight/JVM; permits return on exceptions |
| Rate limiter | 5 worker JVMs sharing one API key | Combined requests/s stay under quota |
| Upstream latency spike | Stub raises response time from 100 ms to 2 s | Queue does not grow unboundedly; throughput/latency measured |
| 429 + `Retry-After` | Stub emits temporary 429s | Backoff avoids retry storms |
| Prolonged outage | Stub returns 503 for minutes | Finite max attempts/deadlines, circuit breaker/clean fail |
| Writer commits then reply lost | Worker delays/crashes after commit | Redelivery does not duplicate operations |
| Metadata checkout failure | Repository pool blocked during checkpoint | Job never reports false `COMPLETED`; clean restart/reconciliation |
| HPA scale-out | 4 → 12 worker pods | Cluster-wide quota stays respected |
| Long transaction | Slow API call after DB lock acquired | Long connection/lock hold detected, boundaries adjusted |

### Example Semaphore Logic Test

Use a fake HTTP gateway with a `CountDownLatch` holding responses, and run multiple threads through the **same singleton gateway**. Track active calls with an `AtomicInteger` and record peak concurrency, asserting peak ≤ permit count. Always put timeouts on tests to avoid infinite deadlocks.

After releasing the latch, assert **available permits return to their initial count**, even when fake calls throw exceptions. This catches missing releases in `finally`.

### Spring Batch Integration Tests

Never assert only `StepExecution.getWriteCount()`. Reconcile business tables/APIs by **unique operation ID**, inject failures between remote commits and checkpoints/replies, then restart the same `JobInstance`. Verify zero missing inputs, zero duplicate side effects, and zero partitions falsely marked `COMPLETED` while unexecuted.

Never run intentional exhaustion/deadlock tests against live partner production systems.

## 26. Capacity Case Study: Adding Workers Reduces Throughput

A job enriches **1,200,000 items** within **20 minutes**. Each item calls an API, under these assumptions:

- Partner API allows at most **900 requests/second** and **150 concurrent requests** account-wide.
- Healthy average latency is **160 ms** per attempt.
- There are 10 worker JVMs, each with a 12-permit bulkhead and 16-connection/route HTTP pool.
- Assumed 5% independent transient failure rate per attempt; max 3 attempts per item.
- Idealized model assumes no hidden HTTP client or broker retries.

### 26.1. Minimum Business Throughput?

\[
R_{\mathrm{needed}}=
\frac{1,200,000}{20\times60}
=1,000\text{ items/second}
\]

### 26.2. Expected Requests Per Item with Retries?

\[
E[\mathrm{attempts}]=1+0.05+0.05^2=1.0525
\]

Thus, to process 1,000 items/s, the API needs on average:

\[
R_{\mathrm{API,needed}}=1,000\times1.0525
=1,052.5\text{ requests/second}
\]

**Exceeds the 900 requests/s quota**, even with infinite workers. The 20-minute SLA is infeasible under these assumptions unless requests per item or failure rates drop.

### 26.3. What Is the Workers' In-Flight Capacity?

\[
C_{\mathrm{configured}}=10\times12=120
\]

Total HTTP per-route ceiling is 10 × 16 = 160 connections, yet bulkheads admit at most 120 active operations.

At 160 ms mean latency:

\[
R_{\mathrm{inflight}}\approx\frac{120}{0.16}
=750\text{ requests/second}
\]

In the idealized model, effective business throughput caps around:

\[
R_{\mathrm{business}}\lesssim
\frac{750}{1.0525}\approx712.6\text{ items/second}
\]

Ideal payload duration:

\[
T_{\mathrm{payload}}\gtrsim
\frac{1,200,000}{712.6}\approx1,684\text{ s}
\approx28.1\text{ minutes}
\]

Excluding startup, stragglers, checkpoints, DB overhead, and retry backoff. Thus **20 minutes is infeasible** with the assumed configuration and latency.

### 26.4. Will Scaling from 10 to 20 Workers Solve It?

Local bulkhead ceilings rise to 240 operations, breaching the API's 150 concurrent cap. Even if cluster coordination holds at 150:

\[
R_{\mathrm{inflight}}\lesssim
\frac{150}{0.16}=937.5\text{ requests/s}
\]

Still capped by the 900 requests/s quota, yielding roughly 855.1 items/s business throughput—short of 1,000 items/s. Adding workers increases 429 risk without a distributed limiter.

### 26.5. Which Changes Actually Help?

- Cut requests/item via versioned caching, batch endpoints, or local data enrichment.
- Negotiate higher partner quotas/throughput.
- Reduce latency where upstream/contracts permit without sacrificing quality.
- Shift part of the workload to a longer window or split by SLA priority.
- Add cluster-wide concurrency/rate limiters to protect the service and cut wasted retries.

Never try to "fix" the math by raising `retryLimit`: it increases request load while the API remains the bottleneck.

### 26.6. What If an Outage Lasts 5 Minutes?

Effective capacity drops near zero for 5 minutes; backlogs must stay **durable and bounded**. Pause/slow dispatch, circuit-break, checkpoint cleanly, and recover post-outage. SLA commitments must factor in dependency availability, not just pool tuning.

## 27. Runbook When Detecting Pool Exhaustion

1. **Identify the exhausted pool:** metadata/source/target JDBC, HTTP route, executor, or broker? Record pool name, JVM, and timestamp.
2. **Read the signals:** active/leased, pending, acquire latency, usage time, timeouts/rejections; inspect worker health and queue age.
3. **Inspect upstream:** API P95/P99, 429/503s, DB locks, session counts, max connections, broker lag, quotas.
4. **Sum cluster-wide:** active replicas/HPA max, canary rollouts, pools per JVM, all jobs sharing the service.
5. **Stabilize load:** lower active partitions/chunk consumers/rates; never raise threads, pool sizes, and `retryLimit` together.
6. **Hunt for long holders/leaks:** DB `idle in transaction`, unclosed streams, HTTP response bodies, JDBC `ResultSet`/`Connection`, sessions.
7. **Check for retry storms:** client retries, Spring Batch retries, broker redeliveries, jittered backoff, retries counted in quotas.
8. **Verify real backpressure:** Are queues bounded? When full, is new work rejected/delayed **without losing items**?
9. **Inspect transactions:** Are DB connections/locks held while waiting on bulkheads/APIs? Do metadata checkpoints fail after business commits?
10. **Apply targeted fixes:** lower concurrency, optimize queries/APIs, split pools if needed, tune lifetimes/timeouts, scale upstream capacity with evidence.
11. **Verify under representative load:** committed throughput, P95/P99, retries, queue age, error rates, and job SLA before/after.
12. **Recover:** verify old workers/in-flight messages, `JobRepository` status/`ExecutionContext`, outputs by operation ID; restart the exact `JobInstance`.
13. **Update guardrails:** connection/quota budgets, autoscale maxes, alerts, and regression tests.

**Never kill workers, purge broker queues, or manually update `BATCH_*` tables just to return pool metrics to 0** without a recovery plan. Those actions risk data loss, duplicate processing, or unrestartable states.

## 28. Common Mistakes When Tuning Pools and Backpressure

1. **Raising `maximumPoolSize` when upstream is already overloaded**, merely shifting queues onto the database/API.
2. **Configuring 50 connections per pod while forgetting 30 pods equal a 1,500-connection ceiling**.
3. **Scaling CPU/threads proportionally** without measuring committed throughput.
4. **Using unbounded queues** in executors or gateways, letting RAM and tail latency grow without limit.
5. **Using `CallerRunsPolicy` in Spring Batch without testing lifecycle impact**, forcing managers/dispatchers to run tasks.
6. **Catching and ignoring `TaskRejectedException`**, falsely marking partitions successful.
7. **Retrying immediately on permit exhaustion** without backoff or admission throttling.
8. **Holding connections/semaphores across backoff sleeps**, shrinking useful concurrency.
9. **Using HTTP pool size as an HTTP/2 in-flight hard cap**, forgetting multiplexing.
10. **Placing a semaphore in one JVM** and thinking cluster-wide API-key quotas are protected.
11. **Deploying only a rate limiter** without capping slow in-flight requests.
12. **Confusing `connectionTimeout` with total request deadlines**, letting slow responses hold slots too long.
13. **Creating new `RestClient`/`DataSource` instances per item**, causing connection churn with no effective shared pool.
14. **Failing to close streams/JDBC resources/SFTP channels**, causing leaks.
15. **Holding DB transactions and locks while awaiting HTTP APIs**, triggering secondary pool starvation.
16. **Using `StepExecution.LAST_UPDATED` to measure queue lag** instead of real checkout/processing metrics.
17. **Watching only Hikari active while ignoring pending/usage/acquire**, missing the root bottleneck.
18. **Setting massive prefetch in remote chunking**, inflating unacked backlogs without adding worker capacity.
19. **Letting multiple workers update one `StepExecution` after timeouts** without establishing ownership.
20. **Enabling uncapped retries across client, step, and broker**, multiplying attempt counts.
21. **Assuming a timeout means the remote write never happened**, replaying POSTs and duplicating side effects.
22. **Returning `null` from a processor to dodge capacity errors**, silently filtering out items.
23. **Separating metadata/business pools while ignoring consistency tradeoffs**, failing checkpoints after business commits.
24. **Benchmarking only the happy path**, skipping 429s, outages, HPA scaling, worker crashes, and restarts.
25. **Treating a giant broker queue as backpressure** while producers keep publishing unboundedly.

## 29. Production Readiness Checklist

- [ ] Inventoried every pool: metadata JDBC, source/target JDBC, HTTP/gRPC, executors, brokers, SFTP.
- [ ] Documented each upstream's quotas: total connections, in-flight operations, request rates, and transaction limits.
- [ ] Distinguished HTTP/1.1 connections from HTTP/2 multiplexed request concurrency.
- [ ] Summed budgets across all JVMs/replicas, including HPA maxes and rolling updates.
- [ ] Configured bounded `TaskExecutor`/queues and understood task rejection policies.
- [ ] Placed bulkheads/in-flight caps ahead of critical upstreams without instantiating gateways per item.
- [ ] Deployed cluster-wide rate limiters when quotas are shared across workers/jobs/tenants.
- [ ] Set finite acquisition timeouts and SLA-aligned request/deadline policies.
- [ ] Eliminated unbounded waiting queues in brokers, executors, and clients.
- [ ] Verified backpressure propagates back to managers/readers/dispatchers rather than piling up downstream.
- [ ] Separated local capacity rejections from remote 429/503s and other retryable exceptions.
- [ ] Enforced bounded retry attempts/time budgets with backoff/jitter and zero hidden retry multiplication.
- [ ] Avoided holding semaphores/connections across unnecessary backoff waits.
- [ ] Avoided holding DB transactions across slow remote I/O where safe separation is possible.
- [ ] Equipped writers with idempotency keys or reconciliation when commits precede lost replies/checkpoints.
- [ ] Ensured readers/processors/writers are thread-safe or step-scoped/partitioned as required.
- [ ] Exposed active/pending/acquire/usage/timeout metrics, executor queues/rejections, and broker lag.
- [ ] Tracked API P95/P99, 429/503s, committed throughput, and business duplicate/missing counts.
- [ ] Load-tested pool exhaustion, queue saturation, upstream outages, and HPA scale-outs.
- [ ] Tested remote redelivery, crashes after commit, metadata outages, and exact `JobInstance` restarts.
- [ ] Prepared runbooks for shedding load, recovering pools/brokers, verifying worker ownership, and reconciling data.
- [ ] Prohibited manual `BATCH_*` edits or item filtering just to make jobs look "green."

## 30. References

- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): multi-threaded steps, parallel steps, local/remote partitioning.
- [Spring Batch Reference — Chunk-Oriented Processing](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing.html): chunk lifecycle, commit intervals, and transactions.
- [Spring Batch Reference — Configuring Retry](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/configuring-retry.html): retryable exceptions, retry limits, and policies.
- [Spring Batch Reference — Configuring a JobRepository](https://docs.spring.io/spring-batch/reference/job/configuring-repository.html): metadata transactions and restart state.
- [Spring Batch Reference — Transactions and Retry](https://docs.spring.io/spring-batch/reference/transaction-appendix.html): rollbacks, stateful retries, resource participation.
- [Spring Framework — Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html): `ThreadPoolTaskExecutor`, queues, concurrency.
- [HikariCP — Configuration](https://github.com/brettwooldridge/HikariCP#configuration-knobs-baby): connection timeouts, `maximumPoolSize`, lifecycles, metrics.
- [HikariCP — About Pool Sizing](https://github.com/brettwooldridge/HikariCP/wiki/About-Pool-Sizing): why too many DB connections slow systems down.
- [Apache HttpClient 5 — PoolingHttpClientConnectionManager](https://hc.apache.org/httpcomponents-client-5.4.x/current/httpclient5/apidocs/org/apache/hc/client5/http/impl/io/PoolingHttpClientConnectionManager.html): leased/pending/route pooling.
- [Micrometer — Gauges](https://docs.micrometer.io/micrometer/reference/concepts/gauges.html): low-cardinality executor and resource gauges.
- [PostgreSQL — Monitoring Database Activity](https://www.postgresql.org/docs/current/monitoring-stats.html): sessions/locks and transaction pressure.
- [Spring Kafka Reference](https://docs.spring.io/spring-kafka/reference/): consumer concurrency, partition assignments, and error handling.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/): prefetch, RabbitMQ consumer/channel management.
- [HTTP Semantics RFC 9110](https://www.rfc-editor.org/rfc/rfc9110.html): HTTP statuses, retries, and idempotency.

> **Remember:** **Pool exhaustion** signals that a finite resource is being consumed faster or held longer than capacity allows; **backpressure** prevents incoming work from exceeding capacity before queues explode. Combine bounded executors/queues, bulkheads, pool limits, rate limiters, and deadlines **at the cluster-wide scope**, while measuring where resources are held longest. Never turn overload errors into retry storms or silent item drops. In Spring Batch, success counts only when **`JobRepository`/checkpoints remain consistent, retries/restarts produce zero duplicate writes, and committed business throughput meets the SLA**.
