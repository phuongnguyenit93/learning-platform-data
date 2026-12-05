# Worker Logging by Partition Name in Spring Batch

## Lesson Objectives

When Spring Batch scales a job across dozens or hundreds of partitions, concurrent workers emit interleaved logs across one JVM, multiple JVMs, or multiple pods. If logs merely say “worker failed” or “chunk took 12 seconds,” on-call operators cannot tell **which data slice**, **which execution attempt**, **which worker instance**, or **which phase** failed.

**Worker logging by partition name** embeds the logical work name created by `Partitioner` into key worker log events, linking them with `JobRepository`, transactions, message correlation, metrics, and tracing. Partition names help trace the same logical work slice across threads and recovery attempts, though they never replace `JobExecution`/`StepExecution` IDs or business keys.

This lesson belongs to the **Worker Design** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module: scaling Spring Batch for large data workloads via multi-threaded steps, parallel steps, partitioning, and distributed models, while ensuring thread safety, retry/restart, bottleneck profiling, and operation within real resource constraints.

After this lesson, you will be able to:

- Define **deterministic** partition names that never leak sensitive data.
- Distinguish `partitionName`, `stepName`, `stepExecutionId`, `jobExecutionId`, worker instance, correlation ID, and business event ID.
- Store `partitionName` inside `ExecutionContext` so workers log it without guessing from thread names.
- Use SLF4J MDC on **the right thread and within the right scope**, preventing MDC leaks when thread pools reuse threads.
- Add `StepExecutionListener`, `ChunkListener`, and logging configuration to track start, progress, retries, failures, and completion.
- Understand MDC limits across `TaskExecutor`, async callbacks, and remote worker JVMs.
- Structure logs, retention, privacy, and metric cardinality properly.
- Write tests for context isolation, retries, restarts, crashes, message redelivery, and performance case studies.

## 1. Why Log by Partition?

Suppose a manager splits transaction data into ranges:

| Partition | From ID (inclusive) | To ID (exclusive) |
| --- | ---: | ---: |
| `range-0000` | 1 | 250001 |
| `range-0001` | 250001 | 500001 |
| `range-0002` | 500001 | 750001 |
| `range-0003` | 750001 | 1000001 |

If four workers log:

~~~text
INFO  Started worker
WARN  Retrying database timeout
ERROR Step failed
~~~

we cannot tell which partition is failing. When a thread pool runs partition A followed by B, their log lines interleave as well.

Contextual logs look like:

~~~text
INFO  event=partition_started jobExecutionId=8100
      stepExecutionId=8142 partitionName=range-0002
      workerInstance=worker-jvm-03 from=500001 to=750001

WARN  event=chunk_retry jobExecutionId=8100
      stepExecutionId=8142 partitionName=range-0002
      retryAttempt=2 errorCategory=DB_TIMEOUT

ERROR event=partition_failed jobExecutionId=8100
      stepExecutionId=8142 partitionName=range-0002
      status=FAILED
~~~

The IDs are illustrative. Partition-aware logs must answer three questions: **which work slice**, **which execution attempt**, and **what status and cause**. A bare partition name alone is not enough.

## 2. Distinguishing Logical Identity from Execution Identity

| Field | Role | Stability |
| --- | --- | --- |
| `jobName` | Job definition name | Typically constant across runs |
| `JobInstance` | Logical work unit identified by job + identifying `JobParameters` | Constant across restarts of the same instance |
| `jobExecutionId` | Single execution attempt of a `JobInstance` | Changes on restart |
| `managerStepName` | Orchestrating step name | Per configuration |
| `workerStepName` / `stepName` | Actual `StepExecution` name | Framework may append partition suffix |
| **`partitionName`** | Logical name of an input slice | Should stay stable within the same logical job |
| `stepExecutionId` | `StepExecution` ID in `JobRepository` | Tied to one specific execution |
| `workerInstance` | Executing JVM/pod/container name | May change during recovery |
| `threadName` | Current thread name | Reused across different partitions |
| `correlationId` | Correlates request/reply over middleware | Scoped to one request or conversation |
| `businessEventId` | Business side-effect ID | Used for deduplication/reconciliation |

Two runs can share `partitionName=range-0002` while differing in `jobExecutionId`, `stepExecutionId`, and worker instance.

~~~text
JobInstance daily-import/2026-11-25
  JobExecution 8100 (FAILED)
    StepExecution 8142
      partitionName=range-0002, worker=worker-a

JobInstance daily-import/2026-11-25 (restart)
  JobExecution 8125 (COMPLETED)
    StepExecution 8221
      partitionName=range-0002, worker=worker-b
~~~

This is a conceptual timeline; exact `StepExecution` recreation depends on restart mechanics and framework configuration. When searching logs for a partition, filter by **composite identifiers** rather than one name alone.

## 3. Rules for Query-Friendly Partition Names

Good partition names must be:

1. **Deterministic:** identical inputs and splitting algorithm produce identical names.
2. **Unique within one partition run:** no two work units share a Map key.
3. **Stable across restarts:** never use `UUID.randomUUID()` or `System.currentTimeMillis()`.
4. **Structured:** short, searchable, and host-independent.
5. **Free of secrets/PII:** avoid emails, card numbers, tokens, or raw account IDs when security policy forbids them.
6. **Free of redundant encoded state:** input bounds already live in `ExecutionContext`.
7. **Clearly versioned/cut off:** changing the splitting algorithm requires checking restart compatibility.

Examples:

~~~text
range-0000
range-0001
time-20261125-00
time-20261125-01
tenant-shard-0007
source-slice-0012
~~~

Never name partitions after worker pods, since a partition can migrate after failure. Nor should you rely solely on `partition-0` to compare logs across **different `JobInstance`s**.

If business logic splits by local calendar day, account for timezones and DST when constructing bounds—never infer UTC boundaries loosely from the date string in the name.

## 4. Where Does Spring Batch Generate Partition Names?

A `Partitioner` returns `Map<String, ExecutionContext>`: keys are logical partition names, and values are each partition's dedicated input. The manager creates and tracks worker `StepExecution`s from those entries, then uses a `PartitionHandler` to dispatch locally or remotely.

~~~mermaid
flowchart TB
    M["Manager Step"] --> P["Partitioner"]
    P --> A["range-0000 → ExecutionContext A"]
    P --> B["range-0001 → ExecutionContext B"]
    P --> C["range-0002 → ExecutionContext C"]
    A --> WA["Worker StepExecution A"]
    B --> WB["Worker StepExecution B"]
    C --> WC["Worker StepExecution C"]
    WA --> L[["Structured logs"]]
    WB --> L
    WC --> L
~~~

The framework typically follows a naming convention for worker `StepExecution`s combining worker step and partition name, such as `workerStep:partitionName`. However, **never rely on splitting the step name on colons as your sole identifier**, because naming rules can change or be customized.

For crisp worker logging, the application can explicitly **store the same `partitionName` inside `ExecutionContext`**. This is an application design convention, not a field Spring Batch automatically inserts into every `ExecutionContext`.

## 5. Java Example: Partitioner Carrying Name and Input Range

Java 17, Spring Batch 5.x example; time windows are defined in UTC with exclusive upper bounds.

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.LinkedHashMap;
import java.util.Locale;
import java.util.Map;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.item.ExecutionContext;

public final class UtcWindowPartitioner implements Partitioner {

    private final Instant start;
    private final Instant end;
    private final Duration width;

    public UtcWindowPartitioner(
            Instant start, Instant end, Duration width) {
        if (!start.isBefore(end)) {
            throw new IllegalArgumentException("Empty interval");
        }
        if (width.isZero() || width.isNegative()) {
            throw new IllegalArgumentException("Invalid width");
        }
        this.start = start;
        this.end = end;
        this.width = width;
    }

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        Map<String, ExecutionContext> partitions =
                new LinkedHashMap<>();

        int index = 0;
        for (Instant from = start;
             from.isBefore(end);
             from = from.plus(width)) {

            Instant next = from.plus(width);
            Instant to = next.isBefore(end) ? next : end;

            String partitionName = String.format(
                    Locale.ROOT, "time-%04d", index++);

            ExecutionContext context = new ExecutionContext();
            context.putString("partitionName", partitionName);
            context.putString("fromInclusive", from.toString());
            context.putString("toExclusive", to.toString());
            partitions.put(partitionName, context);
        }

        return partitions;
    }
}
~~~

**Key points:**

- The Map key and `ExecutionContext.partitionName` hold the exact same value.
- Both reader and logs share the `[fromInclusive,toExclusive)` bounds.
- `gridSize` is passed by the framework yet intentionally unused here to size ranges: partition count depends on span and `width`. `gridSize(8)` **does not guarantee exactly eight partitions**.
- `start`, `end`, and `width` must stay constant for the `JobInstance`/logical job. Never call `Instant.now()` on each restart.
- Production code should validate max partition counts and overflow risks on `Instant.plus` for huge spans.

The name `time-0002` alone does not prove inputs never shifted. Also verify `JobParameters`/cutoffs and actual `fromInclusive`/`toExclusive` values.

## 6. ExecutionContext vs. Logs and Metrics

`ExecutionContext` holds partition inputs and checkpoint state needed by Spring Batch. Example:

~~~text
partitionName = time-0002
fromInclusive = 2026-11-25T12:00:00Z
toExclusive   = 2026-11-25T18:00:00Z
sourceShard   = 3
~~~

It is **not a log history store**. Avoid stuffing millions of messages, item payloads, full stack traces, sensitive data, or derivable metrics into `ExecutionContext`.

| Component | Responsibility |
| --- | --- |
| `ExecutionContext` | Inputs and checkpoint/restart state |
| `JobRepository` | `JobExecution`/`StepExecution` records and status |
| Structured logs | Timeline for debugging failures, latency, retries |
| Metrics | Throughput, duration, queue age, pool waits |
| Tracing | Correlating request journeys across services |
| Business DB/ledger | Actual outputs, idempotency, and reconciliation |

A `partition_finished` log line **does not replace** state persisted in `JobRepository`. If a JVM dies, there is no guarantee the final log line was ever flushed.

## 7. Designing a Structured Log Schema

Standardize **field names, formats, and semantics** before multiple workers start logging together.

| Field | Contents |
| --- | --- |
| `timestamp` | ISO-8601 with UTC/offset |
| `level` | INFO/WARN/ERROR/DEBUG |
| `service` | Batch worker service |
| `jobName` | Job name |
| `jobExecutionId` | Job execution attempt |
| `stepName` | Actual `StepExecution` name |
| `stepExecutionId` | Execution ID |
| **`partitionName`** | Logical partition identity |
| `workerInstance` | Executing process/pod/host |
| `event` | Stable event code |
| `rangeStart`, `rangeEndExclusive` | Pinned input bounds |
| `readCount`, `writeCount`, `commitCount` | Batch counters where relevant |
| `rollbackCount`, `retryAttempt` | Fault/recovery info |
| `correlationId` | Message request/reply ID if applicable |
| `elapsedMs` | Phase duration |
| `errorCategory` | Standardized error code |

JSON example:

~~~json
{
  "timestamp": "2026-11-26T02:12:03.521Z",
  "level": "INFO",
  "service": "batch-worker",
  "jobName": "normalizeOrdersJob",
  "jobExecutionId": 8100,
  "stepName": "normalizeWorkerStep:time-0002",
  "stepExecutionId": 8142,
  "partitionName": "time-0002",
  "workerInstance": "worker-jvm-03",
  "event": "partition_started",
  "rangeStart": "2026-11-25T12:00:00Z",
  "rangeEndExclusive": "2026-11-25T18:00:00Z"
}
~~~

This is an **application-defined schema**, not output automatically generated by Spring Batch. The `event` field keeps alerts and queries stable even if free-form text descriptions change.

## 8. Why Shouldn't You Parse the Step Name?

Anti-pattern:

~~~java
String partitionName =
        stepExecution.getStepName().split(":")[1];
~~~

This assumes every worker `StepExecution` name contains exactly one `:` with the partition name immediately following it.

Failure cases include: naming convention changes, extra delimiters in names, custom `StepExecutionSplitter`s, standalone worker step unit tests, or unpartitioned steps with similar names.

**Better:** declare an explicit `partitionName` key in `ExecutionContext`, validate it at the start of the worker step, and **also log the raw `stepName`** to cross-check framework metadata.

If a project enforces a custom step-naming contract, document it and test it across upgrades rather than letting two conflicting identity sources drift silently.

## 9. SLF4J MDC: Attaching Per-Thread Metadata to Logs

**Mapped Diagnostic Context (MDC)** attaches key–value pairs to log events. In common logging backends, MDC binds to **the current thread's context**.

~~~java
MDC.put("partitionName", "time-0002");
log.info("event=reader_started");
MDC.remove("partitionName");
~~~

With an appropriate formatter or JSON encoder, logs emitted by the reader, processor, and writer on that thread automatically include `partitionName` without repeating arguments on every log call.

**However, thread pools reuse threads.** If worker A sets MDC and forgets to clear it, worker B running next on the same thread may falsely log under A's partition.

### MDC Is Never a Business Source of Truth

- MDC is not a checkpoint.
- MDC does not persist to `JobRepository`.
- MDC does not automatically propagate to every async task.
- MDC does not cross brokers or JVMs on its own.
- MDC does not determine whether a transaction committed.
- MDC does not replace idempotency keys or input validation.

Treat MDC strictly as a **temporary copy of trusted context** within a bounded execution scope.

## 10. Java: StepExecutionListener to Populate and Clear MDC

The following listener targets worker steps **whose `ExecutionContext` contains `partitionName`**. It never stores the active partition in a singleton field.

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.slf4j.MDC;
import org.springframework.batch.core.ExitStatus;
import org.springframework.batch.core.StepExecution;
import org.springframework.batch.core.StepExecutionListener;
import org.springframework.stereotype.Component;

@Component
public final class PartitionLoggingListener
        implements StepExecutionListener {

    private static final Logger log =
            LoggerFactory.getLogger(PartitionLoggingListener.class);

    @Override
    public void beforeStep(StepExecution execution) {
        clearContext();

        try {
            String partitionName = execution
                    .getExecutionContext()
                    .getString("partitionName", "");

            if (partitionName.isBlank()) {
                throw new IllegalStateException(
                        "Missing partitionName");
            }

            MDC.put("partitionName", partitionName);
            MDC.put("jobExecutionId", String.valueOf(
                    execution.getJobExecution().getId()));
            MDC.put("stepExecutionId", String.valueOf(
                    execution.getId()));
            MDC.put("stepName", execution.getStepName());

            log.info(
                "event=partition_started status={} from={} to={}",
                execution.getStatus(),
                execution.getExecutionContext()
                        .getString("fromInclusive", "n/a"),
                execution.getExecutionContext()
                        .getString("toExclusive", "n/a"));

        } catch (RuntimeException ex) {
            clearContext();
            throw ex;
        }
    }

    @Override
    public ExitStatus afterStep(StepExecution execution) {
        try {
            log.info(
                "event=partition_finished status={} readCount={} " +
                "writeCount={} commitCount={} rollbackCount={}",
                execution.getStatus(),
                execution.getReadCount(),
                execution.getWriteCount(),
                execution.getCommitCount(),
                execution.getRollbackCount());
            return null; // Preserve existing ExitStatus.
        } finally {
            clearContext();
        }
    }

    private void clearContext() {
        MDC.remove("partitionName");
        MDC.remove("jobExecutionId");
        MDC.remove("stepExecutionId");
        MDC.remove("stepName");
    }
}
~~~

### Why Not Store Identity in a Listener Field?

Multiple `StepExecution`s can run concurrently inside one `ApplicationContext`. If the listener held `private String currentPartitionName`, worker B would overwrite worker A's name mid-log.

Here, the listener is a **stateless singleton**; each invocation's identity lives in its `StepExecution` and thread-bound MDC.

### Safety Boundaries

This pattern suits **worker steps executing sequentially on a single thread**. In multi-threaded chunks or async callbacks, `beforeStep` does not automatically propagate context to child threads. Nor can `afterStep` clean up MDC if the JVM is killed abruptly. Implement explicit propagation on **the threads actually executing work**, and verify status via `JobRepository`.

If attached to a manager step lacking `partitionName`, this listener intentionally fails fast. Register it only on worker steps adhering to that data contract.

## 11. Registering the Listener on a Worker Step

Spring Batch 5.x example:

~~~java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemReader;
import org.springframework.batch.item.ItemWriter;
import org.springframework.context.annotation.Bean;
import org.springframework.transaction.PlatformTransactionManager;

@Bean
public Step normalizeWorkerStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        ItemReader<OrderRow> reader,
        ItemWriter<OrderRow> writer,
        PartitionLoggingListener listener) {

    return new StepBuilder(
            "normalizeWorkerStep", jobRepository)
            .<OrderRow, OrderRow>chunk(500, transactionManager)
            .reader(reader)
            .writer(writer)
            .listener(listener)
            .build();
}
~~~

`OrderRow` and the reader/writer beans are application components not shown here. Place the bean inside a valid configuration class; this illustrates architecture rather than a complete standalone build.

An `ItemProcessor` can also inject `partitionName` via `@StepScope`:

~~~java
@Bean
@StepScope
public ItemProcessor<OrderRow, OrderRow> normalizeProcessor(
        @Value("#{stepExecutionContext['partitionName']}")
                String partitionName) {

    return row -> {
        log.debug(
                "event=normalize_item partitionName={} itemId={}",
                partitionName, row.id());
        return row;
    };
}
~~~

In real configuration, include imports for `ItemProcessor`, `@StepScope`, `@Value`, and the logger. **Never turn on per-item `DEBUG` logging in production** across tens of millions of records. Passing `partitionName` explicitly as an argument is also useful for async code where MDC does not propagate.

## 12. Logback Formatters Must Render MDC Fields

Setting MDC does nothing if the formatter omits the fields. Example `logback-spring.xml`:

~~~xml
<configuration>
  <appender name="CONSOLE"
            class="ch.qos.logback.core.ConsoleAppender">
    <encoder>
      <pattern>%d{yyyy-MM-dd'T'HH:mm:ss.SSSXXX}
      %-5level [%thread] %logger{36}
      jobExec=%X{jobExecutionId:-none}
      stepExec=%X{stepExecutionId:-none}
      partition=%X{partitionName:-none}
      - %msg%n</pattern>
    </encoder>
  </appender>

  <root level="INFO">
    <appender-ref ref="CONSOLE"/>
  </root>
</configuration>
~~~

Illustrative config: in production, collapse the pattern onto a single line and verify your backend's syntax. When using a structured JSON encoder, map MDC keys directly to JSON fields instead of building raw JSON strings with unescaped string concatenation.

**Test actual stdout output too:** asserting `MDC.get("partitionName")` in memory proves only internal context, not that the log collector actually receives the field.

## 13. Key Log Events Across a Partition Lifecycle

| Event | Typical Level | Contents |
| --- | --- | --- |
| `partition_started` | INFO | Job/step IDs, name, range, worker instance |
| `reader_opened` | DEBUG or selective INFO | Reader type, source/range |
| `chunk_completed` | DEBUG/metric | Chunk size, latency |
| `chunk_retry` | Rate-limited WARN | Error category, attempt, backoff |
| `partition_progress` | Periodic INFO | Read/write counts, elapsed |
| `partition_failed` | ERROR | Exception, phase, rollback/status |
| `partition_finished` | INFO | `BatchStatus`, read/write/commit/rollback |
| `partition_restarted` | INFO | New execution and preserved stable range |
| `worker_shutdown` | INFO/WARN | Drain/in-flight/incomplete chunk state |

Never mistake a `readCount=50000` log line for an actual checkpoint. If `JobRepository` last committed at position 49500, restart will re-read the uncommitted tail. Logs are diagnostic tools, **not a resume mechanism**.

## 14. ChunkListener for Progress Without Per-Item Logging

A `ChunkListener` can read `StepExecution` directly from `ChunkContext` without relying on another thread's MDC.

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.batch.core.ChunkListener;
import org.springframework.batch.core.StepExecution;
import org.springframework.batch.core.scope.context.ChunkContext;

public final class PartitionProgressListener
        implements ChunkListener {

    private static final Logger log =
            LoggerFactory.getLogger(PartitionProgressListener.class);

    @Override
    public void afterChunk(ChunkContext context) {
        StepExecution step = context.getStepContext()
                .getStepExecution();

        // Reduce log frequency instead of INFO per item/chunk.
        if (step.getCommitCount() % 100 == 0) {
            log.info(
                "event=partition_progress partitionName={} " +
                "stepExecutionId={} readCount={} writeCount={} " +
                "commitCount={} rollbackCount={}",
                step.getExecutionContext()
                        .getString("partitionName", "unknown"),
                step.getId(),
                step.getReadCount(),
                step.getWriteCount(),
                step.getCommitCount(),
                step.getRollbackCount());
        }
    }

    @Override
    public void afterChunkError(ChunkContext context) {
        StepExecution step = context.getStepContext()
                .getStepExecution();

        log.warn(
            "event=chunk_error partitionName={} stepExecutionId={}",
            step.getExecutionContext()
                    .getString("partitionName", "unknown"),
            step.getId());
    }
}
~~~

### Limitations to Understand

- In Spring Batch 5.x, register these callbacks on the worker step and test against your real topology.
- `afterChunk` normally runs after the chunk transaction completes, yet **does not prove non-transactional HTTP side effects committed**.
- `afterChunkError` can fire even when a subsequent retry succeeds; never log it as a fatal `StepExecution` failure.
- `commitCount` is a step counter; a modulo condition provides **simple count-based sampling**, not steady wall-clock intervals.
- With multi-threaded chunks, callbacks and counters interleave. Log execution identity and never depend on strict line ordering.

## 15. TaskExecutor and Non-Propagating MDC

MDC normally binds to the executing thread. When a manager calls `TaskExecutor.execute`, there is no general guarantee that the manager's context automatically appears on the worker thread.

A `TaskDecorator` copies an MDC snapshot from the **submitting thread** onto the task thread, restoring prior values in `finally`:

~~~java
import java.util.Map;
import org.slf4j.MDC;
import org.springframework.core.task.TaskDecorator;

public final class MdcCopyTaskDecorator implements TaskDecorator {

    @Override
    public Runnable decorate(Runnable delegate) {
        Map<String, String> captured =
                MDC.getCopyOfContextMap();

        return () -> {
            Map<String, String> previous =
                    MDC.getCopyOfContextMap();

            try {
                if (captured == null) {
                    MDC.clear();
                } else {
                    MDC.setContextMap(captured);
                }

                delegate.run();
            } finally {
                if (previous == null) {
                    MDC.clear();
                } else {
                    MDC.setContextMap(previous);
                }
            }
        };
    }
}
~~~

Wiring into an executor:

~~~java
@Bean
public ThreadPoolTaskExecutor workerExecutor() {
    ThreadPoolTaskExecutor executor =
            new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(4);
    executor.setQueueCapacity(16);
    executor.setTaskDecorator(new MdcCopyTaskDecorator());
    executor.setThreadNamePrefix("batch-worker-");
    executor.initialize();
    return executor;
}
~~~

**Critical warning:** `TaskDecorator` **copies only whatever context already exists on the submitting thread**; if the manager thread does not hold partition A's `partitionName`, the decorator **cannot invent A**. Bind identity at a boundary possessing the real `StepExecution`, or pass metadata explicitly when submitting tasks.

Nor does this solve `CompletableFuture`s running on other executors, HTTP callbacks, reactive/scheduler threads, or threads spawned by third-party libraries. Those require dedicated propagation and thread-reuse tests.

## 16. A Singleton Listener Holding currentPartitionName Is a Race Condition

Unsafe example:

~~~java
@Component
public class UnsafePartitionListener
        implements StepExecutionListener {

    private String currentPartitionName;

    @Override
    public void beforeStep(StepExecution step) {
        currentPartitionName = step.getExecutionContext()
                .getString("partitionName");
    }

    public void log() {
        logger.info("partition={}", currentPartitionName);
    }
}
~~~

Two `StepExecution`s A and B running concurrently:

~~~text
A.beforeStep → currentPartitionName=A
B.beforeStep → currentPartitionName=B
A.log        → wrongly prints partition=B
~~~

This is a **shared mutable state** race condition—increasing DB pools or renaming threads will not fix it. Extract identity from `StepExecution` on each callback, use thread-scoped MDC with cleanup, or isolate objects to the true concurrency scope.

`@StepScope` scopes beans per **`StepExecution`**, not per chunk thread inside a multi-threaded step.

## 17. Remote Partitioning: Rebuilding Log Context in Worker JVMs

In **remote partitioning**, the manager creates worker `StepExecution`s and dispatches requests over middleware; worker JVMs receive requests and use execution metadata and `JobRepository` to execute the worker step.

~~~mermaid
sequenceDiagram
    participant M as Manager JVM
    participant J as JobRepository
    participant Q as Request broker
    participant W as Worker JVM
    participant L as Log collector

    M->>J: Create StepExecution + ExecutionContext
    M->>Q: Dispatch partition request
    Q->>W: Deliver request
    W->>J: Fetch StepExecution/context
    J-->>W: partitionName, range, execution IDs
    W->>W: beforeStep → bind MDC
    W->>L: partition_started/progress/error
    W->>J: Checkpoint/status
    W->>W: afterStep → cleanup MDC
    W-->>M: Reply/status per protocol
~~~

Manager MDC **never travels across the broker automatically**. Workers must extract identity from the trusted `StepExecution` and `ExecutionContext` per Spring Batch Integration protocol, then bind it to logs at execution boundaries.

### Why Is workerInstance Still Required?

A partition might start on `worker-a` and recover on `worker-b`. Each field carries distinct meaning:

~~~text
partitionName  = time-0002  # Logical unit of work
jobExecutionId = 8100       # Job run attempt
stepExecutionId= 8142       # Step execution
workerInstance = worker-a   # Executing process
~~~

When the worker changes, **`partitionName` must never change to match the hostname**. Logs from multiple instances stitch together via partition identity and execution metadata.

### Application-Carried Message Headers

If a custom `batchPartitionName` header is carried for tracing, treat it as an **observational copy**, never as a source of data authorization. Workers can verify the header matches `ExecutionContext.partitionName` and raise a warning/error on mismatch per contract.

Never let an unauthenticated header dictate which range or tenant a worker reads. Read scope must come from trusted metadata and application authorization.

## 18. Remote Chunking: Never Fabricate Fake Partition Names

**Remote chunking** differs from **remote partitioning**. A remote chunking manager reads items and sends chunks to workers for processing/writing. Workers do not automatically own a per-chunk partitioned `StepExecution`.

Therefore, do not slap `partitionName=partition-0000` onto every log if no corresponding logical partition exists in the protocol.

A solid schema for remote chunking prioritizes:

| Field | Role |
| --- | --- |
| `managerJobExecutionId` | Manager execution sending the chunk |
| `managerStepExecutionId` | Manager step reading/batching chunks |
| `chunkCorrelationId` | Protocol request–reply identity |
| `logicalWorkId` | Application-defined work unit, if any |
| `attempt` | Attempt count per defined layer |
| `workerInstance` | JVM receiving and processing the chunk |
| `event` | Received, processing, committed, reply failed... |

If your architecture intentionally ties each chunk to a business shard or time window, you may log a custom `partitionName` **per application contract**, clearly documenting it as a business partition rather than a `StepExecution` partition.

### Why Does This Distinction Matter?

If a dashboard displays a nonexistent partition name while debugging a redelivered chunk, operators waste time hunting for a `StepExecution` that doesn't exist. Identify the model's **true unit of work** before designing loggers.

## 19. Correlation Headers Are Not Partition Identities

In Spring Integration and middleware, you may encounter:

- `correlationId`: pairs request–reply or message groups, depending on component.
- `sequenceNumber`/`sequenceSize`: position and count in a splitter/aggregator group.
- `replyChannel` or broker `reply-to`: return path for replies.
- `MessageHeaders.ID`: message envelope identity.
- `traceId`: links observability spans across services.

Meanwhile, **`partitionName`** represents a logical data slice. A single partition can span multiple requests or attempts during recovery; correlation IDs do not need to match partition names.

~~~text
partitionName  = time-0002

Initial attempt/execution:
  jobExecutionId  = 8100
  stepExecutionId = 8142
  correlationId   = req-8100-8142-1

Recovery execution:
  jobExecutionId  = 8125
  stepExecutionId = 8221
  correlationId   = req-8125-8221-1
~~~

This is an illustrative application identifier format, not a mandatory Spring Batch Integration wire format.

### Never Overwrite Framework Headers

If the messaging gateway or remote partitioning handler owns `correlationId` to match replies, the application must not overwrite it with `partitionName` and expect request/reply to keep working. You can add a separate **application header**, verifying mappers/converters preserve it across RabbitMQ/Kafka.

Header mapping tests must prove:

1. The value arrives at the worker after serialization.
2. Data type and encoding are preserved.
3. The header does not conflict with `ExecutionContext`.
4. Values contain no sensitive data or newline/log-injection characters.
5. Replies correlate back to the right requests even when workers finish out of order.

## 20. Retries, Restarts, and Logging One Partition Across Multiple Executions

The same partition name can appear in a failed run and its subsequent restart. Filtering logs by:

~~~text
jobName=normalizeOrdersJob
partitionName=time-0002
businessRunKey=2026-11-25
~~~

might show:

~~~text
09:00  jobExec=8100 stepExec=8142 worker=worker-a
       partition=time-0002 event=partition_started

09:05  jobExec=8100 stepExec=8142 worker=worker-a
       partition=time-0002 event=partition_failed

09:12  jobExec=8125 stepExec=8221 worker=worker-b
       partition=time-0002 event=partition_started

09:17  jobExec=8125 stepExec=8221 worker=worker-b
       partition=time-0002 event=partition_finished status=COMPLETED
~~~

**Never assume** every restart lays out `StepExecution`s identically to this example; actual IDs/names depend on framework and checkpoint state. What matters is that logs clearly distinguish **logical work**, **execution attempt**, and **worker instance**.

### When Should You Add Attempt Counters?

When transport can redeliver the same message within one execution, attempts may be tracked at the broker/handler layer separately from `JobExecution` counts. Use explicit names like `messageAttempt` or `handlerRetryAttempt` with clear scope, avoiding an ambiguous generic `retryCount`.

### Partition Inputs Must Stay Stable

Start logs should include or link to pinned `fromInclusive`, `toExclusive`, and shard/cutoff values. If partitioning logic changes on restart, the same name `time-0002` could receive different data—a restart/correctness bug, not merely a logging issue.

## 21. Worker Crash: A Missing Finish Log Does Not Mean Rollback

A tricky incident:

~~~text
T0  Worker receives partition time-0002
T1  Worker processes 15 chunks
T2  15th chunk COMMITs to DB
T3  JVM dies before sending reply/finish log
T4  Manager has not received final outcome
~~~

Inspecting logs, you may see `partition_progress` with no `partition_finished`. Never conclude all 15 chunks rolled back: the DB may have committed partial chunks and `JobRepository` may hold matching checkpoints.

**Always combine:**

- `StepExecution` and `ExecutionContext` in `JobRepository`.
- Resource commit/rollback state per actual transactions.
- Broker request/ack/reply state, if applicable.
- Business ledger/idempotency to prevent unsafe reprocessing.
- Worker liveness and timestamps to pinpoint the failure.

### Log Uncertain State Honestly

Example:

~~~text
ERROR event=partition_reply_failed
      partitionName=time-0002
      stepExecutionId=8142
      dbCommitStatus=COMMITTED
      replyDeliveryStatus=UNKNOWN
      errorCategory=BROKER_CONNECTION_LOST
~~~

Log `COMMITTED` only when the worker truly observed commit success; otherwise log `UNKNOWN`. Separate **directly observed facts** from post-timeout guesses.

A lost reply does not authorize parallel execution on another worker. Especially in remote partitioning, verify `StepExecution` ownership before re-dispatching.

## 22. Error Logs Should Capture Phase and Recoverability

Common worker error categories:

| Phase | Error Examples | Useful Fields |
| --- | --- | --- |
| `READ` | Query timeout, cursor closed | Data range, SQL category, checkpoint |
| `PROCESS` | Validation, CPU timeout, API 429 | Processor/operation, retryable |
| `WRITE` | Deadlock, unique conflict, lock wait | Transaction status, chunk size |
| `COMMIT` | Transaction manager/DB error | Is commit outcome certain? |
| `REPLY` | Broker disconnect | Correlation, reply status |
| `RESTART` | Checkpoint mismatch | Previous/current execution IDs |
| `SHUTDOWN` | Forced stop | In-flight/unacked/chunk state |

Error log example:

~~~text
event=chunk_retry
partitionName=time-0002
stepExecutionId=8142
phase=WRITE
errorCategory=DB_DEADLOCK
retryAttempt=2
backoffMs=400
outcome=RETRYING
~~~

Never log `status=FAILED` on a transient event when the step may still finish `COMPLETED` after retry. Distinguish `chunk_retry`, `chunk_error`, and `partition_failed`.

### Stack Traces and Rate Limiting

A full stack trace at `ERROR` once retries are exhausted helps debugging. Thousands of identical retries, however, do not need thousands of full stack traces. Use metrics/counters, sampling, and keep full context on initial and final failures.

Never log raw `Exception.getMessage()` if it can expose URLs with tokens, SQL parameters, or PII without passing through a redaction policy.

## 23. Logs vs. Metrics, Traces, and Business Reconciliation

| Source | Best At Answering | Does Not Replace |
| --- | --- | --- |
| Structured logs | Which milestones/errors did a specific partition hit? | Real checkpoints |
| Metrics | How many partitions are slow, p95s, throughput, pool waits? | Written item lists |
| Distributed tracing | How did a request flow across manager/broker/worker? | Business idempotency |
| `JobRepository` | Which `StepExecution`s finished and where do checkpoints sit? | Detailed network/API timelines |
| Business DB/ledger | Are outputs complete, deduplicated, and version-correct? | Timeout root causes |

### Metric Cardinality

`partitionName` and `jobExecutionId` can take on huge numbers of values. With 10,000 partitions per day, using `(jobExecutionId, partitionName)` as Prometheus counter labels creates massive time-series cardinality.

Default recommendation:

- **Logs/traces:** include full `partitionName`, `stepExecutionId`, and `correlationId` for targeted troubleshooting.
- **Metrics:** keep bounded label sets like `job`, `step`, `status`, `workerPool`, `errorCategory`.
- **Business audits:** store business keys in access-controlled storage rather than turning them into metric labels.

In small systems with fixed partition names and bounded cardinality, per-partition metrics may be reasonable. That is a scale-driven operational choice, not an absolute ban.

## 24. Distributed Tracing Across Manager and Workers

Tracing context can ride in message headers if supported by framework instrumentation. **MDC does not cross networks automatically.**

~~~mermaid
sequenceDiagram
    participant M as Manager JVM
    participant Q as Broker
    participant W as Worker JVM
    participant T as Telemetry backend

    M->>Q: Request + trace context
    Q->>W: Message delivered
    W->>W: Restore trace context
    W->>W: Read StepExecution/partitionName
    W->>T: Spans and logs with execution identity
    W-->>Q: Reply/correlation per protocol
    Q-->>M: Reply
~~~

Distinguish IDs:

- `traceId`: links spans within a trace.
- `correlationId`: pairs a request–reply or message group.
- `partitionName`: logical data slice.
- `stepExecutionId`: specific execution in `JobRepository`.
- `businessEventId`: side-effect/deduplication identifier.

Never use trace IDs as idempotency keys. If traces are sampled, you still need logs, metrics, and `JobRepository` for critical errors.

### Propagation Pitfalls

- Header mappers may strip `traceparent` or custom headers.
- Workers may start new spans on message arrival; never assume every process shares one `ThreadLocal`.
- In-JVM `replyChannel` messages may not serialize identically.
- Async callbacks need context propagation aligned with your tracing backend and executor.
- Never trust authorization attributes from unverified trace baggage.

## 25. Log Volume: Do Not Emit INFO Logs for Every Item

Across 20 million items, one 300-byte log line per item produces:

\[
20{,}000{,}000\times300
=6{,}000{,}000{,}000\ \mathrm{bytes}
\]

That is roughly **6 decimal GB** for those lines alone, before JSON overhead, indexing, replication, stack traces, or retries.

### Practical Logging Policy

- **INFO:** partition start/finish, periodic progress, error/retry summaries.
- **WARN:** notable retries, slow partitions, backlogs above threshold.
- **ERROR:** terminal failures, data conflicts, or incidents needing intervention.
- **DEBUG:** item-level diagnostics during controlled troubleshooting windows.
- **TRACE:** enable only briefly when needed—never by default on large batches.
- **Metrics:** replace per-chunk latency logs.

Log progress **every 30 seconds** or **every 100 chunks**, depending on workload distribution. Rate-limit repeated error logs and enforce proper retention.

### Never Use Logs as a Commit Counter

Retried items may log multiple times; `readCount` can differ from `writeCount` due to filtering/skipping; and `StepExecution` checkpoints depend on transactions. Measure useful throughput by validly committed business operations over total elapsed time, not by counting `INFO` log lines.

## 26. Security: partitionName Must Never Leak PII

When partitioning by customer or tenant, never put emails, addresses, or card numbers in partition names.

Good:

~~~text
partitionName=tenant-shard-0007
partitionName=time-20261125-02
partitionName=range-0012
~~~

Bad:

~~~text
partitionName=customer-email@example.org
partitionName=payment-card-number-here
partitionName=access-token-here
~~~

### Safeguards

1. Use shard IDs or pseudonymous keys wherever sufficient for operations.
2. Validate/truncate length and character sets of headers before logging.
3. Prevent log injection with structured fields and JSON escaping.
4. Keep raw payloads, tokens, passwords, and sensitive query parameters out of exception logs.
5. Enforce environment- and role-based access controls on log viewers.
6. Apply retention and redaction policies.
7. Never use `partitionName` in logs as a data access authorization check.

Logging is an **observability** function, not an authorization control.

## 27. Finding a Slow Partition and Pinpointing the Bottleneck

Suppose a log query filters:

~~~text
jobName=normalizeOrdersJob
jobExecutionId=8100
partitionName=time-0002
~~~

Timeline:

~~~text
02:00 event=partition_started from=... to=...
02:03 event=partition_progress readCount=250000
02:07 event=chunk_retry errorCategory=DB_DEADLOCK
02:10 event=partition_progress readCount=420000
02:13 event=partition_failed status=FAILED
~~~

This is a **logical filter specification**, not syntax for a specific log engine; Elasticsearch/OpenSearch, Loki, and Splunk use different query syntax.

Combine with metrics:

| Signal | Likely Suspect |
| --- | --- |
| High SQL p95 and slow `readCount` growth | Reader query, missing index, or source DB |
| Fast `readCount`, slow `writeCount` | Writer or target DB bottleneck |
| High DB lock waits | Hot rows or transaction contention |
| High worker CPU, idle DB | CPU-bound processor |
| High JDBC pool pending waits | Undersized pool or connections held too long |
| High broker queue age, idle worker CPU | Inbound routing or consumer configuration |
| Spiking simultaneous retries | Downstream outage / retry storm |
| One partition holds far more items | Data skew |
| Missing finish log after worker crash | Check `JobRepository`; do not assume rollback |

Never add workers simply because one partition looks slow: if DB lock waits are already high, higher concurrency makes things worse.

## 28. JUnit Test: MDC Is Cleared After StepExecution

Unit/component-test listeners early to catch identity leaks.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

import org.junit.jupiter.api.Test;
import org.slf4j.MDC;
import org.springframework.batch.core.StepExecution;
import org.springframework.batch.test.MetaDataInstanceFactory;

class PartitionLoggingListenerTest {

    private final PartitionLoggingListener listener =
            new PartitionLoggingListener();

    @Test
    void contextIsClearedAfterStep() {
        StepExecution execution =
                MetaDataInstanceFactory.createStepExecution();

        execution.getExecutionContext().putString(
                "partitionName", "time-0002");

        try {
            listener.beforeStep(execution);
            assertEquals(
                    "time-0002", MDC.get("partitionName"));
        } finally {
            listener.afterStep(execution);
        }

        assertNull(MDC.get("partitionName"));
        assertNull(MDC.get("jobExecutionId"));
        assertNull(MDC.get("stepExecutionId"));
        assertNull(MDC.get("stepName"));
    }
}
~~~

This test assumes `spring-batch-test`, JUnit 5, and an SLF4J provider supporting MDC. Also test against a real logging backend in integration tests, since `MDC.get` in memory does not prove fields actually render to stdout/collectors.

### Additional Tests to Include

- Blank `partitionName` → listener fails explicitly without leaving stale MDC.
- Two partitions A/B running concurrently → zero identity swaps.
- B runs immediately after A on **the same thread-pool thread** → B never inherits A's name.
- Chunk throws an exception → error log still carries the right partition.
- Async worker `StepExecutor` → tasks carry context per configured propagation.
- Formatter output includes `partitionName` in actual JSON/text output, not only in memory.

## 29. Testing Thread Reuse and Propagation Bugs

A `TaskDecorator` test must run **at least two or three sequential tasks on the same thread**, because the first task can pass even if cleanup is broken.

Scenario:

1. Create a `ThreadPoolTaskExecutor` with `core=max=1`.
2. On the submitting thread, put partition A in MDC and submit task A.
3. Put partition B in MDC and submit task B.
4. Clear MDC on the caller and submit task C.
5. Assert task A sees A, B sees B, and C sees neither A nor B.
6. Have task B throw an exception and verify `TaskDecorator` still restores/clears MDC.
7. Run multiple concurrent tasks using `CountDownLatch` with finite timeouts.

**Limitation:** the decorator copies only MDC present at submission time; it cannot discover a partition for a manager-created task if the caller never bound the identity. Separate tests must verify context binding at the worker `StepExecution` boundary.

Furthermore, if chunk code spawns `CompletableFuture`s onto another executor, test propagation on that executor too. Never conclude one `TaskDecorator` covers your entire threading model.

## 30. Multi-JVM Integration Testing and Fault Injection

A realistic test topology:

~~~mermaid
flowchart TB
    M["Manager JVM"] --> Q[["Request/reply broker"]]
    Q --> W1["Worker JVM A"]
    Q --> W2["Worker JVM B"]
    W1 --> J[("JobRepository")]
    W2 --> J
    M --> J
    W1 --> D[("Business DB")]
    W2 --> D
    W1 --> L[["Log collector"]]
    W2 --> L
    M --> L
~~~

| Scenario | What to Verify in Logs | What to Verify Outside Logs |
| --- | --- | --- |
| Two partitions run concurrently | Identities never cross over | Data ranges do not overlap |
| Worker A slow, B fast | Progress/elapsed remain isolated | Manager still aggregates accurately |
| Kill before DB commit | Finish log may be missing | Rollback and restart work cleanly |
| Kill after commit, before reply | Logs end abruptly | Writer does not duplicate side effects |
| Broker redelivery | Correlation/attempt supports tracing | No duplicate data processing |
| Manager times out while worker runs | Timeline reflects ambiguous status | Same `StepExecution` not blindly reassigned |
| Header stripped in transit | Logs warn on missing metadata | Worker still reads `ExecutionContext` |
| Restart on different worker | Logical partition name stays constant | Inputs and checkpoints remain stable |
| Rolling deploy | Worker/version appears in logs | Protocol remains compatible |

**Note:** a worker killed forcibly may never run `afterStep` or flush buffers. Never make the existence of `partition_finished` your sole correctness gate. Cross-check `JobRepository`, target DB, and broker state.

## 31. Case Study: 24 Million Events and 16 Partitions

A system aggregates **24,000,000 events** with a **25-minute** SLA. The manager divides inputs into 16 partitions with stable bounds; eight worker JVMs process in parallel.

Ideal minimum throughput:

\[
R_{\mathrm{required}}
=\frac{24{,}000{,}000}{25\times60}
=16{,}000\ \mathrm{items/s}
\]

Before adding partition-aware logging, dashboards showed only that the job missed its SLA—with zero visibility into which slice stalled.

### Step 1 — Standardize Metadata

Each worker logs:

~~~text
partitionName=time-0000 ... time-0015
jobExecutionId=<current execution>
stepExecutionId=<current worker execution>
workerInstance=<executing JVM>
fromInclusive=<window start>
toExclusive=<window end, exclusive>
~~~

The manager retains the partition list and pinned `JobParameters`/cutoffs. Workers emit `partition_started`, periodic progress, and `partition_finished` or error events.

### Step 2 — Pinpoint the Slow Partition

Suppose 15 partitions finish in 13–18 minutes while `time-0011` takes 27 minutes. Logs show repeated `DB_LOCK_TIMEOUT` events; worker CPU is low while DB lock waits spike.

This points to **hot-row contention or long transactions**, not a shortage of JVMs.

### Step 3 — Hypothetical Benchmark

| Configuration | Useful Throughput | Ideal Time (24M / N) | Data Correctness |
| --- | ---: | ---: | --- |
| 4 JVMs, high DB locks | 10,000 items/s | 40.0 min | PASS |
| 8 JVMs, high DB locks | 13,500 items/s | 29.6 min | PASS |
| 12 JVMs, high DB locks | 13,800 items/s | 29.0 min | PASS, costly |
| 8 JVMs after fixing contention | 18,500 items/s | 21.6 min | PASS |
| 12 JVMs after fixing contention | 19,000 items/s | 21.1 min | PASS, tiny marginal gain |

All numbers are **hypothetical**; `N/R` estimates minimum throughput time rather than guaranteeing SLA. Logging reveals bottlenecks, yet **logging alone never speeds up a job**.

### Step 4 — Verify Restart

Kill the worker handling `time-0011` right after committing a chunk yet before replying. After recovery:

- Partition identity and range remain unchanged.
- Logs separate distinct worker instances and execution attempts.
- Zero duplicate side effects occur per business key.
- `JobRepository` reflects accurate states.
- At job end, reconciliation confirms all valid business events landed.

**Lesson:** when partition-aware logs connect to metrics and metadata, “slow job” becomes an answerable diagnostic question: **which partition, which phase, which contended resource, and what committed prior to failure**.

## 32. Common Implementation Mistakes

| Mistake | Consequence | Correct Approach |
| --- | --- | --- |
| Logging only hostname/thread | Unknown data scope | Log `partitionName` + execution IDs |
| Logging only `partitionName` | Mixes multiple runs/restarts | Add job/step identities |
| Splitting `stepName` arbitrarily | Breaks if naming convention changes | Store identity explicitly in `ExecutionContext` |
| Minting a new UUID partition name per retry | Cannot correlate logical work | Deterministic names with separate attempt fields |
| Singleton field `currentPartition` | Races under parallel `StepExecution`s | Stateless listener with thread-scoped MDC |
| Forgetting to clear MDC | Run B logs partition A | Cleanup in `finally`/`afterStep` |
| Binding MDC only on manager thread | Worker threads/JVMs lack context | Bind from `StepExecution` inside workers |
| Expecting `TaskDecorator` to know partitions | Copies missing/wrong context | Propagate from explicit identity source |
| Forcing fake `partitionName` in remote chunking | Misleads operators on execution model | Use chunk correlation/work IDs |
| Logging `INFO` on every item | Wastes CPU/I/O and log budget | Use summary logs + metrics |
| Using `partitionName` as unbounded metric label | Cardinality explosion | Keep dynamic IDs in logs/traces |
| Logging raw payloads/tokens | Data exposure | Apply redaction and access controls |
| Treating finish log as DB commit proof | Crashes/async side effects | Rely on `JobRepository` and reconciliation |
| Treating `writeCount` as unique keys | Skewed by retries/filters/skips | Reconcile distinct business keys |
| Skipping post-commit crash tests | Misses duplicate windows | Perform fault injection |
| Treating broker FIFO as DB commit order | Workers can finish out of order | Enforce sequence guards when required |
| Adding workers under high DB lock waits | Worsens contention | Profile SQL/locks and fix bottlenecks |

## 33. Implementation and Operations Checklist

- [ ] Partition names are deterministic, unique within the run, and contain no PII.
- [ ] `Partitioner` writes `partitionName` and input bounds cleanly into `ExecutionContext`.
- [ ] Map keys and `ExecutionContext.partitionName` match consistently.
- [ ] Input cutoffs/windows remain immutable across restarts.
- [ ] Workers log `jobExecutionId`, `stepExecutionId`, `stepName`, and `workerInstance`.
- [ ] Structured schema includes `timestamp`, `level`, `event`, and `partitionName`.
- [ ] Logging backend actually renders MDC/JSON fields to output/collectors.
- [ ] Listeners are stateless with no mutable `currentPartition` fields.
- [ ] MDC is cleared even when tasks/steps throw exceptions.
- [ ] `TaskExecutor` propagation is tested across real threads and thread reuse.
- [ ] Code never assumes MDC crosses brokers or JVMs automatically.
- [ ] Integration protocol correlation/reply headers are never overwritten.
- [ ] Remote chunking is not tagged with fabricated partition identities.
- [ ] Lifecycle events cover start/progress/finish/error at sensible frequencies.
- [ ] Metrics track throughput, DB pool waits/locks, broker queue age, and retries.
- [ ] Metric labels avoid unbounded dynamic IDs.
- [ ] Log redaction, retention, and access-control policies are enforced.
- [ ] Delayed/duplicate/timed-out replies are logged with accurate correlation.
- [ ] Restarts distinguish logical partitions from new executions/attempts.
- [ ] Ambiguous commit outcomes log `UNKNOWN` rather than guessing.
- [ ] Concurrent partitions, MDC cleanup, and async callbacks are tested.
- [ ] Worker crashes before/after commit, redeliveries, and restarts are tested.
- [ ] `JobRepository` and business DB are reconciled instead of trusting logs alone.
- [ ] Runbooks explain how to diagnose slow/failed partitions from logs and metrics.
- [ ] SLAs are evaluated using end-to-end runtime plus data correctness.

## 34. Self-Check Questions

**1. Why isn't `partitionName=time-0002` alone enough for troubleshooting?**

Because the same name can appear across multiple `JobExecution`s, restarts, or different jobs. You also need `jobName`, `jobExecutionId`, `stepExecutionId`, `workerInstance`, and timestamps.

**2. Does Spring Batch automatically insert `partitionName` into every `ExecutionContext`?**

Do not assume so. `Partitioner` returns a Map keyed by partition name; the application should explicitly place `partitionName` in `ExecutionContext` as an explicit logging contract.

**3. Why shouldn't you parse `stepExecution.getStepName()` on colons to extract the partition?**

Because naming conventions can change or be customized, breaking parsing. Log the raw `stepName` and read partition identity from the agreed `ExecutionContext` contract.

**4. Does MDC travel automatically across RabbitMQ/Kafka from manager to workers?**

Not automatically. Workers must rebuild context from `StepExecution`; tracing and correlation headers have separate propagation mechanisms that must be tested.

**5. What makes a singleton listener holding a `currentPartitionName` field dangerous?**

Two concurrent `StepExecution`s overwrite the field, causing partition A's logs to print partition B's name.

**6. Why must you clear MDC in `finally` and test thread reuse?**

Thread pools reuse threads. Without cleanup, subsequent tasks inherit stale partition identities even though the first task logged accurately.

**7. Can `TaskDecorator` infer `partitionName` directly from `TaskExecutor`?**

No. It only copies MDC already present on the submitting thread; if the caller lacks the right partition identity, the task lacks it too.

**8. In remote chunking, what fields should be logged instead of `partitionName` when no partitions exist?**

Log request/chunk correlation IDs, logical work IDs, and manager job/step execution identities per contract.

**9. Why shouldn't you put every `partitionName` and `JobExecutionId` into metric labels?**

Because cardinality explodes with partition and run counts. Logs and traces handle dynamic IDs well, while metrics should stay aggregated.

**10. A worker commits to the DB and dies before logging `partition_finished`. Can you assume a rollback occurred?**

No. Inspect `JobRepository`, DB state, broker state, and idempotency ledgers; the final log line may simply never have flushed.

**11. Does `readCount=100000` and `writeCount=95000` necessarily mean 5,000 items were lost?**

No. Filtering, skipping, rollbacks, and counter mechanics can explain the difference. Check metadata and reconcile business keys.

**12. Why shouldn't you `INFO`-log every item?**

Tens of millions of items generate gigabytes of logs, spiking CPU, I/O, and collector costs. Combine lifecycle/progress logs with metrics and targeted `DEBUG` windows.

**13. Partition `time-0002` ran on `worker-a`, then recovered on `worker-b`. Which fields should remain constant?**

The partition name and logical input range must remain constant; `workerInstance` and execution IDs legitimately change during recovery.

**14. How do you verify a partition is slow due to DB locks rather than too few threads?**

Compare partition progress timelines with DB lock waits, SQL p95 latency, pool pending waits, and worker CPU. When lock waits are high, adding concurrency backfires.

**15. Does logging `partitionName` replace a business idempotency key?**

No. A partition name identifies a work slice containing many business events. Deduplication must rely on side-effect keys and proper transactions.

---

**Remember:** **Partition name is the logical identity of a data slice**, not a thread name, hostname, message ID, or business idempotency key. For trustworthy worker logging, store partition names explicitly in `ExecutionContext`; log alongside `JobExecution`/`StepExecution` and worker instance; bind MDC on the right thread and clean up strictly. When scaling across JVMs, workers must reconstruct context from durable metadata instead of relying on the manager's `ThreadLocal`. Combine structured logs, metrics, tracing, `JobRepository`, and business-data reconciliation to answer **which partition stalled, where it failed, what committed, and how to recover**.
