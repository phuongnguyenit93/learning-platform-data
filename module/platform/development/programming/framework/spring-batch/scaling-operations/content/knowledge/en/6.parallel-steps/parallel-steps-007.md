# Data Dependencies Between Flows in Spring Batch Parallel Steps

**Parallel Steps** enable Spring Batch to run multiple work branches concurrently, typically by combining `Flow`s with `split(TaskExecutor)`. However, two flows should run in parallel only when the steps within them **do not depend on each other's incomplete output**. If one flow is writing data while another reads or mutates that same data, the job can produce wrong results even though every step reports `COMPLETED`.

This lesson belongs to the **Parallel Steps** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. Its goal is to identify and model data dependencies between flows, build synchronization points before merging results, ensure transaction/thread safety, handle retry/restart, and observe performance. This is essential when scaling Spring Batch for large workloads using parallel steps, partitioning, and distributed architectures within real resource constraints.

## 1. What Is a Flow and Why Can Data Create Dependencies?

A `Flow` is an execution branch consisting of one or more steps and transition rules. In Spring Batch, configuring `split(...)` allows multiple flows to be launched concurrently via a `TaskExecutor`. **The completion order of the flows is not guaranteed.**

A business example:

- `flowOrders`: reads orders, normalizes them, and writes to staging table `stage_orders`.
- `flowRates`: fetches exchange rates, validates them, and writes to `stage_rates`.
- `reconcileStep`: uses both orders and exchange rates to compute total amounts, reconcile, and generate reports.

The first two flows can run in parallel **if** they write only to independent staging areas. `reconcileStep` must begin only after **both inputs are complete and consistently readable**.

```mermaid
flowchart LR
    START["Job starts"] --> SPLIT["split: run in parallel"]
    SPLIT --> O["flowOrders: load orders"]
    SPLIT --> R["flowRates: load rates"]
    O --> JOIN["Synchronization point / join"]
    R --> JOIN
    JOIN --> CHECK["Verify both branch outcomes"]
    CHECK --> C["reconcileStep: reconcile"]
    C --> P["Export/publish results"]
```

Conversely, if `flowOrders` **must already compute amounts using exchange rates** while running, it depends on data provided by `flowRates`. In that case, you cannot simply place both flows into the same `split` and expect Spring Batch to infer which flow must wait.

**Foundational principle:** `split` provides concurrent execution capability; it **does not automatically infer a data dependency graph**, does not create a shared transaction, and does not guarantee that data from one branch becomes visible to the other at the right moment.

## 2. Distinguishing Control Dependencies from Data Dependencies

Two types of dependencies are often confused:

| Type | Question | Example |
| --- | --- | --- |
| **Control** dependency | May step B start before step A reaches an appropriate status? | Run `publishStep` only after `validateStep` succeeds. |
| **Data** dependency | Does B need data/state created, modified, or locked by A? | `calculateTax` needs the rate table updated by `loadRates`. |

You can configure control dependencies properly and still corrupt data: for instance, flow A and flow B both report `COMPLETED`, yet B read uncommitted records from A or read a snapshot from a different business date.

You can also have no data dependency yet still suffer **resource contention**: flows A and B are independent, but both full-scan the same database, saturating I/O and making parallel execution slower than sequential execution. That is a capacity issue, distinct from correctness caused by data dependencies, though both must be considered when choosing an architecture.

## 3. Three Read/Write Conflict Patterns to Detect

A familiar way to analyze conflicts is to inspect pairs of operations on the **same data or same business entity**.

| Pattern | Common Name | Example | Risk |
| --- | --- | --- | --- |
| **RAW** (*Read After Write*) | B reads results written by A | A updates `stage_orders`, B reads the table to compute revenue | B reads before A finishes, seeing partial data or intermediate state. |
| **WAW** (*Write After Write*) | Both flows write to the same region | A and B both update `customer_balance` | Lost updates, locking, deadlocks, nondeterministic final state. |
| **WAR** (*Write After Read*) | A reads data while B may modify it | A scans rows with status `PENDING`, B flips rows to `PROCESSED` | The scanned dataset shifts mid-read, causing missed/duplicate reads or inconsistent snapshots. |

Not every case sharing a **table name** is a conflict. If two flows write **disjoint** rows by `tenant_id` or fixed ID ranges with clear data constraints, they can run in parallel. Even then, hot indexes, table locks, or shared DB resources can still cause performance contention.

Similarly, reading the same immutable table is usually safe with respect to data dependencies. When a table is continuously updated, you must decide on a **snapshot, isolation level, watermark, or version** for each batch run.

### Inventory Data Access Before Using Split

For each flow, build a map:

| Flow | Reads | Writes | Side Effects | Required Pre-existing Data |
| --- | --- | --- | --- | --- |
| `loadOrders` | Order files / source table | `stage_orders(run_id, ...)` | None | Input file closed/ready. |
| `loadRates` | Exchange rate API / snapshot | `stage_rates(run_id, ...)` | None | Rate version determined. |
| `reconcile` | Both staging tables | `stage_results(run_id, ...)` | None | Both ingestion streams complete and verified. |
| `publish` | `stage_results` | Main table / export object | Possible notifications | Reconciliation succeeded. |

If one flow **reads a column/table that another flow writes**, treat it as a dependency that must be explained; there is not enough justification yet to place both flows in the same split.

## 4. Representing Dependencies as a Directed Acyclic Graph

To decide which steps can run concurrently, construct a **DAG** (directed acyclic graph):

- Each node is a step or group of steps with a clear output.
- An edge `A → B` means B must wait for A to satisfy completion/output conditions.
- Nodes with **no mandatory dependency path between them** are candidates for concurrent execution after checking read/write conflicts and resource limits.

Example:

```mermaid
flowchart TD
    A["Take input snapshot"] --> B["Load orders"]
    A --> C["Load rates"]
    B --> D["Reconcile"]
    C --> D
    D --> E["Global validation"]
    E --> F["Publish"]
```

In this setup:

1. `Take input snapshot` must finish first to pin the dataset/time window.
2. `Load orders` and `Load rates` can run in parallel if independent.
3. `Reconcile` depends on **both** branches, so it is placed **after the join point**.
4. `Publish` depends on validation results and must not run as soon as one branch reports `COMPLETED`.

Spring Batch supports building flows, splits, and sequential steps to express this structure. It is not a general-purpose DAG scheduler that automatically discovers dependencies from SQL queries; developers must explicitly declare boundaries and transition conditions.

## 5. When Can Two Flows Be Placed in the Same Split?

Two flows are candidates for parallel execution if all of the following hold simultaneously:

1. **Stable inputs:** Each flow can determine its item set without waiting for output being produced by the other flow.
2. **No write conflicts:** Both flows do not update the same business entity in an order-dependent way.
3. **No shared mutable state:** Readers/writers, singleton beans, caches, and in-memory objects are not mutated concurrently without synchronization.
4. **Clearly scoped outputs:** Each flow writes to its own artifact/staging area or disjoint data partition.
5. **Completion contract:** Downstream steps can distinguish **completed and verified** data from partially written data.
6. **Recovery designed:** When one flow fails and the other succeeds, restarting/reconciling does not produce duplicate writes.
7. **Source and target headroom:** Concurrent execution does not push the DB, connection pool, APIs, or broker into overload.

**Relatively safe example:** Flow A extracts orders from table X into `stage_orders`; flow B fetches exchange rates from an API into `stage_rates`. Both share a `run_id` identifying the same business batch, and each flow writes only its own data.

**Unsafe example without synchronization:** Flow A writes `stage_orders` in multiple chunks; flow B reads `stage_orders` to compute totals inside the same split. B may start when A has committed only a few chunks, producing an incomplete sum while still finishing as successful.

## 6. Standard Pattern: Parallel Fan-Out, Barrier, Fan-In

A common design:

```text
                      +--> flowOrders: stage_orders ----+
snapshot/prepare -----|                               |----> reconcile ----> publish
                      +--> flowRates: stage_rates -----+
                                 split                join
```

**Fan-out:** Launch independent branches once input preconditions are ready.

**Barrier/join:** Prevent the consuming step from running until required branches finish according to the job's transition rules. In Spring Batch, a flow after a `split` provides flow-level synchronization: the framework waits for the split's branches to finish and aggregates their statuses.

**Fan-in:** `reconcileStep` merges data from all branches, verifies completeness, and only then produces the final business output.

> A barrier synchronizes **control flow**. To ensure data correctness, you must also verify committed transactions, exact artifact version/scope, and actual data completeness. An accepted HTTP request or broker ACK does not mean downstream has produced final output yet.

### A Barrier Does Not Guarantee Every Flow Succeeded

A split completes when its member flows reach their ending states; `FlowExecutionStatus` aggregation and transition rules then determine whether the job continues, stops, or fails. If one branch fails, the other may have already committed data or may still be finishing its work.

**Do not treat "passed the join" as "both branches succeeded".** After a split, enforce an input verification contract and configure transitions/exit statuses so `reconcileStep` does not publish when any branch failed. If a custom flow catches/skips errors or uses custom transitions, verify the true final outcome.

## 7. Configuring Parallel Steps in Java in Spring Batch 5.x

The example below creates two independent flows and a `reconcileStep` scheduled only after the split completes. The code is **flow structure configuration**; actual step beans are provided by the application. Bean names are separated for easy tracking in `JobRepository`.

```java
import org.springframework.batch.core.Job;
import org.springframework.batch.core.Step;
import org.springframework.batch.core.flow.Flow;
import org.springframework.batch.core.flow.support.SimpleFlow;
import org.springframework.batch.core.job.builder.FlowBuilder;
import org.springframework.batch.core.job.builder.JobBuilder;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.TaskExecutor;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
public class ParallelDataFlowsConfig {

    @Bean
    public ThreadPoolTaskExecutor flowExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setThreadNamePrefix("batch-flow-");
        executor.setCorePoolSize(2);
        executor.setMaxPoolSize(2);
        executor.setQueueCapacity(4);
        return executor;
    }

    @Bean
    public Flow ordersFlow(
            @Qualifier("loadOrdersStep") Step loadOrdersStep) {
        return new FlowBuilder<SimpleFlow>("ordersFlow")
            .start(loadOrdersStep)
            .build();
    }

    @Bean
    public Flow ratesFlow(
            @Qualifier("loadRatesStep") Step loadRatesStep) {
        return new FlowBuilder<SimpleFlow>("ratesFlow")
            .start(loadRatesStep)
            .build();
    }

    @Bean
    public Flow parallelLoadFlow(
            @Qualifier("flowExecutor") TaskExecutor executor,
            @Qualifier("ordersFlow") Flow orders,
            @Qualifier("ratesFlow") Flow rates) {

        return new FlowBuilder<SimpleFlow>("parallelLoadFlow")
            .split(executor)
            .add(orders, rates)
            .build();
    }

    @Bean
    public Flow mainFlow(
            @Qualifier("parallelLoadFlow") Flow parallelLoadFlow,
            @Qualifier("reconcileStep") Step reconcileStep) {

        return new FlowBuilder<SimpleFlow>("mainFlow")
            .start(parallelLoadFlow)
            .next(reconcileStep)
            .build();
    }

    @Bean
    public Job dailyReconciliationJob(
            JobRepository jobRepository,
            @Qualifier("mainFlow") Flow mainFlow) {

        return new JobBuilder("dailyReconciliationJob", jobRepository)
            .start(mainFlow)
            .end()
            .build();
    }
}
```

**Explanation of key points:**

- `ordersFlow` and `ratesFlow` run in two parallel branches. `loadOrdersStep` and `loadRatesStep` must be truly independent in data.
- `split(executor).add(orders, rates)` uses `TaskExecutor` to run the flows. A two-worker pool is an appropriate starting size for **two flows**; it does not make steps inside a flow automatically multi-threaded.
- `mainFlow` places `reconcileStep` **after** `parallelLoadFlow` to enforce an explicit flow-level dependency.
- `reconcileStep` must verify that both inputs are complete, match the `run_id`, and have an eligible status—not merely assume records exist in staging.
- The code omits the implementations of the three Steps, transaction manager, `DataSource`, `JobRepository`, staging update logic, and custom error transitions. Verify status/transition semantics on your target version; in particular, if a custom flow swallows errors, downstream still risks running with incomplete data.

### When A Must Finish Before B

If `loadOrdersStep` requires data produced by `loadRatesStep`, do not place them in two independent branches as above. Place them in **the same sequential flow**:

```java
@Bean
public Flow ratesThenOrdersFlow(
        @Qualifier("loadRatesStep") Step loadRatesStep,
        @Qualifier("loadOrdersStep") Step loadOrdersStep) {

    return new FlowBuilder<SimpleFlow>("ratesThenOrdersFlow")
        .start(loadRatesStep)
        .next(loadOrdersStep)
        .build();
}
```

Use `split` only for remaining independent step groups. If A and B must both finish before C runs, build the **split → join → C** structure as in the main example. Launching two dependent steps in parallel and adding `Thread.sleep(...)` or polling loops does not establish a sound synchronization contract.

## 8. Do Not Use JobExecutionContext as a Concurrent Data Bus

Spring Batch provides two primary context scopes:

| Context | Scope | Typical Purpose |
| --- | --- | --- |
| `StepExecution.getExecutionContext()` | One `StepExecution` | Checkpoints, cursors, item ranges, step file positions. |
| `JobExecution.getExecutionContext()` | One `JobExecution` | Small job-level metadata, technical parameters, and lifecycle-shared values. |

The problem: when two flows run in parallel, both can access job-level metadata. Having each flow write the same key such as `rowCount`, `filePath`, or `lastId` causes **write collisions** and unpredictable outcomes. Even distinct keys should not be mutated recklessly while the framework persists contexts at different lifecycle points.

Risky pattern:

```java
// DO NOT use as a coordination mechanism between two running flows:
stepExecution.getJobExecution()
    .getExecutionContext()
    .putLong("processedCount", localCount);
```

Both branches can overwrite each other; having a value present in memory also **does not guarantee** it has been durably persisted to `JobRepository` or is consistent for the other flow. `ExecutionContext` is meant for metadata/checkpoints, not as a realtime synchronization message bus.

**Preferred solutions:**

1. Flows write data scoped privately, typically by `run_id`/`business_date` and dataset name.
2. Each flow produces a durable result/manifest or updates the status of its own dataset **after committing the necessary work**.
3. Downstream steps read those results **only after the join**, checking completeness and consistency of all inputs.
4. If **small metadata** must move from step context to job context, use promotion with distinct keys and consume it only after all relevant branches finish; do not rely on running flows seeing updates immediately.

`ExecutionContextPromotionListener` can promote values from step context to job context when a step finishes with a matching status, though listener registration, key names, exit statuses, and metadata persistence must be checked. When multiple branches promote values, use namespaced keys and test concurrent/restart behavior rather than casually promoting the same key.

### Note on Bean Scopes

`@StepScope` creates beans per individual `StepExecution`, which is helpful for stateful readers/writers. With `@JobScope`, accessing context inside threads spawned by parallel flows/task executors can have limitations in certain configurations and versions because the framework does not fully bind scope to arbitrary user-created threads. Do not rely on mutable job-scoped beans to synchronize two branches; prefer durable data and explicit parameters.

## 9. Staging by run_id and Readiness Status Pattern

For large-data workloads, a reliable way to prevent a branch from reading in-flight writes is to **isolate staging per run** and maintain a completion marker record.

Conceptual schema example (PostgreSQL; business columns simplified):

```sql
CREATE TABLE batch_stage_orders (
    run_id       VARCHAR(80) NOT NULL,
    order_id     BIGINT NOT NULL,
    amount       NUMERIC(18, 2) NOT NULL,
    currency     VARCHAR(3) NOT NULL,
    PRIMARY KEY (run_id, order_id)
);

CREATE TABLE batch_stage_rates (
    run_id       VARCHAR(80) NOT NULL,
    currency     VARCHAR(3) NOT NULL,
    rate         NUMERIC(18, 8) NOT NULL,
    PRIMARY KEY (run_id, currency)
);

CREATE TABLE batch_stage_manifest (
    run_id         VARCHAR(80) NOT NULL,
    dataset        VARCHAR(40) NOT NULL,
    state          VARCHAR(20) NOT NULL,
    expected_rows  BIGINT,
    written_rows   BIGINT,
    completed_at   TIMESTAMPTZ,
    PRIMARY KEY (run_id, dataset)
);
```

Both flows use the same pre-assigned `run_id` (e.g., business date plus a batch version). One flow writes only `batch_stage_orders` and manifest `dataset='orders'`; the other writes only `batch_stage_rates` and manifest `dataset='rates'`. Namespace separation reduces WAW conflicts and supports restarts.

**Recommended conventions:**

- `RUNNING`: flow is loading; downstream **must not use** this data for publishing.
- `READY`: all chunks of the flow have committed, passed required checks, and published readiness status.
- `FAILED` or missing manifest: no valid input contract exists for downstream.

Transition the manifest to `READY` **only after** required data writes have committed and row counts/checksums match expectations. If writing data and updating the manifest happen in two separate transactions, design for crashes between them: missing `READY` causes downstream to reject the run, while manifest updates on retry must be idempotent.

Example input readiness check in `reconcileStep`:

```sql
SELECT dataset, state, expected_rows, written_rows
FROM batch_stage_manifest
WHERE run_id = :runId
  AND dataset IN ('orders', 'rates');
```

`reconcileStep` proceeds only when it finds **exactly two datasets**, both in `READY`, with valid counts and no job/step errors. Do not use `COUNT(*) >= 2` while ignoring `state`, because a dataset could be `FAILED` or still `RUNNING`.

Example consolidation query after confirming readiness:

```sql
SELECT
    o.order_id,
    o.amount,
    o.currency,
    r.rate,
    o.amount * r.rate AS converted_amount
FROM batch_stage_orders AS o
JOIN batch_stage_rates AS r
  ON r.run_id = o.run_id
 AND r.currency = o.currency
WHERE o.run_id = :runId;
```

If exchange rates also vary by date or region, include the corresponding `rate_date`/`region` in the join key. Never join against an unpinned "latest" rate while the job runs, because restarting the same `JobInstance` could yield different results.

### Run ID and Stability Across Restarts

`run_id` needs clear semantics: identifying one batch of business data, staying stable when restarting the **same JobInstance**, and never accidentally mixing outputs of two runs with different contents. A `businessDate` alone may be insufficient if the same date is reprocessed across multiple versions; in that case add `batchVersion` or a snapshot key.

If reusing the same `run_id` for reprocessing, define a clear *replace/upsert/delete & rebuild* policy so writers are idempotent and do not corrupt published results. `UNIQUE(run_id, business_key)` prevents duplicate rows in DB, though it is not sufficient for non-database side effects.

## 10. Transaction Isolation and Snapshots: A Barrier Does Not Solve Everything

Suppose two flows only **read from the same source**, yet the source is actively receiving updates. They may read at different points in time:

- `flowOrders` snapshots orders as of 02:00.
- `flowRates` fetches exchange rates at 02:07.
- `reconcileStep` runs at 02:10.

Even if both flows are `COMPLETED`, the inputs may **not represent the same business cutoff**. Depending on requirements, pin a shared `asOfTime`, CDC offset, batch version, or snapshot before the split.

Common options:

| Mechanism | When Useful | Limitations |
| --- | --- | --- |
| Immutable snapshot / file version | Data can be frozen before execution. | Consumes storage and preparation time. |
| Shared watermark / CDC offset | Continuous ingestion needing a clean boundary. | Must handle late arrivals, updates/deletes, and checkpoints. |
| Shared business date + batch version | Inputs published by business period. | All sources must share the same period definition. |
| Database transaction isolation | Prevents certain read/write anomalies within one transaction. | Transactions across flows are **separate**, not sharing one snapshot by default; long transactions increase locks/bloat. |
| Staging + READY manifest | Distinguishes in-progress writes from finished datasets. | Requires manifest atomicity/recovery and data validation. |

**Do not assume** `READ_COMMITTED` isolation is enough to read a table being loaded chunk-by-chunk by another flow. B can see chunks committed by A without having the full dataset. `REPEATABLE_READ` within B's transaction provides a consistent snapshot, yet if that snapshot starts **before A finishes**, it is consistent over **incomplete data**. Solve the dependency through control flow and readiness contracts first, then pick the appropriate isolation level.

## 11. Failure and Restart: One Branch Succeeded, the Other Failed

In parallel execution, **partial success** is normal. Example:

| Component | Status | Impact |
| --- | --- | --- |
| `loadOrdersStep` | `COMPLETED` | 2 million orders loaded into staging and manifest is `READY`. |
| `loadRatesStep` | `FAILED` | Some rates may be written, manifest is not `READY`. |
| `reconcileStep` | Not run on success path | No valid reconciliation result to publish. |
| Job | Failed per flow/transition rules | Requires fixing the error and controlled restart. |

Transactions in the succeeded flow **are not automatically rolled back** because another flow failed. So what happens on restart?

1. Locate the exact `JobInstance` and `StepExecution`s in `JobRepository`.
2. Inspect `COMPLETED` steps, `FAILED` steps, checkpoints, and `allowStartIfComplete`/restart rules.
3. Under standard restart configuration, completed steps may be skipped while the failed step re-runs according to its state and `ExecutionContext`. Details depend on flow and per-step configuration.
4. Staging data must tolerate retries (upsert/merge/idempotency) and must not publish output while any branch is not `READY`.
5. If both sources must be re-run to obtain a fresh snapshot/version, design an explicit reprocess run rather than accidentally forcing the succeeded branch to re-run.

**Do not change identifying `JobParameters` and call it a restart**: different identifying parameters create a different `JobInstance`, so prior metadata-based resume no longer applies.

### A Dangerous Bug: Writing the "COMPLETE Marker" Too Early

Suppose `loadRatesStep` writes the `READY` manifest **before** finishing the final chunk, and then the JVM crashes. The next run might see `READY` even though the staging table holds only partial data. Therefore, enforce a clear commit and verification order: full data → commit → validate → update `READY` status. If multiple databases are involved with no shared transaction, implement reconciliation/compensation logic for the non-atomic window.

## 12. Non-DB Side Effects: Email, APIs, Files, and Messages

Database table independence is not enough if flows also touch external resources.

| Scenario | Risk When Running in Parallel | Mitigation |
| --- | --- | --- |
| Two flows write to the same CSV file | Interleaved lines, corrupted headers, lost order | Each flow writes a separate file; post-join step merges and publishes atomically if possible. |
| Two flows send notifications for the same transaction | Users receive duplicate or premature alerts | Use idempotency keys and emit events after final output completes. |
| Flow A creates an object, Flow B reads it immediately | Object upload incomplete or not yet promoted to final state | Use versioned object keys and a completion marker/manifest. |
| Two flows update the same balance via API | Nondeterministic update order | Serialize by business key or use atomic/idempotent APIs. |
| Two flows publish to the same Kafka topic | Cross-branch ordering is not guaranteed | Partition by key, sequence/version, and idempotent consumers; do not rely on global ordering. |

For side effects outside Spring Batch transactions, a retry after a timeout can replay a request that actually succeeded. Implement idempotency keys, an outbox, or business-level compensation. A step's `BatchStatus.COMPLETED` reflects step logic and managed transactions only; it does not prove external systems processed something exactly once.

## 13. Thread Safety and Bean Scopes Across Multiple Flows

Flows in a split usually run on different threads within the same JVM. Shared Spring singleton beans can cause races:

- A reader holding a mutable cursor or buffer.
- A writer writing to a shared file/collection.
- A processor maintaining a non-thread-safe cache or counter.
- Non-thread-safe formatters/parsers.
- A shared `Map` used to communicate between steps.
- A job-scoped mutable service caching final state mutated by both branches.

Use `@StepScope` for readers/writers depending on `stepExecutionContext` when per-step instances are needed. Each flow must use steps with clear inputs/outputs; if two flows run two step beans with the same name or business key without isolation, metadata and data can become indistinguishable.

**Be careful when sharing a DataSource:** a DataSource/pool is a shared resource built for multiple threads, yet JDBC `Connection`s and active transactions/sessions must never be stored in a singleton and used concurrently across branches. Each step needs proper transaction boundaries.

A sound design typically exhibits these traits:

1. Transformation logic is mostly **stateless**.
2. Each step reads from a defined input scope and writes to its own output area.
3. Repeated writes are controlled (idempotent).
4. Shared mutable state is avoided or protected with explicit, tested synchronization.
5. Passing small metadata between steps uses lifecycle-aligned framework mechanisms rather than polling Java fields across flows.

## 14. Resource Dependencies and Deadlock Risks Even When Data Is "Independent"

Two flows may not consume each other's outputs yet still contend on:

- JDBC connections and transaction slots.
- DB CPU, buffer cache, and index/partition hotspots.
- Thread pool, heap, GC, and I/O.
- External API rate limits.
- Locks on metadata tables or storage structures.
- Read/write load and transaction overhead on `JobRepository`.

For example, if each independent flow needs up to 8 connections at peak, but the pool only has 10 connections, running them in parallel can leave threads waiting on connections and timing out. Configuring a `TaskExecutor` with 2 threads for 2 flows **does not automatically cap** child threads that steps inside may spawn. If each flow also uses partitioning or multi-threaded chunk steps, total concurrency multiplies rapidly.

**Never hold an open transaction in one flow while waiting for another flow to finish.** Circular waiting between two flows can cause a business deadlock: A holds lock X waiting for B's signal, while B needs X to emit that signal. Barriers must sit **outside** open business transactions.

### Estimating Parallelism Gains

If two flows are independent:

\[
T_{\text{sequential}}\approx T_A+T_B+T_{\text{merge}}
\]

\[
T_{\text{parallel}}\approx
\max(T_A,T_B)+T_{\text{merge}}+T_{\text{overhead}}
\]

For example, A runs 18 minutes, B runs 12 minutes, merge runs 5 minutes:

- Sequential: about **35 minutes**.
- Ideal parallel: about **23 minutes**, before overhead and contended resources.

If concurrent execution slows A down to 24 minutes due to DB saturation, B to 17 minutes, and overhead is 1 minute, total time becomes roughly **30 minutes**. Net gain drops to only 5 minutes over sequential, and error rates must also be evaluated.

Actual runtime cannot be derived simply by counting flows; benchmark on representative workloads, data, and production-like environments.

## 15. Measuring Dependencies and Progress at the Flow Level

Observability sources:

| Source | Metrics | What It Verifies |
| --- | --- | --- |
| `JobRepository` | `JobExecution`, `StepExecution`, `BatchStatus`, `ExitStatus` | Which branch is still running, failed, or completed. |
| Per-step metadata | read/write/skip/commit/rollback counts, duration | Progress and where bottlenecks sit. |
| Staging/manifest tables | `run_id`, `READY` status, row counts, checksums | Whether downstream inputs are complete and version-aligned. |
| TaskExecutor | Active threads, queue, rejected tasks | Whether both flows actually received threads. |
| DB and I/O | Query latency, locks, pending connections, IOPS | Whether parallel execution causes contention. |
| Tracing/logs | `jobExecutionId`, `stepExecutionId`, `run_id` | Correlating errors and outputs to the right branch. |

Example SQL (standard Spring Batch metadata schema):

```sql
SELECT
    STEP_NAME,
    STATUS,
    EXIT_CODE,
    READ_COUNT,
    WRITE_COUNT,
    COMMIT_COUNT,
    ROLLBACK_COUNT,
    START_TIME,
    END_TIME,
    LAST_UPDATED
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = :jobExecutionId
ORDER BY START_TIME, STEP_NAME;
```

If `loadOrdersStep` and `loadRatesStep` have close `START_TIME`s, that indicates both flows started nearly simultaneously. However, to confirm true concurrency, inspect executor threads and per-step activity. `JobRepository` persists status at lifecycle/commit boundaries, not as a real-time instruction-by-instruction worker heartbeat.

A good dashboard should display **start/end timestamps per branch, what downstream steps are waiting on, READY artifact counts per `run_id`, and input data age**. Looking only at overall `JobExecution` remaining `STARTED` makes it hard to tell a slow flow apart from a misdesigned data dependency.

## 16. Common Pitfalls

1. **Putting two flows with a RAW dependency in the same split:** the consumer reads incomplete output.
2. **Having two WAW flows update the same business key:** final data depends on interleaving or causes deadlocks.
3. **Letting flow B read a mutating table without a snapshot/watermark:** incomplete or non-reproducible results.
4. **Treating split completion as a guarantee of valid data:** ignoring individual branch statuses, commits, and completeness.
5. **Using `JobExecutionContext` as a real-time shared mutable map:** values get overwritten or fail to persist as expected.
6. **Using `Thread.sleep`/busy-poll loops in one branch to wait for another:** wastes threads and risks deadlocks/timeouts.
7. **Ignoring out-of-transaction side effects:** retries send emails, webhooks, or API updates a second time.
8. **Defining multiple flows yet giving the pool only one worker thread:** split exists structurally while concurrency is serialized.
9. **Measuring duration without checking DB locks/pools:** seeing slowness and adding more threads only makes it worse.
10. **Failing to handle one branch succeeding and one failing:** restarts duplicate data or publish partial data.
11. **Not namespacing staging by `run_id`:** overlapping scheduled runs mix outputs.
12. **Not freezing source versions:** both flows succeed yet their data comes from different business periods.

## 17. Practice Scenario: Transaction Reconciliation System

A daily job processes 5 million orders. The job has three steps:

- `A – loadOrdersStep`: reads orders, writes `stage_orders` by `business_date`.
- `B – loadRatesStep`: reads exchange rates, writes `stage_rates`.
- `C – reconcileStep`: joins orders and rates to calculate converted amounts.

A takes 14 minutes, B takes 9 minutes, C takes 6 minutes; the batch window limit is 25 minutes.

**Question 1:** Can A and B run in the same split?

Yes, **if** A and B are independent in sources/targets, share a batch version, use isolated staging, and A does not directly use exchange rates while loading. C must be placed after the join point.

**Question 2:** Ideal runtime?

Sequential is about `14+9+6 = 29` minutes. Ideal parallel is about `max(14,9)+6 = 20` minutes, excluding overhead and contention. That leaves a 5-minute buffer before the SLA in the ideal model.

**Question 3:** If C starts when A has only committed 80% of its data, what bug occurs?

Reconciliation results can miss 20% of orders even though the query succeeds. You must wait for A to finish, confirm the `READY` manifest, verify row counts/checksums, and only then process.

**Question 4:** What if B fails after writing partial staging data while A already succeeded?

A is not automatically rolled back. The job must reflect failure; C must not publish. On restart, cross-check metadata and manifests, allowing B to reprocess idempotently; re-run A only if business semantics/snapshot versioning require it.

**Question 5:** If A and B run in parallel yet DB throughput drops sharply, what should you do?

Measure query latency, active/pending connections, locks, CPU, I/O, and row counts; evaluate reducing concurrency, optimizing indexes, staggering schedules, or scaling source/target capacity. A data-dependency-correct design does not automatically yield performance gains.

## 18. Cross-Flow Dependency Design Checklist

- [ ] Each flow has an explicit list of inputs, outputs, side effects, and data ownership.
- [ ] RAW/WAW/WAR dependencies and DAG edges are mapped before configuring `split`.
- [ ] Only independent flows are launched concurrently; dependent steps sit after the synchronization point.
- [ ] Inputs are pinned via snapshot, watermark, batch version, or equivalent contract.
- [ ] Each flow's outputs are namespaced by `run_id` with clear `READY`/`FAILED` conventions.
- [ ] Downstream checks status and data integrity rather than merely seeing a few rows in staging.
- [ ] Readers/writers/processors do not share non-thread-safe mutable state; appropriate scopes are used.
- [ ] Job-level context is not used as a direct synchronization channel between flows.
- [ ] Side effects over APIs/files/messages have idempotency or proper compensation.
- [ ] Tests cover one flow succeeding and one failing, plus crashes between commit and `READY`.
- [ ] Restarts of the exact `JobInstance` are tested and verified to produce no duplicate or missing output.
- [ ] Metrics cover per-flow duration, staging completeness, executor usage, and DB/target saturation.
- [ ] Parallel execution measurably improves SLA on representative workloads, not just in an ideal model.

## 19. References

- [Spring Batch Reference – Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): how to implement parallel flows and splits.
- [Spring Batch Reference – Configuring a Step](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing.html): transactions, chunks, and lifecycle.
- [Spring Batch Reference – Controlling Step Flow](https://docs.spring.io/spring-batch/reference/step/controlling-flow.html): transition conditions, splits, and flow statuses.
- [Spring Batch Reference – ExecutionContext](https://docs.spring.io/spring-batch/reference/common-patterns.html): patterns for sharing data and metadata across jobs/steps (check per version).
- [Spring Batch Reference – Late Binding](https://docs.spring.io/spring-batch/reference/step/late-binding.html): step scope, job scope, parameter binding.
- [FlowBuilder API (Spring Batch)](https://docs.spring.io/spring-batch/docs/current/api/org/springframework/batch/core/job/builder/FlowBuilder.html): building flows, splits, transitions, and composition.
- [Spring Batch Reference – JobRepository](https://docs.spring.io/spring-batch/reference/job/configuring-repository.html): persistent metadata for state and restarts.

> **Key takeaway:** Run flows in parallel only when **their inputs, outputs, and side effects are independent during execution**. Data dependencies must be modeled via flow ordering or **split → join → downstream**, combined with snapshots/versions, `READY` output contracts, transactions, thread safety, and restarts. Data correctness dictates where to place barriers; real resource capacity dictates whether to increase concurrency.
