# Logging by Partition Name in Spring Batch

> **Chapter:** Observability
>
> **Module:** SPRING_BATCH_SCALING_OPERATIONS — Scaling Spring Batch for large-data workloads with multi-threaded steps, parallel steps, partitioning, and distributed processing models; measuring bottlenecks, ensuring thread safety, handling retry/restart, operating jobs, and choosing an architecture suited to available resources.

When a job runs 16 partitions in parallel, a log line like `"Processing order"` is no longer enough to identify **which worker processed it**, **which slice of data was affected**, and **which run or restart produced the outcome**. Relying solely on thread names or timestamps can turn incident triage into hours of guesswork. **Logging by partition name** attaches each work slice's context to read, process, write, rollback, and worker step completion events.

However, merely having a `partitionName` field in logs does not automatically make logs trustworthy: you must know where the partition key comes from, distinguish it from `StepExecutionId`, **propagate context across threads/brokers properly**, clean up `MDC` when threads are reused, and avoid printing sensitive data.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish `jobName`, `JobInstanceId`, `JobExecutionId`, `StepExecutionId`, `stepName`, and `partitionName` in Spring Batch.
2. Design **structured logging** to query by partition, worker, input snapshot, status, and error code without fragile string concatenation.
3. Attach context via `StepExecutionListener` and SLF4J `MDC`; know exactly where to **clear MDC** on completion.
4. Propagate MDC to **chunk threads** with `TaskDecorator` and re-bind correlation in **remote workers**, without assuming `ThreadLocal` crosses executors or brokers automatically.
5. Design logs for skip/retry/rollback/restart, avoiding false “committed” messages and log floods during mass record failures.
6. Test partition context against cross-talk and combine logs with `JobRepository`, metrics, and tracing to investigate production incidents.

## 1. The Operational Problem: Logs from 16 Workers Interleaved

Suppose the manager splits 4 million orders into 16 partitions. Some run on machine A, while others run on worker pods B, C, and D.

~~~text
2026-11-26 10:00:01 INFO  Processing batch
2026-11-26 10:00:02 WARN  Order validation failed
2026-11-26 10:00:02 ERROR Database timeout
2026-11-26 10:00:03 INFO  Processing batch
~~~

These lines fail to answer:

- Which **partition** hit the database timeout?
- Did it happen in the initial `JobExecution` or during a **restart**?
- Which **file/range/tenant** was that partition reading?
- Did the error cause the worker to become `FAILED`, or was the chunk retried and succeeded?
- Which slice of work needs to be replayed without re-running `COMPLETED` partitions?

A better structured log:

~~~text
time=2026-11-26T10:00:02Z level=ERROR
event=chunk_rollback job=ordersImport
jobExecutionId=502 stepExecutionId=719
stepName=ordersWorker:partition-0007
partitionName=partition-0007
sourceVersion=orders-2026-11-26
workerId=worker-pod-b
errorCode=DB_CONNECTION_TIMEOUT
message="Chunk transaction rolled back"
~~~

This is an **illustrative event sample**, not default Spring Batch output or an automatically generated Logback format. Fields must be explicitly configured/logged, and part of the metadata must be supplied by the application.

## 2. Identifiers That Must Not Be Equated

| Field | Meaning | Stable across restarts? | Used for |
| --- | --- | --- | --- |
| `jobName` | Job name, e.g., `ordersImport` | Yes | Grouping pipeline types |
| `JobInstanceId` | A `JobInstance` identified by job name + identifying parameters | **Yes** when restarting the same instance | Linking history of the same logical job |
| `JobExecutionId` | One **execution attempt** of a JobInstance | No; restart creates a new execution | Investigating a single run |
| `StepExecutionId` | One **step/worker step execution** | Can change on restart | Looking up worker metadata/checkpoints/counters |
| `stepName` | Step execution name | Usually stable according to partition plan | Looking up `StepExecution`, step structure |
| `partitionName` | **Logical partition key** returned by `Partitioner` | **Should be stable** if input plan stays the same | Correlating logs across runs/retries of the same slice |
| `workerId` | Pod/host/process/container executing the work | Can change | Investigating nodes, pools, infrastructure issues |
| `sourceVersion` | Input snapshot/manifest version | Must be immutable within the same plan | Data reconciliation and replay |
| `correlationId` | Request/reply/message exchange flow ID | Per transport contract | Tracing a request across components |

**Important:** `partitionName` is the **logical partition name**, not `StepExecutionId`, thread name, or process ID. Partition `partition-0007` may be handled by a different worker on restart while still representing the **same data range**.

### Does the Step Name Always Contain the Partition Name?

In familiar partitioning setups, a worker `StepExecution` typically has a name like:

~~~text
ordersWorker:partition-0007
~~~

This is a **naming convention produced by the splitter mechanism in that model**, and you should not assume every architecture or remote adapter stores this exact format. A non-partitioned step only has the step name; an application may customize its splitter/naming.

**Reliable approach:** use `stepExecution.getStepName()` for `stepName`, and explicitly place `partitionName` into `ExecutionContext` from `Partitioner` so it has a **dedicated field**. Avoid deriving the partition key via `split(":")` on the step name string: changing the naming convention will corrupt logs or break parsers.

## 3. Designing the Log Schema Before Adding MDC

For Batch workloads, maintain a **consistent semantic schema**, whether the output is JSON or `key=value` text logs.

| Group | Suggested fields | Notes |
| --- | --- | --- |
| Time | `timestamp`, `level` | UTC and consistent timestamp format |
| Pipeline | `service`, `jobName`, `jobInstanceId`, `jobExecutionId` | Distinguish job types and runs |
| Worker | `stepName`, `stepExecutionId`, `partitionName`, `workerId` | Correlate metadata and nodes |
| Data | `sourceVersion`, `fileId` or `rangeId` | Never log full payloads/PII |
| Event | `event`, `phase`, `outcome` | Controlled vocabulary |
| Error | `errorCode`, `exceptionType`, `retryable` | Categorize root causes instead of free-text messages only |
| Correlation | `traceId`, `spanId`, `correlationId`, `messageId` | Included when tracing/broker actually provides them |
| Measurements | `readCount`, `writeCount`, `skipCount`, `rollbackCount`, `elapsedMs` | Choose appropriate summary events |

Fields with different meanings must **not share the same name**. For example, `jobExecutionId` must never be set to `JobInstanceId`; `partitionName` must never default to `workerId`.

### Fixed Set of Event Names

~~~text
job_started / job_finished
partition_started / partition_finished
chunk_committed / chunk_rollback
item_skipped / item_filtered_summary
retry_exhausted
worker_disconnected / reply_timeout
partition_restarted / reconciliation_mismatch
~~~

Exact names depend on your system, but maintain them as a **log contract**. Dashboards/alerts on `event=chunk_rollback` are far more reliable than searching for English message strings that change during refactoring.

## 4. Partitioner Putting Partition Name into ExecutionContext

`Partitioner.partition(gridSize)` returns a `Map<String, ExecutionContext>`. The **map key** is the logical partition name; values inside the context hold the range parameters for the worker.

~~~java
import java.util.LinkedHashMap;
import java.util.Map;

import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.item.ExecutionContext;

public final class FilePartitioner implements Partitioner {

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        Map<String, ExecutionContext> result = new LinkedHashMap<>();

        // Example: list of files finalized in the input manifest.
        for (int i = 0; i < gridSize; i++) {
            String name = "partition-%04d".formatted(i);
            ExecutionContext context = new ExecutionContext();
            context.putString("partitionName", name);
            context.putString("fileId", "orders-" + i + ".csv");
            context.putString("sourceVersion", "snapshot-2026-11-26");
            result.put(name, context);
        }
        return result;
    }
}
~~~

This snippet illustrates Java 17/Spring Batch 5.x. In production, do not **blindly assume there are exactly `gridSize` files**; `Partitioner` must work from a finalized real manifest/range, handle fewer or more files than `gridSize`, include tenant context if applicable, and guarantee no duplicate or missed data. `sourceVersion` should come from a real parameter/snapshot rather than being hardcoded.

### Why Store partitionName in Two Places?

~~~text
partition map key    : partition-0007
ExecutionContext key : partitionName = partition-0007
Worker StepExecution : ordersWorker:partition-0007 (in common configurations)
~~~

The map key lets the splitter identify logical partitions; `ExecutionContext` gives listeners/readers and remote workers an explicit field from metadata. This is an **application convention** that avoids parsing the step name.

**Do not** generate `partitionName = UUID.randomUUID()` on every restart. If the same logical partition changes its name and range, logs can no longer reliably support tracing or checkpoint recovery.

## 5. What Is MDC and How Does It Help Logging?

SLF4J provides `MDC` (*Mapped Diagnostic Context*) to attach `key=value` pairs to the **current thread's context** when supported by the logging backend. Logback typically outputs these values via `%X{key}` in patterns or through a structured encoder.

Example:

~~~java
import org.slf4j.MDC;

MDC.put("partitionName", "partition-0007");
log.info("Worker started");
MDC.remove("partitionName");
~~~

With proper backend configuration, logs can automatically carry `partitionName=partition-0007` without embedding that string in every `log.info(...)` call.

### Limitations to Understand

- MDC is **not a business data store**: it assists logging, not partition or restart decisions.
- Common backend MDC implementations rely on **thread-local context** and do not automatically propagate safely to other threads.
- Thread pools **reuse threads**. If you forget to clear MDC, the next worker may inherit the previous worker's `partitionName`.
- MDC **does not cross message brokers or networks** unless a mechanism passes context in message headers/payloads.
- If an event requires exact identity for auditing, persist that identity in the **business record/quarantine**, rather than relying solely on MDC appearing in logs.
- MDC can be empty in `JobLauncher`, manager flows, background tasks, or threads outside step scope; the log schema should represent `null/unknown` honestly rather than fabricating a partition.

## 6. Binding MDC in the Worker Step Lifecycle

A natural place to establish lifecycle log context is a `StepExecutionListener` registered on the **worker step**. From `StepExecution`, we read authoritative metadata; `partitionName` is passed via `ExecutionContext`.

### 6.1. Illustrative Listener

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.slf4j.MDC;

import org.springframework.batch.core.ExitStatus;
import org.springframework.batch.core.StepExecution;
import org.springframework.batch.core.StepExecutionListener;
import org.springframework.batch.item.ExecutionContext;

public final class PartitionLoggingListener
        implements StepExecutionListener {

    private static final Logger log =
            LoggerFactory.getLogger(PartitionLoggingListener.class);

    private static final String[] KEYS = {
            "jobName", "jobInstanceId", "jobExecutionId",
            "stepExecutionId", "stepName", "partitionName",
            "fileId", "sourceVersion"
    };

    @Override
    public void beforeStep(StepExecution step) {
        MDC.put("jobName",
                step.getJobExecution().getJobInstance().getJobName());
        MDC.put("jobInstanceId", String.valueOf(
                step.getJobExecution().getJobInstance().getId()));
        MDC.put("jobExecutionId", String.valueOf(
                step.getJobExecution().getId()));
        MDC.put("stepExecutionId", String.valueOf(step.getId()));
        MDC.put("stepName", step.getStepName());

        ExecutionContext context = step.getExecutionContext();
        MDC.put("partitionName",
                context.containsKey("partitionName")
                        ? context.getString("partitionName") : "not-partitioned");

        if (context.containsKey("fileId")) {
            MDC.put("fileId", context.getString("fileId"));
        }
        if (context.containsKey("sourceVersion")) {
            MDC.put("sourceVersion",
                    context.getString("sourceVersion"));
        }

        log.info("event=partition_started status={}",
                step.getStatus());
    }

    @Override
    public ExitStatus afterStep(StepExecution step) {
        try {
            log.info(
                "event=partition_finished status={} exitCode={} "
                + "readCount={} writeCount={} skipCount={} rollbackCount={}",
                step.getStatus(),
                step.getExitStatus().getExitCode(),
                step.getReadCount(),
                step.getWriteCount(),
                step.getSkipCount(),
                step.getRollbackCount());
            return null; // Do not alter the framework's ExitStatus.
        } finally {
            for (String key : KEYS) {
                MDC.remove(key);
            }
        }
    }
}
~~~

**Characteristics of this example:** The listener **holds no mutable per-partition fields**, so a single singleton can serve multiple workers as long as callbacks run on separate threads. When `afterStep` runs under normal lifecycle execution, it cleans up the keys the listener added. This demonstrates binding context **on the thread executing the callbacks**; it does not imply that logs on other threads automatically receive MDC.

**Important constraints:**

1. Register the listener on the **worker step**, not only on the manager `PartitionStep`; the manager does not process individual worker items.
2. The `KEYS` names belong to an application-owned namespace. If other interceptors already use those MDC keys, do not blindly delete/overwrite them; use a dedicated namespace or scoped save/restore.
3. If the process is hard-killed, `afterStep` will not run. Task/thread reuse still requires independent cleanup.
4. If `beforeStep` throws halfway through, proper cleanup in the framework/adapter is needed; in production, consider wrapping MDC binding in `try/finally` at the execution boundary.
5. Never store `StepExecution`/`ExecutionContext` in a **mutable singleton field** and read it from other workers.

### 6.2. Registering the Listener

~~~java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemReader;
import org.springframework.batch.item.ItemWriter;
import org.springframework.context.annotation.Bean;
import org.springframework.transaction.PlatformTransactionManager;

@Bean
Step ordersWorkerStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        ItemReader<OrderRow> reader,
        ItemWriter<OrderRow> writer,
        PartitionLoggingListener loggingListener) {

    return new StepBuilder("ordersWorkerStep", jobRepository)
            .<OrderRow, OrderRow>chunk(200, transactionManager)
            .reader(reader)
            .writer(writer)
            .listener(loggingListener)
            .build();
}
~~~

`OrderRow`, reader, and writer must be defined by the application; the listener needs to be declared as a bean or supplied via configuration. In partitioning, this builder describes the **worker step** orchestrated by `PartitionHandler`, not the manager step. The code targets Spring Batch 5.x and is not a standalone runnable application.

## 7. Emitting partitionName in Logback

If using Spring Boot with Logback, configure the encoder pattern to read MDC:

~~~xml
<!-- Example logback-spring.xml file, not a file created in this lesson. -->
<configuration>
    <include resource="org/springframework/boot/logging/logback/defaults.xml"/>
    <appender name="CONSOLE" class="ch.qos.logback.core.ConsoleAppender">
        <encoder>
            <pattern>%d{yyyy-MM-dd'T'HH:mm:ss.SSSXXX} %-5level
                [%thread] job=%X{jobName:-none}
                jobExecutionId=%X{jobExecutionId:-none}
                stepExecutionId=%X{stepExecutionId:-none}
                partitionName=%X{partitionName:-none}
                %logger{36} - %msg%n%ex{short}</pattern>
        </encoder>
    </appender>
    <root level="INFO">
        <appender-ref ref="CONSOLE"/>
    </root>
</configuration>
~~~

This illustrates how `%X{partitionName}` extracts data from MDC. Some renderers preserve whitespace/newlines inside patterns; in production, configure a **single-line** pattern or prefer JSON with dedicated fields. Exact behavior may vary by Spring Boot/Logback version and application config; verify the active encoder in practice.

### Why Is Structured JSON Usually Easier to Query?

~~~json
{
  "timestamp": "2026-11-26T10:00:02Z",
  "level": "WARN",
  "service": "orders-batch-worker",
  "event": "item_skipped",
  "jobExecutionId": 502,
  "stepExecutionId": 719,
  "stepName": "ordersWorker:partition-0007",
  "partitionName": "partition-0007",
  "sourceVersion": "orders-2026-11-26",
  "phase": "PROCESS",
  "errorCode": "INVALID_ORDER"
}
~~~

This is the **target schema**, not JSON that Logback emits automatically simply from adding `MDC.put`. Choose an encoder/structured logging capability compatible with your Spring Boot/Logback version and verify that MDC keys are emitted as fields as expected.

In a log search backend, filter by field:

~~~text
jobExecutionId = 502
AND partitionName = "partition-0007"
AND level IN ("WARN", "ERROR")
~~~

This is a **pseudo-query**, not universal syntax for OpenSearch, Elasticsearch, Loki, Splunk, or Datadog. Each backend has its own query language.

## 8. Multi-threaded Step: MDC Does Not Travel Automatically to Chunk Threads

This is the easiest mistake to make. `beforeStep` usually runs on the step coordinator thread. If you add a `TaskExecutor` to run chunks in parallel, each chunk may execute on a **different thread pool thread**:

~~~mermaid
flowchart TB
    S["Step thread<br/>beforeStep: MDC partition-0007"] --> E["TaskExecutor"]
    E --> A["chunk thread A<br/>MDC may be empty"]
    E --> B["chunk thread B<br/>MDC may be empty"]
    E --> C["chunk thread C<br/>MDC may retain stale context<br/>if cleanup is wrong"]
~~~

Therefore, seeing the right MDC on `partition_started` **does not prove** that logs from `ItemProcessor`, `ItemWriter`, or listeners running on chunk threads have the right `partitionName`.

### 8.1. Propagating MDC with TaskDecorator

With Spring Framework's `ThreadPoolTaskExecutor`, you can use a `TaskDecorator` to **copy MDC at task submission time**, and **restore the previous context in `finally`**:

~~~java
import java.util.Map;

import org.slf4j.MDC;
import org.springframework.context.annotation.Bean;
import org.springframework.core.task.TaskDecorator;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Bean
ThreadPoolTaskExecutor batchChunkExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(8);
    executor.setQueueCapacity(64);
    executor.setThreadNamePrefix("batch-chunk-");

    TaskDecorator decorator = task -> {
        Map<String, String> captured = MDC.getCopyOfContextMap();
        return () -> {
            Map<String, String> previous = MDC.getCopyOfContextMap();
            try {
                if (captured == null) {
                    MDC.clear();
                } else {
                    MDC.setContextMap(captured);
                }
                task.run();
            } finally {
                if (previous == null) {
                    MDC.clear();
                } else {
                    MDC.setContextMap(previous);
                }
            }
        };
    };

    executor.setTaskDecorator(decorator);
    executor.initialize();
    return executor;
}
~~~

**Properties of this example:**

- Context is copied **at submission time**, not when the `ThreadPoolTaskExecutor` bean is created.
- `previous` is restored even if the task throws an exception.
- Concurrent worker tasks get their own copy of MDC rather than sharing a mutable `Map`.
- The `batch-chunk-...` thread name aids debugging and **is not** the partition name.
- This example does not configure rejection policy/shutdown/retry; size and configure graceful shutdown to fit your real workload.

This applies only to tasks actually executed through the **decorated executor**. If code uses the default `CompletableFuture` pool, another executor, a scheduler, Reactor, or a library that spawns its own threads, MDC requires corresponding propagation; it will not automatically carry over into those execution paths.

### 8.2. Attaching the Executor to a Multi-threaded Worker Step

~~~java
@Bean
Step multiThreadedOrdersWorkerStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        ItemReader<OrderRow> reader,
        ItemWriter<OrderRow> writer,
        PartitionLoggingListener loggingListener,
        ThreadPoolTaskExecutor batchChunkExecutor) {

    return new StepBuilder("multiThreadedOrdersWorkerStep", jobRepository)
            .<OrderRow, OrderRow>chunk(100, transactionManager)
            .reader(reader)
            .writer(writer)
            .listener(loggingListener)
            .taskExecutor(batchChunkExecutor)
            .build();
}
~~~

**Spring Batch 5.x note:** Builder APIs and multi-threaded step options depend on the exact version in use; verify method signatures against your project version. Moreover, when running multi-threaded chunks within the **same `StepExecution`**, stateful readers/writers must be evaluated for thread safety and checkpointing; adding a `TaskDecorator` **only solves MDC**, and does not make `JdbcCursorItemReader` or `FlatFileItemReader` inherently thread-safe.

### 8.3. Distinguishing the Local Partitioning Executor

If the manager uses `TaskExecutorPartitionHandler`, its executor dispatches **worker step tasks**. MDC on the manager thread copied at submission time usually **does not yet contain** a specific `partitionName`. When the worker's `beforeStep` runs, the listener reads `partitionName` from `StepExecution.getExecutionContext()` and writes MDC onto the worker thread.

If **inside the worker step** you also use another executor for chunks, you must propagate from the worker step thread to those chunk threads as well. A decorator on the manager's executor **does not automatically cover** the internal chunk executor.

## 9. Remote Partitioning: MDC Does Not Cross JVMs

In remote partitioning, the manager splits work and sends worker `StepExecution`/requests to other processes over middleware. The manager's MDC lives inside the manager thread/process; it **does not travel with requests over the network** simply because you called `MDC.put(...)`.

~~~mermaid
flowchart LR
    M["Manager JVM<br/>MDC manager fields"] --> B["Message broker"]
    B --> W["Remote worker JVM"]
    W --> X["Receive StepExecution/context<br/>bind MDC on worker"]
    X --> L["Structured logs<br/>partitionName + execution IDs"]
    W --> R["Worker reply + correlation"]
    R --> M
~~~

### Reliable Context Sources on a Remote Worker

- `StepExecution.getStepName()`: step execution name supplied by the framework.
- `StepExecution.getExecutionContext()`: partition/range/file metadata supplied by the application/partitioner.
- `StepExecution.getJobExecution()`: execution identifiers when the worker has the relevant metadata.
- Message headers: `correlationId`, trace context, or request identity **if passed through by the integration adapter**.
- Worker runtime: hostname/pod/container ID from the deployment environment.

**Do not** call `MDC.get("partitionName")` on a worker and assume the manager sent it across the broker. The worker must **reconstruct context** from the actual `StepExecution`/envelope it receives, and clean up when done.

### What Should the Manager Log? What Should the Worker Log?

| Component | Events to log | Key identities |
| --- | --- | --- |
| **Manager** | Partition plan, request dispatched, timeout, reply received, restart decision | JobExecution, logical partition, request/correlation ID |
| **Worker** | Partition started, chunk progress, skip, rollback, partition finished | StepExecution, partitionName, source snapshot, workerId |
| **Broker adapter** | Publish failure, redelivery, reply correlation, DLQ | Message ID, correlation ID, attempt/headers |
| **JobRepository/monitoring** | Execution state and counters | JobInstance/JobExecution/StepExecution IDs |

A **timeout on the manager** does not prove the worker failed; the worker may have committed while the reply was lost. Logs should record `reply_timeout` or `status_unknown`, rather than asserting `partition_failed` without evidence.

## 10. Distinguishing Partition Key, Request ID, and Attempt on Retry/Restart

Suppose partition `partition-0007` fails and is then restarted:

~~~text
JobInstanceId     = 100         (unchanged)
JobExecutionId    = 502         (first run)
StepExecutionId   = 719
partitionName     = partition-0007

JobExecutionId    = 503         (restart of same JobInstance)
StepExecutionId   = 743
partitionName     = partition-0007 (unchanged)
~~~

If you query logs by `StepExecutionId=719`, you only see the **old attempt**. Querying by `JobInstanceId=100 AND partitionName=partition-0007` stitches together the **logical partition's** history across restarts. However, you still need `sourceVersion` if multiple snapshots/jobs reuse the same partition names.

### Using Logs to Answer Three Distinct Questions

| Question | Fields to use |
| --- | --- |
| “Which run failed?” | `jobExecutionId` and `stepExecutionId` |
| “Which logical partition was affected across restarts?” | `jobInstanceId` + `partitionName` + `sourceVersion` |
| “Which specific message/reply never arrived?” | `correlationId` + broker `messageId`/request ID |

**Do not** generate a new `correlationId` on every retry if the business flow needs to tie multiple attempts to the **same logical request**; you can use a separate `attemptId` to distinguish deliveries. Each ID has a distinct role and should be defined in the message contract.

## 11. Logging During Read/Process/Write Without Flooding the System

In jobs processing millions of records, logging every item at `INFO` wastes CPU and I/O and overwhelms the logging backend.

### Recommendations by Log Level

| Level | Events | Examples |
| --- | --- | --- |
| `INFO` | Partition start/finish, periodic progress, counter summaries | `partition_started`, `partition_finished` |
| `WARN` | Intentionally skipped faulty items, abnormal retries, quality degradation | `item_skipped` with reasonCode |
| `ERROR` | Worker failure, retries exhausted, audit write failure, unknown status | `partition_failed`, `external_result_unknown` |
| `DEBUG` | Detailed diagnostics on small samples | Processing steps/chunk trace, query timing |
| `TRACE` | Temporary debugging under operational policy | Never enable broadly for high data volumes |

**Important distinction:** An item skipped under policy may be a `WARN` event without making the worker `FAILED`. Conversely, an API timeout might just be a **failed attempt** being retried; do not emit thousands of repeated `ERROR` incidents while retry policy is still handling it.

### Logging Messages with Controlled Fields

~~~java
private static final Logger log =
        LoggerFactory.getLogger(OrderProcessor.class);

@Override
public OutputOrder process(InputOrder item) {
    if (item.amountMinor() <= 0) {
        log.warn("event=invalid_item sourceKey={} reasonCode={}",
                item.sourceKey(), "INVALID_AMOUNT");
        throw new InvalidOrderRecordException("Invalid amount");
    }
    return normalize(item);
}
~~~

`InputOrder`, `OutputOrder`, `normalize`, `InvalidOrderRecordException`, and imports are illustrative components; this snippet is not a complete class. In production, if an item is eventually **retried/skipped**, a `WARN` logged directly inside the processor can appear **multiple times for the same item**. Therefore, **logs detecting a validation attempt** and **logs for an item actually skipped** must use distinct event names.

### When to Log item_skipped?

`SkipListener` provides `onSkipInRead`, `onSkipInProcess`, and `onSkipInWrite` callbacks. They reflect the fault-tolerant step's skip decision (following the framework lifecycle), unlike every raw exception occurrence.

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import org.springframework.batch.core.SkipListener;
import org.springframework.batch.item.file.FlatFileParseException;

public final class OrderSkipLogListener
        implements SkipListener<InputOrder, OutputOrder> {

    private static final Logger log =
            LoggerFactory.getLogger(OrderSkipLogListener.class);

    @Override
    public void onSkipInRead(Throwable error) {
        if (error instanceof FlatFileParseException parsed) {
            log.warn(
                "event=item_skipped phase=READ lineNumber={} errorCode={}",
                parsed.getLineNumber(), "CSV_PARSE_ERROR");
        } else {
            log.warn("event=item_skipped phase=READ errorCode={} "
                    + "sourcePositionKnown=false",
                    "UNIDENTIFIED_READ_ERROR");
        }
    }

    @Override
    public void onSkipInProcess(InputOrder item, Throwable error) {
        log.warn("event=item_skipped phase=PROCESS "
                + "sourceKey={} errorCode={}",
                item.sourceKey(), "INVALID_ORDER");
    }

    @Override
    public void onSkipInWrite(OutputOrder item, Throwable error) {
        log.warn("event=item_skipped phase=WRITE "
                + "sourceKey={} exceptionType={}",
                item.sourceKey(), error.getClass().getSimpleName());
    }
}
~~~

**Do not treat these logs as a durable quarantine.** On a read skip, the framework passes no item, so `sourceKey` may be unknown; to repair/replay, store the file + logical record position in an appropriate **durable audit/quarantine**. The code above **must not be used to silently swallow infrastructure failures**: only exception types permitted by the skip policy trigger these callbacks once the framework confirms the skip.

### Count Accurately Instead of Logging Every Record

- `StepExecution` counters report read/write/skip/rollback for the **execution**.
- Metric aggregation reports error rates, latency, and throughput by job/partition group.
- Durable quarantine records **which source item** actually needs fixing.
- Logs tie operational events and root causes together over time.

These sources complement one another; **the number of `WARN` log lines does not equal the number of unique failed items**, especially after rollbacks/restarts.

## 12. Logging Chunk Progress at the Real Commit Boundary

`ItemWriter.write(...)` is called during chunk processing and may be called again after a rollback. Thus:

~~~java
// Do not assert committed just because the writer just ran:
log.info("event=chunk_committed");
~~~

Logs inside a writer should use accurate event names such as `write_attempted` or `writer_completed`, because the transaction may **roll back afterward**.

### ChunkListener.afterChunk

In a standard chunk-oriented step, `afterChunk` runs after the **chunk transaction completes successfully**. This is the appropriate place to log a `chunk_committed` event, with caveats depending on the transaction manager:

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import org.springframework.batch.core.ChunkListener;
import org.springframework.batch.core.scope.context.ChunkContext;

public final class ChunkProgressLogListener
        implements ChunkListener {

    private static final Logger log =
            LoggerFactory.getLogger(ChunkProgressLogListener.class);

    @Override
    public void afterChunk(ChunkContext context) {
        var step = context.getStepContext().getStepExecution();
        log.info("event=chunk_committed "
                + "commitCount={} readCount={} writeCount={} "
                + "skipCount={}",
                step.getCommitCount(),
                step.getReadCount(),
                step.getWriteCount(),
                step.getSkipCount());
    }

    @Override
    public void afterChunkError(ChunkContext context) {
        var step = context.getStepContext().getStepExecution();
        log.warn("event=chunk_rollback_or_error stepExecutionId={} "
                + "rollbackCount={}",
                step.getId(), step.getRollbackCount());
    }
}
~~~

Counters on `StepExecution` are **cumulative per execution**, not the item count of just the chunk that committed. Do not use a single `afterChunk` line to assume that all HTTP/Kafka side effects committed atomically with the database.

If logging every chunk at `INFO` produces too many events, log **periodically by time**, every N chunks, or move summaries to metrics. Any sampling strategy must avoid dropping **critical error events**.

## 13. Logging System Failures Without Confusing Them with Skipped Items

A DB/network outage can hit 50 workers simultaneously. If every worker dumps a full stack trace on every retry attempt, the logging backend easily overloads, slowing recovery and obscuring the root cause.

### Separating Attempt, Exhausted, and Failure

| Event | Meaning | Suggested log level |
| --- | --- | --- |
| `retry_scheduled` | Will retry a retryable exception | `DEBUG` or aggregate metric |
| `retry_exhausted` | Retry budget exhausted for the operation | `WARN/ERROR` depending on impact |
| `partition_failed` | Worker StepExecution did not complete | `ERROR` with exception/counters |
| `reply_timeout` | Manager has not received a reply from worker | `WARN`; **do not** assume worker did not commit |
| `reconciliation_needed` | External effect is in an unconfirmed state | `ERROR` or business alert |
| `partition_finished` | Worker step ended with a specific status/ExitStatus | `INFO` or `ERROR` if FAILED |

During widespread incidents, use standardized **`reasonCode` values**, rate limiting, or sampling for repeated events while preserving **a few full stack traces** for the root cause. Never blindly sample mandatory audit records.

### Do Not Log at the Wrong Moment

A `"write succeeded"` log at the end of `ItemWriter.write` only proves the method returned, **not** that the transaction committed. `"message sent"` only proves the producer client received a result, not necessarily that the downstream consumer processed it. Event names must reflect real milestones:

~~~text
writer_returned
chunk_committed
outbox_event_persisted
broker_publish_acknowledged
downstream_operation_confirmed
~~~

## 14. Logging in Local Partitioning and Parallel Steps

### Local Partitioning

Multiple worker steps run inside **one JVM**, sharing the logging backend while running on different threads. A singleton `PartitionLoggingListener` **without a mutable `currentPartition` field** can safely bind MDC directly on each worker thread; however, any component sharing state must still be audited for thread safety.

If the listener holds a `String currentPartitionName` field and `beforeStep` writes to it, Worker B can overwrite Worker A's context. Avoid this:

~~~java
// Anti-pattern:
private String currentPartitionName; // Mutable singleton!

public void beforeStep(StepExecution step) {
    currentPartitionName = step.getStepName();
}
~~~

Read `StepExecution`/`ExecutionContext` at event time, use MDC on the current thread with cleanup, or use `@StepScope` for immutable per-worker metadata. `@StepScope` does not imply automatic thread safety for **multi-threaded chunks sharing the same StepExecution**.

### Parallel Steps

When running two flows/steps in parallel, both can share identical `partitionName` values like `partition-0001` if each step has its own partitioner. Therefore, **`partitionName` alone is not a global identifier**; logs must carry `jobInstanceId`, `stepName`, or at least manager/worker step identity.

~~~text
job=ordersImport step=ordersWorkerA:partition-0001
job=ordersImport step=ordersWorkerB:partition-0001
~~~

These two slices are distinct even though the partition key looks identical.

## 15. Observing Rollbacks, Restarts, and Item Replays

A worker may end `FAILED` after committing several chunks. On restart, `JobExecutionId` and `StepExecutionId` are newly issued; the same logical partition resumes from its checkpoint when restart configuration is valid.

### Expected Events

~~~text
event=partition_started jobInstanceId=100
  jobExecutionId=502 stepExecutionId=719
  partitionName=partition-0007

event=chunk_rollback stepExecutionId=719
  errorCode=DB_TIMEOUT

event=partition_finished jobExecutionId=502
  stepExecutionId=719 status=FAILED

event=partition_started jobInstanceId=100
  jobExecutionId=503 stepExecutionId=743
  partitionName=partition-0007

event=partition_finished jobExecutionId=503
  stepExecutionId=743 status=COMPLETED
~~~

This is a **hypothetical** lifecycle log sample; if the process is killed, `partition_finished` may never be emitted. In that case, `JobRepository`, worker heartbeats, container lifecycle events, and broker state are additional sources to cross-check.

### Use Metadata Instead of Guessing from Logs

`StepExecution` holds counters/status, and `ExecutionContext` holds checkpoints. Logs can be dropped or duplicated if a collector fails. Never treat the count of `chunk_committed` log lines as the authoritative ledger of committed business records; reconcile with `JobRepository` and the target system.

In particular, if a writer performs idempotent upserts/no-ops on replay, the framework's `writeCount` **does not necessarily equal the number of newly inserted rows** in the database. Logs help explain the execution path, not replace unique business keys.

## 16. Protecting Sensitive Data and Controlling Log Costs

Logging is a data channel with retention policies, access controls, and external export paths. As you scale up worker counts, a bug that logs entire items can multiply sensitive data exposure many times over.

### Do Not Log

- Passwords, tokens, credentials, session cookies, `Authorization` headers.
- Card numbers, sensitive account data, full names/dates of birth/addresses, raw records containing PII.
- Full client/SQL exception messages if they can leak secrets or sensitive SQL parameters.
- Large payloads of individual messages/chunks or the entire `ExecutionContext`.

### Log Instead

- A `sourceKey` **permitted for logging** by policy that contains no direct PII; if sensitive, use a managed token/hash.
- Cataloged `errorCode`, `exceptionType`, phase, and partition.
- `fileId`/`sourceVersion` or stable range ID to look up records through an access-controlled audit store.
- Grouped error statistics, accompanied by a sufficient sample for investigation instead of raw data dumps.

**MDC is metadata, yet it can still leak sensitive data.** Never put tenant names/emails/customer IDs into MDC if the log backend has broad access permissions; choose policy-approved internal codes.

### Cardinality in Logs and Metrics

Log backends generally support querying across many high-cardinality fields, though indexing/storing `stepExecutionId` or source IDs still incurs cost. For **metrics time series**, avoid using `sourceKey`, `stepExecutionId`, or unbounded individual partition IDs as labels because they can spawn millions of series.

A clean tiering approach:

| Data | Storage location |
| --- | --- |
| Log events with job/partition/execution IDs | Centralized logs with controlled retention |
| Throughput, latency, error rate | Metrics with low-cardinality labels |
| Failed operation/item needing replay | Durable audit/quarantine/ledger |
| Request relationships across services | Distributed tracing when real propagation is in place |

## 17. Connecting Logging with Metrics and Tracing

Never make a single tool the source of truth for every question:

~~~mermaid
flowchart TB
    W["Worker StepExecution"] --> L["Structured logs<br/>partitionName + errorCode"]
    W --> M["Metrics<br/>throughput, lag, rollback"]
    W --> T["Traces<br/>request/span correlation"]
    W --> J[("JobRepository<br/>status, counters, context")]
    W --> B[("Business output / audit")]
    L --> I["Incident investigation"]
    M --> I
    T --> I
    J --> I
    B --> I
~~~

### How Is Trace Context Attached?

When using Micrometer Tracing/OpenTelemetry with a compatible Spring Boot version, `traceId`/`spanId` may be added automatically or via logging configuration. However, for a trace to flow across **manager → broker → remote worker → downstream API**, you need instrumentation and **context propagation via message headers** that is actually supported and configured.

**Do not** assume the manager and remote workers share the same trace ID just by adding tracing dependencies. In some setups, each attempt/worker gets its own span/trace and links back to the parent request via links/correlation IDs. Always design log correlation around **job/partition identities** even when continuous distributed traces are unavailable.

### Key Metrics

| Metric / signal | Purpose |
| --- | --- |
| Active/completed/failed workers | Track distribution and progress |
| Read/write items per second | Throughput per job/step |
| Chunk commit/rollback rate | Detect transaction errors or retry storms |
| `readSkipCount` / `processSkipCount` / `writeSkipCount` | Classify data errors |
| Retry attempts and exhausted count | Measure transient issues outside transactions |
| Broker request/reply latency, redelivery, DLQ depth | Pinpoint remote bottlenecks |
| CPU, heap, connection pool, queue depth | Measure real resource bottlenecks |
| Reconciliation mismatch and quarantine backlog | Data quality and remediation progress |

Do not blindly sum manager counters and worker counters to report unique processed records. Use `JobRepository` with accurate partitioning semantics and business outputs for final totals.

## 18. Testing MDC and Log Context

A good logging test does more than check that “something was logged.” It proves the **right partition**, the **right attempt**, and **no context leakage**.

### 18.1. Unit Testing the Listener with StepExecution

Spring Batch Test provides `MetaDataInstanceFactory` to create test metadata:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.slf4j.MDC;
import org.springframework.batch.core.StepExecution;
import org.springframework.batch.test.MetaDataInstanceFactory;

class PartitionLoggingListenerTest {

    @Test
    void bindsVaDonMdcTheoPartition() {
        StepExecution step =
                MetaDataInstanceFactory.createStepExecution();
        step.getExecutionContext().putString(
                "partitionName", "partition-0007");
        step.getExecutionContext().putString(
                "sourceVersion", "snapshot-v1");

        PartitionLoggingListener listener =
                new PartitionLoggingListener();

        try {
            listener.beforeStep(step);
            assertEquals(
                "partition-0007", MDC.get("partitionName"));
            assertEquals(
                String.valueOf(step.getId()),
                MDC.get("stepExecutionId"));
            assertEquals(
                "snapshot-v1", MDC.get("sourceVersion"));
        } finally {
            listener.afterStep(step);
        }

        assertNull(MDC.get("partitionName"));
        assertNull(MDC.get("stepExecutionId"));
    }
}
~~~

This example uses JUnit 5, `spring-batch-test`, and a compatible SLF4J MDC backend. This test verifies the **current thread**; it does not yet verify propagation to executor threads or that the log encoder actually emits the fields.

### 18.2. Testing TaskDecorator Against Context Leaks

Minimum test scenario:

1. Thread A sets `partitionName=partition-0001` and submits a task through the **decorated executor**.
2. Thread B sets `partitionName=partition-0002` and submits a task to the same executor.
3. Each task reads `MDC.get("partitionName")` and returns the result.
4. Assert task A sees `0001` and task B sees `0002`.
5. Submit a subsequent task **with no MDC**, and assert the context does not carry the old partition name.
6. Throw an exception inside a task, submit another task afterward, and assert `finally` performed cleanup.

Run this test with a **real thread pool** and a small pool size to force thread reuse. Avoid spawning a fresh `new Thread()` per task: it fails to test leaks across a thread pool.

### 18.3. Testing the Log Encoder and Schema

Verify that a `partition_started` log contains:

~~~text
jobName
jobInstanceId
jobExecutionId
stepExecutionId
stepName
partitionName
sourceVersion (if provided)
event
timestamp / level
~~~

If using JSON logging, parse the record and assert fields rather than matching full raw strings tied to timestamps/threads. If using a Logback test appender, assert against the **MDC snapshot attached to the logging event**, not by reading MDC from the test thread after the event has completed.

### 18.4. Testing Remote Manager/Worker

| Scenario | What must be proven |
| --- | --- |
| Manager sends request for partition 0007 | Worker receives the right partition context |
| Remote worker in another JVM | Worker logs contain `partitionName` even though manager MDC is not shared |
| Broker redelivery | Request links properly by correlation and business key |
| Worker crash then restart | Same `partitionName`, **new execution IDs** |
| Late reply | Logs record attempt/correlation; do not declare worker failed when state is unknown |
| Two partitions running on the same pod | No mixing of MDC/`ExecutionContext` |
| Two chunk threads sharing the same StepExecution | Each thread receives proper context without making stateful readers unsafe |
| Thread pool reuse | Does not retain `partitionName` from the prior task |
| Broker log without partition | Does not auto-fill “last partition” from a mutable singleton |
| JobRepository unavailable | Logs still allow investigating known IDs; logs are not treated as checkpoints |

### 18.5. Testing Restart with Real Data

Run a partition until several chunks commit, trigger a failure, then restart the same `JobInstance`:

- Verify two distinct `JobExecutionId` values with the **same logical `partitionName`**.
- Cross-check `StepExecution` status and checkpoints against lifecycle logs.
- Do not count `partition_started` occurrences as committed business records.
- Verify the writer uses stable idempotency keys so replays do not produce duplicate outputs.
- If a worker is hard-killed, the test must accept **no `partition_finished` log** and use metadata/heartbeats for detection.

## 19. Queries and Dashboards for Incident Triage

### Scenario A: One File Is Unusually Slow

Find `partition_started`/`partition_finished` events with the same `fileId` and compute duration; compare `readCount`/`writeCount`, throughput, DB lock waits, and input size. The partition may suffer from data skew because its file is larger than the rest, rather than an undersized thread pool.

### Scenario B: Worker Fails on DB Timeout

1. Filter by `jobExecutionId` and `partitionName` around the failure window.
2. Inspect `chunk_rollback`, `retry_exhausted`, and `partition_finished` if present.
3. Query `JobRepository` for the `FAILED` StepExecution and committed chunk count.
4. Check datasource pool metrics, DB failovers, and lock waits.
5. Restore the dependency and restart the affected work; **never skip DB errors** just to force job completion.

### Scenario C: Remote Reply Timeout

Do not assume “the worker did nothing” just because the manager logged `reply_timeout`. Search for the same `correlationId` on workers, cross-check business outputs/operation IDs and `StepExecution`. The worker may have committed while the reply was lost. Replays must guarantee idempotency.

### Scenario D: Skips Spike on a Specific Partition

Group `item_skipped` by `partitionName`/`errorCode` and compare against the corresponding input volume. If only one tenant/file has a high error rate, job-wide error totals can mask the localized issue. Data for repair/replay must still come from **quarantine**, not from sampled log lines.

## 20. Runbook: Checking Partition Logs When Production Is Slow or Failing

1. **Lock in identity:** JobInstance, JobExecution, manager step, worker step, partitionName, source snapshot/file/range.
2. **Verify scope:** How many workers are active, `COMPLETED`, `FAILED`, or `STOPPED`? Are any stale workers still running?
3. **Verify context:** Do logs carry accurate `partitionName` and `workerId`, or are they blank/mixed? Is MDC propagating properly across executors/brokers?
4. **Match metadata:** Pull status, counters, and `ExecutionContext` from `JobRepository`; do not infer state from isolated log lines.
5. **Pinpoint bottlenecks:** CPU, DB pool, lock waits, broker latency, chunk rollbacks, file skew, and executor queues.
6. **Classify errors:** Separate data validation errors (potentially skippable) from DB/network timeouts (retry/fail/reconcile).
7. **Check side effects:** Did chunks commit without the manager receiving replies? Do business operations have unique keys?
8. **Reduce log noise:** Use summary events/metrics, verify sampling, and prevent excessive repeated stack traces.
9. **Controlled recovery:** Restart the exact `JobInstance`/partition while keeping partition mapping and snapshot unchanged; never edit JobRepository metadata arbitrarily.
10. **Reconcile before publishing:** Input keys, unique output IDs, skip/filter/quarantine counts, pending/unknown items, and target system state.
11. **Add tests:** Reproduce the context leak, executor reuse bug, reply loss, or crash window encountered.

### Implementation Checklist

| Item | Passing criteria |
| --- | --- |
| Logical partition key | Issued by `Partitioner`, stable across restarts |
| Step metadata | Logs distinguish JobInstance, JobExecution, StepExecution |
| MDC lifecycle | Bound on worker thread, cleaned up after step/task |
| Executor propagation | `TaskDecorator` or equivalent applied on the right executor |
| Remote propagation | Worker reconstructs identity from StepExecution/message rather than manager MDC |
| Structured logs | `partitionName`, `event`, `status`, `errorCode` are queryable |
| Log semantics | Writer return is not treated as commit; manager timeout is not treated as worker failed |
| Volume and PII | No sensitive payloads logged; sensible sampling/retention |
| Reconciliation | `JobRepository` and business ledger serve as verification sources |
| Tests | Concurrency, thread reuse, remote redelivery, and restarts covered |

## 21. Case Study Exercise

A job processes **8 million records**, with the manager creating 16 partitions via `TaskExecutorPartitionHandler`. The worker step also runs **multi-threaded chunks** on a separate `ThreadPoolTaskExecutor`. The team adds a singleton listener:

~~~java
private String currentPartition;

public void beforeStep(StepExecution step) {
    currentPartition = step.getStepName();
    MDC.put("partitionName", currentPartition);
}
~~~

After a few hours, the dashboard exhibits these symptoms:

- `partition_started` logs have the right name, but logs inside the processor **have no** `partitionName`.
- Some processor logs carry the `partitionName` of a **previous worker** on the same thread pool.
- The manager logs a timeout for `partition-0005`, while the worker later logs `COMPLETED`.
- After a restart, `StepExecutionId` changes so querying logs by the old ID misses the new attempts.
- The system enabled `DEBUG` for every item, causing log volume to surge and throughput to drop.

**Questions:**

1. Why can the mutable singleton field `currentPartition` cause cross-talk?
2. Why does the processor on chunk threads still miss `partitionName` even though `beforeStep` called `MDC.put`?
3. Which executor needs a `TaskDecorator` attached in this architecture?
4. What must be restored in the decorator's `finally` block?
5. Why can't you conclude a worker failed solely from a manager reply timeout?
6. Which IDs should be used to link a logical partition's history across restarts?
7. How can you cut log volume while preserving error evidence and reconciliation capability?

**Answer guidance:** Never hold partition state in a mutable singleton field. Bind from `StepExecution/ExecutionContext` to MDC per worker and clean up on completion; attach a `TaskDecorator` on the **chunk executor** to copy/restore MDC for the thread pool, in addition to any manager decorator if needed. Remote workers must reconstruct context from metadata/messages. Timeouts can happen after worker commit, so verify `JobRepository`, correlation, and business outputs. Use `jobInstanceId + logical partitionName (+ sourceVersion)` to stitch attempts together, and `stepExecutionId` for one specific execution. Log per-partition/chunk summaries, emit throughput/error-rate metrics, and use durable quarantine instead of dumping every item.

## References

- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): multi-threaded steps, parallel steps, and partitioning.
- [Spring Batch Reference — Partitioning](https://docs.spring.io/spring-batch/reference/scalability.html#partitioning): `Partitioner`, `ExecutionContext`, `PartitionHandler`, and worker `StepExecution`.
- [Spring Batch Reference — Intercepting Step Execution](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/intercepting-execution.html): `StepExecutionListener`, `ChunkListener`, and `SkipListener`.
- [Spring Batch Reference — JobRepository and Metadata](https://docs.spring.io/spring-batch/reference/schema-appendix.html): JobExecution/StepExecution/counters.
- [Spring Batch Reference — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/restart.html): checkpoints and restarts.
- [Spring Integration Reference](https://docs.spring.io/spring-integration/reference/): messaging/correlation in remote processing.
- [SLF4J Manual — MDC](https://www.slf4j.org/manual.html): logging API and diagnostic context.
- [Logback Manual — MDC](https://logback.qos.ch/manual/mdc.html): `MDC`, `%X{}` configuration, and thread-local behavior.
- [Spring Framework API — TaskDecorator](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/core/task/TaskDecorator.html): context decoration hook for executor tasks.
- [Spring Framework Reference — Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html): `TaskExecutor` and thread pools.
- [Micrometer Tracing Reference](https://docs.micrometer.io/tracing/reference/): tracing/correlation IDs via instrumentation.

> **Key takeaway:** Logging by partition name works effectively when the **partition key is a stable logical identity**, carries sufficient JobInstance/JobExecution/StepExecution context, and is **bound/propagated/cleaned up at the right thread/process boundaries**. In parallel or distributed Spring Batch, combine structured logs, `JobRepository`, metrics/tracing, and business reconciliation to observe both progress and correctness — never rely on MDC, thread names, or log line counts as the sole source of truth.
