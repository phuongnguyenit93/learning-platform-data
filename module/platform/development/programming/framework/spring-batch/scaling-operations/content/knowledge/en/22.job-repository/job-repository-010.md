# Monitoring Metadata Write Latency in Spring Batch JobRepository

A batch job can read millions of records very quickly yet spend substantial time **persisting status and checkpoints**. When Spring Batch creates a `JobExecution`, saves a `StepExecution`, or updates an `ExecutionContext`, those operations must finish reliably enough for the job to be **monitored and restarted properly**. If the metadata database slows down, chunks can stall, workers wait for connections, or jobs fail right while updating progress.

**Monitoring metadata write latency** means measuring the real latency of write operations through `JobRepository` and identifying *where time goes*: waiting for connections, waiting on locks, executing SQL, serializing contexts, committing transactions, or network overhead. That provides the basis to distinguish a bottlenecked repository from a slow reader/processor/writer, instead of scaling threads and pools on guesswork.

This lesson belongs to the **JobRepository** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. Examples target Spring Batch 5.x, Spring Boot 3.x, HikariCP, Micrometer, and PostgreSQL; the concepts apply equally when scaling with multi-threaded steps, parallel steps, local/remote partitioning, and remote chunking. The ultimate goal is to guarantee **committed throughput, consistent checkpoints, safe retry/restart, and realistic operational SLAs**.

## 1. Which clock is "metadata write latency" actually measuring?

A single `JobRepository.update(stepExecution)` call involves several distinct clocks:

| Clock | Start / end | Question answered |
| --- | --- | --- |
| **Repository method latency** | Before and after the repository method call | How long was the caller blocked on this API? |
| **Connection acquisition latency** | From request until JDBC Connection is granted | Is there pool queueing? |
| **SQL statement execution latency** | JDBC sends command until driver receives result | How long did the query run/wait on DB? |
| **Lock wait time** | From waiting for a lock until granted or timed out | Is another transaction holding the resource? |
| **Transaction duration** | Transaction begin to commit/rollback | How long are connections/locks held? |
| **Commit latency** | Commit start until DB acknowledgment | How long do WAL/fsync, replication, and DB/network take? |
| **End-to-end checkpoint cost** | Chunk needs state saved until state is durable | How long is restart progress delayed? |

These numbers **do not add mechanically** because several intervals overlap. For instance, statement latency can **include** lock wait time; method latency can include connection borrowing; a transaction can span both SQL and commit.

**Where you measure dictates the numbers:** Instrumenting at the Spring AOP layer inside vs. outside transaction advice determines whether measured method time **includes or excludes commit**. To be sure, check advice ordering and correlate with JDBC/DB traces on the exact runtime version.

## 2. What metadata does JobRepository write?

In Spring Batch's JDBC repository, batch state is written to `BATCH_*` tables.

| Batch operation | Related API / object | Metadata tables typically affected |
| --- | --- | --- |
| Create JobInstance | `createJobInstance(...)`, resolves identifying parameters | `BATCH_JOB_INSTANCE` |
| Create JobExecution | `createJobExecution(...)` | `BATCH_JOB_EXECUTION`, parameters table, and possibly a new instance |
| Add StepExecution | `add(StepExecution)` | `BATCH_STEP_EXECUTION`, initial context |
| Update JobExecution | `update(JobExecution)` | `BATCH_JOB_EXECUTION` |
| Update StepExecution | `update(StepExecution)` | `BATCH_STEP_EXECUTION` |
| Write ExecutionContext | `updateExecutionContext(...)` | `BATCH_STEP_EXECUTION_CONTEXT` or `BATCH_JOB_EXECUTION_CONTEXT` |
| Lookup for restart | `getLastStepExecution(...)`, `getLastJobExecution(...)`, etc. | Metadata reads, **not write latency** |

Several creation/write operations occur under different transactions; there is no rule that "one chunk = exactly one UPDATE statement." Exact SQL count depends on the JDBC repository, how the step executes, state-saving settings, listeners, Spring Batch version, and transaction manager.

Collect **method latency + SQL latency + database metrics**; counting rows in `BATCH_STEP_EXECUTION` alone never reveals write duration.

## 3. Path of a single metadata update

```mermaid
flowchart LR
    STEP["Chunk / Step / Job lifecycle"] --> REPO["JobRepository API"]
    REPO --> TX["Transaction interceptor"]
    TX --> DS["DataSource / Hikari pool"]
    DS --> SQL["JDBC metadata SQL"]
    SQL --> LOCK["DB locks / indexes / WAL"]
    LOCK --> COMMIT["Commit / rollback"]
    COMMIT --> STEP
```

Bottlenecks along the path can be:

1. Caller never reaches the repository because it is waiting on the processor or writer.
2. Repository waits to borrow a connection from the metadata pool.
3. SQL waits on locks, index pages, or I/O.
4. Serializing an oversized `ExecutionContext` consumes CPU/GC.
5. Transaction commit is slow due to WAL/durable storage or synchronous replication.
6. Retries/rollbacks force repeated operations.
7. Manager waits on workers/replies even though the metadata DB is completely idle.

Therefore, **seeing `StepExecution.LAST_UPDATED` 30 seconds behind now does not mean one UPDATE took 30 seconds**. The step might be processing a long chunk, the reader might be waiting on an API, or a worker might be hung; `LAST_UPDATED` is not a latency histogram.

## 4. Separating metadata latency from business-data latency

Both write paths must be measured separately:

| Aspect | Metadata write | Business write |
| --- | --- | --- |
| Component | `JobRepository` | `ItemWriter`/DAO/target API |
| Target | Job/Step status, counters, context | Orders, payments, inventory, files, events |
| Data source | Metadata DataSource; may share DB with business | Business DataSource or remote service |
| Typical symptom | Slow job/step state updates, repository errors, long checkpoints | High writer latency, business table locks, downstream 429s |
| Common tuning | Reduce metadata overhead, tune pool/SQL, balance steps/partitions | Indexes, queries, batch writes, business-key partitioning |
| Failure risk | Restarts may replay or leave stale job status | Missing business data, rollbacks, uncertain side effects |

If both share the same PostgreSQL instance, locks, CPU, and connection budgets interact, yet **which tables have slow SQL** must still be verified.

A dedicated `JobRepository` provides clearer observability, though metadata and business writes may then commit in **two independent transactions**; in exchange, you need idempotent writers and reconciliation procedures when only one side commits.

## 5. Minimum measurements needed in production

For each repository operation group, collect:

- **Calls/s:** invocation rate and metadata creation/update cadence.
- **Latency P50/P95/P99:** tail latency can stall managers/workers even when averages look low.
- **Error count/rate:** timeouts, connection failures, optimistic locking, deadlocks, serialization conflicts.
- **Active/pending pool:** pool slot exhaustion or long-held connections.
- **SQL execution + transaction/commit latency:** separate DB slowness from Java serialization overhead.
- **Job/step throughput:** committed items/s, chunk duration, `JobExecution` elapsed time.
- **Concurrency:** active steps/partitions, JVM count, and concurrent transactions.
- **Context size:** serialized `ExecutionContext` size and write rate.
- **Restart safety:** jobs failing on metadata write errors and post-recovery data reconciliation results.

Group methods clearly: `createJobExecution`, `addStepExecution`, `updateStepExecution`, `updateJobExecution`, `updateExecutionContext`; if an AOP wrapper only exposes `update`, add a bounded entity tag (`job`/`step`/`other`) or correlate SQL to tell `JobExecution` vs. `StepExecution` updates apart.

**Do not attach `JobExecutionId`, `StepExecutionId`, or business keys to every metric label.** They create extreme cardinality. Store specific identifiers in structured logs/traces under appropriate data policies.

## 6. Using histograms and percentiles instead of averages alone

Suppose a metadata update type is called 10,000 times:

- 9,900 calls take 8 ms.
- 90 calls take 120 ms.
- 10 calls take 3,000 ms.

The average is only around:

\[
\overline{t}=
\frac{9{,}900\times8+90\times120+10\times3{,}000}{10{,}000}
=12\text{ ms}
\]

Yet those 3-second outliers can hit right on final chunks or manager status updates; looking only at the 12 ms average hides the incident.

Metrics to understand:

| Metric | Interpretation | When to use |
| --- | --- | --- |
| P50 | Roughly half of calls are faster than this | Normal baseline |
| P95 | 95% of calls do not exceed this value | Detecting common tail latency |
| P99 | 99% of calls do not exceed this value | Detecting rare slow operations |
| Max | Slowest call in the window | Useful for debugging, sensitive to outliers |
| Error rate | Fraction of failed calls | Measuring reliability |
| Latency histogram | Bucketed distribution | Aggregating across pods, computing SLOs |

**Note:** In the example above, 99% of calls take 8 ms; under nearest-rank percentiles, **P99 is only 8 ms**, **P99.9 is 120 ms**, and the 10 three-second calls sit in the top 0.1% tail. To observe them, track higher percentiles (P99.9), max, or slow-operation tracing. Do not assume P99 catches every outlier.

When aggregating across multiple pods, **never average per-pod P95/P99 values** and call that cluster P95. Use compatible histogram/timer buckets to compute merged percentiles or query histograms in your metrics backend.

## 7. Built-in metrics vs. custom metrics

Spring Batch 5.x integrates observability/metrics for parts of batch execution when configured with Micrometer. However, **do not assume separate timers exist automatically for every JDBC `JobRepository.updateExecutionContext` call**.

| Metrics source | Typically helps answer | Limitation |
| --- | --- | --- |
| Spring Batch job/step metrics | How long jobs and steps run | Includes business processing time; does not isolate metadata |
| Spring Batch chunk/process/read/write metrics (if enabled) | Which chunk phase is slow | Does not automatically measure all repository transactions |
| HikariCP/Micrometer | Connection waits, hold times, pool saturation | Does not show which metadata SQL is blocked |
| JDBC instrumentation / SQL tracing | Query/statement duration | Often misses Java-side context serialization and commit overhead |
| Database stats/logs | Lock waits, I/O, CPU, deadlocks, statement times | Must be correlated back to specific jobs/steps/requests |
| Custom repository timer | Wall-clock time at create/update APIs | May exclude commit depending on AOP/transaction order |

**Recommended strategy:** Combine multiple complementary layers. A custom timer is just **one lens**; it does not replace pool, SQL, or database metrics.

## 8. Adding a timer with Spring AOP and Micrometer

The following Spring Boot 3.x / Spring Batch 5.x example measures **elapsed wall-clock duration of repository write API calls**. It does not alter metadata write behavior; it only records duration around the method call. Requires Spring AOP/Micrometer and verification that the aspect actually proxies the runtime repository bean.

```java
import java.util.Set;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.aspectj.lang.ProceedingJoinPoint;
import org.aspectj.lang.annotation.Around;
import org.aspectj.lang.annotation.Aspect;
import org.springframework.stereotype.Component;

@Aspect
@Component
public final class JobRepositoryWriteTimingAspect {

    private static final Set<String> WRITE_METHODS = Set.of(
            "createJobInstance",
            "createJobExecution",
            "add",
            "update",
            "updateExecutionContext");

    private final MeterRegistry meterRegistry;

    public JobRepositoryWriteTimingAspect(MeterRegistry meterRegistry) {
        this.meterRegistry = meterRegistry;
    }

    @Around(
        "execution(* org.springframework.batch.core.repository.JobRepository.*(..))")
    public Object measureWrite(ProceedingJoinPoint invocation)
            throws Throwable {

        String method = invocation.getSignature().getName();

        if (!WRITE_METHODS.contains(method)) {
            return invocation.proceed();
        }

        Timer.Sample sample = Timer.start(meterRegistry);
        String outcome = "success";
        try {
            return invocation.proceed();
        } catch (Throwable failure) {
            outcome = "error";
            throw failure;
        } finally {
            Timer timer = Timer.builder(
                        "batch.repository.write.duration")
                    .description("Elapsed repository write method time")
                    .tags("operation", method,
                          "outcome", outcome)
                    .publishPercentileHistogram()
                    .register(meterRegistry);
            sample.stop(timer);
        }
    }
}
```

### Interpreting the example accurately

1. `batch.repository.write.duration` is a **custom metric**, not a default name provided by Spring Batch.
2. The `operation` tag is bounded to `JobRepository` method names; `outcome` is only `success/error`, keeping cardinality bounded.
3. Both `update(JobExecution)` and `update(StepExecution)` overloads collapse into `operation=update`. To separate them, add a **bounded entity tag** (`job`/`step`/`other`), never an ID.
4. The timer measures *elapsed time of the intercepted method*; **transaction commit may sit outside the timer** depending on AOP transaction advice ordering. Confirm with traces and DB metrics.
5. An interface pointcut may miss execution paths if the repository is customized/decorated or wrapped in another proxy; smoke-test that timer counts increment during real job runs.
6. Aspects also add overhead and generate histogram buckets. Measure overhead under load tests; avoid enabling unnecessary client-side percentiles across hundreds of series.
7. Some metadata creation operations invoke multiple DAOs/SQL statements; the timer does not represent individual SQL duration.

If your project avoids Spring AOP, instrument at a facade/wrapper invoking the repository or via JDBC instrumentation. **Never fork internal Spring Batch DAOs** just to add timing logs; copying DAOs raises maintenance costs and risks breaking lifecycle invariants.

## 9. Categorizing errors instead of only success/error

The timer in section 8 only distinguishes `success`/`error`. In diagnostics, pool exhaustion is completely different from optimistic locking or a DB deadlock.

A useful taxonomy:

| Error category | Common signal | Remediation path |
| --- | --- | --- |
| `pool_timeout` | Hikari checkout timeout | Pool sizing, connection hold time, DB saturation |
| `sql_lock_wait_timeout` | Database lock wait expired | Blocking transaction, lock order, isolation |
| `deadlock` | PostgreSQL `40P01` or vendor equivalent | Analyze deadlock graph; rollback/retry in right scope |
| `serialization_conflict` | PostgreSQL `40001` | Check isolation, bounded full-transaction retries |
| `optimistic_conflict` | Version mismatch on StepExecution/JobExecution | Is code updating the same execution with bad concurrency? |
| `connection_unavailable` | DB/network unavailable | Connectivity, failover, connection budget |
| `serialization_error` | Failed to serialize ExecutionContext | Non-serializable keys/values, oversized/corrupt state |

**Never use raw `exception.getMessage()` as a metric tag.** Messages often contain SQL, IDs, payloads, or unbounded strings. Write a classifier mapping exceptions to a fixed category set; keep exception class, SQLSTATE, and correlation IDs in controlled traces/logs.

Example structured log when detecting a slow update:

```json
{
  "component": "JobRepository",
  "operation": "updateExecutionContext",
  "entity": "StepExecution",
  "jobName": "nightlyImport",
  "stepName": "loadPartition",
  "durationMs": 415,
  "outcome": "success",
  "poolName": "batch-metadata-pool",
  "traceId": "example-trace-id"
}
```

This is an **application-defined log schema**, not JSON emitted by Spring Batch itself. Keep job/step IDs in logs for debugging rather than turning high-cardinality identifiers into metric labels.

## 10. Measuring transaction commit and advice ordering

A common measurement mistake is reading a method timer and concluding **"metadata commit only takes 5 ms."** When the transaction interceptor opens a transaction before the method and commits **after the method returns**, an aspect running **inside** the interceptor never sees the commit time.

```mermaid
sequenceDiagram
    participant C as Caller
    participant O as Outer aspect / tracing
    participant T as Transaction interceptor
    participant I as Inner aspect / timer
    participant R as Repository DAO
    participant D as DB
    C->>O: update(StepExecution)
    O->>T: begin transaction
    T->>I: start timer
    I->>R: update metadata SQL
    R->>D: UPDATE ...
    D-->>R: SQL complete
    I-->>T: stop inner timer
    T->>D: COMMIT
    D-->>T: durable commit response
    T-->>O: return
    O-->>C: outer elapsed includes commit
```

This diagram illustrates **one possible interceptor order**. In real runtimes, advice/proxy ordering can differ.

How to verify:

- Inspect trace spans for both the method and transaction on the same request.
- When using AOP, check the order of your aspect vs. the transaction advisor; never assume default ordering yields what you want.
- Measure connection checkout and SQL time via datasource/JDBC instrumentation.
- On the database side, check commit/transaction latency and WAL sync/replication waits if the engine exposes them.
- Compare method elapsed time with an outer caller span covering the full operation.

**Never add extra transaction wrappers just to measure timers**: doing so can alter propagation, lock lifetimes, and checkpoint semantics.

## 11. Using HikariCP metrics to explain latency

When the metadata repository uses HikariCP with Micrometer metrics enabled, you typically get series like:

| Metric | Explanation |
| --- | --- |
| `hikaricp.connections.active` | Currently checked-out JDBC connections |
| `hikaricp.connections.idle` | Idle connections |
| `hikaricp.connections.pending` | Threads waiting for a connection |
| `hikaricp.connections.max` | Connection ceiling for **one pool instance** |
| `hikaricp.connections.acquire` | Time spent waiting to borrow a connection |
| `hikaricp.connections.usage` | Time a connection is held |
| `hikaricp.connections.creation` | Time to create a physical connection |
| `hikaricp.connections.timeout` | Count of checkout timeouts |

Suppose `JobRepository.updateExecutionContext` P95 jumps from 20 ms to 800 ms. If simultaneously:

- Pool `pending` and `acquire P95` are high while DB SQL latency is low ⇒ **pool queueing** is the strong hypothesis.
- `acquire P95` is low while `usage P95` and DB lock waits are high ⇒ **blocked transactions/SQL** is likely the cause.
- `acquire P95` and SQL are low while context serialization CPU/GC is high ⇒ **`ExecutionContext` payload** needs evaluation.
- Pool has plenty of idle connections and SQL is fast yet the caller is slow ⇒ check Java code, listeners, scheduling, or wrong measurement boundaries.

**Never treat high `active/max` as sole proof** to enlarge the pool. If the DB is already saturated on CPU/IO/locks, raising `maximumPoolSize` admits even more competing transactions and worsens latency.

Prometheus metric names may convert dots to underscores and add suffixes; build dashboards using the exact names/units emitted by your exporter rather than copying illustrative names blindly.

## 12. PostgreSQL: finding the genuinely slow metadata SQL

On PostgreSQL, `pg_stat_statements` (if installed/enabled with proper permissions) shows normalized SQL ranked by total time and call count.

```sql
SELECT
    calls,
    ROUND(total_exec_time::numeric, 2) AS total_ms,
    ROUND(mean_exec_time::numeric, 2) AS mean_ms,
    ROUND(max_exec_time::numeric, 2) AS max_ms,
    LEFT(query, 220) AS sample_query
FROM pg_stat_statements
WHERE query ILIKE '%batch_step_execution%'
   OR query ILIKE '%batch_job_execution%'
ORDER BY total_exec_time DESC
LIMIT 20;
```

**Query limitations:**

1. It returns **cumulative statistics since the last reset**, not "P95 latency over the last 5 minutes." To observe time windows, compute deltas between snapshots or use a proper exporter/metrics tool.
2. `query` is normalized SQL; `ILIKE` may miss tables using custom prefixes/schemas or quoted identifiers.
3. `mean_exec_time`/`max_exec_time` measure server statement time per the extension, **excluding Hikari checkout wait** and Java serialization.
4. One slow statement does not mean it caused every slow metadata write; commit, serialization, and other statements also contribute.
5. Access to `pg_stat_statements` may be restricted or unconfigured; never modify a production database to enable it without DBA approval.

If the extension exposes columns like `min_exec_time`, planning time, or block read stats, use them for deeper analysis—always matching your actual PostgreSQL and extension version.

## 13. PostgreSQL: lock waits and long-running transactions

Inspect `pg_stat_activity` for blocked sessions:

```sql
SELECT
    a.pid,
    a.application_name,
    a.state,
    a.wait_event_type,
    a.wait_event,
    a.query_start,
    a.xact_start,
    NOW() - a.xact_start AS transaction_age,
    pg_blocking_pids(a.pid) AS blockers,
    LEFT(a.query, 180) AS query_sample
FROM pg_stat_activity AS a
WHERE a.datname = current_database()
  AND (
       cardinality(pg_blocking_pids(a.pid)) > 0
       OR a.wait_event_type = 'Lock'
  )
ORDER BY a.query_start;
```

To find sessions holding transactions open long, including `idle in transaction`:

```sql
SELECT
    pid,
    application_name,
    state,
    xact_start,
    NOW() - xact_start AS transaction_age,
    wait_event_type,
    wait_event
FROM pg_stat_activity
WHERE datname = current_database()
  AND xact_start IS NOT NULL
ORDER BY xact_start;
```

These queries show **point-in-time snapshots**. A deadlock may already have been resolved by the database before your query runs, so keep logs with SQLSTATEs (e.g., `40P01` for deadlock, `40001` for serialization failure) and tracing to investigate past events.

**Never immediately terminate a blocker PID in production.** Doing so can roll back business or metadata transactions and force job restarts. Follow runbooks and involve DBAs when needed.

## 14. ExecutionContext serialization: latency is not only SQL

`ExecutionContext` stores state required for restarts: cursor/page markers, last processed IDs, watermarks, reader/writer state, etc. If an application puts huge objects or lists of thousands of items inside, metadata updates slow down due to:

- Serializing/deserializing large payloads.
- Allocating huge JSON/string/BLOB objects, driving CPU and GC.
- Inflating SQL bind parameters, network transfer, and WAL/redo logs.
- Triggering GC pauses and extending transaction durations.
- Making checkpoints and restarts slower.
- Risking serializer/schema-version incompatibilities across deployments.

**Never use ExecutionContext as a cache for entire item batches.** Store **small, stable references** (offsets, IDs, checkpoint file paths, watermarks), keeping large payloads in storage with proper durability and versioning.

Example:

```java
// Recommended: small, easily serializable state meaningful for restart.
executionContext.putLong("lastProcessedOrderId", 987654L);
executionContext.putString("inputSnapshotVersion", "snapshot-2026-11-26");

// Avoid: stuffing entire DTO lists or binary payloads
// into ExecutionContext and persisting them after every chunk.
```

Keep enough state for accurate restarts. **Never delete checkpoint fields solely to trim write duration** if the reader needs them to avoid skipping or duplicating data. Instead, design a leaner **checkpoint reference** and test restarting from failure points.

### How should ExecutionContext size be monitored?

Track serialized payload size or DB column byte length via sampling/periodic queries grouped by step type. Never log raw context contents or export them in metrics, as they may contain sensitive values. On existing tables, size queries must consider query overhead, serializer/column type, and access controls.

PostgreSQL example inspecting **column byte length for `SHORT_CONTEXT` in the current schema** (adjust column names/types as needed):

```sql
-- Example with text SHORT_CONTEXT in the Spring Batch JDBC schema.
SELECT
    STEP_EXECUTION_ID,
    OCTET_LENGTH(SHORT_CONTEXT) AS short_context_bytes
FROM BATCH_STEP_EXECUTION_CONTEXT
ORDER BY short_context_bytes DESC
LIMIT 20;
```

`SHORT_CONTEXT` is typically a truncated summary; **it is not the full context** when large contexts are stored in `SERIALIZED_CONTEXT`. Measure total size according to your DB schema/types and real serializer policy rather than relying solely on `SHORT_CONTEXT`.

## 15. How do checkpoint frequency and commit interval affect write latency?

With `N` items and commit interval `C`, ideal chunk count is:

\[
M_{\mathrm{chunks}}\approx\left\lceil\frac{N}{C}\right\rceil
\]

If processed in `T` seconds, average chunk rate is:

\[
R_{\mathrm{chunks}}=\frac{M_{\mathrm{chunks}}}{T}
\]

**Example:** 3,600,000 items in 30 minutes:

| Chunk size | Ideal chunks | Average chunks/s |
| ---: | ---: | ---: |
| 50 | 72,000 | 40.0 |
| 100 | 36,000 | 20.0 |
| 200 | 18,000 | 10.0 |
| 500 | 7,200 | 4.0 |

If each chunk averages `k` metadata write operations across repository methods/JDBC calls, average load is:

\[
R_{\mathrm{metadataWrites}}\approx
k\times R_{\mathrm{chunks}}
\]

However, `k` **must be measured**, not hardcoded as one chunk = one metadata update. Job start/end, partitions, listeners, and contexts add extra metadata operations.

**Trade-off:** Large chunks reduce write/checkpoint cycles but increase transaction length, items rolled back on failure, lock contention, heap usage, and items replayed after crashes. In remote chunking, they also inflate each `ChunkRequest` payload. Never pick `chunk(10_000)` just to make the repository look idle.

## 16. Estimating metadata concurrency with Little's Law

To estimate concurrent pressure, let:

- `λ`: completed metadata operations/sec in one JVM or against the shared DB (define scope consistently).
- `W_hold`: average time a connection is held per operation, in seconds.
- `L_active`: average number of concurrently active connections.

An approximation:

\[
L_{\mathrm{active}}\approx \lambda \times W_{\mathrm{hold}}
\]

Example: 160 metadata operations/s, average connection hold time 30 ms:

\[
L_{\mathrm{active}}\approx160\times0.03=4.8
\]

The model estimates roughly 4.8 concurrent connections on average. It **does not guarantee a pool size of 5 is sufficient**, because bursts, long transactions, P95/P99 tails, and per-operation usage vary. Tuning requires measuring `pending`, acquisition latency, and DB headroom.

When running multiple worker JVMs:

\[
P_{\mathrm{cluster,max}}=
\sum_{i=1}^{n}
(\text{replicas}_i\times\text{poolMax}_i)
\]

A pool of 8 across 20 workers creates a ceiling of 160 connections, excluding the manager and other apps. The database can saturate even when each worker "only" configures 8. Whenever scaling replicas, review **the cluster-wide connection budget**.

## 17. Why do parallel steps and partitioning change the metadata profile?

Do not treat all scaling models alike:

| Model | Metadata update pattern | What to measure |
| --- | --- | --- |
| Single sequential chunk step | One StepExecution, periodic checkpoints | Repository update rate, transaction hold time |
| Multi-threaded step | Multiple chunks running concurrently in one step | StepExecution update contention, thread safety |
| Parallel steps | Multiple StepExecutions running concurrently | Aggregate metadata writes/s across flows |
| Local partitioning | One manager step and many partition StepExecutions in one JVM | Partition count, pool contention, checkpoint overhead |
| Remote partitioning | Worker JVMs update StepExecutions over shared JobRepository | Combined pools, metadata DB CPU/IO/locks |
| Remote chunking | Manager reads and tracks step/chunk replies; workers process/write chunk messages | Manager metadata writes, broker/worker latency, lost replies |
| Multiple JobLaunchers | Multiple `create*` transactions, potentially same JobInstance | Create latency, `SERIALIZABLE` conflicts, duplicate triggers |

**Remote partitioning note:** Per-partition metadata reveals which partition is slow, yet many tiny partitions also create many `StepExecution`/context rows and update calls. Adding workers can speed up processing while simultaneously pushing metadata write demand past DB limits.

**Remote chunking note:** A worker processing a `ChunkRequest` does not imply a separate `StepExecution` per chunk. If a job slows down in broker replies or the manager reader, repository update timers may still look fine. Measure message latency, correlation, and queue age alongside repository metrics.

## 18. Distinguishing DB latency from JobRepository-side latency

A slow repository call should follow this diagnostic tree:

```mermaid
flowchart TD
    A["Repository write P95 increases"] --> B{"Hikari acquire P95 increased?"}
    B -->|"Yes"| C["Check pool pending / connection hold / DB capacity"]
    B -->|"No"| D{"Metadata SQL P95 / lock waits increased?"}
    D -->|"Yes"| E["Analyze query plans, blockers, transactions, WAL"]
    D -->|"No"| F{"Context size / Java CPU / GC increased?"}
    F -->|"Yes"| G["Optimize serializer and checkpoint payload"]
    F -->|"No"| H["Check advice order, commit latency, listeners, tracing"]
    C --> I["Re-test same workload and verify output"]
    E --> I
    G --> I
    H --> I
```

Common misdiagnoses:

- **High repo timer ⇒ SQL is definitely slow:** false; it may be pool waits or serialization.
- **Low repo timer ⇒ checkpoints are fast:** not necessarily; commit may lie outside the aspect.
- **Hikari active near max ⇒ enlarge the pool:** not if the DB is already saturated.
- **Old `StepExecution.LAST_UPDATED` ⇒ one UPDATE is slow:** false; the worker may simply be inside a long chunk.
- **Lowering create isolation helps all writes:** wrong scope; `isolationLevelForCreate` mainly governs metadata creation, not every update.

## 19. Setting latency SLOs and context-aware alerts

SLOs should start from **baselines and batch window requirements**, not a generic threshold copied across systems.

Illustrative internal SLO example (for illustration only):

- 99% of `JobRepository.update(StepExecution)` calls complete within **200 ms** over a 30-minute window.
- Zero Hikari checkout timeouts during critical batch windows.
- Metadata write error rate stays below a strict reliability target.
- Jobs finish within **30 minutes** with 100% output reconciliation by business key.

**Why context matters:** If a job performs only 20 metadata writes, P99 over a short window fluctuates wildly. If it performs hundreds of thousands of writes, even a rare error can impact many jobs. Pick minimum request volumes or evaluation windows wisely, combining latency with error rates and job impact.

Effective alerts usually correlate multiple signals:

| Combined signal | Action |
| --- | --- |
| Repo write P95 up + DB lock waits up | Investigate blocking transactions and metadata SQL |
| Repo write P95 up + Hikari pending up | Check connection checkout/usage and pool budget |
| Repo write P95 up + context size/GC up | Inspect serializer and state payload |
| Repo errors up + job rollbacks/failures up | Triage urgently since checkpoints/restarts may be compromised |
| Repo latency stable yet job duration up | Check reader, processor, writer, broker, or data skew |
| Tail latency up while SLAs/outputs stay healthy | Monitor trends and plan optimization; do not tweak production blindly |

Never make "average metadata write under 50 ms" the sole goal. **Committed throughput and restart correctness** remain the final criteria.

## 20. Instrumentation overhead and sampling

When every chunk writes metadata, a job can emit hundreds of thousands of measurements. Logging detailed JSON on every call can slow the job down through log I/O and serialization.

A balanced approach:

1. Use Micrometer Timers/histograms with low overhead and bounded tags for aggregation.
2. Emit detailed logs **only past a slow threshold** (e.g., > 500 ms) or on error; calibrate thresholds to your baseline.
3. Sample tracing for normal requests while retaining traces for errors/slow operations within infrastructure budgets.
4. Never log entire `ExecutionContext` payloads or SQL bind values containing PII.
5. Never put `JobExecution` IDs, `StepExecution` IDs, filenames, or high-cardinality tenant IDs into histogram labels.
6. Ensure timers never run under mutexes/locks introduced by instrumentation code itself.
7. Benchmark with and without instrumentation on identical workloads if update rates are high.

**Common trap:** Calling `Timer.builder().register(registry)` per invocation with dynamic tag values can explode the registry to millions of series and exhaust heap. With a bounded tag set, Micrometer reuses the meter by identity—still, keep cardinality strictly low.

## 21. Testing metrics: verifying the right boundary

Tests should separate three checks: *the metric appears*, *the metric reflects accurate timing*, and *enabling metrics does not break transactions*.

### 21.1. Minimal unit test for the Timer

Use `SimpleMeterRegistry` and a `JobRepository` test double invoked through **a Spring proxy with the aspect enabled** to verify:

- Timer `batch.repository.write.duration` exists after a write method call.
- Tags `operation=update` and `outcome=success` increment the count.
- When the method throws an exception, `outcome=error` is recorded **and the exception still propagates**.
- Read-only methods are not misclassified as writes under the filter.

Do not simply instantiate the aspect class directly in a unit test; test Spring proxy/AOP wiring if your goal is validating runtime repository instrumentation.

### 21.2. Integration test with PostgreSQL

Run a small step against a real metadata schema and verify:

- Timer counts increment as `StepExecution`/context update.
- Query tracing captures the matching metadata SQL.
- Hikari acquire/usage metrics record under the **exact metadata pool name**.
- Transactions commit cleanly and the job reaches `COMPLETED`.
- When artificial DB lock waits are injected in test, timers and SQL layers reflect slowness in the right place.

Never create artificial locks in production to test metrics. Tests need controlled timeouts/latches and guaranteed cleanup even on failure.

### 21.3. Failure tests

Simulate a database outage or connection pool exhaustion in an isolated environment and confirm:

1. Error timers increment; exceptions are never swallowed as success.
2. Job/step statuses reflect failures through proper Spring Batch lifecycle transitions.
3. `ExecutionContext` is never falsely recorded as checkpointed if the transaction fails.
4. Restarts/reprocessing do not duplicate business data.
5. Metrics/traces clearly indicate whether the incident started in the pool, SQL, or transaction layer.

When the metadata DB itself is temporarily unreachable, ensure metrics export **does not depend on that same metadata DB**; losing the DB and all operational telemetry simultaneously makes triage very hard.

## 22. Optimizations that genuinely reduce metadata write latency

Once root cause is identified, apply fixes at the right layer.

| Evidence | Improvement to test | Risks / verification |
| --- | --- | --- |
| High updates/s from tiny chunk size | Benchmark moderately larger commit intervals | Longer transactions, larger rollbacks, memory |
| Huge serialized `ExecutionContext` | Store compact/serializable checkpoint references | Must preserve restart correctness |
| Slow metadata pool acquisition with DB headroom | Tune pool/transaction hold times; consider dedicated pool | Cluster connection total and consistency |
| Slow metadata SQL from missing indexes/scans | Inspect schema/indexes/query plans/migrations | Never arbitrarily alter standard schema |
| Slow metadata SQL from lock waits | Find blockers, eliminate competing updates/long transactions | Avoid reckless transaction kills |
| Saturated DB CPU/WAL/fsync | Scale DB/I/O carefully, reduce write rate, or stagger schedules | Do not assume bigger pools raise throughput |
| Too many tiny partitions | Consolidate partitions and cap active workers | Data skew, tail latency |
| Heavy `JobExplorer` dashboard polling | Throttle polling / add sensible caching | Status staleness vs. observability SLA |
| Optimistic locking on shared `StepExecution` | Fix concurrency/state ownership; never bypass `VERSION` | Test multi-threading and restarts |
| Repo timer low while job is slow | Profile reader/processor/writer/broker | Do not optimize the repository when it isn't the bottleneck |

**Never optimize by casually dropping `StepExecution`/`ExecutionContext` updates.** That state is the basis for restarts. If a job loses restartability or valid reader checkpoints, shaving a few milliseconds never justifies missing or duplicate data.

## 23. Case study: multi-partition job where checkpoints become the bottleneck

An ingestion job processes **8,000,000 records** with a **40-minute SLA**. Initially it runs 8 active partitions with chunk size 200. When scaled to 32 active partitions to shorten runtime, the team observes:

| Metric (illustrative) | 8 partitions | 32 partitions |
| --- | ---: | ---: |
| Chunk size | 200 | 200 |
| Committed business throughput | 4,800 items/s | 3,900 items/s |
| Repo `updateExecutionContext` P95 | 18 ms | 430 ms |
| Repo `update(StepExecution)` P95 | 15 ms | 280 ms |
| Hikari metadata `acquire P95` | 3 ms | 7 ms |
| PostgreSQL lock waits / metadata writes | Low | High |
| Metadata DB CPU | 42% | 88% |
| Job duration | 28 minutes | 36 minutes |

Numbers are purely illustrative of investigative methodology, not a published Spring Batch benchmark.

### Question 1: Is the bottleneck more likely in the pool or in SQL?

Acquisition P95 only rose from 3 to 7 ms, whereas repository write P95 jumped by hundreds of milliseconds alongside high DB lock waits and CPU. Pool queueing is **not the strongest hypothesis**; inspect metadata SQL, blockers, context size, and transaction timing.

### Question 2: Will increasing the metadata pool from 16 to 64 solve it?

No supporting evidence. The database already shows high CPU and lock waits; enlarging the pool could admit more concurrent transactions and worsen contention. Try lowering active partitions / metadata write rate first, then benchmark.

### Question 3: How many chunks does chunk size 200 create?

\[
M_{\mathrm{chunks}}=
\frac{8{,}000{,}000}{200}=40{,}000
\]

Switching to chunk size 400 reduces ideal chunks to 20,000. That can halve checkpoint cycles, **but** writer transactions grow larger; test deadlocks, memory, rollbacks, and correctness.

### Question 4: When reducing from 32 to 12 partitions achieves 5,200 items/s, does it meet the SLA?

Minimum throughput:

\[
R_{\mathrm{needed}}=
\frac{8{,}000{,}000}{40\times60}
\approx3{,}333\text{ items/s}
\]

Ideal payload processing time at 5,200 items/s:

\[
T_{\mathrm{payload}}\approx
\frac{8{,}000{,}000}{5{,}200}
\approx1{,}538\text{ s}\approx25.6\text{ minutes}
\]

That leaves roughly 14.4 minutes of margin for startup, stragglers, retries, and overhead before the 40-minute deadline. Still, verify **end-to-end job duration**, not just average processing speed.

### Question 5: What if a repository update times out after the business DB already committed?

When both DBs/transaction managers are separate, checkpoints may lag behind committed business results. Restarts may reprocess some items. Writers must be idempotent by business operation ID or backed by reconciliation; never manually alter `StepExecution` status just to force job completion.

### Question 6: Which metrics confirm the fix truly succeeded?

Simultaneous improvement in `repository write P95/P99`, fewer DB lock waits/checkout failures, higher **committed business items/s**, complete non-duplicate outputs, and jobs finishing within SLA in representative load tests.

## 24. Runbook when metadata write latency spikes abnormally

1. **Verify the metric:** Does the timer include commit? Are you looking at the right metadata DataSource/pool and exact operation?
2. **Scope the impact:** Which `Job`/`StepExecution`, since when, did partition/worker counts change, and how much SLA remains?
3. **Classify symptoms:** Did P95/P99 spike with zero errors, or are timeouts, deadlocks, serialization failures, or optimistic conflicts occurring?
4. **Inspect the pool:** `active/idle/pending/max`, acquire/usage P95, checkout timeouts; calculate cluster-wide connections.
5. **Inspect SQL/DB:** Windowed `pg_stat_statements`, `pg_stat_activity` blockers, DB CPU/IO/WAL, and long transactions.
6. **Inspect `ExecutionContext`:** Serialized size, CPU/GC, listeners, and whether item lists accidentally crept into state.
7. **Separate metadata vs. business:** If the business writer is slow, do not tweak the repo pool blindly; if metadata is slow, pinpoint the SQL method.
8. **Stabilize load:** Reduce active partitions or polling where suitable; never raise pool size and `retryLimit` simultaneously without evidence.
9. **Change one variable intentionally:** Chunk size, pool size, partition concurrency, context size, or DB indexes/capacity, then re-benchmark.
10. **Verify recovery:** Inspect `JobRepository` status/context, committed business operations, old workers/in-flight messages; restart via proper lifecycle.
11. **Reconcile outputs:** Unique business keys, missing/duplicate items, and job duration.
12. **Update baselines, SLOs, and runbooks:** Alert on actionable signals with tested thresholds.

Never alter `BATCH_STEP_EXECUTION.STATUS` or `VERSION` via SQL to "fix slow metadata"; doing so breaks state management and optimistic locking.

## 25. Common monitoring mistakes

1. **Using `LAST_UPDATED` as single-UPDATE latency.** It is a metadata timestamp, not a stopwatch.
2. **Looking only at total job elapsed time.** Cannot tell whether time went to processors/writers or the repository.
3. **Looking only at a repository method timer.** Can miss transaction commit time due to AOP ordering.
4. **Looking only at SQL duration.** Can miss pool waits, context serialization, and Java scheduling.
5. **Looking only at Hikari active count.** Cannot distinguish long-held connections from DB saturation.
6. **Raising `maximumPoolSize` while the DB is locked.** Adds contention and worsens latency.
7. **Trusting a 10 ms average and ignoring P99/P99.9.** Tail chunks/updates can still stall badly.
8. **Averaging per-pod P95 values.** Does not produce the true cluster-wide percentile.
9. **Attaching `StepExecution` ID to every metric series.** Explodes monitoring cardinality and memory.
10. **Logging entire `ExecutionContext` payloads.** Wastes I/O and risks leaking PII.
11. **Assuming a fixed 1-to-1 ratio of chunks to metadata SQL statements.** Depends on implementation and transaction manager.
12. **Raising `gridSize` to boost throughput when the repository is already saturated.** Only piles on more load.
13. **Lowering `isolationLevelForCreate` to fix slow context updates.** Targets the wrong transaction path.
14. **Making chunk size huge solely to cut metadata writes.** Worsens writer rollbacks and deadlocks.
15. **Skipping checkpoint updates to meet SLAs.** Sacrifices restartability and data correctness.
16. **Downgrading repository errors to warnings.** Jobs can write data while metadata goes inconsistent.
17. **Benchmarking only the happy path.** Fails to test metadata outages, rollbacks/replays, and straggler partitions.
18. **Confusing remote chunking with remote partitioning.** StepExecution counts and metadata update locations differ.
19. **Reading cumulative PostgreSQL stats as a 5-minute chart without computing deltas.** Draws wrong conclusions about when bottlenecks occurred.
20. **Optimizing pretty metrics without measuring committed throughput or output correctness.** Proves nothing about real system health.

## 26. Checklist for deploying metadata write latency monitoring

- [ ] Identified exact `JobRepository` bean, DataSource, transaction manager, DB engine, and metadata schema.
- [ ] Separated timers for repository methods, JDBC SQL, connection acquisition, and transaction commits.
- [ ] Verified advice/wiring order to know whether custom timers include commits.
- [ ] Configured calls/s, error rate, and P50/P95/P99 metrics per operation with bounded tags.
- [ ] Enabled traces/logs with `JobExecution`/`StepExecution` for slow calls without turning IDs into metric labels.
- [ ] Enabled Hikari `acquire/usage/pending/active/max/timeout` metrics on the exact metadata pool.
- [ ] Collected DB stats/logs for SQL latency, lock waits, CPU/I/O, and transaction age.
- [ ] Added monitoring for serialized `ExecutionContext` size without logging raw state.
- [ ] Tracked actual chunk count, chunk size, commit interval, active partitions/steps, and checkpoint rate.
- [ ] Budgeted cluster-wide connections before increasing replicas or worker concurrency.
- [ ] Avoided treating `LAST_UPDATED` as write latency or a reliable heartbeat.
- [ ] Calibrated latency SLOs against baselines, error volume, batch windows, and data accuracy.
- [ ] Benchmarked instrumentation overhead and avoided high-cardinality metrics/traces.
- [ ] Tested custom metrics with real Spring proxies/AOP and a production-like database.
- [ ] Tested connection/SQL/commit failures and confirmed instrumentation never swallows exceptions.
- [ ] Where metadata and business transactions are separate, verified idempotent writers and post-checkpoint-failure replay tests.
- [ ] Benchmarked with multi-threaded steps/partitioning/remote topologies matching production.
- [ ] Prepared a runbook for metadata DB bottlenecks and jobs/workers left in `STARTED`.
- [ ] Prohibited direct edits to `BATCH_*` or dropping contexts to chase unverified speedups.

## 27. References

- [Spring Batch Reference — Configuring a JobRepository](https://docs.spring.io/spring-batch/reference/job/configuring-repository.html): repository and transaction configuration.
- [Spring Batch Reference — Meta-Data Schema](https://docs.spring.io/spring-batch/reference/schema-appendix.html): `BATCH_*` tables and `ExecutionContext`.
- [Spring Batch Reference — Monitoring and Metrics](https://docs.spring.io/spring-batch/reference/monitoring-and-metrics.html): metrics and observability in Spring Batch.
- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): impact of multi-threaded steps, partitioning, and remote chunking.
- [Spring Batch Reference — Transactions and Retry](https://docs.spring.io/spring-batch/reference/transaction-appendix.html): transactions, rollbacks, retries, and checkpoints.
- [Spring Batch 5.2 API — JobRepository](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/repository/JobRepository.html): create/update/context methods.
- [Spring Batch 5.2 API — StepExecution](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/StepExecution.html): statuses, counters, and metadata.
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): `Timer`, distributions, histograms, and latency measurement.
- [Micrometer — Naming Meters](https://docs.micrometer.io/micrometer/reference/concepts/naming.html): bounded metrics and tags.
- [HikariCP — Configuration](https://github.com/brettwooldridge/HikariCP#configuration-knobs-baby): pool metrics, connection timeout/lifetime, and sizing.
- [PostgreSQL — Monitoring Database Activity](https://www.postgresql.org/docs/current/monitoring-stats.html): `pg_stat_activity`, locks, and DB counters.
- [pg_stat_statements](https://www.postgresql.org/docs/current/pgstatstatements.html): normalized statement timing.
- [PostgreSQL — Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html): lock waits, deadlocks, and transactions.
- [Spring Framework — Transaction Propagation](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/tx-propagation.html): commit scope and advice ordering.

> **Remember:** **Monitoring metadata write latency means measuring the full persistence journey of `JobRepository` status and checkpoints, not merely watching `LAST_UPDATED` or total job elapsed time.** Separate connection checkout, SQL/lock waits, context serialization, and commit; track percentiles and errors per operation; correlate against chunk/partition counts, DB load, and **committed** throughput. Optimize the true bottleneck while always preserving transactions, idempotency, and restartability—a faster job with corrupted metadata or lost items has not scaled successfully.
