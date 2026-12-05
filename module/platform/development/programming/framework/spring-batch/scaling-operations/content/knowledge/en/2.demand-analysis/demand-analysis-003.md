# Measuring Read, Process, and Write Times in Spring Batch

In a Spring Batch job processing millions of records, the question "where is the job running slow?" must be answered with measurements before increasing thread counts, adding partitions, or deploying remote workers. This lesson explains how to measure **read**, **process**, and **write** durations at the Step level, combined with transaction, resource, and error metrics to pinpoint the true bottleneck.

**Target outcomes:** set up repeatable measurements; understand the meaning and limits of each metric; and know when to optimize I/O, algorithms, chunk size, or connection pools versus adopting multi-threaded steps, parallel steps, partitioning, or distributed processing.

## 1. Understanding the Lifecycle of a Chunk

In a *chunk-oriented step*, Spring Batch typically executes the following loop:

1. Call `ItemReader.read()` to fetch one item at a time; a `null` return value signals the end of input.
2. Call `ItemProcessor.process(item)` (if configured). A `null` return value means the item is **filtered**, not an error.
3. Collect output items; call `ItemWriter.write(Chunk<? extends T>)` to write one chunk.
4. Complete the chunk transaction; once committed, proceed to the next chunk.

`read()` and `process()` are typically invoked multiple times per chunk, whereas `write()` receives the entire batch of items. Therefore, **duration per write call** cannot be compared directly against **duration per read call** without normalizing by item count. Retries, skips, and rollbacks can also cause the same item to be processed multiple times; measured durations reflect **work actually executed**, including failed attempts.

```mermaid
flowchart LR
    A["Read one item"] --> B["Process / filter"]
    B --> C{"Chunk full or end of input?"}
    C -- "No" --> A
    C -- "Yes" --> D["Write chunk"]
    D --> E["Commit transaction"]
    E --> F{"More data?"}
    F -- "Yes" --> A
    F -- "No" --> G["End Step"]
```

A measurement wrapping only `write()` **does not necessarily include the commit**. With JDBC batching, time may be spent inside the `write` call; with JPA or deferred writes, flushing and committing may happen afterward. For this reason, also measure chunk/transaction duration and monitor the database directly.

## 2. Metrics to Collect

| Category | Metric | Interpretation and Notes |
| --- | --- | --- |
| Full Step | `step_wall_time` = end time − start time | Actual elapsed time operators wait for; used to evaluate the final outcome. |
| Read | Total duration and call count of `read()`, average, p95/p99 | May include waiting on DB, network, file, cache, and the final `null` return. |
| Process | Total duration and call count of `process()`, average, p95/p99 | Identifies CPU-bound work, external APIs, or expensive synchronous operations. |
| Write | Total duration and call count of `write(chunk)`, average, p95/p99 | Measured **per chunk**; must be paired with chunk size and written item count. |
| Chunk/transaction | Chunk time, commit, rollback, commit/rollback counts | Identifies transaction overhead, lock waits, flushes, and retries. |
| Progress | `readCount`, `filterCount`, `writeCount`, per-phase skip counts | Compares input, filtered data, and output; these counts do not replace actual callback invocation counters. |
| Infrastructure | CPU, heap/GC, disk I/O, DB latency, DB pool, connection wait, thread pool | Separates resource contention from business logic bottlenecks. |

For each phase, record **count, total time, average, p95/p99, and errors** when investigating latency. For the Step, always record **wall-clock time**, total successfully read/written items, and throughput:

- **Effective read rate:** `readCount / step_wall_seconds` (items/s).
- **Output generation rate:** `writeCount / step_wall_seconds` (items/s).
- **Average write callback duration/chunk:** `total_write_callback_time / write_invocations`.
- **Reference write cost/item:** `total_write_callback_time / items_passed_to_writer`; this metric must be analyzed alongside errors, retries, and chunk size.

Note: `readCount`/`writeCount` are progress counters maintained by Spring Batch; when retries or rollbacks occur, they do not necessarily match the **invocation counts** of `read()`/`write()` recorded by your timers. Do not use `writeCount` as the denominator for total duration across *all write attempts* without accounting for that discrepancy.

### Why Can the Sum of Phase Durations Exceed Step Duration?

In an ideal sequential execution, it roughly approximates:

```text
T_step ≈ T_read + T_process + T_write + T_transaction + T_framework/other
```

When multiple threads or partitions run concurrently, timers accumulate **each callback's duration across all threads**. For example, 4 threads running together for 10 seconds can record a total `process_time` of roughly 40 seconds, even though wall-clock time is only 10 seconds. In that situation, never interpret cumulative timer totals as a "percentage of Step time" or sum per-thread p95s to get the Step's p95. Present results from three perspectives: **wall time**, **cumulative service time**, and **resource utilization**.

## 3. Measuring the Three Phases with Micrometer

Modern Spring Batch versions include observability/Micrometer integration; metric names and granularity can vary by version, configuration, and exporter. First inspect which meters actually appear in your application. When you need a consistent convention per callback, you can wrap the reader, processor, and writer with custom timers.

The Java example below uses `MeterRegistry` and `Timer`. Reader and writer are typed as `ItemStreamReader`/`ItemStreamWriter` to **forward `open/update/close`**, which is critical for stateful readers and restartability.

```java
import io.micrometer.core.instrument.Timer;
import org.springframework.batch.item.Chunk;
import org.springframework.batch.item.ExecutionContext;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.ItemStreamReader;
import org.springframework.batch.item.ItemStreamWriter;

import java.util.concurrent.TimeUnit;

public final class PhaseTimers {
    private PhaseTimers() {}

    public static <T> ItemStreamReader<T> reader(
            ItemStreamReader<T> delegate, Timer timer) {
        return new ItemStreamReader<>() {
            @Override
            public T read() throws Exception {
                long start = System.nanoTime();
                try {
                    return delegate.read();
                } finally {
                    timer.record(
                        System.nanoTime() - start, TimeUnit.NANOSECONDS);
                }
            }

            @Override
            public void open(ExecutionContext context) {
                delegate.open(context);
            }

            @Override
            public void update(ExecutionContext context) {
                delegate.update(context);
            }

            @Override
            public void close() {
                delegate.close();
            }
        };
    }

    public static <I, O> ItemProcessor<I, O> processor(
            ItemProcessor<I, O> delegate, Timer timer) {
        return item -> {
            long start = System.nanoTime();
            try {
                return delegate.process(item);
            } finally {
                timer.record(
                    System.nanoTime() - start, TimeUnit.NANOSECONDS);
            }
        };
    }

    public static <T> ItemStreamWriter<T> writer(
            ItemStreamWriter<T> delegate, Timer timer) {
        return new ItemStreamWriter<>() {
            @Override
            public void write(Chunk<? extends T> items) throws Exception {
                long start = System.nanoTime();
                try {
                    delegate.write(items);
                } finally {
                    timer.record(
                        System.nanoTime() - start, TimeUnit.NANOSECONDS);
                }
            }

            @Override
            public void open(ExecutionContext context) {
                delegate.open(context);
            }

            @Override
            public void update(ExecutionContext context) {
                delegate.update(context);
            }

            @Override
            public void close() {
                delegate.close();
            }
        };
    }
}
```

When wiring these components into `StepBuilder`, use one dedicated meter per phase:

```java
var timedReader = PhaseTimers.reader(
    rawReader,
    registry.timer("batch.phase.duration",
        "step", "loadOrders", "phase", "read"));

var timedProcessor = PhaseTimers.processor(
    rawProcessor,
    registry.timer("batch.phase.duration",
        "step", "loadOrders", "phase", "process"));

var timedWriter = PhaseTimers.writer(
    rawWriter,
    registry.timer("batch.phase.duration",
        "step", "loadOrders", "phase", "write"));

// Pass timedReader, timedProcessor, and timedWriter into StepBuilder.
// rawReader/rawWriter are pre-existing ItemStream delegates.
```

**How to read this instrumentation:**

- The `read` timer records one sample per invocation, including EOF and invocations that throw exceptions.
- The `process` timer records one sample per item passed to the processor, including filtered items and failed calls.
- The `write` timer records one sample **for the entire chunk**, including failed writes. To determine cost/item, also record chunk size, write attempt count, or items passed to the writer.
- The `finally` block captures both successful and failed callbacks. Track exceptions/skips/retries separately to explain latency spikes.
- The timer uses `System.nanoTime()` to measure elapsed duration; never use `currentTimeMillis()` for callback latency.

This example prioritizes clarity. If the delegate implements additional interfaces such as `StepExecutionListener` or implicitly registered lifecycle callbacks, **register those listeners explicitly** when wrapping the component. If the reader/writer does not implement `ItemStream`, use a wrapper matching `ItemReader`/`ItemWriter`. If you want true database read time, add metrics at the JDBC driver, connection pool, or data source: timing `read()` does not guarantee a 1-to-1 match with SQL queries.

**Keep tag cardinality low:** use `step`, `phase`, `job_type`, or a stable data-source type code. Avoid attaching `jobExecutionId`, `userId`, unique file paths, or individual partition IDs as tags on every meter; keep those identifiers in controlled logs or traces instead.

## 4. Correlating Timers with StepExecution Metrics

Timers explain **execution cost**, while `StepExecution` explains **progress and outcomes**. At Step completion (for example in `StepExecutionListener.afterStep`), record at least:

```text
step, executionId, status, startTime, endTime
readCount, writeCount, filterCount
readSkipCount, processSkipCount, writeSkipCount
commitCount, rollbackCount
```

Then join these with meter totals/percentiles by `step` and with system metrics over the same execution window. To compare across runs, also record input volume, chunk size, concurrency settings, connection pool settings, and code version. Never infer "the writer ran 100,000 times" from `writeCount = 100,000`: that is the item count, whereas the writer may have been called only about 100 times if the chunk size is 1,000.

When a Step is restarted, distinguish the **current Step execution attempt** from the **entire logical job**. Data committed in prior attempts, retries in the current attempt, and downtime between restarts are separate quantities. In operations, track both per-attempt throughput and total end-to-end completion time for the full workload.

## 5. Designing Comparable Measurements

A useful benchmark keeps the dataset and environment stable, then **changes one variable at a time**.

1. **Define the target:** for example, 2 million rows, completed under 15 minutes, write errors safely retried, no duplicate records on restart.
2. **Lock the workload:** row count, record size distribution, filter ratio, processor complexity, index state, and existing DB volume. Use a dataset large enough to represent reality.
3. **Run the baseline:** start with a sequential Step at a specific chunk size; record throughput, wall-clock time, three-phase timers, commit/rollback counts, CPU, GC, network/disk, DB, and pool metrics.
4. **Repeat runs:** include a warm-up run and multiple representative runs; distinguish warm vs. cold cache, connection pool state, and first-run vs. steady-state differences. Pay special attention to p95/p99 when external services have variable latency.
5. **Diagnose and change one variable:** adjust chunk size, SQL/DB batching, processing algorithm, or concurrency; re-run on an equivalent workload and compare speed alongside errors and resource usage.
6. **Verify operational conditions:** deliberately inject a mid-run failure, retry/restart, and rollback; verify final data correctness, no lost/duplicated records, and that metrics are not misinterpreted due to retries.

A faster run with fewer records, an emptier database, or missing data validation is **not** proof of throughput improvement.

## 6. Interpreting Results to Identify the Bottleneck

| Symptom | Causes to Check First | Suitable Experiment |
| --- | --- | --- |
| `read` takes high time, CPU idle | Slow query, fetch size, N+1 queries, network latency, reading files on slow storage | EXPLAIN/query plan, indexes, fetch size, source throughput, connection wait |
| `process` high, CPU saturated | Expensive algorithm, heavy parsing/transformation, GC; or processor calls a synchronous API | CPU profile, allocation/GC, measure API latency, optimize algorithm before adding threads |
| `write` high, DB CPU/I/O/locks saturated | Row-by-row inserts/updates, missing JDBC batching, index/lock contention, oversized transactions | JDBC batching, inspect locks/transaction log, tune chunk size, bulk load where appropriate |
| `write` high but DB idle; pool waiting long | Undersized connection pool or threads holding connections too long | Measure active/pending pool counts, connection wait time, compare pool size against concurrency |
| Sum of three phases is small yet Step is slow | Commit/rollback, GC, checkpoints, framework overhead, thread waiting, initialization, or work outside callbacks | Time chunks/transactions, capture thread dumps, check GC, trace, time stream open/close |
| Adding threads does not raise throughput; p99 worsens | Saturation, lock contention, connection pool, GC pressure, exhausted source/target capacity | Plot throughput vs. concurrency, inspect DB and queues/pools; reduce or cap concurrency |

A bottleneck must be confirmed by **at least two corroborating signals**: latency in the corresponding phase plus resource or downstream evidence. For example, a high timer reading alone is insufficient to conclude "CPU processing is slow" if most time inside the processor is spent waiting on HTTP.

### Analysis Example

Suppose a Step imports **120,000** orders sequentially, with no retries/skips/filters, yielding the following measurements:

| Component | Duration |
| --- | ---: |
| Reading all items | 45 seconds |
| Processing all items | 30 seconds |
| Writing all chunks | 180 seconds |
| Commits and overhead outside callbacks | 25 seconds |
| **Total wall-clock time** | **280 seconds** |

Actual throughput ≈ **429 items/s**. The write phase accounts for **180/280 ≈ 64.3%** of total time in this *sequential* example, so prioritize inspecting JDBC batching, lock waits, indexes, chunk size, and database load. Immediately adding threads may worsen write contention.

In an illustrative calculation, if write improvements cut that phase from 180 down to 90 seconds and everything else truly stays constant, the Step drops to around **190 seconds**, reaching **632 items/s**, or roughly **1.47x** faster. This is an **estimate**, not a guaranteed forecast: once writing is optimized, the bottleneck may shift to reading or processing. You must benchmark again.

## 7. From Measurements to a Scaling Strategy

The goal of the *Spring Batch Scaling Operations* module is to scale large data workloads using a strategy matched to the bottleneck while preserving thread safety, retry/restart behavior, and operational reliability. Three-phase timing provides the evidence base for that decision:

| Strategy | When Worth Trying | Must Verify |
| --- | --- | --- |
| **Optimize sequential Step** | SQL, batching, chunk size, or algorithm is the primary cause | Throughput, commit cost, RAM usage, lock duration, restart |
| **Multi-threaded step** | Independent work with spare CPU/I/O capacity; data can be read/written safely from multiple threads | Whether reader/writer are thread-safe; state/checkpoints; processing order; whether pool and DB handle added load |
| **Parallel steps** | Multiple independent work streams with minimal data dependencies | Shared resource contention, termination conditions, and outcome when another Step fails |
| **Partitioning (local or remote)** | Dataset can be split into non-overlapping, load-balanced partitions | Data range per partition, per-partition restart, skew, worker count, idempotency |
| **Remote chunking / distributed model** | Processing/writing must scale out to other nodes, and messaging overhead is acceptable | Broker, delivery semantics, duplicate messages, retry mechanism, correlation, and per-node observability |

**Increase concurrency only after confirming the source and target have remaining capacity.** For example, a CPU-bound processing Step can benefit from multiple cores, whereas a write-bound workload limited by the database will not scale linearly even if bumped to 16 threads.

When running parallel or partitioned executions, report total throughput, per-phase p95, duration skew across partitions, pool waits, and resource saturation together. One partition handling 80% of the data can dictate total completion time even while other partitions sit idle.

In a multi-threaded step, some stateful readers are unsafe under concurrent calls. Wrapping `read()` in a synchronized adapter can guard access but turns reading into a sequential choke point, while also requiring careful restartability verification. Partitioning with non-overlapping data ranges is usually easier to reason about for reader state and recovery, if the data allows it.

## 8. Considering Retries, Restarts, and Data Correctness

Performance optimization must go hand-in-hand with correctness:

- **Retry:** an item/chunk can pass through callbacks multiple times; timers measure every attempt, while Step counts reflect progress per Spring Batch's rules. Also track retry counts, exceptions by type, and backoff duration to distinguish slow processing from repeated failures.
- **Rollback:** a returning writer does not mean the transaction has committed. Monitor `rollbackCount`, commit latency, and actual persisted counts in the target system.
- **Restart:** stateful readers must persist `ExecutionContext` properly; do not break the `open/update/close` lifecycle when adding decorators. With multithreading, re-verify checkpoint and item-ordering assumptions.
- **Idempotency:** for retries, remote chunking, or worker failures, design writes around business keys, upserts, or proper deduplication mechanisms. Never assume exactly-once semantics just because a Step reports COMPLETED.
- **Timeouts and backpressure:** bound DB connections, concurrent API requests, and queued chunks; speeding up the reader indefinitely can push pressure onto the writer.

When comparing two configurations, only accept an improvement if output record counts, business reconciliation totals, error status, and restart behavior still meet requirements.

## 9. Benchmark Report Template

Each measurement run should produce a result record using consistent units and conventions:

```text
job=importOrders; step=loadOrders
data_size=2_000_000; filtered=0
chunk_size=500; concurrency=4; partitions=1
step_wall_seconds=...
read_count=...; write_count=...; filter_count=...
commit_count=...; rollback_count=...
read_calls=...; process_calls=...; write_calls=...
read_total_seconds=...; read_p95_ms=...
process_total_seconds=...; process_p95_ms=...
write_total_seconds=...; write_p95_ms_per_chunk=...
throughput_output_items_per_second=...
cpu_utilization=...; gc_pause=...
db_pool_active=...; db_pool_pending=...
db_wait_or_lock_latency=...
failure_and_restart_result=...
```

Explicitly note that **total callback time is cumulative across threads**, write p95 is measured **per chunk**, and throughput is based on **wall-clock time**. Attach exporter metrics, logs/traces, and dashboards from the same time window so others can verify the numbers.

## 10. Self-Check Questions

1. Why does `write()` usually have far fewer invocations than `read()`, even though both phases process the same item volume?
2. An 8-thread Step records a total `process_time` of 800 seconds yet finishes in 150 seconds. Is this contradictory?
3. The `write` phase is slow: how do you distinguish slow queries/locks from waiting on the connection pool?
4. In a job with rollbacks and retries, why do `writeCount` and writer invocation count not necessarily match?
5. When should you optimize JDBC batching before partitioning? When does partitioning provide cleaner state/restart guarantees than a multi-threaded step?
6. Is a configuration that is 30% faster but writes duplicates on restart considered successful? Why or why not?

**Key takeaway:** base scaling decisions on **wall-clock throughput + phase durations + resource signals + correctness under failure**. Measure first, isolate the bottleneck, change one variable, and re-measure on the same workload.
