# Synchronizing Resource Limits in Spring Batch

A batch job is scaled up from 4 to 32 worker threads. Each worker uses JDBC, occasionally calls HTTP to enrich data, and then writes results. Although threads increased eightfold, processing speed barely moves: HikariCP reports exhausted connections, the HTTP API returns `429 Too Many Requests`, the broker backs up, and the database keeps rolling back deadlocked transactions. The root cause is not necessarily buggy code; **resource limits were configured independently rather than under one unified system budget**.

The lesson **"Synchronizing Resource Limits"** belongs to the **Resource pool** chapter in the **SPRING_BATCH_SCALING_OPERATIONS** module. The module aims to scale Spring Batch for large data workloads using multi-threaded steps, parallel steps, partitioning, and distributed models, while measuring bottlenecks, preserving thread safety, supporting retry/restart, and operating within real resource constraints.

Here, *synchronizing resource limits* does not mean slapping Java's `synchronized` keyword onto every step. It means **coordinating concurrency, queue, connection, CPU, memory, and quota budgets** across **each step, JVM, pod, the entire cluster, and dependent systems**. A worker should accept additional work only when it retains enough capacity across every dependency to finish without overloading the weakest component.

Core principle:

> **Effective worker count must obey every limit consumed by each worker, not merely the `TaskExecutor` limit.**

Examples use Spring Batch **5.2.x**, Spring Framework **6.x**, Java **17+**, HikariCP, and PostgreSQL for SQL illustrations. Pool sizes, quotas, and SLAs are **assumptions for learning the methodology**, not default parameters or production-ready recommendations.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish `gridSize`, partition count, worker count, `ThreadPoolTaskExecutor` core/max/queue, chunk size, HTTP in-flight limits, and JDBC pool size.
2. Build a **resource budget ledger** recording limits per JVM, cluster, and online application traffic.
3. Calculate feasible concurrency based on CPU, heap, database connections, API rate limits, brokers, and SLAs.
4. Use Little's law as a conditional estimate without confusing `requests/s` with `in-flight requests`.
5. Configure bounded executors and Hikari pools, recognizing queuing/backpressure and why max threads are not always utilized.
6. Separate **in-flight** limits, **rate-over-time** limits, **queue capacity**, and **physical resource capacity**.
7. Align local/remote partitioning and remote chunking with shared quotas, including retries and restarts.
8. Avoid holding JDBC connections/transactions while waiting on network calls or unnecessary permits.
9. Design admission control, rate limiters, backoff, circuit breakers, and graceful shutdown under one finite budget.
10. Measure **committed** throughput, p95/p99 latency, retry amplification, pool pending waits, queue age, and SLOs before tuning.
11. Test dependency failures, broker redeliveries, and worker crashes to guarantee data correctness when scaling concurrency down or up.
12. Write a runbook for shedding load and adjusting budgets without corrupting `JobRepository` checkpoints.

## 2. "Synchronizing" Means Aligning Multiple Ceilings, Not Setting Every Knob to the Same Number

Suppose an environment has:

- Executor allowing **32** concurrent tasks.
- Hikari business pool with only **12** connections/pod.
- Partner HTTP API granting **20 in-flight** and **100 requests/s** system-wide.
- Database budgeting **60 connections for batch cluster-wide**.
- Eight pods running the same module.
- Each worker needing one JDBC connection (sometimes two) and one HTTP request.

If each pod runs 32 workers and also bumps its pool to 32, total workers climb to 256 while the entire cluster is allotted only 60 DB connections and 20 in-flight API calls. Excess workers stall waiting on pools, retry, and contend on locks; advertised concurrency **never turns into useful throughput**.

Therefore, answer:

1. For each unit of work, **which resources does it consume, for how long, and simultaneously when**?
2. Does that limit apply **per pod or cluster-wide**?
3. Who else shares this resource: online services, other schedulers, backups, replicas?
4. How many jobs/steps/partitions can execute concurrently?
5. When quotas run out, does the system **wait, reject, throttle, or retry**?
6. Is accepted but unfinished work backed by **durable** state?
7. When a dependency slows down, which limit will be hit **first**?

### 2.1. Four Distinct Limit Types

| Limit Type | Unit | Example | Do Not Confuse With |
| --- | --- | --- | --- |
| **Concurrency / in-flight** | Active tasks executing now | 8 active tasks, 20 in-flight HTTP requests | Not 20 requests/s |
| **Rate / throughput** | Work units per second/minute | 100 HTTP requests/s | Does not guarantee 100 concurrent slots |
| **Queue / backlog** | Work units waiting | Max 40 tasks in executor queue | Not 40 threads or 40 DB connections |
| **Physical capacity** | Connections, CPU cores, memory bytes, disk IOPS | 64 JDBC connections on DB, 4 vCPU/pod | Does not mean 64 transactions/s |

An API may allow **10 concurrent calls** yet at most **40 requests per second**. Both constraints must be enforced together if the partner advertises both.

### 2.2. Defining Measurement Units

- `P`: number of **logical partitions** with stable names for restarts.
- `C_worker`: concurrently active worker `StepExecution` instances.
- `C_chunk`: chunk threads processing simultaneously inside a multi-threaded step.
- `C_http`: in-flight API requests.
- `R_http`: permitted requests/s or requests/min.
- `C_db`: JDBC connections borrowable simultaneously.
- `Q_exec`: tasks sitting in the executor queue.
- `K`: chunk size, target items per commit.
- `N_pod`: concurrently running pods/instances.
- `B_mem`: remaining memory budget for item buffers and in-flight work.

`P`, `C_worker`, and `K` are **distinct parameters**; raising `P` can refine slicing/skew balance without necessarily raising `C_worker`, while raising `K` can lower commit overhead at the cost of larger rollback scopes and heap usage.

## 3. System-Wide Picture: Admission Must Look Across Every Layer

~~~mermaid
flowchart TD
    S["Scheduler / JobLauncher"] --> M["Job / Partition Manager"]
    M --> E["Bounded TaskExecutor / remote dispatcher"]
    E --> W1["Worker A"]
    E --> W2["Worker B"]
    E --> W3["Worker N"]
    W1 --> H["HTTP in-flight + rate-limit gate"]
    W2 --> H
    W3 --> H
    W1 --> DBP["Hikari business connection pool"]
    W2 --> DBP
    W3 --> DBP
    W1 --> REP["JobRepository pool"]
    W2 --> REP
    W3 --> REP
    H --> API[("Partner API<br/>cluster-wide quota")]
    DBP --> DB[("Business DB<br/>connections + CPU + locks")]
    REP --> META[("Metadata DB")]
    E --> Q[("Broker / durable queue")]
    Q -.-> W2
~~~

This diagram shows possible resource paths; a specific worker need not call both an API and a broker. When business and metadata share a datasource, `DBP`/`REP` may share a pool or server. Even with separate pools on the same server, **the server's CPU/IOPS/connection limits remain one shared budget**.

### 3.1. "Smallest Bottleneck" Without Applying a Mechanical `min` Formula

In a naive model where each worker needs **1 JDBC connection and 1 API permit simultaneously for its entire work**, feasible concurrency is bounded by:

\[
C_{\mathrm{effective}}
\le \min(
C_{\mathrm{executor}},
C_{\mathrm{DB\,budget}},
C_{\mathrm{API\,inflight}},
C_{\mathrm{CPU/memory}}
).
\]

However, in a well-designed pipeline, a worker can **release its DB connection before calling HTTP**, so DB and API demand do not overlap across the whole item lifecycle. Taking a strict 1:1 `min` across every connection/concurrency limit can be **overly conservative**. Model **each phase** and its true **hold duration**, especially when stages have queues between them.

The right approach: build a per-operation resource demand vector, compute concurrency/throughput per resource, and select quotas/scheduling policies that prevent any single phase from overloading another.

## 4. Resource Budget Ledger: The Table Needed Before Scaling

A ledger should explicitly document **cluster-wide ceilings, online traffic reserves, remaining batch budgets, per-instance quotas, peak simultaneous consumers, headroom, and enforcement mechanisms**.

| Resource | Sample Ceiling | Reserved | Available Batch Budget | Enforcement |
| --- | ---: | ---: | ---: | --- |
| Business DB connections | 120 | Online 35 + admin/HA reserve 15 | 70 | Cluster-wide Hikari pools + DB roles/limits |
| Metadata DB connections | 40 | Reserve 8 | 32 | Batch manager + worker pool budgets |
| External API in-flight | 24 | Online 6 | 18 | Cluster limiter or conservative per-pod permits |
| External API rate | 120 req/s | Online 40 | 80 req/s | Shared rate limiter, retry budget |
| Broker concurrent consumers | 36 | Other apps 12 | 24 | Consumer concurrency/prefetch |
| Worker pod CPU | 6 pods × 4 vCPU | OS/runtime headroom | Measure via real CPU throttling | Kubernetes requests/limits |
| Worker pod memory | 6 pods × 4 GiB | JVM, thread stacks, direct buffers, OS | Reserve slice for chunk buffers | JVM/container limits + bounded queues |
| Database write IOPS | Per benchmark | Online/maintenance | Per latency SLO | DB monitoring + bounded writers |

**All numbers in this table are examples.** `120 - 35 - 15 = 70` is only connection-budget arithmetic; it does not prove the DB can run 70 concurrent transactions efficiently. Actual speed is also bounded by CPU, disk, lock waits, and SQL design.

### 4.1. Avoid Double Counting and Missing Consumers

If the business manager and worker logic share **the same pool bean in the same JVM**, do not count that pool twice. However, if the manager is a separate JVM with its own Hikari pool, **you must add the manager pool**.

If one pod runs two concurrent jobs sharing a single Hikari pool, the connection ceiling does not increase, yet waiting tasks and pool starvation risk grow. If two pods each hold a pool of 10, the combined configured ceiling is 20 — even while they sit idle.

### 4.2. "Reserved" Budget Is Not Wasted Idle Capacity

Keep headroom for:

- Peak-hour online traffic.
- Transaction replays/backfills or ad-hoc jobs.
- Database failovers or slow replicas.
- Connection health checks, admin access, migrations/maintenance.
- Bursty retries and p99 variance.
- Broker redeliveries when workers crash.
- Recovery windows before SLA deadlines.

Headroom should be proven via peak tests and failure drills. A system running pinned at 100% quota continuously has zero capacity left to recover when any dependency slows down.

## 5. Distinguishing Executor Core/Max/Queue/gridSize/Chunk Size

| Parameter | Component | Controls | Trap |
| --- | --- | --- | --- |
| `corePoolSize` | `ThreadPoolTaskExecutor` | Baseline threads the executor tries to keep per config | Not total pending tasks allowed |
| `maxPoolSize` | Executor | Thread ceiling when demand rises and queue is full | Unbounded queues can prevent max from ever being reached |
| `queueCapacity` | Executor | Waiting queue length | Huge queues mask overload and cause timeouts minutes later |
| `gridSize` | Partitioning manager/handler | Work slicing hint; dispatch depends on partitioner/handler | Never equate `gridSize` with threads/pods |
| `chunk(K)` | Worker chunk step | Target items per commit | Not a concurrency limiter |
| `throttleLimit` | Legacy 5.x multi-threaded step | Legacy throttling setting | **Deprecated since Spring Batch 5.0** |
| `maximumPoolSize` | HikariCP | Active + idle JDBC connection ceiling for one pool | Not total DB budget across all pods |
| `connectionTimeout` | HikariCP | Max wait to borrow a connection | Does not limit connection hold duration |
| `prefetch` | Broker consumer | Unacknowledged messages buffered ahead | Can inflate memory and skew worker fairness |
| Kubernetes replicas | Cluster | Number of worker instances | Replicas × per-pod pools must stay within cluster budget |

### 5.1. Task Assignment Order in ThreadPoolTaskExecutor

With a standard backing `ThreadPoolExecutor` and a bounded queue:

1. Create threads up to `corePoolSize` as tasks arrive.
2. When core threads are busy, **enqueue tasks**.
3. Once the queue is full, spawn additional threads up to `maxPoolSize`.
4. Once both queue and max threads are full, **reject** tasks per handler.

Hence configuring `core=4, max=16, queue=10_000` typically leaves the executor at around **4 threads** for a very long time; `max=16` does not become real concurrency just because you wrote a big number.

In batch workloads, setting core near benchmarked desired concurrency with a bounded queue is often more predictable than hoping max scales up just in time. Never treat queue size as an "infinite buffer": queued tasks retain object references and delay overload detection.

### 5.2. Spring Batch `throttleLimit` in 5.2

Spring Batch 5.2 documentation describes multi-threaded steps with `.taskExecutor(...)` and still mentions `.throttleLimit(...)` in places. However, **`throttleLimit` has been deprecated since 5.0**. Do not treat it as a future-proof mechanism for resource synchronization.

When replacing default throttling behavior, 5.2 docs point toward custom `RepeatOperations` supplied via `StepBuilder.stepOperations(...)` paired with a bounded task queue. Test worker throughput and rollbacks thoroughly; never stack multiple throttling mechanisms without understanding how they interact.

### 5.3. Why Can `CallerRunsPolicy` Cause Unintended Side Effects?

When the queue fills, `CallerRunsPolicy` makes the submitting thread **execute the rejected task itself**, creating local backpressure. Yet in batch systems, the caller may be an orchestration/transaction thread or message listener; forcing it to run a long task alters latency, liveness, and resource hold times.

Do not blindly switch the rejection handler to `CallerRuns` just to "never reject." If using it, prove the caller holds no DB transactions/locks, is not a critical listener thread, and shuts down cleanly. Often **explicit rejection + durable retry/backoff** is safer.

## 6. Sizing Concurrency by SLA and Occupancy Time

Suppose 2,400,000 records must be processed within a 50-minute processing window (validation and publishing sit outside this window):

\[
R_{\mathrm{required}}
=\frac{2{,}400{,}000}{50\times60}
=800\ \text{items/s}.
\]

If one worker measures **160 committed items/s** without contention, ideal worker count is:

\[
C_{\mathrm{ideal}}
=\left\lceil\frac{800}{160}\right\rceil
=5.
\]

That is only the ideal lower bound. If cluster-wide parallel efficiency drops to 70% due to locks, skew, and scheduling, the planning estimate becomes:

\[
C_{\mathrm{plan}}
=\left\lceil\frac{800}{160\times0.70}\right\rceil
=\lceil7.143\rceil=8.
\]

**Eight workers** is a hypothesis to benchmark, not an automatically approved limit: it must still fit inside CPU, JDBC, API, and broker budgets. If per-worker throughput **scales sub-linearly with C**, you cannot extrapolate a fixed efficiency factor all the way to 64 workers.

### 6.1. Little's Law and In-Flight API Calls

If every item makes one API request, target `R = 800` requests/s, and mean response time is `W = 0.25` seconds:

\[
L=R\times W=800\times0.25=200
\]

average **in-flight** requests are needed to sustain that rate in a steady system, assuming one request/item and negligible queuing/throttling.

If the API allows only **20 in-flight requests**, maximum ideal rate under constant latency is:

\[
R_{\mathrm{API}}
\lesssim\frac{20}{0.25}
=80\ \text{requests/s}.
\]

Adding worker threads will never hit 800 requests/s through an API with that quota. You must batch requests, cache/deduplicate validly, reduce call counts, raise quotas, cut latency, or adjust the SLA.

**Note:** Little's law describes steady-state averages; p95/p99 latency, retries, bursts, and queue waits still need headroom. An **80 req/s** rate limit may also be enforced alongside in-flight caps; never derive concurrency without checking rate quotas.

### 6.2. JDBC Connection Hold Time

Suppose in one SQL phase the system executes 80 operations/s, each holding a connection for an average of 35 ms:

\[
L_{\mathrm{JDBC}}
\approx80\times0.035=2.8
\]

busy connections **on average for that phase**, excluding concurrent readers, transaction overlaps, metadata, and spikes.

If workers hold connections while waiting on 400 ms HTTP calls, occupancy jumps to:

\[
L'_{\mathrm{JDBC}}
\approx80\times(0.035+0.400)=34.8.
\]

In that case, moving HTTP outside the transaction slashes connection pressure dramatically **without enlarging the pool**. Always verify when physical connections are actually borrowed and released: entering `@Transactional` does not always grab a physical connection at millisecond zero; instrument accurately.

### 6.3. Ground Resource Sizing in Measurement, Not One Formula

To size accurately:

1. Measure per-worker committed rates and p50/p95/p99 chunk durations.
2. Measure JDBC acquire/hold times and lock waits.
3. Measure HTTP in-flight, rates, p99, and retry amplification.
4. Measure CPU throttling, heap/RSS, GC, and queue age.
5. Sweep C = 1, 2, 4, 8, ... within budget limits.
6. Stop raising C once committed throughput plateaus/drops or errors/rollbacks climb.
7. Retain recovery headroom and validate the end-to-end SLA.

## 7. HikariCP: Sum of All Pools Must Not Exceed DB Budget

A common mistake is choosing `spring.datasource.hikari.maximum-pool-size=30` per pod because the database allows 100 connections, then scaling from 2 to 8 pods and forgetting the combined ceiling jumped to 240.

Formula **summing all pools targeting the same database endpoint**:

\[
C_{\mathrm{total\,configured}}
= \sum_{p=1}^{N_{\mathrm{pods}}}
\sum_{r\in \mathrm{pools}(p)} C_{p,r}
+\sum_{\mathrm{other\,services}} C_s.
\]

Require:

\[
C_{\mathrm{total\,configured}}
\le C_{\mathrm{DB\,connection\,budget}}
\]

when the goal is **never exceeding configured ceilings even if every pool fills simultaneously**. Intentional oversubscription across non-overlapping schedules is possible, yet must be an evidence-backed capacity decision with admission control, **not a default safety assumption**.

### 7.1. Example with a 120-Connection Budget

Database allows at most 120 connections per internal policy:

- Online services: 35.
- Admin/HA/maintenance reserve: 15.
- Batch manager: 4.
- Six worker pods: 10 each.

Total ceiling:

\[
35+15+4+6\times10=114\le120.
\]

This leaves **6 connections of headroom under configured limits**. Still, the DB may hit CPU/lock bottlenecks well before reaching 114; staying below `max_connections` does not prove good throughput.

If scaling worker pods from 6 to 10 while keeping 10 connections/pod, the sum reaches 154, **exceeding the 120 budget**. Lower per-pod pools across total replicas, cap pods, or expand DB capacity after assessment—never tweak `maxPoolSize` on one pod in isolation.

### 7.2. Hikari Timeout Bounds Waiting to Borrow, Not Execution Time

- `maximumPoolSize`: max connections (idle + active) in this pool.
- `minimumIdle`: idle connections the pool tries to maintain when configured.
- `connectionTimeout`: max wait for callers calling `getConnection()` when the pool is full.
- `maxLifetime`: connection retirement policy; not a transaction lifetime limit.
- `leakDetectionThreshold`: flags long-held connections for investigation, though long holds are not always "leaks."
- `idleTimeout` applies per min/max idle policy and Hikari version behavior.

Never "fix Hikari timeouts" by setting `connectionTimeout` to several minutes while the DB is overloaded. That simply makes workers queue longer and worsens SLAs.

### 7.3. Metadata DB Also Consumes Connections

`JobRepository` updates `StepExecution` and `ExecutionContext` periodically, requiring JDBC access. If the metadata DB is separate from the business DB, it has a **second pool budget**; if sharing one database via two Hikari pools, both still share server `max_connections` and IOPS.

If the repository and business data need atomic chunk checkpoints, pick datasources/transaction managers per consistency contract—**never split them solely to separate pools** while ignoring failure windows between business commits and checkpoints.

## 8. Java: Configuring a Bounded ThreadPoolTaskExecutor

Example worker JVM running at most **4 concurrent local partitions**, with a max queue of 16 tasks and no extra burst threads:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
public class BatchExecutorConfig {

    @Bean(name = "partitionExecutor")
    public ThreadPoolTaskExecutor partitionExecutor() {
        ThreadPoolTaskExecutor executor =
                new ThreadPoolTaskExecutor();

        executor.setThreadNamePrefix("batch-partition-");
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(16);
        executor.setKeepAliveSeconds(60);
        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(30);
        // Spring initializes the managed @Bean executor via its lifecycle.
        return executor;
    }
}
~~~

**Limit semantics:**

- Active worker threads in the executor: max **4**.
- Queue holds up to **16** tasks (not 16 active workers).
- Once 4 are active and 16 are queued, additional submissions reject.
- `setAwaitTerminationSeconds(30)` bounds shutdown wait time per executor implementation; it does not guarantee transactions/jobs finish within 30 seconds.
- Never treat rejected tasks as "finished": observe failures, rely on durable state, and retry/restart per Spring Batch/middleware policies.

If you want the executor to expand to max when the queue fills, choose core/max/queue accordingly; never pair a gigantic `queueCapacity` that renders `maxPoolSize` useless.

### 8.1. Never Treat the Executor Queue as a Durable Work Queue

Tasks sitting in `ThreadPoolTaskExecutor`'s RAM **are lost** on a JVM crash. For local partitioning, `JobRepository` stores partition/`StepExecution` metadata for restarts; still, if the manager cannot dispatch/reconcile cleanly after rejections/shutdowns, test that failure path explicitly.

If millions of work items must wait for long periods, use input manifests/partition state or durable broker/DB queues—**never** dump millions of `Runnable`s into an executor queue.

## 9. Java: Wiring Executor Limits into the Partition Manager

A local partitioning manager using the bounded executor:

~~~java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.core.task.TaskExecutor;

@Bean(name = "localPartitionManager")
public Step localPartitionManager(
        JobRepository repository,
        Partitioner immutablePartitioner,
        @Qualifier("workerStep") Step workerStep,
        @Qualifier("partitionExecutor") TaskExecutor executor) {

    return new StepBuilder("localPartitionManager", repository)
            .partitioner("workerStep", immutablePartitioner)
            .step(workerStep)
            .gridSize(16)
            .taskExecutor(executor)
            .build();
}
~~~

`workerStep` must be a `Step` named `workerStep` wired with readers/writers/transaction managers for the right resources; `immutablePartitioner` must produce stable partition names and `ExecutionContext`s for the `JobInstance`. This is a **configuration snippet** for a `@Configuration` class alongside infrastructure beans.

- `gridSize(16)` is an input/hint to the partitioner/handler, **not** a guarantee of up to 16 threads.
- The **4 active** executor cap governs local concurrency here, assuming no second executor runs the same workload.
- A queue of 16 absorbs dispatch bursts, not 16 connections or 16 active workers.
- When the partitioner emits 16 work units for 4 threads, remaining partitions wait; total duration depends on skew.
- A `JobInstance` restart must preserve **identical partition names and ranges**. Never change `gridSize` to emit a different partition plan over old checkpoints.
- If the same executor serves **two concurrent `JobExecution`s**, the four threads are **shared**, not four per job.

### 9.1. Worker Step: Chunk Size Is Not Concurrency

~~~java
@Bean(name = "workerStep")
public Step workerStep(
        JobRepository repository,
        @Qualifier("businessTxManager")
            PlatformTransactionManager businessTxManager,
        @Qualifier("partitionReader")
            ItemReader<SourceRow> reader,
        @Qualifier("businessWriter")
            ItemWriter<SourceRow> writer) {

    return new StepBuilder("workerStep", repository)
            .<SourceRow, SourceRow>chunk(200, businessTxManager)
            .reader(reader)
            .writer(writer)
            .build();
}
~~~

`SourceRow`/reader/writer are application-supplied types and beans; the reader should be `@StepScope` so each partition's `StepExecution` gets isolated state. Raising `chunk(200)` to `chunk(2000)` **creates zero extra worker threads**; it packs more items into one transaction, potentially reducing metadata commit overhead while raising memory, rollback scope, and lock hold times.

### 9.2. Limitations of Multi-Threaded Steps

Adding `.taskExecutor(executor)` to a chunk step runs chunks in parallel. However, stateful readers/writers may not be thread-safe, and chunk completion order becomes non-deterministic. **`@StepScope` does not create a per-chunk-thread bean** when multiple threads share one `StepExecution`.

For inputs requiring deterministic checkpoints, **partitioning with isolated `StepExecution`s** is usually easier to reason about than multi-threaded chunks over a stateful reader. If forced to use a multi-threaded step, verify thread safety and restart semantics with integration tests.

## 10. HTTP Quotas: In-Flight Limits and Rate Limits Are Two Separate Gates

A `Semaphore(4)` in each JVM caps 4 in-flight requests/pod, yet **is not a global rate limiter**. Across six pods, these semaphores yield a 24-request in-flight ceiling, excluding online services.

### 10.1. Example Semaphore at the Service Boundary

~~~java
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

import org.springframework.stereotype.Service;

@Service
public class EnrichmentGate {

    private final Semaphore permits = new Semaphore(3, true);
    private final ExternalEnrichmentClient client;

    public EnrichmentGate(ExternalEnrichmentClient client) {
        this.client = client;
    }

    public EnrichmentResponse fetch(
            long customerId, String idempotencyKey)
            throws InterruptedException {

        boolean acquired = permits.tryAcquire(2, TimeUnit.SECONDS);
        if (!acquired) {
            throw new UpstreamBusyException(
                    "No HTTP concurrency capacity");
        }

        try {
            // Client must have its own connect/read/overall deadlines.
            // If creating side effects, the target must understand idempotencyKey.
            return client.fetch(customerId, idempotencyKey);
        } finally {
            permits.release();
        }
    }
}
~~~

`ExternalEnrichmentClient`, `EnrichmentResponse`, and `UpstreamBusyException` are application-defined types; this illustrates a **concurrency gate**, not a full Spring Batch `ItemProcessor`.

**Crucial condition:** calling `fetch` from an `ItemProcessor` inside an open chunk DB transaction can make threads **hold DB connections/locks while waiting on permits or HTTP**. You capped HTTP yet **choked the JDBC pool**. For slow APIs, stage enrichment **outside open DB transactions** (short claim TX → HTTP outside TX → short persist TX) and handle outcomes within chunks.

### 10.2. Rate Limits Require a Separate Gate

If a partner enforces `R=80 requests/s` system-wide, even with concurrency 18 you must account for bursts/token buckets/windows and `Retry-After`. A semaphore caps only in-flight calls, not completed requests per second: at 10 ms latency, 3 permits can still send ~300 requests/s in steady state.

Options:

- **Cluster-wide limiter** with valid leases/tokens when strict shared quotas are needed.
- **Conservative per-pod budgets** summing under max replicas including rolling deployments; e.g., 5 pods × 10 req/s = 50 req/s under an 80 quota.
- **Centralized ingress/broker dispatcher** regulating requests/s when a single call path exists.
- Libraries like Resilience4j/Bucket4j where fitting, carefully evaluating distributed backing stores; local limiters **do not automatically** become global.

Never drop ad-hoc `Thread.sleep()` calls inside chunk transactions to "rate limit." Backoff needs deadlines, durable retry state, and zero held JDBC locks while sleeping.


## 11. Message Brokers: Consumers, Prefetch, Unacked, and Queue Backlogs

In remote chunking and remote partitioning, middleware distributes work from manager to workers. Yet **consumer count** and **dispatched-but-unacked messages** are two distinct limits.

RabbitMQ example:

- Six worker pods.
- Two consumer sessions per pod.
- `prefetch=10` per configured listener/container/channel semantics.
- Each message carries a multi-item chunk or a partition execution request.

Broker-dispatched **unacked** messages can reach roughly `6×2×10=120` under per-consumer prefetch even while only 12 consumer callbacks execute concurrently. If each message packs 2,000 items and heavy payloads, buffered data across JVMs creates heap pressure and uneven work distribution across workers.

Do not assume `prefetch=10` means the same thing across every broker/driver. RabbitMQ, JMS, and Kafka have different fetch/ack/poll/concurrency mechanics; read your exact transport's contract.

### 11.1. Limits to Synchronize When Using Brokers

| Limit | Meaning | Common Mismatch |
| --- | --- | --- |
| Consumer concurrency | Listener callbacks/consumers running concurrently | Many callbacks contending for the same Hikari pool |
| Prefetch / in-flight fetch | Messages buffered yet unacked | Rising memory, poor fairness, redelivery bursts |
| Broker queue depth | Remaining backlog on the broker | Lag climbs if downstream saturates |
| Producer publish rate | Rate manager dispatches requests | Queue grows faster than workers drain |
| Reply queue retention | Holding replies unconsumed by manager | Stale replies, correlation timeouts |
| DLQ/retry queue policy | Repeatedly failing work | Poison messages looping endlessly |
| Message TTL/deadline | Work lifetime in transport | Work expires before business recovery |

**Never raise prefetch to "speed up" when workers lack DB connections.** Prefetch only pulls more messages into consumer buffers; it never makes the database faster.

### 11.2. ACK After Business Effects and Redelivery

In an at-least-once system:

~~~text
1. Worker receives message.
2. Worker writes DB and COMMITS.
3. Worker crashes before ACK/reply.
4. Broker redelivers message.
5. Another worker may rewrite the same business key.
~~~

Safe behavior requires:

- Durable correlation by job/step/partition/chunk.
- Idempotent writers keyed by business key/source version.
- ACK policies aligned with transaction and reply semantics.
- Bounded redeliveries/backoff/DLQs to prevent retry storms.
- For remote partitions, checking worker liveness/ownership before letting a second worker write the same partition.

Broker ACKs do not replace `JobRepository` checkpoints; checkpoints do not replace business idempotency.

## 12. CPU, Heap, and JVM Thread Budgets

DBs/APIs may bottleneck first, yet memory and CPU still demand budgeting. A pod with a 4 GiB memory limit does not get 4 GiB solely for chunk data.

Consumers include:

- JVM heap (objects, buffers, persistence contexts).
- Thread stacks and native allocations.
- Direct byte buffers (HTTP, broker, NIO).
- JDBC driver/result set buffers.
- Class metadata, JIT, GC, runtime.
- Queued tasks retaining references to payloads.
- Caches, tracing, and logging buffers.
- OS/container memory headroom.

### 12.1. Conditional Memory Budget Formula

Conservative estimate:

\[
M_{\mathrm{peak}}
\approx M_{\mathrm{runtime}}
+ C_{\mathrm{worker}}\times M_{\mathrm{inflight\,worker}}
+ Q_{\mathrm{exec}}\times M_{\mathrm{queued\,task}}
+ M_{\mathrm{broker\,buffers}}
+ M_{\mathrm{headroom}}.
\]

Where `M_inflight_worker` can grow with chunk size `K` and post-deserialization/processing object sizes, though not necessarily linearly when readers stream and writers avoid buffering whole chunks on heap. Measure empirically with JFR/heap profiles.

Example:

- Runtime/caches: 700 MiB.
- 6 workers, each peaking at 120 MiB for chunks/persistence objects.
- Queue + broker buffers: 250 MiB.
- Native, stacks, direct memory, and reserve: 600 MiB.

\[
M_{\mathrm{estimate}}
=700+6\times120+250+600
=2{,}270\ \mathrm{MiB}.
\]

With a 3 GiB container, some headroom remains for unexpected peaks; **never** treat this as an OOM-proof guarantee. An abnormally large JSON payload or partition skew can push `M_inflight_worker` well past the average.

### 12.2. Chunk Size × Worker Count

If a chunk holds `K=500` items, each processed item averages 25 KiB on heap, and 8 chunks are in-flight, item objects alone reach:

\[
8\times500\times25\ \mathrm{KiB}
=100{,}000\ \mathrm{KiB}
\approx97.7\ \mathrm{MiB}.
\]

This is illustrative, **excluding** intermediate copies, persistence contexts, writer buffers, and GC overhead. Raising `K` to 5,000 can jump peak memory dramatically even without changing thread counts.

### 12.3. CPU Quotas and Parallelism

- For CPU-bound `ItemProcessor`s, worker concurrency near effective cores is the starting point for benchmarks.
- For I/O-bound workloads, concurrency can exceed core count without exceeding DB/API/heap budgets.
- Kubernetes CPU limits trigger **CPU throttling**; extra runnable threads create zero extra CPU quota.
- Memory limits are hard container boundaries; `OOMKill` can terminate workers before checkpoints/ACKs.
- GC pauses and context switching climb when spawning excessive threads/objects.

Never apply "threads = cores × 2" blindly across every job. Measure **actual CPU usage, throttling, GC, committed throughput, and p99** on representative workloads.

## 13. Coordinated Backpressure: Accepting Work Matching Processing Capacity

A stable pipeline regulates **intake rate** to match completion capacity. When producers generate `R_in` faster than workers finish `R_out` over time, backlogs grow:

\[
\Delta Q \approx (R_{\mathrm{in}}-R_{\mathrm{out}})\times\Delta t
\]

using consistent units and ignoring idle gaps/spikes. If an API slows from 100 req/s to 30 req/s while the manager keeps publishing 100 req/s for 10 minutes, ideal backlog grows by:

\[
(100-30)\times600=42{,}000\ \text{requests}.
\]

A deep queue can be an **intentional durable buffer** if backed by TTL/retention/SLA planning; never let an in-RAM executor queue silently hold 42,000 tasks that vanish on restart.

### 13.1. Backpressure Layers by Position

| Layer | Limit | Behavior When Full |
| --- | --- | --- |
| Job admission | Max concurrent `JobInstance`s/`JobExecution`s | Defer launch / hold in scheduler queue |
| Partition dispatch | Max active workers/`StepExecution`s | Leave undispatched partitions in durable plan |
| Thread executor | Bounded active threads + queue | Reject / signal error for controlled retry |
| JDBC pool | Max connections + acquire timeout | Lower worker load, inspect SQL/transactions |
| External API | Shared concurrent permits + rate tokens | Stop sending more, back off per contract |
| Broker | Consumers, prefetch, durable queue retention | Slow producer rate or scale budgeted workers |
| Writer DB | Transaction duration / lock budget | Tune SQL/chunk size, lower concurrency |
| Publish | Outbox backlog / ACK confirmations | Retain durable events, retry, and alert |

Not every "full queue" should turn into a `skip`. For mandatory records, capacity exhaustion is a **transient infrastructure failure** or signal to shed load—not a reason to drop business records.

### 13.2. Permit Acquisition Order to Avoid Holding Resources While Waiting

Anti-pattern:

~~~text
BEGIN JDBC TRANSACTION
  acquire JDBC connection + lock row
  wait for HTTP permit (may take 30 seconds)
  make HTTP request
COMMIT
~~~

This creates a long transaction by waiting on another resource while holding DB locks.

Safer pattern:

~~~text
TX claim (short):
  reserve work with stable key/lease
COMMIT

outside DB transaction:
  acquire HTTP permit (bounded wait)
  perform HTTP with overall deadline
  release permit

TX persist (short):
  save response/check lease token
COMMIT
~~~

When no network call is needed, chunk writers only need DB transactions—keep HTTP semaphores off the execution path.

**Never hold DB permits, API permits, and broker permits simultaneously longer than necessary.** If one resource waits on another while holding locks, application-level deadlocks/starvation can strike even when SQL never deadlocks. Separate phases, keep locks brief, and enforce timeouts/`finally`/recovery.

### 13.3. Admission Control Matters Only If Work Is Durable

When the system rejects submissions due to concurrency exhaustion:

- Source items remain in the input snapshot/manifest or durable queue.
- Business state is never marked successful.
- On step failures, `JobRepository` reflects failure and restart eligibility.
- For messages, ACK/requeue policies never drop work.
- For tasks outside Batch, durable retry state exists instead of volatile `Runnable`s inside a JVM.
- Dead-letter/poison queues are never "forgotten" in reconciliation.

Avoid recording `COMPLETED` while thousands of pending work items remain unpublished or unconfirmed.

## 14. Quotas Must Account for Retries, Skips, and Replays

When designing admission, account for **total execution attempts**, not just unique records.

If transient per-attempt failure probability is `p` independently across attempts and up to `k` extra retries are allowed, expected attempts in a simplified model are:

\[
E[A]=1+p+p^2+\cdots+p^k.
\]

With `p=0.2` and `k=3`:

\[
E[A]=1+0.2+0.04+0.008=1.248.
\]

If the system needs **100 unique operations/s**, real request load on the API averages ~124.8 req/s under this assumption. If the quota is only 120 req/s, retries alone can overload the partner. In practice failures **correlate** (API outages, DB deadlock storms), making real amplification worse than the independent model.

### 14.1. Backoff Differs from Concurrency Limiters

- Retry limits bound attempts per operation/context.
- Exponential backoff + jitter spreads retry timestamps apart.
- Rate limiters govern requests/s or burst rates.
- Semaphores govern concurrent in-flight requests.
- Circuit breakers stop sending traffic while a dependency is broken.
- Bulkheads cap resources per downstream so one dependency cannot monopolize the worker pool.

Enforce an **overall retry budget/deadline** per item/job. Retries on `429` must honor valid `Retry-After` headers; `400` schema errors generally should not retry. For side-effecting HTTP POSTs, timeouts can occur **after server execution**, requiring stable idempotency keys or reconciliation before retrying.

### 14.2. Multi-Layer Retries Multiply Load

A manager retries a message 3 times, a worker Step retries DB 3 times, the HTTP client retries API 3 times, and the broker redelivers. When layers retry unconditionally, a single business request can trigger **far more attempts than a single `retryLimit`**.

Map retry ownership explicitly:

~~~text
Scheduler / Job launch retry
  -> Partition/Step restart
      -> Chunk retry
          -> HTTP client retry
              -> Broker request redelivery
~~~

Not all layers apply at once; this models which layers **could** replay work. Assign retry ownership per failure type to specific layers only, backed by a durable total budget and idempotency.

### 14.3. Backpressure Must Prevent Post-Outage Thundering Herds

When a DB recovers, dozens of pods may retry simultaneously:

- Apply jitter to desynchronize retries.
- Ramp concurrency in small steps guided by committed throughput.
- Cap outstanding retries cluster-wide.
- Preserve online traffic reserves.
- Watch DB lock waits and pool pending counts.
- Never throw all `FAILED` partitions into simultaneous restarts without sufficient capacity.

## 15. Synchronizing Limits Across Multiple Pods and Jobs

A `Semaphore(3)` inside one JVM **knows nothing** about how many other pods are running. When scaling horizontally, recalculate global capacity.

Suppose an API grants batch **18 in-flight** after subtracting online usage. With 6 pods and 3 permits each:

\[
6\times3=18.
\]

During a rolling update running 6 old pods and 3 new pods concurrently, the combined local semaphore ceiling becomes:

\[
(6+3)\times3=27,
\]

breaching the 18 batch quota. **Max replicas during rollouts**—not just steady-state replicas—must enter calculations when relying on per-pod quotas.

### 15.1. Three Strategies for Enforcing Global Limits

**A. Conservative static allocation.** Set `perPod = floor(globalBudget / maxSimultaneousPods)` using max surge pods. Simple to operate, though capacity sits idle when fewer pods run.

**B. Centralized orchestration.** One shared gateway/dispatcher holds the in-flight/rate budget across all traffic and enforces admission. Simplifies client quotas yet demands high gateway availability, throughput, and failure policies.

**C. Distributed limiter.** Use a service/Redis/etc. supporting atomic grants/expiries, leases, timeouts, and failover with metrics. Design coordinator-unavailable behavior explicitly: fail-closed, degraded, or fallback budget—avoid defaulting to fail-open and blowing quotas.

Every strategy must enforce **both rate and concurrency if the API publishes both**. A naive Redis increment/decrement counter leaks permits after worker crashes and is unsafe without expiries or reconciliation.

### 15.2. Per-Job Budgets Inside One Pod

Two jobs `dailySettlement` and `historicalBackfill` running inside the same JVM may share:

- `TaskExecutor`.
- Hikari pool.
- API limiter.
- Broker consumer pool.

If both assume "I get 8 workers," combined demand is 16 on an 8-thread executor, letting one job starve the other. Use a **shared admission controller**, per-job quotas, or separate resource pools under an explicit combined budget.

Priority admission fits when daily SLAs outrank backfills, provided aging/quota rules prevent infinite starvation of low-priority work.

### 15.3. JobRepository Metadata Is Also a Shared Resource

When all workers write metadata to one `JobRepository`, adding partitions and chunk commits raises update rates, optimistic locking contention, and connection demand. Never split the repository datasource solely to reduce contention if doing so breaks atomicity between business chunks and checkpoints; evaluate failure windows, idempotent writers, and recovery contracts first.

## 16. Complete Sizing Problem Across All Limits

Assumed workload:

- 2,400,000 items in 50 processing minutes ⇒ `800 items/s`.
- Only **5% of items** call an external API; the rest are pure JDBC.
- API averages 300 ms; batch budget is 18 in-flight and 80 requests/s.
- Six worker pods, 4 partition threads per pod.
- Hikari business pool max 10 connections/pod.
- Manager Hikari pool max 4 connections.
- Business DB max connection budget 120, online 35, HA/admin reserve 15.
- Bounded executor queues.
- API calls execute in a phase **outside DB transactions**.

### 16.1. Check API Capacity

Required API rate:

\[
R_{\mathrm{API\,required}}
=800\times0.05=40\ \text{req/s}.
\]

Average in-flight calls via Little's law:

\[
L_{\mathrm{API}}
\approx40\times0.3=12.
\]

Batch quotas are 18 in-flight and 80 req/s, so **on ideal averages**, 12 in-flight and 40 req/s sit below both bounds. Still verify p99/variance, retry amplification, and bursts: if requests cluster at chunk boundaries, an explicit in-flight/rate limiter remains necessary.

### 16.2. Check JDBC Capacity

Total connection ceiling:

\[
C_{\mathrm{DB,total}}
=6\times10+4+35+15
=114\le120.
\]

That only verifies configured pools stay under max connections in the example; it **does not** prove the DB can commit 800 items/s. Benchmark SQL/locks/IOPS, metadata, cursors, and transaction hold times.

### 16.3. Check Worker Throughput

Six pods × 4 worker threads = **24 active local partition workers** max assuming one executor cap per pod and no extra workers from other steps.

To achieve 800 items/s, average committed throughput per worker must be:

\[
R_{\mathrm{per\,worker}}\approx\frac{800}{24}
\approx33.3\ \text{items/s}.
\]

If each worker measures ≥40 committed items/s under representative load, ideal headroom exists; if the database hits lock contention at 16 workers, **24 workers may run slower than 16**. Never take per-worker throughput at C=1 and multiply by 24 while ignoring contention.

### 16.4. Combined Verification

| Limit | Demand | Budget | Preliminary Conclusion |
| --- | ---: | ---: | --- |
| HTTP rate | 40 req/s | 80 req/s | Theoretical headroom |
| Average HTTP in-flight | 12 | 18 | Headroom exists; p99 test needed |
| Active workers | 24 | 24 | Matches design ceiling |
| JDBC max configured | 114 total incl. online/reserve | 120 | Within configured ceiling |
| DB committed throughput | 800 items/s | Unmeasured | **Feasibility not yet proven** |
| Memory/CPU | Per chunk/payload | Unmeasured | **Feasibility not yet proven** |
| End-to-end SLA | ≤50 min processing | 50 min | Needs retry/recovery headroom |

This coordinates **all limits together**, rather than seeing spare API capacity and blindly adding workers, or seeing free JDBC connections and inflating chunk size.

### 16.5. What If the Workload Shifts to 100% of Items Calling the API?

If all 800 items/s must call the API, an 18 in-flight quota with 0.3 s mean latency gives a theoretical ceiling around:

\[
18/0.3=60\ \text{requests/s},
\]

far below 800 items/s. The job cannot meet its SLA by adding pods, JDBC pools, or CPU. You must change strategy: batch API requests, valid versioned caching/reuse, higher quotas, fewer API calls, or revised SLAs.

**Takeaway:** resource budgets must reflect **the actual fraction of items hitting each resource**, not just total item counts.

## 17. Tying Resource Budgets to Restartability

Concurrency calculations cannot be separated from crash correctness.

### 17.1. Critical Invariants

- Partition names and `ExecutionContext`s must stay stable across `JobExecution`s of the same `JobInstance`.
- A worker crash must not lose pending work sitting in executor RAM; work must live in snapshots/`JobRepository` or durable broker queues.
- JDBC writers must be idempotent by business key/version on replay.
- Never ACK/publish success before business state persists durably per protocol.
- Stale workers must not keep writing the same partition once a new worker starts, unless writers/fencing protect against it.
- Side-effecting APIs must receive stable idempotency keys across retries and restarts.
- Changing executor pool sizes between restarts **must not alter partition plan logic**.
- Lowering concurrency during failures must never drop records or auto-`skip` mandatory data.
- `BatchStatus.COMPLETED` must be paired with business reconciliation before downstream publishing.

### 17.2. Relationship with JobRepository

When `JobRepository` and business writers share **the same datasource/transaction manager**, metadata checkpoints participate in the local chunk transaction. When on two separate databases with local managers, a failure window opens between business commits and checkpoints. Shrinking threads or enlarging Hikari pools **does not** fix that non-atomicity.

Treat the recovery contract as a **first-class design constraint** equal to max connections. Never chase throughput by moving checkpoints to a separate database without evaluating idempotency, outboxes, and reconciliation.


## 18. Synchronizing Hikari, Executor, and Deployment Configurations

A subtle bug occurs when capacity docs state **6 pods × pool 10**, yet Hikari config still says `maximumPoolSize=20`, HPA scales to 10 pods, and rolling updates add surge pods. **One** configuration drift breaks alignment across multiple limits.

### 18.1. Spring Boot Configuration Example (One Boot-Managed DataSource)

~~~yaml
spring:
  datasource:
    hikari:
      pool-name: batch-business
      maximum-pool-size: 10
      connection-timeout: 2000

app:
  batch:
    max-active-partitions-per-pod: 4
    partition-executor-queue-capacity: 16
    external-api:
      max-inflight-per-pod: 3
      max-rate-per-second-per-pod: 10
~~~

This is an **illustrative configuration**, not a complete application: `app.batch.*` keys are custom properties that **do not automatically activate any limiter**. The app needs `@ConfigurationProperties`, validators, and components enforcing them. `spring.datasource.hikari.*` auto-applies only to a properly auto-configured Spring Boot datasource; with multiple custom datasources, configure each `HikariDataSource`/properties binding separately and inspect initialized pools.

In a multi-datasource environment:

~~~text
businessDataSource:
  maximumPoolSize = 10

batchMetadataDataSource:
  maximumPoolSize = 4

externalApiLimiter:
  concurrency permits per pod = 3
  rate tokens per pod = 10/s

partitionExecutor:
  active threads = 4
  queued tasks <= 16
~~~

Do not mistake illustrative property names for official Hikari or Spring Boot keys without wiring. If business and metadata share one JDBC pool, do not double-count the budget; if two pools hit the same DB server, sum both.

### 18.2. Static Budget Validation at Startup

An application validator can check local and environment constraints:

~~~java
public record BatchCapacityLimits(
        int activeWorkers,
        int queuedTasks,
        int jdbcPoolMax,
        int apiInflightPerPod,
        int configuredMaxPods,
        int apiInflightGlobalBudget) {

    public void validate() {
        if (activeWorkers <= 0
                || queuedTasks < 0
                || jdbcPoolMax <= 0
                || apiInflightPerPod <= 0
                || configuredMaxPods <= 0) {
            throw new IllegalArgumentException(
                    "Capacity limits must be positive");
        }

        long maxApiDemand =
                (long) apiInflightPerPod * configuredMaxPods;

        if (maxApiDemand > apiInflightGlobalBudget) {
            throw new IllegalStateException(
                    "API quota would be exceeded at max rollout pods");
        }

        // Do not assume each worker always needs 1 JDBC connection;
        // worker -> pool mapping requires knowing reader/writer/metadata behavior.
    }
}
~~~

This is **compilable pseudocode for validation**, not a substitute for global admission control. `configuredMaxPods` is only a **configured/assumed** number that goes stale if autoscalers/deployments drift; production needs policy tests against live configs and metrics.

To dynamically adjust per-pod budgets with replica counts, implement consistent quota distribution and define coordinator-unavailable fallback behavior. Reading `replicas` once at startup fails whenever pod counts shift mid-job.

### 18.3. Configuration Map and Sources of Truth

| Value | Where Configured | What to Verify |
| --- | --- | --- |
| Max job concurrency | Scheduler / admission service | Are multiple scheduler instances running? |
| Local worker concurrency | `ThreadPoolTaskExecutor` | Active/queue/rejection settings accurate? |
| Partition `gridSize` | Spring Batch Step config | Is the restart plan stable? |
| Business JDBC max | Writer's Hikari datasource | Sum across pods within DB budget? |
| Metadata JDBC max | `JobRepository`'s Hikari datasource | Sharing the same DB/pool? |
| API in-flight/rate | Limiter client / gateway | Local vs. global; max rollout pods? |
| Broker consumers/prefetch | Listener container / client | Excess unacked payloads? |
| CPU/memory | Container manifests / autoscaler | Headroom for JVM heap + native + GC? |
| Retry attempts/deadlines | Step / API client / transport | Nested retries multiplying load? |
| SLA / publish gate | Orchestrator / monitoring | Subtracted recovery and reconciliation time? |

Never let a runbook say "limit is 8" while code, Helm values, and HPA all declare different numbers. A **capacity contract** versioned alongside deployments beats an unowned static spreadsheet.

## 19. Dashboards Verifying Limits Actually Align

Capacity docs matter only when metrics prove **which layer is hitting its ceiling**.

| Group | Suggested Metrics | Signals |
| --- | --- | --- |
| Job | Committed items/s, ETA, `JobExecution`/`StepExecution` status | Making real progress or spinning on retries? |
| Executor | Active threads, pool size, queue depth, rejected tasks | Queue full, max unused |
| JDBC | Hikari active/idle/pending, connection acquire p95/p99 | Pool exhausted or slow SQL/locks |
| DB | Query p95/p99, deadlocks, lock waits, CPU/IOPS | Adding workers only creates contention |
| Metadata | `JobRepository` update duration, failures, optimistic conflicts | Metadata DB is bottleneck |
| API | Requests/s, in-flight, 429/503, p95/p99, retry attempts | Rate/in-flight quota or dependency failure |
| Broker | Ready/unacked, consumer lag, redeliveries, DLQ | Backlog climbing / slow ACKs |
| JVM | Heap used, RSS, GC pauses, thread count | Chunk buffers/queues causing memory pressure |
| Kubernetes | CPU usage/throttling, `OOMKill`s, restart count | Resource limits killing workers |
| Correctness | Unique business keys, version conflicts, outbox pending age | Trading accuracy for throughput? |
| SLA | Time remaining, backlog drain ETA, recovery buffer | Enough time to publish post-reconciliation? |

Exact metric names depend on Spring Boot/Micrometer, Spring Batch observation, Hikari, brokers, and enabled instrumentation. This table lists **what to measure**, not guaranteed metric names.

### 19.1. "High Active Threads" Does Not Prove Efficient Work

If all 16 threads are active yet 12 sit waiting for JDBC connections with 10% CPU and low committed throughput, the system is **queuing at the DB pool**.

If Hikari pending is low yet DB lock waits are high, enlarging the pool makes it worse: the culprit may be long SQL transactions or updates on hot rows.

If API 429s spike while the DB looks healthy, curb HTTP rate/concurrency rather than adding Hikari connections.

If heap climbs alongside executor queue depth, shrink `queueCapacity` or enforce durable backpressure instead of raising `-Xmx` while ignoring pod memory limits.

### 19.2. One-Line-Per-Layer Dashboard

~~~text
Job:         committed 480 items/s | target 800 | ETA +45m
Workers:     active 24/24, queued 16, rejected 5/min
Business DB: Hikari active 10/10, pending 14, SQL p99 2.3s
Metadata:    update p99 20ms, pending 0
API:         rate 39 req/s, inflight 7/18, 429 0
Broker:      queue age stable, redelivery low
CPU:         20% utilization, GC low

Preliminary assessment:
  Business DB/connection hold or SQL contention is the primary limiter.
  Raising worker count will not help; inspect locks/SQL/transaction duration.
~~~

This is a **hypothetical scenario**. To diagnose accurately, inspect connection acquisition vs. hold time, locks, query plans, and traces before deciding to shrink chunk sizes or tune indexes.

## 20. Stepped Benchmarking and Controlled Failure Testing

Never test only the **happy path**. A configuration meeting SLAs when APIs behave normally yet triggering a retry storm on 429s is not safe enough.

### 20.1. Load Matrix

Run the same immutable snapshot across permitted concurrency levels, for example:

| Run | Local Workers/Pod | Pods | Chunk Size | What to Measure |
| --- | ---: | ---: | ---: | --- |
| A | 1 | 1 | 200 | Per-worker baseline |
| B | 2 | 2 | 200 | Low-scale behavior |
| C | 4 | 2 | 200 | Does contention start? |
| D | 4 | 4 | 200 | Do cluster quotas hold? |
| E | 4 | 6 | 200 | Peak rollout budget |
| F | 4 | 6 | 500 | Transaction/heap/commit tradeoff |
| G | 4 | 6 | 200 | API throttle + DB slowdown injection |

Never run tests exceeding live quotas: if six pods × 3 HTTP permits = 18 and rolling updates surge, cap max pods or use an isolated test environment. Keep data sources, indexes, cache warmup, and workload profiles comparable across runs.

### 20.2. Fault Injection Matrix

| Failure | Simulation Method | Acceptance Invariant |
| --- | --- | --- |
| DB connection saturation | Shrink pool in test environment | Bounded pending, explicit errors, zero dropped work |
| DB lock contention | Two workers contending on hot rows | Bounded retries/backoff, no deadlock storms |
| Slow metadata DB | Delay repository writes | Accurate checkpoints, no false completion |
| API p99 latency spike | Mock API 10s delay | HTTP permits bounded; JDBC TXs unheld if phased |
| API rate limit | Emit 429 + `Retry-After` | Request rate drops, zero retry storms |
| API 503/outage | 100% failures for 1 minute | Circuit breaker/backoff and durable work state |
| Excess consumer prefetch | Raise payload/prefetch in test | Memory budget catches overflow, config lowered |
| Lost broker ACK | Publish/consume then drop ACK | Redelivery creates zero duplicate effects |
| Executor rejection | Fill queue then submit more | Work has recovery path; never marked `COMPLETED` |
| Worker `OOMKill` | Kill pod mid-chunk | Restarts at exact checkpoint, writer idempotent |
| Horizontal rollout surge | Run old+new pods together | Global DB/API quotas still respected |
| Multiple jobs | Daily SLA + backfill together | Per-job admission protects priority job |
| Crash after DB commit | Kill before checkpoint/reply | Safe replay or reconciliation detects drift |
| Partition plan drift | Alter manifest between restarts | Fails closed, never silently repartitions |
| Shutdown under load | Graceful `SIGTERM` then timeout | Zero lost durable messages/partitions |
| Retry budget exhausted | Prolonged dependency outage | Clean failure, DLQ/quarantine per policy, no infinite loops |

### 20.3. Benchmark Evaluation Criteria

A passing run must satisfy all of the following simultaneously:

1. **Accurate business outputs** across unique keys, versions, totals, and invariants.
2. **Committed throughput** meets target with headroom (never rely on read attempts).
3. **End-to-end SLA** covering processing, retries, validation, publishing, and recovery.
4. **Zero quota breaches** across DB connections, API rate/in-flight, broker limits, CPU/RSS.
5. **Zero unbounded queue growth**; backlogs drain within ETA.
6. **Bounded rollbacks/retries**, never duplicating side effects.
7. **Restart matches clean run** under fault injection.
8. **Metadata/`JobRepository`** accurately reflects progress.
9. **Rejected/dead-lettered work** retains an owner and recovery path.
10. **Worker scaling/rollouts** preserve quotas and partition identities.

A configuration that runs 30% faster yet creates duplicate payments or loses items on crashes **fails**.

## 21. Runbook When the Job Slows Down and Multiple Resources Error Together

A practical investigation sequence:

1. **Lock down identity:** job name, `JobInstanceId`, snapshot, partition plan, active `JobExecution`s.
2. **Measure committed throughput:** is it genuinely dropping, or are `readCount`/attempts merely inflating?
3. **Pinpoint the saturated layer:** executor active/queued/rejected, Hikari pending, DB locks, API 429s, broker unacked, CPU throttling, or RSS.
4. **Check true concurrency:** active workers across all pods plus competing jobs sharing pools.
5. **Audit rollout quotas:** old+new pods, HPA max replicas, online traffic reserves.
6. **Compare resource hold times:** JDBC acquire/hold, chunk transaction p99, HTTP p99, broker ACK lag.
7. **Check retry amplification:** are transient errors retrying unboundedly across multiple layers?
8. **During active overload:** reduce admission/worker concurrency per proven procedure; never raise every pool at once.
9. **Preserve durability:** never ACK/drop items when shedding load; keep remaining work in `JobRepository`/queues.
10. **If API quota:** enforce shared limiters, `Retry-After`, fewer pods/permits—skip pointless JDBC tweaks.
11. **If DB contention:** audit transaction boundaries/SQL/indexes/lock ordering; shrink chunk/worker concurrency when needed.
12. **If metadata bottleneck:** measure `StepExecution`/context update latency and repository pool; test chunk/partition sizes.
13. **If memory:** lower chunk size/prefetch/queue/concurrency before raising container limits.
14. **If workers crashed:** check `STARTED`/`UNKNOWN` states, liveness, and side effects before restarting.
15. **Reconcile outputs:** business keys, source versions, outbox events, totals, checksums.
16. **Change one parameter per turn:** record before/after committed throughput, error rates, and SLA ETA.
17. **Update the capacity contract:** per-pod/cluster limits, max rollout pods, and alert thresholds.

### 21.1. Decisions Never to Make Under Incident Pressure

- Raising `maximumPoolSize` across all worker pods while DB `max_connections` nears saturation.
- Raising consumer counts and prefetch while business writers are blocked on locks.
- Enabling infinite retries hoping "the job will heal itself."
- Disabling timeouts or making queues unbounded to hide errors.
- Calling HTTP inside chunk transactions with `Thread.sleep()` to wait for quotas.
- Changing partition ranges/keys mid-restart to "rebalance."
- Moving metadata to another DB without idempotency/reconciliation.
- Editing `BATCH_STEP_EXECUTION.STATUS` directly to bypass `FAILED`.
- Skipping reconciliation simply because `BatchStatus.COMPLETED` appeared.

### 21.2. When Should You Lower Rather Than Raise Worker Count?

Lower worker concurrency when:

- DB lock waits/deadlocks grow faster than committed throughput.
- Hikari pending is high despite low CPU.
- HTTP 429/503s and retry storms climb.
- Broker redelivery/unacked backlogs swell due to slow consumers.
- Heap/RSS or GC pauses climb with in-flight chunks.
- Metadata DB update p99 crosses safe bounds.
- Concurrency is saturated yet downstream throughput stays flat.

Raise worker count only when **the true bottleneck has headroom** and cluster-level benchmarks prove output and SLA improve.

## 22. Common Misconceptions

| Claim | Correction |
| --- | --- |
| "An executor with 32 threads runs 32 concurrent DB writes." | Only if JDBC pools/DB truly sustain it and writer transactions align. |
| "`gridSize` equals max worker threads." | `gridSize` governs partition slicing/dispatch; executor/remote worker capacity is separate. |
| "Chunk size is concurrency." | Chunk size is items per commit, not a thread limit. |
| "Bigger queues are safer." | In-RAM queues hide overload, inflate latency/memory, and lack durability. |
| "`MaxPoolSize=32` ensures the executor uses 32 threads." | Unbounded queues can pin the executor at core threads. |
| "`throttleLimit` is the new standard for Spring Batch 5.2." | Deprecated since 5.0; design appropriate bounded execution instead. |
| "Hikari `connectionTimeout` is the transaction timeout." | It only limits wait time to borrow a connection. |
| "Each pod has pool 10, so the DB only needs 10 connections." | Total pools sum across pods, jobs, and services. |
| "Same DB URL means shared transactions." | Separate connections/pools/managers remain independent. |
| "A 3-permit Semaphore caps the cluster-wide API at 3 calls." | Each JVM gets 3; multiple pods add up. |
| "Concurrency limit 20 means max 20 req/s." | Concurrency and rate are two different units. |
| "On HTTP 429, add threads to retry faster." | Increases load; honor `Retry-After` and rate budgets. |
| "Prefetch 100 is always faster than 10." | Can grow unacked backlogs, memory, and unfairness. |
| "Adding connections always speeds up the DB." | The DB can hit CPU/lock/IOPS contention earlier. |
| "Low CPU means plenty of spare capacity." | Workers may be blocked on DB/API/broker/locks. |
| "Giving every job the same worker count is fair." | Jobs have different workloads/SLAs and need quotas/admission. |
| "`retryLimit` 3 guarantees max 3 calls system-wide." | Multiple layers and `JobExecution`s can retry. |
| "Zero rejected tasks means no overload." | Unbounded queues can silently pile up backlogs. |
| "Adding pods does not affect partner APIs." | Global in-flight/rate demand rises; rolling surges add more. |
| "`COMPLETED` means events processed exactly once." | Requires business reconciliation and consumer idempotency. |

## 23. Pre-Production Checklist

- [ ] Maintain a resource budget ledger by **cluster, pod, job, and phase**.
- [ ] Accounted for online traffic, admin/HA reserves, and max rollout pods.
- [ ] Worker concurrency stays within executor active caps and CPU/memory budgets.
- [ ] Executor queues are bounded; rejections/overload have durable recovery paths.
- [ ] No reliance on deprecated `throttleLimit` as the sole control.
- [ ] `gridSize` is not confused with threads/pods; partition manifests remain stable.
- [ ] Chunk size benchmarked against memory, commit overhead, locks, and rollback scope.
- [ ] Hikari pools across **all pods/managers/services** fit inside the DB connection budget.
- [ ] Reader cursors and `JobRepository` have pool budgets if needing separate connections.
- [ ] JDBC connection hold p99 is not stretched unreasonably by network waits.
- [ ] APIs enforce both in-flight caps **and** rate caps whenever contracts require both.
- [ ] Shared quota accounting works across autoscaling and rolling-update surges.
- [ ] HTTP deadlines/retries/backoff are finite; API idempotency keys remain stable.
- [ ] Broker consumer concurrency/prefetch/unacked counts sized to memory and downstream capacity.
- [ ] Cross-layer retries do not amplify load past quotas; DLQs/quarantines have owners.
- [ ] Admission control protects daily SLAs from backfill jobs.
- [ ] CPU throttling, heap/RSS, GC, and executor queue age measured at peak.
- [ ] Early alerts set for DB lock waits, Hikari pending, API 429s, broker lag, and OOM.
- [ ] Capacity contract kept synchronized with configs/deployments, not a stale static doc.
- [ ] Resource limits tested under slow/unavailable dependencies.
- [ ] Shutdowns and worker crashes never lose work sitting in memory.
- [ ] `JobRepository` metadata and business writer transaction/restart semantics verified.
- [ ] Writers are idempotent by business key/version; external side effects use outbox/inbox where needed.
- [ ] Every benchmark measures committed throughput and output correctness.
- [ ] Never publish `JobExecution` outputs solely on `COMPLETED` status before reconciliation passes.

## 24. Self-Check Questions

1. Why does raising `ThreadPoolTaskExecutor.maxPoolSize` fail to raise throughput when the queue is huge?
2. How do `gridSize`, `chunk(200)`, and worker thread count differ?
3. With 8 pods each at Hikari max 15, manager max 5, and online services using 20, what is the group's connection ceiling?
4. An API allows 20 in-flight and 60 req/s. If each request takes 1 second, do you still need both limits?
5. Why can `Semaphore(3)` across 6 pods produce up to 18 concurrent HTTP calls?
6. During a rolling update with 6 old pods + 3 new pods, per-pod permits = 3, and global budget = 18, by how much is the budget breached?
7. What does Hikari's `connectionTimeout` limit?
8. If chunks hold JDBC connections across 400 ms HTTP calls, should you enlarge the pool or change transaction boundaries first?
9. With an 800 items/s target and each worker reaching 160 items/s at zero contention, what is the ideal worker count?
10. Assuming 70% parallel efficiency, roughly how many workers are needed per the lesson's estimation method?
11. Using Little's law, how many average in-flight HTTP calls are needed for 40 req/s at 300 ms average latency?
12. With six pods × pool 10, manager pool 4, online 35, reserve 15, and DB budget 120, how much connection ceiling headroom remains?
13. Why do 64 worker threads not necessarily improve a CPU-bound batch on 4 vCPUs?
14. Why can overly high prefetch cause OOM even when consumer concurrency stays constant?
15. An API outage yields `p=0.2` with three extra retries: what are expected attempts under the independent model?
16. Why is one Step's `retryLimit` not necessarily the operation's lifetime retry budget?
17. When an executor rejects a partition task, what must remain durable?
18. What failure window can occur when `JobRepository` and business DB use different datasources?
19. Which metrics tell whether the DB pool or API quota is hitting its ceiling?
20. Why is `BatchStatus.COMPLETED` insufficient to prove zero missing/duplicate business records?
21. When a job slows down, should you watch "read attempts" or "committed unique records" throughput?
22. Does setting `app.batch.external-api.max-rate-per-second-per-pod` in YAML automatically create a rate limiter?
23. Why must max replicas during rolling updates be included in quota calculations?
24. When is lowering concurrency a better safeguard than enlarging the JDBC pool?

**Answer hints:** (1) Tasks queue before the executor scales past core. (2) Grid slices work, chunk is the commit interval, threads are real concurrency. (3) `8×15+5+20=145` (excluding other reserves). (4) Yes; concurrency ideally caps around 20 req/s under that assumption, yet rate remains a separate contract. (5) Each JVM holds its own permits. (6) 27 - 18 = 9 in-flight over budget. (7) Time spent waiting to borrow a connection. (8) Shorten transactions and call APIs outside DB TXs first. (9) `ceil(800/160)=5`. (10) `ceil(800/(160×0.7))=8`. (11) `40×0.3=12`. (12) `120-(60+4+35+15)=6`. (13) CPU quota/throttling and context switching. (14) Buffering unacked payloads. (15) `1.248` attempts. (16) Multiple retry layers and `JobExecution`s exist. (17) Partition manifest, metadata/work queue for restarts. (18) Business commit before checkpoint or vice versa. (19) Hikari pending/lock waits vs. HTTP 429/in-flight/p99. (20) Reconciliation is required. (21) Committed business records. (22) No, custom properties require wired enforcement code. (23) Old+new pods consume permits simultaneously. (24) When locks/retries/pool contention rise without improving committed throughput.

## References

- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): multi-threaded steps, partitioning, `gridSize`, pooled resources, and `throttleLimit` deprecation notes.
- [Spring Batch 5.2 — Chunk-oriented Processing](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing.html): commit intervals and transaction boundaries.
- [Spring Batch 5.2 — Restarting a Step](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/restart.html): checkpoints and `ExecutionContext`.
- [Spring Batch 5.2 — Configuring a JobRepository](https://docs.spring.io/spring-batch/reference/5.2/job/configuring-repository.html): metadata transactions and isolation.
- [Spring Framework — ThreadPoolTaskExecutor](https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/scheduling/concurrent/ThreadPoolTaskExecutor.html): core/max threads, `queueCapacity`, task rejection, and shutdown.
- [Spring Framework — TaskExecutor / TaskScheduler](https://docs.spring.io/spring-framework/reference/integration/scheduling.html): executor implementations and task scheduling.
- [HikariCP — README, Configuration Knobs](https://github.com/brettwooldridge/HikariCP): `maximumPoolSize`, `connectionTimeout`, `minimumIdle`, and connection lifetimes.
- [HikariCP — About Pool Sizing](https://github.com/brettwooldridge/HikariCP/wiki/About-Pool-Sizing): pool sizing is a capacity decision, not bigger-is-better.
- [Spring Batch Integration — Remote Chunking](https://docs.spring.io/spring-batch/reference/5.2/spring-batch-integration/sub-elements.html): middleware/remote worker model and reply handling.
- [Spring AMQP — Listener Concurrency](https://docs.spring.io/spring-amqp/reference/amqp/listener-concurrency.html): consumer concurrency and listener configuration.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): prefetch and unacknowledged deliveries.
- [Kubernetes — Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): CPU/memory requests/limits, throttling, and OOM.
- [Resilience4j — Rate Limiter](https://resilience4j.readme.io/docs/ratelimiter): rate control and in-app limits.

**Key takeaway:** Effective Spring Batch scaling requires **one coherent resource budget from Job admission → partition/thread executor → JDBC/`JobRepository` → HTTP quotas → broker → CPU/heap**, enforced **cluster-wide including rolling updates**, rather than enlarging individual pools in isolation. `gridSize`, chunk size, thread count, connection pool size, queue capacity, API in-flight calls, and requests/s are **distinct quantities**. Design bounded concurrency, durable backpressure, short transactions, idempotency, and controlled retry budgets; increase worker counts only when **committed throughput, output correctness, and SLAs** are verified through benchmarks and fault injection.
