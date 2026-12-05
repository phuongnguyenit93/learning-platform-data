# Logging by JobExecution ID

## 1. Why Must Logs Be Tied to `JobExecution ID`?

A Spring Batch system can run dozens of jobs concurrently. The same job can also run multiple times: the first attempt fails, the next one is restarted, or it processes a new data batch. When logs only record `jobName` or a message like “Import started”, operators struggle to distinguish which log line belongs to which execution.

In the **Observability** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module, the goal is to **associate every log line with `JobExecution ID`** to observe, diagnose, and recover large-data jobs. This topic supports multi-threaded step, parallel steps, partitioning, and distributed architectures, where logs come from multiple threads or multiple processes. It also helps locate bottlenecks, detect thread-safety bugs, evaluate retry/restart behavior, and tune resources based on actual runtime conditions.

For example, consider a `dailyOrdersImport` job hitting a deadlock on the third worker:

~~~text
2026-11-26 09:00:01 INFO  jobExecutionId=2401 stepExecutionId=6801 stepName=ordersWorkerStep:part0 - Read 1000 rows
2026-11-26 09:00:01 INFO  jobExecutionId=2401 stepExecutionId=6802 stepName=ordersWorkerStep:part1 - Read 1000 rows
2026-11-26 09:00:02 ERROR jobExecutionId=2401 stepExecutionId=6803 stepName=ordersWorkerStep:part2 - Data write failed: deadlock
2026-11-26 09:01:20 INFO  jobExecutionId=2402 stepExecutionId=6812 stepName=ordersWorkerStep:part2 - Restart failed partition
~~~

The IDs above are only examples. `2401` and `2402` are **two different `JobExecution`s**; if `2402` restarts run `2401`, both belong to the same `JobInstance`. Therefore, useful logs often include `jobInstanceId` as well to link the history across multiple restarts.

## 2. Distinguishing Identifiers to Avoid Querying the Wrong Thing

| Field | Used to identify | Changes on restart? |
|---|---|---|
| `jobName` | Job definition, e.g., `dailyOrdersImport` | No, if the definition stays the same |
| `jobInstanceId` | A `JobInstance`: `jobName` and **identifying JobParameters** | **No**, if restarting the exact same instance |
| `jobExecutionId` | One attempt to run a `JobInstance` | **Yes**, each new `JobExecution` gets a new ID |
| `stepExecutionId` | A specific execution of a step or partition | **Yes**, when a new `StepExecution` is created |
| `stepName` | Step or partition, e.g., `ordersWorkerStep:part2` | Usually remains the same across restarts |
| `batchId` / `businessDate` | Business batch defined by the application | Depends on parameters; does not replace metadata IDs |
| `traceId` | A distributed trace (when a tracing system is present) | Follows its own rules; does not default to JobExecution ID |

Three different operational questions lead to three search patterns:

- “Which run failed?” → query **`jobExecutionId`**.
- “Where are the restarts of the same batch?” → query **`jobInstanceId`** and compare each `jobExecutionId`.
- “Which partition failed in that run?” → filter further by **`stepExecutionId`** and **`stepName`**.

**Do not use `JobParameters.run.id` as `JobExecution ID`.** `run.id` is merely a parameter that `RunIdIncrementer` may change to create a new instance; it does not represent the ID assigned by JobRepository.

## 3. Approach: Structured Logging with SLF4J MDC

SLF4J **MDC (Mapped Diagnostic Context)** allows attaching `key=value` pairs to the logging context on the **current thread**. When the system uses Logback, each log event can be formatted with `jobExecutionId`, `jobInstanceId`, `stepExecutionId`, and `stepName`.

~~~mermaid
flowchart LR
    A["JobRepository assigns JobExecution.id"] --> B["JobExecutionListener"]
    B --> C["MDC: jobExecutionId / jobInstanceId"]
    C --> D["Job / Step logs"]
    D --> E["Logback console or JSON logs"]
    E --> F["Log collector / query by ID"]
    A --> G["BATCH_JOB_EXECUTION"]
    G --> H["BATCH_STEP_EXECUTION"]
    F --> I["Correlate logs with metadata"]
    H --> I
~~~

MDC is useful because the logger automatically adds the IDs to every line within the scope of a thread. However, **MDC does not automatically propagate safely across thread pools, message queues, or other JVMs**. Therefore, you need separate handling for regular jobs and parallel-executing jobs.

### 3.1. Configuring Logback to Display IDs

For a Spring Boot application using Logback, you can place this in `src/main/resources/logback-spring.xml`:

~~~xml
<configuration>
    <appender name="CONSOLE" class="ch.qos.logback.core.ConsoleAppender">
        <encoder>
            <pattern>%d{yyyy-MM-dd HH:mm:ss.SSS} %-5level [%thread] jobExecutionId=%X{jobExecutionId:-na} jobInstanceId=%X{jobInstanceId:-na} stepExecutionId=%X{stepExecutionId:-na} stepName=%X{stepName:-na} %logger{36} - %msg%n</pattern>
        </encoder>
    </appender>

    <root level="INFO">
        <appender-ref ref="CONSOLE"/>
    </root>
</configuration>
~~~

`%X{jobExecutionId:-na}` retrieves the MDC value by key, using `na` when no context is set. Logs outside the Batch lifecycle (such as application startup logs) may not have `jobExecutionId`; this is normal.

In production, you should use **JSON structured logging** with dedicated ID fields so the centralized logging system can filter accurately by field rather than relying only on free-text search. You can configure a JSON encoder according to the logging library the application uses; do not depend strictly on a single console pattern.

### 3.2. Attaching `JobExecution ID` via Listeners

The Java snippet below illustrates **Spring Batch 5.x / Java 17**, with `JobRepository` and `PlatformTransactionManager` already configured. The job listener sets MDC right after JobRepository creates the execution; the step listener adds step-specific IDs.

~~~java
import java.util.Map;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.slf4j.MDC;
import org.springframework.batch.core.ExitStatus;
import org.springframework.batch.core.Job;
import org.springframework.batch.core.JobExecution;
import org.springframework.batch.core.JobExecutionListener;
import org.springframework.batch.core.Step;
import org.springframework.batch.core.StepExecution;
import org.springframework.batch.core.StepExecutionListener;
import org.springframework.batch.core.job.builder.JobBuilder;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.repeat.RepeatStatus;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
public class BatchLogCorrelationConfiguration {

    @Bean
    public Job demoImportJob(
            JobRepository jobRepository,
            @Qualifier("demoImportStep") Step step,
            JobLogMdcListener jobLogMdcListener) {

        return new JobBuilder("demoImportJob", jobRepository)
                .listener(jobLogMdcListener)
                .start(step)
                .build();
    }

    @Bean
    public Step demoImportStep(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            StepLogMdcListener stepLogMdcListener) {

        return new StepBuilder("demoImportStep", jobRepository)
                .tasklet((contribution, chunkContext) -> {
                    LoggerFactory.getLogger("batch.orders")
                            .info("Processing order batch");
                    return RepeatStatus.FINISHED;
                }, transactionManager)
                .listener(stepLogMdcListener)
                .build();
    }

    @Bean
    public JobLogMdcListener jobLogMdcListener() {
        return new JobLogMdcListener();
    }

    @Bean
    public StepLogMdcListener stepLogMdcListener() {
        return new StepLogMdcListener();
    }

    static void restoreMdc(Map<String, String> previous) {
        if (previous == null) {
            MDC.clear();
        } else {
            MDC.setContextMap(previous);
        }
    }

    public static final class JobLogMdcListener
            implements JobExecutionListener {

        private static final Logger log =
                LoggerFactory.getLogger(JobLogMdcListener.class);
        private final ThreadLocal<Map<String, String>> previousContext =
                new ThreadLocal<>();

        @Override
        public void beforeJob(JobExecution execution) {
            previousContext.set(MDC.getCopyOfContextMap());
            MDC.put("jobExecutionId", String.valueOf(execution.getId()));
            MDC.put("jobInstanceId",
                    String.valueOf(execution.getJobInstance().getId()));

            log.info("Job started: jobName={}",
                    execution.getJobInstance().getJobName());
        }

        @Override
        public void afterJob(JobExecution execution) {
            try {
                log.info("Job finished: status={} exitCode={}",
                        execution.getStatus(),
                        execution.getExitStatus().getExitCode());
            } finally {
                restoreMdc(previousContext.get());
                previousContext.remove();
            }
        }
    }

    public static final class StepLogMdcListener
            implements StepExecutionListener {

        private static final Logger log =
                LoggerFactory.getLogger(StepLogMdcListener.class);
        private final ThreadLocal<Map<String, String>> previousContext =
                new ThreadLocal<>();

        @Override
        public void beforeStep(StepExecution execution) {
            previousContext.set(MDC.getCopyOfContextMap());

            JobExecution jobExecution = execution.getJobExecution();
            MDC.put("jobExecutionId",
                    String.valueOf(jobExecution.getId()));
            MDC.put("jobInstanceId",
                    String.valueOf(jobExecution.getJobInstance().getId()));
            MDC.put("stepExecutionId",
                    String.valueOf(execution.getId()));
            MDC.put("stepName", execution.getStepName());

            log.info("Step started");
        }

        @Override
        public ExitStatus afterStep(StepExecution execution) {
            try {
                log.info(
                        "Step finished: status={} readCount={} writeCount={} " +
                        "readSkipCount={} processSkipCount={} writeSkipCount={} " +
                        "rollbackCount={}",
                        execution.getStatus(),
                        execution.getReadCount(),
                        execution.getWriteCount(),
                        execution.getReadSkipCount(),
                        execution.getProcessSkipCount(),
                        execution.getWriteSkipCount(),
                        execution.getRollbackCount());
            } finally {
                restoreMdc(previousContext.get());
                previousContext.remove();
            }

            // null: preserve the step's existing ExitStatus.
            return null;
        }
    }
}
~~~

**Why design it this way?**

1. `beforeJob` gets the **real** ID from `JobExecution`, does not generate a custom UUID, and does not confuse it with `JobParameters`.
2. `beforeStep` gets IDs from `StepExecution.getJobExecution()`, so a step running on a different thread can still rebuild the logging context **when the listener is invoked on the step execution thread**.
3. `afterJob` / `afterStep` logs the status and summary counters before clearing MDC.
4. `ThreadLocal` holds a copy of the MDC that existed before the listener; `restoreMdc` restores the previous context instead of accidentally wiping out system logging keys.
5. For listeners running on Spring Batch's normal execution thread, `before...` and `after...` form a clean open/close pair. If the application switches execution to another thread in the middle, you must manage context at the thread boundary; do not blindly rely on ThreadLocal.

This is an example of a **synchronous Tasklet step**. For a chunk step, attaching the listener works the same way, while `readCount` / `writeCount` reflect the actual processed volume.

### 3.3. Attaching the Listener to an Existing Chunk Step

If the application already has a reader, processor, and writer, simply add the listener:

~~~java
return new StepBuilder("ordersStep", jobRepository)
        .<Order, Order>chunk(500, transactionManager)
        .reader(reader)
        .processor(processor)
        .writer(writer)
        .listener(stepLogMdcListener)
        .build();
~~~

`Order`, `reader`, `processor`, and `writer` are existing business components; there is no need to change the read/write mechanism to add log correlation.

## 4. MDC and Parallel Processing: Where `jobExecutionId` Is Most Easily Lost

### 4.1. Thread Pools Do Not Automatically Inherit MDC

The standard MDC in SLF4J/Logback uses **ThreadLocal**. If a job runs on `batch-thread-1` and dispatches a task to `batch-thread-2`, the new task may log:

~~~text
jobExecutionId=na stepExecutionId=na ... Wrote 500 records
~~~

The root cause is not necessarily missing metadata in JobRepository. The parent thread's logging context **is not automatically transferred to workers**. When a thread pool reuses threads, leftover MDC from a previous run can also cause job A's logs to be misattributed to job B.

With Spring's `ThreadPoolTaskExecutor`, you can use a `TaskDecorator` to capture MDC at task submission time, apply it on the receiving thread, and **restore** the previous context in `finally`:

~~~java
import java.util.Map;

import org.slf4j.MDC;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
public class BatchExecutorConfiguration {

    @Bean
    public ThreadPoolTaskExecutor batchTaskExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(16);
        executor.setThreadNamePrefix("batch-");

        executor.setTaskDecorator(task -> {
            Map<String, String> submittingMdc =
                    MDC.getCopyOfContextMap();

            return () -> {
                Map<String, String> previousMdc =
                        MDC.getCopyOfContextMap();
                try {
                    applyMdc(submittingMdc);
                    task.run();
                } finally {
                    applyMdc(previousMdc);
                }
            };
        });

        return executor;
    }

    private static void applyMdc(Map<String, String> context) {
        if (context == null) {
            MDC.clear();
        } else {
            MDC.setContextMap(context);
        }
    }
}
~~~

The executor can be passed to `.taskExecutor(batchTaskExecutor)` on a manager partition step or the appropriate parallel configuration for the step type. With Spring managing the bean, pool initialization and shutdown lifecycles are handled by the container.

**Important limitation:** `TaskDecorator` only copies **the context present at the moment the task is submitted**. If a task is submitted from a thread that does not have the IDs, the copy remains empty. When actual step execution starts, `StepExecutionListener` should re-attach `jobExecutionId` and `stepExecutionId` from the authoritative metadata; this is a more reliable source than inherited MDC.

### 4.2. Multi-threaded Step

In a multi-threaded step, `StepExecutionListener.beforeStep` usually runs on the step coordinator thread, while chunk processing happens on worker threads. A listener setting MDC on the coordinator thread **is not enough** to guarantee that every log inside `ItemReader`, `ItemProcessor`, or `ItemWriter` carries the IDs.

When using a task executor for a chunk step, you need context propagation as shown above, or a mechanism to re-attach IDs at the work boundary with guaranteed access to the right `StepExecution`. Never use a mutable `static` variable to store “currentExecutionId”: two jobs running concurrently will overwrite each other's IDs.

If the application runs multiple steps in parallel or uses `@Async`, every executor involved in logging must be evaluated for context propagation and cleanup. Do not assume that a `TaskDecorator` on one bean automatically applies to other executors.

### 4.3. Local Partitioning

With `PartitionStep`, the manager creates multiple worker `StepExecution`s. For example:

~~~text
jobExecutionId=2401 stepExecutionId=6801 stepName=ordersWorkerStep:part0
jobExecutionId=2401 stepExecutionId=6802 stepName=ordersWorkerStep:part1
jobExecutionId=2401 stepExecutionId=6803 stepName=ordersWorkerStep:part2
~~~

Each worker has its own `stepExecutionId` but shares the run's `jobExecutionId`. Attaching the listener to the **worker step** is a simple way to have logs right where processing occurs. If you only attach the listener to the manager step, worker logs will lack partition-specific context.

To diagnose data skew, you can also log the bounds assigned to the partition such as `minId/maxId` or `dateRange` at the start of the step. Avoid dumping the entire `ExecutionContext` into logs because it may contain sensitive information or lengthy data.

### 4.4. Remote Partitioning and Remote Chunking

When workers run on a different JVM or host, MDC on the manager **cannot automatically travel over the network**. The right approach is to put **correlation metadata** in a defined message header/payload, or use the `StepExecution` received by the remote worker to extract `JobExecution ID` and attach MDC **on the receiving side**.

A message might carry:

~~~json
{
  "jobExecutionId": 2401,
  "stepExecutionId": 6803,
  "partitionName": "part2",
  "correlationId": "orders-2026-11-26-part2"
}
~~~

This is an **example shape of application metadata**, not a default Spring Batch wire protocol format. Do not blindly trust IDs received from external clients; workers must cross-check against valid job metadata. After processing a message, clear or restore MDC in `finally` to avoid leaking context into the next message.

In remote chunking, a worker may process chunk requests that do not directly carry the manager's full `StepExecution`; in that case, establish a clear message contract for the correlation ID and log on both the sending and receiving sides. Redelivered messages may appear multiple times, so log the message ID/attempt as well when analyzing failures.

## 5. Which Logging Points Are Enough for Investigation?

Do not log a line for every single item when processing millions of records: I/O overhead and log volume can become a bottleneck. Place logs at points reflecting **state transitions** and **completed volume**.

| Logging point | Suggested content | Log level |
|---|---|---|
| Job started | `jobExecutionId`, `jobInstanceId`, `jobName`, controlled batch ID | `INFO` |
| Step/partition started | `stepExecutionId`, `stepName`, data range, chunk/concurrency config | `INFO` |
| Periodic progress | `readCount`, `writeCount`, records/sec, remaining active partitions | `INFO` at low frequency |
| Transient retry | Exception type, attempt count, step/partition, failed operation | `WARN` |
| Failure stopping step/job | Exception stack trace, status, correlation IDs | `ERROR` |
| Step/job finished | `BatchStatus`, `ExitStatus`, read/write/skip/rollback, duration | `INFO` or `ERROR` based on outcome |
| Abnormal resource pressure | DB pool connection waits, queue backlog, long-hung worker | Metrics/alerts and `WARN` when exceeding threshold |

**Do not log full business payloads** just to establish correlation. Avoid passwords, tokens, personal information, payment data, and unfiltered `ExecutionContext` contents. You may include an approved batch code or record ID, though Batch metadata IDs are usually sufficient to locate the exact execution.

### 5.1. Counting Progress Without Spamming Logs

For chunk-oriented steps, you can use `ChunkListener` or `StepExecutionListener` to log progress on a time interval or every N large chunks; keep in mind that chunks can roll back and retry, so “processed” counts inside a callback do not necessarily equal **committed** items.

Illustrative example:

~~~text
INFO jobExecutionId=2401 stepExecutionId=6802 stepName=ordersWorkerStep:part1
     committedReadCount=150000 committedWriteCount=149980 durationSec=180
     throughputItemsPerSec=833.2
~~~

The fields `committedReadCount` and `throughputItemsPerSec` here **are application-defined log fields**, not built-in default metric names. Capture the appropriate counters at checkpoint time and clarify the elapsed time denominator before calculating throughput; if filtering/skipping occurs, `readCount` and `writeCount` do not have to be equal.

### 5.2. Distinguishing Logs, Metrics, and Traces

The three signals serve different roles:

- **Logs** answer “What did this Execution ID do, and where did it fail?” via detailed records carrying `jobExecutionId`.
- **Metrics** answer “How are error rates, duration, throughput, backlog, and resource pressure changing?” via aggregated measurements. You can integrate Micrometer/Actuator when the corresponding dependencies and configuration are in place.
- **Traces** answer “How is time distributed across steps and downstream calls?” when the application has distributed tracing and propagates context properly.

**Do not use `jobExecutionId`, `stepExecutionId`, or record IDs as Prometheus metric labels/tags.** Monotonically increasing IDs create a massive number of time series (*high cardinality*) and incur significant memory/storage costs. Put IDs in **log fields** and link them to traces/spans when tracing configuration permits; metrics should use bounded-value labels such as `jobName`, `stepName` (considering partition suffixes), status, and environment.

## 6. Looking Up JobRepository from `jobExecutionId`

JobRepository stores Spring Batch execution state. When an operator receives an alert with `jobExecutionId=2401`, they can query metadata using `JobExplorer` or read-only SQL.

Illustrative SQL example against the standard metadata tables:

~~~sql
SELECT je.JOB_EXECUTION_ID,
       je.JOB_INSTANCE_ID,
       ji.JOB_NAME,
       je.STATUS,
       je.EXIT_CODE,
       je.START_TIME,
       je.END_TIME
FROM BATCH_JOB_EXECUTION je
JOIN BATCH_JOB_INSTANCE ji
  ON ji.JOB_INSTANCE_ID = je.JOB_INSTANCE_ID
WHERE je.JOB_EXECUTION_ID = :jobExecutionId;

SELECT STEP_EXECUTION_ID,
       STEP_NAME,
       STATUS,
       READ_COUNT,
       WRITE_COUNT,
       READ_SKIP_COUNT,
       PROCESS_SKIP_COUNT,
       WRITE_SKIP_COUNT,
       ROLLBACK_COUNT,
       START_TIME,
       END_TIME
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = :jobExecutionId
ORDER BY STEP_EXECUTION_ID;
~~~

Only **read** access to the metadata tables is needed for investigation. Do not directly edit status in the database to “make the job restartable” without first confirming whether the process is still running. Table names and history retention may differ if the application customizes JobRepository/schema.

API lookup snippet:

~~~java
import org.springframework.batch.core.JobExecution;
import org.springframework.batch.core.explore.JobExplorer;

JobExecution execution = jobExplorer.getJobExecution(jobExecutionId);
if (execution == null) {
    throw new IllegalArgumentException(
            "JobExecution not found ID=" + jobExecutionId);
}

System.out.println("instanceId=" +
        execution.getJobInstance().getId());
System.out.println("status=" + execution.getStatus());
execution.getStepExecutions().forEach(step ->
        System.out.println(step.getStepName() + ": " +
                step.getStatus()));
~~~

`jobExplorer` is a configured or injected `JobExplorer` bean; `jobExecutionId` is the `long`/`Long` the operator needs to trace. With large jobs, you do not need to read every log line just to find out which job failed: use metadata to pinpoint the step/partition, then query logs by the corresponding IDs.

## 7. Finding Logs During a Real Incident

Suppose the dashboard shows `dailyOrdersImport` failed at 02:15. The alert provides `jobExecutionId=2401`.

1. **Find the execution:** query `BATCH_JOB_EXECUTION` or `JobExplorer` to confirm `STATUS=FAILED`, `JOB_INSTANCE_ID=1003`, and the exact `jobName`.
2. **Find the failing step:** query `BATCH_STEP_EXECUTION` by `JOB_EXECUTION_ID=2401`, checking whether `ordersWorkerStep:part2` has abnormal `ROLLBACK_COUNT`/`WRITE_SKIP_COUNT`.
3. **Filter logs by ID:** query `jobExecutionId=2401` and `stepExecutionId=6803`, prioritizing the timestamp when errors began, the first exception, and retry logs rather than only reading the final stack trace.
4. **Cross-check resources:** examine DB deadlocks/lock waits, pool connection waits, thread pool queues, and transaction durations around the same timestamp to identify the bottleneck.
5. **Remediate and restart:** after confirming the root cause and data consistency, restart the exact `JobInstance`. The new execution gets a new ID, e.g., `2402`, while keeping `jobInstanceId=1003`.
6. **Reconcile after restart:** query both executions by `jobInstanceId=1003` to see which partitions were re-executed and monitor read/write/skip counts until completion.

Illustrative query ideas in a structured logging system (exact syntax depends on Loki, Elasticsearch, OpenSearch, Splunk, etc.):

~~~text
jobExecutionId = "2401"
jobExecutionId = "2401" AND stepExecutionId = "6803"
jobInstanceId = "1003" AND level IN ("ERROR", "WARN")
~~~

The lines above are **illustrative filter expressions**, not a universal query syntax guaranteed to run on every backend. If the application uses a console pattern, the centralized log pipeline must have a parser to extract fields before accurate filtering is possible.

## 8. Common Pitfalls and How to Verify

| Symptom | Common cause | Check / fix |
|---|---|---|
| `jobExecutionId=na` in tasklet/chunk | MDC not set yet or task switched to another thread | Check `beforeJob/beforeStep`, executor, and `TaskDecorator` |
| Job B's logs carry Job A's ID | Thread pool reuses a thread with stale MDC | Restore/clear MDC in `finally` at every task boundary |
| Only manager logs appear, no worker IDs | Listener only attached to the manager step | Attach `StepExecutionListener` on the worker step |
| Restart still shows old run's ID | Hardcoded `jobExecutionId` or cached in a singleton | Retrieve the new ID from the current run's `JobExecution` |
| Logs from two partitions mixed together | Filtered only by `jobExecutionId` | Filter additionally by `stepExecutionId` or `stepName` |
| Remote worker lacks correlation | Header/message omits ID or receiver does not set MDC | Design ID-carrying metadata and restore MDC on the receiving side |
| Too many logs degrade throughput | `INFO` logging per item with large payloads | Log periodically by chunk/time; measure logging I/O |
| Metrics dashboard blows up | Execution IDs attached as labels/tags | Move execution IDs to logs; use low-cardinality tags for metrics |
| Logs show `COMPLETED` but data is missing | Job had skips/filters and counts were not reconciled | Check `read/write/skip` counts and business outputs |

### Testing Checklist

1. Run a synchronous job and confirm logs in `beforeJob`, tasklet/chunk, and `afterJob` share the same `jobExecutionId`.
2. Run **two `JobInstance`s concurrently**: confirm two distinct ID values and verify no log line is misattributed across the thread pool.
3. Use partitioning with 4 workers: confirm all workers share the same `jobExecutionId` while having distinct `stepExecutionId` and `stepName` values.
4. Intentionally fail one partition and then restart: confirm `jobInstanceId` stays the same, `jobExecutionId` changes, and logs accurately distinguish the two executions.
5. Test an early-failing task (exception in worker) and let the thread pool reuse that thread: confirm `finally` clears/restores context and leaks no old IDs.
6. Test centralized log search by execution ID and cross-check `BATCH_STEP_EXECUTION`; verify skipped/filtered records and final outputs.
7. Verify logs contain no sensitive data, and measure logging overhead as workers scale to 2, 4, and 8 to ensure logging does not become a new bottleneck.

## 9. Conclusion

To log by **`JobExecution ID`** in Spring Batch, obtain the ID assigned by **JobRepository**, attach it to **MDC** via `JobExecutionListener` and `StepExecutionListener`, and configure Logback/structured logging to emit those fields on every log event. When using multi-threaded steps, parallel steps, or partitioning, manage **MDC propagation and cleanup at thread boundaries**; remote workers must establish correlation metadata on the receiving side. Use `jobInstanceId` to link restarts, `stepExecutionId` to isolate workers, and cross-check logs against metadata, metrics, and business data before concluding a job processed correctly.
