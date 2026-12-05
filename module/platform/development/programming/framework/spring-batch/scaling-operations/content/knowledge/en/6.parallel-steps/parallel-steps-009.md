# Handling Failure in One Parallel Branch

## 1. Problem: What Happens to the Whole Job When One Flow Fails?

In Spring Batch, **parallel steps** let you organize a job into multiple **independent flows** and run them concurrently via a `TaskExecutor`. For example, an end-of-day data job imports both invoices and customer records, then publishes a report only when **both branches** meet requirements.

What happens if the invoice branch succeeds while the customer branch encounters a database error? Operators need to know:

- Is the invoice branch stopped or rolled back along with the customer branch?
- Does the post-`split` consolidation/publish step run?
- What `BatchStatus` and `ExitStatus` will the job get?
- When restarting the same `JobInstance`, do already completed steps have to re-run?
- If one branch already called an external API outside a transaction, can the entire job be rolled back?

**Short answer:** parallel flows are independent execution units. Spring Batch **waits for all flows in the split to finish and aggregates exit statuses before transitioning**; a failure in one branch **does not automatically cancel** running branches immediately. Transactions already committed in other branches **are not rolled back together**. A sound flow/restart configuration must tolerate partial completion.

This lesson belongs to the **Parallel Steps** chapter of the `SPRING_BATCH_SCALING_OPERATIONS` module, focusing on operating large workloads with thread safety, retry/restart, bottleneck measurement, and architecture selection within real resource constraints.

### Objectives

After this lesson, you will be able to interpret the split's status when one flow fails; configure the job so the publish step does not run erroneously; distinguish `BatchStatus` from `ExitStatus`; design branches to be restart-safe; and build a runbook for measurement, alerting, and data reconciliation.

## 2. Recap of Split Flow Semantics

A `Flow` can contain multiple sequential `Step`s. `split` uses an executor to run **flows** concurrently; it does not make steps chained with `next(...)` inside the same flow run in parallel.

```mermaid
flowchart TB
    J["Job: nightlyDataImportJob"] --> S["Split: flow.data.parallel-import"]
    S --> A["Flow: flow.orders"]
    S --> B["Flow: flow.customers"]
    A --> A1["Step: orders.load"]
    A1 --> A2["Step: orders.validate"]
    B --> B1["Step: customers.load"]
    B1 --> B2["Step: customers.normalize"]
    A2 --> G{"Wait for all flows to finish and aggregate status"}
    B2 --> G
    G -->|COMPLETED| P["Step: warehouse.publish"]
    G -->|FAILED / invalid status| F["Job stops or transitions to error-handling branch per configuration"]
```

Three principles:

1. **Within a flow:** steps run only along declared transitions, such as `start(stepA).next(stepB)`; if `stepA` fails and there is no special error path, `stepB` normally does not run.
2. **Between flows:** branches run concurrently if the executor is genuinely asynchronous and has sufficient capacity. If branch A fails, branch B does not automatically stop immediately.
3. **After split:** Spring Batch waits for all branches to finish and uses the aggregated result to pick the next step. Do not treat one flow finishing early as a signal to publish data.

Spring Batch documentation states that `split` must wait for all flows to complete and then **aggregate exit statuses**. The default aggregation policy prioritizes higher-precedence statuses (e.g., one `FAILED` branch usually makes the split result `FAILED`), yet **custom exit codes** and custom transitions can change how the job finishes. Never assume every application behaves identically once custom configuration is introduced.

## 3. Timeline: One Branch Fails, the Other Keeps Running

Suppose `flow.orders` and `flow.customers` start around the same time:

```text
Time →
flow.orders:
    orders.load -------- COMMIT / COMPLETED
    orders.validate ---- COMMIT / COMPLETED
                                      [orders branch succeeds]

flow.customers:
    customers.load ------- COMMIT / COMPLETED
    customers.normalize ------- ERROR / FAILED
                                  [customers branch fails]

Split:
    [wait for flows to finish] -----> aggregates FAILED

warehouse.publish:
    [DOES NOT RUN on normal success transition path]
```

If the customers flow fails **before** orders finishes, orders can still keep running and committing data. Never rely on one branch failing to automatically halt active API calls or transactions in another branch.

| Component | Example Status | Notes |
| --- | --- | --- |
| `orders.load` | COMPLETED | Committed data is not automatically rolled back by customers failing |
| `orders.validate` | COMPLETED | Can be skipped on restart of the same `JobInstance` |
| `customers.load` | COMPLETED | Not forced to re-run under default restart behavior |
| `customers.normalize` | FAILED | Must fix root cause and re-run safely |
| Split | FAILED (default example) | Result aggregated from member flows |
| `warehouse.publish` | Not started | No `StepExecution` for an unexecuted step |
| Job | FAILED (default path) | Restartable if job configuration permits and metadata is valid |

The statuses above represent an **illustrative scenario**, not a fixed guarantee if the job uses custom transitions, `allowStartIfComplete`, a custom aggregator, or listeners altering `ExitStatus`.

### One Tricky Point: "Fail Fast" Is Not the Default

Fail fast means detecting an error and immediately canceling all other branches. Standard `split` **does not guarantee** that kind of instant cancellation. If business requirements demand halting side effects immediately upon any branch failure, you must design coordinated stop signals and **cooperative cancellation**, or restructure the job to check preconditions before producing side effects. Even proactively issuing a job stop does not guarantee an I/O-blocked task stops instantly or committed transactions revert.

## 4. Two Status Types: BatchStatus and ExitStatus

One common cause of broken error handling is conflating management status with flow-routing codes.

| Type | Examples | Purpose |
| --- | --- | --- |
| `BatchStatus` | `STARTED`, `COMPLETED`, `FAILED`, `STOPPED` | Lifecycle status of `JobExecution` or `StepExecution` |
| `ExitStatus` / exit code | `COMPLETED`, `FAILED`, `COMPLETED WITH SKIPS`, custom code | Drives routing via `.on("...")`, `.next(...)`, and transitions |
| `FlowExecutionStatus` | Status returned by a flow/split | Aggregated to determine the next path in the job graph |

In Spring Batch, `on("FAILED")` matches the **exit code**, not `BatchStatus` directly. A listener can return a custom exit code; for example, a step finishes with 5 skips and exit code `COMPLETED WITH SKIPS`. Thus an `on("COMPLETED")` condition may fail to match when a different code is returned.

**Be careful with `end()` on a failure branch.** A transition `.on("FAILED").end()` can finish the **Job** with `BatchStatus.COMPLETED` even though a step failed. A `JobInstance` in `COMPLETED` status normally **cannot be restarted with the same identity**. If failures should remain restartable, prefer `fail()` or the default flow so the Job keeps `FAILED` status. Use `stopAndRestart(...)` when you genuinely want the Job to pause intentionally in `STOPPED` with an explicit resumption point.

| Chosen Transition | Expected Job Status | Restart Characteristics |
| --- | --- | --- |
| No special handling, unrecovered error | `FAILED` | Restartable on the same `JobInstance` when conditions hold |
| `.on("FAILED").fail()` | `FAILED` | Does not turn a failure into a false success |
| `.on("FAILED").end()` | `COMPLETED` | **Unsuitable** if you want to restart as an unfinished failure |
| `stopAndRestart(step)` | `STOPPED` | Used for intentional pause and resuming at the designated step |
| `.on("FAILED").to(alertStep)` | Depends on next step and flow termination | Running an alert does not mean error status is preserved; design final status explicitly |

**Do not confuse** `.end()` closing a *builder definition* (`.end().build()`) with the `.on("FAILED").end()` transition. They appear in different contexts. During code review, read the full fluent API chain and all terminal branches.

## 5. Java Configuration Pattern: Two Flows and a Publish Step

The example below shows how **not to run publish when the split fails**. The import/validation steps are real business units created and injected into flows. Imports, `ItemReader`/`Writer` or `Tasklet` internals, and `JobRepository`/`TransactionManager` infrastructure are omitted.

### 5.1. Each Flow Has a Clear Responsibility

```java
@Bean
Flow ordersFlow(
        @Qualifier("ordersLoadStep") Step load,
        @Qualifier("ordersValidateStep") Step validate) {

    return new FlowBuilder<SimpleFlow>("flow.orders")
            .start(load)
            .next(validate)
            .build();
}

@Bean
Flow customersFlow(
        @Qualifier("customersLoadStep") Step load,
        @Qualifier("customersNormalizeStep") Step normalize) {

    return new FlowBuilder<SimpleFlow>("flow.customers")
            .start(load)
            .next(normalize)
            .build();
}
```

Real Steps should have stable names such as `orders.load`, `orders.validate`, `customers.load`, and `customers.normalize`. Bean names can differ from Step names; the string in `StepBuilder("...")` determines `StepExecution.stepName`.

### 5.2. Provide a Bounded Executor

```java
@Bean("importSplitExecutor")
ThreadPoolTaskExecutor importSplitExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setThreadNamePrefix("import-split-");
    executor.setCorePoolSize(2);
    executor.setMaxPoolSize(2);
    executor.setQueueCapacity(4);
    return executor;
}
```

A 2-worker pool gives **two flows** the chance to run concurrently if no other job occupies the pool and downstream systems do not block them. Size the pool based on concurrently running flows alongside database/network capacity. `queueCapacity` holds waiting tasks; it does not double the number of concurrently running flows.

### 5.3. Configure Split Before the Publish Step

```java
@Bean
Job nightlyDataImportJob(
        JobRepository jobRepository,
        @Qualifier("ordersFlow") Flow orders,
        @Qualifier("customersFlow") Flow customers,
        @Qualifier("warehousePublishStep") Step publish,
        @Qualifier("importSplitExecutor") TaskExecutor executor) {

    return new JobBuilder("nightlyDataImportJob", jobRepository)
            .start(orders)
            .split(executor)
            .add(customers)
            .next(publish)
            .end()
            .build();
}
```

This is the builder pattern shown in Spring Batch's **Split Flows** documentation; `next(publish)` places publish **after** the split is evaluated as successful under normal transitions.

- If both branches complete with appropriate success exit statuses, the job can proceed to publish.
- If one branch is `FAILED` with no recovery/error-swallowing transition, the split ends in failure and publish is not allowed to run.
- `.next(publish)` does **not** mean publish runs as soon as the first branch finishes.
- Tasklets or chunk-based steps have independent transactions; one step failing does not create a job-wide transaction rollback.

**Do not add `.on("FAILED").end()` to "handle errors"**. Doing so risks marking the Job `COMPLETED` while data is still incomplete, misleading operations and restarts.

### 5.4. Optionally Extract the Split into a Separate Flow

For complex graphs needing multiple transitions, create a named `Flow` for the split and pass it into the Job builder:

```java
@Bean("parallelImportFlow")
Flow parallelImportFlow(
        Flow ordersFlow,
        Flow customersFlow,
        @Qualifier("importSplitExecutor") TaskExecutor executor) {

    return new FlowBuilder<SimpleFlow>("flow.data.parallel-import")
            .split(executor)
            .add(ordersFlow, customersFlow)
            .build();
}
```

This is convenient for naming and centralizing **post-split** conditions. If you add `on("FAILED")`, `on("COMPLETED")`, or `on("*")`, account for all exit codes that may occur; `on` matches `ExitStatus` and pattern precedence. Never assume a custom code automatically takes the `COMPLETED` route.

## 6. No Cross-Branch Rollback as a Single Transaction

Two flows running in one Job still have separate transactions/`StepExecution`s. When orders commits 100,000 rows while customers fails partway through, **there is no automatic overarching transaction** to revert those 100,000 order rows.

```text
flow.orders:
    [read/transform/write] -- COMMIT ✓
    [read/transform/write] -- COMMIT ✓
    DONE

flow.customers:
    [read/transform/write] -- COMMIT ✓
    [read/transform/write] -- ROLLBACK ✗
    FAILED

Job:
    FAILED; committed orders data and customer chunks remain
```

Consequences:

1. **Reading intermediate data:** another consumer may see the orders table updated while customers is only partially processed.
2. **Duplicate writes on restart:** if a writer calls an API or writes a file outside a transaction, side effects may succeed before the step fails.
3. **Skewed business cutoffs:** if publish reads the latest data before the split finishes, it can pick up a half-written snapshot.
4. **Lock contention:** two flows with different responsibilities touching the same table can cause deadlocks or high wait times.

### 6.1. Use Staging Areas and a Publish Step as a "Gate"

A typically safer architecture:

```mermaid
flowchart LR
    O[ordersFlow] --> SO[(staging_orders / run_id)]
    C[customersFlow] --> SC[(staging_customers / run_id)]
    SO --> G{Both branches finished & reconciled?}
    SC --> G
    G -->|Yes| P[Publish new snapshot version]
    G -->|No| E[Keep old snapshot + report failure]
```

Each branch writes to staging isolated by **run ID or business batch ID**; the publish step runs only after criteria pass and counts/keys reconcile. For sensitive sources, you may need a **version marker** or a pointer flip to the new snapshot inside a short transaction. Not all publishing actions are naturally atomic; design according to your database/file/broker.

**Distinguish** `JobExecutionId` (a technical run ID that changes on restart) from **business batch ID** (identifying a dataset for a processing cycle). If restarts should reuse the same staging set, pick a durable business key instead of accidentally creating a brand-new staging area just because `JobExecutionId` changed.

## 7. Retry, Skip, and When Errors Must Fail the Branch

Not every exception needs to fail the whole job. For chunk steps, Spring Batch supports retry and skip when fault tolerance is configured, though you must separate **transient errors** from **unrecoverable business errors**.

| Error Type | Examples | Appropriate Strategy |
| --- | --- | --- |
| Transient error | Network timeout, retryable deadlock, HTTP 503 | Bounded retry with backoff; monitor retry counts |
| Policy-skippable bad data | One malformed non-critical CSV row | Bounded skip, thoroughly audit skipped items |
| Mandatory missing data | Missing customer file, invalid full-source checksum | Mark FAILED; do not publish |
| Auth/permission error | Wrong DB/broker credentials, ACL deny | Fail and fix config; do not retry indefinitely |
| Duplicate-related constraint violation | Business key already written in an earlier run | Check idempotency/reconciliation; do not skip blindly |
| Downstream overload | Full connection pools, HTTP 429 | Reduce concurrency, apply backoff and rate limits; consider controlled failure |

Example fault-tolerant step in the Spring Batch 5.x API (builder/infrastructure boilerplate omitted):

```java
new StepBuilder("customers.normalize", jobRepository)
    .<CustomerRow, CustomerRecord>chunk(100, transactionManager)
    .reader(reader)
    .processor(processor)
    .writer(writer)
    .faultTolerant()
    .retry(TransientDataAccessException.class)
    .retryLimit(3)
    .skip(ValidationException.class)
    .skipLimit(10)
    .build();
```

This example follows the **5.x API**; if using 6.x, builder transaction configuration syntax differs. `ValidationException` here represents a **specific exception chosen by the application**; not every validation error should be skipped. Verify types and fault-tolerance policies on the version you run.

If a step completes after skipping 10 records under policy, **BatchStatus** may still be `COMPLETED`. To block publishing when skips exceed a business threshold, add explicit data/exit-code validation. Never assume `COMPLETED` always means "100% of records processed cleanly".

### 7.1. Step-Level Retry vs. Split-Level Rollback

Retries occur inside a step per its policy. Once retries are exhausted or an unskippable error hits, the step can become `FAILED`; only then do the flow and split aggregate that result. There is no automatic mechanism to retry all parallel branches together, and replaying an already-succeeded flow can trigger unwanted side effects.

For APIs with side effects (invoicing, payments, sending emails), a timeout can occur **after the API already succeeded**. Use idempotency keys, check state before retrying, or use an outbox/transactional boundary. Never use "retry until OK" as a default strategy.

## 8. Restarting When One Branch Already Completed

Suppose `flow.orders` completes, `flow.customers` fails, and the Job ends as `FAILED`. When restarting the **same `JobInstance`** (same job name + identifying `JobParameters`), Spring Batch typically:

- Recognizes `COMPLETED` steps and **does not re-run them** under default behavior.
- Resumes/retries unsuccessful steps if the job allows restarts, repository state is valid, and flow conditions re-evaluate cleanly.
- Proceeds to the publish step once all success criteria are met.
- Respects `allowStartIfComplete(true)` and `startLimit` when explicitly configured otherwise.

```text
Execution #1, JobInstance(importDate=2026-11-26):
    orders.load             COMPLETED
    orders.validate         COMPLETED
    customers.load          COMPLETED
    customers.normalize     FAILED
    warehouse.publish       NOT STARTED
JobExecution #1             FAILED

Execution #2, SAME JobInstance (restart):
    orders.load             usually SKIPPED (already COMPLETED)
    orders.validate         usually SKIPPED (already COMPLETED)
    customers.load          usually SKIPPED (already COMPLETED)
    customers.normalize     re-runs per policy and checkpoint
    warehouse.publish       runs after split succeeds
JobExecution #2             COMPLETED if all conditions pass
```

*"Skipped" in the diagram simply means Spring Batch **does not re-execute an already completed step**, not that a new `StepExecution` with `BatchStatus.SKIPPED` is created; `BatchStatus` has no such enum value.*

### 8.1. When Is Restart Not Possible?

- The job ended as `COMPLETED`, e.g., due to an unintended `.on("FAILED").end()`; restarting the same `JobInstance` is normally rejected.
- The job configured `preventRestart()`.
- A step's `startLimit` is exhausted or metadata is invalid.
- The `JobParameters` used to launch create a **different `JobInstance`** (such as adding a random identifying parameter) instead of resuming the failed instance.
- Non-idempotent external side effects make re-running unsafe even when the framework allows it.

### 8.2. Never Assume "Completed Means Data Is Guaranteed Valid"

If a step emits events to a broker and reports `COMPLETED` while the consumer processes them asynchronously, `COMPLETED` confirms only that the step finished its own logic—it does not guarantee downstream finished processing. When end-to-end guarantees are required, establish explicit ack/reconciliation contracts.

### 8.3. When Both Branches Must Re-Run

The business may require re-syncing both orders and customers together to build a single fresh snapshot. In that case, do not force the framework to "forget" completed status by manually deleting metadata. Either use a **new `JobInstance`** for a fresh run, or configure `allowStartIfComplete` on the steps that must re-run with proper checkpoints and idempotency. Choose based on business batch ID, snapshot strategy, and duplicate-prevention rules.

## 9. Stop, Fail, and Severe Errors While Split Is Running

Some failures (lost credentials, completely corrupt input, risk of writing bad data) require operators to stop a running job. Valid stop actions are usually triggered via `JobOperator`/`JobExplorer` or compatible operational tooling, yet **stop is cooperative**:

1. The system records a stop request and steps poll the stop flag at appropriate checkpoints.
2. Tasklets or worker threads blocked on I/O or locks may not respond immediately.
3. Previously committed transactions remain intact.
4. Never assume abrupt cancellation via `Thread.interrupt()` guarantees clean rollbacks/cleanup.
5. Once status moves to `STOPPED` or `FAILED`, inspect actual `StepExecution`s before deciding to restart.

Specifically with parallel flows, do not manipulate `ExecutionContext` like a global variable mutated by two threads at will. To share stop/abort signals, use thread-safe coordination and a retryable stop design rather than an unobservable local flag.

### Separating Error Layers

| Layer | Signal | Action Required |
| --- | --- | --- |
| Item error | Processor/writer exception | Fault tolerance, retry/skip policy, item reconciliation |
| Step error | `StepExecution.FAILED` | Checkpoints, transactions, root cause, step restart |
| Flow error | Branch exit code `FAILED` | Flow transitions, remaining steps in branch |
| Split error | Aggregated failure status | Block publish, inspect statuses of **all** branches |
| Job error | `JobExecution.FAILED`/`STOPPED` | Decide `JobInstance` restart and clean up out-of-transaction effects |
| Infrastructure error | Worker pool, DB, disk, broker | Distinguish overload from misconfiguration; avoid infinite retries |

## 10. Observing Failures by Branch and StepExecution

Because logs from multiple worker threads interleave, every event should carry enough identifiers for operators to tell which branch produced it.

Recommended fields:

- `jobName` and `jobExecutionId` to distinguish logical job vs. run.
- `stepName` and `stepExecutionId` to distinguish identically named steps across runs/restarts.
- `flowName` or an app-supplied `branch` field where possible; `StepExecution` typically stores only **step name**, not a separate row for Flow.
- `threadName` for executor debugging; do not treat it as a business ID.
- `exitCode`, `status`, `readCount`, `writeCount`, `skipCount`, `commitCount`, error category, and timing.

### 10.1. Step Outcome Logging Listener

```java
@Component
class StepOutcomeLogger implements StepExecutionListener {

    private static final Logger log =
            LoggerFactory.getLogger(StepOutcomeLogger.class);

    @Override
    public ExitStatus afterStep(StepExecution stepExecution) {
        log.info(
            "jobExecutionId={} step={} stepExecutionId={} status={} exitCode={} " +
            "readCount={} writeCount={} skipCount={}",
            stepExecution.getJobExecution().getId(),
            stepExecution.getStepName(),
            stepExecution.getId(),
            stepExecution.getStatus(),
            stepExecution.getExitStatus().getExitCode(),
            stepExecution.getReadCount(),
            stepExecution.getWriteCount(),
            stepExecution.getSkipCount()
        );
        return null; // Preserve existing ExitStatus
    }
}
```

Register the listener on steps with `.listener(...)`. This snippet uses common APIs; adapt to your version and logging policy. Never log PII, passwords, tokens, sensitive payloads, or full stack traces containing customer record data. When combining MDC and thread pools, ensure context is copied **and cleared after each task** so job details do not leak across executions.

### 10.2. Querying JobRepository to Find Which Branch Failed

With the default Spring Batch JDBC schema:

```sql
SELECT
    ji.JOB_NAME,
    je.JOB_EXECUTION_ID,
    je.STATUS AS JOB_STATUS,
    se.STEP_NAME,
    se.STATUS AS STEP_STATUS,
    se.EXIT_CODE,
    se.READ_COUNT,
    se.WRITE_COUNT,
    se.COMMIT_COUNT,
    se.ROLLBACK_COUNT,
    se.START_TIME,
    se.END_TIME
FROM BATCH_JOB_INSTANCE ji
JOIN BATCH_JOB_EXECUTION je
  ON ji.JOB_INSTANCE_ID = je.JOB_INSTANCE_ID
JOIN BATCH_STEP_EXECUTION se
  ON je.JOB_EXECUTION_ID = se.JOB_EXECUTION_ID
WHERE je.JOB_EXECUTION_ID = :job_execution_id
ORDER BY se.START_TIME, se.STEP_EXECUTION_ID;
```

Verify table/column names and SQL dialect against your actual schema/version; organizations may customize table prefixes.

**Note:** an unexecuted step normally has **no row** in `BATCH_STEP_EXECUTION` for that execution. If Spring Batch skips `COMPLETED` steps on restart, inspect **previous `JobExecution`s of the same `JobInstance`** to see full history; querying a single run may not show steps completed in an earlier run.

## 11. Runbook When a Parallel Branch Is FAILED

A practical runbook sequence:

1. **Identify JobInstance/JobExecution:** record job name, identifying parameters, `JobExecutionId`, and whether status is `FAILED` or `STOPPED`. Do not blindly launch a new instance just to bypass the error.
2. **List all branch StepExecutions:** identify `COMPLETED` branches, `FAILED` branches, unexecuted steps, exit codes, and last exceptions.
3. **Pinpoint error source:** input, validation, DB locks, pool timeouts, broker credentials, or external systems. Correlate metrics around the failure timestamp.
4. **Scope committed data:** inspect staging, target tables, emitted messages, API side effects, and business IDs.
5. **Decide recovery:** retry transient errors with backoff; fix configuration; restore inputs; avoid blind retries when side effects already occurred.
6. **Verify restartability:** Job is not `COMPLETED`, `preventRestart`/`startLimit` do not block, metadata and checkpoints are intact.
7. **Restart the same `JobInstance`** when appropriate, with idempotency and data locks/reconciliation. Never delete `BATCH_*` tables manually.
8. **Verify after restart:** failed branch completes, publish runs only when valid, **unique** record counts and business totals match expectations.
9. **Close incident:** document root cause, retry/skip counts, alert/runbook improvements, and resource tuning.

### A Vital Rule: Never Publish Automatically When Data Is Missing

A customer branch error must not mark the job `COMPLETED` and publish a report built solely from orders. If the business truly permits **partial success**, define an explicit contract: which data is missing, a dedicated exit code (e.g., `PARTIAL`), a dedicated post-processing branch, stakeholder awareness of risks, and downstream reconciliation. Never use `end()` to mask an error without an explicit acceptance policy.

## 12. Test Single-Branch Failures, Not Just the Happy Path

| Test Scenario | Status / Condition to Verify |
| --- | --- |
| Both branches succeed | Split succeeds; publish runs once; data reconciles cleanly |
| Orders succeeds, customers fails immediately | Orders may still run; job `FAILED`; publish does not run |
| Customers fails after committing some chunks | Committed chunks remain; restart does not duplicate writes |
| Orders is slow, customers fails early | Split does not prematurely publish or auto-cancel orders; awaits branches properly |
| Both branches fail | Both root causes recorded, not only the first exception thrown |
| One branch returns `COMPLETED WITH SKIPS` | Per data-quality policy: publish or block matching the exit code |
| One branch has `.on("FAILED").end()` | Detect that the Job can be falsely marked successful and lose restartability |
| Restart after failure | Completed steps skipped by default; failed step reruns safely |
| Restart with different identifying `JobParameters` | Do not mistake a new job instance for restarting the old instance |
| Branch commits API side effect then times out | Idempotency or reconciliation prevents duplicate effects |
| Stop while both branches are running | Cooperative stop, no assumption of global rollback |
| Executor pool has only one thread | Verify whether execution is truly parallel; do not confuse `split` with guaranteed concurrency |

**How to design integration tests:** build a job with two tasklets using barriers/latches and timeouts in a test harness, making one branch throw a controlled exception. Record start/end timestamps of each step and assert `warehouse.publish` does not run when one branch fails. Restart tests must use a real compatible `JobRepository` to verify metadata. Never put `Thread.sleep` or latches into production business logic.

## 13. Measuring Throughput and Critical Path Under Failure

In a split, completion time (when flows execute in parallel) is typically close to **the slowest branch's runtime + orchestration overhead**, not the sum of all branches. However, one failing branch can still cause the entire job to fail **after spending time** waiting for other branches to finish.

Consider **illustrative** numbers:

| Flow | Duration | Outcome |
| --- | ---: | --- |
| `flow.orders` | 260 seconds | COMPLETED |
| `flow.customers` | 90 seconds | FAILED |
| `flow.shipments` | 210 seconds | COMPLETED |
| Split join | ~260 seconds, excluding overhead | FAILED |

A customers retry may finish faster on restart, and orders/shipments steps completed in the prior run normally will not re-execute by default. When measuring **end-to-end recovery time**, include time to fix the error, restart, verify data, and publish—not just the restart execution's runtime.

### Connection to Thread Pools and Bottlenecks

If three flows share a `ThreadPoolTaskExecutor` with only two workers, the third flow can queue. One failing branch and the split outcome may be delayed while another flow finishes. Growing the pool to three workers can help if CPU/DB/APIs still have headroom. If all three flows cause DB locks, adding threads can slow the system down and raise failure rates.

Monitor:

- Total job duration, split wait duration, per-step latency, and critical path.
- `ThreadPoolTaskExecutor` active workers, queue depth, and rejections.
- DB connection pool, lock waits, deadlocks, and transaction rollbacks.
- API latency, 429/503 responses, retry counts, and timeouts.
- Data quality, unique record counts, skip/error counts, and publish results.

**The scaling goal** is reducing total duration **without** raising failure risk or data corruption beyond operational tolerance.

## 14. Real-World Scenario: Three-Source Warehouse Ingestion

An enterprise syncs three sources—CRM, ERP, and inventory—into a data warehouse. Each source has a flow with `extract` and `normalize` or `validate`. The flows run concurrently; `warehouse.publish` switches the snapshot only when all three are complete.

One night:

- ERP finishes and writes to `staging_erp`.
- Inventory also finishes.
- CRM fails connecting to its source after committing several chunks into `staging_crm`.
- Split aggregates failure and **does not run** the publish step.
- On-call staff use `JobExecutionId`, `StepExecution.stepName`, and exit codes to diagnose the failure without immediately wiping staging or metadata.
- The next morning, once credentials/network recover, the job is restarted with the **same `JobInstance` identity**. Completed steps are skipped by default; CRM resumes via checkpoints/idempotent logic; publish runs only after reconciliation passes.

If the business requires an atomic snapshot, include a shared **business batch ID** across initial run and restart staging. Do not use dynamic filenames or per-run `JobExecutionId`s as the sole snapshot key if doing so prevents restarts from locating already-written data.

## 15. Common Misconceptions

| Claim | Reality |
| --- | --- |
| "When one branch fails, all other branches stop immediately." | Standard split waits for all flows to finish; fail-fast cancellation is not guaranteed. |
| "One branch failing rolls back transactions in other branches." | Each step/chunk has its own transactions; prior commits remain. |
| "Once branch A succeeds, publish can run." | Post-split steps depend on aggregated status and transitions, not the fastest branch. |
| "`BatchStatus` and `ExitStatus` are always identical." | They serve different purposes; `on(...)` transitions match exit codes. |
| "`.on("FAILED").end()` keeps the Job FAILED." | False: `end()` can mark the Job `COMPLETED`, blocking restart of the same `JobInstance`. |
| "Restart re-runs every step." | Already `COMPLETED` steps are usually skipped unless configured otherwise. |
| "A new `JobExecution` always means a new `JobInstance`." | No: restarting with the same identifying `JobParameters` creates a new `JobExecution` for the **same** `JobInstance`. |
| "Skipping one item always fails the Step." | Not if skip policy allows it; inspect data quality criteria. |
| "`JobRepository` guarantees exactly-once for HTTP calls." | No; out-of-transaction side effects require idempotency/reconciliation. |
| "Adding workers makes error handling faster." | Can worsen locks/timeouts/rate limits; measure bottlenecks and retry behavior first. |

## 16. Self-Check Questions

**Question 1.** Flow A fails at second 15 while Flow B still needs 2 minutes. Does split automatically cut off Flow B immediately?

*Hint:* Not guaranteed. In the standard model, split waits for flows to finish before aggregating exit statuses; already committed work is not rolled back by another flow.

**Question 2.** If the orders branch is COMPLETED and customers is FAILED, must restarting the same `JobInstance` re-read all orders?

*Hint:* No. By default, completed steps are usually skipped; exact behavior depends on `allowStartIfComplete`, transitions, and checkpoint design.

**Question 3.** Why can `.on("FAILED").end()` be a serious bug in a reconciliation job?

*Hint:* It can finish the Job with `BatchStatus.COMPLETED`, preventing restarts of the same `JobInstance` while data is still incomplete.

**Question 4.** A step finishes after skipping 10 items with exit code `COMPLETED WITH SKIPS`. Is a configuration matching only `on("COMPLETED")` sufficient?

*Hint:* Not necessarily. `on` matches exit codes; explicitly decide whether partial success is eligible to publish and match the right exit codes.

**Question 5.** Why should publish outputs use a business batch ID rather than only `JobExecutionId` when jobs are restartable?

*Hint:* Restart creates a new `JobExecution`, whereas the business batch may still represent the same data cycle; keying snapshots only by execution ID can split data across two staging sets.

## 17. Pre-Production Checklist

- [ ] Split diagram clearly shows all flows, steps, join point, and publish step.
- [ ] Every step has a stable name sufficient to distinguish it when querying `StepExecution`.
- [ ] Behavior is defined for each flow returning `COMPLETED`, `FAILED`, `STOPPED`, or custom exit codes.
- [ ] `end()` is never used to accidentally mask errors and mark a Job `COMPLETED`.
- [ ] Publish runs only after all success conditions and data reconciliation pass.
- [ ] Each branch has clear transaction boundaries; committed data in sibling branches is handled safely.
- [ ] Writers and external side effects are idempotent or reconciled.
- [ ] Retry, skip, backoff, timeout, start limit, and restart policies have been tested.
- [ ] Logs and metrics include `jobExecutionId`/`stepExecutionId`/`stepName` without leaking sensitive data.
- [ ] Runbooks exist for single-branch failure, multi-branch failure, and proactive stop requests.
- [ ] Executor provides enough concurrency for flows without exceeding CPU/DB/API limits.
- [ ] Failure → restart → publish flow has been tested, verifying **unique** record counts and business batch IDs.

## References

- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): parallel steps, split, and waiting for flows to complete before aggregating.
- [Spring Batch Reference — Controlling Step Flow](https://docs.spring.io/spring-batch/reference/step/controlling-flow.html): `on(...)`, `BatchStatus` vs `ExitStatus`, `fail()`, `end()`, and `stopAndRestart(...)`.
- [Spring Batch Reference — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/restart.html): restart, `startLimit`, `allowStartIfComplete`.
- [Spring Batch Reference — JobRepository](https://docs.spring.io/spring-batch/reference/job/configuring-repository.html): `JobInstance`/`JobExecution`/`StepExecution` metadata.
- [Spring Batch Reference — Retry and Skip Logic](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/configuring-skip.html): skip policy and related fault-tolerance sections.
- [Spring Batch 5.2 API — MaxValueFlowExecutionAggregator](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/job/flow/support/state/MaxValueFlowExecutionAggregator.html): mechanism for aggregating exit statuses across multiple flows.

**Key takeaway:** handling a failure in one parallel branch is more than catching an exception. You need to know **which branch committed**, **what status the split aggregates**, **whether the Job preserves restartability**, and **whether publishing is blocked when data is incomplete**. A solid design recovers the failed branch without corrupting finished data or duplicating side effects, even as workloads keep scaling.
