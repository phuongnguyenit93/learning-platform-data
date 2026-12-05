# Micrometer Metrics for Spring Batch: Measuring Throughput, Latency, and Errors When Scaling Workloads

A Spring Batch job reading millions of records can report `COMPLETED` while taking far too long because a database connection pool is choked. Another job might record `writeCount=500000` while its writer called an external API multiple times due to retries, duplicating target data. When scaling workers from 4 to 16, application CPU stays lower than expected while transaction latency and queue wait rise. **Which metrics must you measure to know whether work is actually faster, more stable, and accurate?**

**Micrometer** provides a backend-agnostic instrumentation facade—`Counter`, `Timer`, `Gauge`, and `DistributionSummary`—while Spring Boot Actuator can export metrics to Prometheus or other monitoring backends. Spring Batch also provides built-in Job, Step, chunk, and item metrics/observations in supported versions and configurations. However, **not every counter equals committed items**, and exported metric names and tags vary across Spring Batch, Boot, Micrometer, and registry versions.

This lesson belongs to the **Metrics** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. The module aims to scale Spring Batch for large data workloads via multi-threaded steps, parallel steps, partitioning, and distributed processing models, while measuring bottlenecks, ensuring thread safety, handling retries/restarts, operating jobs, and choosing architectures matched to real resources.

**After this lesson, you will be able to:**

- Distinguish `StepExecution` counters from Micrometer meters, observations/tracing, and business reconciliation.
- Configure Spring Batch + Spring Boot Actuator + Micrometer/Prometheus for your runtime environment.
- Understand `Counter`, `Timer`, `LongTaskTimer`, `Gauge`, and histograms/percentiles.
- Instrument readers, processors, writers, chunks, and Steps without altering transactions or lifecycle behavior.
- Define low-cardinality tags and separate metrics for source DB, target DB, `JobRepository`, brokers, and workers.
- Build PromQL queries and dashboards for throughput, latency, errors/retries/skips, backpressure, and scaling efficiency.
- Explain why metrics can diverge after crashes, retries, restarts, or message redeliveries.
- Write unit/integration tests and a practical bottleneck-investigation runbook.

**Core principle:** *Metrics show how the system executes; committed business data and independent reconciliation are what confirm the work is right.*

## 1. Three Measurement Layers to Keep Separate

| Layer | Measurement source | Question | What you must NOT infer |
| --- | --- | --- | --- |
| **Framework execution** | `JobExecution`, `StepExecution`, `JobRepository` | How many items did the Job/Step read, write, filter, skip, commit, or roll back per lifecycle? | Every side effect committed accurately across all resources |
| **Runtime telemetry** | Micrometer, traces, app logs, pools, broker | How long did code run, how many callbacks fired, and are threads/queues busy? | One successful callback means the transaction committed |
| **Business correctness** | Output DB, ledger, unique keys, audit, downstream state | How many valid business operations finished, with zero missing/duplicate/corrupt values? | Merely seeing job `COMPLETED` means success |

Typical diagram:

```mermaid
flowchart LR
    SRC[("Source DB / file / API")] --> RD["ItemReader"]
    RD --> PR["ItemProcessor"]
    PR --> WR["ItemWriter"]
    WR --> TX["Chunk transaction"]
    TX --> DST[("Target DB/API")]
    RD --> OBS["Micrometer / observations"]
    PR --> OBS
    WR --> OBS
    TX --> OBS
    TX --> JR[("JobRepository")]
    JR --> EX["JobExplorer"]
    DST --> REC["Business reconciliation"]
    OBS --> DASH["Prometheus / dashboard"]
    EX --> DASH
    REC --> DASH
```

Example of a Step writing 10,000 items:

- `StepExecution.writeCount` records framework-level progress.
- A writer wrapper may observe **12,000 item attempts** due to rollbacks/retries.
- The target database may gain only 9,800 new unique rows because of 200 conflicts.
- A downstream API may receive duplicate side effects if idempotency is missing.

These four numbers **do not necessarily contradict one another**. They measure four different boundaries.

## 2. What Is Micrometer and What Does It NOT Do?

Micrometer provides an instrumentation *facade* so applications are not locked into one monitoring backend. For example, the same `Counter`/`Timer` can export to Prometheus, OTLP, or another backend depending on the configured registry.

Key components:

- **`MeterRegistry`:** where meters are registered, retrieved, and exported.
- **`Counter`:** monotonically counts cumulative events within the meter/process lifetime.
- **`Timer`:** counts observations and measures execution duration distributions.
- **`LongTaskTimer`:** tracks long *in-flight* tasks; suited to active Jobs/Steps when configured.
- **`Gauge`:** samples a current instantaneous value, such as queue depth or active connections.
- **`DistributionSummary`:** tracks distributions of non-time values, such as payload bytes or items/chunk.
- **`ObservationRegistry`:** Micrometer Observation integration point creating observation contexts; can bridge metrics and tracing depending on handlers/auto-configuration.

**Micrometer does NOT automatically:**

1. Know whether your business transaction committed in DB-A or DB-B.
2. Deduplicate messages after broker redelivery.
3. Checkpoint `ItemReader` state.
4. Make an `ItemWriter` thread-safe.
5. Atomically commit a `Counter` increment alongside `JobRepository`.
6. Preserve old in-memory counters after a JVM kill if the backend has not scraped/received them.

Separate **near-real-time telemetry** from **durable metadata** and **business ledgers**.

## 3. Choosing Meter Types by Operational Question

| Question | Suitable meter | Unit | Pitfall |
| --- | --- | --- | --- |
| How many times per second is the writer called? | `Counter` | callbacks | Callbacks may retry or roll back |
| Latency of `ItemWriter.write`? | `Timer` | seconds | Does not necessarily include chunk commit |
| How many threads are actively processing? | `Gauge` | threads | Not the number of pending requests |
| Current executor backlog? | `Gauge` | tasks | Broker/adapter queues may differ |
| How long has the Job been running? | `LongTaskTimer`/active duration | seconds | Needs proper lifecycle/cancel handling |
| How large is payload per chunk? | `DistributionSummary` | bytes/items | Does not prove output committed |
| How often did transient-error retries happen? | `Counter` with clear event | attempts/events | `onError` does not always mean a retry ran |
| Unique successful business outcomes? | Durable ledger + report/metrics | business operations | Never take naively from `afterWrite` |

**Metric names must state the true unit.** `batch.writer.items.attempted` reflects callback attempts. Only name something `business.committed` when backed by a commit confirmation contract or proper audit and deduplication.

## 4. Environment Prerequisites: Spring Batch 5.x and Spring Boot

This lesson uses Spring Batch **5.x** and common Spring Boot/Micrometer integration for illustration. For Spring Batch 6.x or newer Spring Boot/Micrometer versions, verify APIs, configuration, and **actual exported metric names**.

A Spring Boot project may need these dependencies:

```xml
<!-- Dependency versions must be managed via the Spring Boot BOM
     compatible with the pinned Spring Batch version. -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-batch</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
</dependency>
```

- `spring-boot-starter-batch` integrates Spring Batch into a Boot application.
- `spring-boot-starter-actuator` exposes management/monitoring endpoints when enabled.
- `micrometer-registry-prometheus` enables Prometheus scraping via its registry.
- For tracing, add the appropriate Micrometer Tracing bridge/exporter; **tracing does not appear automatically just by adding the Prometheus registry**.

**Never mix loose `micrometer-core` and `spring-batch-core` versions incompatible with the BOM.** Version mismatches can cause missing APIs, renamed meters, or broken instrumentation.

### Do Not Confuse "Dependencies Present" with "Data Present"

Verify:

1. Does the application have a `MeterRegistry` configured?
2. Are built-in Job/Step observations enabled and wired to the registry?
3. Are Actuator endpoints exposed and appropriately secured?
4. Is Prometheus actually scraping the target instance?
5. Has a Job/Step/Chunk actually run during the measurement window?
6. Does the registry/exporter filter or rename meter names?

Meters appear only after code/observations record data; not seeing a name on the endpoint **does not automatically mean** the framework lacks support.

## 5. Sample Actuator and Prometheus Configuration

Example `application.yml` for an internal environment:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
  endpoint:
    health:
      show-details: when_authorized
  metrics:
    tags:
      application: orders-batch
    distribution:
      percentiles-histogram:
        "batch.writer.call": true
        "batch.chunk.execution": true
```

`batch.writer.call` and `batch.chunk.execution` here are **custom example metrics from this lesson**, not Spring Batch defaults. Enabling percentile histograms increases time-series count and observability cost.

### Securing Endpoints

**Never expose `/actuator/prometheus`, `/actuator/metrics`, or sensitive endpoints to the public Internet just for quick debugging.** Ensure:

- Internal network / private scraping or endpoint security.
- Authentication/authorization appropriate for the environment.
- TLS, IP/ingress restrictions, and access auditing where required.
- Never expose `env`, config properties, or thread/heap dumps indiscriminately.
- Never put credentials, headers, or raw `ExecutionContext` into metrics.

In multi-instance deployments, Prometheus usually scrapes **each instance**, and queries aggregate by `job`/`step`/pool. **Never rely on a process-local `Counter` as the sole durable reporting source** when pods can be replaced.

## 6. Discovering Which Metrics Actually Exist

When the app is running and authorized, endpoints may support:

```text
GET /actuator/metrics
GET /actuator/metrics/spring.batch.job
GET /actuator/prometheus
```

`spring.batch.job` above is only an **example to verify**: built-in metric lists depend on framework version, `ObservationRegistry`, Boot Actuator, and exporter renaming rules.

Inspection workflow:

1. Call `/actuator/metrics` to list registered meter names.
2. Run a test Job with a reader, writer, and at least one chunk.
3. Search the list for Job/Step/item/chunk prefixes.
4. Inspect each metric to see its measurements, tags, and meter type.
5. Check `/actuator/prometheus` to see the exact exported series names.
6. Document **framework version + registry version + metric schema** in your dashboard contract.

In Spring Batch 5.x documentation, conceptual meters/observations include `spring.batch.job`, `spring.batch.step`, `spring.batch.item.read`, `spring.batch.item.process`, `spring.batch.chunk.write`, and `spring.batch.chunk`. **Do not treat that list, its tags, timer types, or availability as a guaranteed contract across every 5.x release.**

### Common Pitfall: A PromQL Query Returns "No Data"

Possible reasons:

- The corresponding Job/Step has not run yet.
- The observation handler or registry is not wired.
- The Actuator/Prometheus endpoint is not exposed.
- The meter name was transformed with `_seconds`/`_total` suffixes.
- A tag key differs from expectations.
- A `MeterFilter` dropped the meter or hit a high-cardinality cap.
- Prometheus is scraping the wrong pod/namespace/port.
- The pod exited before being scraped.

**Do not rush to add parallel custom instrumentation** before verifying whether built-in metrics already cover your needs.

## 7. How Do Built-In Observations Differ from Custom Metrics?

Spring Batch provides built-in instrumentation at many lifecycle points. Using them for a baseline makes sense, while custom metrics are still needed to track application-specific bottlenecks or semantics.

| Level | Built-in support when properly configured | Custom metrics often needed |
| --- | --- | --- |
| Job | Duration/status, active execution | Business-batch SLA, result quality |
| Step | Duration/status, active execution | Partition skew, worker pool, custom failure codes |
| Item read | Read operation duration/status | Source query/page latency, bytes/item, input lag |
| Item process | Process duration/status | Validation reasons, downstream API calls |
| Chunk/write | Chunk/write duration/status | JDBC batch size, DB lock waits, committed outcomes |
| `JobRepository` | Do not assume all DAO timers exist | Metadata write latency, serialization bytes |
| `TaskExecutor` | Depends on Spring/Boot binders | Active/queued/outstanding, admission wait |
| Broker | Depends on middleware integration | Queue age, redeliveries, request/reply lag |
| Business DB | Depends on JDBC/DB exporters | Unique committed rows, deadlocks, WAL/IO |

**Never add a custom "job completed" `Counter` if it measures the exact same thing as a built-in metric without a clear reason.** Duplicate metrics clutter dashboards; if introducing a new KPI, document its exact semantics.

### Observations and Metrics/Tracing

`ObservationRegistry` emits observation events; depending on registered handlers, they become timers/metrics or tracing spans. An observation does not guarantee **a SQL commit succeeded**, unless the instrumentation places the outcome at the proper commit boundary.

In manual Spring Batch Java config, APIs passing registries to Job/Step builders and auto-configuration vary by version. **Configure according to your pinned dependencies**, avoiding registering both built-in observations and duplicate listener timers over the exact same scope.

## 8. Counter and Timer in Spring Batch: Minimal Example

Example component with a `Counter` counting accepted handler invocations and a `Timer` measuring execution time:

```java
package example.batch.metrics;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

public final class ImportTelemetry {
    private final MeterRegistry registry;
    private final Counter attempts;
    private final Timer processingTime;

    public ImportTelemetry(MeterRegistry registry) {
        this.registry = registry;

        attempts = Counter.builder("batch.import.attempt")
                .description("Observed logical handler invocations")
                .tag("pipeline", "orders")
                .register(registry);

        processingTime = Timer.builder("batch.import.processing")
                .description("Duration of handler invocations")
                .tag("pipeline", "orders")
                .register(registry);
    }

    public void measure(Runnable action) {
        attempts.increment();
        processingTime.record(action);
    }
}
```

**Meaning:** each call to `measure` increments attempts by 1, and `Timer` records callback duration. If `action.run()` throws an exception, `Timer.record(...)` still records duration and rethrows the exception. This is **not** Spring Batch's item or transaction commit metric.

### Avoid Redundant "Count" Meters

A `Timer` already tracks observation count and total time. If you only need **handler execution count and latency**, a single `Timer` may suffice; add a separate `Counter` only when counting a distinct event—such as **rejected requests**—or honoring a separate contract.

**Never wrap `record` around a multi-hour job loop if you want item processing latency**; you lose per-item/per-chunk resolution and cannot isolate bottlenecks.

## 9. Timer: Count, totalTime, Max, and Histograms

A `Timer` exposes measurements such as:

- **`count`:** number of duration observations.
- **`totalTime`:** sum of all recorded sample durations.
- **`max`:** maximum duration per the meter implementation's semantics/time window.
- **Percentiles/histograms:** present only when explicitly configured.

In Prometheus, a timer typically generates series like `..._seconds_count`, `..._seconds_sum`, and `..._seconds_bucket` (when histogram buckets are enabled).

### Why Never Use Average as the Sole Standard?

Suppose two chunk groups share the same 100 ms average latency:

```text
A: 100,100,100,100,100 ms
B:   5,  5,  5,  5,480 ms
```

Group B has severe tail latency; if a worker times out at 300 ms, chunks in B will retry and build backlog even though its average matches A.

Observe:

- P50/P95/P99 when enough samples and appropriate histograms exist.
- Queue wait, DB connection acquisition, and transaction commits.
- Attempted/completed chunk counts and error/retry rates.
- Sample count so you never trust a P99 computed from 3 observations.

**Never sum reader P95 + processor P95 + writer P95 and call it total chunk P95.** Percentiles do not add linearly, and stages may overlap or involve nested timing.

## 10. Gauge: Current Value, Not Event Count

Example measuring `ThreadPoolTaskExecutor`:

```java
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

public final class ExecutorMeters {
    public ExecutorMeters(
            MeterRegistry registry,
            ThreadPoolTaskExecutor executor) {

        Gauge.builder("batch.worker.active", executor,
                     ThreadPoolTaskExecutor::getActiveCount)
                .description("Running executor tasks")
                .tag("pool", "orders-worker")
                .register(registry);

        Gauge.builder("batch.worker.queued", executor,
                     e -> e.getThreadPoolExecutor().getQueue().size())
                .description("Tasks waiting in executor queue")
                .tag("pool", "orders-worker")
                .register(registry);
    }
}
```

**Preconditions:** the executor bean must be `initialize()`d before calling `getThreadPoolExecutor()`, and outlive the registry/meter. With certain Micrometer gauge overloads, targets are held weakly; if garbage-collected, the series vanishes or emits `NaN`. Hold a clear bean reference rather than registering against ephemeral objects.

### Do Not Confuse Active, Queued, and In-Flight

```text
Active workers = 8
Executor queued = 12
Accepted-but-not-completed tasks = 20
Remote requests awaiting reply = 30
```

These numbers cannot always be summed because scopes may overlap. A **manager in-flight window** needs its own metric with clear request lifecycle identity. Pool gauges show **load at one layer**, not unfinished business operations across the cluster.

## 11. DistributionSummary: Payload and Chunk Sizes

Chunks of 200 items can vary wildly in byte size. `DistributionSummary` measures payload sizes to explain heap/GC behavior, broker latency, and writer throughput.

```java
import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.MeterRegistry;

public final class ChunkSizeTelemetry {
    private final DistributionSummary itemCount;
    private final DistributionSummary payloadBytes;

    public ChunkSizeTelemetry(MeterRegistry registry) {
        itemCount = DistributionSummary
                .builder("batch.chunk.items")
                .baseUnit("items")
                .tag("step", "loadOrdersStep")
                .register(registry);

        payloadBytes = DistributionSummary
                .builder("batch.chunk.payload")
                .baseUnit("bytes")
                .tag("step", "loadOrdersStep")
                .register(registry);
    }

    public void record(int count, long bytes) {
        if (count < 0 || bytes < 0) {
            throw new IllegalArgumentException("Negative size");
        }
        itemCount.record(count);
        payloadBytes.record(bytes);
    }
}
```

**Limitations:** calling `collection.size()` is not byte size. With serialized messages, capture actual byte length at the adapter; for in-RAM object graphs, profile heap sizing rather than assuming UTF-8 string length equals heap footprint.

Never dump full payloads or serialized strings into metrics; counts and byte sizes suffice for capacity analysis.

## 12. LongTaskTimer: Multi-Hour Jobs and Steps

A `Timer` records duration **when an operation finishes**; if a Job takes 6 hours, zero completed samples exist before hour six. `LongTaskTimer` helps reveal:

- How many long-running tasks are currently active.
- Total or maximum active duration depending on meter semantics.
- Which Job/Step is at risk of breaching its SLO.

```java
import io.micrometer.core.instrument.LongTaskTimer;
import io.micrometer.core.instrument.MeterRegistry;

public final class LongJobOperation implements AutoCloseable {
    private final LongTaskTimer.Sample sample;

    public LongJobOperation(MeterRegistry registry) {
        LongTaskTimer timer =
                LongTaskTimer.builder("batch.custom.job.active")
                        .tag("job_type", "orders-import")
                        .register(registry);
        this.sample = timer.start();
    }

    @Override
    public void close() {
        sample.stop();
    }
}
```

`LongJobOperation` is an application helper, not automatically attached to a Spring Batch Job. Use `try-with-resources` or proper lifecycle hooks to ensure `sample.stop()` runs even on failure.

**If the JVM crashes** before cleanup, in-process timer state dies with the process. Backend scraping/retention governs what remains visible; never replace `JobRepository` with a `LongTaskTimer` to decide whether a job is still running or completed. Spring Batch versions may already expose active Job/Step observations—check before adding a redundant custom `LongTaskTimer`.

## 13. Durable Counters in StepExecution

`StepExecution` holds several framework-managed counters:

| Field/API | Typical semantics | Should NOT replace |
| --- | --- | --- |
| `getReadCount()` | Items successfully read per lifecycle | SQL rows fetched / committed output |
| `getWriteCount()` | Items recorded by writer per contribution/commit lifecycle | Unique business outputs in external systems |
| `getFilterCount()` | Items where processor returned `null` | Process skips |
| `getReadSkipCount()` | Read skips per policy | Retry attempts |
| `getProcessSkipCount()` | Process skips per policy | Unskipped validation failures |
| `getWriteSkipCount()` | Write skips per policy | Permanently failed DB rows |
| `getSkipCount()` | Sum of all three skip categories | Unique records excluded across all restarts |
| `getCommitCount()` | Chunk commit count per Step lifecycle | Database-wide transactions |
| `getRollbackCount()` | Chunk rollback count | Retry count |
| `getReadSkipCount()+...` | Execution-scoped sum | Global error budget across all partitions |

Spring Batch persists metadata in `JobRepository` at transaction/checkpoint boundaries. It is valuable for post-mortem audits, **not as a near-real-time per-item stream**.

**Status differs from counters:** `StepExecution.getStatus()` returns `BatchStatus` (e.g., `COMPLETED`, `FAILED`, `STOPPED`), while `getExitStatus()` supplies detailed `ExitStatus` for job flow control. Neither replaces target-data verification. `BatchStatus.COMPLETED` can accompany valid skips or external side effects needing reconciliation.

### No Equivalent Built-In Durable `retryCount`

`StepExecution` provides no standard `getRetryCount()` alongside `getSkipCount()`. If you need retry counts, instrument the actual retry engine and specify the unit: **item, chunk, HTTP request, SQL transaction, or broker message**.

`RetryListener.onError(...)` counts **failed attempts**, yet a terminal failure can occur without any subsequent retry. Never label a Counter incremented in `onError` as `actual_retry_total`.

## 14. Reading StepExecution Counters with JobExplorer

`JobExplorer` is a **read-only** API for querying Job/Step executions from the repository. Example:

```java
import java.util.Comparator;
import org.springframework.batch.core.JobExecution;
import org.springframework.batch.core.StepExecution;
import org.springframework.batch.core.explore.JobExplorer;

public final class PersistedStepMetricsInspector {
    private final JobExplorer explorer;

    public PersistedStepMetricsInspector(JobExplorer explorer) {
        this.explorer = explorer;
    }

    public void report(long jobExecutionId) {
        JobExecution job = explorer.getJobExecution(jobExecutionId);
        if (job == null) {
            throw new IllegalArgumentException("Unknown JobExecution");
        }

        job.getStepExecutions().stream()
                .sorted(Comparator.comparing(StepExecution::getId))
                .forEach(step -> System.out.printf(
                    "jobExecutionId=%d stepExecutionId=%d step=%s "
                    + "status=%s read=%d write=%d filter=%d "
                    + "skip=%d rollback=%d commit=%d%n",
                    jobExecutionId,
                    step.getId(),
                    step.getStepName(),
                    step.getStatus(),
                    step.getReadCount(),
                    step.getWriteCount(),
                    step.getFilterCount(),
                    step.getSkipCount(),
                    step.getRollbackCount(),
                    step.getCommitCount()));
    }
}
```

IDs distinguish `StepExecution`s sharing the same name across restarts. In partitioning, a manager Step may **aggregate** worker counts. **Never add manager aggregates and worker counts together as if they were two separate sets of work.**

### Distinguish Three Report Levels

1. **`StepExecution`:** counts for one specific execution.
2. **`JobInstance`:** history of multiple `JobExecution`s across restarts; may include replays.
3. **Business batch/snapshot:** unique committed operations after deduplication/reconciliation.

Never blindly sum `writeCount` across all old and new `StepExecution`s and call it unique completed orders.

## 15. Measuring ItemReader Callback Latency with a Wrapper

To time a specific reader (JDBC query, file read, API call), wrap `ItemStreamReader<T>`. This decorator measures **call duration and outcome** without altering payloads:

```java
package example.batch.metrics;

import java.util.Objects;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.batch.item.ExecutionContext;
import org.springframework.batch.item.ItemStreamReader;

public final class MeasuredReader<T>
        implements ItemStreamReader<T> {

    private final ItemStreamReader<T> delegate;
    private final MeterRegistry registry;
    private final Timer itemReturned;
    private final Timer endOfInput;
    private final Timer readError;

    public MeasuredReader(ItemStreamReader<T> delegate,
                          MeterRegistry registry,
                          String logicalStepName) {
        this.delegate = Objects.requireNonNull(delegate);
        this.registry = Objects.requireNonNull(registry);

        itemReturned = timer("item", logicalStepName);
        endOfInput = timer("eof", logicalStepName);
        readError = timer("error", logicalStepName);
    }

    private Timer timer(String result, String step) {
        return Timer.builder("batch.reader.call")
                .tag("step", step)
                .tag("result", result)
                .register(registry);
    }

    @Override
    public T read() throws Exception {
        Timer.Sample sample = Timer.start(registry);
        Timer target = readError;
        try {
            T value = delegate.read();
            target = value == null ? endOfInput : itemReturned;
            return value;
        } finally {
            sample.stop(target);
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

**Semantics:**

- `result=item` when `read()` returns an item.
- `result=eof` when `read()` returns `null`; do not count `null` as an item.
- `result=error` when `read()` throws an exception; records the failed attempt.
- The `Timer` wraps the `read()` callback; **it does not necessarily cover whole transactions or SQL networking in other layers**.
- `open/update/close` delegate directly to preserve `ItemStream` state/restarts. To measure them, use separate meters without altering ordering or lifecycle.

**Important:** if the underlying reader is not thread-safe, the decorator does not make it thread-safe. In multi-threaded Steps, verify sharing, read synchronization, and **commit order**; `@StepScope` does not create one reader per thread.

### When the Reader Wraps a Composite Delegate

Ensure the Step receives a bean/decorator exposing `ItemStream`, or use `.stream(...)` to register the underlying stream properly. Never register the same stream twice and trigger duplicate `open/update/close` calls.

## 16. Measuring ItemProcessor: Filter Differs from Failure

An `ItemProcessor<I,O>` can:

- Return a normal output item.
- Return `null` to filter.
- Throw an exception handled by retry/skip/fail policies.

Decorator example measuring callback duration and outcome:

```java
package example.batch.metrics;

import java.util.Objects;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.batch.item.ItemProcessor;

public final class MeasuredProcessor<I, O>
        implements ItemProcessor<I, O> {

    private final ItemProcessor<I, O> delegate;
    private final MeterRegistry registry;
    private final Timer processed;
    private final Timer filtered;
    private final Timer failed;

    public MeasuredProcessor(
            ItemProcessor<I, O> delegate,
            MeterRegistry registry,
            String logicalStepName) {

        this.delegate = Objects.requireNonNull(delegate);
        this.registry = Objects.requireNonNull(registry);
        processed = timer(logicalStepName, "processed");
        filtered = timer(logicalStepName, "filtered");
        failed = timer(logicalStepName, "error");
    }

    private Timer timer(String step, String result) {
        return Timer.builder("batch.processor.call")
                .tag("step", step)
                .tag("result", result)
                .register(registry);
    }

    @Override
    public O process(I item) throws Exception {
        Timer.Sample sample = Timer.start(registry);
        Timer result = failed;

        try {
            O output = delegate.process(item);
            result = output == null ? filtered : processed;
            return output;
        } finally {
            sample.stop(result);
        }
    }
}
```

**Never call `processor` returning `null` a skip.** Filtering is a normal logical outcome; `StepExecution.filterCount` is separate from `processSkipCount`. Moreover, retries/rollbacks can re-run the processor on the same item; timer/callback counts **do not equal unique items**.

## 17. Measuring ItemWriter: Attempts Differ from Committed Rows

Time writer callbacks and count items passed into the writer:

```java
package example.batch.metrics;

import java.util.Objects;
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.batch.item.Chunk;
import org.springframework.batch.item.ItemWriter;

public final class MeasuredWriter<T> implements ItemWriter<T> {

    private final ItemWriter<T> delegate;
    private final MeterRegistry registry;
    private final Timer callSuccess;
    private final Timer callFailure;
    private final Counter itemsAttempted;

    public MeasuredWriter(
            ItemWriter<T> delegate,
            MeterRegistry registry,
            String step) {

        this.delegate = Objects.requireNonNull(delegate);
        this.registry = Objects.requireNonNull(registry);

        callSuccess = Timer.builder("batch.writer.call")
                .tag("step", step)
                .tag("result", "returned")
                .register(registry);

        callFailure = Timer.builder("batch.writer.call")
                .tag("step", step)
                .tag("result", "error")
                .register(registry);

        itemsAttempted = Counter.builder(
                    "batch.writer.items.attempted")
                .description("Items passed to writer callbacks")
                .tag("step", step)
                .register(registry);
    }

    @Override
    public void write(Chunk<? extends T> chunk) throws Exception {
        itemsAttempted.increment(chunk.size());
        Timer.Sample sample = Timer.start(registry);
        boolean returned = false;
        try {
            delegate.write(chunk);
            returned = true;
        } finally {
            sample.stop(returned ? callSuccess : callFailure);
        }
    }
}
```

### What Exactly Does This Wrapper Measure?

- `itemsAttempted` increments when the writer callback is invoked, **even if the delegate fails**.
- `result=returned` means the callback returned normally—**it does not guarantee the transaction committed**.
- `Timer` measures writer callback duration, which may exclude transaction commit, `JobRepository` metadata updates, or broker replies.
- A chunk rollback followed by retry increments attempts for the same business item multiple times.
- With JDBC UPSERTs, row conflict/update counts still differ from unique outputs.
- If the delegate also implements `ItemStream` or `StepListener`, a plain `ItemWriter` wrapper does not forward those extra lifecycle interfaces automatically; register the delegate appropriately when building the Step or keep all interfaces in the decorator.

**Never name this wrapper's counts `business.committed.rows`.**

## 18. ChunkListener: Observing Chunk Completion and Duration

`ChunkListener` offers `beforeChunk`, `afterChunk`, and `afterChunkError`. You can time chunks across their lifecycle:

```java
package example.batch.metrics;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.batch.core.ChunkListener;
import org.springframework.batch.core.scope.context.ChunkContext;

public final class ChunkMetricsListener implements ChunkListener {

    private static final String TIMER_START =
            "application.chunk.timer.start";

    private final MeterRegistry registry;
    private final Timer successDuration;
    private final Timer failureDuration;
    private final Counter successEvents;
    private final Counter failureEvents;

    public ChunkMetricsListener(MeterRegistry registry, String step) {
        this.registry = registry;

        successDuration = Timer.builder("batch.chunk.execution")
                .tag("step", step).tag("result", "success")
                .register(registry);
        failureDuration = Timer.builder("batch.chunk.execution")
                .tag("step", step).tag("result", "error")
                .register(registry);

        successEvents = Counter.builder("batch.chunk.event")
                .tag("step", step).tag("result", "success")
                .register(registry);
        failureEvents = Counter.builder("batch.chunk.event")
                .tag("step", step).tag("result", "error")
                .register(registry);
    }

    @Override
    public void beforeChunk(ChunkContext context) {
        // Context belongs to the chunk lifecycle; avoid mutable singleton
        // fields since the Step may execute across multiple threads.
        context.setAttribute(TIMER_START, Timer.start(registry));
    }

    @Override
    public void afterChunk(ChunkContext context) {
        stop(context, successDuration);
        successEvents.increment();
    }

    @Override
    public void afterChunkError(ChunkContext context) {
        stop(context, failureDuration);
        failureEvents.increment();
    }

    private void stop(ChunkContext context, Timer target) {
        Object sample = context.removeAttribute(TIMER_START);
        if (sample instanceof Timer.Sample timed) {
            timed.stop(target);
        }
    }
}
```

This pattern assumes Spring Batch 5.x `ChunkContext` and lifecycle callbacks; test against your pinned version. `removeAttribute` avoids retaining samples past the callback. If a hard crash destroys the context/callback, no sample is recorded—an inherent limit of in-process metrics.

### Do Not Equate Chunk Callbacks with DB Commits

- `afterChunk` normally runs after a successful chunk transaction.
- Another database's transaction or external API side effect **does not automatically join an atomic commit**.
- The metrics backend is not transactionally atomic with the DB or `JobRepository`.
- `afterChunkError` does not mean one callback equals one DB row rolled back.
- If the JVM crashes after DB commit but before the callback/export, metrics underreport reality.
- During rollbacks/retries on the same logical chunk, error/success events can exceed logical input chunks.

Measure **committed business row** throughput via durable output state/ledgers and independent reconciliation—not solely via a `Counter` in `afterChunk`.

## 19. Wiring Custom Listeners and Decorators into a Step

Spring Batch 5.x Java config example using existing `JobRepository`, `PlatformTransactionManager`, and business beans:

```java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.ItemStreamReader;
import org.springframework.batch.item.ItemWriter;
import org.springframework.context.annotation.Bean;
import org.springframework.transaction.PlatformTransactionManager;
import io.micrometer.core.instrument.MeterRegistry;

@Bean
public Step measuredOrdersStep(
        JobRepository jobRepository,
        PlatformTransactionManager txManager,
        ItemStreamReader<RawOrder> sourceReader,
        ItemProcessor<RawOrder, NormalizedOrder> normalize,
        ItemWriter<NormalizedOrder> dbWriter,
        MeterRegistry registry) {

    var reader = new MeasuredReader<>(
            sourceReader, registry, "ordersStep");
    var processor = new MeasuredProcessor<>(
            normalize, registry, "ordersStep");
    var writer = new MeasuredWriter<>(
            dbWriter, registry, "ordersStep");

    return new StepBuilder("ordersStep", jobRepository)
            .<RawOrder, NormalizedOrder>chunk(200, txManager)
            .reader(reader)
            .processor(processor)
            .writer(writer)
            .listener(new ChunkMetricsListener(registry, "ordersStep"))
            .build();
}
```

`RawOrder`, `NormalizedOrder`, and the reader/processor/writer beans are application models/beans you define separately. This snippet focuses on instrumentation and is **not a standalone runnable project**.

### Pre-Deployment Checks

1. `MeasuredReader` preserves `ItemStream.open/update/close` so checkpoints are never lost.
2. Does the writer delegate implement `ItemStream` or other listeners? If so, register it properly so lifecycle hooks are not dropped.
3. Never emit both built-in and custom timers under the same metric name/tags with differing semantics.
4. Are processor, writer, and reader genuinely thread-safe under your concurrency model?
5. `Timer.record`/`Counter.increment` must never alter exception propagation.
6. Never put raw inputs/orders, SQL params, or credentials into meter tags.
7. Keep meter names and label schemas backward-compatible across deployments.

## 20. End of Job/Step: Reporting Per-Execution Counters

A Step listener can log a summary when execution finishes:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.batch.core.ExitStatus;
import org.springframework.batch.core.StepExecution;
import org.springframework.batch.core.StepExecutionListener;

public final class SafeStepSummaryListener
        implements StepExecutionListener {

    private static final Logger log =
            LoggerFactory.getLogger(SafeStepSummaryListener.class);

    @Override
    public ExitStatus afterStep(StepExecution step) {
        log.info("event=batch_step_summary "
                + "step={} stepExecutionId={} status={} "
                + "read={} write={} filter={} readSkip={} "
                + "processSkip={} writeSkip={} commit={} rollback={}",
            step.getStepName(),
            step.getId(),
            step.getStatus(),
            step.getReadCount(),
            step.getWriteCount(),
            step.getFilterCount(),
            step.getReadSkipCount(),
            step.getProcessSkipCount(),
            step.getWriteSkipCount(),
            step.getCommitCount(),
            step.getRollbackCount());
        return null;
    }
}
```

`return null` means the listener leaves the existing `ExitStatus` untouched. **Never dump `ExecutionContext`, `JobParameters`, or raw exception messages to logs** without classifying sensitive data first.

An `afterStep` callback **may never execute on a hard JVM crash**. For reliable final reports, job monitors should query `JobRepository` via `JobExplorer` once state is reconciled.

### Why Not Export These Counters Directly as a `Gauge` Tagged with `stepExecutionId`?

Every new `StepExecution` creates a new time series that can linger in the backend. A `Gauge` is also transient process state that disappears when a pod dies. Instead:

- Log/store per-execution summaries in access-controlled logs or audit DBs.
- Emit aggregated metrics by **logical step type/status** with low cardinality.
- Drill down by execution ID via logs/`JobRepository` when investigating.

## 21. Skip Metrics: Reading Metadata and Tracking Events Separately

In a fault-tolerant Step, `SkipListener` exposes `onSkipInRead(Throwable)`, `onSkipInProcess(I, Throwable)`, and `onSkipInWrite(O, Throwable)`. They work well for near-real-time telemetry, while `StepExecution.getReadSkipCount()`, `getProcessSkipCount()`, and `getWriteSkipCount()` are **framework counters** persisted in `JobRepository` per execution lifecycle.

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.batch.core.SkipListener;

public final class SkipEventMeters<I, O> implements SkipListener<I, O> {

    private final Counter read;
    private final Counter process;
    private final Counter write;

    public SkipEventMeters(MeterRegistry registry, String step) {
        read = counter(registry, step, "read");
        process = counter(registry, step, "process");
        write = counter(registry, step, "write");
    }

    private Counter counter(
            MeterRegistry registry, String step, String phase) {
        return Counter.builder("batch.item.skip.callback")
                .description("Observed skip callbacks, not unique records")
                .tag("step", step).tag("phase", phase)
                .register(registry);
    }

    @Override
    public void onSkipInRead(Throwable t) {
        read.increment();
    }

    @Override
    public void onSkipInProcess(I item, Throwable t) {
        process.increment();
    }

    @Override
    public void onSkipInWrite(O item, Throwable t) {
        write.increment();
    }
}
```

**Never sum `SkipListener` callbacks and `StepExecution.skipCount`** and call that unique errors. A callback can fire right before the process dies unscraped, and replays/restarts can fire extra events. For read parse errors, no item object exists to extract a business key. `processor` returning `null` is a **filter**, not a skip.

If you need **exactly-once counts of skipped business records**, use a quarantine/audit table with unique keys, snapshot IDs, and deduplication rules—not just a listener `Counter`.

## 22. Retry Metrics: Failed Attempts Differ from Actual Retries

In Spring Retry, `RetryListener.onError` normally observes every failing attempt; it **does not prove a follow-up retry actually started**.

| Retry operation | Failed attempts | Additional attempts after initial try | Skips |
| --- | ---: | ---: | --- |
| Succeeds on try 1 | 0 | 0 | 0 |
| Fails try 1, succeeds try 2 | 1 | 1 | 0 |
| Fails twice, succeeds try 3 | 2 | 2 | 0 |
| Fails all 3 attempts, budget exhausted | 3 | 2 | Depends on `SkipPolicy` |
| Non-retryable fails on try 1 | 1 | 0 | Depends on `SkipPolicy` |

Separate four custom-defined metrics:

- `attempt_failure_total`: an attempt threw an error.
- `retry_attempt_started_total`: an additional attempt actually began.
- `retry_exhausted_total`: a retry operation exhausted its budget.
- `retry_recovered_total`: an operation failed at least once and then succeeded.

**Never use `StepExecution.rollbackCount` as retry count**. Rollbacks can come from write-skip recovery, transaction timeouts, or terminal failures; retries can also occur in HTTP clients or brokers outside Spring Batch.

With layered retries, label `retry_layer=batch/http/db/broker` in your metric catalog and never count broker redeliveries as item-level retries unless units align.

## 23. Transaction Trap: Counters Increment Even When the DB Rolls Back

```text
Writer receives 200 items and Counter += 200.
Writer runs DML inside the transaction.
Final DML hits a deadlock or constraint error.
Transaction rolls back.
Micrometer Counter still incremented.
Output DB has zero committed rows from this attempt.
```

This is **not a Micrometer bug**. An in-process metric increment does not share a transaction with the business database.

### Is `afterCommit` Better?

Spring Framework allows registering `TransactionSynchronization.afterCommit` with the active transaction manager:

```java
import io.micrometer.core.instrument.Counter;
import org.springframework.transaction.support.TransactionSynchronization;
import org.springframework.transaction.support.TransactionSynchronizationManager;

public final class PostCommitSignal {
    private final Counter completedChunkSignals;

    public PostCommitSignal(Counter completedChunkSignals) {
        this.completedChunkSignals = completedChunkSignals;
    }

    public void registerOncePerChunk() {
        if (!TransactionSynchronizationManager
                .isSynchronizationActive()
                || !TransactionSynchronizationManager
                .isActualTransactionActive()) {
            throw new IllegalStateException("Expected active transaction");
        }

        TransactionSynchronizationManager.registerSynchronization(
                new TransactionSynchronization() {
                    @Override
                    public void afterCommit() {
                        completedChunkSignals.increment();
                    }
                });
    }
}
```

**Understand the limits before using this:**

1. `registerOncePerChunk` must be called **once per chunk transaction**, never inside an item loop.
2. `afterCommit` observes the Spring-managed transaction; it does not prove external APIs or other DBs committed simultaneously.
3. If the process crashes between DB commit and callback/export, the metric is still missed.
4. If the network drops right during commit, outcome may be uncertain; query durable state/ledgers.
5. Never run slow work, make network calls, or throw exceptions inside this callback just to increment a metric.

Using `afterCommit` improves timing, yet **still does not deliver an exactly-once durable business counter**. For auditing, write to output/ledger/outbox tables in the DB transaction and reconcile business keys.

## 24. Metric Catalog: Define Clear Contracts and Units

A metric contract should specify:

| Field | Example | Why it is needed |
| --- | --- | --- |
| Name | `batch.writer.items.attempted` | Identity |
| Meter type | Counter | Tells whether to use `rate`/`increase` |
| Unit | items | Prevents mixing items, chunks, and messages |
| Increment boundary | When `ItemWriter.write` is called | Exposes retries/rollbacks |
| Scope | JVM and logical Step | Cross-pod aggregation |
| Labels | `step`, `result` | Cardinality control |
| Reset semantics | On pod/process restart | Prevents broken queries |
| Reliability | Best-effort, non-transactional | Prevents misuse as a business ledger |
| Owner/version | Batch team / v1 | Compatibility governance |

Custom names defined in this lesson:

| Metric | Type | Semantics |
| --- | --- | --- |
| `batch.reader.call` | Timer | Reader callback duration/outcome |
| `batch.processor.call` | Timer | Processor callback duration/filter/error |
| `batch.writer.call` | Timer | Writer callback duration, not guaranteed committed |
| `batch.writer.items.attempted` | Counter | Items passed through writer attempts |
| `batch.chunk.execution` | Timer | Chunk callback duration |
| `batch.chunk.event` | Counter | Observed chunk success/error callbacks |
| `batch.item.skip.callback` | Counter | Observed skip callbacks |
| `batch.worker.active` | Gauge | Active executor tasks |
| `batch.worker.queued` | Gauge | Queued executor tasks |

**Never register two meters with the same name/tags but different types or units**—such as both a `Timer` and a `Counter` named `batch.chunk.execution`. Keep metric names stable by schema; switching from attempt semantics to committed semantics requires a new name or dashboard migration.

## 25. Tag Cardinality: Where Monitoring Easily Overloads

Every unique label-value combination creates a distinct time series. With 20 jobs × 12 steps × 3 results × 5 error groups × 4 pools, there are **14,400 theoretical combinations** before multiplying by instances and histogram buckets.

| Dimension | Recommendation | Why |
| --- | --- | --- |
| `application` | Yes | Identifies service |
| `job_name` | Yes, if small set | Groups workflow |
| `logical_step` | Yes, if normalized | Compares stages |
| `result`/`phase` | Yes | Bounded set |
| `error_group` | Yes with allowlist | validation/transient/io/other |
| `db_role` | Yes | source/target/repository |
| `worker_pool` | Conditionally | Bounded set |
| `partition_name` | Avoid if very numerous | Multiplies series |
| `jobExecutionId`/`stepExecutionId` | No | Grows with every run |
| `itemId`/`chunkId`/`correlationId` | No | Extremely high cardinality |
| `tenantId` | Caution | Multiplies series; may be sensitive |
| Exception message, raw SQL | No | Cardinality and data leakage |
| Passwords, tokens, Authorization | **Absolutely never** | Credential leakage |

To investigate individual executions, partitions, or items, use **access-controlled structured logs/traces** rather than attaching IDs to time-series labels.

### Never Tag Raw Exception Messages

```java
// Wrong: exception messages can contain SQL/PII/credentials.
Counter.builder("batch.error")
        .tag("error", exception.getMessage())
        .register(registry).increment();
```

Use a bounded classifier:

```java
public enum ErrorGroup {
    VALIDATION, TRANSIENT_DATABASE,
    TRANSIENT_NETWORK, CONFIGURATION, OTHER
}

public ErrorGroup classify(Throwable error) {
    if (error instanceof org.springframework.dao
            .TransientDataAccessException) {
        return ErrorGroup.TRANSIENT_DATABASE;
    }
    return ErrorGroup.OTHER;
}
```

This is illustrative; production code should classify domain exceptions and root causes accurately without turning all errors into `skippable` just to keep jobs green.

## 26. HikariCP, Database, and JobRepository: Three Bottleneck Sources

A job may talk to distinct datasources:

```mermaid
flowchart LR
    B["Spring Batch Step"] --> SRC[("Source DB\nreader queries")]
    B --> DST[("Target DB\nwriter / commit")]
    B --> JR[("JobRepository\nmetadata/checkpoint")]
    SRC --> DBM["DB metrics"]
    DST --> DBM
    JR --> DBM
    B --> APP["Micrometer runtime"]
    APP --> DASH["Dashboard"]
    DBM --> DASH
```

Monitor all three roles:

- **Source:** SQL query/fetch latency, buffer cache, I/O, connection acquisition.
- **Target:** writer/commit latency, lock waits, WAL/IO, UPSERT conflicts, pool pending.
- **`JobRepository`:** `StepExecution`/context serialization and update latency, metadata locks, transaction throughput.

HikariCP is typically instrumented by Spring Boot/Micrometer for active/idle/pending/max connections when configured. **Verify actual names and tags on the endpoint** instead of assuming every deployment emits one exact `hikaricp_connections_pending` name.

### Symptoms

| Signal | Possible cause | Check next |
| --- | --- | --- |
| High Hikari pending | Pool cap or long-held connections | Transactions/locks, pool budget |
| Writer P95 rises, DB lock waits rise | Contention | SQL/indexes/chunk size |
| Reader latency rises, writer idle | Source bottleneck | Query plans/fetch size |
| High `JobRepository` latency | Metadata bottleneck | Context size, repository locks |
| High app CPU, idle DB | CPU-bound processor | CPU profiles/GC |
| High DB CPU/I/O, plateaued goodput | DB saturation | SQL/IO/WAL, retry load |
| High broker lag | Slow consumers/replies | Remote worker/broker metrics |

### Database-Wide Counters Are Not Per-Job Counters

PostgreSQL `pg_stat_database.xact_commit`, `xact_rollback`, and `tup_inserted` measure database-wide activity, including `JobRepository` and other applications. **Never attribute total database TPS to one `JobExecution`** on a shared database.

```sql
SELECT clock_timestamp() AS observed_at,
       datname, xact_commit, xact_rollback,
       tup_inserted, tup_updated, tup_deleted,
       deadlocks, blks_hit, blks_read
FROM pg_stat_database
WHERE datname = current_database();
```

Take deltas across two snapshots/transactions rather than resetting production stats for benchmarks. `pg_stat_statements` and `pg_stat_activity` (with proper permissions/extensions) help pinpoint hot SQL and waits.

## 27. Backpressure: Executor Queues Differ from In-Flight Requests

Across multi-threaded Steps, partitioning, and remote chunking, separate:

- `active_workers`: currently running workers.
- `executor_queued_tasks`: accepted tasks waiting in the executor.
- `admission_wait_seconds`: producer blocked waiting for a slot.
- `inflight_chunks`: logical chunks accepted and not yet terminal per contract.
- `broker_queue_age`: oldest pending message.
- `remote_reply_wait_seconds`: time manager waits for replies.

```text
8 worker threads running
12 tasks queued in executor
20 remote requests without terminal confirmation
```

Never blindly sum all three because **scopes overlap**. A local Step has outstanding=20 with active=8; a remote manager also has 20 requests awaiting replies. Raising worker concurrency will not raise throughput if the DB is already lock-contended.

**Protect systems with bounded queues/windows**, not metrics alone. When queues saturate, alerts aid diagnosis; admission control is what actually curbs producer pressure.

## 28. Partitioning: Per-Worker Metrics Without Double-Counting

In local/remote partitioning:

- The manager coordinates multiple worker `StepExecution`s.
- Each worker maintains its own read/write/skip/rollback counts and context.
- The manager `PartitionStep` can aggregate counters from workers.

```mermaid
flowchart TB
    M["Manager PartitionStep"] --> W1["workerStep:range-000"]
    M --> W2["workerStep:range-001"]
    M --> W3["workerStep:range-002"]
    W1 --> AG["StepExecution aggregation"]
    W2 --> AG
    W3 --> AG
    AG --> M
    W1 --> OUT[("Target DB")]
    W2 --> OUT
    W3 --> OUT
```

**Pitfall:** summing the manager's aggregated `writeCount` together with the workers' `writeCount` counts the exact same work twice.

To aggregate cleanly:

1. Pick **one canonical source** for Step counters: manager aggregate **or** the verified worker set.
2. Use the logical Step name in low-cardinality metrics.
3. Put `StepExecutionId`/partition name in logs/`JobRepository` for drill-down, never in unbounded metric labels.
4. Separate old and new `StepExecution`s across restarts.
5. Measure stragglers/partition skew via per-partition duration and business throughput in audits/logs.

### Resources Are Cluster-Wide

10 pods × 12 JDBC connections/pod = 120 potential connections from that workload alone, excluding other services. **Never judge DB capacity from one idle pool on a single worker.**

## 29. Remote Chunking: Request Throughput Is Not Business Goodput

In remote chunking:

```mermaid
sequenceDiagram
    participant M as Manager reader
    participant Q as Request broker
    participant W as Worker handler
    participant DB as Worker DB
    participant R as Reply broker
    M->>Q: ChunkRequest
    Q->>W: Deliver/redeliver
    W->>DB: Process/write/commit
    W->>R: ChunkResponse
    R->>M: Reply accepted
    Note over M,DB: Metrics at each stage have different units
```

Keep measurements separate:

| Metric | What it measures |
| --- | --- |
| Published requests/s | Manager dispatch attempts |
| Received requests/s | Worker deliveries, including redeliveries |
| Worker write attempts/s | Writer invocations |
| Worker target DB commits/s | Transactions on target DB |
| Replies accepted/s | Terminal outcomes seen by manager per protocol |
| Unique business rows/s | Committed/reconciled output |

A worker may commit to the DB and then lose its reply; manager timeouts/retries boost publishes and attempts while unique outcomes stay flat. **Message ACK/reply and DB commit are not atomic with each other.**

Broker message IDs / `ChunkRequest.sequence` handle transport correlation per protocol—they are not stable business idempotency keys across `JobExecution` restarts.

## 30. Restarts: In-Process Counters Reset While JobRepository Keeps Metadata

```text
09:00 pod A starts, Counter = 0
09:10 pod A Counter = 5000
09:11 pod A crashes, some events unscraped
09:12 pod B starts, Counter = 0
09:20 pod B Counter = 3000
```

Prometheus `rate()`/`increase()` handle counter resets across scraped samples, yet **cannot recover events that were never scraped or pushed**.

When a `JobInstance` restarts:

- A new `JobExecution` is created; new `StepExecution`s may also be created.
- Already-completed Steps may be skipped unless configured to rerun.
- Writers may reprocess business items depending on checkpoint/transaction semantics.
- `StepExecution` and `JobRepository` preserve persisted history, yet counts do not automatically equal unique business IDs.
- Metrics backends apply retention/downsampling and are not permanent audit ledgers.

**Never compute unique completed orders by summing `increase(batch_writer_items_attempted_total)` across pods and restarts.** Reconcile outputs using stable keys, input snapshots, and idempotency contracts.

## 31. Tracing: Correlation Belongs in Logs/Spans, Not Metric Labels

Micrometer Observation/Tracing can emit spans for Jobs/Steps, HTTP/JDBC calls, or message processing when enabled.

| ID | Purpose |
| --- | --- |
| `traceId`/`spanId` | Cross-service correlation |
| `JobInstanceId` | Logical batch job |
| `JobExecutionId` | Specific Job execution |
| `StepExecutionId` | Specific Step execution |
| `chunkSequence` | Protocol-scoped transport correlation |
| `businessOperationId` | Business deduplication/reconciliation |

Tracing may be sampled or lose spans on crashes; **`traceId` is not an idempotency key**. Never put secrets, raw SQL parameters, `Authorization` headers, raw `ExecutionContext`, or PII into span attributes.

When debugging remote workers, structured logs carrying execution/correlation IDs (within authorization policies) enable tracing without polluting time-series metrics with high-cardinality tags.

## 32. PromQL: Item Attempt Rates and Chunk Completions

Suppose the application exports the custom meters from this lesson to Prometheus. Series names below are **examples**—check `/actuator/prometheus` for exact conversions and tag keys.

### Writer Attempts/s

```promql
sum by (step) (
  rate(batch_writer_items_attempted_total[5m])
)
```

**Do not read this as committed business rows/s.** Retries call the writer again, and `ON CONFLICT` can keep unique outputs unchanged.

### Chunk Callback Success Events/s

```promql
sum by (step) (
  rate(batch_chunk_event_total{result="success"}[5m])
)
```

`afterChunk` follows chunk lifecycle; it does not prove resources outside the DB committed.

### Skip Callback Events/s

```promql
sum by (step, phase) (
  rate(batch_item_skip_callback_total[5m])
)
```

If `phase=read` spikes, inspect input/parsers first; if `phase=write` spikes, inspect target constraints, transactions, and skip policies.

### Writer Callback Error Rate

```promql
sum by (step) (
  rate(batch_writer_call_seconds_count{result="error"}[5m])
)
/
clamp_min(
  sum by (step) (
    rate(batch_writer_call_seconds_count[5m])
  ),
  1e-9
)
```

This ratio's denominator is **writer callback invocations**, not logical business items. Under heavy retries, one item can contribute many samples.

## 33. PromQL: P95 Latency and Queue Saturation

When histograms are enabled on `batch.writer.call` and the exporter emits classic bucket series:

```promql
histogram_quantile(
  0.95,
  sum by (le, step) (
    rate(batch_writer_call_seconds_bucket[5m])
  )
)
```

Notes:

- Without histograms enabled, `_bucket` series may not exist.
- Sufficient sample count is required for P95 to be meaningful; a P95 over a handful of samples does not reflect SLOs.
- Phase percentiles cannot be summed to produce end-to-end P95.
- Native histogram backends use different query syntax; verify against your exporter/Prometheus version.

### Active and Queued Workers

```promql
sum by (pool) (batch_worker_active)
```

```promql
sum by (pool) (batch_worker_queued)
```

If `active` routinely hits its cap while `queued` grows, the pool or downstream may be congested. If `active` stays low while `queued` grows, check scheduling or blocked tasks. **Never assume executor queues equal broker queues.**

### Counter Resets After Process Restarts

Use `rate`/`increase` on cumulative counters instead of subtracting raw samples across pods that may rename or restart. Still, **Prometheus cannot reconstruct events that were never scraped**.

## 34. Dashboards Must Support Concrete Operational Decisions

A scaling dashboard typically has five areas:

| Area | KPIs | Decision supported |
| --- | --- | --- |
| **Business result** | Unique committed goodput, missing/duplicate keys, Job status | Is it safe to publish downstream? |
| **Throughput** | Read items/s, writer attempts/s, chunks/s, worker completion rate | Which stage is the bottleneck? |
| **Latency** | Reader/processor/writer/chunk P50/P95/P99, Job duration | Which SLO is at risk? |
| **Resilience** | Retry failed attempts, actual retry starts, skips, rollbacks, redeliveries | Is the system surviving on retries? |
| **Capacity** | Active/queued/in-flight, Hikari pending, DB locks, broker lag, heap/GC | Add workers or fix a bottleneck? |

### Interpreting an Example

```text
Window = 5 minutes
Input read rate             = 7,000 items/s
Writer attempted rate       = 6,800 items/s
Committed business goodput  = 4,200 items/s
Writer P95                  = 600 ms (baseline 100 ms)
DB pool pending             = 18 (baseline 0)
DB lock waits               = rising
Rollback/retry events       = rising
```

Hypothetical numbers. Here you **must not rush to add threads**. Pool and lock contention are likely already bottlenecked; attempts exceeding goodput can stem from replays/UPSERTs/conflicts, and filters/skips must also be checked.

**Compare throughput alongside errors and resource costs** rather than optimizing a single chart.

## 35. Alerting: Catching Problems Before the Job Fails

Every alert should map to a concrete action:

| Condition | Observation source | Action |
| --- | --- | --- |
| Job/Step running past SLA | Active duration + `JobRepository` | Check reader/DB/broker/workers |
| Writer P95 rising while committed goodput drops | Timers + output ledger | Find SQL/lock/pool bottleneck |
| Sustained high Hikari pending | Pool gauge | Review connection budgets/transactions |
| Retry exhausted > 0 | Custom retry telemetry | Check transient vs. permanent, stop/recover |
| Skips exceed error budget | `StepExecution` + quarantine | Block publish, investigate data quality |
| Remote reply timeouts/redeliveries rising | Broker/manager metrics | Check idempotency, replies/ACKs |
| Metrics exporter scrape failing | Prometheus target health | Check pod/endpoint/security |
| Job `COMPLETED` yet reconciliation fails | Business DB/audit | Block downstream, repair data |

**Thresholds must reflect specific SLOs and baselines**—never assume "P95 = 1s is always bad" or "1% skips is always fine" across every pipeline.

### Alerts Differ from Runtime Policies

- Alerts can lag by minutes due to scrape/aggregation windows.
- `skipLimit`, `retryLimit`, and transaction controls govern Step behavior in real time.
- Bounded queues/backpressure limit load when producers outpace consumers.
- Business quality gates decide whether data may be released.

Monitoring never replaces runtime correctness guards.

## 36. Scaling Efficiency and Little's Law

Let committed goodput with 1 worker be \(T_1\), and with \(n\) workers be \(T_n\):

\[
E(n) = \frac{T_n}{nT_1}
\]

A hypothetical benchmark:

| Workers | Committed goodput (rows/s) | Efficiency | Writer P95 |
| ---: | ---: | ---: | ---: |
| 1 | 1,000 | 1.00 | 60 ms |
| 4 | 3,200 | 0.80 | 75 ms |
| 8 | 4,100 | 0.51 | 140 ms |
| 16 | 4,300 | 0.27 | 410 ms |

Scaling 8→16 workers adds only 200 rows/s while latency surges: you have likely hit the **knee of saturation**. Inspect database/pools/CPU/broker and partition skew before adding more concurrency.

**Little's Law** in steady state:

\[
L = \lambda W
\]

If chunk completion throughput averages 20 chunks/s and average **admit→completion** latency is 0.4 s, average in-flight chunks are around 8. This formula **does not guarantee** 8 worker threads will achieve target throughput—you must measure queuing and resources. Use average latency over the matching scope rather than plugging in P95 mechanically.

### The Goodput vs. Attempts Trap

A system can push `batch.writer.items.attempted` from 10,000 to 15,000/s simply by retrying more often while unique committed output stays stuck at 8,000/s. If KPIs track attempts, dashboards **reward failures**.

## 37. Unit Testing: Verifying Writer Semantics with SimpleMeterRegistry

`SimpleMeterRegistry` makes it easy to test custom instrumentation without Prometheus or networking.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;

import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;
import org.springframework.batch.item.Chunk;
import org.springframework.batch.item.ItemWriter;

class MeasuredWriterTest {

    @Test
    void countsItemsPassedToWriterCallbacks() throws Exception {
        try (var registry = new SimpleMeterRegistry()) {
            AtomicInteger callbacks = new AtomicInteger();

            ItemWriter<String> delegate = chunk ->
                    callbacks.incrementAndGet();

            var writer = new MeasuredWriter<>(
                    delegate, registry, "ordersStep");

            writer.write(new Chunk<>(List.of("a", "b")));
            writer.write(new Chunk<>(List.of("c")));

            assertEquals(2, callbacks.get());
            assertEquals(3.0,
                registry.get("batch.writer.items.attempted")
                        .tag("step", "ordersStep")
                        .counter().count());

            assertEquals(2L,
                registry.get("batch.writer.call")
                        .tag("step", "ordersStep")
                        .tag("result", "returned")
                        .timer().count());
        }
    }

    @Test
    void failedCallbackStillCountsAttemptedItems() {
        try (var registry = new SimpleMeterRegistry()) {
            ItemWriter<String> failing = chunk -> {
                throw new IllegalStateException("synthetic failure");
            };

            var writer = new MeasuredWriter<>(
                    failing, registry, "ordersStep");

            assertThrows(IllegalStateException.class,
                    () -> writer.write(
                        new Chunk<>(List.of("a", "b"))));

            assertEquals(2.0,
                registry.get("batch.writer.items.attempted")
                        .tag("step", "ordersStep")
                        .counter().count());

            assertEquals(1L,
                registry.get("batch.writer.call")
                        .tag("step", "ordersStep")
                        .tag("result", "error")
                        .timer().count());
        }
    }
}
```

**These tests verify in-memory meter semantics only**—they do not prove Spring Batch transactions committed, `ItemStream` checkpoints saved, Prometheus scraped, or workers are thread-safe.

### Reader and Processor Tests Are Needed Too

- Reader returns item: `result=item` timer increments.
- Reader returns `null`: `result=eof` timer increments; EOF is not counted as a business item.
- Reader throws error: `result=error` timer increments; exception propagates cleanly.
- Processor returns `null`: `filtered` timer increments without incrementing skips.
- Processor throws exception: `error` timer increments; fault-tolerance policy decides retry/skip.
- Zero new `Timer` series created per item ID or raw exception message.

## 38. Integration Tests Need a Real JobRepository and Output DB

A thorough test uses a representative setup: Spring Batch test context, JDBC `JobRepository`, real output DB, and test registry.

### Scenario

1. Seed a 1,000-record input snapshot with stable business keys.
2. Configure a Step with chunk size 100 and instrumented reader/processor/writer.
3. Run a baseline to confirm timer/counter metrics emit samples.
4. Inject a writer failure on the third chunk, forcing a real transaction manager rollback.
5. Verify `itemsAttempted` rose even though the failed chunk's output did not commit.
6. Query `StepExecution` after failure via `JobExplorer`, comparing read/write/rollback/skip counts.
7. Restart the **same `JobInstance`** with unchanged identifying `JobParameters`.
8. Reconcile the output DB: complete business keys, accurate values, zero duplicate side effects.
9. Verify a process/pod restart resets the registry while `JobRepository` and output DB retain truth.
10. If distributed, simulate message redelivery/lost replies and reconcile worker outputs.

**Never test with `assertEquals(COMPLETED, status)` alone.** Correctness also requires checksums, missing/extra key checks, and transaction semantics verification.

### Illustrative Reconciliation SQL

```sql
-- Input batch -> exactly one output row per business key.
SELECT i.id
FROM staging_orders i
LEFT JOIN processed_orders o
  ON o.batch_id = i.batch_id
 AND o.order_id = i.id
WHERE i.batch_id = :batchId
  AND o.order_id IS NULL;

-- Outputs not belonging to the input snapshot.
SELECT o.order_id
FROM processed_orders o
LEFT JOIN staging_orders i
  ON i.batch_id = o.batch_id
 AND i.id = o.order_id
WHERE o.batch_id = :batchId
  AND i.id IS NULL;

-- Check total rows and amount.
SELECT COUNT(*) AS count_rows,
       SUM(normalized_amount) AS sum_amount
FROM processed_orders
WHERE batch_id = :batchId;
```

If the processor filters/skips or one input fans out to multiple outputs, replace the `1:1` check with your business expected-output contract. If the writer calls HTTP/email, verify downstream side effects or outbox tables.

## 39. Fault Injection Matrix for Micrometer Metrics

| Scenario | Injected fault | What to verify |
| --- | --- | --- |
| Writer rollback | Throw after DML in chunk | Attempt metric rises, DB output rolls back |
| Retry succeeds | Fail transiently 2×, succeed 3rd | Failed attempts vs. actual retries accurate |
| Retry exhausted | Fail until budget exhausted | Error events and Step `FAILED`/skip policy |
| Processor filter | Return `null` | Filter metric increments, skip does not |
| Read parse error | Reader throws skippable error | Read skip callback and Step count match |
| Step crash pre-scrape | Kill JVM | Metrics may be lost; `JobRepository` aids audit |
| Crash post-DB-commit pre-callback | Kill right at commit window | Business output intact, metric may lag |
| Pod restart | Replace instance | Counter reset handled, no fake negative rates |
| Manager aggregates partitions | Multiple worker Step counts | Zero double-counting of manager + workers |
| Remote reply timeout | Worker commits then drops reply | Requests/s differs from goodput, idempotency holds |
| Broker redelivery | Re-deliver same chunk | Attempts rise, business effect never doubles |
| Concurrency increase | 2→4→8→16 workers | Throughput, P95/P99, DB pool, GC/locks |
| Connection pool limit | Workers > pool cap | Pending wait metric reflects bottleneck |
| Huge chunk | Grow chunk/payload bytes | GC/latency and memory budget measured |
| Label explosion | Emit many execution IDs | `MeterFilter`/config blocks high cardinality |
| Prometheus scrape failure | Block internal endpoint in test | Scrape health alerts; don't mark job `FAILED` |
| Built-in + custom observations | Same lifecycle instrumented twice | Dashboard does not double-count |
| Reader checkpoint changed | Rename/serializer swap mid-restart | Never trade data correctness for prettier metrics |

PASS criteria go beyond having metrics: **metrics must carry accurate semantics, impose low overhead, and never mask data errors**.

## 40. Runbook: Spring Batch Metrics Missing from Dashboard

1. **Check whether the Job actually ran:** `JobRepository`/`JobExplorer`, Job/Step status, and timeframe.
2. **Verify dependencies and versions:** Batch 5.x, Boot Actuator, Micrometer registry; no mismatched versions.
3. **Call `/actuator/metrics` with auth:** confirm registered names after a Job runs.
4. **Call `/actuator/prometheus` with auth:** confirm exported names, suffixes, labels, and histogram buckets.
5. **Check `ObservationRegistry`/built-in wiring** if relying on built-in observations.
6. **Check network/auth/TLS and Prometheus target health:** scraping the right pod/port/namespace?
7. **Check `MeterFilter`s:** was the meter denied or renamed/retagged?
8. **Maintain endpoint security:** never disable auth and expose publicly just to debug fast.
9. **Check counter resets/retention:** did the pod restart before scraping?
10. **Check PromQL queries:** timer `_seconds_count` vs. Counter `_total`, and do those tags exist?
11. **Check duplicate instrumentation:** do built-in and custom metrics overlap semantically?
12. **Run a controlled test**, then verify both metadata and outcomes—not just the dashboard.

**Never hardcode a list of metric names without checking the live version and exporter.** Missing `_bucket` series usually simply means histograms are not enabled.

## 41. Runbook: Throughput Drops When Adding Workers

1. Measure **committed goodput** from business outputs, not writer attempts.
2. Compare input read/s, writer attempts/s, chunk completion/s, and missing/duplicate keys.
3. Inspect writer/reader/chunk P50/P95/P99 latency and sample counts.
4. Inspect Hikari active/pending/max across source, target, and `JobRepository`.
5. Inspect DB locks, slow SQL, WAL/IO, CPU, transaction duration, and deadlocks.
6. Inspect pool/queue/in-flight/backpressure: are active workers hitting caps?
7. If distributed, inspect broker redeliveries, reply waits, DLQs, and partition skew.
8. Inspect retries/skips/rollbacks; did a recent deploy alter `SkipPolicy`, SQL, or schema?
9. Temporarily lower concurrency **if adding workers fuels lock contention or retry storms**, rather than raising `retryLimit` indefinitely.
10. Benchmark one variable at a time: chunk size, workers, pools, indexes/queries/batching.
11. Inject crashes/restarts and reconcile outputs under the proposed configuration.
12. Lock in SLOs/alerts and update runbooks for the confirmed bottleneck.

**Never use low application CPU as the sole justification to add threads.** Workers may be waiting on DB locks, connections, or broker replies.

## 42. Production Checklist: Micrometer Metrics for Spring Batch

- [ ] Pinned Spring Batch/Boot/Micrometer/registry versions and verified actual built-in metric names.
- [ ] `MeterRegistry` wired, Actuator endpoints secured, and scraping working.
- [ ] Used built-in observations where fitting; custom metrics never double-count semantics.
- [ ] Metric catalog documents type, unit, increment boundary, scope, tags, and reset behavior.
- [ ] Counters, timers, gauges, and long-task metrics match their operational questions.
- [ ] Measured reader, processor, writer, and chunk durations with success/error outcomes.
- [ ] Wrappers preserve reader `ItemStream.open/update/close` and checkpoints cleanly.
- [ ] Processor returning `null` is recorded as filter, not skip.
- [ ] Writer attempted items are never mislabeled as committed rows.
- [ ] Chunk `afterChunk` callbacks are never treated as exactly-once durable output.
- [ ] `StepExecution` read/write/filter/skip/rollback/commit counts remain inspectable via `JobExplorer`.
- [ ] Retry metrics separate failed attempts from actual retries; `rollbackCount` is never used as `retryCount`.
- [ ] Excluded `JobExecutionId`/`StepExecutionId`/`itemId`/`correlationId` from high-cardinality metric labels.
- [ ] Never log/tag credentials, sensitive exception messages, SQL params, or raw `ExecutionContext`.
- [ ] Histograms/percentile buckets enabled only on needed meters, checking series overhead.
- [ ] HikariCP pool metrics separated across source, target, and repository.
- [ ] DB SQL/transaction/lock/WAL/IO metrics available to pinpoint real bottlenecks.
- [ ] Queue/active/in-flight/backpressure metrics cover local and distributed processing.
- [ ] Partition reports never double-count manager aggregates and worker counters.
- [ ] Remote chunking separates manager requests, worker attempts, replies, and committed outcomes.
- [ ] Pod crashes/resets and missed scrapes accounted for when reading `rate`/`increase`.
- [ ] Business ledger/SQL reconciliation verifies unique committed output and quality gates.
- [ ] Benchmarked chunk sizes/concurrency tracking P95/P99 and scaling efficiency.
- [ ] Alerts cover baseline/SLO breaches, retry exhaustion, skip budgets, pool saturation, and scrape health.
- [ ] Tests cover errors, rollbacks, restarts, redeliveries, duplicate metrics, and concurrency.
- [ ] Runbooks exist for empty metrics and dropping throughput—never scale resources blindly.

## 43. Self-Check Questions and Exercises

1. What is Micrometer `MeterRegistry` used for? Does it replace `JobRepository`?
2. When do you use `Counter`, `Timer`, `Gauge`, `LongTaskTimer`, and `DistributionSummary`?
3. Why doesn't `ItemWriter.write` returning normally prove the database committed?
4. A writer receives 200 items and the transaction rolls back: what can `itemsAttempted` and committed rows be?
5. How does `StepExecution.getWriteCount()` differ from `batch.writer.items.attempted`?
6. Does Spring Batch have a standard durable `StepExecution.getRetryCount()` equivalent to `getSkipCount()`?
7. Why doesn't `RetryListener.onError` necessarily count actual retries?
8. A processor returns `null`: should you record `filtered` or `processSkip`?
9. Why can an in-memory `Counter` reset after a Pod crash? What does `rate()` fix and what can it not fix?
10. When do you use `LongTaskTimer` instead of a regular `Timer`?
11. Why can enabling histograms across item/`StepExecution` tags trigger a cardinality explosion?
12. Compute the theoretical tag combinations for 10 jobs × 5 steps × 4 results × 6 pools.
13. Why must you never put tokens, API keys, or raw exception messages into tags?
14. A manager Step aggregates `writeCount=1000` and workers also sum to 1000. Should a dashboard sum them to 2000?
15. A remote worker commits to the DB and loses its `ChunkResponse`. Which metrics can rise while unique output stays flat?
16. Why does `pg_stat_database.xact_commit` differ from `StepExecution.commitCount`?
17. Does Hikari `pending=0` guarantee the database isn't bottlenecked? What else should you check?
18. A writer timer P95 climbs while app CPU is low—list three possible bottlenecks.
19. Why shouldn't you sum reader P95 and writer P95 to get chunk P95?
20. Does `afterCommit` synchronization completely solve exactly-once durable metrics?
21. Write a PromQL expression for writer callback error ratio using two timer result tags.
22. How do you keep `/actuator/prometheus` secured while still letting monitoring scrape it?
23. A registry histogram does not export `_bucket`—what should you check?
24. When a `JobInstance` restarts, why shouldn't you blindly sum `writeCount` across all `StepExecution`s to count unique results?
25. Scaling 8 to 16 workers barely raises committed goodput while P95 jumps—what should you do?
26. Design a JUnit `SimpleMeterRegistry` test proving writer exceptions still count attempts.
27. Design an integration test with rollbacks and business reconciliation, highlighting differences between metrics and output.
28. When a Step finishes `COMPLETED` yet `skipCount` spiked, how should dashboards and quality gates respond?
29. In remote chunking, distinguish publish throughput, worker attempt throughput, reply throughput, and business goodput.
30. Write a minimal metric catalog for a job reading PostgreSQL, writing PostgreSQL, and using remote partitioning.

## 44. References and Version Notes

Official sources to consult during implementation:

- [Spring Batch Reference — Monitoring and metrics](https://docs.spring.io/spring-batch/reference/monitoring-and-metrics.html)
- [Spring Batch Reference — Scaling and parallel processing](https://docs.spring.io/spring-batch/reference/scalability.html)
- [Micrometer Reference — Concepts and meter types](https://docs.micrometer.io/micrometer/reference/concepts.html)
- [Spring Boot Actuator — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Spring Framework — TransactionSynchronization](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/transaction/support/TransactionSynchronization.html)

**Note:** This document uses Spring Batch 5.x APIs and common Micrometer/Boot examples. Built-in meter names, tag keys, exported Prometheus series, `ObservationRegistry` wiring, and class signatures must be verified against your **actual dependency versions**; `MeasuredReader`, `MeasuredProcessor`, `MeasuredWriter`, and `ChunkMetricsListener` are **illustrative example components**, not Spring Batch built-in classes.

## Conclusion

**Micrometer metrics for Spring Batch form an observability layer for performance and workload health—not the sole proof of transactional outcomes.** Spring Batch persists durable Job/Step/skip/commit/rollback metadata in `JobRepository`, while Micrometer records callback timings, events, gauges, and resource saturation. Both layers complement each other with distinct transaction and lifecycle boundaries.

To scale Spring Batch safely across multi-threaded steps, parallel steps, partitioning, and remote chunking, **define measurement units and boundaries upfront**, avoid high-cardinality tags, pick the right `Timer`/`Counter`/`Gauge`, watch DB/pools/queues/retries, compare committed goodput against P95/P99, and reconcile business outputs after crashes and restarts. A good dashboard tells you not only "how fast is the job," but also **why it is slow, whether concurrency should change, and whether the final data is truly right**.
