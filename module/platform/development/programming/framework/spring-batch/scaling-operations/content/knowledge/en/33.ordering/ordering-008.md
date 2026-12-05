# Parallel Steps Have No Default Order in Spring Batch

## Learning Objectives

After this lesson, you will be able to:

- Explain why **parallel steps do not guarantee start or completion order** solely based on declaration order in Spring Batch configuration.
- Distinguish **flow order**, **step order within each flow**, **wall-clock completion order**, and **data order inside a step**.
- Use `Flow`, `FlowBuilder`, `split(TaskExecutor)`, `JobBuilder`, and `next(...)` in **Spring Batch 5.x / Java 17** to model genuine dependencies.
- Design dependency graphs (DAGs) and **barriers/joins**: independent branches run concurrently while aggregation steps wait for all preconditions.
- Identify race conditions when parallel steps concurrently write to tables, files, `JobExecutionContext`, shared resources, or read mutable inputs.
- Understand the roles of `JobRepository`, `StepExecution`, `ExitStatus`, transitions, restarts, and idempotency when one branch succeeds, slows down, or fails.
- Test concurrency deterministically using `CountDownLatch` and verified events, avoiding `Thread.sleep` or machine-speed assumptions.
- Measure throughput, tail latency, active worker counts, DB/CPU/I/O resources, and reconcile business outputs before deciding to parallelize.

## 1. A Very Common Misconception About Parallel Steps

In the **SPRING_BATCH_SCALING_OPERATIONS** module, we want to shorten an ETL job by running three independent steps simultaneously:

- `loadCustomersStep`: loads customer data into staging.
- `loadOrdersStep`: loads order data into staging.
- `loadProductsStep`: loads product data into staging.

Someone sees that the Spring Batch configuration declares `customersFlow` before `ordersFlow` and believes `loadCustomersStep` will **always start first** and finish before `loadOrdersStep` runs.

That belief **has no basis** when flows execute inside a `split` with a genuinely asynchronous `TaskExecutor`. Scheduling depends on thread pools, OS scheduling, GC, databases, networking, checkpoints, and resource contention. A step declared earlier can start later or finish after a step declared later.

~~~mermaid
sequenceDiagram
    participant J as Job / Split
    participant C as Customers Flow
    participant O as Orders Flow
    participant P as Products Flow
    J->>C: Submit
    J->>O: Submit
    J->>P: Submit
    Note over C,P: Order is decided by the scheduler
    O-->>J: Finishes first
    P-->>J: Finishes second
    C-->>J: Finishes last
~~~

**Two ideas must be kept separate:**

1. **Order required by business rules:** for example, `initializeSnapshotStep` must commit successfully before any reader queries the snapshot.
2. **Order observed in a single run:** for example, `loadOrdersStep` happened to finish earliest because its input was smaller.

Never mistake an observed schedule for an architectural guarantee.

## 2. Four Kinds of Order That Are Easily Confused

| Order Type | Example | What Is Actually Guaranteed? |
| --- | --- | --- |
| **Order between steps in one sequential flow** | `A.next(B)` | B depends on transition from A per declared flow |
| **Order between two flows in a split** | `split(executor).add(flowA,flowB)` | Both flows are scheduled to run concurrently; **no A-before-B guarantee** |
| **Chunk/item order inside a step** | Reader `ORDER BY id`, writer commits per chunk | Requires dedicated design; split does not order records |
| **Completion and result publication order** | `aggregateStep` after two branches | Requires explicit barriers and success checks, not log inference |

A flow with `start(stepA).next(stepB)` establishes a **dependency relationship** within that flow. When declaring two flows in a split, they are independent branches: the framework submits both to the executor, and each runs according to its own transitions.

### Declaration Order Differs From Execution Order

~~~text
Declared:
  split(Flow A, Flow B, Flow C)

Run 1:
  start B -> start A -> start C
  finish C -> finish B -> finish A

Run 2:
  start A -> start C -> start B
  finish B -> finish A -> finish C
~~~

These are **possible** schedules, not mandatory Spring Batch execution sequences. If the executor has only one worker thread, all flows may queue and run nearly sequentially; yet that is still **not a business ordering contract** worth relying on.

### Another Confusion: Parallel Steps Are Not Multi-Threaded Steps

- **Parallel steps**: multiple `Step`s belonging to separate `Flow`s can run concurrently. Each step has its own `StepExecution` and context.
- **Multi-threaded step**: one chunk-oriented step uses an executor to run chunks within the same `StepExecution`, introducing its own thread-safety requirements.
- **Partitioning**: one worker step gets multiple `StepExecution`s for distinct input ranges.
- **Remote chunking**: the manager typically reads and sends chunks to workers, creating no automatic ordering across business steps.

Each model scales throughput yet carries **different ordering, state, and restart semantics**.

## 3. What Is Guaranteed Inside a Sequential Flow?

Suppose an application requires:

~~~text
validateSourceStep -> captureSnapshotStep -> publishManifestStep
~~~

A sequential flow models causality: the next step is considered only when the prior step's transition permits it.

~~~java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.job.flow.Flow;
import org.springframework.batch.core.job.flow.support.SimpleFlow;
import org.springframework.batch.core.job.builder.FlowBuilder;
import org.springframework.beans.factory.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class SequentialPreparationFlowConfig {

    @Bean
    Flow preparationFlow(
            Step validateSourceStep,
            Step captureSnapshotStep,
            Step publishManifestStep) {

        return new FlowBuilder<SimpleFlow>("preparationFlow")
                .start(validateSourceStep)
                .next(captureSnapshotStep)
                .next(publishManifestStep)
                .build();
    }
}
~~~

Under the default transitions in this example, `captureSnapshotStep` will not start before `validateSourceStep` completes along a valid transition path. If the first step fails and the flow has no error-handling transition to proceed, execution does not reach the next step.

**Inspect transition configurations**, not just API names. A flow with `on("FAILED").to(recoveryStep)` or custom branches can intentionally route past errors per business logic. Do not claim “every `FAILED` absolutely blocks every subsequent step” when custom transitions exist.

### Time Does Not Create Dependencies

Never write:

~~~java
// Illustrative anti-pattern, not a coordination rule:
Thread.sleep(5000);
consumeSharedData();
~~~

Sleeping five seconds in a later step does not guarantee the earlier step has committed. Under heavy load, DB locks, GC, or failover, the earlier step might take 30 seconds. Dependencies must be expressed via **flow edges** or a durably verified readiness protocol, never guessed delays.

## 4. Split Flows: Concurrent Execution, No Ordering Promise

In Spring Batch 5.x, `FlowBuilder` can construct a **split flow** submitting multiple sub-flows to a `TaskExecutor`.

Example using Java 17:

~~~java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.job.flow.Flow;
import org.springframework.batch.core.job.flow.support.SimpleFlow;
import org.springframework.batch.core.job.builder.FlowBuilder;
import org.springframework.core.task.TaskExecutor;
import org.springframework.beans.factory.annotation.Bean;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Configuration;

@Configuration
class ParallelLoadFlowsConfiguration {

    @Bean("customersFlow")
    Flow customersFlow(
            @Qualifier("loadCustomersStep") Step loadCustomersStep) {
        return new FlowBuilder<SimpleFlow>("customersFlow")
                .start(loadCustomersStep)
                .build();
    }

    @Bean("ordersFlow")
    Flow ordersFlow(
            @Qualifier("loadOrdersStep") Step loadOrdersStep) {
        return new FlowBuilder<SimpleFlow>("ordersFlow")
                .start(loadOrdersStep)
                .build();
    }

    @Bean("productsFlow")
    Flow productsFlow(
            @Qualifier("loadProductsStep") Step loadProductsStep) {
        return new FlowBuilder<SimpleFlow>("productsFlow")
                .start(loadProductsStep)
                .build();
    }

    @Bean("parallelLoads")
    Flow parallelLoads(
            @Qualifier("customersFlow") Flow customers,
            @Qualifier("ordersFlow") Flow orders,
            @Qualifier("productsFlow") Flow products,
            @Qualifier("batchParallelExecutor") TaskExecutor executor) {

        return new FlowBuilder<SimpleFlow>("parallelLoads")
                .split(executor)
                .add(customers, orders, products)
                .build();
    }
}
~~~

`.add(customers, orders, products)` does **not** mean customers must finish before orders. If the executor allows three concurrent tasks, all three flows overlap; actual timing depends on the scheduler and resources.

### Choosing a Bounded Executor Instead of Unbounded Threads

~~~java
import org.springframework.beans.factory.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
class ParallelExecutorConfiguration {

    @Bean("batchParallelExecutor")
    ThreadPoolTaskExecutor batchParallelExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(3);
        executor.setMaxPoolSize(3);
        executor.setQueueCapacity(3);
        executor.setThreadNamePrefix("batch-flow-");
        executor.initialize();
        return executor;
    }
}
~~~

This configures three illustrative slots for three independent flows. `ThreadPoolTaskExecutor` uses a bounded queue to prevent uncontrolled thread growth. In production, review rejection policies, shutdown lifecycle, JDBC connection limits, and whether one flow waits on another — **do not assume a bigger pool is always better**.

**Note:** `SimpleAsyncTaskExecutor` can work for demos, yet must not be confused with a true bounded, reusable thread pool. Constrain concurrency according to DB, CPU, broker, and system-wide resource quotas.

## 5. Join/Barrier: Waiting for Branches Before Aggregating

If the business requires **customers, orders, and products to all be ready before building the report**, place an aggregation step **after the split**.

~~~mermaid
flowchart LR
    PRE["prepareSnapshotStep"] --> SPLIT{"Split"}
    SPLIT --> C["loadCustomersStep"]
    SPLIT --> O["loadOrdersStep"]
    SPLIT --> P["loadProductsStep"]
    C --> JOIN["Join / check exit status"]
    O --> JOIN
    P --> JOIN
    JOIN --> AG["aggregateReportStep"]
    AG --> PUB["publishReportStep"]
~~~

One way to express this in the Spring Batch 5.x Job DSL:

~~~java
import org.springframework.batch.core.Job;
import org.springframework.batch.core.Step;
import org.springframework.batch.core.job.flow.Flow;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.job.flow.support.SimpleFlow;
import org.springframework.batch.core.job.builder.FlowBuilder;
import org.springframework.batch.core.job.builder.JobBuilder;
import org.springframework.beans.factory.annotation.Bean;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Configuration;

@Configuration
class SplitJoinJobConfiguration {

    @Bean("reportWorkflow")
    Flow reportWorkflow(
            @Qualifier("prepareSnapshotStep") Step prepare,
            @Qualifier("parallelLoads") Flow parallelLoads,
            @Qualifier("validateAllInputsStep") Step validate,
            @Qualifier("aggregateReportStep") Step aggregate,
            @Qualifier("publishReportStep") Step publish) {

        return new FlowBuilder<SimpleFlow>("reportWorkflow")
                .start(prepare)
                .next(parallelLoads)
                .next(validate)
                .next(aggregate)
                .next(publish)
                .build();
    }

    @Bean("orderingJob")
    Job orderingJob(
            JobRepository jobRepository,
            @Qualifier("reportWorkflow") Flow workflow) {
        return new JobBuilder("orderingJob", jobRepository)
                .start(workflow)
                .end()
                .build();
    }
}
~~~

**Code walkthrough:** `prepare` is an upstream dependency. `parallelLoads` is a flow containing a split, which exits only once branches reach terminal states per flow aggregation/transitions. `validate`, `aggregate`, and `publish` sit **after** the split. When aggregation requires **all branches to succeed**, verify your exact exit-status aggregation semantics and transitions rather than custom-mapping every failure to `COMPLETED`.

**Verify builder syntax for your minor version** and application transitions. The snippet builds an explicit `Flow` for sequential `prepare → parallelLoads → validate → aggregate → publish`, then passes that flow into `JobBuilder` for clear transition control. It illustrates the core ordering relationships; full dependency injection, transactions, and tests are omitted.

### A Barrier Does Not Prove Data Correctness

A split completing successfully **does not prove** each branch wrote all required business keys. If `loadOrdersStep` had a skip policy dropping records or a writer persisted the wrong version, status `COMPLETED` can still occur.

Ahead of `aggregateReportStep`, validate:

- Snapshot/version consistency across all three branches.
- Expected record counts and valid output counts.
- Uniqueness and absence of missing/extra business keys.
- Committed `READY` markers/manifests for each branch.
- Zero remaining mandatory retries/DLQ items per business policy.

If validation is a separate step, place `validateAllInputsStep` after the split and before aggregation.

## 6. When Genuine Dependencies Exist, Never Place Them in Parallel Branches

A common design mistake:

~~~text
Flow A: buildCustomerIndexStep
Flow B: enrichOrdersUsingCustomerIndexStep

Putting both into a split.
~~~

`enrichOrdersUsingCustomerIndexStep` **depends on** the output of `buildCustomerIndexStep`. You cannot run them “at the same time and hope the index finishes in time”. Depending on scheduling, B may query an empty table, read a partial index, hit unready constraints, or produce inconsistent results.

Correct approach:

~~~mermaid
flowchart TD
    A["buildCustomerIndexStep"] --> B["enrichOrdersUsingCustomerIndexStep"]
    A --> C["buildProductIndexStep"]
    B --> JOIN["Join"]
    C --> JOIN
    JOIN --> P["publishStep"]
~~~

If business logic requires step A to finish before both B and C, place A **before the split**, then run B and C in parallel. If only B depends on A while C is independent, configure:

~~~text
Flow 1: A -> B
Flow 2: C

split(Flow 1, Flow 2) -> join -> publish
~~~

In the second layout, C can run before A, while B only runs after A. That is a **partial order**, not a global total order.

### Decision Rules

- If two steps have a **producer → consumer** relationship over mutable data, **serialize** them by default or implement an explicit version/readiness protocol.
- If two steps read the same **immutable snapshot**, write to independent destinations/namespaces, and share no mutable dependencies, they are strong candidates for parallel execution.
- If two steps are logically concurrent yet hammer the same DB/index, benchmark them because contention can make parallel execution **slower than sequential**.

## 7. Model Dependencies as a DAG Instead of “Code Declaration Order”

A batch workflow is typically a directed acyclic graph (DAG):

~~~mermaid
flowchart TD
    CAP["captureSnapshot"] --> VALID["validateSnapshot"]
    VALID --> LA["loadCustomers"]
    VALID --> LB["loadOrders"]
    VALID --> LC["loadProducts"]
    LA --> MERGE["reconcileStaging"]
    LB --> MERGE
    LC --> MERGE
    MERGE --> PUB["publishReport"]
~~~

The DAG states explicitly:

1. `captureSnapshot` precedes `validateSnapshot`.
2. `validateSnapshot` precedes every load step.
3. `loadCustomers`, `loadOrders`, and `loadProducts` share no direct dependency edge, so they can run in parallel.
4. `reconcileStaging` waits for all branches.
5. `publishReport` runs only after reconciliation succeeds.

### Partial Order and “Happens-Before”

Within a sequential flow, transitions establish workflow-level dependencies. Within a split, **declaration order creates no happens-before relationship** between sibling flows.

An application must never trust log clocks:

~~~text
10:00:00.001 ordersFlow STARTED
10:00:00.002 customersFlow STARTED
10:00:00.050 customersFlow COMPLETED
10:00:00.100 ordersFlow COMPLETED
~~~

This log describes **one execution**, not a guarantee that customers always finishes before orders next time. In distributed deployments, clock skew across hosts further invalidates log timestamps for causal ordering.

Use **flow transitions**, conditional database transactions/markers, or messaging protocols with explicit correlation/ACKs to enforce dependencies — never log timestamps or console output order.

## 8. Resource Contention and Shared Data Hazards

Parallel steps isolate `StepExecution`s, yet **do not** automatically isolate all resources.

| Resource | Race Condition or Bottleneck | Mitigation |
| --- | --- | --- |
| Same output table | Two branches insert/update same business key | Partition namespaces/keys, unique constraints, idempotent writes, lock where needed |
| Same file path | Two writers truncate/append concurrently, corrupting file | Write per-branch temp/versioned files, merge after join |
| Same `JobExecutionContext` | Two branches write same key; last-writer-wins or lost updates | Never use as shared synchronization; keep per-step keys and merge after join |
| Same mutable singleton bean | Non-thread-safe counters/lists/caches | Immutable data, thread-safe components, clear scope and ownership |
| Same JDBC pool | Pool exhaustion, rising waits/timeouts | Bounded concurrency and cluster-wide connection budgets |
| Same DB row/aggregate | Locks/deadlocks and lost updates | Proper isolation, deterministic ownership, reduce after barrier |
| Same broker topic/queue | Redeliveries, out-of-order events | Correlation/key ordering, deduplication, per-stream sequences if needed |
| Same staging schema | Readers see incomplete data | Versioned snapshots or atomically published READY markers |

### Never Use `JobExecutionContext` as a Synchronization Barrier

Common pitfall:

~~~java
// Anti-pattern: placed in two parallel steps.
jobExecution.getExecutionContext().put("stage.ready", true);

// Another step immediately reads:
boolean ready = jobExecution.getExecutionContext()
        .getBoolean("stage.ready");
~~~

`ExecutionContext` is restart metadata, **not a distributed lock, latch, or transactional message bus**. A key written into heap by one step does not prove its output table committed; two branches mutating the same key cause lost updates or broken publication order.

Keep local state in each step's `StepExecutionContext`; after the barrier, read committed outputs from DB/object storage and promote to job-level context only when genuinely needed under an explicit lifecycle. With remote workers, durable coordination is mandatory instead of shared in-memory references.

## 9. Business Example: Versioned Staging and Publish After All Branches Succeed

Suppose Customers, Orders, and Products must load into three staging tables, and only a complete report may be **published**.

A PostgreSQL model:

~~~sql
CREATE TABLE batch_snapshot (
    snapshot_id VARCHAR(100) PRIMARY KEY,
    state VARCHAR(20) NOT NULL
        CHECK (state IN ('BUILDING', 'READY', 'EXPIRED'))
);

CREATE TABLE batch_stage_completion (
    snapshot_id VARCHAR(100) NOT NULL
        REFERENCES batch_snapshot(snapshot_id),
    stage_name VARCHAR(50) NOT NULL,
    expected_count BIGINT NOT NULL CHECK (expected_count >= 0),
    committed_count BIGINT NOT NULL CHECK (committed_count >= 0),
    validated BOOLEAN NOT NULL DEFAULT FALSE,
    PRIMARY KEY (snapshot_id, stage_name)
);

CREATE TABLE batch_report_publication (
    snapshot_id VARCHAR(100) PRIMARY KEY
        REFERENCES batch_snapshot(snapshot_id),
    published_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
~~~

Each branch writes to its own output table tagged with `snapshot_id` and primary/unique business keys. After committing and reconciling data, the branch updates `batch_stage_completion` for its `stage_name`.

**Never** set `validated=true` before the branch's entire output has committed under its ordering/transaction contract. If data loads across multiple transactions, write the marker only after completion checks pass and never prematurely while chunks remain in flight.

### Post-Barrier Validation Step

~~~sql
SELECT stage_name, expected_count, committed_count, validated
FROM batch_stage_completion
WHERE snapshot_id = :snapshotId
ORDER BY stage_name;
~~~

A gate query specifically checking all three stages:

~~~sql
WITH required(stage_name) AS (
    VALUES ('customers'), ('orders'), ('products')
)
SELECT r.stage_name
FROM required r
LEFT JOIN batch_stage_completion c
  ON c.snapshot_id = :snapshotId
 AND c.stage_name = r.stage_name
WHERE c.stage_name IS NULL
   OR c.validated IS DISTINCT FROM TRUE
   OR c.expected_count IS DISTINCT FROM c.committed_count;
~~~

Expect **0 rows**. This query verifies properly recorded markers and real data counts rather than blind self-reporting. In production, also verify business-key/version reconciliation rather than counts alone.

Once the gate passes, `publishReportStep` inserts/updates a publication record keyed by `snapshot_id` to prevent duplicate publication on restart. Example:

~~~sql
INSERT INTO batch_report_publication(snapshot_id)
VALUES (:snapshotId)
ON CONFLICT (snapshot_id) DO NOTHING;
~~~

**A publication marker does not automatically make external effects exactly-once.** If publishing sends emails or messages, pair it with a transactional outbox/ledger, correlation keys, and target deduplication.

### Why Is This Better Than Sleeping?

Data readiness rests on **commits and verification**, not on guessing that an earlier worker “probably ran for a few seconds”. Variance between fast and slow executions never alters correctness.

## 10. Outcomes When One Branch Is Slow or Fails

Three situations to distinguish:

| Situation | What Can Happen | What Should the Post-Split Step Do? |
| --- | --- | --- |
| A finishes early, B/C still running | Split cannot converge to a final result yet | Wait for branches per lifecycle |
| B fails, A/C finish | Aggregated flow status depends on aggregation rules and transitions | Do not publish if all branches are required |
| A/C finish, B stops intentionally | Partial staging may already have committed | Rely on restart/cleanup states and durable gates |

Never equate “the split returned an exit status” with “every step wrote all data”. Whenever the business requires all three stages to succeed, **post-split validation** is an essential safeguard.

### Fail-Fast Does Not Always Immediately Cancel Every Branch

If one flow hits `FAILED`, sibling flows **may keep running** and committing output until cancellation/coordination takes effect. Never assume a failure automatically rolls back independent transactions already committed in sibling flows.

For example, `loadCustomersStep` fails after 10 chunks while `loadOrdersStep` is 80% done. You may need to retain staging by `snapshot_id` for safe restart/cleanup. If the business requires all-or-nothing visibility, design versioned snapshot publication, compensation, or appropriately scoped transaction boundaries; **no single transaction spans all parallel flows** merely because they share a Job.

### `ExitStatus` and `BatchStatus`

`BatchStatus` tracks the lifecycle of a `StepExecution`/`JobExecution`, while `ExitStatus` can be customized to steer transitions. Misusing wildcard/catch-all transitions can let a flow proceed past an error state.

Instead of “seeing `COMPLETED` on one step means publish”, define **accepted statuses per branch** and validate output data after the join.

## 11. Ordering Within a Single Step Remains an Independent Problem

Even when steps execute sequentially, item ordering inside a step is not automatically preserved under concurrency.

For example, a reader pulling transactions from a database:

~~~sql
SELECT transaction_id, account_id, event_at, amount
FROM transaction_snapshot
WHERE snapshot_id = :snapshotId;
~~~

Without `ORDER BY`, never assume rows return in primary key order. Even with:

~~~sql
ORDER BY event_at, transaction_id
~~~

under multi-threaded chunk processing, chunk processing/commit order can differ from reader emission order. If business logic demands “increment balances in transaction order”, adding `ORDER BY` and cranking up concurrency freely will break it.

### Global Order Differs From Per-Key Local Order

| Requirement | Potentially Suitable Architecture |
| --- | --- |
| Output is just a record set; order irrelevant | Parallel split flows/partitioning, idempotent writer |
| Every event for an account must follow order | Keyed partitioning by account + sequence, sequential per key |
| System-wide total order needed | Single serialization point, sequence coordinator, or ordered commit protocol |
| Aggregation step needed after multiple sources | Split + join/barrier + reconciliation |

Enable concurrent execution only when **operations are commutative/independent or the ordering contract is explicitly protected**. Extra threads are never “free” when strict total order is required.

## 12. `StepExecution` and `ExecutionContext` When Steps Run in Parallel

One `JobInstance` can accumulate multiple `JobExecution`s across restarts. Each step has its own `StepExecution` and `StepExecutionContext`; `JobRepository` stores metadata for observability and recovery.

~~~text
JobInstance: nightly-report(snapshotId=snap-20261125)
└── JobExecution 17
    ├── preparationStep       COMPLETED
    ├── loadCustomersStep     COMPLETED
    ├── loadOrdersStep        FAILED
    ├── loadProductsStep      COMPLETED
    └── aggregateReportStep   NOT STARTED
~~~

This illustrates state when one branch fails. `aggregateReportStep` must not run on the success path when a mandatory branch failed. Across restarts, completed step metadata must be preserved so the framework applies restart policies instead of re-reading everything like a brand-new job.

### Never Use `JobExecutionContext` as a Global Coordination Variable

Concurrent branches can access the same job execution context. Yet a context map is not a cross-thread or cross-JVM synchronization/transaction primitive.

Anti-pattern:

~~~java
// Flow A
jobExecution.getExecutionContext()
        .putString("currentSource", "customers");

// Flow B
jobExecution.getExecutionContext()
        .putString("currentSource", "orders");

// Flow C
String source = jobExecution.getExecutionContext()
        .getString("currentSource");
~~~

`currentSource` depends on whichever branch wrote last; there is no guarantee C sees `customers` or `orders`. Even with a thread-safe map, **last-writer-wins semantics do not create proper dependencies**. Persisting `JobExecutionContext` to the repository does not turn a key into a distributed lock or message queue either.

Better approach:

- Store step-local state in `StepExecutionContext`: reader cursors, `snapshotId`, partition ranges.
- Write branch outputs to DB/object namespaces keyed by `(snapshotId,stageName,recordId)` or equivalent.
- After the join, a validator step queries committed outputs/markers and builds combined results.
- When promoting keys from step context to job context via `ExecutionContextPromotionListener`, never let two branches promote the same key relying on write order; use distinct keys and merge after the barrier.

### Metadata Is Not a Global Clock

`StepExecution.startTime` and `endTime` aid observability, yet recorded timestamps are subject to cross-host clock skew, repository latency, and DB precision. Never use step timestamps to decide which event “happened first” when the business needs deterministic total ordering.

## 13. Retry/Restart: One Branch Succeeds, Another Fails

Suppose flows A and B run in parallel. A commits `customers` completely, while B processes `orders` up to chunk 105 and crashes. Within the same `JobInstance` on restart:

~~~text
Initial run:
  prepareSnapshotStep  COMPLETED
  loadCustomersStep    COMPLETED
  loadOrdersStep       FAILED
  aggregateStep        not started

Restart:
  prepareSnapshotStep  usually skipped
  loadCustomersStep    usually skipped per restart policy
  loadOrdersStep       resumes from appropriate checkpoint
  aggregateStep        runs only after preconditions complete
~~~

The word “usually” matters because `allowStartIfComplete`, `startLimit`, step transitions, and custom policies can alter behavior.

**Never** generate a new identifying `run.id` and call it a restart: a new `JobInstance` re-runs all branches and can re-trigger prior side effects. Intentional full reprocessing needs separate data, idempotency, and reconciliation planning.

### What Must Remain Stable Across Restarts

1. Input snapshots/manifests and versions read by each branch.
2. Step/flow names while historical metadata and checkpoints are still interpreted.
3. Reader ordering, cursor states, and serialized `ExecutionContext`s.
4. Business keys used for deduplication/UPSERTs or external operation ledgers.
5. Rules publishing stage READY only after full output commits.
6. Post-join transitions: never publish while mandatory inputs remain incomplete.

### Branch A Succeeding Does Not Roll Back When Branch B Fails

A's chunks have their own transactions and commits. B failing **does not automatically roll back** A's output. For atomic report-level visibility, use **versioned staging + publish markers**: branches commit into an unpublished snapshot version, and a single post-join publish step switches visibility.

If branches update external systems, compensating transactions may be required; never stretch one giant multi-hour transaction across parallel steps, as locks, connection timeouts, and consistency degrade severely.

### When a Manager/Job Node Crashes

A `JobExecution` can be left in `STARTED` if the process dies before writing its final status. Never manually hack `BATCH_*` tables to force a restart; follow a runbook confirming the old process is dead, recover state via your Spring Batch version's management tooling, and reconcile already-committed chunks.

## 14. Inspect Scheduling With Traces, Never Depend on Traces

To verify parallel steps **can** overlap in time, record start/end events using thread-safe tools; however, one trace proves only one execution.

Java 17 listener example for testing/investigation within **one JVM**:

~~~java
import java.time.Instant;
import java.util.Queue;
import java.util.concurrent.ConcurrentLinkedQueue;

import org.springframework.batch.core.ExitStatus;
import org.springframework.batch.core.StepExecution;
import org.springframework.batch.core.StepExecutionListener;

record StepEvent(
        String stepName, String phase, Instant at,
        long threadId) {}

public final class StepTimelineListener
        implements StepExecutionListener {

    private final Queue<StepEvent> events =
            new ConcurrentLinkedQueue<>();

    @Override
    public void beforeStep(StepExecution stepExecution) {
        events.add(new StepEvent(
                stepExecution.getStepName(),
                "START",
                Instant.now(),
                Thread.currentThread().getId()));
    }

    @Override
    public ExitStatus afterStep(StepExecution stepExecution) {
        events.add(new StepEvent(
                stepExecution.getStepName(),
                "END",
                Instant.now(),
                Thread.currentThread().getId()));
        return stepExecution.getExitStatus();
    }

    public Queue<StepEvent> events() {
        return events;
    }
}
~~~

This listener uses `ConcurrentLinkedQueue` because branches invoke it concurrently; sharing an unsynchronized `ArrayList` causes data races.

In production, never retain unbounded item/step events on the heap. Emit structured logs or cardinality-controlled metrics. `threadId` is only an in-JVM signal, not a cluster-wide identifier; add instance/worker IDs for distributed correlation.

**Never use START/END events to assert business ordering.** A having a smaller timestamp than B is no contract for future runs. Returning `ExitStatus` in a listener does not create business correctness; return the framework status as shown to avoid corrupting transitions.

## 15. Testing Concurrency Properly: Synchronize With `CountDownLatch`

A test using `Thread.sleep(200)` and asserting B started “before 200 ms” is flaky: CI runners slow down, DB load varies, and GC pauses are unpredictable. Instead, use a **latch** to prove both flows entered their tasklets before allowing them to exit.

### Test Double Proving Execution Overlap

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

import org.springframework.batch.core.step.tasklet.Tasklet;
import org.springframework.batch.repeat.RepeatStatus;

public final class ParallelStartGate {

    private final CountDownLatch bothStarted =
            new CountDownLatch(2);
    private final CountDownLatch allowFinish =
            new CountDownLatch(1);

    public Tasklet probedTasklet() {
        return (contribution, chunkContext) -> {
            bothStarted.countDown();

            if (!allowFinish.await(10, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                        "Parallel-start test timed out");
            }

            return RepeatStatus.FINISHED;
        };
    }

    public boolean bothStartedInTime()
            throws InterruptedException {
        return bothStarted.await(5, TimeUnit.SECONDS);
    }

    public void release() {
        allowFinish.countDown();
    }
}
~~~

Create **two differently named Steps** sharing the same gate to prove both entered `Tasklet.execute`. An integration test runs `JobLauncher` on another thread:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import org.springframework.batch.core.BatchStatus;
import org.springframework.batch.core.Job;
import org.springframework.batch.core.JobExecution;
import org.springframework.batch.core.JobParametersBuilder;
import org.springframework.batch.core.launch.JobLauncher;

class ParallelStepsIntegrationTest {

    private final JobLauncher launcher;
    private final Job job;
    private final ParallelStartGate gate;

    ParallelStepsIntegrationTest(
            JobLauncher launcher,
            Job job,
            ParallelStartGate gate) {
        this.launcher = launcher;
        this.job = job;
        this.gate = gate;
    }

    @Test
    void twoSplitBranchesCanEnterTheirTaskletsTogether()
            throws Exception {

        var params = new JobParametersBuilder()
                .addString("runKey", UUID.randomUUID().toString())
                .toJobParameters();

        CompletableFuture<JobExecution> run =
                CompletableFuture.supplyAsync(() -> {
                    try {
                        return launcher.run(job, params);
                    } catch (Exception e) {
                        throw new CompletionException(e);
                    }
                });

        try {
            assertTrue(gate.bothStartedInTime(),
                    "Both flow branches should reach tasklets");
        } finally {
            // Do not let test thread hang the job if assertion fails.
            gate.release();
        }

        JobExecution execution =
                run.get(30, TimeUnit.SECONDS);

        assertEquals(BatchStatus.COMPLETED,
                execution.getStatus());
    }
}
~~~

This is an **illustrative integration test skeleton**: the test harness must provide `JobLauncher`/`Job`/`ParallelStartGate` via a Spring test context or fixture; both Steps use `gate.probedTasklet()` and sit on **distinct branches** of the split. The test will not run standalone without bean wiring, transaction manager, and repository setup.

### Example Creating Two Probe Steps

~~~java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.transaction.PlatformTransactionManager;

Step probeStep(
        String name, JobRepository repository,
        PlatformTransactionManager tx,
        ParallelStartGate gate) {

    return new StepBuilder(name, repository)
            .tasklet(gate.probedTasklet(), tx)
            .build();
}

// Each branch uses a distinct Step name:
// probeStep("branchA", repository, tx, gate)
// probeStep("branchB", repository, tx, gate)
~~~

**Critical condition:** the split executor must have at least two execution slots and must not be starved by other tasks. With a single-thread pool, the test times out — proving the flows cannot run concurrently under that configuration, **not that the framework has a default order**.

### Concurrency Overlap Tests Alone Do Not Prove Order-Independence

This test proves **overlap capability**, not correctness under all schedules. Add tests deliberately making A slow / B fast and B slow / A fast; outputs must stay identical. Never write a test requiring “B must always finish before A” unless an explicit dependency was designed.

### Deterministic Barrier Testing

Make both branch tasklets block on latches. While the latches remain unreleased, `aggregateStep` **must not record any started marker**. Only after releasing the latches and both branches succeeding may aggregation start.

An `AtomicBoolean aggregateStarted` works as an in-JVM probe; pair it with durable DB markers in integration tests to verify final state, especially under remote deployments.

## 16. Failure Testing: One Branch `FAILED`, Another Still Running

Simulate two flows:

~~~text
Flow A:
  loadCustomersStep (succeeds after 1 second)

Flow B:
  loadOrdersStep (commits 20 chunks, then FAILED)

After split:
  aggregateReportStep
~~~

Depending on flow-status aggregation, transitions, and policies, steps after the split are blocked or routed to error handling. **Business requirement:** `aggregateReportStep` must never publish a complete report while `orders` is incomplete.

Tests should verify:

- `loadCustomersStep` may have committed its own output rather than rolling back automatically when orders fails.
- `loadOrdersStep` leaves valid metadata/chunk checkpoints and an unchanged input snapshot.
- The split does not falsely resolve to the success path when a mandatory branch fails.
- Post-split validation inspects all three stage markers, not just one step's `COMPLETED` status.
- Restart reuses the same `JobInstance`; completed steps obey restart policies.
- After restart and reconciliation, publication occurs once per business key.

### Dangerous Trap: Catching Errors to Force `COMPLETED`

If a tasklet catches all exceptions, logs, and returns `RepeatStatus.FINISHED`, or a custom listener rewrites `ExitStatus` to `COMPLETED`, the framework treats the branch as successful even when data is missing. That is **not flow orchestration** — it is hiding failures.

Intentional error handling distinguishes retryable vs. non-retryable errors, explicit skip policies, business validation, and separate publication states. For financial outputs or reports needing completeness, disallow silent skips.

## 17. Data-Driven Dependency Coordination: Versioned Events/Markers

When the full pipeline cannot live inside a single Job (e.g., each source is a separate service), protect dependencies with **durable readiness markers** instead of thread scheduling.

Example:

~~~text
Snapshot: snap-20261125
Stage: customers
  status = READY
  source_version = v23
  committed_count = 200000
  validated = true

Stage: orders
  status = READY
  source_version = v23
  committed_count = 300000
  validated = true

Stage: products
  status = READY
  source_version = v23
  committed_count = 50000
  validated = true
~~~

An aggregation step consumes only stages matching **the exact same snapshot/source version**, running only once all three have committed and validated. Markers are durable records tied to real data, never booleans in a cache or `JobExecutionContext`.

### Avoiding TOCTOU When Reading Markers

Dangerous sequence:

1. Check all three markers are `READY`.
2. Another service deletes or mutates staging data.
3. The aggregation step reads mutated data.

Safer design:

- Keep staging **immutable per version** once marked READY.
- Aggregation steps read strictly by pinned `snapshotId`/version.
- Publication uses unique keys or conditional pointer swaps to avoid inconsistent overwrites.
- Tie readiness checks to appropriate transaction isolation or validation protocols.

**Markers without immutable inputs and retention still suffer races** even when split/join flow edges are right.

### Event Ordering in Distributed Systems

If branch A publishes `StageReady` via a broker, branch B could receive the event before A's DB transaction commits unless a transactional outbox is used. Use an outbox or guaranteed publish-after-commit mechanism, and have consumers check versions/idempotency. Never assume brokers provide global ordering across topics/partitions or distinct producers.

## 18. Choosing Parallel Scope Without Breaking Business Order

| Task | Can Run in Parallel? | Conditions |
| --- | --- | --- |
| Load Customers and Products from two immutable snapshots | **Yes** | Independent outputs, no shared mutable namespace |
| Load Orders after Customer dimensions are READY | **Not in parallel with dimension prep** if direct lookup is required | Use A → B dependency |
| Create index and run query relying on index | Depends on requirements | If query requires index presence/readiness, wait for completion |
| Load two independent days into a table keyed by `(date,id)` | **Yes**, if data/resources allow | Partition cleanly by key, idempotent writer |
| Two steps updating one global balance | Needs serialization/ledger or safe addition | Prevent lost updates; define transaction/ordering rules |
| Generate three independent reports then ZIP them | **Yes for the three branches** | ZIP/manifest runs only after join |
| Emit sequenced events for the same account | Do not freely reorder | Keyed serialization / sequence gates |
| Process snapshot via multi-worker partitioning | **Yes**, if items are independent | No total order needed, or per-key ordering enforced |

### When to Use Parallel Steps vs. Partitioning?

If three steps represent genuinely distinct business logic/datasets (loading customers, orders, products), **parallel steps with split flows** are natural. If one transformation splits 100 million records into ranges, **partitioning** is usually the better abstraction, assigning each range its own `StepExecution`.

If all items strictly require global total order, a single ordered reader/consumer or a final serialization stage makes more sense. Never force multi-threading when ordering overhead outweighs throughput gains.

## 19. Measure Actual Gains Instead of Counting Branches

Suppose two independent steps run:

~~~text
Sequential:
  A = 12 minutes
  B = 8 minutes
  Total = 20 minutes, excluding shared overhead.

Ideal parallel:
  max(A,B) = 12 minutes, plus split/join overhead.

With DB/I/O contention:
  A stretches to 17 minutes,
  B stretches to 13 minutes.
  Parallel total = 17 minutes + overhead.
~~~

Ideally, a split reduces total duration from roughly `T_A + T_B` toward `max(T_A,T_B)` for two independent branches. However, resource contention, DB locks, pool saturation, GC, and metadata overhead can erode gains significantly.

### Metrics to Observe

| Group | Example Metrics | Purpose |
| --- | --- | --- |
| Flow timing | Per-branch start/end/duration | Spot stragglers; **never treat as dependency** |
| Job timing | End-to-end duration including prepare/join/reconcile | Evaluate true SLA |
| Worker concurrency | Active executor threads and queue depth | Confirm real overlap |
| Reader | Read count/s, remaining snapshot items | Verify input supply vs. drain |
| Business output | Unique commits/s, missing/extra keys | Useful goodput and correctness |
| Step metadata | `READ_COUNT`, `WRITE_COUNT`, `COMMIT_COUNT`, `ROLLBACK_COUNT` | Diagnose progress and retries |
| DB | Active/pending connections, lock waits, commit latency | Shared-resource bottlenecks |
| JVM | CPU/GC/heap/throttling | GC pauses or CPU throttling |
| Broker | Queue depth, redeliveries, reply latency | Distributed ordering risk |
| Restart | RTO, replayed chunks, version mismatches | Safe recovery |

A split step may boost initial throughput while DB backlogs build up, worsening end-of-job latency. Benchmarks must track **sustained goodput** and tail latency across multiple runs, not merely peak items/s.

### Resource Budgeting

If three flows simultaneously open `JdbcCursorItemReader`s and writer transactions, consumed DB connections can exceed the flow count. With remote workers, total cross-JVM connections can exhaust DB limits even with small per-pod pools. Size executors/pools from measured capacity while reserving headroom for `JobRepository`.

## 20. Pre-Production Ordering Test Matrix

A system with split flows must be tested across **diverse execution schedules**, never observing A finish before B once and assuming that order is permanent.

| Scenario | How to Test | Expected Outcome |
| --- | --- | --- |
| A starts slower than B | Hold A with latch, let B enter tasklet | B starts ahead of A within the same split |
| B finishes before A | Block A pre-commit, complete B | Post-join downstream does not publish yet |
| Single-thread pool | One-slot executor | Runs nearly sequentially, yet never treated as a dependency |
| A `FAILED` while B keeps running | Fail A after 10 chunks | Downstream gate never publishes incomplete data |
| A intentionally `STOPPED` | Stop via proper API | Restart state and committed data preserved |
| Manager crashes after B commits | Kill manager before reply | Recover metadata without duplicate side effects |
| Two branches write same job-context key | Inject conflict in test | Never rely on last-writer-wins |
| Two branches write same output key | Insert two business records with same key | Unique constraint/ledger guards or fails cleanly |
| `READY` marker written prematurely | Write marker before output finishes | Post-join validation catches missing data |
| A uses snapshot v1, B uses v2 | Force version skew | Downstream blocks publication |
| Restart after A `COMPLETED`, B `FAILED` | Reuse same identifying params | B resumes; A follows restart policy |
| Step names change across versions | Rolling deployment | Compatibility or migration tested |
| One branch holds 90% of data | Introduce straggler | Job waits for remaining branch; no premature publish |
| Worker out-of-order events | Invert message order | Per-key sequence/dedup holds per business contract |
| Reconciliation fails | Inject missing business keys | Publish blocked despite `StepExecution` `COMPLETED` |

### Testing Opposing Schedules

For two independent branches:

~~~text
Test 1: Hold A at latch; let B run to completion.
Test 2: Hold B at latch; let A run to completion.
~~~

Use latches or controlled test doubles; never use `Thread.sleep(5000)` to guess which step finished. In both runs, **final output must be identical**, and post-barrier steps must never publish before all preconditions hold.

If the app only works when A “usually finishes before B”, a dependency edge is missing from the flow graph.

## 21. Runbook When Two Steps Execute Out of Order

When a downstream step reads unready staging or an incomplete report gets published:

1. **Scope the incident:** `JobInstance`, `JobExecution`, step names, flow names, snapshot/version, and failure time.
2. **Inspect flow graph configuration:** which steps sit in splits, which `next(...)` edges exist, and whether custom transitions bypass `FAILED`/`STOPPED`.
3. **Inspect executor:** core/max pool sizes, queues, rejected tasks, shutdowns — never infer from Java declaration order.
4. **Inspect `StepExecution` states:** which branches actually started, committed, completed, failed, or retried.
5. **Inspect readiness markers:** which stages are READY, which versions match, and whether markers persisted strictly post-commit.
6. **Verify source/target data:** immutable snapshots, unique keys, expected counts, output mismatches, and checkpoints.
7. **Hunt shared mutable state:** shared file paths, `JobExecutionContext` keys, singleton readers/writers, or shared aggregate tables.
8. **Reconcile side effects:** duplicate publications, emails, payments, or non-DB events.
9. **Halt publication if needed:** never let downstream “keep running anyway” on incomplete data.
10. **Fix the dependency:** move producers ahead of splits, move consumers past barriers, or enforce versioned durable readiness protocols.
11. **Restart cleanly:** preserve `JobInstance`/snapshot/step identities on resume; never delete `BATCH_*` rows arbitrarily.
12. **Re-test opposing schedules:** A fast / B slow, B fast / A slow, branch failures, redeliveries, and manager crashes.
13. **Re-measure capacity:** DB pools, locks, JVM GC, and executor queues; never assume adding threads fixes ordering bugs.
14. **Close the incident** only once business reconciliation passes and publication conforms to policy.

### Symptoms of Race Conditions

- Fails only when scaling workers from 1 to 4.
- Same input fails with missing dimension rows on some runs while succeeding on others.
- Logs show B reading data while A is still `STARTED` despite business logic requiring A to finish.
- Retries make the bug disappear without fixing any dependency.
- Staging files appear yet miss records.
- `publishReportStep` occasionally runs while a branch is still unready.

Never “fix” these by lengthening `Thread.sleep` or adding infinite retries. Fix **flow dependencies and data publication boundaries**.

## 22. Case Study: End-of-Day Report Running Three Branches

A nightly job receives snapshot `snap-20261125`. Steps:

| Step | Data | Ideal Duration | Dependencies |
| --- | --- | ---: | --- |
| `validateSourceStep` | Verify three sources | 2 minutes | None |
| `loadCustomersStep` | 200,000 customers | 6 minutes | Validate |
| `loadProductsStep` | 100,000 products | 3 minutes | Validate |
| `loadOrdersStep` | 1,000,000 orders | 9 minutes | Validate |
| `enrichOrdersStep` | Enrich customer/product dimensions | 5 minutes | Customers, Products, Orders |
| `publishReportStep` | Publish report | 1 minute | Enrich and reconciliation |

The development team proposes putting **all six steps** into one split with six threads.

**Questions:**

1. Why does this configuration fail to guarantee a correct report?
2. Draw the DAG and highlight mandatory dependency edges.
3. Which steps can run in parallel immediately after `validateSourceStep`?
4. Where does `enrichOrdersStep` belong in the flow?
5. If executed purely sequentially, what is the ideal total runtime?
6. If parallelizing the three load steps with sufficient resources, what is the ideal runtime?
7. If Products takes 12 minutes instead of 3, how does the critical path change?
8. If Customers is `COMPLETED` and Orders `FAILED` after several chunks, should enrich run?
9. Does restarting the same `JobInstance` force re-running every already-`COMPLETED` branch?
10. If all three branches write `jobExecutionContext.put("loadedRows", count)`, is the final value reliable?
11. Does receiving three `StageReady` events with differing source versions qualify for publication?
12. Propose two latch-based tests and one business reconciliation check proving the design is sound.

### Suggested Answers

~~~mermaid
flowchart TD
    V["validateSourceStep"] --> C["loadCustomersStep"]
    V --> P["loadProductsStep"]
    V --> O["loadOrdersStep"]
    C --> E["enrichOrdersStep"]
    P --> E
    O --> E
    E --> R["reconcileOutputStep"]
    R --> U["publishReportStep"]
~~~

- **(1)** A split creates no dependencies among sibling steps; enrich could run before dimensions are ready.
- **(2)** DAG as shown above.
- **(3)** Customers, Products, and Orders can run concurrently given a shared immutable snapshot and independent outputs.
- **(4)** After the join of all three load branches, alongside required validation.
- **(5)** `2+6+3+9+5+1=26 minutes`, excluding separate reconciliation.
- **(6)** `2+max(6,3,9)+5+1=17 minutes`, assuming adequate capacity and negligible overhead.
- **(7)** `max(6,12,9)=12` minutes; Products becomes the straggler, ideal total `2+12+5+1=20 minutes`.
- **(8)** No; Orders is a mandatory input and is incomplete.
- **(9)** Not by default; completed steps follow configured restart policies.
- **(10)** No. Last-writer-wins or non-atomic context persistence drops updates; use stage-specific markers and merge after the join.
- **(11)** No; stages must share the exact same snapshot/version, commit cleanly, and pass reconciliation.
- **(12)** Test A fast / B slow and B fast / A slow, asserting publish occurs strictly post-join; verify business keys/versions and unique publication.

**Conclusion:** parallelization reduces runtime **only across steps without direct dependency edges**. Designing the DAG precedes tuning thread pools.

## 23. Pre-Production Checklist

- [ ] Distinguished declaration order, actual start order, completion order, and business item order.
- [ ] Drawn the DAG and identified all mandatory dependency edges.
- [ ] Splits contain only independent branches or explicit concurrency contracts.
- [ ] Producers commit/publish READY before dependent consumers start.
- [ ] Joins/barriers sit ahead of validators, aggregators, and publishers.
- [ ] `COMPLETED`/`FAILED`/`STOPPED` transitions verified against business contracts.
- [ ] Never rely on `Thread.sleep`, log timestamps, or `add(...)` order to create dependencies.
- [ ] `JobExecutionContext` is never used as a shared-memory latch; step state stays in `StepExecutionContext`.
- [ ] No uncontrolled contention on mutable singletons, file paths, or global tables.
- [ ] Stage outputs isolate namespaces by snapshot/branch/version with unique keys and idempotency.
- [ ] READY markers write strictly post-commit with proper validation/retention.
- [ ] Restarts of the same `JobInstance` preserve snapshot/step identities and reader states.
- [ ] Tests cover A fast / B slow, B fast / A slow, branch failures, and crashes.
- [ ] Resource budgets cover CPU/GC, JDBC pools, `JobRepository`, and brokers.
- [ ] Measured end-to-end duration, sustained goodput, tail latency, and branch skew.
- [ ] Reconciliation checks missing/extra/mismatched versions before publication.
- [ ] Runbooks cover races, orphaned executions, and partial commits.

## 24. References

- [Spring Batch Reference – Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): parallel steps via split flows and `TaskExecutor`.
- [Spring Batch 5.2 Reference – Scaling](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): Spring Batch 5.x API reference.
- [Spring Batch Reference – Configuring a Job](https://docs.spring.io/spring-batch/reference/job.html): flow transitions, restarts, and statuses.
- [Spring Batch Reference – Domain Language](https://docs.spring.io/spring-batch/reference/domain.html): `JobInstance`, `StepExecution`, `ExecutionContext`.
- [Spring Batch Reference – Controlling Step Flow](https://docs.spring.io/spring-batch/reference/step/controlling-flow.html): `Flow`, `split`, conditional transitions.
- [Spring Batch Reference – ItemStream](https://docs.spring.io/spring-batch/reference/readers-and-writers/item-stream.html): checkpoint/restart state.
- [Spring Batch Reference – Spring Batch Integration](https://docs.spring.io/spring-batch/reference/spring-batch-integration.html): remote partitioning/chunking.
- [Spring Framework – Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html): `TaskExecutor` and thread pools.
- [Spring Framework – Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html): transaction boundaries.
- [Java 17 – CountDownLatch](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/CountDownLatch.html): concurrency testing.
- [PostgreSQL – Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html): data visibility and consistency.
- [PostgreSQL – INSERT/ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html): publication markers/idempotency.

## Key Takeaway

**Parallel steps have no default start or completion order merely because they appear sequentially in Java configuration.** In Spring Batch, `split(TaskExecutor)` **enables concurrency**, whereas **flow transitions, `next(...)`, joins/barriers, and readiness validation** express mandatory dependencies. Every branch must clearly own its state/output, read the same immutable snapshot/version, and support safe restarts and replays. Never use `Thread.sleep`, mutable `JobExecutionContext` keys, or log timestamps as coordination mechanisms. Test opposing schedules, branch failures, and recovery; measure throughput alongside contention and reconciliation. **A good parallel job is faster while preserving causal relationships and exact business outcomes.**
