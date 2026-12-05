# Step name aliasing with `name` in PartitionStep

## Lesson objectives

In the **PartitionStep** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module, we learn how to scale Spring Batch with multi-threaded steps, parallel steps, partitioning, and distributed processing while ensuring thread safety, retry/restart, and operating jobs within real resource limits.

This lesson focuses on a small detail that directly affects **identity and restartability**: when configuring **`PartitionStep`**, why does Spring Batch documentation mention **aliasing the step name with the `name` attribute instead of `id` in XML**, and how do you achieve the same goal with Java configuration?

After this lesson, you will be able to:

- Distinguish between the **manager step** name, **worker step** name, **partition** name, and actual **StepExecution** name stored in `JobRepository`.
- Explain the `workerStep:partitionName` convention and why many applications choose `workerStep:manager` for the manager.
- Use the `name` attribute in XML configuration to assign a logical name to the manager step; use the equivalent `StepBuilder("...", jobRepository)` in Java configuration.
- Avoid confusing a Spring bean name with the runtime `Step` name, or confusing the manager alias with the worker name in `partitioner(workerStepName, ...)`.
- Understand the impact of renaming a step or partition on metadata queries, restarts, observability, and distributed deployments.

> **Version scope:** XML explanations follow the Spring Batch 5.2.x namespace documentation and earlier versions supporting this syntax. Java examples follow the Spring Batch 5.x configuration style passing `JobRepository` into builders. When working with Spring Batch 6.x, verify the API/XSD matching your version.

## 1. Context: PartitionStep has several related names

When splitting a step to process multiple data slices, Spring Batch creates a **manager step** responsible for coordinating work and child **StepExecution** instances for each partition. All partitions typically execute the same **worker step** configuration, each with its own `ExecutionContext`.

Suppose we need to import 600,000 trades, and the worker step has logical name `tradeWorker`. The `Partitioner` produces three keys: `partition-0`, `partition-1`, `partition-2`.

```mermaid
flowchart TB
    JOB["Job: tradeImportJob"] --> M["Manager StepExecution: tradeWorker:manager"]
    M --> SPLIT["StepExecutionSplitter + Partitioner"]
    SPLIT --> P0["tradeWorker:partition-0"]
    SPLIT --> P1["tradeWorker:partition-1"]
    SPLIT --> P2["tradeWorker:partition-2"]
    P0 --> W["Shared worker Step logic: tradeWorker"]
    P1 --> W
    P2 --> W
    W --> REPO[("JobRepository / metadata")]
    M --> REPO
```

Each of these strings serves a distinct role:

| Name | Example | Set by | Purpose |
| --- | --- | --- | --- |
| **Job name** | `tradeImportJob` | `JobBuilder` or XML job namespace | Identifies the job; combined with identifying JobParameters to determine `JobInstance` |
| **Manager Step name** | `tradeWorker:manager` | `name` in XML or name passed to `StepBuilder` | Identifies the **manager `StepExecution`** in the job |
| **Worker Step name** | `tradeWorker` | `Step` bean / `StepBuilder` | Indicates the processing configuration reused across partitions |
| **Partition name** | `partition-0` | Key in `Partitioner`'s `Map<String, ExecutionContext>` | Distinguishes data slices |
| **Child `StepExecution` name** | `tradeWorker:partition-0` | `SimpleStepExecutionSplitter` joins worker name and partition key | Identifies a single worker execution on one partition |
| **Spring bean name** | `tradeManagerStep` | `@Bean` method name or XML bean ID | Dependency lookup in the Spring `ApplicationContext` |

**Key point:** The names in the table above are not interchangeable aliases. You can rename a **bean** while keeping the **`Step`** name unchanged; conversely, changing the runtime `Step` name even with the same bean name affects metadata and restartability.

### Formula for child StepExecution names

With the standard `SimpleStepExecutionSplitter`:

```text
partitionStepExecutionName = workerStepName + ":" + partitionKey

tradeWorker + ":" + partition-0 -> tradeWorker:partition-0
tradeWorker + ":" + partition-1 -> tradeWorker:partition-1
tradeWorker + ":" + partition-2 -> tradeWorker:partition-2
```

The name `tradeWorker:manager` is a **naming convention chosen by the developer**; Spring Batch **does not automatically create a manager step with the `:manager` suffix**. Meanwhile, child `StepExecution` suffixes come from the `Partitioner` keys under the splitter's default behavior. These names are used in metadata tables, logs, metrics, and restart decisions.

## 2. What does aliasing with `name` in XML mean?

Spring Batch documentation describing `PartitionStep` often gives an XML example like:

```xml
<step id="tradeWorker.manager">
    <partition step="tradeWorker" partitioner="tradePartitioner">
        <handler grid-size="3" task-executor="partitionExecutor"/>
    </partition>
</step>
```

When `Partitioner` returns the key `partition-0`, the framework creates a `StepExecution` named `tradeWorker:partition-0`. Operators therefore often want to name the manager **`tradeWorker:manager`** so that related `StepExecution` records group together and are easy to search:

```text
tradeWorker:manager
tradeWorker:partition-0
tradeWorker:partition-1
tradeWorker:partition-2
```

In the XML namespace syntax supported by Spring Batch, **the `name` attribute can be used instead of `id` to identify a step**. This lets you give the step a custom name—such as one containing `:`—without forcing the logical name to satisfy every rule of an XML ID.

The following example illustrates **inside a job configuration using the declared Spring Batch XML namespace**:

```xml
<job id="tradeImportJob">
    <step name="tradeWorker:manager">
        <partition step="tradeWorker" partitioner="tradePartitioner">
            <handler grid-size="3" task-executor="partitionExecutor"/>
        </partition>
    </step>
</job>
```

In this configuration:

- `<step name="tradeWorker:manager">` sets the **logical name of the manager step** inside the job.
- `<partition step="tradeWorker" ...>` still points to the **worker step** whose configuration is registered under `tradeWorker`.
- `tradePartitioner` is the bean that produces each partition's context.
- `partitionExecutor` is the executor running the partitions in local partitioning.
- The name `tradeWorker:partition-0` is generated later by the splitter from the worker name and partition key; it is **not** configured by adding `<step name="...">` for every worker.

**Note on XML:** The snippet shows only the core configuration; running it requires the version-matched Spring Batch namespace/schema, worker step definition, partitioner, task executor, DataSource/JobRepository, and transaction manager. Do not confuse the **step** `name` attribute with Spring Framework's bean alias element such as `<alias name="..." alias="..."/>`. A bean alias only adds another bean lookup name in the container; it does not automatically change `Step.getName()` or the `StepExecution` name saved in the repository.

### Why is `name` more useful than `id` in this case?

In XML configuration, `id` usually serves as an identifier subject to schema/namespace rules; a value with a colon can run into `xs:ID`/XML naming syntax constraints. `name` is used to specify a step name matching the `worker:manager` convention shown in the Spring Batch documentation.

Always check the XSD for your actual Spring Batch version: this `name` syntax is an **XML declaration mechanism**, not a Java method `PartitionStep#setNameAlias`, nor does it imply `name` works on every XML element or that you can rename a step with existing metadata without considering restart impact.

## 3. The equivalent in Java configuration

In modern Spring Boot/Spring Batch projects, applications usually build steps directly in Java. There is **no XML `name` attribute** to use here; instead, you pass the logical name to `StepBuilder`.

```java
@Bean("tradeManagerStep")
Step tradeManagerStep(
        JobRepository jobRepository,
        @Qualifier("tradeWorkerStep") Step tradeWorkerStep,
        Partitioner tradePartitioner,
        @Qualifier("partitionExecutor") TaskExecutor executor) {

    return new StepBuilder("tradeWorker:manager", jobRepository)
            .partitioner("tradeWorker", tradePartitioner)
            .step(tradeWorkerStep)
            .gridSize(3)
            .taskExecutor(executor)
            .build();
}
```

In this example:

- `@Bean("tradeManagerStep")` is the **bean name** used to inject `Step`.
- `new StepBuilder("tradeWorker:manager", jobRepository)` is the manager's **runtime `Step` name**.
- `partitioner("tradeWorker", tradePartitioner)` uses the **base name of the worker step** to construct child `StepExecution` names.
- `.step(tradeWorkerStep)` supplies the worker step implementation for `TaskExecutorPartitionHandler` to run in the local JVM.
- `gridSize(3)` is a hint for the number of partitions. It does not guarantee three concurrent execution threads, nor does it guarantee processing order.

Matching the XML example, both styles express the exact intent of naming the manager `tradeWorker:manager`. Do not look for a `name` method on `PartitionStepBuilder` or change `@Bean("...")` assuming it will change the `StepExecution` name.

### Defining the worker step with a matching name

```java
@Bean("tradeWorkerStep")
Step tradeWorkerStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        ItemReader<Long> tradeReader,
        ItemWriter<Long> tradeWriter) {

    return new StepBuilder("tradeWorker", jobRepository)
            .<Long, Long>chunk(500, transactionManager)
            .reader(tradeReader)
            .writer(tradeWriter)
            .build();
}
```

The example assumes `tradeReader` and `tradeWriter` read/write `Long` IDs and are declared by the application. The reader must align with partition scope; within a single JVM, readers/writers with mutable state must be thread-safe or created with an appropriate scope. With partitioning, multiple child `StepExecution` instances can execute the same worker logic concurrently; **never share a mutable cursor or buffer of a singleton reader** if it is not thread-safe.

Invariant to maintain in the configuration above:

```text
workerStep.getName()           = "tradeWorker"
partitioner(workerStepName, …) = "tradeWorker"
managerStep.getName()          = "tradeWorker:manager"

Child StepExecution name = "tradeWorker:<partitionKey>"
```

If `partitioner("differentName", ...)` points to a name different from the worker step, a local handler and repository may still run in some setups, but the generated name becomes misleading, and in remote partitioning it will easily fail to locate the step configuration by the expected name. Always verify names across the builder, handler, worker deployment, and metadata.

## 4. End-to-end example: naming when processing trade ranges

Suppose the job imports 600,000 records. We split them into 3 non-overlapping segments; all workers run the same `tradeWorker` logic while reading `fromId` and `toId` from `ExecutionContext`.

### 4.1. Partitioner creating stable keys

```java
@Bean
Partitioner tradePartitioner() {
    return gridSize -> {
        long firstId = 1L;
        long lastId = 600_000L; // Illustration: in practice take from a fixed snapshot.
        int count = Math.max(1, gridSize);
        long width = (lastId - firstId + count) / count;

        Map<String, ExecutionContext> parts = new LinkedHashMap<>();
        for (int i = 0; i < count; i++) {
            long from = firstId + i * width;
            if (from > lastId) {
                break;
            }
            long to = Math.min(lastId, from + width - 1L);

            ExecutionContext ctx = new ExecutionContext();
            ctx.putLong("fromId", from);
            ctx.putLong("toId", to);
            parts.put("partition-" + i, ctx);
        }
        return parts;
    };
}
```

When `gridSize = 3`, the output is:

| `Partitioner` key | Context `fromId` | Context `toId` | `StepExecution` name |
| --- | ---: | ---: | --- |
| `partition-0` | 1 | 200,000 | `tradeWorker:partition-0` |
| `partition-1` | 200,001 | 400,000 | `tradeWorker:partition-1` |
| `partition-2` | 400,001 | 600,000 | `tradeWorker:partition-2` |

Partition keys only need to be **unique within the job** and stable across restarts. We intentionally pick `partition-N` for readability; there is no rule requiring numeric names, and **`LinkedHashMap` does not guarantee worker execution order**.

> In production, `firstId`/`lastId` must be tied to the same snapshot or dataset defined by `JobParameters`. If new IDs keep arriving and the partitioner picks different bounds after a job failure, the same partition name could represent a different dataset on restart.

### 4.2. Reader receiving the exact partition's context

```java
@Bean
@StepScope
JdbcPagingItemReader<Long> tradeIdReader(
        DataSource dataSource,
        @Value("#{stepExecutionContext['fromId']}") Long fromId,
        @Value("#{stepExecutionContext['toId']}") Long toId) {

    return new JdbcPagingItemReaderBuilder<Long>()
            .name("tradeIdReader")
            .dataSource(dataSource)
            .selectClause("SELECT id")
            .fromClause("FROM trade")
            .whereClause("WHERE id BETWEEN :fromId AND :toId")
            .sortKeys(Map.of("id", Order.ASCENDING))
            .parameterValues(Map.of("fromId", fromId, "toId", toId))
            .pageSize(500)
            .rowMapper((rs, rowNum) -> rs.getLong("id"))
            .build();
}
```

Here `@StepScope` creates a reader per `StepExecution`, giving each partition its own ID range and reader state. A production writer should write idempotently by business key to tolerate retries/redeliveries. The reader's `name("tradeIdReader")` is the **`ItemStream`/reader name**, **not** the Step name or manager alias. An appropriate index is needed for `WHERE id BETWEEN ...` and `ORDER BY id`.

### 4.3. Completing the job and bounding the executor

```java
@Bean("partitionExecutor")
TaskExecutor partitionExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(3);
    executor.setMaxPoolSize(3);
    executor.setQueueCapacity(3);
    executor.setThreadNamePrefix("trade-partition-");
    executor.initialize();
    return executor;
}

@Bean
Job tradeImportJob(
        JobRepository jobRepository,
        @Qualifier("tradeManagerStep") Step managerStep) {

    return new JobBuilder("tradeImportJob", jobRepository)
            .start(managerStep)
            .build();
}
```

The illustrative Java blocks compose a complete configuration with respect to **naming and topology**. Actually running it requires Java imports, the `trade` table schema, a writer, `DataSource`, `JobRepository`, transaction manager, step-scoped reader configuration, and compatible library versions. Copying any single block in isolation will not run on its own.

## 5. Inspecting actual names in JobRepository

After the job runs successfully, `BATCH_STEP_EXECUTION` typically records four `StepExecution` rows for the three-partition case:

```text
JOB_EXECUTION_ID    STEP_NAME
----------------------------------------
<job-execution-id>  tradeWorker:manager
<job-execution-id>  tradeWorker:partition-0
<job-execution-id>  tradeWorker:partition-1
<job-execution-id>  tradeWorker:partition-2
```

Illustrative query (adjust table name if you configure a different schema prefix):

```sql
SELECT
    STEP_EXECUTION_ID,
    JOB_EXECUTION_ID,
    STEP_NAME,
    STATUS,
    READ_COUNT,
    WRITE_COUNT,
    COMMIT_COUNT
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = :jobExecutionId
ORDER BY STEP_EXECUTION_ID;
```

You can group by the naming convention:

```sql
SELECT STEP_NAME, STATUS, READ_COUNT, WRITE_COUNT
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = :jobExecutionId
  AND (STEP_NAME = 'tradeWorker:manager'
       OR STEP_NAME LIKE 'tradeWorker:partition-%');
```

**Distinguishing metadata:** `STEP_EXECUTION_ID` is the technical key for a single execution; `STEP_NAME` is the logical name used in step management; `JOB_EXECUTION_ID` identifies one specific run. When restarting **the same `JobInstance`**, multiple `JobExecution` rows may appear with new `StepExecution` rows or reused contexts depending on restart policy. Do not use `JOB_EXECUTION_ID` alone to draw conclusions about the full history of a `JobInstance`.

### Logging/metric suggestions

Record `jobName`, `jobExecutionId`, `stepName`, `stepExecutionId`, `partitionKey`, or the `fromId/toId` range when investigating slow partitions. For example:

```text
job=tradeImportJob
step=tradeWorker:partition-2
stepExecutionId=1842
range=[400001,600000]
read=200000
write=200000
status=COMPLETED
```

The name `tradeWorker:manager` helps group logs alongside `tradeWorker:partition-N`, but it is only an **operational convention**. It does not prove high throughput, does not guarantee ordering, and does not automatically configure metrics/correlation in your logging system.

## 6. How do names affect restart?

**The `StepExecution` name is a critical piece Spring Batch uses to locate state on restart.** `SimpleStepExecutionSplitter` uses the target worker step name and partition key to identify child executions, working with `JobRepository` to handle previous context and completed steps.

For example:

1. On the first run, `tradeWorker:partition-0` and `tradeWorker:partition-1` complete; `tradeWorker:partition-2` fails.
2. When restarting the same `JobInstance` with stable identity configuration, Spring Batch can recognize which partitions have completed and which need further processing.
3. If a mid-flight deployment renames `tradeWorker` to `newTradeWorker` or changes `partition-2` to `region-C`, the splitter may treat them as **different** `StepExecution` instances, causing unexpected data reprocessing.
4. If you only rename the Java bean `tradeWorkerStep` while keeping `StepBuilder("tradeWorker", ...)` and the proper wiring, `StepExecution` identity normally remains unchanged.

### Types of renames to distinguish

| Change | Typical impact | Recommendation |
| --- | --- | --- |
| `@Bean("oldWorkerBean")` → `@Bean("newWorkerBean")`, keeping runtime Step name | Mainly affects dependency injection | Check all `@Qualifier` annotations and bean references |
| `new StepBuilder("tradeWorker", ...)` → `new StepBuilder("newTradeWorker", ...)` | Changes child `StepExecution` names if synced with splitter | Avoid changing during the restart lifecycle of an incomplete job |
| `partitioner("tradeWorker", ...)` → `partitioner("newTradeWorker", ...)` | Changes child `StepExecution` name prefix | Requires a clear migration/restart plan |
| Key `partition-0` → `range-A` | Changes child `StepExecution` name suffix | Keep keys stable for the same snapshot/job instance |
| `tradeWorker:manager` → `tradeWorker:coordinator` | Changes manager `Step` identity | Assess impact on flows, listeners, metrics, and restarts |
| `gridSize=3` → `gridSize=5` with same range formula | Can change partition ranges, count, and names | Keep strategy and mapping stable between initial run and restart |
| Changing only executor `threadNamePrefix` | Does not change `StepExecution` names by default | Low metadata impact; check logs/alerts relying on thread names |

Renaming **after a job has finished and intentionally starting a new `JobInstance`** is generally far safer than renaming inside a job that needs restarting. If forced to rename in a live system, plan metadata and business data migrations, test against a production-like `JobRepository`, and audit incomplete jobs. Never arbitrarily edit metadata tables directly to "sync names"; doing so can corrupt `StepExecution`, `ExecutionContext`, and restart state relationships.

### A subtle bug: keeping the name while changing partition meaning

Even if `partition-0` keeps the exact same name, if the initial run read IDs `1..200000` while the restart uses `1..120000`, having the same name does not guarantee the right range. You must protect **both the name and the context mapping**, for example by fixing the dataset snapshot, partitioner algorithm version, `gridSize`, watermark, and data bounds per `JobInstance`.

**Rule:** Names identify the slice of work; `ExecutionContext` and source data determine **what that slice processes**. Both must stay consistent.

## 7. Does aliasing relate to scaling?

Manager name aliasing aids observability and operations, but by itself it **does not**:

- increase thread or worker counts;
- split data for `Partitioner`;
- turn local partitioning into remote partitioning;
- resolve race conditions in `ItemReader`/`ItemWriter`;
- guarantee exactly-once side effects or partition completion order.

To genuinely scale a workload, measure the real bottleneck and pick the right mechanism:

| Bottleneck/requirement | Suitable tool | Role of step names |
| --- | --- | --- |
| A step has independent items and can process multiple chunks | Multi-threaded step (if thread-safe) | Clear `Step` names help measure throughput/skips |
| A step can be split by ID/file ranges | Local partitioning | Group manager and worker partitions for easy tracing |
| A step needs workers across multiple processes/machines | Remote partitioning | Worker name must match across manager/workers and shared metadata |
| Different independent business stages | Parallel steps | Flow and step names distinguish each branch |
| DB saturated; partitions slow due to locks/pool | Tune SQL, pool, `gridSize`, and concurrency | Names help pinpoint slow partitions, **do not solve** DB bottlenecks |

### Does naming differ between local and remote partitioning?

**Child `StepExecution` naming rules stay the same** when using the standard `SimpleStepExecutionSplitter`. The main difference is the work-dispatch mechanism:

- **Local:** `TaskExecutorPartitionHandler` executes the worker `Step` in the same JVM.
- **Remote:** a manager-side handler, such as `MessageChannelPartitionHandler`, sends requests over a transport to worker processes hosting the corresponding step configuration.

With remote partitioning, name alignment is even more critical: the manager may dispatch requests based on the worker step name, and workers must have a step registered under that exact identifier to look up and execute. Both sides must be version-compatible and access metadata in a shared `JobRepository`. Aliasing the **manager** does not replace the worker `Step` name in orchestration messages.

## 8. Anti-patterns and fixes

### Mistake 1: Confusing bean name with runtime Step name

```java
@Bean("tradeWorker:manager")
Step tradeManager(JobRepository jobRepository, ...) {
    return new StepBuilder("tradeManager", jobRepository)
            // ...
            .build();
}
```

The bean is named `tradeWorker:manager`, yet **the runtime `Step` name is still `tradeManager`** because the builder constructor specifies it. Spring Batch writes `tradeManager` into metadata; the bean name does not override it.

**Fix:** Use `new StepBuilder("tradeWorker:manager", jobRepository)` and pick a readable Java bean name, such as `tradeManagerStep`.

### Mistake 2: Confusing worker step with manager step

```java
new StepBuilder("tradeWorker:manager", jobRepository)
        .partitioner("tradeWorker:manager", partitioner)
        .step(tradeWorkerStep)
        // ...
```

Here the name passed to `partitioner(...)` is set to the **manager's** name, whereas the actual worker `Step` is `tradeWorker`. Child names may become `tradeWorker:manager:partition-0`, causing confusion and breaking expectations when remote workers look up the step.

**Fix:** Call `partitioner("tradeWorker", partitioner)`, while `StepBuilder("tradeWorker:manager", ...)` names only the manager.

### Mistake 3: "Setting an alias makes partitions run in name order"

The names `partition-0`, `partition-1`, `partition-2` do not control start, commit, or finish order. Thread pools, partition skew, and DB resources determine actual completion times.

**Fix:** If final output requires ordering, have workers write to separate staging/files and merge by sort key after all partitions succeed. If side effects require ordering per business key, route events for the same key to the same worker and enforce sequencing.

### Mistake 4: Renaming a partition to "restart from scratch"

Renaming `partition-0` to `partition-new` to force a rerun can duplicate data because old metadata no longer matches; previously committed external side effects remain.

**Fix:** Use intentional restart/reprocess mechanisms, track `JobInstance` and idempotency keys, and scope staged data by run key. Never use names as a hidden reset button.

### Mistake 5: Using long names or embedding sensitive data

Stuffing account numbers, emails, tokens, or private paths into partition names clutters logs and risks leaking sensitive data in metadata, dashboards, and alerts. Long names can also exceed the `STEP_NAME` column length limit depending on schema/version.

**Fix:** Use short, stable, low-cardinality names (e.g., `partition-17`), store required technical bounds in `ExecutionContext` or properly secured coordination tables, and check schema limits.

## 9. Post-configuration verification checklist

### Naming checks

- [ ] Manager `Step.getName()` follows the convention, e.g., `tradeWorker:manager`.
- [ ] Worker `Step.getName()` is `tradeWorker` and `partitioner("tradeWorker", ...)` is consistent.
- [ ] `Partitioner` produces distinct, stable partition keys cleanly mapped to data ranges.
- [ ] If using XML configuration, `name` belongs to the **step**, not confused with a Spring bean `name` or alias.
- [ ] `JobRepository` stores the expected manager and worker partition names.

### Behavioral checks

1. Run the job with three partitions and query `BATCH_STEP_EXECUTION` to verify `tradeWorker:manager`, `tradeWorker:partition-0`, `tradeWorker:partition-1`, and `tradeWorker:partition-2`.
2. Intentionally fail the last partition after one chunk and restart the same `JobInstance`. Verify completed partitions produce no duplicate side effects and the failed partition recovers per metadata and checkpoints.
3. Read back each partition's `ExecutionContext`: data ranges do not overlap or omit records; names and bounds stay unchanged on restart.
4. For remote partitioning, verify manager/worker logs share the same worker `Step` name and can resolve the right `StepExecution` in `JobRepository`.
5. Benchmark `gridSize` against consumer count, CPU, memory, and connection pool capacity; only raise concurrency when measurements show the bottleneck scales.

### Self-check questions

**Question 1.** Does renaming the `@Bean` method from `tradeManagerStep` to `manager` change the metadata name from `tradeWorker:manager` to `manager`?

**Answer:** No, as long as `new StepBuilder("tradeWorker:manager", ...)` stays unchanged and the bean is wired properly.

**Question 2.** If `Partitioner` returns the key `region-A` and `partitioner("tradeWorker", ...)`, how does the default splitter name the child `StepExecution`?

**Answer:** `tradeWorker:region-A`.

**Question 3.** Does using `<step name="tradeWorker:manager">` cause the worker to automatically rename itself to `tradeWorker:manager`?

**Answer:** No. That is the logical name of the **manager step** in XML. The worker is still specified via `<partition step="tradeWorker" ...>`.

**Question 4.** Is it safe to rename `partition-0` to `segment-0` before restarting a failed job?

**Answer:** Not recommended. The splitter may treat it as a different `StepExecution`; keep identities/partitions stable or execute a planned reprocess with idempotency and data validation.

## References

- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): `PartitionStep` configuration in XML/Java, notes on aliasing `name` instead of `id`, and child `StepExecution` naming rules.
- [Spring Batch 5.2 API — PartitionStepBuilder](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/step/builder/PartitionStepBuilder.html): `partitioner(String workerStepName, Partitioner)`, `step(...)`, `taskExecutor(...)`, and `gridSize(...)`.
- [Spring Batch 5.2 API — SimpleStepExecutionSplitter](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/partition/support/SimpleStepExecutionSplitter.html): how `workerStep:partitionKey` names are formed and how they relate to restart.
- [Spring Batch Reference — Job Configuration](https://docs.spring.io/spring-batch/reference/5.2/job/configuring-job.html): naming Jobs and using Steps in XML/Java configuration.

**Key takeaway:** `name` in XML configuration sets the **manager step name** following the `workerStep:manager` convention; Java configuration achieves the same with `StepBuilder("workerStep:manager", jobRepository)`. Child `StepExecution` names are formed from the **worker step name** and **partition key**. Clear naming helps operations, while safe restarts require keeping both partition identities and data ranges stable.
