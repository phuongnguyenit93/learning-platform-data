# Aggregating Flow Exit Statuses in Spring Batch Parallel Steps

When a Spring Batch job runs multiple flows in parallel, one flow may complete, another may fail, and a third may stop. **The job decides whether to proceed, fail, or allow a restart based on the aggregated status of the flows**, not merely on the status of whichever flow finished last.

In the **Parallel Steps** chapter of the `SPRING_BATCH_SCALING_OPERATIONS` module, this topic is foundational for scaling large-data workloads using independent processing branches, tracking bottlenecks, and safely operating retries/restarts. This lesson explains Spring Batch's status layers, how `split` aggregates `FlowExecutionStatus`, how to design failure routing, and how to verify results in `JobRepository`. Examples use the Spring Batch **5.x** API.

## 1. Context: Multiple Flows Running in Parallel, Yet One Job Outcome

Suppose a transaction aggregation job has two independent branches:

- `validationFlow` validates data quality and prepares validation results.
- `exportFlow` exports the finalized dataset for the same `runId` to a destination.

Only after both branches complete does the job run `publishStep` to publish the results. This model is valid **only when the two branches do not depend on each other's incomplete output**. If export needs data produced by validation, those two branches must run sequentially or be redesigned.

```mermaid
flowchart TD
    J["Job: billingJob"] --> S["Split: run flows in parallel"]
    S --> V["validationFlow: validationStep"]
    S --> E["exportFlow: exportStep"]
    V --> A["Collect FlowExecution statuses"]
    E --> A
    A --> G{"Aggregate split status"}
    G -- COMPLETED --> P["publishStep"]
    G -- FAILED --> F["Job fails / handle failed branch"]
    G -- STOPPED --> T["Job stops / await restart"]
    P --> C["Job completes"]
```

**The synchronization point** sits at the end of `split`. Spring Batch uses a `TaskExecutor` to execute the flows, **waiting for all flows in the split to finish before aggregating statuses and deciding the next transition**. If one flow fails, that does not automatically mean the remaining flows are canceled immediately. Consequently, one branch may have already committed successfully even though the overall job ends as `FAILED`.

## 2. Distinguishing Three Often-Confused Status Types

In Spring Batch, the word "status" appears at three important layers:

| Status Type | Belongs To | Examples | Purpose |
| --- | --- | --- | --- |
| `BatchStatus` | `JobExecution`, `StepExecution` | `COMPLETED`, `FAILED`, `STOPPED` | Framework-managed execution status used for metadata and restarts |
| `ExitStatus` | `JobExecution`, `StepExecution` | `COMPLETED`, `FAILED`, `COMPLETED WITH SKIPS` | Exit code and description; drives conditional navigation |
| `FlowExecutionStatus` | `FlowExecution` | `COMPLETED`, `FAILED`, `STOPPED`, or custom code | Outcome of a flow and the value used to control transitions between states |

### 2.1. BatchStatus

`BatchStatus` is an operational status enum containing values such as `STARTING`, `STARTED`, `COMPLETED`, `FAILED`, `STOPPING`, `STOPPED`, `ABANDONED`, and `UNKNOWN`. For example, a `StepExecution` gets `BatchStatus.FAILED` when step execution fails.

### 2.2. ExitStatus

`ExitStatus` is a value object with an `exitCode` and `exitDescription`. The same step can carry:

```text
BatchStatus = COMPLETED
ExitStatus  = COMPLETED WITH SKIPS
```

This can happen when a step finishes processing but a listener reports skipped records. `.on("...")` expressions in a flow match the **exit code**, not `BatchStatus` directly. By default the two statuses usually correspond, though you can customize the exit code via a listener or transition definitions.

### 2.3. FlowExecutionStatus

`FlowExecutionStatus` is the result of a `Flow` when it reaches its end state. Common constants are:

```java
FlowExecutionStatus.COMPLETED
FlowExecutionStatus.FAILED
FlowExecutionStatus.STOPPED
FlowExecutionStatus.UNKNOWN
```

It can also carry a custom string, such as `new FlowExecutionStatus("COMPLETED WITH SKIPS")`. The flow-level value is used to evaluate which branch to take next and allows `split` to combine results from multiple branches.

**Do not assume** that `JobExecution.getExitStatus()` is an exact copy of a `StepExecution.getExitStatus()` or of a `FlowExecutionStatus`: the final job outcome also depends on the flow definition, transitions, and stop/end policies.

## 3. How Does Split Aggregate FlowExecutionStatus?

In a standard Spring Batch 5.x configuration, `SplitState` uses `MaxValueFlowExecutionAggregator`. This aggregator receives a collection of `FlowExecution`s and **picks the highest-precedence status** according to `FlowExecutionStatus` comparison order.

```text
FlowExecution(validationFlow, COMPLETED)
FlowExecution(exportFlow,     FAILED)
                |
                v
MaxValueFlowExecutionAggregator
                |
                v
FlowExecutionStatus.FAILED
```

For standard statuses, you can remember the results below:

| Flow A | Flow B | Typical Aggregated Result | Operational Meaning |
| --- | --- | --- | --- |
| `COMPLETED` | `COMPLETED` | `COMPLETED` | Branches completed successfully |
| `COMPLETED` | `FAILED` | `FAILED` | Split must not be treated as successful |
| `FAILED` | `FAILED` | `FAILED` | Errors occurred in both branches |
| `COMPLETED` | `STOPPED` | `STOPPED` | A branch stopped before completion |
| `FAILED` | `STOPPED` | `FAILED` | Failure status takes higher precedence than stopped |

The table above covers **standard statuses**, not every custom string. `FlowExecutionStatus` has its own comparison rules; if a flow uses codes like `CUSTOM_WARNING`, `COMPLETED WITH SKIPS`, or `FAILED_RETRYABLE`, verify exactly how they rank in the Spring Batch version you are using. Do not assume that "any string containing SUCCESS always wins" or that custom codes are ignored.

### 3.1. Direct Example with the Aggregator

To understand the aggregation rule without booting an entire job:

```java
import java.util.List;

import org.springframework.batch.core.job.flow.FlowExecution;
import org.springframework.batch.core.job.flow.FlowExecutionStatus;
import org.springframework.batch.core.job.flow.support.state.MaxValueFlowExecutionAggregator;

public class SplitStatusExample {
    public static void main(String[] args) {
        List<FlowExecution> executions = List.of(
                new FlowExecution(
                        "validationFlow", FlowExecutionStatus.COMPLETED),
                new FlowExecution(
                        "exportFlow", FlowExecutionStatus.FAILED));

        FlowExecutionStatus result =
                new MaxValueFlowExecutionAggregator().aggregate(executions);

        System.out.println(result.getName()); // FAILED
    }
}
```

**Scope note:** this is a direct example of the status aggregator and does not simulate DB transactions or `JobExecution`. In a real job, flows execute under `JobRepository` and can contain multiple steps with their own transitions.

### 3.2. Split Aggregation vs. Partition Aggregation

Both concepts share the word "aggregate", but operate at different layers:

- **Parallel steps:** aggregates `FlowExecutionStatus` across flows inside `split` via `FlowExecutionAggregator`.
- **Partitioning:** the manager step aggregates `StepExecution` information from worker partitions (e.g., `DefaultStepExecutionAggregator`), including statuses and processing counters.

Do not use partition read/write count aggregation to infer `split` routing outcomes directly. They serve two different scaling models.

## 4. Configuring Parallel Steps in Java in Spring Batch 5.x

The example below defines two flows running on a two-thread executor and a step that runs only after the synchronization point. The business logic sections are placeholders for real validation and export work.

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
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
public class BillingParallelJobConfig {

    @Bean
    public Step validationStep(
            JobRepository repository,
            PlatformTransactionManager transactionManager) {
        return new StepBuilder("validationStep", repository)
                .tasklet((contribution, context) -> {
                    // Perform validation on the finalized snapshot.
                    return RepeatStatus.FINISHED;
                }, transactionManager)
                .build();
    }

    @Bean
    public Step exportStep(
            JobRepository repository,
            PlatformTransactionManager transactionManager) {
        return new StepBuilder("exportStep", repository)
                .tasklet((contribution, context) -> {
                    // Export data independently of validationFlow.
                    return RepeatStatus.FINISHED;
                }, transactionManager)
                .build();
    }

    @Bean
    public Step publishStep(
            JobRepository repository,
            PlatformTransactionManager transactionManager) {
        return new StepBuilder("publishStep", repository)
                .tasklet((contribution, context) -> {
                    // Only publish results after the split succeeds.
                    return RepeatStatus.FINISHED;
                }, transactionManager)
                .build();
    }

    @Bean
    public Flow validationFlow(
            @Qualifier("validationStep") Step validationStep) {
        return new FlowBuilder<SimpleFlow>("validationFlow")
                .start(validationStep)
                .build();
    }

    @Bean
    public Flow exportFlow(@Qualifier("exportStep") Step exportStep) {
        return new FlowBuilder<SimpleFlow>("exportFlow")
                .start(exportStep)
                .build();
    }

    @Bean
    public ThreadPoolTaskExecutor splitTaskExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(2);
        executor.setMaxPoolSize(2);
        executor.setQueueCapacity(2);
        executor.setThreadNamePrefix("billing-flow-");
        return executor;
    }

    @Bean
    public Job billingJob(
            JobRepository repository,
            @Qualifier("validationFlow") Flow validationFlow,
            @Qualifier("exportFlow") Flow exportFlow,
            @Qualifier("publishStep") Step publishStep,
            @Qualifier("splitTaskExecutor") ThreadPoolTaskExecutor executor) {
        return new JobBuilder("billingJob", repository)
                .start(validationFlow)
                .split(executor)
                .add(exportFlow)
                .next(publishStep)
                .end()
                .build();
    }
}
```

**Points to note:**

1. `validationStep` and `exportStep` have distinct names, independent logic, and do not share a stateful reader/writer targeting the same output file.
2. `.split(executor).add(exportFlow)` places both flows at a split branch point; `TaskExecutor` enables concurrent execution. If `SyncTaskExecutor` is used, flows run one after another despite using the split construct.
3. `.next(publishStep)` schedules the publish step after the split returns a successful outcome along the normal path. If a branch fails, flow transitions determine whether publishing can occur.
4. `.end()` in the example **closes the builder's flow declaration**. That differs from configuring a **forced completion transition** via `.on("FAILED").end()`.
5. `.build()` constructs the job; it does not run it. The application needs `JobRepository`, `PlatformTransactionManager`, and a job launch mechanism.

If a flow must run multiple steps **sequentially within that branch**, define `.start(stepA).next(stepB).build()` inside its own `FlowBuilder`. Do not turn two steps with a data dependency into two parallel flows.

## 5. Testing Three Operational Scenarios

### 5.1. Both Flows Complete

```text
validationStep  COMPLETED
exportStep      COMPLETED
-------------------------
split           COMPLETED
publishStep     COMPLETED
job             COMPLETED
```

Because the split succeeded, the job proceeds to `publishStep`. This is the baseline case to verify the graph is wired properly.

### 5.2. One Flow Fails, the Other Completes

To reproduce this in a demo environment, you can temporarily have `validationStep` throw an exception:

```java
.tasklet((contribution, context) -> {
    throw new IllegalStateException("Validation failed for demo");
}, transactionManager)
```

Then you may observe:

```text
validationStep  FAILED
exportStep      COMPLETED
-------------------------
split           FAILED
publishStep     not executed on the success path
job             FAILED
```

**Export may still have written data successfully.** A failure in `validationFlow` does not automatically roll back `exportFlow`'s transactions. Transactions within each step/flow are independent; `split` does not open a single overarching transaction wrapping both branches.

Do not rely on `publishStep` assuming all earlier changes can roll back together. If atomic publication is required, write temporary outputs keyed by `runId` and flip status to "published" only after all conditions are verified.

### 5.3. One Flow Stops (STOPPED)

A flow can enter `STOPPED` due to a controlled stop request or a transition defined to wait for restart. With standard codes, if the other branch is `COMPLETED`, the split status becomes `STOPPED`.

```text
validationFlow  COMPLETED
exportFlow      STOPPED
-----------------------
split           STOPPED
job             STOPPED (with appropriate stop handling)
```

Stop status and restart conditions depend on state transitions and job configuration. Do not treat `STOPPED` as a permanent error identical to `FAILED`, and do not manually alter job metadata to "force continuation".

## 6. Why Can Custom Exit Codes Produce Unexpected Results?

Inside a step, `StepExecutionListener.afterStep(...)` can return an `ExitStatus` carrying a business code. For instance, if a step completes with skipped records, we might want to signal a special status:

```java
import org.springframework.batch.core.ExitStatus;
import org.springframework.batch.core.StepExecution;
import org.springframework.batch.core.StepExecutionListener;

public class SkipReportingListener implements StepExecutionListener {

    @Override
    public ExitStatus afterStep(StepExecution execution) {
        if (execution.getStatus().isUnsuccessful()) {
            return null; // Keep the existing failure status.
        }
        if (execution.getSkipCount() > 0) {
            return new ExitStatus("COMPLETED WITH SKIPS");
        }
        return null;
    }
}
```

Attach the listener to the step via `.listener(new SkipReportingListener())` in `StepBuilder`. A listener can cause the exit code to differ from `BatchStatus`; in a flow without explicit custom routing, the step's exit code can become the flow's end status and affect the split.

Three codes to recognize:

| Code | Purpose | Considerations When Combining Outcomes |
| --- | --- | --- |
| `COMPLETED` | Completed with no extra notes | Standard status |
| `COMPLETED WITH SKIPS` | Completed, but some records were skipped | Ends with `COMPLETED` prefix by convention, yet is not equivalent to "zero data errors" |
| `FAILED_VALIDATION` | Business validation failed | Carries the `FAILED` prefix; corresponding transitions must be designed |
| `WARNING` | Custom business warning | Not evaluated at the same level as `COMPLETED` by default; verify comparison rules |

`FlowExecutionStatus` implements `compareTo(...)` to order precedence. **Custom codes can skew aggregated outcomes in unintuitive ways.** When designing custom exit codes:

1. Explicitly specify which codes represent success, warning, failure, and stop.
2. Prefer prefix conventions like `COMPLETED`, `FAILED`, and `STOPPED` when you want to preserve corresponding routing behavior; verify actual results on the version in use.
3. Use specific transition patterns such as `"COMPLETED*"` or `"FAILED*"` where extended codes must be matched; `.on("COMPLETED")` is a different pattern from `.on("COMPLETED*")`.
4. Test combinations where the two flows finish with different statuses; never test each flow in isolation and assume `split` will infer "business intent" on its own.

**Do not confuse the two comparison orders:** `ExitStatus.and(...)` has rules for combining `ExitStatus` exit codes, whereas `MaxValueFlowExecutionAggregator` compares `FlowExecutionStatus`. Their names and purposes are close, yet they are not the same API.

## 7. Defining Job Termination: end, fail, and stop

In flow control, after a state returns its outcome, transitions can do the following:

| Declared Action | Primary Effect | Restart Consequence |
| --- | --- | --- |
| `.to(nextStep)` | Proceeds to the next step | Depends on final job outcome |
| `.end()` on a conditional branch | Ends the job as `COMPLETED` even if a step previously failed | Completed `JobInstance` normally cannot be restarted |
| `.fail()` | Ends the job as `FAILED` | Allows restart if job config/state permits |
| `.stopAndRestart(...)` | Stops and records the state to restart from | `STOPPED`, restarts at the designated state |

Each transition above must be used **in the right builder context**. For example, `.on("FAILED").end()` expresses an intentional decision to **treat the failure branch as successful completion** at the job level; it does not turn a failed `StepExecution` into `COMPLETED`. That can be useful when the business tolerates non-critical failures, but is very dangerous if used accidentally in a job requiring both flows to succeed.

When publishing is allowed only if both flows succeed, set a clear policy:

- `FAILED` or `FAILED*`: mark the job failed, retain metadata for restart, and alert operations.
- `STOPPED`: preserve stopped status so an operator or scheduler can decide when to restart.
- `COMPLETED` (and explicitly defined success codes): only then permit the publish step to run.

If certain warnings are acceptable, separate **publish eligibility criteria** from **warning reporting policy**. A publish step might succeed while monitoring still needs visibility into skipped records or degraded data quality.

## 8. Custom Routing Pattern Based on Split Outcome

You can declare the split as a standalone `Flow` and then apply conditional branching from that flow. The goal is to establish a single decision point determining whether the job publishes, records failure, or stops.

```mermaid
flowchart TD
    A["splitFlow"] --> B{"Aggregated FlowExecutionStatus"}
    B -- "COMPLETED*" --> C["publishStep"]
    B -- "FAILED*" --> D["Fail job, retain restart metadata"]
    B -- "STOPPED*" --> E["Stop job"]
    B -- "Other codes" --> F["Custom policy or fail safely"]
```

In Spring Batch Java DSL, `.on("...")` transitions match the preceding state's exit code and support `*` and `?` wildcards. If a job defines conditional routing, **every possible status must have an appropriate matching path**; a missing transition can cause the job to fail because no matching branch is found.

For special business codes, write a requirements table before writing the builder:

| Split Status | Run Publish? | Desired Job Outcome | Operational Action |
| --- | --- | --- | --- |
| `COMPLETED` | Yes | `COMPLETED` after publish | Record metrics |
| `COMPLETED WITH SKIPS` | Depends on quality SLA | `COMPLETED` or extra verification route | Log skip count, alert if needed |
| `FAILED` | No | `FAILED` | Inspect failed branch and restart |
| `STOPPED` | No | `STOPPED` | Resume when ready |
| Unrecognized code | Not by default | Custom handling / report error | Check classification rules |

Avoid using a catch-all `.on("*").end()` to handle every situation: it can mark the job `COMPLETED` even when one flow failed, causing schedulers to skip work that needs restarting.

## 9. Final Status Is Not Determined by Flow Completion Order

Example:

```text
00:00 validationFlow starts
00:00 exportFlow starts
00:15 validationFlow FAILED
00:45 exportFlow COMPLETED
00:45 split finishes waiting and aggregates -> FAILED
```

`exportFlow` finishes later, yet the split result **does not become `COMPLETED` just because it was the last flow to log**. The aggregator evaluates all outcomes inside the split.

If an error occurs that is **not a normal exit status** (such as the executor rejecting a task, thread interruption, or infrastructure failure during task join), execution may follow an exception path rather than normal status aggregation. Inspect the actual `JobExecution` and exception; do not assume every error turns into a custom code in the aggregation table.

## 10. Tracking in JobRepository and Logs

Spring Batch records job/step metadata in standard tables:

- `BATCH_JOB_EXECUTION`: `STATUS`, `EXIT_CODE`, `EXIT_MESSAGE`, and job start/end timestamps.
- `BATCH_STEP_EXECUTION`: status and exit code of each step, plus read/write/skip counts, timestamps, and error details.
- `BATCH_STEP_EXECUTION_CONTEXT`: checkpoint data associated with each step execution.

**A `FlowExecution` does not correspond by default to a separate row in `BATCH_STEP_EXECUTION`.** To identify which branch failed, combine the step/flow names in the job definition with the step metadata belonging to that branch and logs carrying a correlation ID.

Example query for metadata by `JobExecution`:

```sql
SELECT STEP_EXECUTION_ID,
       STEP_NAME,
       STATUS,
       EXIT_CODE,
       EXIT_MESSAGE,
       START_TIME,
       END_TIME
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = :jobExecutionId
ORDER BY START_TIME, STEP_EXECUTION_ID;
```

Reading the final job status:

```sql
SELECT JOB_EXECUTION_ID,
       STATUS,
       EXIT_CODE,
       EXIT_MESSAGE,
       START_TIME,
       END_TIME
FROM BATCH_JOB_EXECUTION
WHERE JOB_EXECUTION_ID = :jobExecutionId;
```

Sample output:

```text
Step execution:
  validationStep  STATUS=FAILED     EXIT_CODE=FAILED
  exportStep      STATUS=COMPLETED  EXIT_CODE=COMPLETED

Job execution:
  billingJob      STATUS=FAILED     EXIT_CODE=FAILED
```

Log `jobExecutionId`, `stepExecutionId`, `flowName` (placed into MDC if needed), `exitCode`, and the root exception. Operational alerts should identify **the failing branch and step** along with data context, not just a generic "split failed" message.

## 11. Restarting When Only One Branch Fails

Parallel steps split branches into separate step executions. When restarting the **same `JobInstance`** with matching identifying job parameters, Spring Batch generally **skips already `COMPLETED` steps** and re-runs unfinished parts, depending on the graph and each step's policy.

An illustrative sequence:

| Stage | validationStep | exportStep | publishStep |
| --- | --- | --- | --- |
| Run 1 | `FAILED` | `COMPLETED` | Not yet run |
| Fix source error | Eligible to re-run | Does not need re-export by default | Not yet run |
| Restart same `JobInstance` | `COMPLETED` | Usually skipped | Runs after split succeeds |

Consistency points to maintain:

1. Keep **step and flow names** stable in the job graph across restarts; renaming a step affects looking up the prior `StepExecution`.
2. Keep the same data snapshot/cutoff or durable input so the re-run flow does not accidentally read a different dataset.
3. Avoid casually setting `allowStartIfComplete(true)` on steps with side effects; that option forces even completed steps to re-run.
4. Design external side effects to be **idempotent** (using business keys, an outbox, or temporary output locations tagged by `runId`).
5. If the job's final status was forced to `COMPLETED` via `.end()` on a failure path, restarting the same `JobInstance` will not behave like a `FAILED` run.

**Split does not perform a "global rollback".** If `exportFlow` already uploaded a file to object storage and `validationFlow` then fails, retrying does not automatically delete that file. Use temporary paths scoped by `runId`, and publish the manifest/pointer only after all branches succeed and outputs are verified.

## 12. Common Design Mistakes

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Job reports `COMPLETED` despite a `FAILED` step | Transition forces `.end()` on failure path | Review `FAILED*`, `STOPPED*`, wildcard routes, and restart requirements |
| One branch fails yet the other finishes writing | Split waits for all flows, with no shared transaction | Use staging and conditional publish; ensure idempotency |
| `publishStep` runs before data is ready | Flows are not independent or flow control is broken | Define proper dependencies and post-split barrier |
| Custom `WARNING` code causes unexpected split result | Custom `FlowExecutionStatus` precedence was not tested | Test `compareTo`/aggregator and define clear patterns |
| Job is slow despite two flows | Synchronous executor, thread starvation, or DB contention | Inspect `TaskExecutor`, per-step durations, and DB |
| No "flow row" visible in `BATCH_STEP_EXECUTION` | Metadata is stored per job/step, with no separate flow table by default | Rely on job graph, step names, and logs |
| Restart reruns output and causes duplicates | Completed step configured to re-run or non-idempotent side effects | Check `allowStartIfComplete`, step names, and outbox |
| Routing failure on `COMPLETED WITH SKIPS` | Only `.on("COMPLETED")` declared | Consider `COMPLETED*` or a dedicated route for extended codes |

## 13. Measuring Performance While Preserving Correctness

Parallel steps help when independent branches are heavy enough to outweigh thread/flow orchestration overhead. Increasing branch count also increases pressure on the DB, connection pool, filesystem, network, and downstream services.

To evaluate:

1. Measure each flow's duration, total job duration, and wait time at the split synchronization point. Jobs are usually bounded by the slowest branch plus overhead rather than the simple sum of flow times.
2. Compare `SyncTaskExecutor` or a sequential setup against an asynchronous executor on the same dataset to measure speedup.
3. Monitor CPU/heap/GC, JDBC pool, DB lock waits, I/O, and retries. Do not add threads indefinitely once the bottleneck shifts to the DB.
4. Run tests where one flow is `FAILED` and the other `COMPLETED`; verify aggregated exit status, publish routing, side effects, and restarts.
5. Check thread safety: flows should have separate stateful readers/writers and write targets, or clearly designed synchronization and transactions.

With two flows taking `40 seconds` and `55 seconds`, ideal parallel duration is close to `55 seconds` plus overhead, **not automatically `(40+55)/2`**. If both contend on a small connection pool, actual time can be even slower than running sequentially.

## 14. Self-Check

**Question 1.** Flow A is `COMPLETED` and Flow B is `FAILED`. Flow B finishes before Flow A. What is the split outcome?

**Answer:** With standard statuses and the default aggregator, the split returns `FAILED`. Completion order does not decide the result.

**Question 2.** A step's `BatchStatus` is `COMPLETED` while its `ExitStatus` is `COMPLETED WITH SKIPS`. Is `.on("COMPLETED")` guaranteed to match?

**Answer:** No. `.on(...)` matches exit codes by pattern; to catch extended codes you can use `"COMPLETED*"` or a dedicated branch.

**Question 3.** Why shouldn't you call `.on("*").end()` after a split to keep the "job always green"?

**Answer:** It can terminate the `JobInstance` as `COMPLETED` even when a branch failed. That hides failures and prevents normal restarts.

**Question 4.** Export succeeded while validation failed. Should the export file be rolled back?

**Answer:** Split does not automatically roll back another flow's output. Design conditional publishing and business-appropriate compensation/cleanup or idempotency.

**Question 5.** Two flows share a singleton `FlatFileItemWriter` writing to one CSV file, though each flow has its own step name. Is this safe?

**Answer:** No. Separate step names do not isolate shared Java objects or target files. Separate write targets or implement safe synchronization and restart strategies.

## 15. Reference Documentation

- [Spring Batch 5.2 — Scaling and Parallel Processing: Parallel Steps](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): parallel flows, `TaskExecutor`, and split synchronization points.
- [Spring Batch 5.2 — Controlling Step Flow / Split Flows](https://docs.spring.io/spring-batch/reference/5.2/step/controlling-flow.html): `BatchStatus`, `ExitStatus`, `end/fail/stop` transitions, and split examples.
- [Spring Batch 5.2 API — SplitState](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/job/flow/support/state/SplitState.html): flow execution and status aggregation.
- [Spring Batch 5.2 API — MaxValueFlowExecutionAggregator](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/job/flow/support/state/MaxValueFlowExecutionAggregator.html): selecting the highest-precedence `FlowExecutionStatus`.
- [Spring Batch 5.2 API — FlowExecutionStatus](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/job/flow/FlowExecutionStatus.html): flow statuses, standard codes, and `compareTo`.
- [Spring Batch 5.2 API — FlowBuilder.SplitBuilder](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/job/builder/FlowBuilder.SplitBuilder.html): builder structure for `split`.

**Key takeaway:** `split` creates a wait barrier, collects outcomes from `FlowExecution`s, and determines status by precedence—not by whichever flow finishes last. To operate jobs reliably at scale, distinguish `BatchStatus`/`ExitStatus`/`FlowExecutionStatus`, design explicit transitions, never mask errors with `end`, and ensure side effects are recoverable when one branch fails.
