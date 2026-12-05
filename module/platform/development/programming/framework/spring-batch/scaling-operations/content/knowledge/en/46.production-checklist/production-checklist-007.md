# Resource Pools Verified — Production Checklist for Spring Batch Scaling

> **Chapter:** Production Checklist  
> **Lesson:** Resource Pools Verified  
> **Scope:** `SPRING_BATCH_SCALING_OPERATIONS` — scaling Spring Batch for large data workloads via multi-threaded steps, parallel steps, partitioning, and distributed processing; measuring bottlenecks, ensuring thread safety, retry/restart, job operations, and choosing an architecture matched to real resources.

## Learning Objectives

After this lesson, you will be able to:

1. Inventory all **resource pools** that can throttle throughput or cause incidents when Spring Batch scales concurrently.
2. Calculate resource budgets across **multiple steps, multiple jobs, and multiple pods/JVMs** running concurrently, accounting for shared pools and target-service quotas.
3. Configure `TaskExecutor`, JDBC connection pools, transaction timeouts, and bounded queues, understanding the relationship between worker counts and queued work.
4. Measure and test saturation across CPU, heap/GC, JDBC, database locks, threads, network, brokers, disk, and API quotas.
5. Build **pre-production GO/NO-GO evidence**, complete with load scenarios, fault injection, retry/restart verification, observability, and load-shedding plans.

## 1. Why Must You Verify Resource Pools Before Enabling Concurrency?

A sequential job processing 1,000 items/second can speed up when workers are added. Yet once worker count exceeds the capacity of the connection pool, database, or downstream service, actual throughput can **drop** even while CPU sits idle. Common examples:

- A partition worker holds one connection in a transaction while waiting for another connection to persist metadata; the JDBC pool fills up and threads deadlock waiting on one another.
- An executor with an unbounded queue accepts chunks/partitions faster than they can finish; heap grows until `OutOfMemoryError` strikes.
- The manager dispatches many messages to remote workers, but the broker caps in-flight deliveries or workers hit service quotas; backlog and completion time climb.
- Adding threads scanning the same large table triggers competing queries and lock contention, degrading throughput for every job sharing that DB.
- Scaling out pods while forgetting that **each pod maintains its own connection pool**, pushing total DB connections over budget even though a single pod's config looks modest.

In Spring Batch, end-to-end speed also depends on `JobRepository` (storing `JobExecution`, `StepExecution`, `ExecutionContext`), transactions, and checkpoints. Measuring business processing time alone misses metadata, locking, and restart costs.

**Completion criterion:** Operations holds representative load metrics, knows each pool's ceiling, proves the workload meets SLA with sufficient headroom, and has tested behavior at saturation limits. A config that "had no errors during a small test run" is not passing evidence.

## 2. Map of Resource Pools to Audit

| Pool / Resource | Shared Resource | Common Overload Signals | What to Measure / Confirm |
|---|---|---|---|
| **TaskExecutor / worker threads** | Threads executing chunks, partitions, parallel steps, or coordination tasks | Long queue, rejected tasks, high wall time, threads waiting on locks/I/O | Core/max threads, active threads, pool size, queue capacity/depth, rejected tasks, task wait time |
| **JDBC connection pool** (e.g., HikariCP) | Connections from each JVM to business DB and/or Batch metadata DB | `SQLTransientConnectionException`, connection acquisition timeouts, blocked threads, app deadlocks | Active/idle/pending, max pool size, connection acquisition latency, timeouts, connection leaks |
| **Database server / proxy** | `max_connections`, CPU, IOPS, locks, buffer cache, transaction logs, PgBouncer/RDS Proxy | Rising CPU/IO wait, lock waits, deadlocks, stalled throughput | Total connections, active queries, long transactions, locks, I/O latency, replication lag, slow queries |
| **CPU quota** | Cores/vCPUs of node, container, and co-located pods | CPU throttling, context switching, high processor latency | CPU usage + quota, throttled time, run queue, CPU profiling |
| **Heap / GC / native memory** | In-flight items/chunks, queues, reader buffers, thread stacks, caches, direct buffers | Rising GC pauses, heap pressure, `OutOfMemoryError`, container `OOMKilled` | Used/max heap, allocation rate, GC pauses, RSS, container working-set memory |
| **Network / HTTP client pool** | Connections to REST APIs, S3/object stores, DB proxies, external services | Read/connect timeouts, 429/503 responses, threads blocked waiting | Concurrent requests, max connections/route, pending requests, pool acquisition time, latency, rate limits |
| **Broker / remote workers** | Consumer concurrency, broker channels, prefetch, in-flight messages, worker slots | Growing lag, redeliveries, DLQ, expired messages | Backlog, publish/consume rates, unacked count, redeliveries, queue age, worker saturation |
| **Disk / file descriptors / temp** | File readers/writers, local temp, sort/spill, sockets | `Too many open files`, disk full, I/O timeouts | Open FDs, free filesystem space, temp growth, disk IOPS, inode count |
| **JobRepository DB** | Metadata tables, sequences, transactions/locks | Slow execution create/update, optimistic locks, stuck `STARTED` | Metadata write latency, connection pool usage, lock contention, execution counts and statuses |

An application may use **one shared Hikari pool** for both business data and metadata, or **two separate pools and two databases**. Always inspect actual runtime configuration rather than guessing from bean names. When using a connection proxy, verify limits **on both the client pool and the proxy/backend**.

## 3. Step 1 — Build a Cluster-Wide Concurrency Budget

### 3.1. Count Everything That Can Run Simultaneously, Not Just Threads in One Step

Notation:

- `R`: number of replicas/JVMs that can execute batch workloads concurrently.
- `J`: concurrent jobs on **one** JVM.
- `S_j`: concurrent steps within job `j` (when using parallel flows/steps).
- `P_{j,s}`: effective worker thread cap of step `s` in job `j`.
- `C_worker`: business connections held concurrently by **one worker** under a realistic worst case.
- `C_control`: connections for readers, launchers, metadata, coordination, and other operations, accounting for connection reuse within transactions.

Initial estimate of workers **capable of contending for resources together**:

```text
worker_concurrency_per_JVM
    <= sum across active jobs j (sum across active steps s of P[j,s])

worker_concurrency_cluster
    <= R * worker_concurrency_per_JVM
```

For each **separate** JDBC pool, estimate peak demand by summing connections for threads that can **genuinely hold connections at the same moment**; avoid double-counting a connection reused within the same transaction:

```text
estimated_connections_per_JVM
    ~= peak_concurrent_workers * connections_held_per_worker
       + additional_concurrent_control_connections
       + safety_headroom

cluster_pool_upper_bound
    = replica_count * pool_maximum_size_per_replica
```

This is a **budgeting model**, not a rule that "every thread always holds one connection". A CPU-only worker may hold zero JDBC connections; a worker with nested transactions or calling two `DataSource`s may require more than one. Measure via transaction traces and metrics to calibrate.

Furthermore, a partitioning `gridSize` defines logical partitions created—it **does not equal** concurrent partitions running at once. Actual concurrency is bounded by the worker executor, data source, broker, or `PartitionHandler`. Likewise, chunk size is not thread count.

### 3.2. Concrete Budget Example

Suppose an order-processing cluster has:

| Parameter | Assumed Value |
|---|---:|
| Spring Batch pods able to run concurrently | 3 |
| Concurrent jobs per pod | 2 |
| Multi-worker step per job | 6 workers |
| Peak workers per pod | 12 |
| Worker connections to business DB | Max 1 connection held concurrently / worker |
| Additional concurrent connections per pod | Estimated 2 for metadata/reader/coordination if sharing pool |
| Proposed Hikari `maximumPoolSize` to **benchmark** | 14 per pod |
| Upper bound if all pools saturate | 3 × 14 = **42** |
| Total DB `max_connections` | 100 |
| Connections reserved for other services/DBA/replication/overhead | 30, per DBA policy |
| Remaining budget for batch | 100 − 30 = **70** |

Under these assumptions, the **42-connection cluster ceiling** stays under the **70** budget. However, 14 connections/pod may still **be insufficient** if workers hold multiple connections, metadata uses a separate pool, or extra jobs run outside this model. Stress-test and measure actual peak connections rather than copying this table directly into production.

If replicas scale from 3 to 6 while keeping 14 connections/pod, the upper bound jumps to **84**, exceeding the 70 batch budget. HPA/autoscaling must therefore align DB connection budgets with maximum replica counts. `maximumPoolSize=14` applies **per pool per pod**, not 14 cluster-wide.

### 3.3. Commonly Overlooked Budget Items

- Parallel steps using multiple distinct executors can run simultaneously; total workers do not equal the max of individual steps.
- Local partitioning has an orchestrating executor for partitions; worker steps might spawn additional threads or connections.
- Remote partitioning/remote chunking multiplies demand by **worker instances**, each with its own independent pool; the manager also holds connections.
- Retries/backoff do not necessarily release connections, locks, or threads; inspect actual transaction scopes.
- Shared application pools also serve health checks, APIs, schedulers, and other jobs.
- Connections from monitoring, migration tools, admin tasks, replicas, or non-Spring-Batch services still consume DB budget.
- When an app uses both a business `DataSource` and a `JobRepository` `DataSource`, build **two independent budget tables** matched against each target server/proxy rather than summing pools targeting different DBs.

## 4. Step 2 — Lock Down Bounded Executor Configurations

Spring Framework provides `ThreadPoolTaskExecutor` with `corePoolSize`, `maxPoolSize`, and `queueCapacity`. Underlying `ThreadPoolExecutor` scheduling queues tasks once core threads are busy; it grows beyond core toward max only **after the queue fills**, if configured to expand. Thus, setting `corePoolSize=4`, `maxPoolSize=16` with a huge queue does **not** quickly scale to 16 workers.

Illustrative example for a fixed pool of 6 worker threads and a bounded queue of 12 tasks:

```java
import java.util.concurrent.ThreadPoolExecutor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
class BatchWorkerPoolConfiguration {

    @Bean("batchWorkerExecutor")
    ThreadPoolTaskExecutor batchWorkerExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();

        // Experimental values only; replace using benchmark results and quotas.
        executor.setCorePoolSize(6);
        executor.setMaxPoolSize(6);
        executor.setQueueCapacity(12);
        executor.setThreadNamePrefix("batch-worker-");

        // Fail explicitly when unable to accept more work.
        executor.setRejectedExecutionHandler(
            new ThreadPoolExecutor.AbortPolicy()
        );

        // Stop accepting new work, wait for active tasks per lifecycle.
        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(120);

        return executor; // Bean lifecycle is managed by Spring.
    }
}
```

`ThreadPoolTaskExecutor` can be passed to a step executor, `TaskExecutorPartitionHandler`, or local chunking components depending on your model and Spring Batch version. **Do not reuse one executor bean across multiple places assuming each gets 6 threads**: sharing means one 6-worker pool shared in contention, whereas defining separate beans multiplies total worker threads.

**Production requirements for executors:**

- Size core/max limits, queue bounds, and instance counts from load measurements. Scale up only when downstream capacity remains.
- Ensure rejected tasks are **never silently dropped**. Correctness requires the step/job to know which work did not run and handle failure/retry/restart cleanly.
- Measure queue wait, task duration, and active workers. A chronically full queue signals a slow downstream—**not** a reason to make the queue unbounded.
- Plan shutdown grace periods for long jobs: `awaitTerminationSeconds` does not guarantee long tasks finish, especially if a pod receives `SIGKILL` after its grace period.
- Never pick `CallerRunsPolicy` just to "avoid rejections" without measuring effects; tasks execute on the coordinator thread, altering latency, thread ownership, and throughput.
- In multi-threaded steps, concurrent `ItemReader`/`ItemWriter` delegates must be thread-safe or properly synchronized. Synchronization can turn the reader into the bottleneck.
- For local chunking in Spring Batch 6.x, configure transactions and retries inside the worker `ChunkProcessor`; do not assume the coordinator thread's transaction propagates to worker threads.

### Distinguishing Configuration Across Versions

Spring Batch 5.x uses traditional multi-threaded steps, partitioning, and remote chunking; starting in 6.0, Spring Batch adds local chunking via `ChunkTaskExecutorItemWriter`. Verify how `TaskExecutor` is attached and which work runs on worker threads against **the exact API of your version**. `throttleLimit`, formerly used on multi-threaded steps, was deprecated in Spring Batch 5.0; do not rely on it instead of bounded pool/queue sizing and real measurements.

## 5. Step 3 — Verify JDBC Pools and Transactions

### 5.1. Reference Configuration with Spring Boot + HikariCP

When Spring Boot uses HikariCP for `spring.datasource`, you can configure:

```yaml
spring:
  datasource:
    hikari:
      pool-name: batch-business-db
      maximum-pool-size: 14
      minimum-idle: 4
      connection-timeout: 30000 # milliseconds
      validation-timeout: 5000 # milliseconds

management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
```

This example configures the **default pool**; if your application manually defines multiple `DataSource`s, `spring.datasource.hikari` properties may **not automatically apply** to custom pools. In that case, configure each bean (`HikariConfig`/`HikariDataSource` or `@ConfigurationProperties`) and monitor each pool by its **actual pool name**.

Do not copy `14` from this example without measuring. Note that `minimumIdle` is the *target idle connection count*, while `maximumPoolSize` caps that pool. Understand your environment's network/DB idle timeouts, max lifetimes, and proxy timeouts to avoid stale connections. Never inflate connection timeouts endlessly just to mask pool starvation.

### 5.2. Mandatory JDBC Verification Checks

| Check Item | Acceptance Question |
|---|---|
| Per-pool limits | Are `maximumPoolSize` values for business DB and repository DB adequate for real peak contention? |
| Cluster ceiling | Does the sum of max connections across all pods, plus other services and DBA reserve, stay below the server/proxy budget? |
| Acquisition latency | At peak, are p95/p99 connection wait times stable? Are there pending threads or timeouts? |
| Transaction lifecycle | Are connections released promptly on commit/rollback? Are any transactions left idle or held across slow API calls? |
| Transaction timeouts | Are DB statement timeout, Spring transaction timeout, network timeout, and retry/backoff aligned sensibly? |
| Metadata repository | Which pool and transaction manager does `JobRepository` use? Is there lock contention when workers update `StepExecution`? |
| Long-running readers | Does a cursor/streaming reader hold a connection for the entire step? How does that affect headroom? |
| Nested / multiple DataSources | Can one worker hold connections from multiple pools at once, or need extra connections under differing transaction propagation? |
| DB failures | Tested slow DB, pool exhaustion, and failover? Does the job fail clearly, respect wait caps, and restart cleanly? |

Increasing `maximumPoolSize` does not make a database faster. When DB CPU, disk, buffers, or locks are saturated, adding connections usually increases wait times and tail latency. Tune connection pools alongside query plans, indexes, batching, transaction scope, and DB capacity.

### 5.3. Practical PostgreSQL Inspection Query

The example below applies only when you have permission to query `pg_stat_activity`. Adjust the `application_name` filter to match your system's naming convention:

```sql
SELECT
    application_name,
    state,
    wait_event_type,
    wait_event,
    COUNT(*) AS connections
FROM pg_stat_activity
WHERE datname = current_database()
  AND application_name LIKE 'batch-%'
GROUP BY application_name, state, wait_event_type, wait_event
ORDER BY connections DESC;
```

Measure during idle periods, peak load, and rollback/retry storms. Counting DB-side sessions does not replace Hikari **pending acquisition** metrics: a worker waiting to acquire a connection **does not appear** as an active DB session. When using an intermediate pooler/proxy, measure both client and backend connections.

## 6. Step 4 — CPU, Heap, GC, and OS Resources

### 6.1. Size CPU Against Actual Quotas

For example, a pod capped at `cpu: "2"` can still see many host cores; launching 16 CPU-bound workers triggers CPU throttling and heavy context switching. I/O-bound workloads may benefit from more threads than cores, yet safe concurrency remains bounded by connection pools, API quotas, and heap footprint.

Record at representative load: CPU utilization, container CPU throttled time, run queue, thread states, and processing rate. If active threads are high while CPU is low, inspect connection waits, sockets, locks, or queues. If CPU throttling rises as workers are added, spawning more threads may not speed things up.

### 6.2. Estimate Memory for In-Flight Chunks

Let:

- `P` be the number of active workers;
- `Q` be the maximum tasks/chunks waiting in the queue;
- `C` be items per chunk;
- `M_item` be the average **in-memory** size of the full object graph per item.

A simple baseline estimate for in-flight item payload memory:

```text
memory_items_in_flight ≈ (P + Q) × C × M_item
```

For example, `P=6`, `Q=12`, `C=500`, `M_item≈4 KiB` yields roughly `35.2 MiB` for item payloads alone—excluding other object graphs, processor outputs, reader buffers, JDBC batching, serializers, caches, thread stacks, direct buffers, and GC overhead. This formula is **not a hard upper bound**: one chunk can hold multiple copies or larger-than-average payloads, and multiple concurrent jobs add up.

For sign-off, measure peak heap/RSS and GC pauses with varying item sizes, prolonged retry/backoff, and saturated pools. Verify container memory limits exceed max heap + native overhead with safety margin, and verify JVM behavior under `OOMKilled` plus job restartability.

### 6.3. Disk, File Descriptors, and Temporary Storage

Partitioned file/stream readers can open many file descriptors; JDBC and HTTP clients also consume sockets. Workers may create temporary files or spill data. Before production, check `ulimit -n`, free filesystem/inodes, pod ephemeral storage, log volume, temp directories, and cloud object store limits. Disk usage after job completion misses transient **peaks** during shuffling, sorting, or retries.

## 7. Step 5 — Verify Dependent Pools in Distributed Deployments

The local task executor is only part of the picture. With `remote chunking` or `remote partitioning`, also control:

- **Manager/launcher:** cap in-flight work, pending replies, timeouts, ack-waiting threads/callbacks, and backpressure when workers slow down.
- **Message broker:** queue depth, message age, redeliveries, dead-letter queues, visibility/ack timeouts, prefetch, in-flight deliveries, and recovery across broker restarts.
- **Worker replicas:** consumers × per-worker concurrency × connection pool per worker; autoscaling must respect total DB/API budgets.
- **Downstream HTTP/SQL:** concurrency caps, QPS quotas, `429 Too Many Requests`, jittered retry/backoff, and circuit breakers where appropriate.
- **Network:** connection setup, DNS, TLS, proxy max connections, and idle timeouts; holding more connections does not equal higher throughput.
- **Correctness:** messages can be redelivered after crashes; worker idempotency and completion signals must align with repository metadata and business side effects.

Specifically, a large `gridSize` creates many partitions, while scaling consumers/workers actually raises parallelism; if the database is already the bottleneck, increasing `gridSize` or message prefetch only inflates backlog and in-flight memory.

## 8. Step 6 — Add Metrics, Traces, and Alerts

A useful dashboard answers "the job is slow **because of which pool?**" rather than showing only total job duration.

| Metric Group | Signals to Capture | Diagnosis |
|---|---|---|
| Executor | Active threads, pool size, queue size/capacity, rejected tasks, task wait duration | Busy workers, congested queue, or rejections |
| Hikari | Active, idle, pending, max connections; acquisition p95/p99; timeout count | Waiting for connections, undersized pool, or slow DB |
| Database | Active sessions, CPU, IOPS/latency, lock waits/deadlocks, slow queries | Real bottleneck sits in the DB rather than the executor |
| JVM/container | CPU throttled, RSS/heap, GC pauses, OOM, open FDs, thread counts | Exhausted container quotas or long-lived object retention |
| Spring Batch | Job/step duration, read/process/write counts, filter/skip/retry/rollback, status, restarts | Real throughput, errors, replays, checkpoint progress |
| Remote messaging | Queue lag/age, in-flight, redeliveries, dead-letter, consumer concurrency | Dispatching outpaces worker capacity |
| Downstream APIs | p95/p99 latency, 429/5xx, request concurrency, retry rate | Rate limiting or slow downstream building queues |

Micrometer/Actuator may expose pool and JVM metrics depending on dependencies and instrumentation. Verify **which metrics actually appear** in your runtime environment—never assume metrics exist just from adding a dependency.

**Metric labels:** include job name, step name, pool name, environment, and service where helpful; avoid tagging every time series with `JobExecutionId` or item/customer IDs due to unbounded cardinality. To trace a specific execution, use logs/traces correlated by execution ID with sensitive fields masked.

### Example Alert Thresholds to Calibrate Against Baseline

- Positive Hikari pending connections sustained across multiple windows, or connection acquisition p95 multiplying far above baseline.
- Executor queue consistently near capacity with rejected tasks occurring.
- Job throughput drops when adding workers while DB lock waits/CPU climb.
- GC pauses or CPU throttling consume a major share of processing time.
- Message age climbs steadily even while the queue continues receiving messages.
- Abnormal `STARTED`/`STOPPING` counts after node restarts, or surging rollback/retry rates.

No single rule like "80% CPU" or "90% active pool" fits every job. Anchor thresholds to SLAs, error budgets, p95/p99 distributions, and stress-test behavior for **that specific workload**, distinguishing brief normal saturation from unrecoverable waits.

## 9. Step 7 — Rehearse Before Production GO-Live

### 9.1. Mandatory Test Matrix

| Test | Setup | What Must Be Proven |
|---|---|---|
| **Baseline** | Run chunk step sequentially on representative data, same DB/hardware | Establish throughput, wall time, DB/heap/pool, and error baseline |
| **Stepwise worker scaling** | Test 1, 2, 4, 6, 8 workers with identical chunk size and input | Map scaling curve; detect plateau point |
| **Multi-job** | Launch max permitted concurrent jobs/parallel steps on one pod | Combined concurrent demand stays within pool limits |
| **Multi-pod** | Scale to max replicas/HPA target alongside other DB workloads | Total JDBC connections/CPU/IO stay inside cluster budget |
| **Connection starvation** | Temporarily shrink pool or slow queries on staging | Finite timeouts, clean fail/retry; no indefinite hangs |
| **Executor saturation** | Submit work exceeding `P + Q`; slow workers via fault injection | Tasks blocked/rejected cleanly without silent loss |
| **DB contention** | Inject controlled locks/slow queries | Quantify lock waits, rollbacks, timeouts, and SLA impact |
| **Downstream throttling** | Return HTTP 429/503 or throttle broker consumers on staging | Backoff, bounded in-flight, retry caps, and rate control behave sensibly |
| **Heap pressure** | Large items, full queues, skewed payload sizes | Zero OOM; GC, RSS, and pod limits keep headroom |
| **Restart/replay** | Crash after committing several chunks/partitions, then restart | Output exact, zero business loss/duplicates via idempotency, consistent metadata |
| **Graceful shutdown** | Halt schedule, send `SIGTERM` mid-job, wait for drain | Workers/connections close cleanly; stop/restart rules and grace period suffice |
| **Sustained SLA load** | Hold peak longer than typical burst windows | Throughput does not degrade from accumulating queues/GC/locks |

For every test, record: Spring Batch/Boot versions, commit interval, worker pool/queue, Hikari config, replica count, input dataset, timestamps, JVM/container specs, error logs, metric charts, and sign-off owner.

### 9.2. Example Benchmark Interpretation

Assuming an identical input dataset:

| Workers | Throughput (items/s) | Hikari Pending p95 | DB CPU | Interpretation |
|---:|---:|---:|---:|---|
| 1 | 800 | 0 | 25% | Baseline |
| 2 | 1,450 | 0 | 42% | Good scaling |
| 4 | 2,200 | 0 | 68% | Substantial gain |
| 6 | 2,280 | 2 | 88% | DB/pool congestion starting |
| 8 | 2,250 | 5 | 95% | Adding workers hurts efficiency |

**Conclusion on hypothetical data:** `4 workers` is likely a healthier operating point than `6` or `8`; marginal gain is tiny while DB contention and connection wait risks jump. Real values must be measured on your own workload—never pick production numbers straight from this illustrative table.

### 9.3. Resource Pool Sign-Off Record Template

Complete with real environment figures before scaling in production:

| Verification Item | Fields to Fill | Result |
|---|---|---|
| Measurement date / environment | Build version, schema, dataset, nodes/pods, traffic | ☐ |
| Peak workload | Jobs, parallel steps, partitions, chunks, retry pattern | ☐ |
| Executor | Bean/pool name, core/max, queue, rejection policy, active/queue p95 | ☐ |
| Per-pod JDBC pools | Pool names, max/minIdle, pending p95/p99, timeout counts | ☐ |
| Cluster DB budget | Max replicas × pool limits + reserved connections | ☐ |
| CPU / RAM / GC | Quotas, max RSS/heap, CPU throttling, GC p95 | ☐ |
| Dependencies | API QPS, broker lag/prefetch, disk, FDs, proxies | ☐ |
| Fault tests | DB timeouts, executor rejections, crash/restart, duplicate checks | ☐ |
| SLA and headroom | p95 wall time, peak throughput, load reserve | ☐ |
| Runbook | Alerts, on-call owner, concurrency reduction and rollback mechanisms | ☐ |

Empty rows or boxes checked merely from "configured" do not count as accepted evidence.

## 10. Runbook When Pools Start Saturating

```mermaid
flowchart TD
    A["Alert: slow job / rising queue / timeouts"] --> B["Identify saturated pool: executor, Hikari, DB, API, broker"]
    B --> C{"Which resource is the real bottleneck?"}
    C -->|"Executor queue"| D["Reduce inbound/concurrency or optimize task"]
    C -->|"JDBC pending"| E["Measure DB/transactions, reduce workers or adjust pool within DB budget"]
    C -->|"DB locks / CPU"| F["Optimize queries/locks, lower parallelism, partition cleanly"]
    C -->|"Heap / GC"| G["Lower in-flight/queue/chunk, inspect item memory footprint"]
    C -->|"Broker / API"| H["Cap in-flight + backoff + consumers, respect quotas"]
    D --> I["Check throughput, errors, backlog, and SLA"]
    E --> I
    F --> I
    G --> I
    H --> I
    I --> J{"Stabilized?"}
    J -->|"Yes"| K["Keep configuration, capture evidence and post-mortem"]
    J -->|"No"| L["Pause new triggers, drain/stop per runbook, roll back if needed"]
```

**Data safety first:** when errors involve metadata/restarts, never manually alter `BATCH_STEP_EXECUTION`, `ExecutionContext`, or mark `COMPLETED` via SQL to bypass errors. Stop the job through Spring Batch's proper lifecycle controls, inspect state, and restart with the same identifying parameters after resolving resource exhaustion. If the writer triggers out-of-transaction side effects, reconcile idempotency before re-running.

**Practical load shedding:** lower consumer counts, thread pools, or concurrent jobs; throttle scheduler launches; shrink chunk/queue sizes under heap pressure; curb retry bursts; apply outbound rate limiters. Never increase pools across multiple layers simultaneously (executor, Hikari, broker, API client) before locating the bottleneck, or you simply push overload onto the next resource.

## 11. Pre-Production GO / NO-GO Criteria

### Ready for GO When

- [ ] Baseline and peak are measured with representative data, pod counts, and concurrent jobs.
- [ ] All relevant executors, connection pools, CPU/heap, brokers/APIs, and OS resources are inventoried.
- [ ] Cluster-wide JDBC budgets are established, leaving room for metadata, ops, and other apps.
- [ ] Queues, concurrency, retry/backoff, and wait timeouts are all **bounded** and monitored.
- [ ] Zero tasks are lost on executor rejection or downstream overload; job status reflects failures accurately.
- [ ] Thread safety of readers/processors/writers and worker-thread transactions (where applicable) are verified.
- [ ] Fault injection, crash/restart, and data reconciliation prove zero business data loss or duplication.
- [ ] Alerts and runbooks for load shedding/stop/rollback exist with clear on-call ownership.
- [ ] Measured runs meet SLA with agreed headroom—not just a single lucky pass.

### NO-GO If Any Condition Applies

- Executor queue is unbounded while input can arrive faster than output without effective backpressure.
- Total `replicas × maximumPoolSize` exceeds DB/proxy connection budgets, or the number of active pools is unknown.
- Retry/restart safety is unproven when chunks or workers commit out-of-metadata side effects.
- Sustained pending connections/timeouts, DB lock waits, or unrecovering message lag appear under representative load.
- CPU/heap/GC visibility is missing, or there is no detection/response plan for resource exhaustion.
- Adding workers fails to meet SLA or lowers stability below baseline.

## 12. Applied Exercise

A system runs three job types:

1. `settlementJob` runs 4 concurrent partitions; each partition holds at most 1 JDBC connection per transaction.
2. `reportingJob` runs one step with 6 workers sharing the same business DB pool.
3. `exportJob` calls a REST API at up to 8 concurrent requests; the target service allows **12 concurrent requests across the entire cluster**.

There are **4 pods**, and all three jobs can run on every pod. Each pod's Hikari business pool has `maximumPoolSize=12`; the DB allows up to `60 connections for batch` after reserving capacity for other services.

**Question 1:** Counting worker JDBC usage alone, how many connections per pod are needed at most if both DB jobs peak together?

**Hint:** `4 + 6 = 10 connections`. A 12-connection pool per pod leaves two spare slots under this minimal assumption. However, confirm `JobRepository`, readers, nested transactions, or dedicated connections; two spare slots are insufficient if those paths need simultaneous connections.

**Question 2:** What is the cluster-wide connection limit if all four pods saturate? Does it exceed the DB budget?

**Answer:** `4 × 12 = 48` connections, below the 60 budget under these assumptions. However, if a change bumps the pool to 16/pod, it hits `64`, **exceeding** the 60 budget. HPA scaling must include connection-budget governance.

**Question 3:** Does `exportJob` running 8 concurrent requests *per pod* fit the cluster-wide 12-request quota?

**Answer:** No. It can hit `4 × 8 = 32` concurrent requests, violating the 12-request quota. You need a **cluster-wide** concurrency cap (distributed semaphore/rate limiter or per-pod quota allocation aware of autoscaling), plus retry/backoff testing on 429s; setting an 8-thread pool per pod does not guard the global quota.

**Question 4:** If throughput drops when adding workers, should you immediately raise `maximumPoolSize` to 20?

**Answer:** No. Inspect connection acquisition waits, DB CPU/locks, reader bottlenecks, API quotas, queues, and the throughput curve. Keeping fewer workers, optimizing queries, or partitioning by key may reduce contention instead.

## References

- [Spring Batch — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): multi-threaded steps, parallel steps, local/remote chunking, and partitioning models.
- [Spring Framework — Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html): `ThreadPoolTaskExecutor`, thread/queue sizing, and executor bounds.
- [HikariCP — Configuration](https://github.com/brettwooldridge/HikariCP#configuration-knobs-baby): `maximumPoolSize`, `minimumIdle`, and `connectionTimeout`.
- [HikariCP — About Pool Sizing](https://github.com/brettwooldridge/HikariCP/wiki/About-Pool-Sizing): why oversized connection pools can lower throughput.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): JVM, HikariCP metrics, and Micrometer/Actuator integration.
- [Spring Batch — Monitoring and Metrics](https://docs.spring.io/spring-batch/reference/monitoring-and-metrics.html): runtime metrics and job/step observability.

> **Production rule:** Check off **"Resource pools verified"** only when you have **cluster-wide** peak measurements, bounded concurrency and backlogs, saturation/failure/restart test results, and clear operational ownership. Thread counts, pool sizes, or average CPU alone do not prove scaling readiness.
