# Anti-pattern: Scaling Workers Beyond Database Limits

## 1. Context and Problem

In the **SPRING_BATCH_SCALING_OPERATIONS** module, the goal of scaling Spring Batch is to handle large-data workloads with **multi-threaded steps**, **parallel steps**, **partitioning**, or distributed workers while preserving thread safety, retry/restart reliability, and data consistency. A common mistake is **blindly adding workers whenever a job runs slow**, even when the database is already the bottleneck.

For example, a job importing 20 million transactions is partitioned across worker pods. Initially with 4 workers, throughput improves markedly compared to one worker. When ops scales from 4 to 12 workers hoping to "finish three times faster," the job actually slows down: connection wait times climb, transactions drag out, deadlocks appear, and many chunks roll back. Several partitions retry repeatedly, piling extra queries onto an already overloaded database.

This is the **"scaling workers beyond database limits" anti-pattern**: increasing concurrency at the Batch layer without respecting resource caps, connection counts, lock contention, and the database's actual serving capacity.

Clear symptoms:

- Worker/pod count rises while **total records/second stays flat** or drops.
- `HikariPool - Connection is not available, request timed out`, `too many connections`, connection acquisition timeouts, or rising pool pending threads.
- Sharp spikes in DB CPU, IOPS, disk latency, WAL/redo logs, checkpoints, lock waits, or replication lag.
- Longer chunk durations, rising rollbacks/retries, slower jobs, and missed SLAs.
- `JobRepository` also saturates; updating `StepExecution` and `ExecutionContext` slows down, making restarts and observability difficult.

**Core point:** optimal worker count depends on **the active bottleneck**, not how much CPU you can allocate to workers. Adding workers changes load across the entire downstream stack, especially any shared database.

## 2. Mechanisms Making More Workers Slow the System Down

A simplified model:

```text
                      Manager / JobRepository
                              |
                 dispatches partitions/chunks
                              |
              +---------------+---------------+
              |               |               |
           Worker A        Worker B        Worker C ... Worker N
              |               |               |
          JDBC pool       JDBC pool       JDBC pool
              \               |              /
               \              |             /
                 Database (shared limits)
                 - connection slots
                 - CPU / query execution
                 - I/O / WAL / redo log
                 - locks / transaction log
                 - memory / buffer cache
```

Adding concurrent workers can trigger compounding effects:

1. **Connection contention:** each JVM/pod typically owns its own pool. Potential total connections scale roughly with replica count. When the DB runs out of slots, new connections fail; when a worker pool runs out of idle connections, tasks queue inside the app.
2. **CPU, memory, and I/O contention:** concurrent queries compete for CPU, buffer cache, and disk bandwidth; too many simultaneous queries raise latency even when total queries/second stops growing.
3. **Lock contention:** multiple writers updating rows or hot indexes/keys trigger lock waits, deadlocks, and rollbacks. The longer transactions hold locks, the worse contention gets.
4. **Log and storage saturation:** heavy commits, index updates, and WAL/redo writes can exceed fsync/IOPS limits, raising transaction latency.
5. **Retry storms:** on timeouts or deadlocks, many chunks retry concurrently, repeating the same load; retries without backoff choke the DB further.
6. **`JobRepository` becomes a hotspot:** every step, partition, commit, and restart emits metadata updates to either the same DB or a dedicated one. When the metadata DB saturates, progress tracking stalls too.

Throughput typically scales with concurrency up to a threshold, then **plateaus or drops** due to contention. That is why giving workers more CPU/memory does not automatically raise database capacity.

## 3. Distinguishing Limits: Connections, Throughput, and Locks

"The database is out of capacity" does not mean just one thing. Measure each dimension separately:

| Limit | Signal | Why Adding Workers Is Dangerous |
| --- | --- | --- |
| **Connections/sessions** | Sessions near DB ceiling; connect errors, pool acquire timeouts | New workers/pools claim more slots; admin, monitoring, and other services starve for connections |
| **CPU** | DB CPU near saturation; query latency and run queue climb | Too many queries fight for CPU, inflating context switches |
| **Disk / WAL / redo** | High IOPS, disk await, log flush latency, replication lag | Extra transactions generate writes beyond storage capacity |
| **Locks / deadlocks** | Rising lock waits, deadlock count, transaction age | Multiple workers update the same hot rows/keys, extending lock hold times |
| **Memory / buffer cache** | Lower cache hit ratio, more temp file/sort spills, memory pressure | Concurrent queries claim working memory, evicting cached pages |
| **Network / DB proxy** | Network saturation, DB proxy queueing, timeouts | Opening extra pools hits proxy queue or link limits |
| **Spring Batch metadata** | Slow `BATCH_STEP_EXECUTION` / `BATCH_STEP_EXECUTION_CONTEXT` updates | Excessive partitions/chunks strain `JobRepository` |

Never treat `maximumPoolSize` as the number of connections constantly open: it is **the upper cap for one pool**. Actual open connections depend on `minimumIdle`, pool mechanics, and load. When sizing safe limits, however, still budget against **the maximum reachable count**.

## 4. The Anti-pattern Across Spring Batch Scaling Models

| Model | How It Fails | How to Fix It |
| --- | --- | --- |
| **Multi-threaded step** | Raising `TaskExecutor` from 4 to 32 threads while `DataSource`/DB handles only a few concurrent queries | Measure pool wait times, cap threads, verify reader/writer thread safety |
| **Parallel steps** | Concurrent steps read and write the same large table, multiplying DB load | Schedule steps under a shared budget; decouple contending stages |
| **Local partitioning** | Raising `gridSize`/executor beyond database capacity | Cap effective executor concurrency; tune partition and chunk sizes |
| **Remote partitioning** | Autoscaling worker pods by queue depth while each pod opens a large JDBC pool | Cap `maxReplicas`, consumer concurrency, and JDBC pools under a total budget |
| **Remote chunking** | Scaling consumers to clear backlog while DB writes are the bottleneck | Bound in-flight chunks, prefetch/concurrency, apply backpressure and backoff retries |

**Note:** `gridSize` in partitioning guides how many slices are created—it does not guarantee exactly `gridSize` connections or transactions. Actual concurrency depends on the executor, replica count, worker implementation, connection pools, and sibling steps. A single worker thread may sometimes use multiple connections (business DB, `JobRepository`, audit, or external services); never assume "1 thread = 1 connection."

When multiple jobs share one database, calculate **the combined load of all jobs and applications**, rather than tuning each job in isolation.

## 5. Calculate a Connection Budget Before Scaling

Let:

- `C_db`: connection cap of the database or database proxy.
- `C_reserved`: reserve for DBA tasks, failover, monitoring, and system overhead.
- `C_other`: peak connections reserved for other services.
- `C_manager`: connections needed by the manager/`JobRepository`, listeners, and coordinators.
- `P_worker`: `maximumPoolSize` per worker replica (plus additional pools if a worker uses multiple `DataSource`s).
- `W`: number of concurrent worker replicas.

Preliminary budget for workers:

\[
C_{\text{batch}} = C_{\text{db}} - C_{\text{reserved}} - C_{\text{other}} - C_{\text{manager}}
\]

Minimum connection safety condition:

\[
W \times P_{\text{worker}} \le C_{\text{batch}}
\qquad\Longrightarrow\qquad
W_{\max} \le \left\lfloor \frac{C_{\text{batch}}}{P_{\text{worker}}} \right\rfloor
\]

With multiple worker groups or multiple pools:

\[
\sum_{i=1}^{n} W_i\,P_i + C_{\text{manager}}
+ C_{\text{other}} + C_{\text{reserved}} \le C_{\text{db}}
\]

This is a **connection protection bound**, **not a formula predicting optimal throughput**. Real DB CPU, I/O, locks, bandwidth, and pool constraints often place the optimal worker count much lower. With multiple DB nodes/shards, compute per endpoint/node rather than mechanically summing cluster capacity.

### Calculation Example

Suppose a database has the following operational assumptions:

| Component | Connections |
| --- | ---: |
| DB limit (`C_db`) | 180 |
| Ops reserve and headroom (`C_reserved`) | 20 |
| Other online services (`C_other`) | 60 |
| Manager/metadata (`C_manager`) | 10 |
| **Remaining for workers** | **90** |

Each worker pod sets `maximumPoolSize=12`:

- 10 workers can request up to **120** connections, exceeding the 90-connection worker budget.
- The preliminary cap is `floor(90 / 12) = 7` workers, leaving only **6 spare slots** in the worker budget.
- Starting tests at **4–6 workers** leaves healthier headroom; e.g., 6 workers use at most 72 connections under these assumptions.

This calculation considers only one pool per worker. If each worker holds **two pools** (business DB and Batch metadata DB), account for **each target database**. If both point to the same endpoint, sum them. If they hit separate endpoints, budget each independently.

**Common pitfall:** shrinking `maximumPoolSize` per worker down to a tiny value just to squeeze in unlimited workers. That creates in-pod pool queues and raises timeouts without increasing throughput. Tune worker count, per-worker concurrency, pool size, and database throughput together.

## 6. Proof Signals: More Workers, Lower Throughput

Do not look solely at "workers still have idle CPU" or "queue backlog is huge." Monitor end-to-end throughput and latency alongside DB load.

The table below uses **illustrative numbers**, not real benchmark results:

| Running Workers | Throughput (records/s) | p95 Chunk Time | Pool Acquire p95 | DB CPU | Rollbacks/min |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 2 | 1,100 | 0.8 s | 5 ms | 35% | 0 |
| 4 | 2,000 | 1.0 s | 8 ms | 55% | 0 |
| 6 | 2,550 | 1.3 s | 20 ms | 72% | 1 |
| 8 | 2,650 | 2.6 s | 160 ms | 91% | 4 |
| 12 | 2,200 | 5.5 s | 1,800 ms | 98% | 27 |

From 8 workers, scaling to 12 fails to finish the job sooner; throughput drops while wait times and rollbacks surge. A sensible operating point may be 6–8 workers, pending SLA checks and headroom for online traffic.

### Metrics to Correlate Side by Side

**In Spring Batch:**
- `JobExecution`/`StepExecution` status, duration, read/write/commit/rollback/skip counts.
- Records/s and commits/s over **time windows**, not just cumulative totals.
- Running, waiting, completed, and failed partitions; partition size skew.
- Retry counts, chunk latency p50/p95/p99, JDBC errors, timeouts, and deadlocks.

**In the application / connection pool:**
- Hikari active, idle, pending, total connections; connection acquisition wait times.
- Worker pod count, thread pool active/queued/rejected; in-flight messages/chunks.
- JVM heap, GC pauses, CPU; thread dumps when workers stall together.

**In the database:**
- Active sessions, waiting sessions, max sessions; CPU, I/O throughput/latency.
- Query latency p95/p99, transaction age, lock waits/deadlocks.
- WAL/redo generation, log flush times, replication lag, disk space, and connection auth failures.
- Load on sibling services (to spot batch causing collateral impact).

Exact metric names depend on Micrometer, Spring Boot Actuator, HikariCP, DB engine, and monitoring setup. **Distinguish pool acquire timeouts from DB slot exhaustion:** pool timeouts can happen even when the DB has free connections if requests inside the same pod hold connections too long or `maximumPoolSize` is too small.

## 7. PostgreSQL Observation Queries

Examples use PostgreSQL; MySQL, SQL Server, or Oracle require their corresponding views/commands. These queries are **read-only** and should run under appropriate monitoring privileges.

### 7.1. Check Connection Ceiling and Session Counts

```sql
SHOW max_connections;

SELECT
    application_name,
    state,
    wait_event_type,
    COUNT(*) AS sessions
FROM pg_stat_activity
WHERE datname = current_database()
GROUP BY application_name, state, wait_event_type
ORDER BY sessions DESC;
```

To separate manager from workers, configure `application_name` or connection tags cleanly; never assume all sessions belong to a single job.

### 7.2. Find Waiting Queries and Long-Running Transactions

```sql
SELECT
    pid,
    application_name,
    state,
    wait_event_type,
    wait_event,
    NOW() - xact_start AS transaction_age,
    NOW() - query_start AS query_age,
    LEFT(query, 180) AS query_excerpt
FROM pg_stat_activity
WHERE datname = current_database()
  AND state <> 'idle'
ORDER BY xact_start NULLS LAST;
```

Identify whether sessions are waiting on locks, I/O, or executing expensive queries rather than just counting connections. Query excerpts can contain sensitive business values, so restrict access and log retention.

### 7.3. Correlate Spring Batch Metadata

```sql
SELECT
    STEP_NAME,
    STATUS,
    READ_COUNT,
    WRITE_COUNT,
    COMMIT_COUNT,
    ROLLBACK_COUNT,
    START_TIME,
    END_TIME
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = ?
ORDER BY STEP_EXECUTION_ID;
```

`?` is a prepared statement placeholder. Compare partitions under the same `JOB_EXECUTION_ID`. If all partitions are rolling back and slow to commit, inspect the shared DB/pool. If only one partition stalls while siblings run smoothly, suspect **data skew**, a hot key range, bad input rows, or that partition's query plan.

`LAST_UPDATED`, if queried as well, is **not a continuous heartbeat**; it records when Batch metadata was last written. Concluding a worker died requires checking runtime state, logs, and progress metrics.

## 8. Configuring Concurrency Limits on Workers

Configure limits across **three layers**: worker replica count, concurrent tasks per worker, and connections per pool.

### 8.1. Spring Boot Pool Configuration Example

```yaml
spring:
  datasource:
    hikari:
      maximum-pool-size: 8
      minimum-idle: 2
      connection-timeout: 30000

# Values above are illustrative only; tune via load testing.
```

`maximum-pool-size` caps a single `HikariDataSource`, not the cluster-wide quota. For example, 8 pods each capped at 8 can open **64 connections** against the same `DataSource`. If separate pools exist for `JobRepository` or an audit DB, add their capacity too.

`connection-timeout` is how long callers wait for a connection from the pool. Raising the timeout delays failures, **without adding DB capacity**.

### 8.2. Task Executor Bounds in Local Partitioning

```java
@Configuration
class BatchConcurrencyConfig {

    @Bean
    ThreadPoolTaskExecutor batchPartitionExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(8);
        executor.setThreadNamePrefix("batch-partition-");
        executor.initialize();
        return executor;
    }
}
```

When attached to a partition step, roughly up to 4 executor tasks run concurrently in this pool; extra tasks queue within the queue capacity. If total tasks can exceed pool + queue capacity, define a rejection policy and control how many partitions are dispatched. Never assume `gridSize=16` means the database sees exactly 16 connections.

For a **multi-threaded chunk step**, also bound `TaskExecutor` and verify `ItemReader`/`ItemWriter` thread safety. Depending on the Spring Batch version and builder usage, step-level concurrency throttling varies; prefer an executor with explicit bounds and verify runtime behavior.

### 8.3. Bounding Remote Workers

In Kubernetes, cap replica count and consumer concurrency so total transactions stay within budget, for example:

```yaml
# Partial application configuration (illustrative), not a built-in Spring Batch API.
batch:
  worker:
    consumer-concurrency: 2
    max-inflight-chunks: 4
```

These keys **must actually be wired into your application/broker listener**. Putting them in `application.yml` does not throttle anything on its own.

If using HPA/KEDA driven by queue depth, set a strict `maxReplicas` cap and sensible scaling policies; queues also grow when the DB slows down, so scaling blindly on backlog worsens overload. Pair queue lag with CPU/DB pool latency or capacity signals where supported.

## 9. Backpressure and Retries: Do Not Turn Load Errors Into Query Storms

**Backpressure** limits active work when downstream (the database) cannot keep up. In distributed batching, enforce it at multiple points:

- Manager caps simultaneously active partitions; the rest wait.
- Consumers cap in-flight/prefetch messages, concurrency, and batch fetch rate.
- Executors use bounded queues with explicit rejection or dispatch deferral when full.
- Readers/writers cap concurrent DB requests and use bulk operations where transactions and DB allow.
- Autoscalers consider DB budgets and saturation signals rather than queue depth alone.

**Purposeful retries:** for transient deadlocks/timeouts, use bounded retries with exponential backoff and jitter so workers do not retry in lockstep. However, for connection exhaustion caused by sustained overload, continuous retries add more pressure. Past an error threshold, throttle concurrency or pause reading new work.

Example policy logic (pseudocode, not a built-in API):

```text
when transientDatabaseFailure:
    if retryCount < maxRetries and dbIsHealthyEnough:
        wait exponentialBackoffWithJitter(retryCount)
        retry current chunk
    else:
        stop accepting new work
        fail/park current unit for controlled recovery
```

Never retry unrecoverable data errors (permanent schema/constraint violations, malformed data) as if they were transient DB glitches. Chunk retries after rollback must rely on transaction-safe, idempotent writers; external APIs may have received calls even when the DB transaction rolled back.

## 10. Choosing Chunk Size and Transaction Boundaries

Chunk size directly governs commit frequency, lock duration, metadata writes, and how much work must be replayed on failure.

| Chunk Size | Potential Benefit | Risk When DB Is the Bottleneck |
| --- | --- | --- |
| **Very small** | Short transactions, small rollbacks | Heavy round-trips/commits/metadata writes; high overhead |
| **Moderate** | Balances commit overhead and batch writes | Must measure per SQL pattern and workload |
| **Very large** | Cuts per-record commit overhead in some cases | Long lock holds, high memory, huge transaction logs, costly rollbacks |

There is no single "best" chunk size for every database. Testing values like 100, 500, and 1,000 in staging is a starting point—**not a universal default**. Measure throughput, p95 commit latency, memory, locks, and rollbacks.

High-leverage improvements before adding workers:

1. Index reader predicates and writer lookup/upsert keys properly; verify with `EXPLAIN` and execution plans.
2. Read via indexed keyset/ID or partition ranges instead of repeatedly scanning one giant table.
3. Enable JDBC batching/bulk operations where appropriate while preserving idempotency and transaction bounds.
4. Eliminate N+1 per-item queries; cache reference data safely.
5. Reduce contention on hot rows/aggregates; partition by keys that avoid write conflicts.
6. Offload reads to read replicas when consistency and replication lag allow; writers still obey primary capacity.
7. Consider DB sharding, replicas, or vertical scaling only after measuring and evaluating consistency/migration costs.

Raising `lock_timeout` or `connectionTimeout` to mask symptoms does not fix bad query plans or hot lock spots.

## 11. Benchmarking to Find the Optimal Scale Point

Design benchmarks as controlled experiments rather than running once at max worker count.

### Measurement Conditions

- Use production-representative datasets and key distributions (including hot keys, large records, and skewed partitions).
- Hold queries, indexes, schemas, JVM/GC settings, chunk size, isolation level, and pool size constant across runs **except for the single variable under test**.
- Run against equivalent DB load; if other apps share the DB, record a baseline.
- Compare only after consistent warm-up so caches and input state do not skew runs.
- Across reruns, reset data or ensure idempotency so the second run is not "faster" just because rows were already processed.

### Test Sweep

For example, run sequentially at 1, 2, 4, 6, 8, and 10 workers. At each step, record:

| Measured Metric | Purpose |
| --- | --- |
| Records/s, job completion time | Verify whether scaling actually delivers gains |
| DB CPU, disk latency, WAL/redo flush, pool pending | Identify resource ceilings |
| p95/p99 query/commit latency, deadlocks, timeouts | Spot contention before catastrophic failure |
| Rollback/retry counts, step failure rate | Measure the cost of parallelism |
| Online traffic load, DB headroom, replica lag | Prevent batch tuning from harming online systems |
| Pod/DB cost per million records | Assess economic efficiency |

Compute **speedup** and **parallel efficiency** to spot diminishing returns:

\[
S(W)=\frac{T(1)}{T(W)}, \qquad E(W)=\frac{S(W)}{W}
\]

Where `T(W)` is completion time for the same workload with `W` workers. If `T(8)` improves only 10% over `T(6)` while DB latency doubles, 8 workers likely fail operational targets.

Choose the **highest worker count that still meets SLAs, stability, and headroom**—not necessarily the one with the peak raw throughput in a single run. Document measurements and configs so operators can reproduce them.

## 12. Real-World Scenario: Scaling Pods Slowed Both Batch and API

**Context:** a nightly order-import system uses remote partitioning. Workers read from a source DB and write to a business DB that also serves a REST API. Manager and workers share `JdbcJobRepository`. Each worker has a Hikari pool capped at 12 connections.

**Symptoms:** scaling from 4 to 12 pods after seeing a large queue backlog. Ten minutes later, import records/s drops, API latency spikes, pods log `Connection is not available, request timed out`, and Batch steps show rising `ROLLBACK_COUNT`.

**Evidence-based investigation:**

1. Compare pod count, per-pool connections, and total DB sessions before/after scaling.
2. Spot rising lock-waiting sessions and p95 DB query times alongside cache misses and WAL flush latency.
3. Discover multiple partitions updating the same hot order-group row, causing cascading lock waits.
4. Check rollbacks/retries: timed-out chunks retry simultaneously, loading the DB even harder.
5. Correlate API latency spikes over the exact same window—collateral impact on the shared DB despite zero API code changes.

**Remediation:**

- Scale workers back down to the measured stable level (e.g., 4 or 6) and stop dispatching partitions/chunks beyond budget.
- Lower consumer concurrency or in-flight chunks; bound retries and add backoff with jitter.
- Optimize queries/indexes and adjust partition keys to avoid write conflicts; evaluate JDBC batching.
- Enforce worker/pool caps aligned with the connection budget and re-benchmark step by step.
- Verify clean job restart with zero lost records or duplicate side effects before ramping load again.

**Lesson:** reducing worker count can make **the job finish sooner** and protect online services when the DB is saturated. That does not mean you always want fewer workers; choose concurrency after measuring the real bottleneck.

## 13. Runbook: Handling Database Overload Caused by Workers

During live production overload, prioritize restoring stability and protecting data integrity.

**Containment Phase**

1. Record `jobExecutionId`, `stepExecutionId`, partition names, timestamp of replica/concurrency changes, and current pool settings.
2. Compare throughput, DB resource metrics, pool waits, lock waits, and error rates on the same timeline.
3. Identify which DB is affected (business DB, source DB, `JobRepository`, or multiple)—avoid lumping all databases together.
4. Check sibling application load and SLA priorities; inspect actual active connections and waiting sessions.

**Load-Shedding Phase**

1. Halt autoscaling or lower scaling caps to a previously verified safe level.
2. Reduce task/consumer concurrency or pause new batch intake via official operational controls.
3. For running workers, prefer controlled graceful stops where possible; avoid mass-killing pods that trigger simultaneous chunk redeliveries.
4. Curb retry storms via backoff, circuit breakers, or delay queues per architecture; confirm rollbacks/timeouts subside.
5. **Never edit `BATCH_*` metadata via raw SQL**, purge queues blindly, or force `COMPLETED` status to silence alerts.

**Recovery Phase**

1. Diagnose the underlying query, hot lock, I/O, or pool bottleneck and fix it before scaling back up.
2. Identify committed chunks/partitions and external side effects; verify idempotency.
3. Restart via Spring Batch mechanisms once safe, confirming old workers have stopped so the same slice never runs concurrently.
4. Ramp load incrementally while tracking throughput, pool waits, and DB latency; stop once gains plateau.
5. Reconcile record counts, business outcomes, and impact on sibling apps; update alert thresholds, autoscaler limits, and ops docs.

If an emergency stop is required to protect a shared DB, operators must weigh in-flight transactions: force-killing pods triggers rollbacks and redeliveries, especially under remote chunking. Recovery plans must cover acks, retries, restarts, and output consistency.

## 14. Common Reasoning Errors

| Wrong Conclusion | Why It Is Wrong | Sound Evaluation |
| --- | --- | --- |
| "Queue is long, add workers." | Queues also grow when the DB falls behind; adding workers worsens congestion | Inspect DB capacity, lag, pool waits, and cap in-flight work |
| "DB `max_connections=500`, so run 500 workers." | Each worker opens multiple connections; DB is also bounded by CPU/I/O/locks | Sum pool limits and benchmark |
| "Hikari pool of 10 per pod is small." | 30 pods can open 300 connections; manager and other apps use the DB too | Sum per endpoint at peak scale |
| "DB CPU is below 100%, so not saturated." | I/O, locks, WAL, proxy, or connection limits can bottleneck before CPU | Analyze wait events and query latency |
| "Raise timeout to eliminate errors." | Only delays failure while queues fill deeper | Limit concurrency and fix the slow stage |
| "Retries fix all transient errors." | Unchecked retries amplify load; permanent errors never self-heal | Classify errors, bound backoff, set stop thresholds |
| "Just shrink the pool." | Tiny pools cause internal queueing; throughput stays low | Tune pool, workers, threads, chunks, and queries together |
| "Status `COMPLETED` is enough." | External side effects may duplicate; data skew can hide bugs | Reconcile output data and idempotency |

## 15. Checklist Before Scaling Workers

- [ ] Identify **which database** is the bottleneck and which pools hit that endpoint.
- [ ] Capture baseline throughput, latency, CPU, I/O, lock waits, pool pending, and retries.
- [ ] Sum potential connection caps across manager, worker replicas, secondary `DataSource`s, and online apps.
- [ ] Reserve headroom for monitoring, admin tasks, failover, and traffic spikes.
- [ ] Measure concurrency across `TaskExecutor`, partition handlers, consumers/brokers, and HPA/KEDA.
- [ ] Establish maximum safe DB throughput via **benchmarking**, not by guessing from `max_connections`.
- [ ] Verify thread safety, partition data skew, SQL plans, indexes, and hot keys.
- [ ] Enforce bounded queues/backpressure and finite retries with proper backoff.
- [ ] Define scaling stop thresholds when DB latency, lock waits, or pool waits exceed bounds.
- [ ] Verify restarts, output consistency, deduplication, and impact on sibling apps.
- [ ] Prepare a rollback plan and operational controls to shed load quickly if needed.

## 16. Self-Check Exercises

**Exercise 1 — Connection Budget**

A PostgreSQL instance allows at most 160 connections; 20 are reserved, online services need up to 70, and the manager needs 10. Each worker has one pool capped at 10 connections.

- Budget available for workers = `160 - 20 - 70 - 10 = 60` connections.
- Theoretical connection ceiling = `floor(60 / 10) = 6` workers.
- Because 6 workers consume the entire budget, **4–5 workers** are usually the right starting test points; the final pick depends on CPU/I/O/lock benchmarks and headroom.
- If each worker opens a second 4-connection pool to **the same DB**, count 14 connections/worker, dropping the preliminary cap to `floor(60 / 14) = 4` workers.

**Exercise 2 — Reading Charts**

A job scales from 6 to 10 workers: records/s rises 3%, yet p95 query time jumps 90%, pool pending climbs from 0 to 25, and rollbacks quadruple. Should you scale further to 14 workers? **Do not scale up before investigating**: throughput is already near saturation; inspect DB waits/locks/I/O and hold or reduce concurrency, then optimize queries and re-test.

**Exercise 3 — Safety Assessment**

A remote chunking job has a writer calling an external API and inserting into a DB. On DB timeouts, the broker redelivers messages. To prevent retries/restarts from creating duplicate orders, you need stable business identifiers per order, unique constraints/upserts or idempotency keys for external side effects, and coordinated ack/commit semantics across the pipeline. Raising pool size or worker count alone never eliminates duplicate risks.

## References

- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): multi-threaded steps, parallel steps, partitioning, and remote chunking.
- [Spring Batch Reference — Configuring and Running a Job](https://docs.spring.io/spring-batch/reference/job.html): job lifecycle, execution, restarts, and `JobRepository`.
- [Spring Batch Reference — Controlling Step Flow](https://docs.spring.io/spring-batch/reference/step/controlling-flow.html): statuses and step transition rules.
- [HikariCP — Configuration Knobs](https://github.com/brettwooldridge/HikariCP#configuration-knobs-baby): `maximumPoolSize`, `minimumIdle`, `connectionTimeout`.
- [PostgreSQL — Monitoring Database Activity](https://www.postgresql.org/docs/current/monitoring-stats.html): `pg_stat_activity`, wait events, and DB statistics.
- [PostgreSQL — Connection Settings](https://www.postgresql.org/docs/current/runtime-config-connection.html): `max_connections` and connection management.

**Guiding principle:** for parallel Spring Batch, worker scale must be governed by **the serving capacity of the slowest downstream system**. Use a connection budget for preliminary safety bounds, use throughput/latency/locks/I/O to find the optimum, and apply backpressure to protect databases under unexpected load. Proper scaling must speed up job completion **without sacrificing consistency, restartability, or the SLAs of sibling services**.
