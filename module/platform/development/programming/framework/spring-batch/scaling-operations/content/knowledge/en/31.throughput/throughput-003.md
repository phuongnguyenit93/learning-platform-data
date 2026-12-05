# Read Rate vs. Process Rate in Spring Batch: Measuring Throughput Properly and Finding Bottlenecks

## Lesson Objectives

In the **Throughput** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module, the goal is not merely to add more threads, but to determine **which stage limits the speed of the entire job**. A common diagnostic approach is comparing **read rate** (how fast items are read) against **process rate** (how fast items are processed). However, if defined or measured incorrectly, these two metrics can lead to ineffective scaling choices or compromise data correctness.

After this lesson, you will be able to:

- Define read rate, process rate, and output/write rate using consistent units and measurement windows.
- Distinguish between **unique items**, **invocation counts**, and **retry attempts** in the presence of filtering, skipping, retries, rollbacks, and restarts.
- Explain why in a **sequential** chunk-oriented step, read rate and process rate are usually nearly equal even when the processor is very slow.
- Correctly interpret read/process divergence in a **truly asynchronous** pipeline with queues and backpressure.
- Use latency, queue depth, CPU, database pool metrics, retry rate, and transaction time to pinpoint bottlenecks.
- Instrument readers/processors with Micrometer **without breaking the `ItemStream` and checkpoint contract**.
- Design benchmarks and tests before adopting multi-threaded steps, partitioning, or remote chunking.
- Select throughput improvements that fit real resource limits while preserving thread safety, idempotency, and restartability.

> **Scope:** Examples use Spring Batch **5.2.x**, Java 17+, Spring Framework 6, and Micrometer. "Read rate vs. process rate" is **stage-level performance analysis**, not the names of two built-in properties available on every `StepExecution`. `StepExecution` exposes `readCount`, `writeCount`, `filterCount`, `skipCount`, `commitCount`, etc., but **there is no single universal `processRate` metric** for all purposes.

## 1. First: Read, Process, and Write Are Not One Counter

Chunk-oriented processing typically forms a pipeline:

```mermaid
flowchart LR
    S[("Input snapshot")] --> R["ItemReader.read"]
    R --> P["ItemProcessor.process"]
    P --> F{"Returns null?"}
    F -->|Yes| X["Filter"]
    F -->|No| W["ItemWriter.write"]
    W --> DB[("Business sink")]
    DB --> C["Commit chunk"]
```

An input item can:

- Be returned successfully by the reader and transformed into an output by the processor.
- Be **filtered** when the processor returns `null`; it never reaches the writer.
- Throw an exception that is **skipped** under the fault-tolerance policy.
- Be read or processed **multiple times** due to rollbacks, retries, or restarts.
- Be passed to the writer yet **produce no new row** because the writer uses an UPSERT or `ON CONFLICT DO NOTHING`.
- Cause external side effects outside the transaction before the step fails; invocation counts do not equal actual committed counts.

Therefore, you must decide whether you are measuring **stage execution attempts** or **committed business progress**.

### Types of Counters

| Metric | Useful Definition | Notes |
| --- | --- | --- |
| `reader.successful_calls` | Number of times `read()` returns a non-`null` item during the measurement window | May count an item again upon rollback/restart |
| `reader.eof_calls` | Number of times `read()` returns `null` to signal end-of-input | Not an item; do not add to read rate |
| `processor.attempts` | Number of `process(item)` invocations | Can exceed unique items due to retries |
| `processor.emitted` | Number of non-`null` outputs returned | Does not prove outputs are committed |
| `processor.filtered` | Number of `null` returns | Distinct from error skips; may recur after rollback |
| `processor.errors` | Number of exceptions thrown | May be retried; does not necessarily mean step `FAILED` |
| `writer.received_items` | Number of output items across writer calls | May include calls whose transactions rolled back |
| `business.committed_items` | Number of business keys/operations committed in the sink | Must be verified via DB/outbox/source of truth |
| `StepExecution.readCount` | Number of items recorded by the framework as read in step progress | Framework and rollback semantics differ from raw `read()` calls |
| `StepExecution.writeCount` | Number of items recorded by the framework on the writer side | Not equal to newly `INSERT`ed rows if the writer performs UPSERTs |

**Example:** 1,000 inputs, 100 items filtered; the processor is invoked for 1,000 items, the writer receives 900 outputs, while only 870 new rows are inserted because 30 rows already existed. All three numbers—1,000, 900, and 870—**can be accurate**, because they describe different quantities.

## 2. Defining Read Rate and Process Rate with Explicit Units

For a time window `[t_0,t_1]`, let:

- `N_r`: number of `read()` calls returning a non-`null` item in the window.
- `N_p`: number of `process(item)` calls invoked in the window.
- `N_e`: number of times the processor returns a non-`null` output.
- `N_c`: number of confirmed committed business items in the window.
- `Δt = t_1 - t_0`, measured in seconds.

Then:

```text
read_rate_attempt    = delta(reader.successful_calls) / delta_seconds
process_rate_attempt = delta(processor.attempts)       / delta_seconds
emit_rate_attempt    = delta(processor.emitted)        / delta_seconds
commit_rate_business = delta(committed_business_keys)  / delta_seconds

Units: items/second or attempts/second (must be stated explicitly).
```

A system processing 120,000 items in 240 seconds has an **end-to-end throughput** of roughly:

```text
120,000 / 240 = 500 items/second
```

This is the **average rate over 240 seconds**; it does not mean the processor's peak capacity is 500 items/second. That duration may include reading, processing, writing, committing, GC, DB connection waits, and other overheads.

### Three Different Measures—Do Not Mix Them

| Perspective | Formula / Source | Best Used For |
| --- | --- | --- |
| **Windowed rate** | `delta(counter) / delta(seconds)` | Throughput dashboards, detecting slowdowns or error spikes |
| **Whole-execution rate** | `delta(total processed) / wall-clock duration` | SLAs, comparing benchmark runs |
| **Per-call latency** | `Timer`/`System.nanoTime()` around `read/process/write` | Stage timing breakdown and p95/p99 analysis |

**Do not** take cumulative `StepExecution.readCount` from the start of the job and divide by "the last 10 seconds"; the numerator and denominator do not share the same window. For monotonically increasing counters, use the **delta over the same window** or the corresponding rate functions in your monitoring backend.

### Read Throughput Is Not Database Fetch Capacity

A `JdbcPagingItemReader` may fetch 500 rows in one query and then return one item per `read()` call. `read rate` measures items handed into the Batch pipeline; **it is not directly SQL queries/second, bytes/second, or maximum DB capacity**.

For file readers, reading an item may also include parsing, validation, or I/O buffering. When comparing different readers, state the exact stage boundary being measured.

## 3. The Big Trap: Sequential Chunk Steps Have Nearly Equal Rates

Suppose the pipeline runs sequentially without filtering or retries:

```mermaid
sequenceDiagram
    participant S as Chunk-oriented Step
    participant R as Reader
    participant P as Processor
    participant W as Writer/DB
    S->>R: read item 1
    R-->>S: item 1
    S->>P: process item 1
    P-->>S: output 1
    S->>R: read item 2
    R-->>S: item 2
    S->>P: process item 2
    P-->>S: output 2
    S->>W: write chunk
    W-->>S: commit transaction
```

The reader **does not continuously read independently** while the processor runs. The same thread must wait for the processor and writer to advance through the chunk cycle. Consequently, when measured at the step level:

```text
read_rate_observed ~= process_rate_observed
```

This holds true even when the processor is extremely slow! If the processor takes 20 ms/item and the reader takes only 0.1 ms/item, the **observed rate** of both may be close to `50 items/second`—not 10,000 items/second for the reader.

**Conclusion:** In sequential local chunking, **`read rate ≈ process rate` does not prove the reader and processor have equal capacity**, nor does it prove there is no bottleneck.

### Illustrative Example: 120,000 Items in 240 Seconds

Suppose profiling a sequential run shows the following total time per stage:

| Stage | Illustrative Total Time | Approximate Share of Wall Time |
| --- | ---: | ---: |
| Reader | 36 seconds | 15% |
| Processor | 168 seconds | 70% |
| Writer + commit + remaining overhead | 36 seconds | 15% |
| **Total** | **240 seconds** | **100%** |

Here, observed `readRate` and `processRate` are both near **500 items/s**. Yet the **processor** accounts for most of the wall time; speeding up the reader alone is unlikely to yield major job speedups.

If you divide item count by each stage's **active time** (purely to visualize capacity, not as a guaranteed standalone throughput):

```text
Reader active-time average    = 120,000 / 36  ~= 3,333 items/s
Processor active-time average = 120,000 / 168 ~=   714 items/s
```

These two numbers are not rates emitted simultaneously by the sequential pipeline. They are simply **estimates derived from stage active times**. Caching, parallelism, CPU pressure, transactions, and batching effects can alter actual throughput when stages are decoupled.

### Using Service Time to Narrow Down the Bottleneck

Notation:

```text
L_read    = mean latency of one read call returning an item
L_process = mean latency of one process call
L_write   = mean wall time to write + commit per chunk
B         = effective chunk size

Simplified sequential pipeline model:
T_per_item ~= L_read + L_process + L_write / B + overhead
throughput ~= 1 / T_per_item
```

This is an **approximate model**; filtering, skipping, retries, EOF, reader prefetching, metadata commits, and JDBC batching cause deviations. Calibrate with real measurements rather than treating the formula as an SLA.

## 4. In Asynchronous Pipelines, Rate Divergence Signals Backlog

When the producer (reader/manager) and consumer (processor/worker) **truly operate independently**, there is a queue or buffer between them:

```mermaid
flowchart LR
    R["Reader / Producer<br/>1,500 items/s"] --> Q[("Bounded queue<br/>backlog N")]
    Q --> P["Processor pool<br/>900 items/s"]
    P --> W["Writer / Commit"]
```

If during a steady window the reader produces an average of **1,500 items/s** while the processor completes **900 items/s**, then:

```text
backlog_growth ~= incoming_rate - completed_rate
               ~= 1,500 - 900
               ~= 600 items/second
```

Over 3 minutes, if the queue is unbounded and drops nothing:

```text
600 items/s * 180 s = 108,000 items of added backlog
```

However, **production should not use unbounded queues**. With a **bounded queue and backpressure**, once the queue fills, the producer must slow down or be rejected; the observed read/submit rate is pulled down toward what the consumer can sustain.

### Distinguishing Three States

| State | Read/Arrival Rate vs. Process Completion Rate | Interpretation |
| --- | --- | --- |
| Queue growing | `read > process` | Producer is faster than consumer; backlog and latency are rising |
| Steady state, queue roughly stable | `read ≈ process` | Inflow and outflow match; a large standing backlog may still exist |
| Queue draining | `read < process` | Consumer drains faster than source arrives; queue is shrinking |

**Conditions for applying this formula:** Both counters must count the **same unit of work across the same boundary**, over the same time window, without conflating retries, filters, or redeliveries. If the reader counts input items while the worker process counter counts attempts, redelivered requests prevent the difference from representing true backlog growth.

### Little's Law and Wait Time

In steady state with no lost work:

```text
L = lambda * W

L      = average number of items in the system/queue over the measured scope
lambda = steady-state completion throughput (items/second)
W      = average time an item spends in that scope (seconds)
```

For example, if a queue holds an average of 4,000 waiting items and workers complete 800 items/s, the **average** queue wait time is roughly `4,000 / 800 = 5 seconds`, provided steady-state and scope assumptions hold.

**Do not apply Little's Law** when the arrival rate fluctuates wildly, the queue is growing without bound, or counters reprocess items repeatedly without clearly defining what counts as an "item".

## 5. Adding a TaskExecutor Does Not Automatically Make Spring Batch Two Independent Stages

### 5.1. Sequential Chunk-Oriented Step

Reader and processor normally run sequentially on the chunk's thread. Read and process counts match closely except for EOF, filters, skips, and retries. Measure latency to locate the bottleneck.

### 5.2. Multi-Threaded Step

When `StepBuilder.taskExecutor(taskExecutor)` is configured in Spring Batch 5.2, **chunks** can execute on multiple threads, yet **reader/processor/writer within a chunk still belong to that chunk execution**—they do not automatically become three independent stages connected by three queues.

```mermaid
flowchart TB
    S["One StepExecution"] --> E["TaskExecutor"]
    E --> A["Thread A: read → process → write → commit"]
    E --> B["Thread B: read → process → write → commit"]
    E --> C["Thread C: read → process → write → commit"]
```

Therefore, **increasing thread count does not create independent read and process rates**. Stateful readers must be audited for concurrency and checkpointing. `@StepScope` is per `StepExecution`, **not per-thread** in a multi-threaded step.

### 5.3. Local Partitioning

A `Partitioner` splits input into independent partitions, giving each worker its own `StepExecution`/`ExecutionContext`. Partitions run concurrently, though each partition still typically executes chunks in a read → process → write cycle.

Here you should measure **per-partition rate** and **job-level aggregate rate**; do not infer from one fast partition that the pipeline has no skew.

### 5.4. Remote Chunking

In remote chunking, the manager **reads and sends chunks** over a broker, while workers **process and write** in separate JVMs/processes. Only here are the manager's read/submit rate and the workers' process/commit rate genuinely decoupled by transport.

Observe simultaneously:

- Manager reader successful items/s and chunk requests/s.
- Broker queue depth, lag, message size, redeliveries, and DLQ.
- Worker process attempts/s, output items/s, and **committed business keys/s**.
- Request/reply round-trip time, manager in-flight chunks, and timeouts.
- Cases where a worker committed but the reply has not arrived; do not assume `readRate > replyRate` means "the worker definitely has not processed it yet".

### 5.5. Remote Partitioning

Remote partitioning dispatches **partition `StepExecution`s** to workers. Do not apply a "manager reads 1,500 items/s, worker processes 900 items/s" mental model when the reader actually lives inside each worker. Measure rates at the **worker/partition** level using a consistent definition and window, then aggregate across the exact set of partitions.

## 6. Measurement Contract: Lock Down Definitions Before Measuring

A clean metric design can define:

| Logical Metric | Unit | Counted When | Scope |
| --- | --- | --- | --- |
| `reader.items` | successful call returning an input item | `ItemReader.read()` returns non-null | Stage attempt, not committed |
| `reader.errors` | error count | `read()` throws an exception | Stage attempt |
| `reader.duration` | seconds per invocation | Start/end of a `read()` call | Includes EOF/error reads if recorded in `finally` |
| `processor.attempts` | invocation | Entering `process(item)` | Includes retries/replays |
| `processor.emitted` | invocation | Returning non-null item | May still roll back later |
| `processor.filtered` | invocation | Returning `null` | Filter, not skip |
| `processor.errors` | invocation | `process` throws an exception | Retries still count as attempts |
| `processor.duration` | seconds | Inside `process(item)` | Analyze p95/p99 and mean |
| `writer.duration` | seconds per chunk | Around `ItemWriter.write(Chunk)` | Excludes commit if measuring only `write` |
| `chunk.transaction.duration` | seconds per chunk | Covers write + defined commit boundary | Depends on instrumentation placement |
| `business.committed` | committed business key/operation | DB/outbox after commit and reconciliation | Business source of truth |

**Do not treat `afterRead` counts directly as committed business counts.** Listeners may fire for items that are later rolled back. Likewise, `afterProcess` may be invoked again on retry or receive `null` from filtering.

### Consistent Rate Windows

To compare reading and processing:

1. Same **job name, step name, run/snapshot, and worker set** (or clearly state the aggregation scope).
2. Same **time window** and timezone/clock source; do not compare reads from minute `t-1` with processing from minute `t`.
3. Same unit: **items**, not comparing `requests/s` directly against `items/s` when each request carries multiple items.
4. Distinguish **attempts** from **unique committed items**.
5. Account for warm-up, EOF, stops, backpressure, retries, and worker idle time.
6. Monitor queue/in-flight counts to explain gaps in distributed setups.

## 7. Instrumenting Java with Micrometer Without Breaking Restart

One safe pattern is a **decorator**: measure duration and count attempts while keeping the delegate's business behavior intact. For stateful readers, the decorator must forward `ItemStream.open/update/close` completely so Spring Batch continues managing checkpoints properly.

### 7.1. Reader Decorator Preserving `ItemStream`

```java
public final class MeteredItemStreamReader<T>
        implements ItemStreamReader<T> {

    private final ItemStreamReader<T> delegate;
    private final Timer readDuration;
    private final Counter readItems;
    private final Counter readEof;
    private final Counter readErrors;

    public MeteredItemStreamReader(
            ItemStreamReader<T> delegate,
            MeterRegistry registry) {

        this.delegate = Objects.requireNonNull(delegate);

        this.readDuration = registry.timer(
                "batch.stage.duration", "stage", "read");
        this.readItems = registry.counter(
                "batch.stage.items", "stage", "read", "outcome", "item");
        this.readEof = registry.counter(
                "batch.stage.events", "stage", "read", "outcome", "eof");
        this.readErrors = registry.counter(
                "batch.stage.events", "stage", "read", "outcome", "error");
    }

    @Override
    public T read() throws Exception {
        long started = System.nanoTime();

        try {
            T item = delegate.read();

            if (item == null) {
                readEof.increment();
            } else {
                readItems.increment();
            }

            return item;
        } catch (Exception ex) {
            readErrors.increment();
            throw ex;
        } finally {
            readDuration.record(
                    System.nanoTime() - started,
                    TimeUnit.NANOSECONDS);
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

**Key points:**

- `readItems` increments only when the delegate returns a non-`null` item.
- `readEof` counts EOF separately; do not add it to input rate.
- `readErrors` counts exceptions observed by the decorator. If an `Error` is thrown instead of an `Exception`, the timer still records via `finally`, though the error counter above does not cover it.
- `Timer` records elapsed time of every `read()` call, including EOF/errors; to track **successful item latency**, use separate timers per outcome.
- `ItemStream` is forwarded; unlike a wrapper that implements only `ItemReader`, which can cause the delegate to miss checkpoint callbacks unless registered separately.

**Concurrency warning:** Micrometer meters are generally thread-safe for concurrent updates; that **does not make the delegate reader thread-safe**. `JdbcPagingItemReader` or cursor readers still require auditing for thread safety, ordering, and restartability when attaching a `TaskExecutor`.

### 7.2. Processor Decorator Counting Attempts, Filters, and Errors

```java
public final class MeteredItemProcessor<I, O>
        implements ItemProcessor<I, O> {

    private final ItemProcessor<I, O> delegate;
    private final Timer processDuration;
    private final Counter attempts;
    private final Counter emitted;
    private final Counter filtered;
    private final Counter errors;

    public MeteredItemProcessor(
            ItemProcessor<I, O> delegate,
            MeterRegistry registry) {

        this.delegate = Objects.requireNonNull(delegate);

        this.processDuration = registry.timer(
                "batch.stage.duration", "stage", "process");
        this.attempts = registry.counter(
                "batch.stage.items", "stage", "process",
                "outcome", "attempt");
        this.emitted = registry.counter(
                "batch.stage.items", "stage", "process",
                "outcome", "emitted");
        this.filtered = registry.counter(
                "batch.stage.items", "stage", "process",
                "outcome", "filtered");
        this.errors = registry.counter(
                "batch.stage.items", "stage", "process",
                "outcome", "error");
    }

    @Override
    public O process(I item) throws Exception {
        attempts.increment();
        long started = System.nanoTime();

        try {
            O output = delegate.process(item);
            if (output == null) {
                filtered.increment();
            } else {
                emitted.increment();
            }
            return output;
        } catch (Exception ex) {
            errors.increment();
            throw ex;
        } finally {
            processDuration.record(
                    System.nanoTime() - started,
                    TimeUnit.NANOSECONDS);
        }
    }
}
```

With this code:

```text
process_attempts = process_emitted + process_filtered + process_errors
```

This identity reflects the return paths of the **example wrapper** assuming no `Error`, abnormal exit, or instrumentation failure; it is not a universal invariant of every `StepExecution`. If the delegate throws, the wrapper records one attempt and one error, while Batch may retry it afterward.

**Do not treat `process_attempts` as the count of unique business items.** On rollback, the same input may enter the processor again.

### 7.3. Wiring the Wrappers into a Spring Batch Step

Suppose `Payment` and `PreparedPayment` are application DTOs, and `paymentReaderDelegate` is configured with a paging query, `name(...)`, and `saveState(true)`.

```java
@Bean("meteredPaymentReader")
@StepScope
ItemStreamReader<Payment> meteredPaymentReader(
        @Qualifier("paymentReaderDelegate")
        ItemStreamReader<Payment> delegate,
        MeterRegistry registry) {

    return new MeteredItemStreamReader<>(delegate, registry);
}

@Bean("meteredPaymentProcessor")
ItemProcessor<Payment, PreparedPayment> meteredPaymentProcessor(
        @Qualifier("paymentProcessorDelegate")
        ItemProcessor<Payment, PreparedPayment> delegate,
        MeterRegistry registry) {

    return new MeteredItemProcessor<>(delegate, registry);
}

@Bean("throughputStep")
Step throughputStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        @Qualifier("meteredPaymentReader")
        ItemStreamReader<Payment> reader,
        @Qualifier("meteredPaymentProcessor")
        ItemProcessor<Payment, PreparedPayment> processor,
        @Qualifier("paymentWriter")
        ItemWriter<PreparedPayment> writer) {

    return new StepBuilder("throughputStep", jobRepository)
            .<Payment, PreparedPayment>chunk(500, transactionManager)
            .reader(reader)
            .processor(processor)
            .writer(writer)
            .build();
}
```

In a real project:

- `@Bean` definitions belong inside a `@Configuration` class.
- `paymentReaderDelegate`, `paymentProcessorDelegate`, `paymentWriter`, DTOs, and `MeterRegistry` are beans/types provided by the application.
- Give the reader delegate `@StepScope` if it depends on `JobParameters`; never share a singleton reader with a mutable cursor across concurrent jobs.
- Ensure only the **wrapper** is registered for Step lifecycle callbacks, or manage delegate lifecycle intentionally to avoid invoking `open/update/close` twice from duplicate registration.
- The processor wrapper example assumes the delegate is stateless. If the delegate holds mutable state, adding metrics does not fix race conditions.
- Keep meter tag cardinality low to prevent time-series explosion.

**Also measure the writer and commit time**, because low `processDuration` alongside a slow job can stem from `writer.write`, transactions/`JobRepository`, or waiting on the DB pool. A `ChunkListener` or step-level metrics can measure end-to-end chunk duration; note precisely where start/end callbacks sit relative to commit when interpreting numbers.

## 8. Deriving Rates from Metrics: Do Not Confuse Timers with Counters

If the application exports Micrometer to Prometheus, a logical Counter like `batch.stage.items` is typically exposed as a counter series named and suffixed per registry/exporter conventions.

**Illustrative** examples, after verifying actual series names at your metrics endpoint:

```promql
# Successful item read attempts per second, averaged over 5 minutes.
sum(rate(batch_stage_items_total{
  stage="read",outcome="item"
}[5m]))

# Process attempts per second.
sum(rate(batch_stage_items_total{
  stage="process",outcome="attempt"
}[5m]))

# Outputs emitted by processor per second.
sum(rate(batch_stage_items_total{
  stage="process",outcome="emitted"
}[5m]))
```

**Do not copy series names blindly.** `batch_stage_items_total` is a convention-based example; Micrometer/Prometheus exporter versions and common tags may alter actual names. Inspect `/actuator/prometheus` or your live metrics backend before building dashboards.

### Timers Help Diagnose Latency

A `Timer` can export total time and count; if the backend exposes the corresponding series, mean latency over a window can be computed as:

```text
mean_latency_seconds
    ~= rate(timer_total_time_seconds[5m])
       / rate(timer_count[5m])
```

Use your monitoring backend's API to query the exact series. p95/p99 percentiles are meaningful only if the registry is configured with histograms/percentiles; **do not multiply p95 latency by item count to forecast total runtime** as an exact calculation.

### Do Not Tag Every Payment ID or Execution ID

**Avoid** attaching unbounded `paymentId`, `jobExecutionId`, `traceId`, or `runKey` tags to every Counter/Timer: cardinality will scale with items/executions and turn monitoring into a bottleneck.

Prefer tags with bounded value domains:

- `job_name`, `step_name` from a slowly changing catalog.
- `stage=read|process|write`.
- `outcome=item|eof|error|filtered|emitted`.
- `worker_role=manager|worker` when comparing roles.

Detailed IDs belong in structured logs/traces and audit databases; use per-run metrics only when concurrent runs and retention are strictly bounded.

## 9. Comparing Framework Counters vs. Instrumentation Counters

Suppose a step runs over 10,000 input items, filters 1,000, and rolls back one chunk before retrying successfully. With wrappers, you might observe:

```text
reader.successful_calls  > StepExecution.readCount
processor.attempts       > StepExecution.readCount
processor.filtered       >= StepExecution.filterCount

business.committed_rows != StepExecution.writeCount
(with certain writers such as UPSERT)
```

The `>`/`>=` relations above show **possible outcomes** from replays/attempts; there is no guarantee every fault-tolerant step exhibits those exact inequalities. The framework may buffer inputs and retry the processor without re-calling the reader, or rollback handling may adjust counters differently.

Why do they differ?

| Source | Observation Point | Characteristics |
| --- | --- | --- |
| Decorator on `read/process` | Immediately when method is called | Attempt-level; may include rolled-back calls |
| `StepExecution.readCount` | Recorded by framework on `StepExecution` | Reflects execution progress and checkpoint/commit semantics |
| `StepExecution.filterCount` | Framework counts processor filters | Separate from error skips |
| `StepExecution.writeCount` | Framework counts outputs passed to writer | Not the count of newly inserted rows |
| SQL `COUNT(DISTINCT business_key)` | Querying committed sink | Reflects committed business keys per transaction/query |
| Worker reply messages | Worker reports per protocol | Replies may arrive late or be lost after worker commit |

Document the metric source clearly so no one argues "readCount is 10,000 while process attempts is 10,080, so 80 items were lost." Those 80 calls may simply be **extra attempts** from retries.

### Final Business Metric

```sql
SELECT COUNT(*) AS committed_items
FROM processed_payment
WHERE run_key = :runKey;
```

This SQL query only measures the **row** count in the business sink for a run; if a valid item produces multiple output rows, or if the writer filters/aggregates, reconcile using business keys and the appropriate logical definition.

## 10. Finding the Bottleneck: Read, Process, or Write?

When read rate is low, **do not automatically conclude the reader is slow**. In a sequential chunk step, the reader slows down whenever the processor or writer is slow.

### Signal Matrix

| Signal | Plausible Hypothesis | What to Measure Next |
| --- | --- | --- |
| Low read rate; high `read()` latency | Reader/DB/source is the bottleneck | Query plan, round trips, indexes, I/O wait, DB pool |
| Low read rate; high `process()` latency | Processor CPU/API/serialization is slow | CPU profile, p95 process time, thread blocking, API quota |
| Read and process attempts are close; writer/commit latency is very high | Sink, transaction, or `JobRepository` is saturated | DB locks, batch SQL, transaction time, commit count |
| Read > process in an async pipeline; queue growing | Insufficient worker processing capacity | Active consumers, backlog, queue age, errors |
| Read rate rises but business committed rate stays flat | Filtering, retries, rollbacks, duplicates, slow writer | Outcome counters, transactions, unique conflicts |
| Rate rises as workers are added, then drops | Saturation / contention overhead | CPU, GC, connection pool, lock contention |
| One partition lags while others finish | Data skew or hot keys | Per-partition rate, input size, locks |
| Manager reads fast while remote replies lag | Broker lag / worker processing / reply bottleneck | Request queue, in-flight count, worker commit, late replies |

### Diagnostic Examples by Category

**Case A — Reader-bound:** High p95 `readDuration`, DB query waiting on index scans, processor CPU mostly idle. Adding processor threads will not fix upstream slowness. Optimize predicates, indexes, page size, round trips, and connection pool sizing.

**Case B — CPU-heavy processor:** `processDuration` dominates wall time and CPU cores are saturated while reader latency is low. Increase parallelism if cores are available or reduce computation/serialization, after verifying thread safety and item independence.

**Case C — Processor calling an external API:** High p99 process latency, low CPU, high network latency, and tight QPS quota. Adding threads helps modestly until API quota saturates; beyond that, more threads cause timeout/retry storms. Enforce concurrency limits and backoff matching the API contract.

**Case D — Writer/DB saturation:** Low `processDuration` but very slow chunk commits, high DB pool pending wait, and heavy lock waits. Raising chunk concurrency may slow things down further. Prioritize batch inserts, transaction tuning, indexes, partition keys, or reducing contention.

## 11. Estimating Capacity When Scaling Concurrency

For a rough estimate under steady load, use **Little's Law / concurrency-latency**:

```text
throughput <= effective_parallelism / mean_service_time

Example:
mean_process_service_time = 20 ms = 0.020 s
effective_parallelism     = 4 workers

Ideal processor capacity (excluding contention):
4 / 0.020 = 200 process attempts/second
```

This is an **upper bound estimate from mean latency** in steady state, not a real-world guarantee. When workers share a DB pool, CPU, caches/locks, or API quotas, latency often rises with concurrency and throughput falls short.

### Effective Parallelism Differs from Pool Size

```text
effective_parallelism <= min(
    task_executor_active_capacity,
    step_scheduling_limit,
    DB_connection_capacity,
    external_API_quota_capacity,
    CPU_and_memory_capacity
)
```

Because these terms have different units and semantics, the `min` expression is an **illustrative bottleneck model**, not a literal calculation on raw numbers. Convert quota/CPU/DB limits into comparable capacity units before comparing.

For instance, an executor with `maxPoolSize=16` cannot sustain 16 concurrent chunks if the shared database pool only has 6 connections across multiple jobs. Longer transactions hold connections longer and grow the pending queue.

### Chunk Size and Rates

- Small chunks: frequent commits, higher metadata/transaction overhead, smaller rollback scope; can limit throughput.
- Large chunks: fewer commits, but higher memory footprint, longer lock hold times, and larger retry scope on failure.
- Reader `pageSize` is rows fetched per page, **distinct from `chunkSize`**; benchmark combinations.
- When the processor filters many items, output chunk size is smaller than input chunk size.
- In remote chunking, large chunks increase payload size, broker pressure, and worker processing time; reply timeouts must be tuned against real workloads.

## 12. Controlled Benchmarking Process

Benchmarks are meaningful only when comparing **the same input, the same output contract, and the same resource environment**.

### 12.1. Establish a Baseline

Pick a fixed input snapshot—e.g., 500,000 payments—seeded in a test/benchmark DB with production-like indexes and amount distributions. Run the local chunk step **sequentially** first without a `TaskExecutor`, recording end-to-end duration and error/skip rates.

### 12.2. Collect Metrics in the Same Window

For each test run, record:

```text
job_execution_id, job_instance_id, snapshot_id
start_time, end_time, duration_seconds
read_count, write_count, filter_count, skip_count
commit_count, rollback_count
read_attempts, process_attempts, process_emitted
read_p50/p95/p99, process_p50/p95/p99, chunk_p95
DB_pool_active/pending, CPU, GC, API_QPS, broker_queue_depth
output_business_keys, missing_keys, duplicate_keys
```

`p50/p95/p99` fields exist only if instrumentation captures distributions properly. Do not use `p95` alone to compute throughput; you still need item counts and wall time.

### 12.3. Step Up Concurrency Gradually—Do Not Change Everything at Once

Example plan:

| Run | Configuration | Goal |
| --- | --- | --- |
| B0 | 1 thread, chunk 200 | Baseline correctness, identify bottleneck |
| B1 | 1 thread, chunk 500 | Measure commit interval impact |
| B2 | 2 chunk threads, chunk 500 | Test low-level concurrency |
| B3 | 4 chunk threads, chunk 500 | Check new bottlenecks and DB pool |
| B4 | Local partitioning, 4 partitions | Compare isolated reader state model |
| B5 | Remote workers with bounded queue | Inspect manager/worker backlog, reply latency |

**Only run B2/B3 if the reader/writer and checkpointing are genuinely safe for a multi-threaded step.** Without restartability guarantees, skip that path and test local partitioning on splittable input.

### 12.4. Illustrative Results Table

| Config | End-to-End Input/s | Processor Mean | DB Pool Pending | Notes |
| --- | ---: | ---: | --- | --- |
| 1 thread | 420 | 1.8 ms | low | Baseline |
| 2 threads | 770 | 1.9 ms | low | Improved |
| 4 threads | 1,210 | 2.3 ms | medium | Near sweet spot |
| 8 threads | 1,150 | 3.7 ms | high | Contention rising |
| 4 partitions | 1,260 | 2.2 ms | medium | Better reader isolation |

These figures are **hypothetical to illustrate reading benchmark output**, not official Spring Batch results. A configuration with higher input/s that suffers rollbacks, duplicates, or broken restarts **must not be considered optimal**.

### 12.5. Compare Using True Business Throughput

```text
Good business throughput = valid business items
                           processed and committed correctly
                           / wall-clock duration
```

If test A writes 1,000,000 items with 5% errors/duplicates while test B writes 950,000 items cleanly per policy, do not declare A better based on a higher `readCount`. Compare only runs that **PASS all business invariants**.

## 13. Testing: Formulas, Filters, and Retries

### 13.1. Unit Testing the Reader Meter

A fake `ItemStreamReader` returning three items then EOF:

```java
final class InMemoryReader implements ItemStreamReader<Integer> {
    private final Iterator<Integer> items =
            List.of(10, 20, 30).iterator();

    @Override public Integer read() {
        return items.hasNext() ? items.next() : null;
    }

    @Override public void open(ExecutionContext context) {}
    @Override public void update(ExecutionContext context) {}
    @Override public void close() {}
}
```

Test:

```java
@Test
void countsOnlyNonNullReaderItems() throws Exception {
    SimpleMeterRegistry registry = new SimpleMeterRegistry();

    MeteredItemStreamReader<Integer> reader =
            new MeteredItemStreamReader<>(
                    new InMemoryReader(), registry);

    ExecutionContext context = new ExecutionContext();
    reader.open(context);

    assertEquals(10, reader.read());
    assertEquals(20, reader.read());
    assertEquals(30, reader.read());
    assertNull(reader.read());
    reader.close();

    assertEquals(
            3.0,
            registry.counter("batch.stage.items",
                    "stage", "read",
                    "outcome", "item").count());

    assertEquals(
            1.0,
            registry.counter("batch.stage.events",
                    "stage", "read",
                    "outcome", "eof").count());
}
```

This mock reader **does not test real restartability**; it only verifies item and EOF meter counts. For production readers, test `ItemStream.open/update/close` with `ExecutionContext` across restarts.

### 13.2. Unit Testing Processor Filters and Exceptions

```java
@Test
void separatesAttemptsEmitsFiltersAndErrors() throws Exception {
    SimpleMeterRegistry registry = new SimpleMeterRegistry();

    ItemProcessor<Integer, Integer> delegate = value -> {
        if (value < 0) {
            throw new IllegalArgumentException("Invalid value");
        }
        return value % 2 == 0 ? value * 10 : null;
    };

    MeteredItemProcessor<Integer, Integer> processor =
            new MeteredItemProcessor<>(delegate, registry);

    assertEquals(20, processor.process(2));
    assertNull(processor.process(3));
    assertThrows(IllegalArgumentException.class,
            () -> processor.process(-1));

    assertEquals(3.0, registry.counter(
            "batch.stage.items", "stage", "process",
            "outcome", "attempt").count());

    assertEquals(1.0, registry.counter(
            "batch.stage.items", "stage", "process",
            "outcome", "emitted").count());

    assertEquals(1.0, registry.counter(
            "batch.stage.items", "stage", "process",
            "outcome", "filtered").count());

    assertEquals(1.0, registry.counter(
            "batch.stage.items", "stage", "process",
            "outcome", "error").count());
}
```

This test verifies **instrumentation semantics**, not whether metering/reporting causes side effects when a chunk rolls back. Integration tests are required.

### 13.3. Integration Testing Rollback/Restart

Use `@SpringBatchTest`, a test database persisted across two launches, an immutable input snapshot, and a fail-once writer:

1. Let the first chunk commit, then throw an error in a later chunk before commit.
2. Verify the first `JobExecution` ends `FAILED` and the DB contains only rows from committed chunks.
3. Restart with the **same identifying `JobParameters`**; the second run ends `COMPLETED`.
4. Verify `StepExecution.readCount`/`writeCount` semantics and the **final set of business keys**.
5. Compare attempt metrics: they may exceed unique items due to replays/retries.
6. Do not reset `SimpleMeterRegistry` or DB metadata between launches if the test observes aggregate attempts across restarts.

The most important assertion is that **unique committed business keys are exact**; do not assert `processor.attempts == readCount` in retry scenarios.

### 13.4. Testing Async Bounded Queues

If the architecture genuinely has a producer–queue–consumer setup, test with an intentionally slow consumer:

- Producer submits 100 items/second; consumer processes 60 items/second.
- Queue capacity is 50; verify the queue fills to threshold and the producer experiences **backpressure**/blocking per contract.
- Zero lost items and no unbounded memory growth.
- When the producer stops, the consumer drains the queue completely.
- When a worker crashes, redelivery + idempotency restore exact business keys.

**Note:** This tests a true async architecture, not `StepBuilder.taskExecutor`; adding an executor does not create a queue between reader and processor.

## 14. Performance Risks of Improper Metric Collection

### Logging Every Item

```java
// Avoid logging INFO per item in jobs with millions of records.
log.info("Processed payment {}", paymentId);
```

Millions of log lines can become **the new bottleneck**, and logs containing business IDs may pose data security risks. Use aggregate metrics, sampled logs, and targeted traces on failing items when needed.

### Timers Do Not Represent Transactions

Measuring `processor.process` alone may show a 1 ms p95 while chunk commits take 2 seconds due to DB locks. Do not rely on a processor timer to conclude the whole job must be fast. Measure **write/commit/transaction boundaries** and `JobRepository`.

### JVM-Wide Counters Are Not Per-Run

Micrometer counters accumulate over the lifetime of the registry/process. If two jobs run concurrently or the process handles multiple runs, a counter may sum multiple `JobExecution`s. Do not read a raw global counter and claim it is single-run throughput; filter with **low-cardinality** tags or snapshot counters at run start/end when no overlapping runs exist.

### Distortion from Retries

A DB error causing the processor to run 50 extra times does not mean 50 more business items were processed. Relying on `attempts/s` for capacity sizing while ignoring `business committed/s` lets a retry storm create the **illusion of rising throughput**.

### Noise from JIT, GC, and Input Caches

Cold runs can be slower due to cold start, class loading, JIT compilation, and cold DB buffer caches. Benchmarks require proper warm-up, multiple iterations, consistent snapshots/SQL plans, and reporting distributions rather than a single best number.

## 15. Scaling Decision Matrix Based on Read/Process Metrics

| Verified Observation | Try First | Avoid |
| --- | --- | --- |
| High reader latency, DB I/O bound | Indexes/queries/page size, pool tuning, snapshot layout | Blindly adding processor threads |
| CPU-heavy processor, independent items, spare CPU cores | Stateless processor, bounded parallelism, partitioning | Sharing mutable fields or unsafe cursors |
| Processor calls slow / low-quota API | Concurrency limit, batching/timeouts/backoff, valid caching | Unbounded retries, huge thread pools |
| High writer/commit latency | JDBC batching, transaction tuning, reducing hot rows | Adding threads that worsen lock contention |
| Async queue growing steadily | Increase consumer capacity if infra allows, enforce backpressure | Unbounded queues |
| Remote chunk manager reads fast, worker replies lag | Inspect worker processing/DB/broker metrics, handle late replies | Assuming every un-replied request is uncommitted |
| Skewed workload across partitions | Adjust partition key/grid size thoughtfully and test restarts | Changing partition mapping across restarts without evaluating context |
| High filter rate with fast processor | Check business rules and output rate | Mistaking low output rate for slow workers |
| Retries/rollbacks rise with concurrency | Reduce concurrency, fix deadlocks and idempotency | Using `attempts/s` as the sole KPI |
| `Read ≈ process` in sequential step | Measure per-stage latency and writer/commit | Concluding there is no bottleneck |

## 16. Production Operations Checklist

- [ ] Clearly define read rate/process rate as **attempts** or **unique committed items**, including units and window.
- [ ] Distinguish `readCount`/`writeCount`/`filterCount`/`skipCount` from method invocation counters.
- [ ] Never infer from `read rate ≈ process rate` that reader and processor have equal capacity in a sequential chunk step.
- [ ] Measure reader latency, processor latency, writer latency, and chunk commit duration.
- [ ] Account for filters, skips, retries, rollbacks, and restarts causing attempts to differ from business outputs.
- [ ] For async pipelines, monitor queue depth, queue age, arrival/completion rates, and explicit backpressure.
- [ ] For remote chunking, separate manager send/read, broker lag, worker commits, and replies; handle late replies.
- [ ] For partitioning, measure per partition and job total; check data skew and stable partition naming.
- [ ] Instrument `ItemStream` via wrappers while forwarding `open/update/close`.
- [ ] Never enable multi-threaded steps unless reader/writer and checkpoints are proven thread-safe.
- [ ] Keep meter tag cardinality bounded; never put every `paymentId`/`runId` on time series.
- [ ] Benchmark on identical snapshots, output contracts, and resources across multiple warmed-up runs.
- [ ] Protect business sinks with idempotency/unique keys and reconcile committed items after every run.
- [ ] Scale concurrency incrementally while monitoring CPU, GC, DB pools, locks, API QPS, and queue pressure.
- [ ] Have configuration rollback thresholds ready if throughput drops or errors/retries/duplicates rise.
- [ ] Pick the scaling pattern matching the real bottleneck: local chunking, multi-threaded step, parallel steps, local/remote partitioning, or remote chunking.

## 17. Self-Check Questions

**1. Why are read rate and process rate nearly identical in a sequential chunk step even when the processor is slow?** Because reader and processor execute sequentially inside the item-processing loop; the reader must wait for the processor and writer for the pipeline to advance.

**2. When does `read rate > process rate` genuinely indicate a backlog?** When producer and consumer are independent stages with a queue/buffer between them, both rates count the same unit of work over the same window, and queue/in-flight depth is confirmed to be growing.

**3. Can `processor.attempts` exceed `StepExecution.readCount`?** Yes, due to retries, rollbacks, or re-invocations of the processor; you must understand the exact semantics.

**4. Does filtering by returning `null` slow down the processor?** Not necessarily. It makes the emitted/output rate lower than the input/attempt rate; measure process latency separately.

**5. Does adding a `TaskExecutor` turn reader and processor into two independent async microservices?** No. In a multi-threaded chunk step, each chunk still runs read → process → write under step mechanics; multiple chunks simply run concurrently.

**6. If the writer uses UPSERT, does `writeCount` equal the number of new rows?** Not necessarily. The writer may update existing rows; reconcile against the business sink.

**7. If the `processDuration` timer is small yet the job is slow, what should you inspect?** Writer/commit latency, DB pools, row locks, reader I/O, metadata commits, and external systems.

**8. Why must `ItemStream` be preserved when wrapping a reader in a meter decorator?** Because `open/update/close` manage checkpoints and restartability. A wrapper implementing only `ItemReader` may prevent the delegate from receiving lifecycle callbacks unless registered separately.

## References

- [Spring Batch 5.2 — Chunk-oriented Processing](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing.html): chunk lifecycle, reader/processor/writer, and commit interval.
- [Spring Batch 5.2 — Batch Domain](https://docs.spring.io/spring-batch/reference/5.2/domain.html): `StepExecution`, counters, and checkpoints/`JobRepository`.
- [Spring Batch 5.2 — Monitoring and Metrics](https://docs.spring.io/spring-batch/reference/5.2/monitoring-and-metrics.html): Spring Batch observability and metrics integration.
- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): multi-threaded steps, partitioning, and remote chunking.
- [Spring Batch 5.2 — ItemStream](https://docs.spring.io/spring-batch/reference/5.2/readers-and-writers/item-stream.html): `open/update/close` and restartability.
- [Spring Batch 5.2 — Testing](https://docs.spring.io/spring-batch/reference/5.2/testing.html): `@SpringBatchTest` and integration testing.
- [Micrometer — Concepts, Counters](https://docs.micrometer.io/micrometer/reference/concepts/counters.html): counter rates and metric naming.
- [Micrometer — Concepts, Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): latency measurement, distributions, and time units.

**Key Takeaway:** **Read rate and process rate are two perspectives on item flow, not two numbers that automatically pinpoint a bottleneck.** In a sequential chunk-oriented step, both are limited together by **the slowest stage of the entire pipeline**. To optimize Spring Batch for large workloads, measure **stage latency, writer/commit times, retries/filters, queue/backpressure, and committed business throughput** within the same window, then choose the appropriate scaling strategy. Every throughput gain must preserve **thread safety, checkpointing, retry/restart semantics, and accurate business results**.
