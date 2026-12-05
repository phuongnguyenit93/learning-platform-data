# Logging by StepExecution ID in Spring Batch

> **Chapter:** Observability  
> **Goal:** Attach step execution identifiers to logs to investigate slowdowns, failures, and restarts in Spring Batch; maintain accurate context when running multi-threaded steps, parallel flows, partitioning, or distributed workers.

## 1. Why Do We Need to Log by StepExecution ID?

A batch application processing millions of records every night often runs multiple jobs and steps concurrently. The same `stepName` can appear in very different situations:

- A job runs on multiple days or with different sets of `JobParameters`.
- A job fails and is **restarted**, generating a new execution attempt.
- `split` runs multiple flows concurrently, interleaving their logs.
- A step processes across multiple threads or is divided into dozens of partitions.
- Multiple application/worker instances log to a centralized logging system.

Searching logs solely by `importCustomersStep` is not enough to distinguish these runs. Spring Batch assigns an identifier to each `StepExecution`, typically accessed via `stepExecution.getId()`. This is the linking key between **operational logs** and the **execution metadata** persisted by `JobRepository`.

Consider two log lines, before and after adding context:

```text
2026-11-26 01:15:02 WARN  [batch-worker-3] c.e.CustomerWriter - retrying database write

2026-11-26 01:15:02 WARN  [batch-worker-3] jobExecutionId=412 stepExecutionId=917
  stepName=importCustomersStep c.e.CustomerWriter - retrying database write
```

The IDs and timestamps above are illustrative data only. With `stepExecutionId=917`, an operator can find all logs belonging to that step run and cross-check them directly with the `BATCH_STEP_EXECUTION` record.

### Three Concepts to Distinguish

| Attribute | Represents | On restart or parallel execution |
| --- | --- | --- |
| `JobInstance` / `jobInstanceId` | A logical job entity, identified by job name and identifying parameters | Restarting the exact JobInstance keeps this logical identity |
| `JobExecution` / `jobExecutionId` | One **attempt to run** a JobInstance | Restarting creates a new `JobExecution` |
| `StepExecution` / `stepExecutionId` | One specific step execution within a `JobExecution` | A re-executed step gets a new `StepExecution`; partitions get separate StepExecutions |

**Do not use `stepName` as the unique key for logs.** `stepExecutionId` is the identifier for a record within the scope of the active `JobRepository`; if multiple systems use independent repositories, also combine it with `service`, `environment`, or a repository/cluster identifier.

## 2. The Big Picture: From Logs to Metadata

```mermaid
flowchart LR
    J["JobExecution<br/>id = 412"] --> S1["StepExecution<br/>id = 917"]
    J --> S2["StepExecution<br/>id = 918"]
    S1 --> L1["Application logs<br/>stepExecutionId=917"]
    S2 --> L2["Application logs<br/>stepExecutionId=918"]
    S1 --> DB["JobRepository<br/>BATCH_STEP_EXECUTION"]
    S2 --> DB
    L1 --> SEARCH["Log search / Dashboard"]
    L2 --> SEARCH
    DB --> INVESTIGATE["Investigate failures, retries, skips,<br/>duration, and restarts"]
    SEARCH --> INVESTIGATE
```

Practical tracing flow:

1. A dashboard or alert detects a failed or slow step.
2. Obtain `jobExecutionId`, `stepExecutionId`, and `stepName` from logs or metadata tables.
3. Filter logs by the **exact** `stepExecutionId`; inspect preceding errors, involved threads/workers, and the final message.
4. Cross-check `BatchStatus`, `ExitStatus`, start/end timestamps, `readCount`, `writeCount`, `skipCount`, and `rollbackCount`.
5. Decide whether to retry, restart, replay failed records, or fix an infrastructure issue based on evidence.

Logs tell you **what happened**; metadata tells you **how Spring Batch recorded the outcome**; metrics and tracing help pinpoint **the breadth and location of the bottleneck**.

## 3. Using SLF4J MDC to Put IDs on Every Log on the Same Thread

SLF4J provides `MDC` (Mapped Diagnostic Context) to hold context fields per thread. A logging backend such as Logback can print those fields via `%X{...}` in patterns or emit them as JSON attributes.

Stable key design:

| Key | Data source | Purpose |
| --- | --- | --- |
| `jobExecutionId` | `StepExecution.getJobExecutionId()` | Group steps belonging to the same job run |
| `stepExecutionId` | `StepExecution.getId()` | Pinpoint a single step run |
| `stepName` | `StepExecution.getStepName()` | Quickly identify the business branch |
| `jobName` (optional) | `JobInstance` metadata | Group by job type |
| `partitionKey` (optional) | Partition key if present and normalized | Compare workload across partitions |
| `traceId`/`spanId` (if tracing enabled) | Tracing system | Link logs with distributed traces |

### Spring Boot + Logback Pattern Example

```yaml
# application.yml - log formatting configuration only
logging:
  pattern:
    console: >-
      %d{yyyy-MM-dd'T'HH:mm:ss.SSSXXX} %-5level [%thread]
      jobExecutionId=%X{jobExecutionId:-}
      stepExecutionId=%X{stepExecutionId:-}
      stepName=%X{stepName:-}
      %logger{36} - %msg%n
```

For steps without MDC, the `-` placeholder keeps logs readable. The pattern only controls **how logs are printed**; it **does not automatically populate** `StepExecution` into MDC. You must set MDC where execution context is available, and always clean it up to avoid polluting subsequent task logs.

In environments with a log aggregator, prefer **structured JSON logging**, storing `stepExecutionId` as a dedicated field for exact searches. You can store ID values as strings in logs to avoid type mismatches across emitters and backends.

## 4. Helper to Safely Set and Restore MDC

The Java examples below target **Spring Batch 5.2.x**, Spring Boot with SLF4J/Logback. Create a stateless helper to reuse in listeners. `withStep` preserves and restores the entire MDC around a callback; `putStep` is used for chunk processing scopes spanning multiple calls.

```java
package com.example.batch.observability;

import java.util.Map;
import org.slf4j.MDC;
import org.springframework.batch.core.StepExecution;

public final class BatchLogContext {

    private static final String JOB_EXECUTION_ID = "jobExecutionId";
    private static final String STEP_EXECUTION_ID = "stepExecutionId";
    private static final String STEP_NAME = "stepName";

    private BatchLogContext() {}

    public static void putStep(StepExecution step) {
        putOrRemove(JOB_EXECUTION_ID, step.getJobExecutionId());
        putOrRemove(STEP_EXECUTION_ID, step.getId());
        putOrRemove(STEP_NAME, step.getStepName());
    }

    private static void putOrRemove(String key, Object value) {
        if (value == null) {
            MDC.remove(key);
        } else {
            MDC.put(key, value.toString());
        }
    }

    public static void clearStepFields() {
        MDC.remove(JOB_EXECUTION_ID);
        MDC.remove(STEP_EXECUTION_ID);
        MDC.remove(STEP_NAME);
    }

    public static void withStep(StepExecution step, Runnable action) {
        Map<String, String> previous = MDC.getCopyOfContextMap();
        try {
            putStep(step);
            action.run();
        } finally {
            if (previous == null) {
                MDC.clear();
            } else {
                MDC.setContextMap(previous);
            }
        }
    }
}
```

`MDC` is **context for the currently running thread**, not an application-wide shared variable. Fields do not automatically follow work when Spring Batch switches to a `TaskExecutor` thread, nor do they appear on another machine or process.

## 5. Logging Step Lifecycle with `StepExecutionListener`

A step listener is the easiest place to obtain `StepExecution`. Use it to log **start**, **finish**, key counters, and status. The listener must not store `StepExecution` in a singleton field.

```java
package com.example.batch.observability;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.batch.core.ExitStatus;
import org.springframework.batch.core.StepExecution;
import org.springframework.batch.core.StepExecutionListener;
import org.springframework.stereotype.Component;

@Component
public class StepLifecycleLogListener implements StepExecutionListener {

    private static final Logger log =
            LoggerFactory.getLogger(StepLifecycleLogListener.class);

    @Override
    public void beforeStep(StepExecution stepExecution) {
        BatchLogContext.withStep(stepExecution, () ->
                log.info("batch_step_started status={}",
                        stepExecution.getStatus()));
    }

    @Override
    public ExitStatus afterStep(StepExecution stepExecution) {
        BatchLogContext.withStep(stepExecution, () ->
                log.info(
                        "batch_step_finished batchStatus={} exitCode={} " +
                        "readCount={} writeCount={} skipCount={} " +
                        "filterCount={} rollbackCount={}",
                        stepExecution.getStatus(),
                        stepExecution.getExitStatus().getExitCode(),
                        stepExecution.getReadCount(),
                        stepExecution.getWriteCount(),
                        stepExecution.getSkipCount(),
                        stepExecution.getFilterCount(),
                        stepExecution.getRollbackCount()));

        return null; // Keep current ExitStatus; do not alter step outcome.
    }
}
```

Because `withStep` only holds MDC during the log callback, this example **does not guarantee** that logs deep inside reader/processor/writer automatically get the IDs. To attach IDs to logs within each chunk on the **right thread**, use the listener in the next section.

Do not use `beforeStep` to assign `StepExecution` to a singleton field and read that field from worker threads. When multiple jobs/partitions run simultaneously, the field can be overwritten, attaching wrong IDs to logs.

## 6. Attaching MDC for the Entire Chunk with `ChunkListener`

In Spring Batch 5.2, `ChunkListener.beforeChunk(ChunkContext)` runs when chunk processing begins; `afterChunk` and `afterChunkError` are invoked on the success or error path, respectively. This is the right hook to wrap logs emitted by reader, processor, and writer inside a chunk.

```java
package com.example.batch.observability;

import java.util.Map;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.slf4j.MDC;
import org.springframework.batch.core.ChunkListener;
import org.springframework.batch.core.scope.context.ChunkContext;
import org.springframework.stereotype.Component;

@Component
public class ChunkMdcListener implements ChunkListener {

    private static final Logger log =
            LoggerFactory.getLogger(ChunkMdcListener.class);

    // One snapshot per thread; do not store in a shared field.
    private final ThreadLocal<Map<String, String>> previousMdc =
            new ThreadLocal<>();

    @Override
    public void beforeChunk(ChunkContext context) {
        Map<String, String> old = MDC.getCopyOfContextMap();
        previousMdc.set(old == null ? Map.of() : old);
        BatchLogContext.putStep(
                context.getStepContext().getStepExecution());
    }

    @Override
    public void afterChunk(ChunkContext context) {
        try {
            log.debug("batch_chunk_committed");
        } finally {
            restorePreviousMdc();
        }
    }

    @Override
    public void afterChunkError(ChunkContext context) {
        try {
            Object error = context.getAttribute(
                    ChunkListener.ROLLBACK_EXCEPTION_KEY);
            String type = error == null
                    ? "unknown"
                    : error.getClass().getSimpleName();
            log.warn("batch_chunk_rolled_back errorType={}", type);
        } finally {
            restorePreviousMdc();
        }
    }

    private void restorePreviousMdc() {
        Map<String, String> saved = previousMdc.get();
        previousMdc.remove();
        if (saved == null) {
            // Safeguard in case callback ends without a snapshot.
            BatchLogContext.clearStepFields();
        } else if (saved.isEmpty()) {
            MDC.clear();
        } else {
            MDC.setContextMap(saved);
        }
    }
}
```

Key details in this code:

1. `context.getStepContext().getStepExecution()` retrieves the actual step processing the chunk rather than inferring IDs from thread names.
2. `previousMdc` is a `ThreadLocal`: when chunks run across multiple worker threads, each thread holds its own snapshot. `remove()` avoids retaining state on thread pool threads after a chunk finishes.
3. `finally` restores MDC even if the log callback fails. Listeners **must not be used** to throw business errors; an exception from a listener can fail the step outside skip/retry policies.
4. `afterChunkError` can be called after a rollback; this callback should only emit lightweight logs and must not write data into the rolled-back transaction.
5. Avoid enabling `DEBUG` lines broadly on workloads with millions of chunks. Rollback events need measured logging and protection against log storms.

**Technical boundary:** This approach applies to the **Spring Batch 5.2 chunk-oriented execution path** and the thread running the callback. If a reader spawns its own async task/virtual thread, you must propagate MDC to that task as shown in section 8. If you also want IDs on logs emitted **before `beforeChunk`** (such as opening a file in `ItemStream.open`), wrap the open/close points or use a step-level context mechanism.

## 7. Registering Listeners on a Step

The following example shows how to attach both listeners to a Spring Batch 5.2 chunk-oriented step. The reader/processor/writer beans are provided by the business module.

```java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.ItemReader;
import org.springframework.batch.item.ItemWriter;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.transaction.PlatformTransactionManager;

@Bean
Step importCustomersStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        @Qualifier("customerReader") ItemReader<String> reader,
        @Qualifier("customerProcessor") ItemProcessor<String, String> processor,
        @Qualifier("customerWriter") ItemWriter<String> writer,
        StepLifecycleLogListener lifecycleLogs,
        ChunkMdcListener chunkMdc) {

    return new StepBuilder("importCustomersStep", jobRepository)
            .<String, String>chunk(100, transactionManager)
            .reader(reader)
            .processor(processor)
            .writer(writer)
            .listener(lifecycleLogs)
            .listener(chunkMdc)
            .build();
}
```

Two separate listener classes help Java resolve the right `.listener(...)` overload cleanly. If a single object implements multiple listener interfaces simultaneously, Java may hit an ambiguous overload; in that case, cast to the specific interface or register each listener individually.

In real logs, you should see `batch_step_started`, reader/processor/writer lines carrying the same `stepExecutionId` inside the chunk boundary, and then `batch_step_finished`. If IDs are missing from a log line, inspect **where and on which thread the log is emitted** before changing the logging pattern.

### What About a Tasklet Step?

For a custom tasklet, you can obtain `StepExecution` from `StepContribution` and wrap the business logic to ensure accurate MDC:

```java
import org.springframework.batch.repeat.RepeatStatus;

.tasklet((contribution, chunkContext) -> {
    var stepExecution = contribution.getStepExecution();
    BatchLogContext.withStep(stepExecution, () -> {
        log.info("start_external_export");
        exportService.exportForCurrentBusinessDate();
        log.info("finished_external_export");
    });
    return RepeatStatus.FINISHED;
}, transactionManager)
```

This is an illustrative snippet inside `StepBuilder.tasklet(...)`: `log`, `exportService`, and `transactionManager` must exist in the actual class. When the work throws an exception, `withStep` still cleans up MDC and the exception propagates to the step to determine the outcome status.

## 8. Running Multi-threaded Steps or Parallel Flows

Suppose a step runs on thread pool threads `batch-worker-1` and `batch-worker-2`. Both may log the same **`stepExecutionId`** because they are processing the same `StepExecution`, while each thread maintains its own MDC. This is the **expected** behavior:

```text
INFO [batch-worker-1] stepExecutionId=917 stepName=importCustomersStep - processed chunk 31
INFO [batch-worker-2] stepExecutionId=917 stepName=importCustomersStep - processed chunk 32
```

With **parallel flows** (`split`), each step across branches gets its own `StepExecution`. With **partitioning**, each worker/partition typically receives its own `StepExecution` (and the step name may include a partition suffix). This lets you isolate failures per partition and aggregate them at the job/manager level.

### Propagating MDC to Application-Created Async Tasks

When using `ThreadPoolTaskExecutor` to run asynchronous tasks spawned by application code, you can use a `TaskDecorator` to capture context **at submission time** and restore the worker's previous context afterward:

```java
import java.util.Map;
import org.slf4j.MDC;
import org.springframework.context.annotation.Bean;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Bean
ThreadPoolTaskExecutor batchWorkerExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(4);
    executor.setQueueCapacity(100);
    executor.setThreadNamePrefix("batch-worker-");

    executor.setTaskDecorator(task -> {
        Map<String, String> captured = MDC.getCopyOfContextMap();
        return () -> {
            Map<String, String> old = MDC.getCopyOfContextMap();
            try {
                if (captured == null) MDC.clear();
                else MDC.setContextMap(captured);
                task.run();
            } finally {
                if (old == null) MDC.clear();
                else MDC.setContextMap(old);
            }
        };
    });
    return executor;
}
```

**Important limitation:** `TaskDecorator` only copies the MDC **already present on the submitting thread**. If `stepExecutionId` is absent at submission time, the decorator cannot infer it. Therefore, always attach context where the real `StepExecution` is available (listener/wrapper). Additionally, MDC does not replace `JobParameters` propagation, transaction context, or `StepScope`.

| Scenario | Appropriate context attachment approach |
| --- | --- |
| Sequential step, start/end logs | `StepExecutionListener` directly using `StepExecution` |
| Chunks running on a thread pool | `ChunkListener` on the processing thread or wrapper around business code |
| Async tasks submitted by the application itself | `TaskDecorator` if submitting thread already holds valid MDC, combined with explicit ID setting when needed |
| Parallel flows | Listener applied per **step**, without shared mutable fields |
| Local/remote partitioning | Worker uses the current partition's `StepExecution`; include `jobExecutionId` and node identifier |
| Remote chunking/messaging | Pass `stepExecutionId`/correlation ID via message header or payload; set/restore MDC **on every message receipt** |

In distributed setups, only a local thread pool knows the current MDC. A message broker or remote worker **does not automatically copy MDC**. Design an explicit message contract and never trust correlation data from untrusted sources if it is used to make authorization decisions.

## 9. Finding StepExecution in JobRepository Tables

With the default JDBC JobRepository, the `BATCH_STEP_EXECUTION` table holds the `STEP_EXECUTION_ID` key along with status, timestamps, and counters. The query below illustrates starting from an ID found in logs:

```sql
SELECT
    se.STEP_EXECUTION_ID,
    se.STEP_NAME,
    se.JOB_EXECUTION_ID,
    je.JOB_INSTANCE_ID,
    ji.JOB_NAME,
    se.STATUS,
    se.EXIT_CODE,
    se.START_TIME,
    se.END_TIME,
    se.READ_COUNT,
    se.WRITE_COUNT,
    se.READ_SKIP_COUNT,
    se.PROCESS_SKIP_COUNT,
    se.WRITE_SKIP_COUNT,
    se.ROLLBACK_COUNT
FROM BATCH_STEP_EXECUTION se
JOIN BATCH_JOB_EXECUTION je
  ON je.JOB_EXECUTION_ID = se.JOB_EXECUTION_ID
JOIN BATCH_JOB_INSTANCE ji
  ON ji.JOB_INSTANCE_ID = je.JOB_INSTANCE_ID
WHERE se.STEP_EXECUTION_ID = ?;
```

Pass query parameters via prepared statement/`JdbcTemplate`; never concatenate IDs taken from logs directly into SQL strings. When a log store spans multiple environments or independent JobRepositories, select the **correct metadata source** before correlating.

When searching logs after a restart, you might see:

```text
JobInstance ID = 80
  JobExecution ID = 412 (FAILED)
    StepExecution ID = 917, importCustomersStep (FAILED)

JobInstance ID = 80
  JobExecution ID = 413 (COMPLETED)
    StepExecution ID = 922, importCustomersStep (COMPLETED)
```

This is a logical example, not actual data in a learner's repository. When restarting the same JobInstance, steps that already reached `COMPLETED` are usually not re-run by default; therefore, **do not assume** that every step from an earlier run will appear in a later run.

To trace the entire retry/restart chain, retrieve `JOB_INSTANCE_ID` from metadata and query all associated `JobExecution` and `StepExecution` rows. Use `stepExecutionId` to investigate **a single step run**, and `jobInstanceId` to investigate the **entire logical lifecycle** of the job.

## 10. Combining Logs, Metrics, and Tracing for the Right Purpose

The three signal types complement one another:

| Signal | Answers the question | Notes |
| --- | --- | --- |
| **Logs** tagged with `stepExecutionId` | Which run hit the error? Which thread/worker logged it? | Use IDs to slice log sets and correlate events |
| Spring Batch/Micrometer **Metrics** | Which step is consistently slow; are fail/skip/rollback rates rising? | Use stable labels: job/step name, status, environment |
| **Traces** (if enabled) | Is latency in the job, step, DB, API, or worker communication? | Use `traceId`/`spanId`, and include step ID in logs for linkage |
| **JobRepository** | How did Spring Batch commit, skip, fail, or restart? | Authoritative metadata source for state investigation |

In **Spring Batch 5.2**, default Micrometer metrics include `spring.batch.job`, `spring.batch.step`, `spring.batch.item.read`, `spring.batch.item.process`, and `spring.batch.chunk.write`. Depending on registry configuration and export format, displayed names in the monitoring backend may vary (such as timer suffixes).

**Do not put `stepExecutionId` or `jobExecutionId` into Prometheus time-series labels.** Continuously generated IDs cause **high cardinality**, inflating memory usage and storage costs. Keep IDs in logs/traces, and use low-cardinality tags for metrics such as `job.name`, `step.name`, and `status`.

Spring Batch 5.2 supports tracing via Micrometer Observation; whether traces/spans exist and get exported depends on the application's **specific observability configuration**. MDC step IDs enhance metadata traceability; they do not automatically create distributed traces.

## 11. Operations: What to Log and What Not to Log

Excessive logging can slow jobs down and drive logging costs higher than the monitoring value gained. A sensible strategy for large workloads:

- `INFO`: job/step start and end, status, total read/write/skip counts, duration, and selective checkpoint/milestone progress.
- `WARN`: prolonged retries, **grouped** data error summaries, skips exceeding normal trends, rate-limited chunk rollback logs.
- `ERROR`: step/job failure, unrecoverable errors, inability to open essential resources.
- Selective `DEBUG` or trace: individual chunks, SQL batches, or specific items in a controlled investigation environment.

Never write passwords, tokens, account numbers, PII, or raw payloads into centralized logs. For skipped records, log a normalized `recordKey`, error code, and quarantine reference rather than dumping the entire record. Searching by `stepExecutionId` remains effective even when log verbosity is kept at an appropriate level.

### Common Failure Scenarios

| Symptom | Likely cause | How to fix |
| --- | --- | --- |
| Logs show `stepExecutionId=-` | MDC not set, code runs outside callback, or on a different thread | Trace the log path; set context in the listener/wrapper on the right thread |
| Job A's logs carry Job B's ID | MDC not cleaned when reusing worker thread; mutable singleton field | Use `try/finally`, restore MDC, remove shared ID fields |
| Logs on another worker lack ID | MDC does not cross process/message boundaries | Pass explicit correlation ID in the message and set MDC on the receiver |
| Have ID but cannot find metadata | Querying the wrong DB/environment; old metadata purged | Verify service/repository and retention policy |
| One `stepExecutionId` shows multiple threads | Multi-threaded step processing multiple chunks within the same step | Expected behavior; filter additionally by `thread` when needed |
| Restart produces a new ID | Each re-run creates a new StepExecution for the executed step | Use `jobInstanceId` to link runs; filter each `stepExecutionId` for details |
| Metrics dashboard data explodes | Execution ID put into metric tags | Remove high-cardinality tags; move IDs to structured logs |

### Example Investigation Workflow

1. An alert reports `importCustomersStep` failed in the `prod` environment.
2. Filter logs by `stepExecutionId=917`, `service=spring-batch-scaling-operations`, environment, and the corresponding time window.
3. Review `batch_step_started`, DB warnings, `batch_chunk_rolled_back`, and then `batch_step_finished`.
4. Run a JobRepository query for ID 917 to inspect `STATUS`, `EXIT_CODE`, `READ_COUNT`, `WRITE_COUNT`, `SKIP_COUNT` columns, and `ROLLBACK_COUNT`.
5. Compare with step duration and connection pool metrics. If a restart created a new StepExecution, link via `JOB_INSTANCE_ID` to verify recovery progress.

## 12. Hands-On Exercises

**Exercise 1 — Attach step correlation.** Use a CSV-reading job with two steps `loadStep` and `validateStep`. Register `StepLifecycleLogListener` and enable the pattern from section 3. Run the job twice with different JobInstances. Verify that each step run has its own `stepExecutionId`.

**Exercise 2 — Attach correlation inside chunks.** Register `ChunkMdcListener`. Have the processor log a message for valid records at intervals of 10,000 items. Verify all logs from the processor carry the right ID during chunk execution, and logs from the next task on the same worker thread are not polluted with stale MDC.

**Exercise 3 — Parallel execution.** Create two flows using `split` or a multi-threaded step using a bounded pool. Observe interleaved logs, group by `stepExecutionId`, and add `thread` to inspect overlap. Do not use thread names as a substitute for StepExecution identity.

**Exercise 4 — Failure and restart.** Intentionally fail a step after several chunks; extract `stepExecutionId` from logs to cross-check `BATCH_STEP_EXECUTION`. Restart the same JobInstance, confirm the re-executed step gets a new ID, and verify execution counters match the checkpoint.

**Exercise 5 — Observability at scale.** Compare logging every item across 100,000 items versus bounded step/chunk-level logging. Measure elapsed time, log line count, I/O, and ingestion cost. Ensure metrics do not use execution IDs as tags.

### Completion Criteria

- [ ] Clearly distinguish JobInstance, JobExecution, StepExecution, and their restart relationships.
- [ ] Every key log inside a step carries the accurate `stepExecutionId` and `jobExecutionId`.
- [ ] MDC is set/restored on the proper thread without leaking across tasks on a thread pool.
- [ ] Able to query JobRepository from an ID found in logs.
- [ ] Tested split, multi-threaded step, or partitioning in a scaling scenario.
- [ ] Logs contain no sensitive data and metrics introduce no high-cardinality tags.

## 13. Official References

- [Spring Batch 5.2 — Intercepting Step Execution](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/intercepting-execution.html)
- [Spring Batch 5.2 — Monitoring and Metrics](https://docs.spring.io/spring-batch/reference/5.2/monitoring-and-metrics.html)
- [Spring Batch 5.2 — Tracing](https://docs.spring.io/spring-batch/reference/5.2/tracing.html)
- [Spring Batch 5.2 — StepExecution API](https://docs.spring.io/spring-batch/docs/5.2.5/api/org/springframework/batch/core/StepExecution.html)
- [Spring Batch 5.2 — ChunkListener API](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/ChunkListener.html)
- [Spring Framework — ThreadPoolTaskExecutor](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/scheduling/concurrent/ThreadPoolTaskExecutor.html)
- [SLF4J — MDC](https://www.slf4j.org/manual.html#mdc)

> **Version note:** The imports `org.springframework.batch.core.StepExecution`, `ChunkListener.beforeChunk(ChunkContext)`, and the chunk configuration style in this guide target **Spring Batch 5.2.x**. Spring Batch 6 changes packages/APIs for several components, especially chunk callbacks. When upgrading versions, consult the reference/Javadoc for your target version instead of copying listener signatures verbatim.

**Key takeaway:** `StepExecution ID` links **specific logs** to the **state recorded by JobRepository**. To log accurately when scaling, pull IDs from the execution context, attach them to MDC on the log-emitting thread, restore MDC after each unit of work, and use IDs as log query fields rather than metric labels.
