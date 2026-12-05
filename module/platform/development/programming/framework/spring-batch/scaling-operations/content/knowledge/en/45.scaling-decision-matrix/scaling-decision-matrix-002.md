# When to Use Parallel Steps in Spring Batch?

## Learning Objectives

In the **SPRING_BATCH_SCALING_OPERATIONS** module, we select how to scale Spring Batch for real-world workloads: multi-threaded steps, parallel steps, partitioning, or distributed models; while measuring bottlenecks and ensuring thread safety, retry/restart, and safe operations. This lesson in the **Scaling Decision Matrix** chapter addresses a specific architectural decision: **when should you run multiple steps in parallel instead of running them sequentially or splitting one step across multiple workers?**

After this lesson, you will be able to:

- Identify steps that can run concurrently based on data dependencies, transactions, and resources.
- Use `Flow`, `split(TaskExecutor)`, and convergence points to implement parallel steps in Spring Batch.
- Distinguish parallel steps from multi-threaded steps, local/remote partitioning, and remote chunking.
- Estimate gains from critical path duration, overhead, and resource saturation levels.
- Design restart, idempotency, thread safety, monitoring, and testing before going to production.

> **Decision principle:** Choose **parallel steps** when **multiple distinct business stages can execute independently**, and running them concurrently shortens overall job completion time while resources remain sufficient. If only **a single stage must split a large dataset**, the options to evaluate are multi-threaded step or partitioning. If one step requires results from another step, those two steps must preserve dependency ordering or redesign the synchronization point.

## 1. What Are Parallel Steps?

A Spring Batch `Job` commonly runs `Step`s sequentially:

```text
extract -> normalize -> reconcile -> publish
```

However, some stages do not need to wait for one another. For instance, an end-of-day closing job must prepare an **invoice summary table** and a **payment summary table** from the same data snapshot. Both stages can run concurrently; reconciliation starts only after both succeed.

```mermaid
flowchart LR
    A["Initialize snapshot / businessDate"] --> B{"Split flows"}
    B --> C["Flow A: invoice summary"]
    B --> D["Flow B: payment summary"]
    C --> E["Join: wait for both flows"]
    D --> E
    E --> F["Reconcile"]
    F --> G["Publish results"]
```

In Spring Batch, **parallel steps** are typically configured using independent `Flow`s connected via `split(TaskExecutor)`. Each branch contains one or more `Step`s; branches are scheduled for concurrent execution according to the `TaskExecutor`'s capacity. Within a single branch, steps can still run sequentially.

Keep these distinctions clear:

- `split` introduces **parallelism across flows containing steps** within the same job; it does not automatically split one step into multiple partitions.
- Each step has its own `StepExecution` along with its own metadata, commits, skip/retry counts, and exit status.
- The split mechanism coordinates flows and waits for them to finish before determining the next step; start and completion times of individual branches **are not guaranteed by flow name order**.
- Parallelism is a configuration intent; actual concurrent execution depends on executor threads, CPU, I/O, DB connection pool, and other limits.

### Example of Two Independent Branches

Suppose we process business date `2026-11-25`:

| Branch | Work | Reads | Writes | Dependency |
| --- | --- | --- | --- | --- |
| A | Summarize invoices by store | `invoice` snapshot | `invoice_summary_stage` | Input snapshot |
| B | Summarize payments by store | `payment` snapshot | `payment_summary_stage` | Input snapshot |
| C | Reconcile discrepancies | Both staging tables from A and B | `reconciliation_stage` | **Requires A and B to succeed** |
| D | Publish report | `reconciliation_stage` | Final report | **Requires C to succeed** |

A and B are strong parallel-step candidates because they do not depend on each other's output and write to two independent destinations. C and D sit after the join point.

## 2. Checklist of Questions for Choosing Parallel Steps

Before replacing `start(stepA).next(stepB)` with parallel flows, answer these in order:

| Question | Signal of **good fit** | Signal to change approach |
| --- | --- | --- |
| **1. Are the two stages data-independent?** | Both read an immutable snapshot, or use separate inputs | B needs incomplete output from A |
| **2. Are there write conflicts?** | Write to separate tables, files, partitions, or business keys | Both update the same row set, append the same file, or mutate one external account |
| **3. Are there business ordering dependencies?** | Completion order of A/B does not affect the outcome | B must occur after A to preserve sequences or state |
| **4. Is each step long enough to matter?** | Branches run for minutes or hours, overhead is small | Steps take a few milliseconds; adding threads yields no benefit |
| **5. Is there resource headroom?** | CPU, I/O, DB pool, or external systems are not saturated | Connection pool is full, waiting on DB locks, or hitting API quotas |
| **6. Can they retry/restart independently?** | Output keyed by run key, idempotent writers, proper checkpoints | One branch produces non-repeatable side effects |
| **7. Can each branch be observed separately?** | Metrics, logs, and alerts per `StepExecution` | Cannot tell which branch is slow or failing |
| **8. Is there a clear convergence point?** | Downstream step runs only when both branches' data is valid | One branch publishes while the other is still incomplete |

If questions 1–3 fail, **do not parallelize directly**. Separate independent computation from the commit phase or keep sequential execution. If questions 4–5 fail, analyze the bottleneck first: adding concurrency can slow down the entire job.

### Strong Fit Signals

- A report has multiple independent metric groups, later merged into one summary.
- The same input snapshot feeds independent calculations, each with its own output.
- Data is ingested from different source systems into separate staging tables.
- Sub-flows consist of multiple internal sequential steps that are independent of other sub-flows.

### Poor Fit Signals

- Step B reads data partially written by A and requires transaction-exact results.
- A hot table suffers heavy locking; both branches UPDATE the same rows.
- A downstream API has a strict rate limit that is already maxed out.
- Almost the entire job runtime sits inside **one** heavy step; adding branches will not split that step's workload.
- Global ordered commits are required between A and B, yet the architecture has no coordination mechanism.

## 3. Scaling Model Selection Matrix

| Model | Concurrent unit of work | When to choose | Primary risks |
| --- | --- | --- | --- |
| **Sequential steps** | One step following dependency order | Tight business ordering requirements, small volume | Accumulated wait time |
| **Parallel steps** | **Different business flows/steps** | A and B are independent, can run concurrently then join | Data overwrites, shared resources, single-branch failure |
| **Multi-threaded step** | Multiple chunks/processing units within **the same step** | One step with independent items, concurrency-safe reader/writer | Thread safety, ordering, checkpoints |
| **Local partitioning** | Multiple child `StepExecution`s of **the same worker step** on one JVM | One dataset splittable into independent ranges | Skewed partitions, DB contention, restart |
| **Remote partitioning** | Multiple worker steps across multiple processes/hosts | Clearly partitionable dataset needing multi-host scale | Messaging, shared metadata, idempotency |
| **Remote chunking** | Chunks sent from manager to workers for processing | Manager handles reading; chunk processing needs distribution | Manager read throughput, message ordering/retries |

**Quick identification rules:**

- "I have **two independent stages**, each with different logic." → Consider **parallel steps**.
- "I have **one very large ETL stage** and want multiple workers running the same logic across data slices." → Consider **partitioning**.
- "I have **one step** that is already thread-safe and want to utilize threads in one JVM." → Consider **multi-threaded step**.
- "I need **stage Y after X finishes**." → Preserve the dependency or build split/join flows only around the independent parts.

These models are not mutually exclusive. You can run two flows in parallel while each flow uses partitioning internally. However, you must **calculate total concurrency**, total connection pools, memory, and worker counts across all layers; unplanned nested concurrency easily leads to oversubscription.

## 4. Configuring Parallel Steps with Split Flows

The Java example below targets **Spring Batch 5.2.x** (Spring Framework 6.x); the application must declare the domain `Step` beans, `JobRepository`, and appropriate transaction infrastructure.

### 4.1. Creating Two Independent Flows

```java
@Configuration
class DailyClosingJobConfig {

    @Bean
    Flow invoiceFlow(
            @Qualifier("invoiceSummaryStep") Step invoiceSummaryStep) {

        return new FlowBuilder<SimpleFlow>("invoiceFlow")
                .start(invoiceSummaryStep)
                .build();
    }

    @Bean
    Flow paymentFlow(
            @Qualifier("paymentSummaryStep") Step paymentSummaryStep) {

        return new FlowBuilder<SimpleFlow>("paymentFlow")
                .start(paymentSummaryStep)
                .build();
    }

    // The Step beans above can be built using StepBuilder
    // with chunk-oriented processing or a custom tasklet.
}
```

Both flows have distinct names and contain independent steps. You can chain `.next(anotherStep)` inside each flow if a branch needs multiple sequential steps. Step names should be meaningful and unique within the job so metadata and restarts remain clear.

### 4.2. Configuring a Bounded Executor

```java
@Bean
TaskExecutor closingFlowExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(2);
    executor.setMaxPoolSize(2);
    executor.setQueueCapacity(2);
    executor.setThreadNamePrefix("closing-flow-");
    executor.initialize();
    return executor;
}
```

Two branches need at least two execution threads to run concurrently. `ThreadPoolTaskExecutor` caps the number of executing flows and avoids unbounded thread creation. If each branch internally partitions across multiple workers, budget resources separately for the entire structure.

### 4.3. Split, Join, and Downstream Stages

```java
@Bean
Flow parallelPreparationFlow(
        @Qualifier("invoiceFlow") Flow invoiceFlow,
        @Qualifier("paymentFlow") Flow paymentFlow,
        @Qualifier("closingFlowExecutor") TaskExecutor executor) {

    return new FlowBuilder<SimpleFlow>("parallelPreparationFlow")
            .split(executor)
            .add(invoiceFlow, paymentFlow)
            .build();
}

@Bean
Job dailyClosingJob(
        JobRepository jobRepository,
        @Qualifier("parallelPreparationFlow") Flow preparationFlow,
        @Qualifier("reconcileStep") Step reconcileStep,
        @Qualifier("publishStep") Step publishStep) {

    return new JobBuilder("dailyClosingJob", jobRepository)
            .start(preparationFlow)
            .next(reconcileStep)
            .next(publishStep)
            .end()
            .build();
}
```

`reconcileStep` is placed **after** the split result; this is the logical convergence point, which should only proceed once all branches supply valid results. A standard linear transition will not advance on step failure, but if you configure custom transitions like `on("*")`, `end()`, `fail()`, or `stop()`, you must verify every exit status; never assume all flow variants automatically block publishing.

> **Example boundary:** This code illustrates orchestration, requires the appropriate Spring Batch/Spring Integration imports if used, and assumes the `invoiceSummaryStep`, `paymentSummaryStep`, `reconcileStep`, and `publishStep` beans are implemented by the application. It cannot run standalone without a datasource, transaction manager, `JobRepository`, and data processing logic.

### 4.4. Same Input Snapshot, Separate Outputs

So that both branches read the same business date without observing shifting data, pass `businessDate`, `snapshotId`, or a watermark as **identifying JobParameters** (per your job policy) and inject them into steps as needed.

Illustrative example of receiving a parameter on a step-scoped bean:

```java
@Bean
@StepScope
Tasklet invoiceSummaryTasklet(
        @Value("#{jobParameters['businessDate']}") String businessDate,
        InvoiceSummaryService service) {

    return (contribution, chunkContext) -> {
        service.buildSummaryForDate(businessDate);
        return RepeatStatus.FINISHED;
    };
}
```

`InvoiceSummaryService` is a hypothetical business service. If a tasklet runs for hours and writes incrementally outside the tasklet transaction, split it into chunks, add checkpoints, or make it idempotent. Do not assume an arbitrary service call gains perfect retry/restart semantics just because it runs inside a `Tasklet`.

Both flows must follow separate output conventions, for example:

- `invoice_summary_stage(run_key, shop_id, amount, ...)`.
- `payment_summary_stage(run_key, shop_id, amount, ...)`.

The `run_key` column identifies the logical processing run (stable across restarts); a corresponding unique constraint enables safe UPSERTs. `reconcileStep` reads only rows for the same `run_key` and validates row counts, totals, data sources, and completeness before publishing.

## 5. Checking Data Independence and Transaction Issues

Independence means **branch A can run before, after, or concurrently with B while producing the same acceptable result** on the same input dataset.

### 5.1. Shared Reads Are Usually Easier Than Shared Writes

If A and B only read the same immutable snapshot, concurrency is usually semantically safe. However, two heavy queries can still compete for CPU, buffer cache, disk, and connection pool slots. If the input is mutating, each branch may observe a different state even though they look "independent" on paper.

Pick an appropriate consistency policy:

1. Use finalized data or an immutable snapshot table keyed by `snapshotId`.
2. Use a watermark such as `event_id <= maxIdAtStart`, while defining how updates, deletes, and late-arriving data are handled.
3. If cross-branch transactional snapshots are required, design explicitly around your datastore's isolation or temporal snapshot capabilities; **two separate connections/transactions do not automatically share the same database snapshot**.

### 5.2. Shared Writes Are Error-Prone

| Scenario | Risk | Mitigation |
| --- | --- | --- |
| A and B update the same `customer_summary` rows | Lock contention, deadlocks, lost updates if misdesigned | Separate staging tables or proper optimistic locking/transactions |
| A and B append to the same `report.csv` file | Interleaved records, unstable order, hard rollback | Each branch writes its own file; merge/publish step after join |
| A and B call a side-effecting API | Rate limits, duplicate effects, or inverted order | Idempotency keys, coordination/concurrency limits |
| A produces data that B wants to read immediately | B may read before A commits | Keep B downstream after join or enforce an explicit dependency |
| Both branches write to the same table with disjoint keys | May be logically safe, still need to check index/DB load | Key constraints and concurrent write testing |

**There is no automatic global transaction spanning all parallel steps.** Each step/chunk typically commits its own transaction. If A has committed and B fails, A's transaction **is not automatically rolled back**. Therefore, design a **staging → validate → publish** pipeline or an explicit compensation process. This also makes restarts cheaper when one branch has already finished.

### 5.3. Thread Safety and Scope

Each `StepExecution` has its own metadata, but a singleton bean shared by two branches can still hold shared mutable state:

```java
// Anti-pattern illustration: unsafe if two steps call concurrently.
@Component
class BadCounterService {
    private long processed = 0;

    void increment() {
        processed++; // Read-modify-write, updates can be lost.
    }
}
```

Prefer services without mutable per-run state; store state in `JobParameters`/`ExecutionContext`, create appropriately scoped state, or use synchronized structures when genuinely needed. **`@StepScope`** provides a distinct instance per `StepExecution` when used in the proper context. For job-scoped beans in scenarios using executor-managed threads, verify scope support and context propagation for your specific framework version; avoid relying on unbound thread-locals.

In particular, when two flows share an external client, connection pool, or rate limiter, enforce thread safety and load limits at the **shared client**, not only at the Step level.

## 6. Performance Gains: You Must Measure the Critical Path

With two independent branches A and B, the ideal estimate is:

- Sequential execution: `T_sequential ≈ T_A + T_B + T_other`.
- Parallel execution: `T_parallel ≈ max(T_A, T_B) + T_other + T_overhead`.

`T_other` includes shared stages before the split and after the join. `T_overhead` includes thread creation/scheduling, increased DB load, synchronization, metadata writes, and resource contention. This is an **estimation model**, not an SLA guarantee.

### Numerical Example

A closing job has:

- Snapshot preparation: 3 minutes.
- Flow A invoice summary: 14 minutes.
- Flow B payment summary: 10 minutes.
- Reconciliation and publish: 2 minutes.

| Case | Formula | Estimated duration |
| --- | --- | --- |
| Sequential run | `3 + 14 + 10 + 2` | **29 minutes** |
| Parallel, 0.3 min overhead | `3 + max(14, 10) + 2 + 0.3` | **19.3 minutes** |
| Parallel, but DB contention slows A=18, B=16 min | `3 + max(18, 16) + 2 + 0.3` | **23.3 minutes** |

In the second case, speedup is roughly `29 / 19.3 ≈ 1.50x`; when the DB saturates, speedup drops to `29 / 23.3 ≈ 1.24x`. If resource contention slows each branch further, parallel execution can be **slower than sequential**.

### Critical Path and Amdahl's Bound

Parallel steps only shorten the work that **can execute concurrently**. If a job spends 50 minutes on mandatory sequential steps and only 10 minutes on two parallelizable branches, optimizing those branches cannot yield a major speedup. Identify the critical path on the dependency graph before adding concurrency.

```mermaid
flowchart LR
    S["Snapshot 3 min"] --> K{"Split"}
    K --> A["A: 14 min"]
    K --> B["B: 10 min"]
    A --> J["Join"]
    B --> J
    J --> P["Publish 2 min"]
```

The critical path here is `Snapshot → A → Join → Publish`. Speeding up B from 10 to 5 minutes barely shortens the job because A still takes 14 minutes. To improve further, optimize A or split A with partitioning if the data allows.

### Resource Budget Estimation

Do not assume "2 flows = 2 DB connections needed" in every case; a single step may consume connections for its reader, writer, metadata, and external helpers. Measure peak consumption of each flow and account for concurrent jobs:

```text
PeakConnectionsNeeded ≳
    ConcurrentJobs × Sum(PeakConnectionsOfConcurrentFlows)
    + JobRepositoryAndInfrastructureConnections
    + SafetyMargin
```

For example, if two flows each peak at 6 connections on their own, running two jobs concurrently can require around **24 connections for business work alone**, excluding metadata and safety headroom. A pool limit of 16 will force flows to wait on each other even when CPU is idle. This formula is a **budgeting estimate** that must be verified via actual active/pending connection metrics.

## 7. Failure Semantics, Restart, and Idempotency

A split flow normally waits for all branches to complete and aggregates `FlowExecutionStatus` before evaluating the next transition rule. When A fails, B **may have already committed or may continue running until completion**; there is no built-in cross-branch rollback.

### Cases to Handle

| Case | Typical outcome | Safe design |
| --- | --- | --- |
| A succeeds, B fails | Job may become FAILED, A's data is already written | Keep A's staging, restart B via metadata and idempotent logic |
| Worker A crashes mid-chunk | Uncommitted chunk transaction rolls back; checkpoint depends on reader/writer | `ItemStream`, clear transactions, and restart tests |
| A calls API successfully but crashes before saving metadata | Restart may re-invoke the API | Idempotency key or outbox |
| Input data changes between runs | A and B may process different snapshots | Pin input via `JobParameters`/snapshot |
| B finishes before A | Join still waits for A before advancing | Never publish directly inside B |
| Two jobs for the same business date run concurrently | Lock collisions, mixed staging/output | Per-run unique keys, coordination locks, and launch guards |
| Flow uses custom transitions | May terminate with an unexpected status | Test all exit statuses and `on(...)` paths |

**Identity-preserving restart:** In Spring Batch, a job instance is identified by job name and **identifying JobParameters**. To restart a failed instance, use the same identifying parameters according to your version's launch/restart mechanism; arbitrarily adding a new identifying parameter creates a different job instance. Completed steps are normally skipped on a default restart unless configured otherwise (such as `allowStartIfComplete(true)`). Do not rely on this behavior as a substitute for idempotency in external systems.

**Publishing data:** Separate computation from publishing whenever one branch can fail independently. Publish files using a temporary name and swap the name or pointer after full validation; exact "atomic" semantics depend on the filesystem or object store. For database outputs, use staging plus a `ready` flag or batch manifest so consumers never read partial results.

### Recovery Flow

```mermaid
flowchart TD
    J["Start split flows"] --> A["A: COMPLETED"]
    J --> B["B: FAILED"]
    A --> S["Keep A's staging"]
    B --> R["Fix issue and restart same JobInstance"]
    R --> B2["B reruns via metadata"]
    S --> G["Verify both A and B"]
    B2 --> G
    G --> Q{"Results complete?"}
    Q -->|Yes| P["Reconcile then publish"]
    Q -->|No| F["FAIL / alert operations"]
```

This diagram is directional; whether a step reruns or is skipped in practice also depends on `StepExecution`, `JobRepository`, `allowStartIfComplete`, and configured transitions.

## 8. When Should You *Not* Use Parallel Steps?

### Case 1: A Single Step Is the Bottleneck

A job has only `importCustomerStep` taking 90 minutes and `publishStep` taking 1 minute. There are no two sizable independent stages to split. Profile the reader/processor/writer, inspect DB/API behavior, and then consider a multi-threaded step or partitioning.

### Case 2: The Data Source Is Already Saturated

A takes 15 minutes and B takes 15 minutes in isolation, yet both full-scan huge tables on a DB already near its I/O ceiling. Running them concurrently might stretch both A and B to 28 minutes, raise lock waits, and save only 2 minutes—or even make the job slower. Optimize queries/indexes, pre-aggregate, or stagger schedules before adding concurrency.

### Case 3: Side Effects Require Global Ordering

A updates account balances and B applies fees based on the new balance; B must observe A's committed results. These two flows are dependent and must keep `A → B` ordering, or separate computation first and execute commits sequentially.

### Case 4: Shared Output Cannot Roll Back Cleanly

A and B both append directly to the same CSV file or single storage object. If one branch fails, the file may be left incomplete or contain interleaved rows. Writing separate files followed by a merge/publish step is usually much cleaner.

### Case 5: Overhead Exceeds Benefit

One flow takes 200 ms and the other takes 300 ms, while resource initialization, thread spawning, locking, and tracking cost nearly as much. Keeping them sequential is simpler with no meaningful throughput loss.

## 9. Choosing an Approach via a Realistic Example

Problem: Every night a bank must generate the daily transaction report, summarize fees, and send a reconciliation table. Current runtime is 70 minutes; SLA is 45 minutes.

Measured stages:

| Stage | Current duration | Dependency |
| --- | --- | --- |
| Freeze data snapshot | 5 min | Job start |
| Summarize transactions | 28 min | Snapshot |
| Summarize fees | 25 min | Snapshot |
| Reconcile | 8 min | Requires both summaries |
| Publish report | 4 min | Requires reconciliation |

Sequential total is `5 + 28 + 25 + 8 + 4 = 70` minutes. If A and B are independent, ideal parallel runtime becomes `5 + max(28,25) + 8 + 4 = 45` minutes—**right on the SLA with zero buffer**. Just 1–2 minutes of overhead or contention will breach the SLA.

Implementation proposal:

1. **Measure upfront** connection pools, DB I/O, CPU, and read/commit latencies for A and B, confirming no data conflicts between branches.
2. **Split** the two summary flows; both write to separate staging tables sharing `snapshotId` and `run_key`.
3. **Place reconciliation after the join**, verifying all inputs, totals, and counts, publishing only on pass.
4. **Benchmark** at concurrency 2; watch whether running both slows each branch noticeably.
5. **Optimize the critical-path branch**, transaction summary (28 minutes)—for instance via indexing or partitioning if measurements show the dataset is partitionable and the DB has headroom.
6. **Set an operational target with margin**, such as under 40 minutes at p95 to preserve headroom under the 45-minute SLA; test with realistic data distributions and peak load windows.

This example shows that parallel steps can be the right decision yet **insufficient on their own** when the SLA sits right on the critical path. Never promise linear speedups just by adding flows or threads.

## 10. Testing and Operations Checklist

### Correctness Testing

- [ ] Run sequential and parallel modes on the same snapshot; compare checksums, record counts, monetary totals, and business key sets.
- [ ] Force B to finish before A; verify reconcile/publish does not start prematurely.
- [ ] Inject mid-chunk failures in A or B; restart with the same identifying `JobParameters` and verify zero duplicate side effects.
- [ ] Run two concurrent jobs with different `run_key`s; verify complete staging/output isolation.
- [ ] Simulate deadlocks, timeouts, and API rate limits; verify bounded retries, backoff, and job status.
- [ ] Test custom exit statuses, transitions, and STOPPED/FAILED branches so incomplete data is never published accidentally.

### Performance Testing

- [ ] Capture sequential baseline durations for every step and the full job.
- [ ] Compare 1, 2, and more than 2 flows *only when additional independent stages exist*; monitor CPU, memory, GC, active/pending DB pool slots, and DB lock waits.
- [ ] Measure p50/p95/p99 total job duration, not just single-worker latency.
- [ ] Test load when multiple scheduled jobs overlap, checking max connections and external service quotas.
- [ ] Check post-join reconcile/publish duration: this can become the new bottleneck once the two branches speed up.
- [ ] Verify metrics tagged by `jobName`, `stepName`, `JobExecutionId`, `StepExecutionId`, and `run_key`; avoid high-cardinality IDs on every time-series metric if it causes cardinality explosion.

### Operational Indicators

| Indicator | What to inspect on anomalous spikes |
| --- | --- |
| One flow runs longer than historical p95 | Data skew, SQL execution plan, network/API latency, DB contention |
| Join/barrier duration stretches | Slowest branch, hung step, timeouts, retries |
| Active DB connections near cap | Total concurrency, pool sizing, long-running queries holding connections |
| Rising DB deadlocks/lock waits | Shared-table writes, overly broad transactions |
| Restart/duplicate errors | Checkpoints, business idempotency, job instance/run key |
| Output contains partial data | Premature publish, missing validation step, missing unique constraints |

## 11. Final Decision Matrix

| Observed condition | Should you use parallel Steps? | Next step |
| --- | --- | --- |
| Two or more distinct, independent stages reading a stable snapshot and writing separate outputs | **Yes, prioritize testing** | Use `split(TaskExecutor)`, join, and benchmark |
| Two independent stages sharing an already saturated DB | **Uncertain** | Profile/reduce I/O first; benchmark under realistic load |
| Step B needs committed results from A | **Do not run A and B concurrently** | Keep dependency `A → B` |
| One heavy ETL step needing dataset splitting | **Not the first choice** | Multi-threaded step or partitioning |
| Independent flows that must merge into one ordered output | **Yes, with a merge step** | Write separately/staging and merge after join |
| Stages call non-idempotent external APIs | **Not ready for production** | Add idempotency/compensation, then re-evaluate |
| Multiple independent stages but each step is tiny | **Usually unnecessary** | Keep sequential and avoid overhead |
| Each flow uses multi-worker partitioning | **Possible if resources are verified** | Sum total concurrency and bound all pools |

**Practical takeaway:** When choosing a scaling architecture, start from the **work dependency graph** and **bottleneck measurements**. Parallel steps fit when multiple independent flows can genuinely make progress concurrently. A complete design must include join points, safe staging/publishing, retry/restart management, resource budgeting, and production observability. `split` is a parallel orchestration tool; it does not by itself resolve data dependencies, distributed transactions, or business errors.

## References

- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): parallel steps and split flows, multi-threaded steps, partitioning.
- [Spring Batch Reference — Configuring a Step](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing.html): steps, chunks, and transactions.
- [Spring Batch Reference — Controlling Step Flow](https://docs.spring.io/spring-batch/reference/step/controlling-flow.html): conditional flows, splits, and flow control.
- [Spring Batch 5.2 API — FlowBuilder](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/job/builder/FlowBuilder.html): `split`, `add`, and `build`.
