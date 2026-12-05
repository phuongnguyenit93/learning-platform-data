# Per-Step Latency in Spring Batch: Measuring Properly, Finding the Critical Path, and Optimizing Throughput

A batch job processes 4 million records in 40 minutes. The dashboard shows `readCount` rising steadily, worker CPU sits at just 45%, and `JobExecution` remains `STARTED`. Is the problem a slow reader, a processor waiting on an API, a writer blocked by database locks, metadata commit overhead, or an unusually slow final partition? **You cannot answer that from total job duration and thread count alone.**

**Per-step latency** is the time spent completing a unit of work across different levels: an entire `StepExecution`, each chunk, the `read/process/write` phases, transaction commits, connection acquisition waits, queue/broker waits, and retries. Placing these measurements side by side reveals *which step lies on the critical path*, where delay originates, and whether raising concurrency will still help.

This lesson belongs to the **Throughput** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. Its scope covers Spring Batch 5.x: chunk-oriented processing, multi-threaded steps, parallel steps, partitioning, remote partitioning, remote chunking, retry/restart, and operations. The goal is increasing **committed business items per second** while preserving thread safety, checkpoints, idempotency, and realistic deadlines.

## 1. What Is the Latency of a `StepExecution`?

At the metadata level, a `StepExecution` records start and end timestamps. We typically take:

\[
T_{\mathrm{step}}=
t_{\mathrm{end}}-t_{\mathrm{start}}
\]

For a completed step, `T_step` represents the **wall-clock elapsed time** of that step execution—not the sum of worker CPU time. It can include reading, processing, writing, transactions, listeners, lock waits, or remote worker execution.

Essential distinctions:

| Concept | Unit | Scope |
| --- | --- | --- |
| **Job elapsed time** | seconds/minutes | From job start to completion across the measured boundary |
| **Step elapsed time** | seconds/minutes | One specific `StepExecution` |
| **Chunk duration** | ms/seconds | One chunk cycle, usually tied to a transaction and checkpoint |
| **Item read latency** | µs/ms | One `ItemReader.read()` invocation |
| **Item process latency** | ms/seconds | One `ItemProcessor.process(item)` invocation |
| **Writer call latency** | ms/seconds | One `ItemWriter.write(Chunk)` invocation, not necessarily per item |
| **Commit latency** | ms/seconds | Transaction commit, potentially including WAL/network/locks |
| **Queue/broker waiting time** | ms/seconds/minutes | Work waiting before a worker picks it up |
| **End-to-end item latency** | ms/seconds/minutes | From item acceptance until durable outcome, when correlation exists |

**Do not sum** 100 item latencies and claim that is the step duration when items run in parallel. Total worker-time and wall-clock elapsed time can differ dramatically.

## 2. How Does Latency Differ from Throughput?

**Latency** measures how long it takes to complete one unit of work; **throughput** measures how many units complete per second. The two are related but not interchangeable.

In an ideal model with `C` concurrent operations and average service latency `L` seconds/operation:

\[
R_{\mathrm{ideal}}\approx\frac{C}{L}
\]

If each API call takes 200 ms and 10 requests run concurrently:

\[
R_{\mathrm{ideal}}\approx\frac{10}{0.2}=50\text{ calls/s}
\]

When the API slows to 500 ms, the same 10 slots yield only about 20 calls/s. Raising workers to 30 can raise throughput **if the API tolerates that concurrency**, yet it can also trigger HTTP 429s, lock waits, connection pool exhaustion, and worse P99 latency.

For batch workloads, throughput should use:

\[
R_{\mathrm{committed}}=
\frac{\Delta\,\text{business items committed}}
{\Delta t}
\]

Do not rely solely on `readCount / job duration` when many items are filtered/skipped, chunks roll back, or external outputs are not synchronized with metadata.

## 3. Do Not Confuse Three Meanings of "Step" Time

The phrase "per-step latency" is often interpreted in three different ways:

1. **Steps in a job graph:** `loadCustomersStep`, `enrichCustomersStep`, `writeSummaryStep`.
2. **Phases inside a chunk step:** `read()`, `process()`, `write()`, followed by commit/checkpoint.
3. **Stages in a distributed pipeline:** manager reads and dispatches, broker delivers, worker waits/computes/writes, sends reply, manager acknowledges.

You need an observation model covering all three:

```mermaid
flowchart TD
    J["JobExecution elapsed"] --> S1["Step A: read/staging"]
    J --> S2["Step B: enrich"]
    J --> S3["Step C: aggregate"]
    S2 --> R["Reader calls"]
    S2 --> P["Processor calls / remote API"]
    S2 --> W["Writer calls / DB"]
    S2 --> T["Chunk transaction + checkpoint"]
    S2 --> Q["Queue/pool/partition wait"]
```

This diagram shows an observation hierarchy—**it does not imply the three steps always run sequentially** or that phase latencies sum to step duration. With parallel steps, step durations overlap; with multi-threaded chunks, phases execute concurrently.

## 4. Reliable Data Sources: `JobRepository` and Instrumentation

Three complementary measurement layers exist:

| Source | What It Measures Well | What It Does Not Directly Measure |
| --- | --- | --- |
| `JobRepository` (`JobExecution`/`StepExecution`) | Status, start/end, read/write/skip/commit/rollback counts, checkpoints | Latency of individual read/process/write calls or queue wait |
| Micrometer/Observation, listeners, decorators | Timers/latency histograms by step type, phase, and outcome | Full SQL/DB lock time if the boundary excludes commit |
| Client/DB/broker tracing | Hikari checkout, HTTP requests, SQL statements, broker lag | Does not by itself prove exactly-once business output |

A production dashboard should display **`StepExecution` elapsed time** alongside **`read/process/write` histograms**, **connection waits**, **DB lock waits**, and **committed throughput**. Relying on a single source invites misdiagnosis.

**Key distinction:** `StepExecution.getReadCount()` and `getWriteCount()` are Spring Batch lifecycle counters, **not raw method invocation counters across all retry/rollback paths**. To count actual HTTP/JDBC attempts, instrument at the adapter or client.

## 5. How to Read `StepExecution` Start and End Times

With a JDBC repository, the metadata schema typically includes `BATCH_JOB_EXECUTION` and `BATCH_STEP_EXECUTION`. A PostgreSQL query summarizing latency of **completed** steps:

```sql
SELECT
    se.JOB_EXECUTION_ID,
    se.STEP_EXECUTION_ID,
    se.STEP_NAME,
    se.STATUS,
    se.START_TIME,
    se.END_TIME,
    ROUND(
        EXTRACT(EPOCH FROM (se.END_TIME - se.START_TIME))::numeric
        * 1000, 2
    ) AS elapsed_ms,
    se.READ_COUNT,
    se.WRITE_COUNT,
    se.COMMIT_COUNT,
    se.ROLLBACK_COUNT
FROM BATCH_STEP_EXECUTION AS se
WHERE se.JOB_EXECUTION_ID = :jobExecutionId
  AND se.START_TIME IS NOT NULL
  AND se.END_TIME IS NOT NULL
ORDER BY elapsed_ms DESC;
```

How to read this properly:

- `END_TIME IS NULL` may mean the step **has not finished or metadata failed to write an end time**, not zero latency.
- A restarted step can have **multiple `StepExecution`s across different `JobExecution`s**. Never merge them into one execution and treat that as the current run's duration.
- Start/end span belongs to **step lifecycle boundaries**. It may exclude scheduling/queue wait before the step actually began.
- If your metadata DB uses a different schema/prefix or is not PostgreSQL, adapt SQL and time functions accordingly.
- Metadata timestamps follow DB/clock/timezone semantics; for short in-process latencies, **use a monotonic clock** instead of subtracting two `Instant.now()` values.

### Measuring Still-Running Steps

For steps currently `STARTED`, you can compute current age relative to DB time, which is **elapsed-so-far**, not final duration. A `StepExecution` with an old `LAST_UPDATED` timestamp is not necessarily stuck inside the repository: a chunk might spend minutes waiting on an API or the worker might have crashed; inspect logs, active threads, and transactions.

## 6. Measuring a Job Graph Properly: Critical Path, Not Summing All Step Durations

Suppose a job has three flows:

- Flow A: `readOrders` (4 minutes) → `enrichOrders` (12 minutes).
- Flow B: `fetchAccounts` (8 minutes) runs **in parallel** with Flow A.
- Once both flows finish, `aggregate` (5 minutes) begins.

Excluding overhead, ideal job duration is:

\[
T_{\mathrm{job}}\approx
\max(4+12,\ 8)+5
=21\text{ minutes}
\]

Not `4+12+8+5=29` minutes. The **critical path** is `readOrders → enrichOrders → aggregate`; speeding up `fetchAccounts` from 8 to 4 minutes **may not shorten the job at all**.

```mermaid
flowchart LR
    START["Start"] --> A["readOrders: 4 min"]
    A --> B["enrichOrders: 12 min"]
    START --> C["fetchAccounts: 8 min"]
    B --> JOIN["Join"]
    C --> JOIN
    JOIN --> D["aggregate: 5 min"]
    D --> END["Job done"]
```

In practice, startup, schedulers, DB connections, `JobRepository`, listeners, and lock waits add overhead. Yet the rule stands: **optimize steps on the critical path first**, rather than automatically chasing the second-longest step.

## 7. Comparing Two Clocks: Wall-Clock Time vs. CPU Time

A processor calling an API may take 500 ms wall-clock while consuming only 15 ms of CPU to serialize the request and parse the response. Looking only at a CPU profiler makes the processor appear "lightweight," even though the worker thread blocks for **500 ms wall-clock**.

| Measurement | What It Reflects | Example Use |
| --- | --- | --- |
| Wall-clock monotonic elapsed | Total time until an operation finishes, including waits | `read/process/write` latency analysis, SLAs |
| Thread CPU time | Actual CPU consumed by the thread (when runtime supports it) | Separating CPU-bound work from I/O blocking |
| Allocation/GC | Object allocation and garbage collection cost | Processors building large DTOs, serialization |
| JDBC transaction duration | Time a transaction holds resources | DB lock contention, pool starvation |
| Queue age | Time items/requests wait before processing | Executor/broker backpressure |

**When optimizing:** If a step is I/O-bound, adding CPU rarely helps. If a processor is CPU-bound, raising threads beyond core count can worsen context switching and GC. Measure CPU, wall-clock, and downstream latencies before choosing how to scale.

## 8. Which Built-In Metrics Does Spring Batch 5.x Provide?

Spring Batch provides monitoring/metrics hooks for jobs, steps, and chunks via Micrometer/Observation integration depending on version and configuration. Metrics under `spring.batch.*` can report job/step durations and selected read/process/write/chunk operations.

**Do not assume** metric names, tags, and coverage are identical across Spring Batch 5.0, 5.2, Boot 3.x, and different exporters. You should:

1. Enable Micrometer/Actuator infrastructure appropriate for your deployment.
2. Run a small `JobExecution` through your steps.
3. Inspect the **actual emitted metrics** (names, units, tags, timer counts).
4. Verify whether timers wrap the entire step or only single-phase callbacks.
5. Verify histogram/percentile export if cluster-wide P95/P99 is needed.
6. Instrument gateways/DBs/brokers separately where built-in metrics do not reach.

Example Actuator inspection checklist (paths depend on security settings):

```text
GET /actuator/metrics
GET /actuator/metrics/<metric-name-found-at-runtime>
GET /actuator/prometheus
```

Never expose Actuator metrics endpoints publicly on the Internet. They can reveal job/step names, statuses, and operational data; enforce authentication/authorization and keep sensitive business IDs out of metric tags.

## 9. Custom `StepExecution` Timer with a Monotonic Clock

When you need a dedicated timer for a step type, use `StepExecutionListener` with `System.nanoTime()`. In this example, the listener is **step-scoped** so a single instance does not hold shared mutable `startNanos` across concurrent `StepExecution`s.

```java
import java.util.concurrent.TimeUnit;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.batch.core.ExitStatus;
import org.springframework.batch.core.StepExecution;
import org.springframework.batch.core.StepExecutionListener;
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.stereotype.Component;

@Component
@StepScope
public class StepWallTimeListener implements StepExecutionListener {

    private final MeterRegistry metrics;
    private long startNanos;

    public StepWallTimeListener(MeterRegistry metrics) {
        this.metrics = metrics;
    }

    @Override
    public void beforeStep(StepExecution stepExecution) {
        startNanos = System.nanoTime();
    }

    @Override
    public ExitStatus afterStep(StepExecution stepExecution) {
        long elapsed = System.nanoTime() - startNanos;

        Timer.builder("batch.custom.step.elapsed")
                .description("Step listener wall-clock elapsed")
                .tag("step_type", "enrichWorkerStep")
                .tag("status", stepExecution.getStatus().name())
                .register(metrics)
                .record(elapsed, TimeUnit.NANOSECONDS);

        return null; // Do not alter Spring Batch ExitStatus.
    }
}
```

**Metric boundaries:**

- This timer measures from `beforeStep` to `afterStep`; **it does not guarantee coverage of full framework setup or the final metadata persist**.
- If the JVM is killed before `afterStep`, the sample is **never recorded**; `JobRepository` and external monitoring remain essential to spot unfinished executions.
- `@StepScope` creates an instance bound to the `StepExecution`, preventing a singleton `startNanos` field from being overwritten across partitions. Be sure to register the listener on the step actually running.
- Keep `step_type` fixed per step kind rather than adding `StepExecutionId` or unbounded partition numbers.
- Emitting metrics must never throw exceptions that fail the job. Configure and test your registry/exporter properly.
- A step-level elapsed timer does not reveal whether reader, processor, or writer caused the slowdown—which is why per-phase timers come next.

## 10. Instrumenting Phases via an `ItemReader` Decorator

To measure read latency, **wrap the reader** rather than duplicating its implementation. For stateful readers, the wrapper must forward `ItemStream.open/update/close` so Spring Batch still persists checkpoints.

```java
import java.util.concurrent.TimeUnit;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.batch.item.ExecutionContext;
import org.springframework.batch.item.ItemStreamReader;

public final class TimedReader<T> implements ItemStreamReader<T> {

    private final ItemStreamReader<T> delegate;
    private final Timer timer;

    public TimedReader(ItemStreamReader<T> delegate, MeterRegistry metrics) {
        this.delegate = delegate;
        this.timer = Timer.builder("batch.custom.phase.duration")
                .tag("phase", "read")
                .tag("step_type", "enrichWorkerStep")
                .register(metrics);
    }

    @Override
    public T read() throws Exception {
        long start = System.nanoTime();
        try {
            return delegate.read();
        } finally {
            timer.record(System.nanoTime() - start, TimeUnit.NANOSECONDS);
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
}
```

**Limitations to keep in mind:**

1. `read()` returns `null` at end-of-input; this timer records that EOF call as well.
2. Retries, rollbacks, or custom readers can make raw `read()` invocation counts differ from `StepExecution.readCount`.
3. Forwarding lifecycle methods **does not make the delegate thread-safe**. If the delegate holds a mutable cursor, use `@StepScope`/per-partition instances or proper synchronization.
4. If a reader implements only `ItemReader` rather than `ItemStreamReader`, use a wrapper matching its contract rather than casting blindly.
5. Timing around the method captures internal I/O and blocking inside the reader, not wait time before a thread invokes `read()`.

## 11. Instrumenting Processor and Writer with the Right Units

In Spring Batch 5.x, the processor receives a single item while the writer receives **a `Chunk<? extends T>`**. Hence writer latency is **per call / per chunk**, not automatically per item.

```java
import java.util.concurrent.TimeUnit;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.batch.item.Chunk;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.ItemWriter;

public final class TimedProcessor<I, O> implements ItemProcessor<I, O> {
    private final ItemProcessor<I, O> delegate;
    private final Timer timer;

    public TimedProcessor(
            ItemProcessor<I, O> delegate, MeterRegistry metrics) {
        this.delegate = delegate;
        this.timer = Timer.builder("batch.custom.phase.duration")
                .tag("phase", "process")
                .tag("step_type", "enrichWorkerStep")
                .register(metrics);
    }

    @Override
    public O process(I item) throws Exception {
        long start = System.nanoTime();
        try {
            return delegate.process(item);
        } finally {
            timer.record(System.nanoTime() - start, TimeUnit.NANOSECONDS);
        }
    }
}

public final class TimedWriter<T> implements ItemWriter<T> {
    private final ItemWriter<T> delegate;
    private final Timer timer;

    public TimedWriter(ItemWriter<T> delegate, MeterRegistry metrics) {
        this.delegate = delegate;
        this.timer = Timer.builder("batch.custom.phase.duration")
                .tag("phase", "write")
                .tag("step_type", "enrichWorkerStep")
                .register(metrics);
    }

    @Override
    public void write(Chunk<? extends T> chunk) throws Exception {
        long start = System.nanoTime();
        try {
            delegate.write(chunk);
        } finally {
            timer.record(System.nanoTime() - start, TimeUnit.NANOSECONDS);
        }
    }
}
```

This is a **wall-clock timer** covering both successes and failures so tail latency of failing attempts is never hidden. To track error rates, add a dedicated counter or split timers by `outcome=success/error` while keeping tag cardinality bounded.

**Never divide P95 writer call duration by chunk size and call it P95/item**: dividing percentiles is statistically invalid. You can compute *mean milliseconds/item* over the same window by dividing total duration by items actually written—clearly labeled as a mean—since per-item writer latency is unobservable when the writer API only accepts chunks without deeper instrumentation.

If an `ItemProcessor` returns `null` to filter an item, the timer still records that call. If the processor retries 3 times, the timer records 3 attempts for one business item.

## 12. Wiring the Decorators into `StepBuilder`

Example Spring Batch 5.x chunk step; `InvoiceInput`, `InvoiceOutput`, and delegate beans are business components provided by your application.

```java
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.ItemStreamReader;
import org.springframework.batch.item.ItemWriter;
import org.springframework.context.annotation.Bean;
import org.springframework.transaction.PlatformTransactionManager;

@Bean
public Step enrichWorkerStep(
        JobRepository jobRepository,
        PlatformTransactionManager businessTransactionManager,
        ItemStreamReader<InvoiceInput> invoiceReader,
        ItemProcessor<InvoiceInput, InvoiceOutput> invoiceProcessor,
        ItemWriter<InvoiceOutput> invoiceWriter,
        MeterRegistry metrics,
        StepWallTimeListener stepWallTimeListener) {

    return new StepBuilder("enrichWorkerStep", jobRepository)
            .<InvoiceInput, InvoiceOutput>chunk(
                    200, businessTransactionManager)
            .reader(new TimedReader<>(invoiceReader, metrics))
            .processor(new TimedProcessor<>(invoiceProcessor, metrics))
            .writer(new TimedWriter<>(invoiceWriter, metrics))
            .listener(stepWallTimeListener)
            .build();
}
```

Production notes:

- Stateful readers used in partitioning should be `@StepScope` delegates with fixed context ranges/files; never inject a shared mutable instance across all partitions.
- Because the decorators hold no per-item mutable state, they are straightforward; **delegate thread safety** remains a separate requirement.
- If the writer also implements `ItemStream` or `ItemStreamReader/Writer`, a plain `ItemWriter` wrapper **does not forward `open/update/close`**. Implement/forward `ItemStream` or register the stream explicitly per Spring Batch semantics—otherwise restarts break. The snippet above assumes the writer **does not require** `ItemStream` lifecycle callbacks.
- Likewise, if a processor/writer is also a listener or has custom lifecycle hooks, wrapping can hide callback interfaces; register listeners/streams explicitly or use an appropriate adapter.
- If a delegate is a scoped proxy, test that lifecycle initialization genuinely runs per `StepExecution`.
- Toggle metrics via configuration; never lose checkpoints because of an instrumentation change.
- Test callbacks when a step ends `FAILED` and across multiple partitions to confirm timers and tags emit properly.

## 13. Measuring Chunk Duration and Rollbacks with `ChunkListener`

Individual items may be fast while **chunks remain slow** due to writer flushing, DB commits, checkpoints, or lock waits. To measure the chunk lifecycle window, use `ChunkListener` while understanding its exact boundaries.

In Spring Batch 5.x, `ChunkListener.beforeChunk` fires right as the chunk is about to be processed inside the transaction, `afterChunk` fires when the chunk succeeds, and `afterChunkError` fires on chunk failure. Scope can include work outside `read/process/write` depending on framework flow and transaction handling.

Thread-local timer pattern for multi-threaded chunk steps:

```java
import java.util.concurrent.TimeUnit;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.batch.core.ChunkListener;
import org.springframework.batch.core.scope.context.ChunkContext;

public final class ChunkWallTimeListener implements ChunkListener {

    private final ThreadLocal<Long> started = new ThreadLocal<>();
    private final Timer success;
    private final Timer error;

    public ChunkWallTimeListener(MeterRegistry metrics) {
        success = Timer.builder("batch.custom.chunk.duration")
                .tag("outcome", "success")
                .register(metrics);
        error = Timer.builder("batch.custom.chunk.duration")
                .tag("outcome", "error")
                .register(metrics);
    }

    @Override
    public void beforeChunk(ChunkContext context) {
        started.set(System.nanoTime());
    }

    @Override
    public void afterChunk(ChunkContext context) {
        stop(success);
    }

    @Override
    public void afterChunkError(ChunkContext context) {
        stop(error);
    }

    private void stop(Timer timer) {
        Long start = started.get();
        started.remove();
        if (start != null) {
            timer.record(System.nanoTime() - start, TimeUnit.NANOSECONDS);
        }
    }
}
```

**Example limitations:** `afterChunkError` fires at a specific point in the Spring Batch lifecycle; do not assume it always marks the exact instant after physical DB rollback. Callbacks may not run if the JVM is killed. `ThreadLocal` is removed to avoid leaks on pooled worker threads, though custom async/off-thread callbacks require verifying thread context. Register the listener once per step; this metric omits `StepExecution` ID tags.

**Never sum phase timers as exact chunk elapsed time:** `read/process/write` measure individual calls that may repeat on retries, and transaction setup/commit plus listeners sit outside phase timers. With parallel chunks, durations overlap.

## 14. Mapping Latency to Root Cause: Queue, Pool, SQL, CPU, or Remote API?

When `process P95` jumps from 50 ms to 700 ms, drill deeper inside:

```mermaid
flowchart TD
    A["Phase/process P95 latency rises"] --> B{"HTTP/JDBC acquisition time rising?"}
    B -->|"Yes"| C["Check pool active/pending/max + connection hold"]
    B -->|"No"| D{"Remote API/SQL P95 rising?"}
    D -->|"Yes"| E["Check upstream quota, locks, CPU, I/O, network"]
    D -->|"No"| F{"Local CPU/GC/serialization rising?"}
    F -->|"Yes"| G["Profile allocations, hot code, memory"]
    F -->|"No"| H["Inspect queues, locks, listeners, tracing boundaries"]
    C --> I["Benchmark one change at a time + reconcile output"]
    E --> I
    G --> I
    H --> I
```

Rules of thumb:

- High `Hikari acquire latency`: threads are waiting to **borrow connections**, not necessarily proof of slow SQL queries.
- High `Hikari usage duration`: connections are held too long, perhaps due to lock waits or transactions wrapping HTTP calls.
- High `HTTP request P95`: could be a slow server, slow network, or client-side queueing; separate connect, connection lease, and read times if available.
- High `DB lock waits`: adding pool connections or workers usually only adds contention.
- High `CPU/GC`: pushing threads past CPU cores or allocating large objects per item worsens P99.
- High `JobRepository write latency`: the checkpoint/metadata DB itself can become the bottleneck, especially with many small partitions.

Do not change `chunk(200)` to `chunk(2,000)` simply because processor P95 is high: chunk size will not fix per-item API latency when upstream remains slow.

## 15. Chunk-Level Accounting: Invocation Counts and Commit Overhead

Given `N` items and chunk size `C`, ideal chunk count is:

\[
M_{\mathrm{chunk}}\approx\left\lceil\frac{N}{C}\right\rceil
\]

For 2,400,000 items:

| Chunk Size | Ideal Chunk Count | Expected Impact |
| ---: | ---: | --- |
| 20 | 120,000 | Many commits/checkpoints; high overhead |
| 100 | 24,000 | Fewer transactions |
| 500 | 4,800 | Longer transactions, higher rollback cost |
| 2,000 | 1,200 | Fewer metadata writes, but memory/locks/replay cost can grow large |

For **one sequential, error-free chunk**, intuition suggests:

\[
T_{\mathrm{chunk}}\approx
\sum T_{\mathrm{read\ calls}}+
\sum T_{\mathrm{process\ calls}}+
T_{\mathrm{writer\ call}}+
T_{\mathrm{transaction/commit}}+
T_{\mathrm{other}}
\]

This is only a conceptual breakdown along transaction boundaries; timings can nest and may not all be captured in callbacks. When processors run asynchronously or steps process multiple chunks concurrently, **never sum durations across threads to estimate wall-clock time**.

**Benchmark tip:** When suspecting metadata commit overhead, run the same workload with chunk sizes 50/200/500 while measuring committed throughput, metadata SQL ops/s, DB lock waits, rollback cost, and restart correctness. Cutting commits can simultaneously raise business lock waits—measure both sides.

## 16. Analyzing Latency in Multi-Threaded Steps

In a multi-threaded step, multiple chunks within one `StepExecution` can finish out of read order. This raises four questions:

1. How many chunks are active simultaneously in the step?
2. Are `read/process/write` histograms updated safely from multiple threads?
3. Do readers or writers hold non-thread-safe mutable state?
4. When a chunk rolls back, which processor/HTTP calls get retried and drive tail latency?

Micrometer `Timer` instances are thread-safe under normal usage; **a `Timer` does not make its delegate thread-safe**. A singleton reader with an unsynchronized cursor or counter can duplicate or drop records even if P95 looks great.

**Never use a singleton `long startedAt` field** in a listener measuring a per-chunk operation across multiple threads. Concurrent threads overwrite it and record garbage durations; use `ThreadLocal` for same-thread callbacks or correlate via `ChunkContext` when the execution model requires it.

When scaling concurrency, record at least:

| Before / After | Metrics |
| --- | --- |
| Active / pending workers | `TaskExecutor` threads and queue |
| Step wall-clock | Total duration of one `StepExecution` |
| Phase P50/P95/P99 | Are processor or writer slowing down? |
| Rollbacks / retries | Does concurrency increase conflicts? |
| Data correctness | Are all unique business keys intact after restart? |
| DB / API saturation | Lock waits, 429s, Hikari pending |

If throughput rises 20% while P99 climbs 10x and rollbacks surge, the batch window can still miss its SLA when tough data arrives.

## 17. Parallel Steps: Latency Must Be Read on a Timeline

Spring Batch can execute multiple flows or steps concurrently. Consider this schedule:

| Step | Start | End | Elapsed |
| --- | --- | --- | ---: |
| `extractA` | 00:00 | 00:06 | 6 min |
| `extractB` | 00:00 | 00:09 | 9 min |
| `transformA` (depends on `extractA`) | 00:06 | 00:15 | 9 min |
| `merge` (waits for both flows) | 00:15 | 00:20 | 5 min |

The sum of the four `StepExecution` durations is `6+9+9+5=29 minutes`, yet the job finishes in roughly **20 minutes**. Even if `extractB` improves from 9 to 5 minutes, `merge` still waits for `transformA` until minute 15—the job still takes ~20 minutes.

Build a timeline or Gantt chart from actual start/end timestamps, or use distributed traces where helpful. Focus on the step that controls **when the join unblocks**. A long step off the critical path does not necessarily shorten the job when optimized.

**Note:** Two parallel flows may share an API or database; even if logically independent, running them concurrently can slow both down via resource contention. Compare solo elapsed times against concurrent elapsed times to spot hidden contention.

## 18. Partitioning: Track Max, Skew, and Stragglers—Not Just Averages

In local or remote partitioning, the manager creates multiple partition `StepExecution`s. Suppose eight partitions report:

```text
partition0:  4.5 min
partition1:  5.0 min
partition2:  5.2 min
partition3:  4.7 min
partition4:  5.1 min
partition5:  5.4 min
partition6:  5.0 min
partition7: 18.0 min  <-- straggler
```

Even with ample parallel resources, **the manager cannot finish before the slowest partition** (excluding setup/aggregation). Average partition time is about 6.6 minutes, yet total stage time is dictated by **18 minutes**.

Useful statistics to track:

- Min / median / P95 / max partition duration (with small partition counts, P95 is sensitive to sample size).
- Input item counts or bytes per partition.
- Committed throughput per partition, not just elapsed time.
- Retry/rollback counts, skipped items, and downstream failures.
- Queue wait before a worker actually begins running.
- CPU/DB/HTTP time per partition or worker.
- Max-to-median ratio to detect skew.

A slow partition does not always hold more rows: it might hit a hot business key, deadlocks, a slow remote file, or connection exhaustion. Isolate the cause before raising `gridSize`.

### Grid Size vs. Active Workers

`gridSize=32` does not guarantee 32 partitions run simultaneously. Effective concurrency depends on the local `TaskExecutor` or remote worker count, and the partitioner determines how many partitions are actually created. With a queue, a partition may sit waiting 10 minutes before its `StepExecution` starts. Thus **`StepExecution` elapsed** may omit total dispatch/queue latency.

## 19. Remote Partitioning: Measure Manager, Broker, and Workers Together

In remote partitioning, the manager creates partition metadata/requests while workers execute `StepExecution`s across separate JVMs. Each partition passes through at least these stages:

```mermaid
sequenceDiagram
    autonumber
    participant M as Manager
    participant Q as Broker
    participant W as Worker
    participant R as JobRepository
    M->>R: Create partition StepExecution
    M->>Q: Send partition request
    Note over Q: Possible queue/prefetch/worker wait
    Q-->>W: Worker receives request
    W->>R: Start / read partition context
    W->>W: Read/process/write + commit
    W->>R: Update StepExecution
    W-->>M: Reply / status
    Note over M,R: Manager aggregates and finishes
```

**Timers to distinguish:**

| Timer | Owned By | Meaning |
| --- | --- | --- |
| Dispatch-to-receive | Manager/broker/worker correlation | Queue, network, and prefetch wait |
| Receive-to-step-start | Worker runtime | Pre-step setup and resource acquisition |
| `StepExecution` elapsed | Worker + repository | Partition execution per lifecycle |
| Step-end-to-reply | Worker/broker | Reply serialization, network, and broker lag |
| All-partitions-done-to-manager-complete | Manager | Aggregation, metadata updates, and coordination |

Timestamps from different JVMs can suffer **clock skew**; subtracting wall-clock timestamps across machines requires clock synchronization and bounded accuracy. For intra-JVM latencies, use `System.nanoTime()`; for distributed tracing, use trace spans and correlation while respecting clock skew limits.

Never assume a worker with a short `StepExecution` did not sit in a queue for 5 minutes before pickup. Track broker queue age/depth, partition counts, and reply correlation together.

## 20. Remote Chunking: Is the Manager Fast or Are the Workers Fast?

Remote chunking differs from remote partitioning: **the manager reads items and sends `ChunkRequest`s**, while workers process/write chunks and send `ChunkResponse`s. Bottlenecks can sit in the manager reader, broker, worker API/DB, or manager reply handling.

```mermaid
flowchart LR
    M["Manager ItemReader"] --> C["Create / send ChunkRequest"]
    C --> Q["Broker queue"]
    Q --> W["Worker process + writer"]
    W --> RP["ChunkResponse"]
    RP --> A["Manager ack/commit/checkpoint"]
    Q -.->|Queue lag| MON["Latency metrics"]
    W -.->|Process/write P95| MON
    A -.->|Commit/checkpoint| MON
```

**Latencies to measure independently:**

- Manager read latency per item and chunk assembly time.
- Send-to-delivery time or queue age of `ChunkRequest`s.
- Worker processing time per chunk, HTTP/DB calls, and write duration.
- Reply transit/correlation/wait time and in-flight chunk count.
- Manager commit/checkpoint time and total step elapsed time.
- Redelivery counts and the duplicate-execution window when a worker commits but its reply is lost.

Standard remote chunking does not create a separate `StepExecution` per `ChunkRequest`. Looking only at the manager's `StepExecution.elapsed` can show a long duration without revealing whether worker P95 or queue age caused it.

If a reply is lost after the worker writes data, the manager may have to recover or retry per middleware semantics. **Never infer exactly-once delivery from latency metrics**; worker writers must be idempotent by operation ID.

## 21. Timer Counts Differ from Business Item Counts Under Retries and Rollbacks

Suppose a chunk holds 100 items and the processor calls an API. If item X fails twice and succeeds on the third attempt:

- The processor timer records **three calls** for X.
- `readCount` does not necessarily increment three times.
- `writeCount` is `StepExecution` metadata for items written, not raw HTTP request count.
- If the writer rolls back, multiple items may be reprocessed or rewritten depending on semantics.
- HTTP clients may also perform hidden retries, making real network requests exceed callback counts.

Therefore, track three metric categories:

| Metric | Purpose |
| --- | --- |
| Attempt-level phase timers | Latency **per invocation** of read/process/write |
| Business operation success / committed count | Measure **useful completed work** |
| Retry / rollback / exhausted counts | Explain gaps between attempts and outputs |

A **low processor P95 latency** does not mean the job is fast if every item retries five times or worker backlogs grow. Conversely, high step elapsed time does not prove individual calls are slow—it may stem from queueing or sheer item volume.

**Never swallow errors by returning `null` from a processor:** in Spring Batch, `null` means **filter the item**, not defer it for later. Mandatory records must follow proper fail, retry, or recovery paths.

## 22. Percentiles, Histograms, and the Difference Between Mean and P99

Suppose 10,000 processor calls behave as follows:

- 9,800 calls take 10 ms.
- 190 calls take 150 ms.
- 10 calls take 2,000 ms.

Mean:

\[
\bar t=\frac{9,800\times10+190\times150+10\times2,000}{10,000}
=14.65\text{ ms}
\]

Yet those 10 tail calls taking 2 seconds can turn chunks or partitions into stragglers. Under nearest-rank percentiles, P95 is still 10 ms, P99 is 150 ms, P99.9 is 150 ms, and P99.99 reaches 2,000 ms.

| Statistic | Best Used For |
| --- | --- |
| Mean | Capacity budgeting and average total cost |
| P50 | "Typical" latency |
| P95 / P99 | Catching elevated latency bands as concurrency scales |
| P99.9 / max | Rare errors, tail spikes, occasional oversized payloads |
| Histogram buckets | Aggregating properly across multiple JVMs |
| Success / error split | Separating healthy latency from failing fast or timing out |

**Never average P95s across 20 pods to compute a cluster-wide P95.** Aggregate compatible histogram buckets, or compute percentiles statistically from raw observations. Percentiles over tiny sample counts are noisy; inspect call volume and window size.

Keep metric tags low-cardinality: `step_type, phase, outcome, service`. Never attach raw item IDs, `JobExecution` IDs, or partition IDs to every time series; store those in sampled traces and controlled logs.

## 23. Setting Latency SLOs Based on the Batch Window

If a job must process `N` items within `T_max` seconds, minimum required throughput is:

\[
R_{\mathrm{required}}=\frac{N}{T_{\max}}
\]

With `N=4,200,000` and `T_max=30` minutes:

\[
R_{\mathrm{required}}=
\frac{4,200,000}{1,800}
\approx2,333.3\text{ items/s}
\]

An SLO might include:

- `enrichWorkerStep` processor P95 under **250 ms** during normal upstream operation.
- HTTP error / retry-exhausted rate below a validated threshold.
- Commit/checkpoint P95 under **100 ms** on a measurement boundary that includes real commits.
- Partition max/median ratio below a practical skew threshold.
- Zero prolonged Hikari checkout timeouts during batch hours.
- Job finishes within 30 minutes **with zero duplicate or missing records**.

These numbers are **examples for designing SLOs**, not Spring Batch defaults. For steps with very few observations, P99 alerts can be noisy; enforce minimum volume/window thresholds and combine with status and error rates.

**Prefer actionable SLOs:** "Processor P95 rising + HTTP 429 rising → lower request concurrency and check quota," rather than an unactionable alert saying "P95 increased."

## 24. Track Latency Over Time, Not Only at Job Completion

If you only inspect `END_TIME - START_TIME` after the job ends, you will miss an SLA breach building mid-run.

Dashboards should plot time series for:

1. Committed items/s by step and overall job.
2. In-flight chunks/partitions and queue age.
3. Windowed processor/writer P50/P95/P99 latency.
4. Read latency and reader/source throughput.
5. Chunk duration, rollbacks, and exhausted retries.
6. Hikari active/pending/acquire/usage; HTTP leased/pending/429s.
7. Broker backlog, oldest message age, and reply timeouts in distributed runs.
8. Job elapsed time, estimated remaining work, and remaining SLA budget.
9. DB lock waits, WAL/commit latency, and `JobRepository` update durations.
10. Output reconciliation indicators: unique business IDs, duplicates, and missing items.

**ETA estimation** can divide remaining work by recent committed throughput:

\[
T_{\mathrm{remaining}}\approx
\frac{N_{\mathrm{remaining}}}
{R_{\mathrm{committed,recent}}}
\]

However, ETA becomes unreliable if data skew, retries, or upstream throttling worsen near the end. Never rely on ETA alone to mark runs `COMPLETED` or abandon slow partitions.

## 25. Checking Timestamps and Clocks Across Nodes

In multi-JVM deployments, computing `worker_receive_time - manager_send_time` depends on **two machines' clocks**. If the manager's clock is +500 ms ahead of the worker, subtraction can turn negative even when broker delivery is healthy.

| Scenario | Appropriate Clock |
| --- | --- |
| Method elapsed within the same thread/JVM | `System.nanoTime()` (monotonic) |
| Completed `StepExecution` elapsed | Metadata start/end (wall-clock, DB/runtimes) |
| Queue wait across JVMs | Clock synchronization + timestamps/correlation, or broker-provided age metrics |
| Distributed tracing across manager/broker/worker | Spans and trace context, accounting for clock skew |
| Wall-clock SLA ("finish before 06:00") | Consistent timezone wall-clock synchronized via NTP |

**Never persist `System.nanoTime()` into `ExecutionContext`** for restart recovery: monotonic clocks are meaningful only inside the currently running JVM process, not across restarts or JVMs.

When displaying Spring Batch `LocalDateTime` values, apply infrastructure, application, and DB timezones consistently. Never compare timestamps from unsynchronized nodes and conclude a step had "negative duration".

## 26. Benchmarking: Change One Variable per Run to Locate Bottlenecks

Clean numbers on a tiny dataset do not represent production. Benchmarks should include realistic volume, slow items, realistic retries, and deployment-like resource limits.

| Run | Active Workers / Chunks | Chunk Size | Goal |
| --- | ---: | ---: | --- |
| A | 1 | 100 | Non-concurrent baseline |
| B | 4 | 100 | Observe processor/writer latency under scaling |
| C | 8 | 100 | Test pool/API quotas and step elapsed |
| D | 16 | 100 | Find where throughput stalls and P99/rollbacks spike |
| E | 8 | 500 | Reduce commit/checkpoint overhead |
| F | 8 | 20 | Compare frequent commits and shorter transactions |
| G | 8 | 100 | Inject upstream 503/429 and slow responses |
| H | 8 | 100 | Kill worker after business commit, then restart |

Keep the dataset, data distribution, and retry policy fixed across concurrency comparisons; vary one parameter at a time when establishing causality.

**Record:** `StepExecution` elapsed, processor/writer histograms, chunk duration, calls/attempts, HTTP P95, DB lock waits, Hikari pending, committed business items/s, job duration, output duplicates/gaps, and straggler partition counts.

If moving from 8 to 16 threads raises throughput by 5% while HTTP P99 jumps 400% and 429s/rollbacks spike, upstream limits have been hit; jumping further to 32 threads will likely slow the job down.

## 27. Case Study: Optimizing a 5,040,000-Item Job for a 35-Minute Window

Suppose an account-enrichment job processes **5,040,000 items** within **35 minutes**, starting with local partitioning and considering remote workers. The target API allows 4,000 requests/s and the business writer writes per chunk.

Required business throughput:

\[
R_{\mathrm{required}}=
\frac{5,040,000}{35\times60}
=2,400\text{ items/s}
\]

The team measures (hypothetical figures):

| Metric | 8 Workers | 16 Workers | 32 Workers |
| --- | ---: | ---: | ---: |
| Processor P95 | 110 ms | 135 ms | 285 ms |
| Writer call P95 | 75 ms | 105 ms | 350 ms |
| Chunk/commit P95 | 38 ms | 65 ms | 210 ms |
| HTTP 429s during peak minute | Rare | Rare | Clearly rising |
| DB lock wait | Low | Medium | High |
| Committed throughput | 1,800 items/s | 2,750 items/s | 2,050 items/s |
| Ideal job payload time | 46.7 min | 30.5 min | 41.0 min |

Actual total job duration also depends on startup, partition skew, retries, repository overhead, and tail latency; the table shows comparative behavior.

### Question 1 — Which Option Can Meet the SLA?

**16 workers** delivers 2,750 items/s, exceeding the 2,400 requirement. Ideal payload time:

\[
T_{\mathrm{payload}}=
\frac{5,040,000}{2,750}
\approx1,833\text{ s}=30.55\text{ minutes}
\]

This leaves ~4.45 minutes of headroom for overhead before the 35-minute limit. You must still measure actual **`JobExecution` elapsed time**, not rely on average throughput alone.

### Question 2 — Why Are 32 Workers Slower?

Processor, writer, and commit P95s all degraded while HTTP 429s and DB lock waits increased. Concurrency likely exceeded API capacity or caused writers to contend over the same business keys. Adding threads fails when upstream services and databases cannot scale alongside.

### Question 3 — Should You Optimize the Read Step If Read P95 Is Only 2 ms?

There is no evidence yet that reading dictates throughput. Still check read throughput, CPU share, manager dispatch, and the critical path—but prioritize investigating process/write/commit first since those signals are surging.

### Question 4 — What If One Partition Takes 4x Longer Than Most Partitions?

Even with a high aggregate average, the manager must wait for the straggler. Inspect that partition's item count, hot keys, and retries/rollbacks. You may need better business-key splitting or range balancing—**not merely raising `gridSize`**.

### Question 5 — Should You Raise Chunk Size to Lower Commit P95?

Only after benchmarking. Larger chunks reduce transaction/checkpoint counts but hold DB locks longer and force larger rollback/replay scopes. Compare 100/200/500 on identical data, measuring committed throughput and data correctness.

### Question 6 — Can You Declare "Optimization Complete" Once P95 Looks Good on the Dashboard?

No. Acceptance criteria must verify **job completion within 35 minutes under representative load**, complete/non-duplicate business outputs, safe restart after failure, stable error/retry rates, and staying within upstream quotas.

## 28. Runbook When a Step's Latency Spikes Unexpectedly

1. **Locate the step:** `JobExecution`, `StepExecution` ID, step type, timestamps, and active topology.
2. **Verify the measurement:** Is it step elapsed or phase call latency? Does the timer include commit? Are histogram sample counts sufficient?
3. **Identify the critical path:** Does this slow step actually delay job completion, or is it running alongside an even longer step?
4. **Compare to baseline:** Match dataset, chunk size, worker count, app version, and downstream state.
5. **Break down read/process/write:** Inspect phase P95/P99, total calls, retries, and skipped/filtered items.
6. **Check queues/brokers:** Active partitions, pending tasks, request age, reply delays, and stragglers.
7. **Inspect pools:** Hikari acquire/usage/pending, HTTP leased/pending, and connection/transaction hold times.
8. **Inspect downstreams:** API 429/503/P99; SQL locks/slow queries; `JobRepository` checkpoint latency.
9. **Check CPU/GC:** CPU-bound vs. I/O-bound, allocation spikes, large serialization contexts.
10. **Stabilize load:** If overloaded, dial back active workers/chunks or rate limits; stop retry storms.
11. **Change one factor:** Adjust concurrency, chunk size, partition key, DB index, API batch mode, or pool limits, then re-measure.
12. **Validate restarts:** After rollbacks/crashes, check for reprocessed or duplicate outputs. Never corrupt checkpoints just to cut latency.
13. **Verify by outcomes:** Confirm committed items/s, job duration, SLA, and business correctness alongside improved P95/P99.

**Never manually edit `BATCH_STEP_EXECUTION.VERSION/STATUS`** to "speed up" a waiting job. That metadata governs lifecycle and restarts; tampering risks data loss or concurrently running work that has not truly stopped.

## 29. Common Pitfalls When Measuring Latency

1. **Taking `END_TIME - START_TIME` of a step and calling it processor latency** — wrong measurement granularity.
2. **Summing durations of parallel steps** and calling that job elapsed time.
3. **Averaging partition durations** while ignoring the slowest partition gating the join.
4. **Computing per-item writer P95** from a per-`write(Chunk)` timer.
5. **Putting partition IDs or business keys into metric labels**, causing cardinality explosions.
6. **Using `System.currentTimeMillis()` for short calls**, exposing metrics to clock jumps; use `nanoTime()` inside a JVM.
7. **Subtracting timestamps across unsynchronized machines** and concluding queue latency is negative.
8. **Counting `readCount` as HTTP attempt count** despite retries and rollbacks.
9. **Treating `StepExecution.LAST_UPDATED` as the sole heartbeat/latency signal**.
10. **Watching only average latency**, hiding P99 tails and stragglers.
11. **Averaging P95 values across pods** and calling it cluster P95.
12. **Omitting transaction commit in custom AOP timers**, underestimating checkpoint cost.
13. **Wrapping a stateful reader without forwarding `ItemStream` callbacks**, breaking restarts.
14. **Wrapping an `ItemStreamWriter` and hiding its stream lifecycle**, breaking `open/update/close`.
15. **Using a mutable singleton `startNanos` across multi-threaded/partitioned calls**, causing races.
16. **Sync-logging per item for instrumentation**, introducing artificial latency.
17. **Adding workers while API 429s rise**, worsening tail latency and attempt storms.
18. **Growing DB pools when the DB is already lock-bound**, pushing queues straight into the DB.
19. **Setting huge chunk sizes solely to cut metadata writes**, creating long transactions and costly rollbacks.
20. **Optimizing the longest step unconditionally** without checking dependencies and the critical path.
21. **Ignoring broker queue/prefetch/reply delays in remote chunking**.
22. **Comparing read throughput alone without verifying committed business output**.
23. **Skipping failure/restart tests**, yielding a fast job that duplicates side effects.
24. **Leaving timer start/stop boundaries undefined**, comparing incompatible numbers.
25. **Failing to verify custom timers actually intercept runtime beans**, resulting in dashboards showing misleading empty or partial series.

## 30. Pre-Production Checklist for Per-Step Latency Measurement

- [ ] Have a complete `JobExecution`/`StepExecution` inventory and dependency graph to locate the critical path.
- [ ] Separated step wall-clock, chunk duration, per-call read/process, and per-chunk writer durations.
- [ ] Have `JobRepository` timestamps/counters and SQL/`JobExplorer` queries respecting lifecycle semantics.
- [ ] Use monotonic clocks for intra-JVM durations and synchronized clocks when comparing distributed timestamps.
- [ ] Configured Micrometer/Observation timers/histograms with bounded `step_type/phase/outcome` tags.
- [ ] Verified which built-in metrics actually exist in your running Spring Batch version.
- [ ] Isolated timing state per `StepExecution` in custom `StepExecutionListener`s.
- [ ] Forwarded/registered `ItemStream` `open/update/close` and listener callbacks properly around decorators.
- [ ] Measured both success and error paths without swallowing exceptions or breaking transactions.
- [ ] Tracked chunk duration alongside commit/rollback/retry counters to explain failed attempts.
- [ ] Monitored Hikari/HTTP connection waits, SQL lock waits, and upstream P95/P99.
- [ ] Tracked queue/prefetch/reply metrics for remote partitioning/chunking when applicable.
- [ ] Measured max/median partition durations and item counts to spot skew and stragglers.
- [ ] Avoided summing parallel step/worker elapsed times into total job duration.
- [ ] Measured committed business items/s and missing/duplicate outputs—not just `readCount`.
- [ ] Defined SLOs anchored to batch windows, tail latencies, downstream quotas, and reliability.
- [ ] Benchmarked across 1/4/8/16 workers, multiple chunk sizes, and representative datasets.
- [ ] Tested outages/429s/deadlocks, metadata timeouts, worker crashes, and restarts.
- [ ] Accounted for instrumentation overhead, sampling, and low-cardinality tags.
- [ ] Prepared triage runbooks, concurrency caps, and load-shedding rules when P99 spikes.
- [ ] Verified every tuning change against both job duration **and** data accuracy.

## 31. References

- [Spring Batch Reference — Monitoring and Metrics](https://docs.spring.io/spring-batch/reference/monitoring-and-metrics.html): metrics/observability for jobs, steps, and chunks.
- [Spring Batch Reference — Domain Language](https://docs.spring.io/spring-batch/reference/domain.html): `JobExecution`, `StepExecution`, statuses, and counters.
- [Spring Batch Reference — Chunk-Oriented Processing](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing.html): read/process/write and chunk transactions.
- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): multi-threaded steps, parallel flows, partitioning, and remote processing.
- [Spring Batch Reference — Configuring a JobRepository](https://docs.spring.io/spring-batch/reference/job/configuring-repository.html): metadata persistence and transactions.
- [Spring Batch Reference — Transactions and Retry](https://docs.spring.io/spring-batch/reference/transaction-appendix.html): rollbacks, retries, and transaction boundaries.
- [Spring Batch 5.2 API — StepExecutionListener](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/StepExecutionListener.html): `beforeStep`/`afterStep` callbacks.
- [Spring Batch 5.2 API — ChunkListener](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/ChunkListener.html): chunk and chunk-error callbacks.
- [Spring Batch 5.2 API — ItemStreamReader](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/item/ItemStreamReader.html): reader contract and checkpoint lifecycle.
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): timers, histograms, and percentiles.
- [Micrometer — Distribution Summaries](https://docs.micrometer.io/micrometer/reference/concepts/distribution-summaries.html): measuring payload/chunk sizes alongside durations.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer, Actuator, and exporters.
- [HikariCP — Configuration](https://github.com/brettwooldridge/HikariCP#configuration-knobs-baby): connection pool metrics, timeouts, and usage.
- [PostgreSQL — Monitoring Database Activity](https://www.postgresql.org/docs/current/monitoring-stats.html): SQL/lock/session diagnostics.
- [OpenTelemetry — Distributed Traces](https://opentelemetry.io/docs/concepts/signals/traces/): spans and correlation for distributed latency analysis.

> **Takeaway:** Per-step latency is useful only when **measured with the right boundaries, units, and critical path**. Start from `StepExecution` and the job graph, drill into `read/process/write/chunk` timings, and separate queues, connection waits, remote APIs, SQL, and commits. With parallel steps or partitioning, summing durations is not wall-clock time; **the slowest partition** can dictate when the manager completes. Ultimately, an optimization succeeds only when **committed throughput, batch window, idempotency, and retry/restart safety** all hold together.
