# Analyzing Shared Resource Limits When Scaling Spring Batch

## Learning Objectives

After this lesson, you will be able to:

- Identify **shared resources** across workers, partitions, flows, `JobExecution` instances, replicas, and other applications: CPU, heap, thread pools, JDBC connections, locks, I/O, `JobRepository`, network, brokers, and APIs.
- Distinguish resource allocation **within one process** from physical limits or quotas **across the entire system**.
- Build a resource budget, compute maximum workers against the bottleneck, and reserve headroom when running multiple concurrent jobs.
- Spot signs of saturation, growing queues, lock contention, retry storms, and partition load skew from real measurements.
- Choose among multi-threaded steps, parallel steps, partitioning, and distributed workers based on source/target constraints.
- Set executor, pool, concurrency, and operational limits to raise throughput while preserving thread safety, restartability, and data accuracy.

## 1. Why Do Shared Resources Govern Scalability?

Suppose a job imports 12 million orders from PostgreSQL, normalizes the data, and writes to a target table. Starting with one worker, the job runs correctly yet misses its deadline. Scaling to eight partitions raises application CPU moderately; however, completion time drops only slightly, and intermittent `SQLTransientConnectionException` errors, deadlocks, and heavy retries appear.

The likely cause is: **workers run separately yet compete for the same database**, connection pools, locks, storage, and Spring Batch metadata. Adding workers only increases requests hitting the bottleneck—it does not add capacity to that bottleneck.

In the **SPRING_BATCH_SCALING_OPERATIONS** module, resource analysis must precede choosing multi-threaded steps, parallel steps, partitioning, or distributed models. Those architectures change where and how work executes, but they do not automatically multiply database throughput, network bandwidth, or API quotas.

~~~mermaid
flowchart TD
    J["Scheduler → Spring Batch Job"] --> M["Manager Step / Split"]
    M --> W1["Worker / Flow 1"]
    M --> W2["Worker / Flow 2"]
    M --> W3["Worker / Flow N"]
    W1 --> CPU["CPU / RAM / Thread pool"]
    W2 --> CPU
    W3 --> CPU
    W1 --> DB["DB connections, locks, I/O"]
    W2 --> DB
    W3 --> DB
    W1 --> API["API / Network / Broker"]
    W2 --> API
    W3 --> API
    M --> JR["JobRepository metadata"]
    W1 --> JR
    W2 --> JR
    W3 --> JR
~~~

The core question is: **at the planned concurrency level, does total resource demand exceed any shared limit?** If so, the architecture must introduce backpressure, cap concurrency, or expand that underlying resource.

## 2. Defining the Sharing Scope of Each Resource

A limit is meaningful only once you specify **who shares it** and **where the cap applies**.

| Resource | Typical Sharing Scope | Signs of Overload |
| --- | --- | --- |
| CPU / container CPU quota | Threads within a process/pod, processes on a node | CPU throttling, rising processor latency, high run queue |
| Heap, direct memory, GC | All workers/flows inside the JVM | GC pauses, growing heap after chunks, `OutOfMemoryError` |
| `TaskExecutor` / thread pool | Tasks sharing the same executor inside the JVM | Active threads hit max, queue grows, tasks rejected |
| JDBC connection pool | Operations sharing **the same `DataSource` instance** in one process | Pending connections, connection acquisition timeouts |
| DB session limit | **All pools** from every pod/app connecting to the DB | Sessions near `max_connections`, overloaded backend |
| DB locks, WAL, storage IOPS | Read/write transactions on the same DB, tables/indexes | Lock waits, deadlocks, I/O latency, slow commits |
| `JobRepository` | Jobs/workers sharing metadata repository | Slow metadata SQL, conflicts, heavy commit/partition updates |
| Network, object storage | Pod/node/VPC, shared endpoint, bucket, or device | Saturated bandwidth, request latency, throttling |
| Broker partitions / consumer quotas | Workers sharing a topic, queue, or consumer group | Lag, rising in-flight messages, redeliveries |
| API rate limit | API key, account/tenant, IP, or contracted endpoint | HTTP 429, timeouts, rising retries |
| Business keys | Same account, tenant, summary row, or output file | Lost updates, lock contention, order-dependent outcomes |

**Important:** a `HikariDataSource` with `maximumPoolSize=10` per replica does not create a ten-connection pool **for the entire cluster**. With three identical replicas, total connections can reach thirty, excluding separate pools for `JobRepository` or other apps.

Similarly, `gridSize=16` specifies the planned partition count; actual concurrent tasks still depend on `PartitionHandler`, `TaskExecutor`, remote workers, and deployment limits. Never assume `gridSize` equals actual connection count without measuring.

### "Private" Resources That Still Create "Shared" Contention

Each partition having its own `StepExecution` and `@StepScope` reader can still hit **the same** DB. Dedicated reader beans isolate worker cursor state, yet they do not remove storage limits, connection limits, or row contention.

Chunk transactions for partition A and partition B are separate transactions. If both update the same summary row, one transaction can block the other or deadlock, even though the two partitions read non-overlapping IDs.

## 3. Analyzing Both Baseline and Peak Workloads

Do not simply note "this job needs eight connections." Map everything that can run **concurrently** during the batch window:

- Batch service replica count, concurrent `JobExecution` instances allowed, and max flows/partitions per job.
- Read/write traffic from user-facing APIs, other CDC/ETL pipelines, reporting, OLTP transactions, and DB maintenance.
- Remote workers, message consumers, and services sharing API keys or storage.
- Connections held by readers, writers, checkpoints/metadata, health checks, and administrative tasks.
- Buffer/cursor counts, chunk sizes, p95/p99 payloads, lock hold durations, and live object sizes in heap.
- Volume spikes (end-of-day/month-end), post-timeout retries, and multi-day catch-up runs.

A resource table should list **limit**, **reserved background load**, **remaining available capacity**, and **headroom**. You may need separate tables for CPU, DB, broker, and APIs because you cannot add "connections" and "requests/s" into one number.

| Example Resource | Verified Limit | Background Load / Reserved | Initial Batch Budget |
| --- | ---: | ---: | ---: |
| DB connections | 100 max sessions | 64 sessions for other apps and ops | 36 sessions |
| Node CPU for batch | 16 available vCPUs | 4 vCPUs for other services | 12 vCPUs |
| External API | 500 requests/second per API key | 200 requests/second from realtime | 300 requests/second |
| DB writer | 1,500 sustained equivalent writes/second | Measured under concurrent load | Must not plan above 1,500/s |
| Shared storage | 800 MiB/second measured max read | 450 MiB/second other traffic | 350 MiB/second before headroom |

These figures are **lesson assumptions**, not standard Spring Batch defaults. Specifically, `max_connections` is a session cap, **not** proof that the DB performs efficiently at that session count; CPU/I/O saturation or lock contention can occur much earlier.

### When Multiple Jobs Run Together

Suppose each job has four partitions. If the scheduler allows two concurrent `JobExecution` instances and each uses a dedicated four-worker executor, concurrent workers can rise to eight. If two replicas also pick up schedules, total concurrency climbs further. Limiting to "four workers/job" does not enforce "four workers/cluster."

Resource analysis must model **maximum concurrency**, including catch-up jobs, retries, restarts, and rolling deployments where two application versions run side by side. Manual API triggers must also obey resource policies.

## 4. Calculating a System-Wide DB Connection Budget

### 4.1. Budget Formula

Let:

- `C_batch`: total DB sessions allocated to batch after subtracting other systems and ops overhead.
- `P`: number of concurrent batch replicas.
- `F`: fixed connections reserved **per replica**, outside per-worker usage.
- `c`: **peak observed/estimated** concurrent connections required per worker during normal operation.
- `h`: fraction of variable connection budget reserved as headroom.

If each replica runs `w` concurrent workers, a simple upper-bound model is:

~~~text
C_fixed = P × F
C_variable = C_batch - C_fixed

P × w × c ≤ C_variable × (1 - h)

w_max = floor(C_variable × (1 - h) / (P × c))
~~~

Ensure `C_variable > 0`. This formula assumes homogeneous replicas, uniform worker demand, and that `c` accounts for all simultaneous connections. When using multiple datasources (business DB, `JobRepository` DB, audit DB), build a **separate budget per DB**.

### 4.2. Example: Two Replicas and a Shared Pool

Suppose the DBA confirms that out of 100 DB sessions, 64 must be reserved for other apps/ops, leaving `C_batch=36`. Batch runs **2 replicas**, each needing roughly **4 fixed connections** for non-worker tasks. Observation shows a worker can hold **2 connections simultaneously** (for example, a reader cursor and a write transaction on two connections, depending on driver and configuration). To leave 25% of variable connections as headroom:

~~~text
C_fixed     = 2 × 4 = 8
C_variable  = 36 - 8 = 28
Headroom    = 25% of C_variable

Max total workers within budget
    = floor(28 × 0.75 / 2)
    = floor(10.5)
    = 10 workers

Balanced across 2 replicas: max 5 workers / replica.
Expected connections = 8 + (2 × 5 × 2) = 28
Remaining = 36 - 28 = 8 sessions within the batch allocation.
~~~

If bumped from **5 to 8 workers per replica** under the same 2 connections/worker assumption:

~~~text
C_needed = 2 × 4 + 2 × 8 × 2 = 40
40 > 36  → exceeds the batch session budget.
~~~

The system may begin waiting on connections or encroach on sessions reserved for other services. Raising `maximumPoolSize` on each replica does not increase the DB's `max_connections`.

**Assumption warning:** connections per worker depend on cursor vs. paging readers, the transaction manager, datasource sharing, how readers acquire connections, pool sizing, and retries. Some setups use only one concurrent connection per worker, while others need more. Calibrate the formula using **peak usage measured under real workloads** rather than hardcoding `2` as a constant.

### 4.3. Relationship Between Thread Pools, Connection Pools, and the DB

~~~mermaid
flowchart LR
    E["Executor: max 5 workers / replica"] --> H["JDBC pool: per-replica cap"]
    H --> G["DB server: system-wide session limit"]
    E --> Q["Bounded task queue"]
    G --> L["DB CPU, locks, WAL, and I/O"]
~~~

Increasing threads before checking `C_needed` can build long connection queues and trigger timeouts. Enlarging the pool only helps workers acquire connections faster **if the DB has remaining capacity**. Raising `max_connections` while storage is already saturated can worsen lock waits and latency.

Specifically, if **the same pool** supplies both long-lived cursor-reader connections and writer transaction connections, a worker can block waiting for a second connection while still holding its first connection. If the pool is too small and many workers each hold one connection while waiting for another, the system risks stalling/deadlocking. Inspect your specific reader/driver setup, consider paging readers, cap concurrency, or separate/optimize datasource usage.

## 5. DB Bottlenecks Go Beyond Connection Counts

### 5.1. Locks and Data Contention

Two partitions reading non-overlapping inputs can still write to the same summary row:

~~~sql
-- Two workers update the same row for 2026-11-25.
UPDATE daily_summary
SET total_amount = total_amount + :amount
WHERE business_date = :businessDate;
~~~

The database serializes transactions on this row using locks; throughput barely scales even while application CPU sits idle. If earlier writer logic reads the value and updates in two SQL statements without proper locking, lost updates can also occur.

Business-appropriate solutions include having each worker write **partial aggregates** keyed by `(businessDate, partitionId)` followed by a reduce/merge step after partitions complete, or using atomic updates while measuring lock contention. Also check idempotency: `total_amount = total_amount + :amount` is unsafe if a chunk replays after a failure outside the transaction.

### 5.2. Queries and Indexes

When each worker runs:

~~~sql
SELECT order_id, payload
FROM source_order
WHERE order_id >= :fromId
  AND order_id < :toId
ORDER BY order_id;
~~~

An appropriate index on `order_id` helps bound rows scanned. If the DB planner still chooses a full table scan per partition, eight workers turn one scan into eight competing I/O scans. Use `EXPLAIN (ANALYZE, BUFFERS)` on a representative dataset to check execution plans, buffers read, and timing. Avoid running `EXPLAIN ANALYZE` on destructive write queries in production because it **actually executes** the statement.

Long-lived cursor readers can hold sessions, transactions, or snapshots depending on configuration, creating VACUUM or lock pressure. Paging readers incur query overhead and require a unique sort key; choose based on measurements and restart correctness.

### 5.3. Commits, WAL, and IOPS

If a worker issues one SQL statement per item, the writer may be bottlenecked by round trips and WAL flushes. `JdbcBatchItemWriter` or JDBC batch updates can cut overhead where suitable. Still, overly large chunks prolong transactions, hold locks longer, increase heap usage, and raise rollback rework on failure.

A simple relationship:

~~~text
R_effective ≤ min(R_read, R_process, R_write, R_external)
~~~

All `R` terms must be converted to **the same work unit** and measured under concurrent load. A write rate of `1,500 SQL ops/s` does not automatically equal `1,500 orders/s` if each order issues three writes.

## 6. CPU, Memory, GC, and Container Limits

### 6.1. CPU Can Exhaust Even When Workers Wait on I/O

If an item averages `5 ms CPU` in the processor and the target is `2,000 items/s`, ideal processor-only CPU demand is:

~~~text
CPU busy ≈ 2,000 × 0.005 = 10 CPU-cores
~~~

To operate around 70% utilization instead of hugging 100%, provisioned demand is roughly `10 / 0.70 ≈ 14.3 cores`, excluding readers, writers, GC, and overhead. If a container is capped at 8 CPUs, increasing from 8 to 32 CPU-bound threads creates no extra cores; it increases context switching or CPU throttling.

With container **CPU quotas**, monitor `throttled_time` and actual CPU usage, not just physical node cores. Remote partitioning can add CPU across multiple machines when distribution fits, yet still must obey shared DB/API bottlenecks.

### 6.2. Memory Does Not Scale "For Free"

Memory usage can grow with:

- `chunkSize × workerCount × in-memory item size`.
- Reader/writer buffers, JDBC fetch size, caches, HTTP requests/responses, serialization buffers.
- Thread counts and stacks, queued unstarted tasks, and uncommitted batches.
- Object graphs larger than raw payload sizes, GC retention, and direct buffers.

For example, one replica runs five workers, each holding up to 200 items with an **actual average heap size** of 64 KiB:

~~~text
5 workers × 200 items × 64 KiB ≈ 62.5 MiB
~~~

That covers only the item payloads counted directly; actual heap also holds buffers, writers, auxiliary maps, JVM overhead, and GC headroom. If p99 payloads are far larger than p50, never size against p50 and risk an `OutOfMemoryError`.

Executor queue caps also matter: thousands of queued `Runnable` tasks capturing large closures/payloads can exhaust heap before workers even pull them. Apply backpressure **before** materializing excessive items/tasks in memory.

### 6.3. Choosing Appropriate Time Granularity

CPU saturation, GC pauses, and DB latency can appear in bursts. Inspect **p95/p99 chunk duration** and end-to-end job duration, not solely one-minute CPU averages. A 30-second GC pause right near the SLA deadline matters more than a healthy daily average throughput.

## 7. Executors and Nested Concurrency Layers

Inside a single job, three concurrency layers can exist:

1. **Parallel steps:** `split` runs multiple flows simultaneously.
2. **Partitioning:** each flow runs a manager step spawning multiple worker steps.
3. **Intra-worker parallelism:** workers process items/chunks/processors concurrently depending on architecture and Spring Batch version.

Total concurrent tasks can multiply across layers if they use independent executors and resources permit. Suppose two flows each have four partitions: up to **eight worker partitions** can run concurrently, excluding orchestration threads. If two `JobExecution` instances run together, demand multiplies again.

~~~mermaid
flowchart TD
    J["One JobExecution"] --> S["split"]
    S --> F1["Flow A"]
    S --> F2["Flow B"]
    F1 --> M1["Manager A: 4 partitions"]
    F2 --> M2["Manager B: 4 partitions"]
    M1 --> A1["A0"]
    M1 --> A2["A1"]
    M1 --> A3["A2"]
    M1 --> A4["A3"]
    M2 --> B1["B0"]
    M2 --> B2["B1"]
    M2 --> B3["B2"]
    M2 --> B4["B3"]
~~~

**Never blindly sum `gridSize` across flows if one shared executor caps concurrent tasks.** Build an **execution graph**, inspect executor settings, and measure active threads. Conversely, if two flows use separate executors, assuming each executor protects total job-wide resources is false.

### Configuring a Clearly Bounded Executor

Spring Framework / Spring Batch 5.x example of an executor for a local partition manager:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
class PartitionExecutorConfiguration {

    @Bean(name = "partitionExecutor")
    ThreadPoolTaskExecutor partitionExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(5);
        executor.setMaxPoolSize(5);
        executor.setQueueCapacity(10);
        executor.setThreadNamePrefix("partition-");
        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.initialize();
        return executor;
    }
}
~~~

The limit **5** here comes from the example connection budget **for one replica**, not a recommended default for every system. A queue capacity of 10 tasks is only a test starting point; evaluate how `PartitionHandler` dispatches tasks, memory pressure, and job stop requirements. In `ThreadPoolTaskExecutor`, core/max/queue follow `ThreadPoolExecutor` mechanics: while the queue has room, the pool generally does not grow past core size. Setting core equal to max makes the concurrency cap explicit.

`setWaitForTasksToCompleteOnShutdown(true)` aids graceful shutdown at the executor layer, yet **does not guarantee** every external operation or chunk automatically rolls back or ACKs cleanly. Stopping a job requires bounded wait timeouts, Spring Batch status coordination, and ensuring old workers stop writing before any new worker starts.

### Distinguishing Backpressure from Timeouts

- **Backpressure:** throttles incoming work to match source/target capacity, such as bounded queues, semaphores, rate limiters, or durable backlogs.
- **Timeout:** caps wait time on connections, APIs, locks, or tasks. Timeouts prevent infinite hangs but add zero capacity.
- **Retry:** re-attempts likely transient errors. If every worker retries immediately during DB overload, each retry consumes connections and can prolong the outage.

A sound policy pairs in-flight bounds, retries with backoff/jitter, circuit breakers, or reducing concurrency when downstream systems signal throttling. Across a cluster, an in-memory semaphore bounds only **one JVM**; quotas shared across replicas require a distributed coordinator/limiter or equivalent system-wide cap.

## 8. `JobRepository` as a Shared Resource Requiring Separate Sizing

`JobRepository` persists `JobInstance`, `JobExecution`, `StepExecution`, `ExecutionContext`, checkpoints, and restart state. If a job spawns thousands of tiny partitions and each commits many small chunks, metadata writes can spike dramatically. `JobRepository` may share the business DB or use its own DB; each layout creates different bottlenecks.

Key things to measure:

- `StepExecution` count and `ExecutionContext` payload size per job.
- Commits/checkpoints per second and metadata update latency.
- Lock contention on `BATCH_*` tables or transaction isolation overhead when creating executions.
- Repository connection pool usage, metadata table/index size, and historical cleanup policies.
- Impact when multiple jobs launch or restart simultaneously.

**Never disable checkpoints or strip metadata blindly** just for speed. Doing so can force restarts to re-read everything or lose failure visibility. Instead, tune chunk/partition sizes and state structure by balancing throughput against recoverability.

If `JobRepository` uses a **different DB** from the business DB, metadata writes and business writes do not share a single physical transaction by default. If a crash happens between those two commits, writers and restart logic still need idempotency. Never assume two systems provide exactly-once semantics just because both use JDBC.

## 9. APIs, Brokers, Networks, and Object Storage: External Quotas

### 9.1. API Speed Depends on Shared Quotas

Suppose an address validation API permits only **300 requests/second** per API key, and each item requires one call. Even if ten workers have CPU capacity for 1,000 items/second, API-bound throughput remains capped around 300 items/second without caching, batching, or dedicated quotas.

If two apps share that API key and the realtime app already uses 120 requests/second, remaining budget for batch is only around **180 requests/second** before headroom. Running batch at 300 requests/second triggers HTTP 429s, retries, higher latency, and potential degradation for the realtime app.

Not every API quota is measured in requests/s. Quotas can enforce burst limits, concurrent in-flight calls, daily call caps, per-tenant quotas, or payload-size limits. Read the contract and inspect actual rate-limit response headers.

### 9.2. Capacity via Little's Law

In steady state, Little's Law provides intuition:

~~~text
L ≈ λ × W

L = average in-flight requests
λ = request completion rate/s
W = average time a request spends in the system (seconds)
~~~

Sustaining 180 requests/s at an average latency of 0.25 seconds requires roughly `180 × 0.25 = 45` concurrent in-flight requests. If only 20 in-flight requests are permitted at that latency, maximum throughput is roughly `20 / 0.25 = 80 requests/s`. However, raising in-flight requests cannot break past a **180/s rate limit** or fix latency when the API is overloaded.

### 9.3. Brokers and Object Storage

In remote partitioning/chunking, brokers enforce limits on partitions, publish/consume throughput, retention, quotas, and in-flight messages. If the manager dispatches tasks faster than workers ACK them, backlog grows; worker timeouts can cause redelivery. Design idempotency keys and protections against two workers writing concurrently after a lease expires.

With object storage, many workers downloading the same huge file can saturate network bandwidth or GET quotas, while writing to the same target object causes overwrites. Prefer an immutable file manifest, partition-scoped output keys, and a merge/publish step once all required partitions finish.

## 10. Bottlenecks, Utilization, and Queuing Effects

As load approaches serving capacity, latency rises **nonlinearly** due to queuing, locking, and retries. An idealized single-server model with arrival rate `λ` and service rate `μ`, where `λ < μ`:

~~~text
ρ = λ / μ

For an ideal M/M/1 queue:
average time in system W = 1 / (μ - λ)
~~~

Example with `μ = 1,000 requests/s`:

| Arrival Rate `λ` | Utilization `ρ` | Avg Time in M/M/1 Model |
| --- | ---: | ---: |
| 500/s | 50% | 2 ms |
| 800/s | 80% | 5 ms |
| 950/s | 95% | 20 ms |
| 990/s | 99% | 100 ms |

This is an **illustrative mathematical model**, not a real DB latency forecast. Databases have multiple resources, services do not follow exponential service times, and locks/queues exist across layers; p95/p99 can climb even faster. The lesson is: running an entire system near 100% capacity leaves no margin for variance or retries.

Across multiple stages, sustained throughput is gated by the stage with the **lowest useful capacity** after converting to common units. A 30-second `peak` benchmark does not represent **sustained** speed over a two-hour job, where caches, GC, WAL, CPU thermals, and background load all shift.

## 11. Calculating Throughput Under Multiple Resource Limits

Suppose a job must process **12 million orders in 2 useful processing hours**. Business target:

~~~text
N_required = 12,000,000 orders
T_available = 2 × 60 × 60 = 7,200 seconds

R_effective_target = 12,000,000 / 7,200
                   ≈ 1,667 valid orders/second
~~~

A small benchmark shows each worker handles `320 raw ops/s`. Retry/rework causes each valid order to average `1.10` raw ops; operations wants 20% capacity margin above raw demand:

~~~text
R_raw_required = 1,667 × 1.10 ≈ 1,833 ops/s
R_raw_planned  = 1,833 × 1.20 ≈ 2,200 ops/s

Ideal workers needed ≈ ceil(2,200 / 320) = 7
~~~

Using **7 workers** is only an ideal estimate. Measurements when all stages run under combined load show:

| Stage / Limit | Measured Sustained Raw Capacity |
| --- | ---: |
| Reader / source DB | 3,000 equivalent ops/s |
| Processor CPU | 2,500 equivalent ops/s |
| Writer / business DB | **1,500 equivalent ops/s** |
| Aggregate from single-worker benchmark, 7 workers | 2,240 equivalent ops/s |

Therefore:

~~~text
R_raw_sustainable ≤ min(3000, 2500, 1500, 2240) = 1500/s

R_effective_sustainable ≈ 1500 / 1.10 ≈ 1,364 orders/s

T_process_estimate ≈ 12,000,000 / 1,364
                   ≈ 8,800 seconds ≈ 147 minutes
~~~

With only a 120-minute budget, this **misses the SLA**, even though the "formula worker count" looked sufficient. Improve the writer, DB/indexes/I/O, reduce writes per order, scale DB capacity, or adjust the processing window; adding workers will just increase queuing without breaking the 1,500/s ceiling.

Note that capacities must be measured in **matching operation units** under equivalent load. If one order executes 3 SQL statements, do not directly compare `3,000 rows/s` with `1,500 SQL calls/s` as if they share the same unit. The 147-minute figure is also an estimate requiring an end-to-end load test.

## 12. Java: Worker Budget Calculator Under Shared Connections

The Java 17 snippet below illustrates turning limits into a preliminary check. It calculates purely from supplied inputs and does not discover live connections or guarantee operational safety:

~~~java
public final class SharedResourceBudget {

    public static void main(String[] args) {
        int dbConnectionsForBatch = 36;
        int replicaCount = 2;
        int fixedConnectionsPerReplica = 4;

        // Value taken from peak measurement of a representative workload.
        int connectionsPerWorker = 2;

        // Reserve 25% of variable connections as headroom.
        double variableHeadroom = 0.25;

        int fixedTotal = replicaCount * fixedConnectionsPerReplica;
        int variableBudget = dbConnectionsForBatch - fixedTotal;

        if (replicaCount <= 0 || connectionsPerWorker <= 0
                || variableBudget <= 0
                || variableHeadroom < 0 || variableHeadroom >= 1) {
            throw new IllegalArgumentException("Invalid resource budget");
        }

        int maxTotalWorkers = (int) Math.floor(
                variableBudget * (1 - variableHeadroom)
                        / connectionsPerWorker);

        int maxWorkersPerReplica = maxTotalWorkers / replicaCount;
        int plannedWorkersTotal = maxWorkersPerReplica * replicaCount;

        int expectedConnections = fixedTotal
                + plannedWorkersTotal * connectionsPerWorker;
        int freeConnections = dbConnectionsForBatch - expectedConnections;

        System.out.printf("Budget: %d DB sessions%n",
                dbConnectionsForBatch);
        System.out.printf("Max workers aggregate: %d%n", maxTotalWorkers);
        System.out.printf("Max workers per replica: %d%n",
                maxWorkersPerReplica);
        System.out.printf("Expected DB sessions: %d%n",
                expectedConnections);
        System.out.printf("Free DB sessions in budget: %d%n",
                freeConnections);
    }
}
~~~

Expected output:

~~~text
Budget: 36 DB sessions
Max workers aggregate: 10
Max workers per replica: 5
Expected DB sessions: 28
Free DB sessions in budget: 8
~~~

Additional constraints must also be checked:

~~~text
workers_planned ≤ min(
  workers_limited_by_DB_sessions,
  workers_limited_by_CPU_and_memory,
  workers_limited_by_API_and_network,
  workers_limited_by_writer_locks_and_IO,
  workers_limited_by_thread_pool_and_scheduler
)
~~~

For API RPS or CPU, there is not always a direct exact conversion into worker count. You need per-item resource consumption, item-size distribution, and empirically measured concurrency; formulas provide a starting point to locate constraints, never a replacement for benchmarks.

## 13. Observing Shared Resources and Incident Analysis

### 13.1. Metric Layers to Correlate

| Layer | Metrics / Observations | Purpose |
| --- | --- | --- |
| **Job/Step** | Duration, read/write/commit/rollback counts, status, completed partitions | Spring Batch throughput and correctness |
| **Executor** | Active threads, queue depth, rejections, task wait time | Detect dispatch bottlenecks and backpressure |
| **JDBC pool** | Active, idle, pending, acquisition latency, timeouts | Detect pool starvation and connection demand |
| **Database** | Session count, CPU, lock waits, deadlocks, transaction age, WAL/IO | Spot shared bottlenecks outside the JVM |
| **JVM/pod** | CPU usage/quota/throttling, heap, GC pauses, RSS/OOM, network | Explain why workers underutilize capacity |
| **API/broker** | RPS, 429s, errors, latency, in-flight, lag, retries/redeliveries | External service limits and side effects |
| **Business** | Unique completed records/s, missing/duplicate keys, end-to-end SLA | Prove useful output rather than raw operations |

Exact metric names depend on Spring Boot, Micrometer, the JDBC pool, the DB, and your observability stack. Never assume every name in this table exists out of the box; verify actual instrumentation. Avoid unbounded labels like per-`orderId` or per-`partitionId` tags because excessive cardinality strains monitoring backends.

### 13.2. PostgreSQL Inspection Query

Example grouping sessions by application name/state and wait event type (`pg_stat_activity` visibility depends on roles and configuration):

~~~sql
SELECT application_name,
       state,
       wait_event_type,
       COUNT(*) AS session_count
FROM pg_stat_activity
WHERE datname = current_database()
GROUP BY application_name, state, wait_event_type
ORDER BY session_count DESC;
~~~

This query is a **point-in-time snapshot**, not a replacement for peak connection metrics across a long job. In PostgreSQL, also inspect `pg_stat_database`, `pg_stat_statements` when enabled, storage dashboards, and slow-query execution plans. Never conclude "short on connections" solely because `active` is high: the DB may be CPU/IO-bound or waiting on locks.

### 13.3. Symptom → Hypothesis → Decisive Check

| Observed Symptom | Hypothesis | Decisive Check |
| --- | --- | --- |
| Stepping from 4 to 8 workers does not cut duration | Writer DB or API has hit its ceiling | Compare stage throughput, DB waits, API 429s over the same window |
| Workers sit idle while queues remain long | Executor dispatch/queue or downstream dependency issue | Active threads, task wait time, blocking thread states |
| JDBC acquisition timeouts rise | Connection pool too small or connections held too long | Active/pending pool counts, thread dumps, cursor/transaction age |
| Many DB sessions yet low DB CPU | Lock waits or I/O waits | `pg_stat_activity`, lock graph, disk metrics |
| Heap grows with partition count | Chunks/buffers/queues retaining many items | Heap histogram, GC logs, pending task/payload sizes |
| `JobRepository` slows down with very many partitions | Metadata contention, frequent transaction updates | Query latency on `BATCH_*` tables, chunk commit rate |
| Retries push CPU/DB up while business throughput drops | Retry amplification / thundering herd | Retry attempts, backoff, errors, effective items/s |
| One partition runs several times longer | Data skew or uneven per-item cost | Count/bytes/CPU/duration per partition |

## 14. Controlled Scaling Experiments

A meaningful load test plan keeps **the dataset and background conditions comparable**:

1. **Lock business invariants:** the same input must yield complete, accurate output with zero duplicate side effects; restarts must resume safely.
2. **Lock budgets:** DB connections, API RPS, CPU quota, heap, thread pools, broker limits, other apps' demand, and headroom.
3. **Measure single-worker baseline:** wall time, useful items/s, CPU/item, DB sessions, lock waits, IOPS, p95 chunk latency.
4. **Step up 2 → 4 → 5 workers/replica:** hold the snapshot constant and record end-to-end throughput, queues, pool pending counts, and errors.
5. **Test two concurrent replicas:** confirm total DB sessions and API RPS stay within the cluster-wide budget.
6. **Test job overlap/reruns:** allow two `JobExecution` instances if policy permits and inspect total concurrency and fair scheduling.
7. **Inject intentional faults:** DB timeouts, 429s, a worker crash, partition restart; measure retry amplification and recovery time.
8. **Verify final data:** counts/checksums/business keys, lost or duplicate records—never rely solely on `BatchStatus.COMPLETED`.
9. **Stop scaling concurrency at saturation:** if throughput plateaus or drops while waits/errors rise, diagnose the bottleneck and optimize.
10. **Set alerts and runbooks:** alert on pending connections, API throttling, hung partitions, CPU throttling, backlogs, and SLA risk.

Never assume a benchmark against an empty DB will hold in production when other services share those tables and indexes. Whenever changing real quotas or resources, run comparable before-and-after measurements and prepare a configuration rollback plan.

### Operational States to Distinguish

- **Capacity deficit:** demand exceeds true capacity; shed load, queue, or scale/optimize the resource.
- **Local pool starvation:** DB has headroom yet the app's pool is sized too low; adjust pool after checking cluster-wide limits.
- **Contention:** multiple workers fight over the same locks/rows; change algorithms or re-partition write targets.
- **Skew:** a few heavy partitions leave other workers idle; balance by item count or cost.
- **Retry storm:** rising errors make workers send extra requests, worsening target degradation; cap retries and add backoff.
- **Oversubscription:** multiple executors/jobs/replicas share resources without a coordinator; enforce an end-to-end concurrency budget.

## 15. Choosing Architecture Based on Real Resources

| Evidence | Architectural Direction | Critical Conditions |
| --- | --- | --- |
| CPU-bound processor, spare DB capacity, spare cores on one node | Parallelize computation using a Batch-supported model | Stateless/thread-safe processor, understand version-specific transaction boundaries |
| Two independent data sources, two slow steps of different durations | Parallel steps via `split` | Independent flows, dependent step runs only after join, sufficient shared pool |
| Large dataset cleanly splittable into independent ranges | Local partitioning | `@StepScope` reader, stable boundaries, DB has capacity |
| Current node out of CPU while DB/APIs have headroom | Remote partitioning | Add compute across nodes while respecting system-wide DB/API budgets |
| Reader fast enough, processing/writing offloadable via messages | Remote chunking | Broker/backpressure, idempotent workers, avoid making manager the bottleneck |
| Writer DB hits IOPS/lock ceiling | Optimize writer/queries or scale DB first | Adding threads will not raise the DB ceiling |
| API quota below required throughput | Cache/batch API/cut calls or renegotiate SLA | Shared rate limiter, backoff retries, API cost accounted for |
| Multiple scheduled jobs contend on the same DB | Admission control, queuing, avoid needless overlap | Coordinate both jobs and workers; protect business windows |

**Never assume distributed execution is automatically faster.** It trades local CPU/RAM limits for cross-worker coordination overhead and adds pressure to shared resources. Scale out only when work is genuinely separable and sources/targets can sustain the load.

## 16. Case Study Exercise

A system runs three batch application replicas. The DB allows at most 120 sessions, of which realtime apps and ops tasks reserve 60 sessions. Each batch replica uses 4 fixed connections outside workers, and each worker may require 2 concurrent connections. The team wants to keep 20% of remaining variable connections as headroom.

1. Calculate the batch DB budget, fixed connections, and variable connections.
2. Estimate the maximum **cluster-wide** workers within budget, then equal workers per replica.
3. If each replica runs two concurrent `JobExecution` instances, each spawning 6 workers on its own executor, can that setup exceed the budget?
4. If each replica still has spare CPU while the DB writer has hit its ceiling, will adding workers reduce runtime?
5. If a worker runs a slow query holding a connection and then calls a throttled API, where should optimization focus first?

**Solution hints:**

~~~text
C_batch    = 120 - 60 = 60
C_fixed    = 3 × 4 = 12
C_variable = 60 - 12 = 48

20% headroom:
C_workers_planned ≤ 48 × 0.8 = 38.4 connections

Max total workers = floor(38.4 / 2) = 19 workers
Even across 3 replicas = floor(19 / 3) = 6 workers / replica

Planned 18 workers cluster-wide:
C_expected = 12 + 18 × 2 = 48, leaving 12 sessions inside the 60 budget.

Two jobs × 6 workers × 3 replicas = 36 workers
C_needed = 12 + 36 × 2 = 84 > 60
→ Unsuitable if truly concurrent while holding 2 connections/worker.
~~~

Question 4: optimize the writer/DB, reduce contention, or change the write strategy first; spare CPU does not raise the DB ceiling. Question 5: limit concurrency/API RPS, shorten connection hold time before waiting on the API, split stages along appropriate transaction boundaries, and evaluate idempotency on retries.

## References

- [Spring Batch Reference – Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): scaling models, parallel steps, and partitioning.
- [Spring Batch 5.2 – Scaling](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): `TaskExecutor` and partitioning configuration reference for Batch 5.x.
- [Spring Batch Reference – Configuring a JobRepository](https://docs.spring.io/spring-batch/reference/job/configuring-repository.html): role of the repository and metadata transactions.
- [Spring Batch Reference – Monitoring and Metrics](https://docs.spring.io/spring-batch/reference/monitoring-and-metrics.html): job/step observability and metrics.
- [Spring Framework – Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html): executors, thread pools, and scheduling.
- [HikariCP README – Configuration](https://github.com/brettwooldridge/HikariCP#configuration-knobs-baby): `maximumPoolSize` and pool parameters.
- [PostgreSQL Documentation – Monitoring Database Activity](https://www.postgresql.org/docs/current/monitoring-stats.html): `pg_stat_activity`, database activity, and wait events.

## Key Takeaways

**Shared resource limits must be calculated across all workers, flows, `JobExecution` instances, and replicas accessing the same source or target.** Local pools do not create system-wide DB capacity; adding partitions does not automatically expand locks, I/O, or API quotas. Before scaling Spring Batch, build a resource budget with headroom, measure actual concurrency and business throughput, locate bottlenecks, enforce backpressure, and test retries/restarts under representative load. The right architecture is one that increases on-time completed work while keeping outputs accurate and operational resources stable.
