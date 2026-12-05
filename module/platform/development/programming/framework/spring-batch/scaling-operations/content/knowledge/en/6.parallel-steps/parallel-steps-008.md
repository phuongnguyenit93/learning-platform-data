# Naming Flows and Steps Clearly

## 1. Why Do Names Matter When Running Parallel Steps?

In Spring Batch, **parallel steps** let you execute multiple **independent flow branches** concurrently using a `TaskExecutor`. For example, an ingestion job runs a customer import branch and a product import branch simultaneously, then reconciles the results. When a job has several branches and multiple `StepExecution`s appearing together, names like `step1`, `step2`, and `flowA` quickly become a problem: logs are hard to follow, dashboards are hard to filter, on-call engineers cannot tell which branch failed, and someone editing the code might accidentally rename a step that already has a checkpoint.

Therefore, **`Job`, `Flow`, and `Step` names are part of the operational contract**, not merely Java variable names. Step names are persisted into metadata to manage state and restarts. Flow names clarify orchestration structure, while bean names and thread prefixes are **distinct** identifiers that should be named consistently without being confused with step names.

This lesson belongs to the **Parallel Steps** chapter of the `SPRING_BATCH_SCALING_OPERATIONS` module, targeting large-data workloads with multi-threaded steps, parallel steps, partitioning, and distributed processing. A sound naming convention helps measure per-branch bottlenecks, audit thread safety/transactions, and operate and recover jobs reliably.

After this lesson, you will be able to:

1. Distinguish between `Job`, `Flow`, and `Step` names, Spring bean names, and thread prefixes.
2. Design a naming convention by **domain – branch – action** that stays stable across runs.
3. Configure parallel flows with `FlowBuilder` and `JobBuilder` using meaningful names.
4. Explain why renaming a step or duplicating a step name causes metadata/restart confusion.
5. Write logs, metadata queries, and tests that track flows/steps during parallel execution.

## 2. Identifying All Five Name Types Correctly

Suppose a job needs to import customers and products:

| Identifier | Example | Where Declared / Observed | Role |
| --- | --- | --- | --- |
| **Job name** | `nightlyCatalogImportJob` | `new JobBuilder("nightlyCatalogImportJob", repository)` | Logical job identifier, stored in `JobInstance` metadata |
| **Flow name** | `flow.catalog.products` | `new FlowBuilder<SimpleFlow>("flow.catalog.products")` | Identifies orchestration branch and flow states |
| **Step name** | `catalog.products.extract` | `new StepBuilder("catalog.products.extract", repository)` | Logical step identifier, appears in `StepExecution` |
| **Spring bean name** | `productsExtractStep` | `@Bean("productsExtractStep")` | Registration/injection key in Spring `ApplicationContext` |
| **Thread name prefix** | `catalog-split-` | `ThreadPoolTaskExecutor.setThreadNamePrefix(...)` | Aids debugging and thread dumps; **not** a Step name |

Several distinctions are easy to get wrong:

- `@Bean("productsExtractStep")` sets the **bean** name; it does not override the explicit name passed to `new StepBuilder("catalog.products.extract", ...)`.
- `new FlowBuilder<SimpleFlow>("flow.catalog.products")` sets the **flow** name; it does not rename the steps inside it.
- `new JobBuilder("nightlyCatalogImportJob", ...)` identifies the **job**, not the Java factory method name.
- `TaskExecutor` runs `Flow`s in parallel; thread prefixes help search logs, though thread names change as the executor scales or reuses workers.
- A flow name normally **does not appear as a `STEP_NAME` row** in `BATCH_STEP_EXECUTION`. That table records executed steps; a flow is an orchestration structure.

> **Pick the source of truth:** for a step's business name, read `Step#getName()` or `StepExecution#getStepName()`. Never infer a step name from a `@Bean` method name or thread name.

### 2.1. Illustrative Parallel Timeline

```text
Job: nightlyCatalogImportJob
    |
    +-- Flow: flow.catalog.products --------------+
    |    Step: catalog.products.extract             |
    |    Step: catalog.products.validate            |  run concurrently
    |                                               |  via split executor
    +-- Flow: flow.catalog.customers ---------------+
    |    Step: catalog.customers.extract             |
    |    Step: catalog.customers.normalize           |
    |                                               |
    +---- Wait for both flows to finish -------------+
         Step: catalog.merge-and-publish
```

Here steps **within the same flow** run sequentially via `.next(...)`. Different flows can run concurrently. `catalog.merge-and-publish` is entered only after the split finishes according to flow exit status conditions. Do not assume every step across every branch runs concurrently with every other step.

```mermaid
flowchart TB
    J["Job: nightlyCatalogImportJob"] --> P["Split: flow.catalog.parallel-import"]
    P --> F1["Flow: flow.catalog.products"]
    P --> F2["Flow: flow.catalog.customers"]
    F1 --> S1["Step: catalog.products.extract"]
    S1 --> S2["Step: catalog.products.validate"]
    F2 --> S3["Step: catalog.customers.extract"]
    S3 --> S4["Step: catalog.customers.normalize"]
    S2 --> B{Both flows finished?}
    S4 --> B
    B -->|Success per flow transitions| M["Step: catalog.merge-and-publish"]
```

## 3. A Naming Convention You Can Use in Projects

A straightforward convention:

- **Job:** `<domain><BusinessPurpose>Job`; e.g., `nightlyCatalogImportJob` or `monthlyBillingReconciliationJob`.
- **Flow:** `flow.<domain>.<branch-or-purpose>`; e.g., `flow.catalog.customers`, `flow.catalog.products`, `flow.catalog.parallel-import`.
- **Step:** `<domain>.<branch>.<action>`; e.g., `catalog.customers.normalize`, `catalog.products.validate`. Final steps use purpose-driven names: `catalog.merge-and-publish`.
- **Bean:** follow Java camelCase with a `Flow`, `Step`, `Job`, or `TaskExecutor` suffix by type: `customersFlow`, `customersNormalizeStep`.
- **Thread prefix:** short yet identifies the pipeline: `catalog-split-`; used purely for observability.

This is a **recommended team convention**, not special syntax enforced by Spring Batch. Choose characters and lengths compatible with your environment's naming, monitoring, and metadata store; avoid spaces, emojis, arbitrary symbols, or overly long names that are hard to query.

### 3.1. Good Names Must Answer Three Questions

A clear step name helps operators understand:

1. **Which domain?** `catalog`, `billing`, `customer`.
2. **Which data source or branch?** `products`, `customers`, `erp`, `crm`.
3. **Which operation or purpose?** `extract`, `normalize`, `validate`, `persist`, `publish`.

Examples:

| Vague Name | Suggested Name | Why Easier to Operate |
| --- | --- | --- |
| `step1` | `catalog.products.extract` | Shows source and action |
| `step2` | `catalog.products.validate` | Distinguishes reading from validation |
| `flowA` | `flow.catalog.products` | Easy to identify which branch failed |
| `flowB` | `flow.catalog.customers` | No guessing what "B" stands for |
| `finishStep` | `catalog.merge-and-publish` | Identifies post-split consolidation step |
| `asyncExecutor` | `catalogSplitTaskExecutor` (bean) | Distinguishes from other app executors |
| `thread-` | `catalog-split-` | Thread dumps reflect task group |

**Do not embed per-run values in step names:** avoid `catalog.import-20261126`, `catalog.customers-tenant123`, or names containing emails/PII. Processing date, tenant, source file, and shard ID are **runtime data**; store them in `JobParameters` (if appropriate and secret-free) or controlled metadata. Keep step names **stable** so restarts recognize the same unit of work.

### 3.2. Avoid Naming by Execution Order

Names like `step01` and `step02` emphasize graph position. When you add a new branch or reorder execution, those names lose meaning; renaming them just to update sequence numbers can break how job restarts match old steps.

In parallel flows, there is no single job-wide linear order: `customers.extract` may finish before `products.extract` even if declared afterward. Therefore name by **domain/action**, not by start or finish order.

## 4. Spring Batch Java Configuration with Clear Names

The example below uses `FlowBuilder`/`JobBuilder` common in Spring Batch 5.x–6.x. It illustrates a job with **two independent branches** and a post-split consolidation step. Actual `Tasklet` work is stubbed with `RepeatStatus.FINISHED` to highlight naming and structure; this is not a complete import implementation.

### 4.1. Creating Four Steps with Business Names

```java
@Configuration
class CatalogParallelJobConfig {

    private Step demoStep(
            String stepName,
            JobRepository repository,
            PlatformTransactionManager transactionManager) {

        return new StepBuilder(stepName, repository)
                .tasklet((contribution, context) -> RepeatStatus.FINISHED,
                         transactionManager)
                .build();
    }

    @Bean("productsExtractStep")
    Step productsExtractStep(
            JobRepository repository,
            PlatformTransactionManager transactionManager) {
        return demoStep("catalog.products.extract", repository, transactionManager);
    }

    @Bean("productsValidateStep")
    Step productsValidateStep(
            JobRepository repository,
            PlatformTransactionManager transactionManager) {
        return demoStep("catalog.products.validate", repository, transactionManager);
    }

    @Bean("customersExtractStep")
    Step customersExtractStep(
            JobRepository repository,
            PlatformTransactionManager transactionManager) {
        return demoStep("catalog.customers.extract", repository, transactionManager);
    }

    @Bean("customersNormalizeStep")
    Step customersNormalizeStep(
            JobRepository repository,
            PlatformTransactionManager transactionManager) {
        return demoStep("catalog.customers.normalize", repository, transactionManager);
    }

    @Bean("catalogMergeStep")
    Step catalogMergeStep(
            JobRepository repository,
            PlatformTransactionManager transactionManager) {
        return demoStep("catalog.merge-and-publish", repository, transactionManager);
    }
}
```

The example uses `new StepBuilder(String, JobRepository)` and `tasklet(Tasklet, PlatformTransactionManager)`; this style matches common Spring Batch 5.x–6.x APIs. Java imports and infrastructure declarations for `JobRepository` and `PlatformTransactionManager` are omitted.

**Note:** the `productsExtractStep` bean can be injected by Spring via `@Qualifier("productsExtractStep")`, yet the actual step name is `catalog.products.extract`. Renaming the bean does not change the step name because the builder takes the string explicitly.

### 4.2. Creating Flows per Branch

The `Flow`s below **contain only steps belonging to their own responsibility**:

```java
@Bean("productsFlow")
Flow productsFlow(
        @Qualifier("productsExtractStep") Step extract,
        @Qualifier("productsValidateStep") Step validate) {

    return new FlowBuilder<SimpleFlow>("flow.catalog.products")
            .start(extract)
            .next(validate)
            .build();
}

@Bean("customersFlow")
Flow customersFlow(
        @Qualifier("customersExtractStep") Step extract,
        @Qualifier("customersNormalizeStep") Step normalize) {

    return new FlowBuilder<SimpleFlow>("flow.catalog.customers")
            .start(extract)
            .next(normalize)
            .build();
}
```

`flow.catalog.products` and `flow.catalog.customers` are the names of the two flows, **not** aliases for their first steps. Even though both flows call an `extract` parameter, each step still has its own domain/branch name.

### 4.3. Creating the Split and Consolidation Step

```java
@Bean("catalogSplitTaskExecutor")
ThreadPoolTaskExecutor catalogSplitTaskExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setThreadNamePrefix("catalog-split-");
    executor.setCorePoolSize(2);
    executor.setMaxPoolSize(2);
    executor.setQueueCapacity(4);
    return executor; // Bean lifecycle managed by Spring
}

@Bean("catalogParallelFlow")
Flow catalogParallelFlow(
        @Qualifier("productsFlow") Flow products,
        @Qualifier("customersFlow") Flow customers,
        @Qualifier("catalogSplitTaskExecutor") TaskExecutor executor) {

    return new FlowBuilder<SimpleFlow>("flow.catalog.parallel-import")
            .split(executor)
            .add(products, customers)
            .build();
}

@Bean("nightlyCatalogImportJob")
Job nightlyCatalogImportJob(
        JobRepository repository,
        @Qualifier("catalogParallelFlow") Flow parallel,
        @Qualifier("catalogMergeStep") Step merge) {

    return new JobBuilder("nightlyCatalogImportJob", repository)
            .start(parallel)
            .next(merge)
            .build()
            .build();
}
```

Points to read in the configuration:

- `.split(executor).add(products, customers)` creates a split with **two separate flows**, rather than making every step inside each flow run in parallel.
- `ThreadPoolTaskExecutor` is capped at two workers; each flow in the split can run on a worker when resources permit.
- Split **waits for the flows to finish** and aggregates status before moving to `merge`. If a flow fails, inspect exit status/flow transitions; do not assume the merge step always runs.
- Once `products.extract` finishes, `products.validate` begins via `.next(...)` within the same flow. The customers branch progresses independently.
- `StepExecution`s for those steps still carry names such as `catalog.products.extract`, not `flow.catalog.products`.
- Real business processors must ensure **both branches are read/write independent or coordinate transactions**. Good naming does not stop two steps from mis-updating the same table.

**Regarding versions:** flow/job builder APIs are shown per current documentation. `StepBuilder` signatures or transaction configuration can differ in older Spring Batch releases; verify against the version in use. When creating a split with a synchronous `SyncTaskExecutor`, flows do not actually run concurrently even though the code calls `split(...)`.

## 5. Uniqueness Rule Within Job Scope

Step names should be **unique across a Job's execution graph**, including all parallel branches. Having two steps doing different work with the same name is a design error that confuses metadata, flow transitions, monitoring, and restarts.

### 5.1. What Not to Do

```java
// Two Steps with different business logic sharing the same logical identifier.
Step crmExtract = new StepBuilder("extract", repository)
        .tasklet(crmTasklet, transactionManager)
        .build();

Step erpExtract = new StepBuilder("extract", repository)
        .tasklet(erpTasklet, transactionManager)
        .build();

// If both Steps appear in parallel flows of the same Job,
// looking up StepExecution by "extract" becomes ambiguous.
```

Do not assume the runtime will always catch duplicate names when building the job, or that distinct bean names will save the situation. For safe operations, **never reuse the same step name for two logically different tasks in the same Job**.

### 5.2. Proper Naming

```java
Step crmExtract = new StepBuilder("customer.crm.extract", repository)
        .tasklet(crmTasklet, transactionManager)
        .build();

Step erpExtract = new StepBuilder("inventory.erp.extract", repository)
        .tasklet(erpTasklet, transactionManager)
        .build();
```

**Do step names need to be globally unique across the entire system?** Not strictly: two independent jobs can have identical step names because step metadata is tied to `JobExecution`. Still, namespacing by domain/job is usually much friendlier for cross-job queries/dashboards. Most importantly, **job name + job execution ID + step name** must unambiguously identify lookups.

### 5.3. Reusing a Step Multiple Times in a Job

Do not casually wire the exact same `Step` instance into multiple parallel branches to perform two distinct tasks. Sharing the same instance/step name can interfere with identity and per-`StepExecution` state. If you want to reuse *logic*, extract the `Tasklet`, `ItemProcessor`, or common setup into a factory method and instantiate **two Steps with distinct names**, sharing code without sharing identity.

For example, `catalog.products.checksum` and `catalog.customers.checksum` can share the checksum algorithm while remaining two independent logical steps needing separate logs, metrics, and restarts.

## 6. Step Names Directly Affect Metadata and Restart

Spring Batch persists `JobInstance`, `JobExecution`, `StepExecution`, and `ExecutionContext` in `JobRepository`. In a typical JDBC schema, `BATCH_STEP_EXECUTION` stores `STEP_NAME`; `BATCH_JOB_INSTANCE` stores `JOB_NAME`.

Below is an example status query for a single run using **default table names** (if your organization customizes table prefixes/schemas, adjust accordingly):

```sql
SELECT
    ji.JOB_NAME,
    je.JOB_EXECUTION_ID,
    se.STEP_NAME,
    se.STATUS,
    se.EXIT_CODE,
    se.START_TIME,
    se.END_TIME,
    se.READ_COUNT,
    se.WRITE_COUNT
FROM BATCH_STEP_EXECUTION se
JOIN BATCH_JOB_EXECUTION je
  ON je.JOB_EXECUTION_ID = se.JOB_EXECUTION_ID
JOIN BATCH_JOB_INSTANCE ji
  ON ji.JOB_INSTANCE_ID = je.JOB_INSTANCE_ID
WHERE je.JOB_EXECUTION_ID = :job_execution_id
ORDER BY se.START_TIME, se.STEP_EXECUTION_ID;
```

Example hypothetical output:

| JOB_EXECUTION_ID | STEP_NAME | STATUS | Meaning |
| ---: | --- | --- | --- |
| 5201 | `catalog.products.extract` | COMPLETED | Products branch finished reading |
| 5201 | `catalog.customers.extract` | COMPLETED | Customers branch finished reading |
| 5201 | `catalog.products.validate` | COMPLETED | Products validation finished |
| 5201 | `catalog.customers.normalize` | FAILED | Customers normalization failed |
| 5201 | `catalog.merge-and-publish` | *No row yet* | Not yet run because split did not succeed |

Numbers are illustrative only; actual completion order between two flows is not guaranteed. Flow names normally do not appear in this table as separate `StepExecution` rows; to identify branches, use `STEP_NAME` conventions together with flow logs and the Job graph configuration.

### 6.1. Why Shouldn't You Arbitrarily Rename a Step After a Job Has Run?

Spring Batch identifies steps to look up execution history and checkpoints by step identifier within the job context. If you rename `catalog.customers.normalize` to `catalog.normalizeCustomersV2` while a `JobInstance` still needs restarting, the framework may treat it as **a brand-new logical step** rather than resuming the old step. Depending on the flow graph and repository state, this can re-run completed work, skip recovery logic, or fail to locate checkpoints as expected.

Do not "refactor names for aesthetics" mid-flight just because a Java method changed. When you must rename a step in a live environment:

1. Check whether any `JobExecution` is currently running, `FAILED`, or `STOPPED` and may need restarting.
2. Assess the impact on step identity, `ExecutionContext`, and dashboards/alerts.
3. Decide whether this is **a new logic version** requiring a separate `JobInstance`/job version/migration or merely a display-name change.
4. Test on a representative metadata/data copy or integration environment: failure → deploy → restart → reconcile data.
5. Roll out renames only with a cutover and rollback plan, never batch-renaming during active job windows.

**Rule:** the step name is a durable identifier. You can refactor Java method/`@Bean` names when needed while keeping the `StepBuilder("...")` string stable. However, renaming beans can still affect dependency injection and app wiring; test wiring thoroughly.

### 6.2. Retry/Restart When One Flow Already Completed

Suppose two flows run concurrently: products completes, customers fails. The split finishes with the corresponding failure status and the job is marked failed; **the merge step has not run**. When restarting the same `JobInstance`, Spring Batch typically skips already `COMPLETED` steps under default restart behavior and re-runs what remains; `allowStartIfComplete` and flow conditions can alter this behavior.

Clear step names reveal which branch succeeded and which must rerun. Yet clear names **do not guarantee idempotency**. A step can write side effects to an API/database and fail before metadata commits; a subsequent run can still repeat operations. Writers need business keys, unique constraints, upserts, or reliable reconciliation.

## 7. Flow Names Clarify Flow Transitions Without Changing Semantics

A meaningful `Flow` name makes configuration readable, for example:

```java
new FlowBuilder<SimpleFlow>("flow.billing.invoice-export")
        .start(invoiceExtractStep)
        .next(invoicePublishStep)
        .build();
```

The name `flow.billing.invoice-export` signals this is the invoice export branch. Still:

- A flow name **does not** make the two inner steps run concurrently. `.next(...)` still expresses sequence.
- A flow name **does not** set `ExitStatus`. Step statuses and flow transitions decide the outcome.
- A flow name **does not** prove the two branches' data is independent. If both flows update the customer status table, inspect transactions, locks, and race conditions.
- A flow name **does not** turn a step into a separate job. Only `Job`/`JobExecution` is job-level; a flow is one branch of the job graph.
- In `.split(executor).add(products, customers)`, an **asynchronous** executor is required for parallel execution. With `SyncTaskExecutor`, flows run sequentially despite the split.

### 7.1. Use `.next(...)` Only When Default Behavior Fits

`next(step)` advances to the next step when the previous part completes successfully per flow semantics. If a branch is `FAILED` and the business wants a compensating or investigative step to run, declare **explicit transitions** via `on(...)`, `to(...)`, `fail(...)`, or a decider—rather than picking a nice name and assuming Spring will branch on its own.

Conceptual example:

```text
flow.catalog.products
   catalog.products.extract
     -> COMPLETED: catalog.products.validate
     -> FAILED: stop branch per flow policy

flow.catalog.customers
   catalog.customers.extract
     -> COMPLETED: catalog.customers.normalize
     -> FAILED: stop branch per flow policy
```

Keeping step names stable and aligning status codes/transitions with business logic makes it easy to explain why the merge step did not run.

### 7.2. Do Not Overuse Nested Splits

`FlowBuilder` has rules for placing splits inside a state graph. Do not insert `.split(...)` arbitrarily in the middle of `start(...).next(...)` chains. When a complex split is needed, build **a dedicated named split flow** and compose it into the parent job/flow. This respects the builder model and keeps runtime tracing clean.

## 8. Naming Conventions for Logs, Metrics, and Tracing

In parallel steps, logs interleave because multiple threads write simultaneously. A log line saying `"Processed 100 rows"` lacks context. Include at least:

- `jobName`: logical name, e.g., `nightlyCatalogImportJob`.
- `jobExecutionId`: identifies the specific **job run**.
- `stepName`: e.g., `catalog.customers.normalize`.
- `stepExecutionId`: identifies the specific **step run**.
- `threadName`: aids debugging, not used as a business identifier.

### 8.1. Example StepExecutionListener

```java
@Component
class NamedStepLoggingListener implements StepExecutionListener {

    private static final Logger log =
            LoggerFactory.getLogger(NamedStepLoggingListener.class);

    @Override
    public void beforeStep(StepExecution execution) {
        JobExecution job = execution.getJobExecution();

        log.info(
            "job={} jobExecutionId={} step={} stepExecutionId={} thread={}",
            job.getJobInstance().getJobName(),
            job.getId(),
            execution.getStepName(),
            execution.getId(),
            Thread.currentThread().getName()
        );
    }
}
```

Register this listener on tracked steps using your builder's `.listener(...)` API. Do **not** assume the thread in `beforeStep` is always the thread processing every item: multi-threaded steps or worker threads may differ.

If using MDC for context, propagate/restore context properly on each worker thread and **clear MDC after the task**. A `TaskDecorator` can copy context, though it does not propagate transactions across threads or replace explicit `jobExecutionId` and `stepName` fields in logs.

### 8.2. Example Traceable Log Output

```text
job=nightlyCatalogImportJob jobExecutionId=5201
step=catalog.products.validate stepExecutionId=8805 thread=catalog-split-1
result=COMPLETED readCount=120000 writeCount=118500

job=nightlyCatalogImportJob jobExecutionId=5201
step=catalog.customers.normalize stepExecutionId=8806 thread=catalog-split-2
result=FAILED errorCategory=DATABASE_LOCK_TIMEOUT
```

Do not put emails, access tokens, full account numbers, or personal data in step names, metric tags, or MDC. Dynamic job parameters like tenant or source file also need cardinality and visibility checks before entering metrics.

### 8.3. Tag Metrics by Step, Not Only by Flow

A flow is an orchestration construct; metrics like `readCount`, `writeCount`, `commitCount`, and `skipCount` are usually tied directly to `StepExecution`. Use prefixes in `stepName` to group metrics by branch, for example:

```text
batch_step_duration_seconds{
    job="nightlyCatalogImportJob",
    step="catalog.customers.normalize",
    status="FAILED"
}

batch_step_duration_seconds{
    job="nightlyCatalogImportJob",
    step="catalog.products.validate",
    status="COMPLETED"
}
```

This is only a **metric label illustration**, not mandatory Micrometer/Spring Batch metric names. Avoid putting `jobExecutionId` or dynamic filenames into long-lived metric labels if your metrics backend restricts cardinality; keep high-cardinality IDs in logs/traces instead.

## 9. Parallelism Does Not Replace Separation of Responsibilities

Clear naming also exposes architectural flaws: if steps carry distinct names yet all do "read orders table and write orders table" without data partitioning, they can contend on the same records.

| Situation | Recommendation |
| --- | --- |
| Customers branch reads CRM table, products branch reads ERP source; data is independent | Parallel flows fit well |
| Two steps update a shared summary table in large transactions | Evaluate locks, deadlocks, isolation, and commit boundaries |
| Must process 10 million records through the **same pipeline** split by ID range | Partitioning is usually cleaner than manually creating `flow1`, `flow2` |
| One step has a heavy processor that cannot be split into business steps | Multi-threaded step, local chunking, or partitioning depending on version |
| Need workers across multiple machines | Remote partitioning or remote chunking, adding credential/broker/metadata requirements |
| Must preserve transaction ordering per account | Shard by key/account, process sequentially per key or use an appropriate model |

**Do not invent arbitrary partition-numbered step names:** when using partitioning, Spring Batch has built-in mechanisms for naming partitioned `StepExecution`s. Naming in this lesson applies to **parallel flow steps**; runtime partition names and worker step logic are a related yet distinct concern. If a partition ID convention is needed, design it via `Partitioner`/`StepExecutionSplitter`.

## 10. Performance Considerations When Naming and Observing

Names do not make a job faster, but they make it possible to **break down measurements per step**. Consider two branches running concurrently:

| Step | Assumed Duration | Bottleneck | Decision |
| --- | ---: | --- | --- |
| `catalog.products.extract` | 45 s | Paginated SQL reads | Tune query and indexes |
| `catalog.products.validate` | 80 s | Checksum CPU | Profile CPU, optimize processing |
| `catalog.customers.extract` | 30 s | CRM HTTP calls | Check rate limits/timeouts |
| `catalog.customers.normalize` | 210 s | DB updates and locks | Optimize batch writes, reduce lock time |

The products branch takes about 125 seconds; the customers branch takes about 240 seconds, so the split's **critical path** is near 240 seconds (excluding overhead), not the 365-second sum. The merge step can start only after the split succeeds. Shaving 10 seconds off products will not shorten total job time if customers still takes 240 seconds.

The name `catalog.customers.normalize` lets dashboards spotlight the slow branch immediately. If every step were called `step1`, grouping durations by responsibility would be very difficult.

### 10.1. Executor Concurrency Bounds

The two flows in the example need enough executor capacity to actually run concurrently. `ThreadPoolTaskExecutor` with `core=max=2` provides two workers; with more flows, test appropriate thread pool/queue sizing. If the executor has only one worker, a branch may have to wait.

However, **two parallel flows do not necessarily use twice the CPU**: one branch might be I/O-bound while the other is CPU-bound. Measure CPU, connection pool, lock waits, throughput, and memory before growing the pool. If both flows share one `DataSource`, they share its connection cap regardless of how clean the step names are.

## 11. Testing Names and Restartability

An integration test suite should verify **naming, topology, and correctness**, not just that `JobExecution` returns `COMPLETED`.

### 11.1. Tests You Should Have

| Test Case | Expected Result |
| --- | --- |
| Every `Step` has a non-empty, unique name within the job | No two distinct business steps share `Step#getName()` |
| Every `Flow` has a clear, unique name in the graph | Every branch can be traced without guessing by order |
| `split` configured with async executor and sufficient capacity | Both branches overlap in time under controlled load tests |
| Run both branches and merge | Merge runs only after both flows succeed |
| Force `catalog.customers.normalize` to fail | Job reflects failure; consolidated data is not published prematurely |
| Restart when products is COMPLETED and customers is FAILED | Completed steps are skipped by default; failed branch retries cleanly |
| Rename bean while keeping `StepBuilder` name | Metadata still reflects the stable step name |
| Intentionally change step name between restarts (test env) | Observe checkpoint loss / new-step risk; never roll out without migration |
| Multiple jobs sharing a step name | Dashboards/logs always include job name and execution ID to disambiguate |
| Two flows writing to shared resources | No lost data, no uncontrolled deadlocks, idempotent writers if needed |

### 11.2. Do Not Assert Parallelism from Log Order Alone

Two steps logging "START" close together do not prove substantial overlap, because the scheduler may move quickly or the steps may do minimal work. In load tests, use simulated tasklets/blocking work to measure **overlapping execution intervals** between `StepExecution`s while verifying merge starts after both finish.

Never put `Thread.sleep(...)` in production business logic to "force" parallelism. Only use latches/barriers with timeouts in tests to prevent test hangs.

## 12. Real-World Scenario: Three-Source Ingestion Job

A company runs a nightly batch job consolidating data from CRM, ERP, and a warehouse inventory system, each with different formats. Engineering considers three parallel flows:

```text
Job: nightlyWarehouseSyncJob

Flow: flow.warehouse.crm
  - warehouse.crm.extract
  - warehouse.crm.normalize

Flow: flow.warehouse.erp
  - warehouse.erp.extract
  - warehouse.erp.validate

Flow: flow.warehouse.inventory
  - warehouse.inventory.extract
  - warehouse.inventory.deduplicate

After split:
  - warehouse.reconcile-and-publish
```

With this convention, on-call operators can pinpoint an incident at `warehouse.erp.validate` without decoding `step4`. Per-step metrics show the inventory branch is slow due to deduplication; renaming `flow.warehouse.inventory` or `warehouse.inventory.deduplicate` just to shorten a dashboard label is inadvisable if the job still needs restartability.

When scaling across multiple machines, step names must remain stable and be coordinated with worker identity, partition/routing names, metadata repository, and log correlation. Never use a step name as a unique key across all worker instances or task messages.

### How to Apply Before Rollout

1. Lock down the naming convention during code review before the job runs in production for the first time.
2. List all Job/Flow/Step/bean names, verifying uniqueness and consistency.
3. Run two parallel flows in a test environment, verifying data dependencies/transactions and the join point.
4. Measure per-step durations and critical path; set alerts using stable step names.
5. Simulate one branch failing and restart the same `JobInstance`, reconciling output data.
6. Rename steps only inside a migration plan that tests metadata/restarts—never alongside pure Java refactors.

## 13. Common Misconceptions

| Claim | Reality |
| --- | --- |
| "Renaming `@Bean` renames `STEP_NAME`." | False if `StepBuilder` sets the name explicitly; bean name and step name are different things. |
| "Flow name is stored as a `StepExecution`." | Normally no; `StepExecution` stores step names, while flow is orchestration structure. |
| "`flow1` and `flow2` are fine because order is fixed." | In parallel runs, completion order is non-deterministic; name by responsibility. |
| "Two steps with different bean names can share a step name in one job." | Bad practice; creates ambiguity in identity, metadata, and restarts. |
| "Changing a step name has no effect on existing jobs." | Can cause the framework to see a new step and lose checkpoint/old step-state linkage. |
| "Naming a flow `parallelFlow` makes steps run in parallel." | No; you need `split` with an async executor and independent flows. |
| "Every step inside a split flow runs in parallel with every other." | No; steps chained with `next` remain sequential within their branch. |
| "The merge job starts as soon as the fastest branch finishes." | No; split waits for all flows, and transitions depend on aggregated status. |
| "Putting tenant/date in step names helps restarts." | On the contrary, it makes names unstable and bloats metadata; keep runtime data in parameters/metadata. |
| "Clear names prevent race conditions." | Names help detect and diagnose them, but cannot replace transactions, data isolation, and idempotency. |

## 14. Self-Check

**Question 1.** You have two flows `flow.catalog.products` and `flow.catalog.customers`. Both contain a step named `extract`, though their bean methods differ. What is the main risk?

*Suggested answer:* The step name fails to distinguish the two tasks within the same job, which can affect metadata/restarts. Name them `catalog.products.extract` and `catalog.customers.extract`.

**Question 2.** `@Bean("customerExtractStep")` returns `new StepBuilder("catalog.customers.extract", repository)`. Which name appears in `BATCH_STEP_EXECUTION.STEP_NAME`?

*Suggested answer:* `catalog.customers.extract`, because that is the explicit step name.

**Question 3.** The products step succeeded while the customers step failed. Why shouldn't you rename the customers step right before restarting?

*Suggested answer:* The step name is part of the identifier used to look up execution state and checkpoints; renaming it can make the step appear brand-new instead of resuming the prior state.

**Question 4.** Why log `jobExecutionId` and `stepExecutionId` alongside `stepName`?

*Suggested answer:* A step name runs many times across many `JobExecution`s; the IDs pinpoint the exact execution and disambiguate parallel branch logs.

**Question 5.** Branch A takes 3 minutes and branch B takes 8 minutes. Will optimizing A alone down to 1 minute make the split finish in 6 minutes?

*Suggested answer:* No, if branch B still takes 8 minutes; the split waits for the slower branch. Measure B's critical path and bottlenecks.

## 15. Naming and Operations Checklist

- [ ] `Job` name reflects business purpose and stays stable.
- [ ] `Flow` name indicates domain/branch, not just `flow1`/`flow2`.
- [ ] `Step` name reflects domain, source, action, and is **unique within the job**.
- [ ] `@Bean` name, `Step#getName()`, `Flow#getName()`, and thread prefix are kept distinct.
- [ ] No secrets, PII, dynamic dates/tenants/run IDs inside step/flow names.
- [ ] Split diagram, flow boundaries, and join point are documented; post-processing steps are named clearly.
- [ ] Logs/traces include job name, `jobExecutionId`, `stepName`, and `stepExecutionId`.
- [ ] Dashboards use stable step names; `BATCH_STEP_EXECUTION` is reconciled against target data.
- [ ] Failure in one branch and restart after another branch completed have been tested.
- [ ] A migration plan exists before renaming any step that has already run in production.
- [ ] Data independence, transactions, thread safety, resource pools, and critical path have all been verified.

## References

- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): configuring parallel steps with split flows and `TaskExecutor`.
- [Spring Batch Reference — Controlling Step Flow](https://docs.spring.io/spring-batch/reference/step/controlling-flow.html): flow ordering, splits, transitions, end states, and restarts.
- [Spring Batch API — FlowBuilder](https://docs.spring.io/spring-batch/reference/api/org/springframework/batch/core/job/builder/FlowBuilder.html): `start`, `next`, `split`, `add`, and `build`.
- [Spring Batch Reference — Job Repository](https://docs.spring.io/spring-batch/reference/job/configuring-repository.html): batch metadata and repository access.
- [Spring Batch Reference — Advanced Metadata Usage](https://docs.spring.io/spring-batch/reference/job/advanced-meta-data.html): using metadata and distinguishing executions.
- [Spring Framework Reference — Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html): asynchronous executors and resource bounds.

**Key takeaway:** `Flow` names clarify the **orchestration graph**, `Step` names identify and recover **execution units**, and bean/thread names aid **wiring and observability**. For parallel steps, name by business responsibility, ensure uniqueness within the job, and keep names stable across runs—that is the foundation for measuring bottlenecks and restarting safely as workloads scale.
