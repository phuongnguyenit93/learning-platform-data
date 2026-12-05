# Testing Throughput When the Database Is Slow in Spring Batch

> **Chapter:** Performance testing
>
> **Module:** SPRING_BATCH_SCALING_OPERATIONS — Scaling Spring Batch for large-data workloads through multi-threaded steps, parallel steps, partitioning, and suitable distributed processing models; measuring bottlenecks, guaranteeing thread safety, handling retries/restarts, and choosing architectures based on real resources.

A Spring Batch job might process 100,000 records/second on a healthy database, yet drop to 8,000 records/second when the DB shares resources with OLTP traffic, encounters lock contention, or spends time waiting on connections. In that situation, scaling from 8 to 32 workers **can cut throughput even further**, even while worker CPU sits idle. Looking only at `writeCount` or total job duration easily misleads operations teams into thinking more threads are needed.

**Testing throughput when the database is slow** is a controlled experiment that both measures **actual processing capacity** and proves **data correctness after timeouts, rollbacks, retries, and restarts**. Rather than sticking a `Thread.sleep(...)` into a processor and calling it "slow DB," this lesson shows how to separate **query/transaction latency**, **connection-pool waits**, **lock contention**, **I/O pressure**, and **network latency**—because each cause requires a different optimization.

## Learning Objectives

After completing this lesson, you will be able to:

1. Define throughput by **unique completed business items/second** and distinguish it from `readCount`, `writeCount`, attempts, commits, and request rates.
2. Build a reproducible baseline: identical input snapshot, workload distribution, DB schema/indexes, chunk size, worker concurrency, pool, and warm-up.
3. Simulate a **slow DB** via distinct mechanisms: controlled SQL delays, query/lock contention, network proxies, and connection pool saturation.
4. Design a matrix spanning baseline → worker ramp → DB slowdown → soak → failure/recovery → restart without changing multiple variables at once.
5. Measure throughput, P50/P95/P99, lock/pool waits, transaction counts, rollbacks/retries, queue lag, resource saturation, and backlog.
6. Reason about how **chunk size, worker count, DB connections, and transaction duration** interact, and when raising concurrency backfires.
7. Use Java/Spring Batch 5.x, PostgreSQL, Micrometer, and PromQL to instrument verifiable results.
8. Establish test stop thresholds, pass/fail SLOs, reporting templates, and a runbook when benchmarks uncover bottlenecks.

## 1. A Performance Measurement Problem with Clear Criteria

Suppose an enterprise needs to ingest **12 million transactions** overnight via Spring Batch and PostgreSQL:

- Input is an immutable snapshot containing **12,000,000 unique business operation IDs**.
- Each item must be validated, transformed, and written at most once at the business level.
- Initial chunk size: **200**.
- Test 1, 2, 4, 8, and 16 worker threads/partitions, then pick an appropriate level.
- Simulated OLTP traffic runs alongside; at times DB lock waits spike.
- Deadline: finish ingestion, reconciliation, and publication before **06:00**.

A useful benchmark question is not "are more workers always faster?" but rather:

> With fixed input and resources, as DB latency rises from normal to a defined degraded level, which worker count delivers the **best valid business throughput** while keeping P95 latency, lock waits, DB pool wait, retry rate, and output data within acceptable thresholds?

### Experimental Output Metrics

| Metric | Purpose | Interpretation |
| --- | --- | --- |
| **Unique committed items/s** | Business throughput | Count only operation IDs that genuinely reached valid outcomes |
| **Wall-clock duration** | Total job completion time | From defined start mark to terminal state + specified gate |
| **Chunk/transaction duration P95/P99** | Processing/DB tail latency | Must state exact start/end measurement boundaries |
| **DB connection acquisition wait** | Whether the pool is saturated | Time waiting to borrow a JDBC connection |
| **DB query/lock wait** | Whether SQL is blocked | Separate SQL execution from lock waits |
| **Rollbacks/retries/skips** | Load amplification | "Successful" throughput can drop even as attempts rise |
| **Worker active/queue age** | Real concurrency and backlog | Configured workers vs. workers actively executing |
| **Input–output reconciliation** | Correctness | Detects missing, duplicate, and unresolved side effects |

**A benchmark passes only when both performance and correctness pass.** A job that writes 11,999,000 rows instead of 12 million and finishes faster is not a better result.

## 2. Distinguishing Five Kinds of "Slow Database"

"100 ms DB latency" is not enough information to reproduce a bottleneck. Identify **where that 100 ms arises**.

| Slowdown Type | Common Mechanism | Observable Signal | Intervention Path |
| --- | --- | --- | --- |
| **SQL execution latency** | Poor query plan, missing/wrong index, disk I/O | High SQL duration; DB CPU/IO elevated | Indexes, query plan, batch statements |
| **Transaction/commit latency** | WAL flush, synchronous replication, long transactions | High commit tail latency / IO wait | Tune chunk/transaction size and storage based on evidence |
| **Lock contention** | Workers updating hot rows/indexes/key ranges | Rising lock waits, deadlocks, rollbacks | Change partition key, reduce contention |
| **Connection-pool wait** | More threads need connections than pool size | High Hikari pending/wait time | Cap concurrency, size pool, shorten transactions |
| **Network/service latency** | RTT, proxy, packet delay, distant endpoint | Higher JDBC round-trips while DB CPU isn't saturated | Co-locate near DB, cut round-trips, batching |

Additionally, **excessive metadata writes to `JobRepository`** can slow a job down even when the business database is not overloaded. Measure the **business datasource** and **Batch metadata datasource** separately whenever they are distinct sources.

### Do Not Use One Delay Injection to Represent Everything

~~~text
Thread.sleep(100) before writer:
  delays the worker before hitting the DB; may not hold a DB connection.

SELECT pg_sleep(0.1) inside the chunk transaction:
  holds a JDBC connection and stretches the transaction, yet does not
  inherently create lock contention or slow storage I/O.

Network proxy delay:
  raises request/response time without raising SQL CPU.

Hot row updates:
  induces workload-specific lock serialization and deadlock risk.
~~~

Experiments must **state exactly which injection was used**; otherwise, conclusions like "when DB is slow, use X workers" cannot be extrapolated.

## 3. Reference Architecture and Where to Place Measurements

~~~mermaid
flowchart LR
    S[("Sealed input snapshot")] --> M["Batch manager/reader"]
    M --> C["Chunk / partition work"]
    C --> W1["Worker 1"]
    C --> W2["Worker 2"]
    C --> W3["Worker N"]
    W1 --> POOL["JDBC/Hikari pool"]
    W2 --> POOL
    W3 --> POOL
    POOL --> DB[("PostgreSQL business DB")]
    W1 --> JR[("JobRepository")]
    W2 --> JR
    W3 --> JR
    DB --> RECON["Business reconciliation"]
    JR --> OBS["Batch metadata + telemetry"]
    POOL --> OBS
    DB --> OBS
~~~

The diagram shows a logical model. In remote chunking, the manager reads/splits items and workers process/write; in remote partitioning, each worker runs its own reader, processor, and writer for an assigned input range. These two models have **different concurrency and checkpointing semantics**, so always record **which model was measured**.

### Time Segments Within a Chunk

~~~text
T_chunk =
    T_wait_for_task
  + T_reader/processor
  + T_wait_for_connection
  + T_sql_execute
  + T_lock_wait
  + T_commit
  + T_retry/rollback overhead (if any)
  + T_middleware (if remote)
~~~

This is a **conceptual breakdown**, not strictly disjoint intervals: lock wait may sit inside SQL execution time, and connection wait may sit inside writer duration. **Never directly sum overlapping metrics** to compute chunk duration.

In particular, a timer wrapping `ItemWriter.write(...)` **does not inherently include JDBC transaction commit**: commit happens after `write` returns. To measure commit latency, instrument the transaction boundary or use datasource/proxy/DB telemetry with the right semantics.

## 4. Data Invariants to Lock Before Running Tests

If input, schema, or data volume shifts, two benchmark runs cannot be compared.

### 4.1. Input Manifest

~~~yaml
datasetId: perf-orders-v1
expectedItemCount: 12000000
schemaVersion: order-v2
source:
  type: immutable-files
  manifestId: orders-perf-2026-11-25-v1
  checksumAlgorithm: SHA-256
  # Every file, version, and checksum must exist in a real manifest.
distribution:
  tenants: 1000
  hotTenantPercent: 5
  operationTypes:
    debit: 50
    credit: 50
~~~

These numbers are illustrative fixtures. Metadata such as `datasetId`, source version, hash, timestamp, and generator seed must go into the report. Never run inconsistent LIST/SELECT queries that pull different input sets across runs.

### 4.2. Data Distribution Matters More Than Row Count

With the same 12 million records:

- Dataset A writes to 12 million distinct keys.
- Dataset B updates 100 hot account rows for 70% of records.
- Dataset C has 10 KB payloads and multiple secondary indexes.

These three datasets produce **completely different lock contention, I/O, and WAL**. To mimic production, preserve:

1. Payload size distribution.
2. Insert/update/upsert ratios.
3. Hot-key share and multi-tenant skew.
4. Valid duplicate/replay frequency.
5. Realistic indexes, constraints, triggers, and foreign keys.
6. Production-equivalent batch writer/SQL.
7. Business-rule filter/skip rates.

Relying solely on `SELECT pg_sleep(...)` while ignoring key distribution leaves out a crucial part of the problem.

### 4.3. Output and Idempotency

Example PostgreSQL test table:

~~~sql
CREATE TABLE perf_import_result (
    dataset_id     VARCHAR(120) NOT NULL,
    operation_id   VARCHAR(160) NOT NULL,
    tenant_id      VARCHAR(80) NOT NULL,
    amount_minor   BIGINT NOT NULL,
    payload_hash   VARCHAR(128) NOT NULL,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (dataset_id, operation_id)
);

CREATE INDEX idx_perf_result_tenant
ON perf_import_result (dataset_id, tenant_id);
~~~

The `PRIMARY KEY` catches duplicate business operations. If the writer uses upsert/idempotent no-ops, verify **same key + same payload** and raise a conflict if the payload differs; never use `ON CONFLICT DO NOTHING` to silently mask altered data.

### 4.4. Post-Run Reconciliation

~~~text
expected unique operation IDs
  = successfully applied unique IDs
  + explicitly rejected IDs (if policy permits)

Must not exist:
  missing mandatory inputs
  duplicate business effects
  unaccounted UNKNOWN outcomes
  silently ignored conflicts
~~~

If the output sits in a **different database** from `JobRepository`, checkpointing and business commits may not be atomic. Restart/retry may replay items, so tests must keep identities stable and writers idempotent.

## 5. Building a Fair Baseline

A baseline should start with **one worker** and zero injected DB slowdown before increasing parallelism.

| Component | Parameters to Lock and Record |
| --- | --- |
| Java/Spring | JDK, Spring Boot, Spring Batch, and driver versions |
| Hardware | CPU cores, RAM, disk/network, VM/pod resource limits |
| PostgreSQL | Version, instance size, storage, replication/durability config |
| Connection pool | `maxPoolSize`, `minIdle`, `connectionTimeout`, `maxLifetime` |
| Job | `jobName`, Step names, chunk size, retry/skip policies |
| Scaling | Single step / local multi-thread / partitioned / remote workers |
| Workload | Dataset ID, row count, payload, hot keys, seed |
| DB schema | Indexes, FKs, triggers, statistics, partition layout |
| Isolation | Transaction manager, isolation level, read-only flag, `autoCommit` |
| Background load | OLTP/maintenance/backup traffic or simulated equivalent |
| JVM | Heap, GC, warm-up, worker thread pool, CPU throttling |
| Metric collection | Sampling interval, dashboard, DB monitoring overhead |

**Never** run the baseline on a cold DB and a subsequent 8-worker run on a warmed cache and conclude 8 workers are faster. At minimum, warm up consistently, repeat runs, or randomize concurrency order to expose cache/ordering effects.

### Where Should the Baseline Measure?

~~~text
T0: input snapshot sealed, before job start
T1: JobExecution actually STARTED
T2: worker chunks begin committing
T3: step/job terminal per Batch lifecycle
T4: output reconciliation completed
T5: publish gate completed (if SLA includes publication)
~~~

Common metrics:

- **Processing time:** `T3 - T1`, noting whether step/setup is included.
- **End-to-end time:** `T4 - T0` or `T5 - T0` per contract.
- **Steady-state throughput:** unique completed operations during steady intervals.
- **Whole-run throughput:** unique completed operations / total run duration; sensitive to warm-up and tail skew.

Never cherry-pick a brief high-speed window and call it whole-job throughput.

## 6. Experiment Matrix: Change One Variable per Run

Start with a matrix compact enough to interpret causally:

| Scenario | DB Delay Model | Worker Concurrency | Chunk Size | Goal |
| --- | --- | ---: | ---: | --- |
| B0 | No injection | 1 | 200 | Sequential baseline |
| B1 | No injection | 4 | 200 | Initial scaling efficiency |
| B2 | No injection | 8 | 200 | Find saturation threshold |
| B3 | No injection | 16 | 200 | Check if adding workers backfires |
| L1 | `pg_sleep` 20ms/chunk | 4 | 200 | Longer transactions |
| L2 | `pg_sleep` 20ms/chunk | 8 | 200 | DB pool/connection occupancy |
| L3 | `pg_sleep` 100ms/chunk | 8 | 200 | Slow DB transactions |
| L4 | `pg_sleep` 100ms/chunk | 16 | 200 | Pool contention |
| C1 | Lock contention workload | 8 | 200 | Hot-key conflicts |
| P1 | Reduced `maxPoolSize` | 8 | 200 | Connection waits |
| N1 | JDBC network latency | 8 | 200 | Round-trip overhead |
| R1 | L3 + worker crash | 8 | 200 | Retry/restart correctness |

**20ms/100ms are hypothetical learning values**, not universal latencies or SLOs for every DB. For workloads targeting millions of records/second, 20ms/chunk is huge; for HTTP-heavy processing, that delta might not even be the bottleneck.

### When to Expand the Matrix

Once concurrency plateaus are mapped, test chunk sizes 50/200/500 and matching DB pool sizes. Never run a full Cartesian product blindly; prioritize **runs that answer causal questions**.

### Repetitions and Statistics

1. Warm up consistently, excluding warm-up numbers from steady-state comparisons.
2. Run at least several repetitions per scenario when environment allows.
3. Report median, spread, P95/P99, and confidence/uncertainty via a documented method.
4. Randomize scenario order or periodically re-run B0 to detect drift.
5. If a scenario leaves DB state/indexes/cache altered, **reset via standard procedure** before the next comparison.

A single row reading `threads=8, duration=5m` does not prove "8 is optimal" without knowing variance and verifying full data completeness.

## 7. Ramp, Plateau, Soak, and Recovery Load Patterns

### Ramp Test

Step concurrency 1 → 2 → 4 → 8 → 16 while keeping input, schema, and DB resources constant. Hold each step long enough to clear warm-up and observe P95/P99, connection waits, and rollbacks.

### Plateau Test

Hold concurrency at the best throughput level and incrementally raise DB delay. Find the point where completion throughput **stops climbing** and tail latency spikes.

### Soak Test

Sustain the workload over an extended period to uncover:

- Connection leaks, thread leaks, and heap growth.
- Disk/WAL growth and checkpoint pressure.
- Growing queues or backlogs.
- Pool timeouts, transaction timeouts, and GC pauses.
- Sparse yet continuous retries slowly eroding throughput.

### Recovery / Fault Test

While the database is slowed in a controlled manner, inject an intentional fault: stop a worker, delay broker replies, or drop network connectivity. Verify:

- `Job/StepExecution` statuses transition properly.
- Work replays safely under the same business operation ID.
- Zero duplicate outputs or side effects occur.
- Throughput recovers without getting stuck in `STARTED`/`UNKNOWN` lacking a runbook.
- Retry attempts do not loop infinitely while the DB remains degraded.

~~~mermaid
flowchart TD
    D["Fixed dataset and environment"] --> B["Baseline (1 worker)"]
    B --> R["Ramp concurrency"]
    R --> P["Observe plateau and DB waits"]
    P --> L["Inject controlled DB slowdown"]
    L --> S["Soak at chosen point"]
    S --> F["Fault and restart"]
    F --> V["Reconcile input, output and metadata"]
    V --> A["Compare results and write report"]
~~~

## 8. Right Throughput Units: items/s vs. attempts/s

If a writer retries 5 times due to deadlocks, `ItemWriter.write(...)` gets invoked repeatedly for the same chunk. Counting callbacks makes throughput **look like it increased** right when the system is failing.

~~~text
attempted items = 10,000
unique business commits = 8,000
duplicate attempts = 1,500
failed items = 500

Attempt rate ≠ successful business throughput.
~~~

### Two Metrics to Export

~~~text
throughput_unique =
  unique valid business items committed in window / elapsed_seconds

throughput_attempts =
  item/chunk attempts processed in window / elapsed_seconds
~~~

Business targets must tie to **unique operations** with confirmed outcomes. If an idempotent job uses `ON CONFLICT DO NOTHING`, `writeCount` can climb without inserting new rows; use a business ledger or audit query to measure real effect.

### Acceptance Thresholds

A scenario **PASSES** only if:

- All unique operations from the manifest are accounted for.
- Zero duplicate side effects occur.
- Zero unresolved `UNKNOWN` outcomes remain before publication.
- Throughput meets the target.
- P95/P99 and rollback/retry rates stay within limits.
- Sufficient resource headroom remains for co-located workloads.

If a job finishes `COMPLETED` after skipping 5% of records due to a misconfigured connection-error skip policy, the benchmark **FAILS**, not "ran faster."

## 9. Chunk Size When the Database Is Slow

In a chunk-oriented step, each transaction typically processes a batch of items before committing. Chunk size affects:

- Transaction/commit count.
- JDBC batch size and round-trip count.
- Connection and lock hold duration.
- Work replayed on rollback.
- In-flight chunk memory footprint.
- Work distribution across workers.

### Theoretical Example

With 1,000,000 items:

~~~text
chunk=50   -> roughly 20,000 chunk transactions
chunk=200  -> roughly  5,000 chunk transactions
chunk=500  -> roughly  2,000 chunk transactions
~~~

These are theoretical chunk counts **when every item flows normally under simple division**, excluding retries, skips, and step boundaries. When per-transaction fixed cost is high, larger chunks can improve throughput. Yet when DB lock contention and rollbacks are high, overly large chunks inflate tail latency and replay cost.

### Never Optimize Chunk Size One-Dimensionally

| Chunk Too Small | Chunk Too Large |
| --- | --- |
| Many commits and metadata writes | Transactions and locks held longer |
| More network round-trips | Rollbacks replay many items |
| Higher executor/broker overhead | Higher straggler and tail latency |
| Throughput bottlenecked by transaction overhead | Worse memory pressure, timeouts, and deadlocks |

**There is no universal optimal chunk size** across multi-threaded steps, remote chunking, and remote partitioning. Optimize via benchmarks once you know why the DB is slow.

## 10. Connection Pools and Queueing Laws

A worker normally needs a JDBC connection during its write transaction, yet **total consumed connections** depend on readers, writers, `JobRepository`, transaction managers, and any JDBC calls outside the chunk.

### 10.1. Never Assume Workers Equal Connections

~~~text
local partition executor:  16 threads
business DB pool:           8 connections
JobRepository DB pool:      4 connections (same or separate DB)

This does NOT mean 16 SQL transactions can execute concurrently
across 8 business connections.
~~~

If all 16 worker threads hit JDBC together, some **wait on the pool**. If the pool times out before yielding a connection, workers fail or retry. Adding more workers can inflate total transaction time and retry cost even when individual SQL executions remain fast.

### 10.2. Estimating an Ideal Ceiling

Suppose:

- C = 8 connections dedicated **exclusively** to writes.
- W = 0.100 seconds each chunk holds a connection, including SQL and commit.
- N = 200 items/chunk.

In steady state, **ignoring all contention, I/O, CPU, and other overhead**:

~~~text
maxChunksPerSecond ≈ C / W
                   ≈ 8 / 0.100 = 80 chunks/s

maxItemsPerSecond  ≈ N × C / W
                   ≈ 200 × 80 = 16,000 items/s
~~~

This is strictly a **connection-occupancy upper bound**, not a throughput promise. If WAL/disk or lock contention caps the DB at 6,000 items/s, enlarging the pool to 32 will not magically deliver 64,000 items/s.

### 10.3. Little's Law

In a steady system:

~~~text
L ≈ λ × W

L = average requests/transactions in the system
λ = average throughput (units/second)
W = time a unit spends in the system (seconds)
~~~

This law helps verify relationships among **concurrency, latency, and throughput**, provided you measure **the exact same boundary and work unit**. Never plug broker queue depth into `L` while measuring only JDBC connection hold time for `W`; those are two different boundaries.

### 10.4. What Happens as the DB Slows Further?

~~~text
DB transaction occupancy rises
  → pool connections stay busy longer
  → acquisition wait climbs
  → more executor threads block
  → manager/partition backlog grows
  → retries/timeouts can amplify load
~~~

If a full queue triggers rejections, that is **a benchmark finding to record**, not a reason to make the queue infinite. Oversized queues only mask latency and delay backpressure.

## 11. Java Example: Real Writer Using JDBC Batching

Example using Spring Batch 5.x, Spring JDBC, Java 17, and PostgreSQL. Each source row carries stable `datasetId`, `operationId`, `tenantId`, `amountMinor`, and `payloadHash`.

~~~java
public record PerfRow(
        String datasetId,
        String operationId,
        String tenantId,
        long amountMinor,
        String payloadHash) {}
~~~

### 11.1. Identity-Guarded Writer

~~~java
import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.batch.item.database.builder.JdbcBatchItemWriterBuilder;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;

import javax.sql.DataSource;

public final class PerfWriterFactory {

    public static JdbcBatchItemWriter<PerfRow> create(DataSource source) {
        return new JdbcBatchItemWriterBuilder<PerfRow>()
                .dataSource(source)
                .sql("""
                    INSERT INTO perf_import_result (
                        dataset_id, operation_id, tenant_id,
                        amount_minor, payload_hash
                    ) VALUES (
                        :datasetId, :operationId, :tenantId,
                        :amountMinor, :payloadHash
                    )
                    ON CONFLICT (dataset_id, operation_id)
                    DO UPDATE
                    SET payload_hash = perf_import_result.payload_hash
                    WHERE
                        perf_import_result.payload_hash =
                            EXCLUDED.payload_hash
                        AND perf_import_result.tenant_id =
                            EXCLUDED.tenant_id
                        AND perf_import_result.amount_minor =
                            EXCLUDED.amount_minor
                    """)
                .itemSqlParameterSourceProvider(row ->
                        new MapSqlParameterSource()
                                .addValue("datasetId", row.datasetId())
                                .addValue("operationId", row.operationId())
                                .addValue("tenantId", row.tenantId())
                                .addValue("amountMinor", row.amountMinor())
                                .addValue("payloadHash", row.payloadHash()))
                .assertUpdates(true)
                .build();
    }
}
~~~

In this PostgreSQL example:

- New operations are **INSERT**ed.
- Replays with the same key and identical fields execute a **value-preserving no-op UPDATE** with a valid affected-row count, safely accepted as duplicates under the identity contract.
- Same key with differing `payloadHash`, `tenantId`, or `amountMinor` fails the `DO UPDATE` `WHERE` clause, returning affected rows = 0; `assertUpdates(true)` causes the writer to throw an error instead of silently ignoring conflicts.

**Caveat:** Row-count semantics depend on driver and batching behavior and must be integration-tested against real PostgreSQL JDBC. No-op updates still incur overhead, WAL, and locks under various DB conditions, so this is not necessarily peak-throughput production SQL. It demonstrates **replay correctness**; high-volume systems may opt for transactional unique inserts plus dedicated conflict-checking paths to avoid unnecessary updates.

`PerfRow` and `PerfWriterFactory` belong in separate Java files; this snippet shows only the core logic and omits full imports, beans, reader, transaction manager, `JobRepository`, and dependencies.

### 11.2. Never Benchmark a Different Algorithm Than Production

If production uses `JdbcBatchItemWriter`, do not benchmark per-item `jdbc.update(...)` calls and blame production's DB speed. Conversely, do not benchmark a COPY/LOAD fast-path if production writers still hit hot-row updates and complex triggers.

To evaluate an architectural change (batched inserts, multi-row `INSERT`, bulk loader), run it as **a separate scenario** explicitly marked as different from the baseline.

## 12. Injecting Latency Inside a DB Transaction with PostgreSQL

To intentionally lengthen transactions without touching production, execute `SELECT pg_sleep(...)` before the writer inside **the same chunk transaction**.

~~~java
import org.springframework.batch.item.Chunk;
import org.springframework.batch.item.ItemWriter;
import org.springframework.jdbc.core.JdbcTemplate;

public final class LatencyInjectingWriter<T>
        implements ItemWriter<T> {

    private final JdbcTemplate jdbc;
    private final ItemWriter<T> delegate;
    private final boolean enabled;

    public LatencyInjectingWriter(
            JdbcTemplate jdbc, ItemWriter<T> delegate, boolean enabled) {
        this.jdbc = jdbc;
        this.delegate = delegate;
        this.enabled = enabled;
    }

    @Override
    public void write(Chunk<? extends T> chunk) throws Exception {
        if (enabled) {
            // PostgreSQL: add roughly 50 ms per writer invocation.
            // Use ONLY in an isolated benchmark DB.
            jdbc.execute("SELECT pg_sleep(0.050)");
        }
        delegate.write(chunk);
    }
}
~~~

Experimental conditions:

1. `JdbcTemplate` and the delegate writer share **the same business datasource**.
2. Chunk transactions are managed by the transaction manager bound to that datasource (e.g., `DataSourceTransactionManager`/`JdbcTransactionManager`).
3. `pg_sleep` executes inside the open transaction, lengthening **connection occupancy**.
4. Injection is enabled solely in the **benchmark environment** via explicit config—never accidentally shipped active in production.
5. Record delay levels (0/20/50/100 ms), injection site, and actual writer invocation count (retries can raise invocations).

**This does not simulate every kind of DB slowdown.** `pg_sleep` mainly adds delay within the DB session/transaction; it does not produce disk latency, lock contention, packet drops, or bad query plans. It is a tool to **isolate transaction occupancy effects**.

### What If Delay Runs Before the Transaction Starts?

~~~java
Thread.sleep(50); // Inside processor before writer.
~~~

This may **not hold a DB connection**, producing completely different pool saturation behavior. Never move where the sleep sits and keep labeling both tests "50 ms DB latency."

### What If Multiple ItemWriter Callbacks Run per Chunk?

Spring Batch fault-tolerant steps may retry or split processing under specific semantics. "50 ms per `write(...)` call" does not necessarily equal "50 ms per committed chunk" once rollbacks or retries occur. Therefore track both **attempt metrics** and **committed chunk metrics**, not just the configured delay.

## 13. Configuring Chunk Steps and Partitioning for Benchmarks

A Spring Batch 5.x chunk-oriented worker step:

~~~java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemReader;
import org.springframework.batch.item.ItemWriter;
import org.springframework.transaction.PlatformTransactionManager;

@Bean
Step perfWorkerStep(
        JobRepository jobRepository,
        PlatformTransactionManager businessTxManager,
        ItemReader<PerfRow> perfReader,
        ItemWriter<PerfRow> measuredWriter) {

    return new StepBuilder("perfWorkerStep", jobRepository)
            .<PerfRow, PerfRow>chunk(200, businessTxManager)
            .reader(perfReader)
            .writer(measuredWriter)
            .build();
}
~~~

This is a skeleton: place it inside a `@Configuration` class with proper `@Bean` declarations, imports, and supporting beans. When using **multiple transaction managers**, apply `@Qualifier` to `businessTxManager` and datasources so `JobRepository` metadata DB and business DB never mix.

### Illustrative Local Partition Manager

~~~java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.core.task.TaskExecutor;

@Bean
Step perfManagerStep(
        JobRepository jobRepository,
        Partitioner stableDatasetPartitioner,
        Step perfWorkerStep,
        TaskExecutor partitionExecutor) {

    return new StepBuilder("perfManagerStep", jobRepository)
            .partitioner(perfWorkerStep.getName(),
                    stableDatasetPartitioner)
            .step(perfWorkerStep)
            .gridSize(8)
            .taskExecutor(partitionExecutor)
            .build();
}
~~~

`gridSize(8)` does not guarantee `Partitioner` creates eight partitions or that eight workers run concurrently. Its effect depends on the partitioner/handler, while `partitionExecutor` and resources govern local concurrency. For consistent benchmarks, **keep the partition plan and source range mapping fixed** across runs.

### Why Prefer Partitioning in This Example?

Sharing a stateful `FlatFileItemReader` or paging/cursor reader in a multi-threaded step may not be thread-safe. Giving each partition its own `StepExecutionContext` and step-scoped reader isolates source ranges and reader state per worker, making measurement and restarts cleaner.

If testing a multi-threaded step instead, run it as a separate scenario and verify:

- Reader/processor/writer thread safety.
- Ordering, duplicate, and skip semantics.
- Checkpointing and restarts when chunks commit out of read order.
- Thread pools, queues, and connection pools do not share mutable state improperly.

**Never turn concurrency bugs into fake high throughput by skipping data correctness.**

## 14. Creating Controlled Lock Contention

`pg_sleep` stretches transactions but does not show how a system behaves under heavy hot-row updates. To reproduce **row locks** in an isolated test DB, create a table:

~~~sql
CREATE TABLE perf_hot_account (
    account_id    VARCHAR(80) PRIMARY KEY,
    balance_minor BIGINT NOT NULL
);

INSERT INTO perf_hot_account (account_id, balance_minor)
VALUES ('acct-hot', 0);
~~~

On **session A**, open a lock-holding transaction:

~~~sql
BEGIN;

UPDATE perf_hot_account
SET balance_minor = balance_minor + 1
WHERE account_id = 'acct-hot';

-- Hold the row lock for 5 more seconds inside the test transaction.
SELECT pg_sleep(5);

COMMIT;
~~~

While session A remains uncommitted, session B updates the same row:

~~~sql
BEGIN;

UPDATE perf_hot_account
SET balance_minor = balance_minor + 1
WHERE account_id = 'acct-hot';

COMMIT;
~~~

Session B blocks on the row lock, increasing `lock wait` and `transaction duration`. **Run this only in an authorized benchmark database**, never on live accounts or production systems; explicitly set `lock_timeout`/`statement_timeout` in test environments so connections never hang indefinitely.

### Limitations of This Sample Lock Experiment

- Locking a single hot row is an **extreme case** and may differ from actual hot-key ratios.
- Deadlocks require a circular wait across resources; holding one row lock does not prove deadlock behavior.
- Production tables with extra indexes and triggers exhibit different latency.
- Preserve fixture hot-key ratios, transaction ordering, and data distribution.

### Observing Waiting DB Sessions

~~~sql
SELECT
    state,
    wait_event_type,
    wait_event,
    COUNT(*) AS sessions
FROM pg_stat_activity
WHERE datname = current_database()
GROUP BY state, wait_event_type, wait_event
ORDER BY sessions DESC;
~~~

And locate blockers (read permissions may be restricted):

~~~sql
SELECT
    pid,
    state,
    wait_event_type,
    wait_event,
    pg_blocking_pids(pid) AS blocking_pids
FROM pg_stat_activity
WHERE datname = current_database()
  AND wait_event_type = 'Lock';
~~~

Avoid enabling full SQL statement logging or polling `pg_stat_activity` too aggressively during load tests, which adds overhead and skews measurements.

## 15. Simulating Connection-Pool Saturation

Suppose PostgreSQL executes individual transactions quickly, yet `HikariDataSource.maximumPoolSize=4` while 16 worker threads all need to write.

~~~text
Worker threads = 16
Pool size      = 4
DB max connections = still has headroom

At peak:
  4 threads hold JDBC connections
  up to 12 threads may be waiting for connections or working elsewhere
~~~

Objectives:

- Measure `connection acquisition latency` and pending waiter counts.
- Measure `ConnectionTimeoutException`/pool timeout rates.
- Compare pool size 4 vs. 8 **while holding worker concurrency fixed**.
- Cross-check DB CPU/IO to see whether the pool or the DB is the true bottleneck.

### Why Not Size Every Pod's Pool Equal to Total Threads?

Across 20 pods, a 30-connection pool per pod **permits up to 600 connections** to the same database—on top of app/OLTP/`JobRepository` pools. A database may not handle that many active sessions gracefully. Pools must be **budgeted cluster-wide**, accounting for replica count, metadata, background services, and reserved OLTP capacity.

### Hikari Metrics

With Micrometer/Spring Boot Actuator configured, Hikari can expose metrics for:

- Active/idle/pending/total connections.
- Acquisition time and usage duration.
- Connection acquisition timeouts.

Exact Prometheus metric names depend on registry, version, and prefix. For instance, you may see `hikaricp_connections_active` and `hikaricp_connections_pending`. **Verify `/actuator/prometheus` on your exact version before writing PromQL** rather than treating doc examples as immutable contracts.

### Signals That Pool Wait Is the Bottleneck

| Signal | Priority Explanation |
| --- | --- |
| Pending waiters climb while DB CPU is low | Pool too small or connections held too long |
| Pool active always at max while DB IO/CPU is high | DB may already be saturated; raising pool size is risky |
| Connection timeouts rise | Wait exceeds timeout; job retries/rolls back |
| Enlarging pool yields no throughput gain | Bottleneck lies in DB, locks, or WAL |
| Shrinking chunk size cuts latency yet raises commits | Trade-off to measure, not guess |

## 16. Network Delay Differs from Query Delay

To simulate network RTT between worker pods and PostgreSQL, route JDBC traffic through a **fault-injection proxy** such as Toxiproxy in your test environment with latency/toxic controls enabled.

~~~text
Worker -> test proxy (delay / jitter) -> test PostgreSQL

Do not alter DB query plans or indexes.
Never route production connections through proxy delays.
~~~

Hold constant:

- Dataset.
- Pool size.
- Queries and driver.
- Worker concurrency.
- Increase defined **one-way** latency, or both directions if simulating RTT; document which.

### Results Can Differ Sharply from pg_sleep

Suppose each chunk makes 50 JDBC round-trips. Adding 10 ms network RTT per round-trip stretches a chunk by **hundreds of milliseconds**, whereas `pg_sleep(0.050)` adds 50 ms once. That highlights the need to optimize **batching and round-trip counts**, not just pool size.

In remote chunking, **broker RTT** and serialization/deserialization costs also apply. Keep JDBC network latency separate from broker latency to identify the primary bottleneck.

### Proxy Limitations

Proxy latency does not reproduce full DB I/O saturation, lock waits, replication lag, or query CPU. Packet loss or timeouts via proxy can trigger driver retries, connection validation, and failovers; treat those as fault scenarios rather than interpreting them as a simple "+20 ms query delay."

## 17. Resource Monitoring: Measure Both Sides

### 17.1. Java / Spring Batch Side

- Unique committed items/s throughput over 1/5/15-minute windows.
- Chunks completed/s, commits/s, rollbacks/s, item skips/filters.
- `StepExecution` durations and partition skew.
- Active/busy workers, executor queue depth, rejected tasks.
- JDBC pool active/pending/acquisition duration/timeouts.
- JVM CPU, GC pauses, heap/allocations, blocked threads.
- Broker queue/lag and request-reply latency if remote.
- API/DB retry rates and pending outcomes.

### 17.2. PostgreSQL Side

- Active sessions, `wait_event_type`, and lock blockers.
- Query latency/P95 if telemetry supports it.
- `pg_stat_statements` (when extension/privileges are enabled) for query fingerprints and total/mean execution time.
- Commit/rollback counts; WAL activity and storage I/O.
- Cache hit ratio as secondary context only—never as a substitute for query/IO latency.
- Replication/commit durability if synchronous replicas exist.
- CPU, memory, disk throughput/IOPS, and latency.

### 17.3. Measure the Right Datasource

~~~text
Batch metadata repository DB
  ↔ JobExecution/StepExecution/checkpoint updates

Business target DB
  ↔ item writes, upserts, indexes, locks
~~~

Both may live on the same PostgreSQL instance under different schemas, databases, or connection pools. When latency climbs on both, separate metrics by datasource and job so you optimize the right layer.

## 18. Micrometer: Measure Writer Callbacks, Never Call Them Commits

Example decorator:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.batch.item.Chunk;
import org.springframework.batch.item.ItemWriter;

public final class TimedWriter<T> implements ItemWriter<T> {

    private final ItemWriter<T> delegate;
    private final Timer writeCallTimer;

    public TimedWriter(
            ItemWriter<T> delegate,
            MeterRegistry registry,
            String stepName) {
        this.delegate = delegate;
        this.writeCallTimer = Timer.builder(
                "batch_perf_writer_call_duration")
                .description("Duration of ItemWriter.write callback")
                .tag("step", stepName)
                .publishPercentileHistogram()
                .register(registry);
    }

    @Override
    public void write(Chunk<? extends T> chunk) throws Exception {
        writeCallTimer.recordCallable(() -> {
            delegate.write(chunk);
            return null;
        });
    }
}
~~~

`recordCallable` measures from entry until the callback returns or throws. **It does not prove the transaction committed** when `write(...)` returns, nor does it isolate SQL execution, connection acquisition, or commit time. Name metrics to reflect their true boundaries.

### Never Increment Success Counters Before Commit

Instrumenting like this:

~~~java
// Do NOT do this: transaction may roll back after writer returns.
successfulItemsCounter.increment(chunk.size());
~~~

inflates "success" counts. Instead:

1. Use transaction lifecycle callbacks for **commit acknowledgement** on the same transaction manager (handling crash/metric-loss edge cases).
2. Aggregate directly from committed business operation ledgers or output rows.
3. Use a read model/metrics exporter scanning deltas of **unique successful operations**.
4. Use Spring Batch counters for execution analysis, **never as a replacement for business reconciliation**.

Never attach unbounded labels like `operationId`, `JobExecutionId`, or partition ID to metrics, as that explodes cardinality.

### Histogram P95/P99

Micrometer `publishPercentileHistogram()` enables histogram buckets for backends like Prometheus when supported by the registry; verify **explicit time units** and sufficient sample counts.

Example PromQL, **after confirming actual exported bucket metric names**:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, step) (
    rate(batch_perf_writer_call_duration_seconds_bucket[5m])
  )
)
~~~

This P95 is **writer callback latency**, not DB transaction P95 or item end-to-end P95. Avoid mixing multiple workloads or chunk sizes into the same series when reading latency; use bounded tags like `scenario` with a fixed value set, or separate benchmark environments.

## 19. Common Measurement Mistakes When the DB Is Slow

| Wrong Metric / Assumption | Why It Is Wrong | Fix |
| --- | --- | --- |
| `readCount / duration` = business throughput | Items may retry, roll back, or filter out | Count unique committed outputs |
| `writer_calls × chunkSize` = rows inserted | Retries, duplicate no-ops, smaller final chunk | Query business ledger + actual chunk sizes |
| `write callback P95` = commit P95 | Commit occurs after the callback | Instrument transaction boundaries / DB waits separately |
| `threads=16` = 16 concurrent SQL sessions | Pool may allow only 4 connections | Measure active/pending JDBC + DB sessions |
| `Low DB CPU` = DB is not the bottleneck | Could be lock waits, I/O, or network | Check `wait_event`, SQL latency, pool |
| `queue=0` = everything finished | In-flight/UNKNOWN/outbox items remain | Reconcile outcomes |
| `JobExecution COMPLETED` = external API confirmed | DB transactions do not wrap external side effects | Provider idempotency/status + reconciliation |
| `avg duration` is enough | Averages hide tail latency and stragglers | P95/P99, min/max, and distributions |
| `C1 beat C2` from one run | Noise, cache, and background load | Repetitions + variance |
| Enlarging pool sped up dev laptop | Production DB/replica budgets differ | Benchmark in production-like environment |

## 20. What to Hold Stable in Distributed Benchmarks

### Remote Partitioning

- Keep `partitionName → input range/file/manifest` immutable.
- Record actual partitions created by `Partitioner`, not only `gridSize`.
- Measure **actually active** worker pods/consumers, not just configured replicas.
- Pin worker images, JVM settings, resource limits, and network placement when comparing concurrency.
- Use a shared `JobRepository` per architecture; never give workers private H2 metadata.
- Track failed/restarted partitions and business output reconciliation.

### Remote Chunking

- Manager reads inputs; record configured chunk size and **actual items** per request.
- Measure broker publish/deliver/ACK/reply rates, queue lag, and outstanding requests.
- Worker completion order can differ from dispatch order.
- A lost reply **does not prove** the DB transaction rolled back.
- Retries/redeliveries can raise attempt counts while business operation keys stay stable.

### Multi-Threaded Step

- Reader/processor/writer must be thread-safe or use valid per-thread/per-partition isolation.
- Test checkpoint/restart semantics when chunks commit out of read order.
- Never share mutable `ExecutionContext`/cursors carelessly.
- High throughput with duplicate or missing outputs is a **benchmark FAIL**.

### Local Partitioning

- Executor pool size and partition count can vary independently.
- `@StepScope` isolates reader state per `StepExecution`, without changing transaction rules.
- Measure shared-JVM contention: GC, CPU, connection pool, and `JobRepository`.

**Cross-architecture comparisons are valid only** when input, database, schema, resource budgets, and success throughput definitions are controlled. Local 8 threads and remote 8 pods rarely share the **same CPU and network budget**.

## 21. Metric and Dashboard Blueprint for Benchmarks

A dashboard showing only "rows/s" cannot support sound conclusions. Combine **six axes**:

| Group | Charts to Include | Question |
| --- | --- | --- |
| Input/throughput | Unique committed rows/s, cumulative verified rows | Is real useful output rising? |
| Latency | Writer call P50/P95/P99, transaction/commit P95 if available | Where is work slowing down? |
| Concurrency | Active workers, busy threads, executor queue | How much work runs concurrently? |
| JDBC/DB | Hikari active/pending/acquire wait, DB locks/IO/CPU | Is DB or pool saturated? |
| Errors | Rollbacks/s, retries/s, deadlocks/s, SQL timeouts | How much overhead comes from failures? |
| End-to-end | Pending/inflight/UNKNOWN, oldest age, ETA/SLA | Is the job converging cleanly? |

### Keep Custom Metric Units Explicit

~~~text
batch_perf_committed_business_items_total   counter (unique operations)
batch_perf_attempted_items_total            counter (attempts)
batch_perf_writer_call_duration_seconds     timer/histogram
batch_perf_inflight_chunks                  gauge
batch_perf_pending_work_units               gauge
batch_perf_reconciled_business_items        gauge/read model
batch_perf_unknown_outcomes                 gauge
~~~

**Do not claim `committed_business_items_total` counts unique outcomes** if incremented inside the writer before commit. Derive it from reliable events/ledgers or post-commit emission with exporter loss handling, keeping output table counts as the source of truth.

### PromQL for Write Callback Throughput

~~~promql
# Attempts/s from callback timer, NOT business success/s.
sum by (step) (
  rate(batch_perf_writer_call_duration_seconds_count[5m])
)
~~~

### PromQL for Verified Success Throughput

~~~promql
sum by (pipeline) (
  rate(batch_perf_committed_business_items_total[5m])
)
~~~

This success counter is **meaningful only if its semantics are sound**: each unique operation is confirmed once in the window and restarts/exporter crashes are handled. Never just increment by `chunk.size()` inside a callback.

### PromQL for Pool Saturation

~~~promql
max by (pool) (hikaricp_connections_pending)
~~~

This Hikari metric name is only an example that Micrometer integration may expose. Verify actual names at `/actuator/prometheus`; when using multiple datasources, filter by **the exact pool** instead of mixing metadata and business pools.

### Commit and Lock Latency

Writer callback histograms do not capture commits. To measure end-to-end transactions, instrument at **transaction boundaries** or via datasource/proxy/DB telemetry. Several `pg_stat_*` metrics are cumulative counters or snapshots rather than direct P99 histograms—never deduce commit P99 from `AVG(query_time)`.

## 22. SQL Output Verification After Every Scenario

Once the job terminates, run **SQL verification independent of Batch counters**.

~~~sql
SELECT
    dataset_id,
    COUNT(*) AS actual_unique_rows,
    COUNT(DISTINCT operation_id) AS distinct_operations
FROM perf_import_result
WHERE dataset_id = :datasetId
GROUP BY dataset_id;
~~~

With primary key `(dataset_id, operation_id)`, `COUNT(DISTINCT)` equals `COUNT(*)` per dataset; this check keeps reports readable, yet **cannot detect missing keys** if you only compare totals. Reconcile against the **source key set**.

### When the Source Also Has a Manifest Keys Table

Suppose the fixture is materialized in:

~~~sql
CREATE TABLE perf_expected_input (
    dataset_id     VARCHAR(120) NOT NULL,
    operation_id   VARCHAR(160) NOT NULL,
    payload_hash   VARCHAR(128) NOT NULL,
    PRIMARY KEY (dataset_id, operation_id)
);
~~~

Check for missing keys:

~~~sql
SELECT e.operation_id
FROM perf_expected_input e
LEFT JOIN perf_import_result r
  ON r.dataset_id = e.dataset_id
 AND r.operation_id = e.operation_id
WHERE e.dataset_id = :datasetId
  AND r.operation_id IS NULL;
~~~

Check for **payload mismatches**:

~~~sql
SELECT e.operation_id
FROM perf_expected_input e
JOIN perf_import_result r
  ON r.dataset_id = e.dataset_id
 AND r.operation_id = e.operation_id
WHERE e.dataset_id = :datasetId
  AND e.payload_hash <> r.payload_hash;
~~~

If items carry amounts, tenants, or other fields, add matching field comparisons. If skips are permitted, classify the expected set into `APPLIED` / `REJECTED` with approved reasons; **never** assume missing inputs are valid skips.

### Durability of Committed Effects

These queries verify rows present at read time. If the system also triggers external HTTP/Kafka effects, add **provider-side state/idempotency ledgers and outbox reconciliation**. A DB row reflects only part of business outcomes; performance tests must enforce contractual invariants.

## 23. Calculating End-to-End Throughput Fairly

A benchmark run using an **independent `datasetId`** can measure:

~~~text
jobStartMonotonicTime
jobTerminalMonotonicTime
reconciliationCompleteMonotonicTime
uniqueCompletedOperations

processingThroughput =
    uniqueCompletedOperations
    / (jobTerminalTime - jobStartTime)

endToEndThroughput =
    uniqueCompletedOperations
    / (reconciliationCompleteTime - jobStartTime)
~~~

These are **example definitions**, not the only valid ones. If input generation/upload sits inside the SLA, include preparation time; if the job runs on a batch-window schedule, also report elapsed time from **scheduled fire time** alongside `JobExecution.startTime`.

### Which Clock Should You Use?

Within a single process, use a monotonic clock (`System.nanoTime()`/meter timer) for intervals rather than subtracting local wall-clock timestamps that can jump. Across a manager and remote workers on multiple hosts, never subtract `System.nanoTime()` values from different processes; use synchronized timestamps/trace spans and account for clock skew.

### When a Job Has Warm-Up and Tail Phases

Example:

~~~text
00:00–02:00  starting readers/connections:  4,000 items/s
02:00–18:00  steady state:                 10,000 items/s
18:00–22:00  one straggler partition:         700 items/s
~~~

Steady-state 10,000 items/s is useful for capacity planning but **is not** whole-run throughput. A long tail can still miss deadlines. Report both figures alongside per-partition duration distributions and total elapsed time.

## 24. Designing Benchmarks to Prevent Uncontrolled DB State Drift

### Warm Cache vs. Cold Cache

One run can benefit from OS page caches, PostgreSQL buffer caches, and prepared statement caches left by the prior run. Two valid benchmark contracts exist:

1. **Warm-cache throughput:** consistent warm-up, running on prepared data/state.
2. **Cold-start/end-to-end throughput:** controlled environment setup/restore, accepting startup overhead and measuring end-to-end.

Never compare a cold baseline against a warm 16-worker run and claim linear scaling. Nightly production jobs often start with distinct cache states, so match the scenario appropriately.

### Database Cleanup

- Use a dedicated `datasetId`/schema per run or restore a DB snapshot.
- Between cleanup and re-test, keep indexes, statistics, bloat, and WAL state consistent.
- Never `TRUNCATE` tables shared with production or OLTP workloads.
- If comparing INSERT-only vs. upsert, keep initial existing-row state identical across scenarios.
- Document whether setup time is included in reported metrics.

### Production-Like Traffic

If OLTP traffic shares the database with Batch, Batch-only benchmarks are overly optimistic. Run an **isolated load generator** simulating OLTP reads/writes at controlled rates and SLAs; hold that background load identical across scenarios while also monitoring **OLTP P95/P99** to verify Batch does not degrade user experience.

### Protecting Environments and Users

Execute load tests, `pg_sleep`, lock contention, proxy faults, and worker kills **only in authorized, isolated environments**. Enforce hard stops on:

- CPU/DB saturation and disk space.
- Test duration.
- Request quotas and connection limits.
- Business-data safety.
- Cost budgets.

Never run aggressive load tests against production databases without explicit planning and authorization.

## 25. Integration Testing: Slow DB, Rollbacks, and Restarts

### 25.1. Test Architecture

~~~text
Test driver / CI perf runner
       |
       +-- deterministic dataset seed
       +-- PostgreSQL test instance
       +-- Spring Batch manager
       +-- 1/4/8/16 workers, per scenario
       +-- metrics collector
       +-- fault injector (DB delay / proxy / worker kill)
       +-- reconciliation reporter
~~~

**Testcontainers PostgreSQL** works well for integration correctness and small latency injections; long-horizon or production-like throughput benchmarks require databases with production-equivalent size, I/O, and resource limits. A small laptop container **does not prove** production cloud database capacity.

### 25.2. Single Test-Case Lifecycle

1. Restore schema and materialize fixture with `datasetId` and expected IDs/hashes.
2. Seal the input manifest and verify checksums.
3. Apply exact worker/pool/chunk/slowdown scenario settings.
4. Execute warm-up per test plan.
5. Launch `JobInstance` with stable identifying parameters.
6. Collect JVM, Hikari, database, broker, and Batch metrics across the exact same window.
7. Inject faults only at reproducible milestones (e.g., after 5 chunk commits or at a recorded checkpoint ID).
8. Wait for terminal job status or hard-stop deadline.
9. Run source/output reconciliation; classify success/failed/skipped/`UNKNOWN`.
10. Record performance metrics, resource saturation, and errors.
11. Reset environment per protocol; proceed to next repetition.

Never do `Thread.sleep(60000)` and read writer count at second 60 while the job hasn't finished and large volumes remain unconfirmed.

### 25.3. Example Data Reconciliation Assertion

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;
import org.springframework.jdbc.core.JdbcTemplate;

class PerfOutputReconciliationTest {

    private JdbcTemplate jdbc;

    @Test
    void allExpectedUniqueOperationsArePresent() {
        String datasetId = "perf-orders-v1";

        Long missing = jdbc.queryForObject(
                """
                SELECT COUNT(*)
                FROM perf_expected_input e
                LEFT JOIN perf_import_result r
                  ON r.dataset_id = e.dataset_id
                 AND r.operation_id = e.operation_id
                WHERE e.dataset_id = ?
                  AND r.operation_id IS NULL
                """,
                Long.class, datasetId);

        Long mismatched = jdbc.queryForObject(
                """
                SELECT COUNT(*)
                FROM perf_expected_input e
                JOIN perf_import_result r
                  ON r.dataset_id = e.dataset_id
                 AND r.operation_id = e.operation_id
                WHERE e.dataset_id = ?
                  AND e.payload_hash <> r.payload_hash
                """,
                Long.class, datasetId);

        assertEquals(0L, missing);
        assertEquals(0L, mismatched);
    }
}
~~~

**This is a learning snippet**, requiring Spring test wiring/injected `JdbcTemplate` and data fixtures. If expected source rows were 0, both assertions would pass—add an explicit expected-count assertion **matching the manifest**. Also check **unexpected extra output IDs**, duplicates outside unique constraints, and downstream side effects if applicable.

### 25.4. Fault Injection Matrix

| Scenario | What Must Be Verified |
| --- | --- |
| DB query slowed by 20/50/100ms | Throughput/latency shift without data loss |
| Hikari pool max smaller than workers | Wait rises sensibly; timeouts are logged |
| Hot row temporarily locked | Lock wait climbs; transactions never silently skipped |
| Deadlock across workers updating keys | Bounded rollbacks/retries; data remains accurate |
| JDBC network delay | Round-trips and pool occupancy rise, explained by telemetry |
| Connection drop before SQL | Clean retry/rollback state |
| Connection drop post-DB commit, pre-response | Outcome reconciled; no new operation ID minted |
| Worker killed before chunk commit | Chunk rolls back and replays safely |
| Worker killed post-business commit, pre-ACK | Idempotent retry, zero double effects |
| Manager crashes while remote workers run | Inspect workers/`StepExecutions`; avoid blind duplicate launches |
| Broker chunk redelivery | Zero duplicate output |
| `StepExecution` restarted | Identifying `JobParameters`/input snapshot preserved |
| Multiple partitions share source range due to bug | Reconciliation catches overlap |
| Metadata `JobRepository` DB slowed | Metadata wait distinguished from business SQL |
| Pool leak across soak test | Active connections return to baseline post-run |
| Retry storm during API/DB outage | Backpressure/bounded retries; no attempt explosion |
| Misconfigured `skipLimit` on DB exception | Test fails if infra errors silently drop data |
| Publish gate with `UNKNOWN` remaining | Publication blocked until reconciled |
| DB suddenly recovers | Throughput rebounds and backlog drains cleanly |

## 26. Fair Concurrency Comparison Under a Slow DB

An illustrative **hypothetical** results table, not real Spring Batch measurements:

| Workers | Injected Delay | Pool | Unique items/s | Writer P95 | Pool Wait P95 | Rollback Rate | Notes |
| ---: | --- | ---: | ---: | --- | --- | --- | --- |
| 1 | 0ms | 8 | 4,000 | 32ms | 0ms | 0% | Baseline |
| 4 | 0ms | 8 | 11,000 | 48ms | 0ms | 0% | Scales well |
| 8 | 0ms | 8 | 14,000 | 72ms | 3ms | 0.1% | Near plateau |
| 16 | 0ms | 8 | 13,200 | 130ms | 45ms | 0.5% | Over-concurrency |
| 4 | 100ms/chunk | 8 | 6,000 | 180ms | 0ms | 0% | Delay holds connections |
| 8 | 100ms/chunk | 8 | 8,000 | 210ms | 12ms | 0.2% | Headroom remains |
| 16 | 100ms/chunk | 8 | 7,100 | 380ms | 120ms | 1.8% | Pool wait/rollbacks |

All values in this table are **synthetic examples for interpretation practice**, not proof that 8 workers is best for every application. `Writer P95` here does not inherently include commit, and pool wait P95 needs dedicated instrumentation. Actual impact of 100ms/chunk delay varies with infrastructure and writer SQL.

### Drawing Proper Conclusions from the Table

1. Throughput rises from 1 → 8 workers, then plateaus/drops at 16.
2. Pool wait P95 and rollback rate jump at 16, providing evidence to inspect pool/DB.
3. Never conclude from worker CPU alone; inspect DB saturation and query/lock waits.
4. Under 100ms/chunk delay, 8 workers hypothetically outperform 4, whereas 16 degrade throughput and inflate P95.
5. If OLTP headroom is required, 4–8 workers may be chosen even if 8 has the highest peak throughput.
6. Every row must carry repetition counts, variance, input reconciliation, resource limits, and timestamps.

### Recommended Visualizations

~~~text
Plot A: workers (x) vs unique items/s (y)
Plot B: workers (x) vs writer/transaction P95/P99 (y)
Plot C: workers (x) vs pool wait + DB lock wait (y)
Plot D: time (x) vs ready/inflight/UNKNOWN backlog (y)
Plot E: time (x) vs DB CPU/IO/WAL/connection usage (y)
~~~

**Never draw only Plot A:** 5% higher peak throughput alongside 10× more pool timeouts can be far worse operationally.

## 27. When to Stop Benchmarking?

Scaling workers/concurrency should not continue blindly. Reasonable stop criteria trigger when any of these occur:

- P95/P99 latency breaches the latency budget.
- Throughput stalls across concurrency steps while resource consumption rises.
- DB pool acquisition timeouts or rollbacks/deadlocks exceed thresholds.
- DB load excessively degrades OLTP SLOs.
- Queues/backlogs stop shrinking or keep growing during active windows.
- Memory/disk/connection usage nears hard guardrails.
- Input/output reconciliation fails or unresolved external `UNKNOWN` outcomes appear.

Define guardrails **before running**, avoiding picking thresholds after seeing results to polish a report. If testing on a shared cluster, stop load immediately upon any sign of user impact without waiting to finish iterations.

## 28. Runbook When Database Slowdown Cuts Throughput

1. **Verify measurement source:** Are metrics fresh, and is throughput measuring unique commits rather than writer attempts?
2. **Lock down scenario details:** `datasetId`, `JobInstance`/`JobExecution`, chunk size, concurrency, datasource, injected delay/lock/network settings.
3. **Check Batch state:** `StepExecutions`, commit/rollback counts, retries, outstanding chunks/partitions.
4. **Inspect the pool:** Active/idle/pending/acquisition timeouts, connection leaks, or `maxPoolSize`.
5. **Inspect the DB:** CPU/IO, `pg_stat_activity` wait events, blockers, query plans/statements, and WAL.
6. **Isolate the cause:** Pool contention, hot-key locks, slow queries, commit latency, network RTT, or metadata DB.
7. **Check resource contention:** Worker JVM CPU/GC, broker lag, and background OLTP load.
8. **Evaluate batching:** Chunk size, JDBC batch vs. per-item SQL, indexes, and statement counts.
9. **Avoid shotgun fixes:** Never raise all pools/workers simultaneously or raise `skipLimit` to ignore DB errors.
10. **Change one variable:** Lower concurrency or adjust chunk size cleanly; optimize queries/indexes when backed by evidence.
11. **Observe recovery:** Throughput, P95/P99, rollback rate, pool waits, and backlog slope.
12. **Reconcile outputs:** Expected unique IDs, payload equivalence, quarantines, and `UNKNOWN` outcomes.
13. **Recover cleanly:** If an execution failed, restart the **exact `JobInstance`** and source snapshot per policy—never mint a new identifying timestamp.
14. **Document findings:** Before/after numbers, confidence, resource cost, and selected configuration.

### What Not to Do

- Run `pg_sleep` or intentionally block transactions on production DBs.
- Compare single-run durations without checking caching or variance.
- Count `writeCount` as newly inserted rows when an idempotent writer performs duplicate no-ops.
- Mint a new identifying `run.id` on the same input to test recovery and accidentally duplicate business effects.
- Bump JDBC connections from 4 to 100 just because 100 threads exist, ignoring DB capacity.
- Shrink/alter partition mappings inside the **same restarting `JobInstance`**.
- Skip all `DataAccessException` errors just to report "job `COMPLETED`."
- Re-invoke external payments with a fresh idempotency key after a DB timeout.
- Read worker CPU alone while ignoring `pg_stat_activity`, pool waits, and OLTP SLOs.
- Report throughput conclusions without data reconciliation.

## 29. Performance Test Report Template

A complete report should follow a structured layout:

~~~yaml
experiment:
  title: "PostgreSQL transaction delay vs Spring Batch workers"
  datasetId: perf-orders-v1
  expectedUniqueItems: 12000000
  inputManifest: orders-perf-2026-11-25-v1
  model: remote-partitioning
  workerImage: example-registry/perf-worker:1.0.0
  versions:
    java: "17"
    springBatch: "5.x"
    postgres: "<actual-version>"
  scenario:
    name: L3
    chunkSize: 200
    workerConcurrency: 8
    businessDbPoolSizePerPod: 8
    delayModel: "pg_sleep(0.100) once per ItemWriter.write callback"
    repetitions: 5
  measurements:
    uniqueItemsPerSecondMedian: "<measured-value>"
    throughputVariation: "<measured-variation>"
    writerCallP95Ms: "<measured-value>"
    commitP95Ms: "<measured-if-instrumented>"
    poolAcquireP95Ms: "<measured-value>"
    dbLockWaitMs: "<measured-value>"
    rollbackCount: "<measured-value>"
    endToEndDurationSec: "<measured-value>"
  integrity:
    missingOperationIds: 0
    payloadMismatches: 0
    unexpectedExtraIds: 0
    unknownOutcomes: 0
  conclusion:
    status: "<PASS-or-FAIL>"
    bottleneck: "<evidence-based-finding>"
    nextExperiment: "<one-change>"
~~~

Strings in `<...>` are **placeholders**, not measured benchmark results. Real reports must populate **measured figures alongside measurement methods, timestamps, metric definitions, and dashboard links**. Rollback rates are meaningful only alongside corresponding transaction/attempt counts.

## 30. Case Study: Adding Workers Reduced Throughput

A team runs Spring Batch **remote partitioning** across 10 million rows, 64 logical partitions, and a shared PostgreSQL writer database. Initial state:

~~~text
Worker pods                  = 4
Chunk size                   = 200
Hikari maxPoolSize / pod     = 8
Unique committed throughput  = 9,000 items/s
Writer callback P95          = 100 ms
DB lock wait                 = low
Rollback rate                = 0.1%
~~~

To beat a deadline, the team scales to **16 pods** without changing input, DB instance, or schema:

~~~text
Unique committed throughput  = 7,200 items/s
Writer callback P95          = 480 ms
Hikari pending connections   = rising
PostgreSQL active sessions   = rising
Lock wait/deadlocks          = rising
Rollback rate                = 4.5%
Queue backlog                = rising
~~~

Analysis reveals **65% of records update 120 hot account keys**, and the metadata `JobRepository` shares the same DB instance with the business writer. A teammate proposes raising `gridSize` to 128, per-pod pool size to 64, and temporarily enabling `skip(DataAccessException.class)` to get the job across the finish line.

**Questions:**

1. Does the throughput drop after adding pods prove the DB is the bottleneck? What else should you measure?
2. Why are 16 pods × 8 pooled connections different from 16 workers in one JVM?
3. Does `gridSize=128` guarantee 128 partitions or higher unique business throughput?
4. Which metrics/SQL verify hot-key lock contention?
5. Under what conditions should you reduce worker count, adjust chunk size, or change the partitioning strategy?
6. What distinct phenomena do `pg_sleep(0.100)` inside the writer and a +100ms JDBC network proxy simulate?
7. Why can `writeCount` and retried `ItemWriter.write` calls distort throughput?
8. If a worker dies after business commit yet before checkpointing metadata, how must replay work?
9. What happens to business correctness if all database exceptions are skipped?
10. Design a benchmark matrix and PASS/FAIL criteria to choose a new configuration.

**Answer direction:** Scaling pods increases total JDBC sessions/transactions and hot-row contention, cutting throughput via lock waits and rollbacks. Measure active/pending pools, query plans, `pg_stat_activity`, lock blockers, transaction/commit latency, WAL/IO, OLTP impact, and restart correctness. `gridSize` does not expand physical DB write capacity. Vary **one variable** per scenario: try lowering concurrency, key-aligning partitions to cut overlap, optimizing SQL/indexes, and tuning chunk size. `pg_sleep` holds a DB session/connection inside the transaction, whereas a proxy adds network round-trip latency; they are not interchangeable. Measure throughput via **unique committed operation IDs**, not attempted writes. Across rollbacks/restarts, rely on stable business operation keys and idempotent writers; never skip infrastructure errors or mint a new `JobInstance` to bypass failures.

## 31. Pre-Production Decision Checklist

| Item | Criterion |
| --- | --- |
| Objectives | Throughput/latency/deadline SLOs and resource guardrails clearly documented |
| Dataset | Immutable, with expected IDs/hashes and realistic hot-key distribution |
| Environment | Versions, CPU/RAM/IO/network, DB, and OLTP background load recorded |
| Baseline | Single-worker benchmark and documented warm-up/cold-start protocol |
| Matrix | One variable changed per step, with repetitions and variance tracking |
| Delay models | SQL, commit, lock, network, and pool waits clearly distinguished |
| Concurrency | Workers, partitions, threads, pools, and broker consumers explicitly recorded |
| Chunks | Size, counts, commits, and rollback/replay costs measured |
| Throughput | Measured in unique committed business items/s |
| Latency | Measurement boundaries, P95/P99, and transaction vs. callback clearly stated |
| DB | `pg_stat_activity`, lock waits, query stats, and WAL/IO monitored |
| Pool | Active/pending/acquisition wait/timeouts monitored |
| Batch | `Job/StepExecution`, restarts, skips/retries/rollbacks inspected |
| Remote | Broker in-flight/replies, idempotency, and liveness verified |
| SLA | Whole-run duration, tail/stragglers, and publish gate verified |
| Integrity | Source–output set reconciliation passed, `UNKNOWN=0` per policy |
| Safety | Load tests restricted to authorized environments with hard stops |
| Report | Metrics, uncertainty, findings, and next experiment documented |

## References

- [Spring Batch Reference — Chunk-Oriented Processing](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing.html): chunks, writers, and transaction boundaries.
- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): multi-threaded steps, parallel steps, partitioning, and concurrency.
- [Spring Batch Reference — Spring Batch Integration](https://docs.spring.io/spring-batch/reference/spring-batch-integration.html): remote chunking and partitioning.
- [Spring Batch Reference — Monitoring and Metrics](https://docs.spring.io/spring-batch/reference/monitoring-and-metrics.html): metrics and observations.
- [Spring Batch Reference — Restartability](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/restart.html): checkpoints and replay.
- [Spring Batch Reference — Flat File and JDBC Readers/Writers](https://docs.spring.io/spring-batch/reference/readers-and-writers/database.html): JDBC readers and writers.
- [Spring Boot Reference — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Actuator, Micrometer, and tags.
- [Micrometer Reference — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): timer semantics and histograms.
- [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/): quantiles and histogram aggregation.
- [PostgreSQL — Monitoring Database Activity](https://www.postgresql.org/docs/current/monitoring-stats.html): statistics and `pg_stat_activity`.
- [PostgreSQL — pg_stat_statements](https://www.postgresql.org/docs/current/pgstatstatements.html): query-level statistics when enabled.
- [PostgreSQL — Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html): row locks, blockers, and deadlocks.
- [PostgreSQL — pg_sleep](https://www.postgresql.org/docs/current/functions-datetime.html): simulating session delays in tests.
- [HikariCP — Pool Sizing](https://github.com/brettwooldridge/HikariCP/wiki/About-Pool-Sizing): pool sizing and contention.
- [Testcontainers — PostgreSQL](https://java.testcontainers.org/modules/databases/postgres/): reproducible test databases.
- [Testcontainers — Toxiproxy](https://java.testcontainers.org/modules/toxiproxy/): network latency and fault testing.

> **Key takeaway:** When the DB is slow, **adding workers does not automatically increase throughput**. Distinguish SQL, commit, lock, network, and connection-pool delays; benchmark with **immutable inputs, one variable at a time, measuring P95/P99 and unique committed operations**. Results are trustworthy only when retries/restarts neither drop nor duplicate data and DB/OLTP headroom remains intact. Choose concurrency from **throughput + latency + resource saturation + correctness curves**, never by picking the highest thread count.
