# Job ExecutionContext in Spring Batch

When a Spring Batch Job has multiple Steps, a subsequent Step often needs to know the results produced by an earlier Step: a normalized file path, an import batch ID, a report output location, or a verified processing milestone. **Job ExecutionContext** is a per-Job-execution state store that Spring Batch can persist to `JobRepository`, restore upon restart, and make accessible across Steps within the same Job.

In the **SPRING_BATCH_SCALING_OPERATIONS** module, this knowledge is especially critical when scaling data volumes using multi-threaded steps, parallel steps, partitioning, and distributed processing. The same state-persistence mechanism can help a job recover after failure, yet improper concurrent updates across multiple threads can also cause data loss. This lesson progresses from scope, lifecycle, and Java usage to restart behavior, thread safety, and operations.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish between `JobParameters`, `JobExecutionContext`, and `StepExecutionContext`.
2. Explain when Job ExecutionContext data is persisted and how Spring Batch handles it upon restart.
3. Read/write keys in Job ExecutionContext, and pass data from one Step to another using `ExecutionContextPromotionListener`.
4. Use `@StepScope` to retrieve Job ExecutionContext values at the time a Step starts.
5. Identify race condition and inconsistent-state risks when using parallel steps, multi-threaded steps, and partitioning.
6. Design compact, serializable context values that are sufficient for recovery and easy to observe.

## 2. What is Job ExecutionContext?

`ExecutionContext` is a **key–value** structure provided by Spring Batch to hold state that can be persisted and restored. A `JobExecution` has its own Job ExecutionContext; each `StepExecution` also has its own Step ExecutionContext.

Let us distinguish the core concepts:

| Concept | Meaning | Example |
| --- | --- | --- |
| `JobInstance` | A logical run instance, identified by the Job name and **identifying** JobParameters | Data import job for 2026-11-26 |
| `JobExecution` | A single attempt to execute a JobInstance; a restart creates a new JobExecution | Attempt 1 fails, attempt 2 restarts |
| `JobParameters` | Input parameters for the Job, not meant to be a mutable area for exchanging results | `businessDate=2026-11-26` |
| **Job ExecutionContext** | Shared state scoped to a JobExecution, restored for an appropriate restart | `import.manifest.path`, `run.snapshotId` |
| **Step ExecutionContext** | State/checkpoint of a single StepExecution | File offset, page number, current cursor |

**Note:** Each `JobExecution` has a context tied to that specific execution attempt. When restarting the **same JobInstance**, Spring Batch uses the state persisted from the previous execution to initialize the appropriate context for the new run. It should not be thought of as a Java object that lives forever or is automatically shared across different JobInstances.

### 2.1. Scope and Lifecycle

```mermaid
flowchart TD
    P["JobParameters (identifying inputs)"] --> J["JobExecution"]
    J --> JC["Job ExecutionContext"]
    J --> S1["StepExecution: prepareInput"]
    J --> S2["StepExecution: processInput"]
    S1 --> SC1["Step ExecutionContext: prepareInput"]
    S2 --> SC2["Step ExecutionContext: processInput"]
    SC1 -- "Promotion after Step succeeds" --> JC
    JC -- "Next Step reads data" --> S2
    JC --> R[("JobRepository")]
    SC1 --> R
    SC2 --> R
```

- `JobExecution.getExecutionContext()` returns the Job ExecutionContext; `StepExecution.getExecutionContext()` returns the Step ExecutionContext.
- The two contexts are **two separate key–value stores**: writing the key `"manifestPath"` into the Step context does not automatically make that key appear in the Job context.
- The Job context serves to exchange state **between Steps**, not as a general-purpose cache or business database for all services.
- `JobRepository` persists the related metadata, typically in tables such as `BATCH_JOB_EXECUTION_CONTEXT` and `BATCH_STEP_EXECUTION_CONTEXT` for a JDBC-backed repository.

### 2.2. Different Persistence Timing

This is the core distinction:

| | Step ExecutionContext | Job ExecutionContext |
| --- | --- | --- |
| Scope | A single StepExecution | A single JobExecution |
| Typical use case | Checkpoints while reading/writing chunks | Output values from Step A for Step B to use |
| When the framework typically persists | At each chunk commit point and relevant Step lifecycle points | **Between Step executions**, typically when a Step finishes |
| If the process stops mid-Step | Can recover up to the last persisted checkpoint | Changes held only in memory of the running Step may be lost |
| Access from another Step | Not automatically shared | Accessible to Steps in the same Job |

Therefore, **do not use Job ExecutionContext to checkpoint every record/chunk**. When a Step is processing and needs a frequently updated recovery position, use Step ExecutionContext together with the `ItemStream` checkpoint contract. After the Step completes, use *promotion* to move the **results that need to be shared** into the Job context.

For example: `readOrdersStep` is reading 10 million records. `lastProcessedId` must be stored via Step checkpointing rather than written directly to the Job context after every item. Once the Step finishes, the output file path `orders.output.path` is the appropriate piece of data to promote to the Job context for the reporting Step.

## 3. Reading and Writing API

Spring Batch provides type-specific methods such as `putString`, `getString`, `putLong`, `getLong`, `putInt`, `getInt`, and `put`/`get`.

```java
// Inside a Tasklet/Listener when StepExecution is available:
ExecutionContext jobContext =
        stepExecution.getJobExecution().getExecutionContext();

jobContext.putString("run.snapshotId", "snapshot-20261126");
jobContext.putLong("run.expectedRows", 1_250_000L);

String snapshotId = jobContext.getString("run.snapshotId");
long expectedRows = jobContext.getLong("run.expectedRows");

if (jobContext.containsKey("run.snapshotId")) {
    // Use snapshotId with business validation checks.
}
```

The snippet above illustrates the API; **where and when you write** determines whether state is persisted when an error occurs. If you write during Step processing and expect reliable checkpointing, write to the Step context first and promote upon completion.

Recommended data conventions:

- Namespace keys such as `"import.manifest.path"` or `"report.snapshot.id"` to reduce accidental overwrites.
- Store simple, stable, serializable types: `String`, `long`, `int`, identifiers, paths, and confirmed milestones.
- Do not place entire lists of records, large object graphs, open connections/streams, or beans/services into the context.
- Do not write passwords, tokens, or sensitive data because metadata can remain in JobRepository for a long time and is frequently backed up.
- Avoid mutating **in place** a mutable object retrieved from the context: dirty checking typically relies on `put` calls and may not detect internal object mutations. Prefer creating a new value and calling `put` again.
- Treat context reads as persisted data where a key might be missing; verify existence, type, and value before using it.

## 4. Complete Example: Passing a Path from a Preparation Step to a Processing Step

Suppose a Job receives `inputFile` via `JobParameters`. The first Step verifies that the file exists and stores the **normalized path** in the Step ExecutionContext. A listener promotes the path to the Job ExecutionContext only when the Step completes successfully. The second Step reads that value via `@StepScope`.

### 4.1. Processing Flow

```mermaid
flowchart LR
    A["JobParameters: inputFile"] --> B["locateInputStep"]
    B --> C["Step context: import.input.path"]
    C -- "ExecutionContextPromotionListener" --> D["Job context: import.input.path"]
    D --> E["inspectFileStep"]
    E --> F["Step context: import.input.bytes"]
```

### 4.2. Java Configuration (Spring Batch 5.x)

This example uses the `JobBuilder`/`StepBuilder` API from Spring Batch 5.x, assuming `JobRepository` and `PlatformTransactionManager` are already configured by Spring Boot/Spring Batch. The input file must exist for the example to succeed.

```java
import java.nio.file.Files;
import java.nio.file.Path;

import org.springframework.batch.core.Job;
import org.springframework.batch.core.Step;
import org.springframework.batch.core.StepExecution;
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.core.job.builder.JobBuilder;
import org.springframework.batch.core.listener.ExecutionContextPromotionListener;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.core.step.tasklet.Tasklet;
import org.springframework.batch.repeat.RepeatStatus;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
public class JobContextExampleConfig {

    @Bean
    public ExecutionContextPromotionListener inputPathPromotionListener() {
        ExecutionContextPromotionListener listener =
                new ExecutionContextPromotionListener();
        listener.setKeys(new String[] { "import.input.path" });
        // By default, promotes only for ExitStatus COMPLETED.
        return listener;
    }

    @Bean
    public Step locateInputStep(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            ExecutionContextPromotionListener inputPathPromotionListener) {

        return new StepBuilder("locateInputStep", jobRepository)
                .tasklet((contribution, chunkContext) -> {
                    StepExecution stepExecution =
                            chunkContext.getStepContext().getStepExecution();
                    String input = stepExecution.getJobParameters()
                            .getString("inputFile");

                    if (input == null || input.isBlank()) {
                        throw new IllegalArgumentException(
                                "Missing JobParameter inputFile");
                    }

                    // toRealPath verifies the file exists and normalizes the path.
                    String normalizedPath = Path.of(input)
                            .toRealPath()
                            .toString();

                    stepExecution.getExecutionContext()
                            .putString("import.input.path", normalizedPath);
                    return RepeatStatus.FINISHED;
                }, transactionManager)
                .listener(inputPathPromotionListener)
                .build();
    }

    @Bean
    @StepScope
    public Tasklet inspectFileTasklet(
            @Value("#{jobExecutionContext['import.input.path']}")
            String inputPath) {

        return (contribution, chunkContext) -> {
            if (inputPath == null || inputPath.isBlank()) {
                throw new IllegalStateException(
                        "Missing import.input.path in Job context");
            }

            // Read size from metadata without loading the whole file into RAM.
            long sizeInBytes = Files.size(Path.of(inputPath));

            chunkContext.getStepContext()
                    .getStepExecution()
                    .getExecutionContext()
                    .putLong("import.input.bytes", sizeInBytes);

            return RepeatStatus.FINISHED;
        };
    }

    @Bean
    public Step inspectFileStep(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            @Qualifier("inspectFileTasklet") Tasklet inspectFileTasklet) {

        return new StepBuilder("inspectFileStep", jobRepository)
                .tasklet(inspectFileTasklet, transactionManager)
                .build();
    }

    @Bean
    public Job contextDemoJob(
            JobRepository jobRepository,
            @Qualifier("locateInputStep") Step locateInputStep,
            @Qualifier("inspectFileStep") Step inspectFileStep) {

        return new JobBuilder("contextDemoJob", jobRepository)
                .start(locateInputStep)
                .next(inspectFileStep)
                .build();
    }
}
```

Key points to read carefully:

1. `inputFile` is a **Job input** and is not modified during execution.
2. `locateInputStep` writes `import.input.path` to the **Step ExecutionContext**, because verification and normalization are still taking place inside the Step.
3. `ExecutionContextPromotionListener` is attached to the **Step that produces the value**. The listener performs promotion at the end of the Step based on `ExitStatus`; the default is `COMPLETED`.
4. `inspectFileTasklet` is instantiated only for the running Step thanks to `@StepScope`. The expression `#{jobExecutionContext['import.input.path']}` is evaluated when the Step has an active context; if evaluated eagerly for a singleton at startup, the runtime value is not yet available.
5. `inspectFileStep` writes `import.input.bytes` to its own Step context and has **not** promoted this key to the Job context. If the next Step needs the file size, you must add the appropriate promotion.

This example intentionally only reads the file size; in a real system, the processing Step may perform chunk-oriented processing with dedicated reader, processor, and writer components. `ExecutionContext` should only hold **references to data**, while the large data itself lives in files, databases, or object storage.

**Version note:** Spring Batch 6 introduces package/API changes compared to 5.x (for example, the package location of the `ExecutionContext` type). When copying code, cross-check the Javadoc for your exact version. The semantics of the two context scopes, promotion, and checkpoint persistence timing remain the core concepts.

## 5. Reading Job ExecutionContext Directly in Steps and Listeners

In addition to late binding, you can read the Job context whenever you have a `StepExecution`, for example inside `StepExecutionListener.beforeStep`:

```java
@Override
public void beforeStep(StepExecution stepExecution) {
    String path = stepExecution.getJobExecution()
            .getExecutionContext()
            .getString("import.input.path");

    if (path == null || path.isBlank()) {
        throw new IllegalStateException(
                "Previous step did not provide import.input.path");
    }
}
```

Direct reading suits listeners or services that receive `StepExecution`; late binding suits readers/writers/tasklets that need runtime values. Never store `StepExecution` or `JobExecution` in a singleton field shared across concurrent Jobs, because each JobExecution has its own state.

### JobParameters, Job context, or Step context?

| Data | Where should it go? | Reason |
| --- | --- | --- |
| Business date, fixed input source | `JobParameters` | Input determined at launch time; can participate in identifying the JobInstance |
| Staging path created by Step A and needed by Step B | `StepExecutionContext` then promoted to `JobExecutionContext` | Sharing results of a completed Step |
| File read position during a chunk-oriented Step | `StepExecutionContext` | Checkpointed per commit |
| List of millions of records or large API payloads | DB/file/object storage; context holds ID/URI | Reduces serialization overhead and metadata bloat risk |
| State shared across **two independent Jobs** | Persistent datastore outside JobExecution | Job context is not a system-wide global store |

## 6. Job ExecutionContext and Restart Mechanics

Consider a Job with two Steps: `locateInputStep` → `inspectFileStep`.

| Event | Consequence |
| --- | --- |
| `locateInputStep` completes and promotion succeeds | `import.input.path` is persisted to Job context according to the framework's save cycle |
| `inspectFileStep` processes and then fails | JobExecution may end as `FAILED`; previously persisted state remains available for restart |
| Relaunch **the same JobInstance** under valid restart conditions | A new JobExecution is created; Steps already `COMPLETED` are typically skipped |
| `inspectFileStep` runs again | It can read `import.input.path` again from the restored context |
| Launch with a **different set of identifying parameters** | Typically creates a different JobInstance; does not automatically inherit the old JobInstance's context |

**Recovery is not a global rollback.** Data already committed by Step A is not automatically rolled back if Step B fails. If Step B already wrote partially to another system, Job context also does not automatically guarantee deduplication or exactly-once semantics for those operations. Checkpointing, transactions, idempotency, and business keys are still required.

### 6.1. Losing Progress Mid-Step

Suppose you mutate the Job context directly inside a running loop in Step B, and then the JVM is killed before Step B finishes. The new values may only exist in RAM because the Job context is typically persisted **at Step boundaries**. Upon restart, you should not expect to recover every update made inside the loop.

To restart from the *n*-th record, let an appropriate reader/writer implement checkpointing via `ItemStream.open/update/close` or manage the Step context per transaction/chunk. If you only need to pass a final result (such as a valid filename) to the next Step, promote it after the Step succeeds.

### 6.2. Context State and Idempotency

Keep values that have recovery meaning, such as a `snapshotId` that precisely identifies the selected input dataset. If on restart the source Step is skipped, the subsequent Step uses the same snapshot so it avoids processing a dataset that has changed in the meantime. However, if the snapshot file has been deleted or the source does not retain historical data, having only a path string in the context is **not enough** to recover. Your architecture must retain artifacts until completion or the target retention window.

## 7. Caution When Scaling Concurrently

Job ExecutionContext is a logically shared state area within a single JobExecution; **you must not assume that its map updates and persistence operations are automatically safe under every form of concurrent execution**.

### 7.1. Parallel Steps (split flow)

```mermaid
flowchart LR
    S["Job"] --> X{"split"}
    X --> A["Flow A / Step A"]
    X --> B["Flow B / Step B"]
    A --> AC["Step context A"]
    B --> BC["Step context B"]
    AC --> J{"join"}
    BC --> J
    J --> M["mergeResultsStep"]
    M --> JC["Job context: shared result"]
```

In a split flow, two branches run concurrently and may access the Job context at the same time. One branch executing `getLong("total")` followed by `putLong("total", old + n)` while the other branch does the same will suffer a **lost update**, because read–modify–write is not an atomic operation. Even when using two different keys, having two threads mutate the same mutable map alongside the Job context persistence cycle still requires coordination.

Appropriate design for large data volumes:

1. Each branch writes its checkpoints to **its own Step context** and its business outputs to separate staging tables/files.
2. Only after the split join succeeds does `mergeResultsStep` read the completed persistent outputs, verify consistency, and aggregate the results.
3. `mergeResultsStep` updates its own Step context and promotes only the necessary aggregated summary values to the Job context for subsequent Steps.

If writing to the Job context from multiple branches is unavoidable, explicit synchronization must be designed around the entire update-and-persist sequence. **Simply choosing different key names is not enough** to guarantee concurrency safety, especially when multiple JobExecutions or separate worker processes are involved.

### 7.2. Multi-threaded Step and Partitioning

| Pattern | State Scope to Watch | Design Direction |
| --- | --- | --- |
| Multi-threaded Step | Multiple threads may share components or the Step context | Avoid unsafe mutable state; verify reader/writer and checkpoint boundaries |
| Local partitioning | Worker StepExecutions per partition | Each partition has its own Step context and key/range; aggregate after completion |
| Remote partitioning | Workers in separate processes/machines | Pass metadata/checkpoints via the partition/repository mechanism; place large data in shared storage |
| Parallel Steps | Multiple independent Flows within the same Job | Branches write separate outputs; join before merging |

Do not treat Job ExecutionContext as **distributed shared memory**; updating an object in the manager's memory does not automatically appear in another JVM. With remote partitioning/remote chunking, rely on the exchange contract between manager and workers together with persistent storage, and verify consistency during retries and restarts.

**Scope note:** The Spring Batch documentation recommends limiting `@JobScope` inside multi-threaded or partitioned Steps because the framework does not control every thread created and cannot always set up job scope properly on those threads. When late binding is needed for a reader/writer/tasklet, prefer configuring `@StepScope` appropriately while verifying the thread model and component shareability.

## 8. Serialization Cost, Storage, and Security

`ExecutionContext` is serialized by the framework according to the repository configuration. This directly impacts performance and restarts:

- **Size:** the larger the context, the higher the cost of serialization, reading/writing metadata, and backups. Keep values small and focused on orchestration.
- **Version compatibility:** changing classes, packages, serializers, or data structures can make old contexts difficult to deserialize when deploying a new version. Prefer simple types, stable key schemas, and a migration plan when needed.
- **Shared keys:** a key–value store does not prevent two components from writing the same key with different meanings. Use namespaces and publish the key contract.
- **Dirty checking:** calling `put` marks the context as dirty; mutating an already-stored object internally without calling `put` may go undetected.
- **`null` values:** `ExecutionContext` implementations typically treat `put(key, null)` as removing the key; do not use `null` as a business signal if it could be confused with a missing value.
- **Sensitive data:** the repository is a long-lived metadata store; store appropriate references/IDs and do not store access secrets or unnecessary personal data.

Even if a Job must process tens of millions of records, the context should still contain only a few dozen small keys. **The number of records does not dictate the size of the context**; checkpoints and large outputs belong in the storage/stream suited to their role.

## 9. Observability and Troubleshooting

When a Job restarts at the wrong position or a downstream Step cannot find a key, diagnose in this order:

1. **Verify JobInstance/JobExecution:** did the Job restart the right instance with the same identifying parameters, or did it create a new instance?
2. **Check the source Step status:** did the Step reach `COMPLETED` and was the listener registered on the right Step? If it failed, default promotion may not occur.
3. **Check key names:** does the key written in the Step context match `setKeys(...)` and the key read by the subsequent Step character-for-character?
4. **Check persistence boundaries:** was the data written when the Step finished, or only modified in memory before being killed mid-Step?
5. **Check serialization:** are the values compatible with the serializer and application version?
6. **Check concurrency:** are multiple Flows/workers updating the same context, overwriting keys, or saving incomplete results?
7. **Check the storage system:** does the path/ID in the context still exist and actually point to the data of the run being restarted?

In environments using a JDBC JobRepository, the `BATCH_JOB_EXECUTION_CONTEXT` table can help inspect the persisted context for each JobExecution. Prefer metadata query APIs such as `JobExplorer` and proper operational tooling, and avoid ad-hoc direct edits to `BATCH_*` tables as that can corrupt restart state.

### Metrics and Logs to Track

| Metric / Attribute | Reason |
| --- | --- |
| Job name, JobInstance ID, JobExecution ID | Distinguish between initial runs and restarts |
| Step name, StepExecution ID, `BatchStatus`, `ExitStatus` | Identify which Step succeeded or failed |
| Timestamps and duration per Step | Distinguish lost-checkpoint issues from performance bottlenecks |
| Context keys present/missing (never log secrets) | Detect promotion bugs and data-contract violations |
| Serialized context size, deserialization errors | Track metadata bloat and upgrade regressions |
| Retry, skip, rollback, commit counts | Assess checkpoint and restart accuracy |

## 10. Common Misconceptions

**“JobParameters and Job ExecutionContext are both Job variables, so they are interchangeable.”** False. Parameters are inputs when launching the Job, whereas context is state updated during execution. Changing identifying parameters can create a new JobInstance.

**“Calling `put` on the Job context in every chunk guarantees restart will read up to the last chunk.”** False. Job context is typically persisted only at Step boundaries. Checkpoints inside a Step must use Step context and an appropriate commit mechanism.

**“If Step A writes to its Step context, Step B reading from Job context will automatically see it.”** False. They are two different scopes; use `ExecutionContextPromotionListener` or an aggregation mechanism after the Step succeeds.

**“Spring Batch automatically resolves contention when multiple Flows increment a counter in Job context.”** False. Read–modify–write and persistence operations in application code do not automatically become atomic updates.

**“ExecutionContext can hold any object because the Map accepts `Object`.”** Bad practice. Objects must work cleanly with the serializer, remain compatible across deployments, and stay small enough for metadata storage.

**“A restart is a new Job, so all context is lost.”** When restarting **the same JobInstance** via Spring Batch's restart mechanism, the persisted context from the prior execution is used to continue. Launching a new instance is a different case.

## 11. Hands-On Exercise

Build `contextDemoJob` following the example in section 4 and run it with `inputFile` pointing to a real file.

1. **Successful run:** verify that `locateInputStep` completes, `import.input.path` appears in the Job context, and `inspectFileStep` reads the path. Confirm that `import.input.bytes` belongs to the second Step's Step context.
2. **Simulate a failure in the second Step:** make this Step throw an exception before finishing, and observe the Job and Step statuses. Restart with the **same identifying JobParameters** and verify that the first Step does not run again under the default configuration.
3. **Test writing directly to Job context mid-Step:** update a key multiple times inside a long-running Step and kill the process before the Step ends; inspect the persisted key on restart. Compare this with checkpointing the corresponding value in the Step context.
4. **Test splitting two Flows:** have each Flow count records over its own data and write separate results; place an aggregation Step after the split. Compare with a version where both Flows update `totalRows` in the Job context to observe why concurrency must be controlled.
5. **Test the serializer:** start with simple `String`/`long` values, then test a complex domain object in a sandbox environment to observe serialization constraints. Never use sensitive data.

During the exercise, record the `JobExecution ID`, `StepExecution ID`, statuses, contents of the relevant keys, and how many times each Step actually ran. A correct restart must simultaneously **miss nothing** and **create no duplicate** business operations.

### Self-Check Questions

1. Why shouldn't Job ExecutionContext be used to checkpoint every item in a Step processing millions of records?
2. What is the difference between `getExecutionContext()` on `JobExecution` and `StepExecution`?
3. Which listener promotes data from Step context to Job context, and what is its default condition for executing?
4. If a Job runs a split flow, why does updating two different keys in the Job context from two branches still require caution?
5. Why can the Job context store a `snapshotId` but shouldn't store the entire snapshot?
6. Does a launch with new identifying parameters automatically inherit the context of an old JobInstance?

## References

- [Spring Batch Reference — Common Batch Patterns / Passing Data to Future Steps](https://docs.spring.io/spring-batch/reference/common-patterns.html).
- [Spring Batch Reference — Domain Language of Batch](https://docs.spring.io/spring-batch/reference/domain.html).
- [Spring Batch Reference — Late Binding of Job and Step Attributes](https://docs.spring.io/spring-batch/reference/step/late-binding.html).
- [Spring Batch API — ExecutionContextPromotionListener](https://docs.spring.io/spring-batch/reference/api/org/springframework/batch/core/listener/ExecutionContextPromotionListener.html).
- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html).
