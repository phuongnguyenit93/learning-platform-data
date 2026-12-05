# Next Step After Split

## 1. Context: Why Do You Need a Step After Parallel Branches?

In Spring Batch, **Parallel Steps** allow a job to run multiple independent `Flow`s concurrently. Yet a business job rarely ends as soon as the branches finish: after importing customers and orders from two sources, the system still needs to reconcile counts, verify consistency, and publish results. That reconciliation step must **wait for both branches of `split` to finish**.

In the **SPRING_BATCH_SCALING_OPERATIONS** module, this technique ties directly to the goal of scaling large-data workloads: utilizing resources with parallel steps, measuring real bottlenecks, keeping thread safety and transactions independent, and designing retry/restart so the consolidation step runs only when required preconditions are met.

After this lesson, you will be able to:

- Explain the **synchronization point (join)** after a `split` and the activation order of the next step.
- Write Java DSL using `FlowBuilder`, `split(TaskExecutor)`, and `.next(step)` in the Spring Batch 5.x style.
- Distinguish technically completed flows from data that is business-ready to publish.
- Explain behavior when one branch is `FAILED`/`STOPPED` while the other completes or is still running.
- Design a recoverable job: how the succeeded branch, failed branch, and post-split step behave on restart.
- Monitor `StepExecution`s, thread utilization, DB connections, and branch duration skew.

> **Core rule:** Spring Batch **waits for all flows in `split` to finish and aggregates `FlowExecutionStatus` before moving on**. With the default `.next(step)` transition, the next step is triggered when the split completes normally; if a branch causes the split status to fail, never assume the post-split step still runs.

## 2. Execution Model: Two Branches, One Join Point

Suppose an import job has this structure:

```text
                +--> importCustomers --> validateCustomers --+
                |                                            |
START -- split +                                            +--> reconcile --> publish
                |                                            |
                +--> importOrders ----> validateOrders ------+
```

Two branches execute in parallel at the **Flow** level:

- **Customer flow:** `importCustomers` then `validateCustomers`; these two steps are **sequential within the same flow**.
- **Order flow:** `importOrders` then `validateOrders`; these two steps are also **sequential within the same flow**.
- **After join:** `reconcile` is evaluated for transition only once the split's flows finish; `publish` runs after `reconcile` if transition conditions match.

```mermaid
flowchart TD
    START(["Job starts"]) --> SPLIT{{"split: TaskExecutor"}}
    SPLIT --> A1["importCustomers"]
    A1 --> A2["validateCustomers"]
    SPLIT --> B1["importOrders"]
    B1 --> B2["validateOrders"]
    A2 --> JOIN{{"join: all flows finished"}}
    B2 --> JOIN
    JOIN -->|"COMPLETED"| REC["reconcile"]
    REC --> PUB["publish"]
    JOIN -->|"FAILED / STOPPED"| NOTNEXT["Do not follow default next"]
```

**Common point of confusion:** join here is **flow state orchestration behavior**, not an SQL `JOIN`, not a developer-written thread barrier, and not an implicit data-processing step. It does not merge output records from the two branches automatically. To combine results, you must define a business `Step` such as `reconcile`/`merge`.

### Illustrative Timeline

```text
Time              t0         t1           t2           t3         t4
Flow A            [importCustomers-----][validateCustomers--]
Flow B            [importOrders------------------------][validateOrders]
Split/join         \-----------------------------------------------/
Next step                                                          [reconcile][publish]
```

Actual durations can vary. Even though Flow A finishes at `t2`, `reconcile` still waits for Flow B to finish at `t3`. A fast flow waiting for a slow flow is a **bottleneck at the join point**: duration before the next step is roughly the duration of the slowest branch plus orchestration overhead.

## 3. When Does the Post-Split Step Run?

Spring Batch determines the transition based on the split's status after **aggregating the ending statuses of all branches**. Do not infer that one branch completing is enough to let the next step begin.

| Flow A | Flow B | What Happens at Join | Default `.next(reconcile)` |
| --- | --- | --- | --- |
| `COMPLETED` | `COMPLETED` | Split completes normally | `reconcile` can run |
| `COMPLETED` | `FAILED` | Split reflects failure result | Does not follow the success `next` path |
| `FAILED` | `COMPLETED` | Split reflects failure result | Does not follow the success `next` path |
| `FAILED` early | Flow B still running | Split still handles ending of flows to aggregate | Does not reach `reconcile` yet |
| `STOPPED` or custom status | Any status | Outcome depends on status and configured transitions | Must read specific transition rules |

A flow can contain multiple steps. If `importCustomers` fails, `validateCustomers` in the same flow normally does not run on the success `next` path. The order flow may still keep processing; `split` does not turn one flow failure into an **instant cancellation command for all remaining tasks**. When proactive stopping is required, design timeouts/stops/cancellations and verify any side effects already produced.

### How Do `BatchStatus` and `ExitStatus` Differ?

- `StepExecution`'s `BatchStatus` describes the step's technical lifecycle: `STARTING`, `STARTED`, `COMPLETED`, `FAILED`, `STOPPED`, etc.
- `ExitStatus` is the result code used for branching logic, and may carry custom codes.
- `FlowExecutionStatus` represents the orchestration status of a `Flow` and is used when deciding flow/job transitions, including splits.

Do not conflate one step's `BatchStatus.COMPLETED` with the entire split being `COMPLETED`. Inspect **all branches and transition rules** before asserting the consolidation step will run.

## 4. Java DSL: Placing a Step After Split with `.next(...)`

The example below uses Spring Batch **5.x** syntax, where `JobBuilder` and `StepBuilder` receive `JobRepository` via constructor. Sample steps use a `Tasklet` returning `FINISHED` to focus on flow structure; real read/write business logic must be implemented in an actual project.

### 4.1. Building Independent Steps and Flows

```java
import org.springframework.batch.core.Job;
import org.springframework.batch.core.Step;
import org.springframework.batch.core.job.builder.FlowBuilder;
import org.springframework.batch.core.job.builder.JobBuilder;
import org.springframework.batch.core.job.flow.Flow;
import org.springframework.batch.core.job.flow.support.SimpleFlow;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.repeat.RepeatStatus;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.TaskExecutor;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
class ParallelImportJobConfiguration {

    private Step exampleStep(
            String name,
            JobRepository repository,
            PlatformTransactionManager tx) {
        return new StepBuilder(name, repository)
            .tasklet((contribution, chunkContext) -> {
                // Replace with each step's specific business logic.
                return RepeatStatus.FINISHED;
            }, tx)
            .build();
    }

    @Bean
    Step importCustomersStep(
            JobRepository repository,
            PlatformTransactionManager tx) {
        return exampleStep("importCustomers", repository, tx);
    }

    @Bean
    Step validateCustomersStep(
            JobRepository repository,
            PlatformTransactionManager tx) {
        return exampleStep("validateCustomers", repository, tx);
    }

    @Bean
    Step importOrdersStep(
            JobRepository repository,
            PlatformTransactionManager tx) {
        return exampleStep("importOrders", repository, tx);
    }

    @Bean
    Step validateOrdersStep(
            JobRepository repository,
            PlatformTransactionManager tx) {
        return exampleStep("validateOrders", repository, tx);
    }

    @Bean
    Step reconcileStep(
            JobRepository repository,
            PlatformTransactionManager tx) {
        return exampleStep("reconcile", repository, tx);
    }

    @Bean
    Step publishStep(
            JobRepository repository,
            PlatformTransactionManager tx) {
        return exampleStep("publish", repository, tx);
    }

    @Bean
    Flow customerFlow(
            @Qualifier("importCustomersStep") Step importStep,
            @Qualifier("validateCustomersStep") Step validateStep) {
        return new FlowBuilder<SimpleFlow>("customerFlow")
            .start(importStep)
            .next(validateStep)
            .build();
    }

    @Bean
    Flow orderFlow(
            @Qualifier("importOrdersStep") Step importStep,
            @Qualifier("validateOrdersStep") Step validateStep) {
        return new FlowBuilder<SimpleFlow>("orderFlow")
            .start(importStep)
            .next(validateStep)
            .build();
    }

    @Bean
    TaskExecutor splitExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(2);
        executor.setMaxPoolSize(2);
        executor.setQueueCapacity(2);
        executor.setThreadNamePrefix("parallel-flow-");
        executor.initialize();
        return executor;
    }

    @Bean
    Flow importSplitFlow(
            @Qualifier("splitExecutor") TaskExecutor executor,
            @Qualifier("customerFlow") Flow customers,
            @Qualifier("orderFlow") Flow orders) {
        return new FlowBuilder<SimpleFlow>("importSplitFlow")
            .split(executor)
            .add(customers, orders)
            .build();
    }

    @Bean
    Job importAndPublishJob(
            JobRepository repository,
            @Qualifier("importSplitFlow") Flow parallelImports,
            @Qualifier("reconcileStep") Step reconcile,
            @Qualifier("publishStep") Step publish) {
        return new JobBuilder("importAndPublishJob", repository)
            .start(parallelImports)
            .next(reconcile)
            .next(publish)
            .build() // FlowJobBuilder
            .build(); // Job
    }
}
```

### 4.2. Why Does This Meet the Requirements?

1. `customerFlow` has the chain `importCustomers -> validateCustomers`. `orderFlow` has the chain `importOrders -> validateOrders`.
2. `importSplitFlow` receives an asynchronous `TaskExecutor` and two independent flows. The two flows can run concurrently.
3. `JobBuilder.start(parallelImports)` uses the entire split flow as the job's initial state.
4. `.next(reconcile)` places `reconcile` **after the overall split outcome**, not inside either branch.
5. `.next(publish)` requires `reconcile` to finish normally before publishing on the default path.
6. The two `.build()` calls on the job reflect the `FlowJobBuilder` API corresponding to starting from a `Flow` in Spring Batch 5.x.

This is a **configurable structural example** where the `Tasklet`s are business placeholders. Running the example as-is creates fast-completing steps; to verify real data, replace each tasklet with business processing, such as chunk steps reading, processing, and writing staging tables.

### 4.3. The Executor Determines Whether Execution Is Truly Parallel

`split(...)` requires a suitable `TaskExecutor`. With `SyncTaskExecutor`, flows execute **one after another** even though the orchestration graph contains a split. A `ThreadPoolTaskExecutor` with a two-thread pool as in the example enables both flows to execute simultaneously, provided underlying resources do not block each other.

`setQueueCapacity(2)` defines task queue capacity, **not** two extra parallel threads. If there are more branches than workers, excess branches can queue up.

Spring Batch documentation confirms: every flow in a split is awaited before aggregating exit statuses and performing transitions. Never add `Thread.sleep(...)` or polling loops to "wait for both branches"; doing so is hard to recover and prone to hanging.

## 5. Equivalent XML Syntax

For applications using Spring Batch's XML namespace, `next="reconcile"` sits **on `split`**, while each flow's steps are declared inside:

```xml
<job id="importAndPublishJob">
    <split id="importSplit" task-executor="splitExecutor"
           next="reconcile">
        <flow>
            <step id="importCustomers" parent="customerImportStep"
                  next="validateCustomers"/>
            <step id="validateCustomers" parent="customerValidateStep"/>
        </flow>
        <flow>
            <step id="importOrders" parent="orderImportStep"
                  next="validateOrders"/>
            <step id="validateOrders" parent="orderValidateStep"/>
        </flow>
    </split>
    <step id="reconcile" parent="reconcileTemplate"
          next="publish"/>
    <step id="publish" parent="publishTemplate"/>
</job>
```

The beans/step templates referenced by `parent` and the executor must be declared separately. The XML here illustrates **where the transition is placed**, not a complete application configuration.

## 6. Common Mistake: Placing `.next(...)` Inside One Branch of the Split

Consider this incorrect modeling:

```text
Flow A: importCustomers -> validateCustomers -> reconcile
Flow B: importOrders -> validateOrders
```

Here `reconcile` belongs to **Flow A**, so it can start immediately after `validateCustomers` even if Flow B has not finished importing/validating orders. If `reconcile` requires data from both A and B, the results can be incomplete or wrong.

Model it like this instead:

```text
Flow A: importCustomers -> validateCustomers
Flow B: importOrders -> validateOrders
             |
             v
      SPLIT JOIN
             |
             v
        reconcile
```

### A `FlowBuilder` Limitation You Should Know

Avoid writing a long chain and attaching `split` in the middle of a state chain without separating flows cleanly:

```java
// Avoid attaching split directly after a next() chain like this:
new FlowBuilder<SimpleFlow>("complexFlow")
    .start(precheckStep)
    .next(loadConfigStep)
    .split(executor)
    .add(customerFlow, orderFlow)
    .build();
```

`FlowBuilder.SplitBuilder` notes this chaining pattern as an **unsupported** configuration. The solution is to build the split as an independent flow and wire it from the parent flow:

```java
Flow parallel = new FlowBuilder<SimpleFlow>("parallel")
    .split(executor)
    .add(customerFlow, orderFlow)
    .build();

Flow pipeline = new FlowBuilder<SimpleFlow>("pipeline")
    .start(precheckStep)
    .next(loadConfigStep)
    .next(parallel)
    .next(reconcileStep)
    .build();
```

When using local variables like `precheckStep` and `loadConfigStep`, the `Step` beans must be injected properly into the configuration method; the snippet above only illustrates flow composition. This design also makes the job's DAG easier to read.

## 7. If One Branch Fails, What Happens to the Next Step?

Suppose:

- `customerFlow` consists of `importCustomers` and `validateCustomers`, and completes.
- `orderFlow` runs `importOrders` successfully, but `validateOrders` fails.

Typical sequence:

1. Split launches two branches. The customer branch finishes and has `StepExecution`s in status `COMPLETED`.
2. The order branch encounters an error at `validateOrders`, with status `FAILED`.
3. The job **waits for the flows to finish and aggregates the split's status**. The overall outcome reflects failure.
4. `reconcile` and `publish` **do not run via the normal `.next(...)` transition**.
5. The job can finish as `FAILED`, allowing operations to resolve the error and restart from metadata.

**Do not force `reconcile` to run by ignoring failure** if it is the final data-publishing step. Technical status is only one layer of checks: you may also need business conditions like "both datasets belong to closing period X" and "no records are missing foreign keys".

### Conditional Branching After Split

When multiple outcomes need handling, the Java DSL can declare transitions from the split result. The example below routes `COMPLETED` to `reconcile` and `FAILED` to an error-reporting step:

```java
Job job = new JobBuilder("importWithErrorReport", repository)
    .start(importSplitFlow)
        .on("COMPLETED").to(reconcileStep)
    .from(importSplitFlow)
        .on("FAILED").to(reportFailureStep)
    .end()
    .build();
```

This is a **branching rule diagram**. If `reportFailureStep` completes, the job may end in a state other than "failed job eligible for restart"; when you want the job to remain failed so operations can rerun it, design a `.fail()` transition or an appropriate stop/restart mechanism. Never use `.end()` merely to hide a branch failure.

When using multiple transitions, test custom statuses and `STOPPED`/`UNKNOWN` paths. Simple `.next(...)` is usually enough for the happy path; when requirements get complex, design explicit transitions and test each status.

## 8. Does the Post-Split Step Share a "Common Transaction" with the Branches?

**No.** Join is an orchestration boundary, not a distributed transaction or a single transaction spanning all branches.

Example:

- `importCustomers` committed 10,000 rows into `staging_customers`.
- `importOrders` committed 40,000 rows into `staging_orders`.
- Post-join `reconcile` detects 20 unmatched orders without corresponding customers and ends `FAILED`.

Even though `reconcile` failed, transactions already committed in both branches **are not bulk-rolled back**. If the job is restarted, ensure both staging sources remain properly identified by identifying job parameters and that write logic can be safely repeated.

Practical designs should:

1. Have each branch write to staging with a **job-run key** or deterministic business key to avoid colliding with other runs.
2. Have the post-split step read only data marked as finalized/complete for that exact run.
3. Have `reconcile` check invariants: total record counts, foreign keys, fingerprints/checksums, or watermarks.
4. Have `publish` move data from staging to user-facing tables consistently, e.g., in a single transaction flipping a publish flag or performing a database-appropriate table swap.
5. On failure, provide a mechanism to fix and re-run from checkpoints without duplicating side effects or half-publishing.

Finding an output file from branch A and another from branch B on the filesystem does **not** mean they are complete. The post-split step must verify step statuses and data integrity before consuming those files.

## 9. Restart: Which Steps Re-Run?

Suppose the first run ends like this:

| Step | First Run Status |
| --- | --- |
| `importCustomers` | `COMPLETED` |
| `validateCustomers` | `COMPLETED` |
| `importOrders` | `COMPLETED` |
| `validateOrders` | `FAILED` |
| `reconcile` | Not yet run |
| `publish` | Not yet run |

When re-running the **same `JobInstance`** with `JobRepository` metadata intact, standard restart mechanics can **skip already-completed steps** and re-run only the failed step plus subsequent steps once transition conditions are satisfied. With default configuration, once `validateOrders` succeeds on rerun, the split can proceed to `reconcile` and `publish`.

Keep these important exceptions in mind:

- `allowStartIfComplete(true)` causes a completed step to re-run on restart; examine side effects carefully when using this option.
- `startLimit`, job restart policies, identifying parameters, and flow transitions affect rerun eligibility.
- A flow can have different `StepExecution`s across `JobExecution`s of the same `JobInstance`; do not identify overall progress solely by the latest execution ID.
- When a step partially processed data and committed several chunks, the reader/writer must implement checkpointing/idempotency properly to prevent missing or duplicate records.
- If you add/remove steps or rename flows/steps while a failed job awaits restart, old metadata may no longer match; keep flow definitions stable for recoverable jobs.

### When the Post-Split Step Fails

Suppose **both branches are `COMPLETED`** yet `reconcile` fails midway. On restart, completed branches **are usually skipped by default**, while `reconcile` re-runs if restart policy allows. This avoids re-importing all data just to reconcile, but requires staging data to be retained long enough and not overwritten by other jobs.

**Do not equate "flow completed" with "all side effects happened exactly once".** `JobRepository` tracks technical execution status; business correctness requires database constraints/transactions and verifying actual target data.

## 10. Thread Safety: Multiple Flows vs. Multiple Threads in One Step

Parallel steps distribute **multiple distinct `StepExecution`s** across an executor. A multi-threaded step distributes **chunks of the same step** across multiple threads. The two models have different state-sharing requirements:

| Attribute | Parallel steps (`split`) | Multi-threaded step |
| --- | --- | --- |
| Concurrent execution unit | Different flows/steps | Chunks of the same step |
| Number of `StepExecution`s | Separate per executed step | One `StepExecution` may span multiple worker threads |
| Reader/writer | Can isolate beans and resources per step | Multiple threads may share reader/writer in one step |
| Synchronization point | Join after split, before next step | Chunk transactions, step completion |
| Ordering | No guarantee which branch finishes first | No guarantee which chunk finishes first |
| Best suited for | Relatively independent business phases | Homogeneous chunk processing with concurrency-safe components |

Even though steps reside in different flows, bugs can still occur if:

- Two steps invoke a singleton bean holding non-thread-safe mutable state.
- Two writers open the same file or update the same summary DB row.
- One branch deletes staging data while the other still needs to read it.
- `JobExecutionContext` is used as a shared mutable map across flows without clear update rules.
- Steps share unsafe connections/cursors or exhaust the connection pool.

`@StepScope` helps separate reader/writer instances per `StepExecution` when appropriate; nevertheless, you must still design independent resources and output targets. When two steps intentionally share data, rely on business keys, checkpoints, and proper transactions rather than nondeterministic executor scheduling order.

## 11. Measuring Bottlenecks of the Split and Downstream Steps

Assuming each branch runs independently under ideal conditions:

\[
T_{\text{split}} \approx \max(T_A, T_B) + T_{\text{overhead}},
\]

where `T_A`, `T_B` are each flow's runtime and `T_{\text{overhead}}` is coordination/wait cost. If A takes 2 minutes and B takes 7 minutes, the split takes nearly 7 minutes rather than 2 minutes; then `reconcile` takes another 3 minutes, totaling roughly 10 minutes plus overhead before `publish`.

This is only an **approximation**: shared resource contention can slow both branches down when run concurrently, and the thread pool may lack capacity for full parallelism.

### Operational Metrics to Watch

| Metric | How to Read It | Action to Take |
| --- | --- | --- |
| Step start/end timestamps | Which flow is on the critical path? | Optimize the longest branch |
| Wait time from fast flow to join | Are resources sitting idle while waiting? | Consider rebalancing load or partitioning the slow branch |
| Active threads and executor queue | Are there enough threads for the flows? | Size the pool appropriately, avoid deep queues |
| CPU, heap, I/O, network | Is parallel execution contending on resources? | Reduce concurrency or isolate resources |
| DB connection/lock waits | Is one branch slowing down the other? | Tune pool, indexes, and transactions |
| Read/write/skip/rollback counts | Are steps failing or processing skewed data? | Inspect each `StepExecution` |
| Duration of `reconcile`/`publish` | Is there a new sequential bottleneck after join? | Optimize the aggregation step and publishing mechanism |

Useful experiments:

1. Measure each flow running individually on the same representative dataset.
2. Run both flows in the split with a two-thread pool and measure total duration.
3. Compare each branch's duration: if both get much slower in parallel, check DB/CPU/I/O contention.
4. If one branch is several times longer than the other, consider partitioning just the long branch if the data is partitionable and per-partition restart is desired.
5. Measure post-split step duration; speeding up the branches helps little if `reconcile` dominates total job time.
6. Cross-check final data against business keys; never treat high speed as proof of correctness.

### Inspecting `StepExecution` in JobRepository

```sql
SELECT
    STEP_EXECUTION_ID,
    STEP_NAME,
    JOB_EXECUTION_ID,
    STATUS,
    EXIT_CODE,
    START_TIME,
    END_TIME,
    READ_COUNT,
    WRITE_COUNT,
    COMMIT_COUNT,
    ROLLBACK_COUNT
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = ?
ORDER BY START_TIME, STEP_EXECUTION_ID;
```

The output lets you verify whether steps from different flows have overlapping execution windows, which branch took longest, and that `reconcile` started **after** the branches finished. In a `FlowJob`, the `split` state itself is an orchestration state; do not expect a separate `StepExecution` row named `split` unless the design wraps it in a `FlowStep`.

## 12. Practices to Avoid

| Misconception / Practice | Problem | Correct Approach |
| --- | --- | --- |
| Placing `reconcile` at the end of branch A | Can run before branch B finishes | Place `.next(reconcile)` **after the split flow** |
| Using `SyncTaskExecutor` while expecting parallelism | Executor runs synchronously | Use an asynchronous executor and verify actual threads |
| Using `Thread.sleep` to wait for the other branch | Disconnected from metadata/job status, prone to hangs | Rely on Spring Batch's join and transitions |
| Treating one step's `COMPLETED` as split success | Another branch may have failed | Check aggregated status and all `StepExecution`s |
| Assuming one branch failure rolls back all branches | No split-wide transaction exists | Design staging, idempotency, and reconciliation |
| Raising pool size from 2 to 16 when only 2 flows exist | Does not create 14 useful extra flows | Measure real concurrency and critical path |
| Sharing a stateful writer across flows | Race conditions and write collisions/duplicates | Isolate resources/scopes or design thread-safely |
| Renaming a step after a job failure and then restarting | Metadata may no longer match | Keep job/step/flow identifiers stable |
| Letting `publish` run just because neither flow threw an exception | Data can still violate business rules | Require `reconcile` to verify invariants |

## 13. Case Study Exercise

**Problem:** A daily revenue report job needs two sources: `loadPayments` from the payment gateway and `loadRefunds` from the refund system. Both sources are independent, each with a validation step. Afterward `buildDailyRevenue` computes net revenue and `publishReport` publishes the report.

Tasks:

1. Draw the flow with two parallel branches, each having `load -> validate`. Place `buildDailyRevenue` **after the split**, and `publishReport` after build.
2. Write the Java DSL configuration using `FlowBuilder`, `split(TaskExecutor)`, and `.next(...)`; choose a pool with at least two workers if resources permit.
3. Create test data so `validateRefunds` fails after `validatePayments` completes; confirm `buildDailyRevenue` **does not run** along the default success path.
4. Keep one branch running long after the other branch fails; observe when the job aggregates statuses.
5. Fix the error and restart the **same `JobInstance`**; identify which steps re-run under the active restart policy.
6. Inject a failure in `buildDailyRevenue` after both branches are `COMPLETED`; verify staging data remains intact to re-run the consolidation step.
7. Run sequentially and with split; compare per-flow times, total job duration, connection waits, and publish throughput.

**Self-check questions:**

- Why can't the post-split step start immediately when the fastest flow finishes?
- How does `.next(reconcile)` placed **inside** flow A differ from `.next(reconcile)` placed **after** `importSplitFlow`?
- When one branch is `FAILED`, is the other branch automatically rolled back?
- If both flows are `COMPLETED` yet `reconcile` fails, what typically happens on restart?
- Why does `@StepScope` isolate state per step without resolving conflicts from writing to the same table or file?
- With two flows, does increasing the thread pool from 2 to 20 necessarily increase throughput?
- When data must be published atomically and in order, is `split`'s join alone sufficient?

## 14. References

- [Spring Batch 5.2 — Scaling and Parallel Processing: Parallel Steps](https://docs.spring.io/spring-batch/reference/5.2/scalability.html).
- [Spring Batch 5.2 — Controlling Step Flow: Split Flows](https://docs.spring.io/spring-batch/reference/5.2/step/controlling-flow.html).
- [Spring Batch — FlowBuilder.SplitBuilder Java API](https://docs.spring.io/spring-batch/docs/current/api/org/springframework/batch/core/job/builder/FlowBuilder.SplitBuilder.html).
- [Spring Batch — Job Flow](https://docs.spring.io/spring-batch/reference/step/controlling-flow.html).

**Key takeaway:** `split` lets independent flows run in parallel; Spring Batch **waits for all flows to finish and aggregates their statuses** before deciding the next transition. Placing `.next(step)` **after the split** establishes an explicit join point for verification/merging/publishing. The join alone does not guarantee data correctness or cross-branch rollback; combine transactions, `JobRepository`, restart handling, idempotency, and real measurements to choose the right architecture for your workload.
