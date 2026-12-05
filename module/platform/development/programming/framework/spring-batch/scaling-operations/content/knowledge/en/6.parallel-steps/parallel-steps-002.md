# Running Two Independent Flows in Parallel in Spring Batch

## 1. Problem Statement: Two Work Branches That Do Not Need to Wait for Each Other

A nightly data aggregation job must perform two tasks:

- **Customer flow:** read customer data, validate, and update the customer table.
- **Inventory flow:** read an inventory snapshot, calculate, and update the inventory table.

The two data sources and two target tables are independent. If the steps are configured in a single chain, the job is forced to wait until customer processing completes before starting inventory, even though CPU, I/O, and database connections are still available. Spring Batch supports **parallel steps via two flows and a split**: steps **within each flow** still run in sequence, while the **two flows** are launched concurrently.

This is a scaling technique in the **SPRING_BATCH_SCALING_OPERATIONS** module, alongside multi-threaded steps, partitioning, and distributed models. The goal is to utilize existing resources effectively, measure real bottlenecks, ensure thread safety, handle retry/restart, and choose an architecture whose complexity fits large-data workloads.

After this lesson, you will be able to:

1. Distinguish between `Step`, `Flow`, `Split`, `TaskExecutor`, and a `JobExecution`.
2. Configure two independent flows to run in parallel using Spring Batch Java DSL.
3. Know when to place an aggregation step **after both flows finish**.
4. Design resources, data, and transactions to avoid race conditions.
5. Understand failure states, restart behavior, observability, and performance limits of this scaling approach.

## 2. From Step to Flow and Split

A **Step** is a Batch execution unit with a `StepExecution`, status, and metadata in `JobRepository`. A Step can be a chunk-oriented step or a tasklet step.

A **Flow** is an orchestration sequence of steps and/or routing states. A Flow can branch based on `ExitStatus`. Steps chained with `next(...)` inside the same flow still run **sequentially**, unless the flow itself contains another parallel construct.

A **Split** is a point that divides orchestration into multiple flows executed together by a `TaskExecutor`. A split acts as a **synchronization point (join/barrier)**: branch statuses are collected after they finish, and only then is the flow after the split evaluated.

A **TaskExecutor** determines how flows are executed. Using an executor with enough threads creates real concurrency; `SyncTaskExecutor` runs on the calling thread and provides no parallelism. Production examples typically use `ThreadPoolTaskExecutor` to enforce resource bounds.

```mermaid
flowchart TD
    J[Job: nightlyImportJob] --> SPLIT{{Split: run concurrently}}
    SPLIT --> A1[Customer flow: read / normalize]
    A1 --> A2[Step: write customers]
    SPLIT --> B1[Inventory flow: read / validate]
    B1 --> B2[Step: update inventory]
    A2 --> JOIN{{Join: wait for both flows}}
    B2 --> JOIN
    JOIN --> REPORT[Summary report step if branches are valid]
    REPORT --> END([Job ends])
```

In the diagram, `A1 → A2` and `B1 → B2` are two sequential chains, while flow A and flow B may run interleaved or concurrently. The diagram shows an optional `REPORT` branch; the minimal configuration below first runs only the two flows and ends the job.

> **Distinction:** This is still **one JobInstance/JobExecution** with multiple `StepExecution`s. Two flows do not mean two independent jobs, nor do they automatically create two JVMs or two containers. Flow parallelism in a local configuration uses threads within the same JVM.

## 3. When Are Two Flows Truly Independent?

The key condition is not that the two flows have different names, but that there is **no data or ordering dependency** requiring one flow to finish before the other.

| Question Before Splitting | Suitable for Parallelism | Needs Design Change |
|---|---|---|
| Does B's input require output from A? | No; both branches receive already-ready data | Yes; place B after A or move the dependent part to a post-join step |
| Do both branches write to the same records? | No, or proper upserts/locking are designed | Risk of lost updates, duplicate writes, or deadlocks |
| Is there a business ordering requirement? | A is not required before B | Yes; keep ordering within the same flow |
| If A fails, are B's committed writes acceptable? | Reconciliation, restart, or compensation mechanisms exist | Requires an atomic transaction across both branches |
| Are resources sufficient for both branches? | DB pool, CPU, disk, and downstream APIs have spare headroom | Both flows contend on an already saturated bottleneck |

Valid example: updating a product catalog and generating a risk report from two independent data snapshots. **Invalid** example: computing end-of-period invoices from an orders table **while** it is being updated by the other flow, without clear snapshots, watermarks, or consistency rules.

Two flows can read from the same source **only if** each flow owns its own reader and read semantics are consistent. Sharing a stateful reader across two threads risks misordering, duplicates, missed records, or lost checkpoints.

## 4. Minimal Configuration with FlowBuilder and Split

The Java DSL example below follows the common configuration style of **Spring Batch 5.x** with Java configuration. The application must already provide four business `Step` beans: `loadCustomerStep`, `publishCustomerStep`, `loadStockStep`, and `verifyStockStep`. Each step has its own reader/processor/writer or tasklet, transaction manager, and required beans.

```java
import org.springframework.batch.core.Job;
import org.springframework.batch.core.Step;
import org.springframework.batch.core.job.builder.JobBuilder;
import org.springframework.batch.core.job.flow.Flow;
import org.springframework.batch.core.job.flow.support.SimpleFlow;
import org.springframework.batch.core.job.flow.builder.FlowBuilder;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.TaskExecutor;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
public class ParallelFlowsConfiguration {

    @Bean
    public Flow customerFlow(
            @Qualifier("loadCustomerStep") Step loadCustomer,
            @Qualifier("publishCustomerStep") Step publishCustomer) {
        return new FlowBuilder<SimpleFlow>("customerFlow")
                .start(loadCustomer)
                .next(publishCustomer)
                .build();
    }

    @Bean
    public Flow stockFlow(
            @Qualifier("loadStockStep") Step loadStock,
            @Qualifier("verifyStockStep") Step verifyStock) {
        return new FlowBuilder<SimpleFlow>("stockFlow")
                .start(loadStock)
                .next(verifyStock)
                .build();
    }

    @Bean("parallelFlowExecutor")
    public ThreadPoolTaskExecutor parallelFlowExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(2);
        executor.setMaxPoolSize(2);
        executor.setQueueCapacity(4);
        executor.setThreadNamePrefix("batch-flow-");
        executor.initialize();
        return executor;
    }

    @Bean
    public Job nightlyImportJob(
            JobRepository jobRepository,
            @Qualifier("customerFlow") Flow customer,
            @Qualifier("stockFlow") Flow stock,
            @Qualifier("parallelFlowExecutor") TaskExecutor executor) {
        return new JobBuilder("nightlyImportJob", jobRepository)
                .start(customer)
                .split(executor)
                .add(stock)
                .end()
                .build();
    }
}
```

Explanation of each part:

- `FlowBuilder<SimpleFlow>("customerFlow")` defines an **orchestration branch**, in which `loadCustomerStep` runs before `publishCustomerStep`.
- `stockFlow` has its own sequence, with step names **distinct** from the customer flow's step names.
- `.start(customer).split(executor).add(stock)` creates a split containing the customer flow and stock flow; writing it this way does not mean the customer flow must finish before the stock flow begins.
- `.end().build()` completes the job graph. The job is launched using standard Spring Batch mechanisms; invoking `JobLauncher` is the application's responsibility.
- `ThreadPoolTaskExecutor` has two worker threads for two branches. Queue capacity is the executor's task queue limit, **not** a message broker queue.

This example is orchestration configuration, not a full application: the four business Step beans must exist and be configured consistently with `JobRepository`, the transaction manager, and actual data. When using Spring Batch 6.x or another version, verify the packages, builder APIs, and minimum requirements of the version in use before copying the code.

### Example of a Business Step to Plug into a Flow

A tasklet step might look like this; the remaining steps are declared similarly while invoking their own business logic:

```java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.repeat.RepeatStatus;
import org.springframework.context.annotation.Bean;
import org.springframework.transaction.PlatformTransactionManager;

@Bean("verifyStockStep")
public Step verifyStockStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        StockValidationService service) {
    return new StepBuilder("verifyStockStep", jobRepository)
            .tasklet((contribution, chunkContext) -> {
                service.validateCurrentSnapshot();
                return RepeatStatus.FINISHED;
            }, transactionManager)
            .build();
}
```

`StockValidationService` is merely an illustrative business interface/service provided by the application; it is not a Spring Batch class. The tasklet runs when the inventory branch reaches `verifyStockStep`. For jobs reading millions of records, a step using chunk-oriented processing with checkpointed reader/processor/writer is usually more appropriate than a tasklet calling a single all-in-one function.

## 5. Adding a Step That Runs Only After Both Flows Finish

If a consolidated report must be generated after both branches, do not place the report at the **end of a single branch**: otherwise the report could start while the other branch is still running.

Create a split flow, then chain the reporting step **after the split**:

```java
@Bean
public Flow parallelImportFlow(
        @Qualifier("customerFlow") Flow customer,
        @Qualifier("stockFlow") Flow stock,
        @Qualifier("parallelFlowExecutor") TaskExecutor executor) {
    return new FlowBuilder<SimpleFlow>("parallelImportFlow")
            .split(executor)
            .add(customer, stock)
            .build();
}

@Bean
public Job nightlyImportWithSummary(
        JobRepository jobRepository,
        @Qualifier("parallelImportFlow") Flow parallel,
        @Qualifier("summaryStep") Step summary) {
    return new JobBuilder("nightlyImportWithSummary", jobRepository)
            .start(parallel)
            .next(summary)
            .end()
            .build();
}
```

**Meaning:** `summaryStep` is only considered for execution after the split aggregates the results of both flows. Under normal transitions, this step runs when both branches complete successfully. If one branch is FAILED/STOPPED, the aggregated status may prevent normal progression or lead to an error transition depending on configuration; do not assume the report still runs by default.

If the business requires **error reporting or cleanup** after a failure, model `on("FAILED")`, `fail()`, `stop()`, `end()` transitions, or corresponding listeners explicitly and test exit statuses. `end()` in the Java DSL used to close flow/job configuration differs from the transition meaning of `end()` that can produce a completed status; do not use `end()` to "swallow" errors without understanding the resulting end status.

## 6. Execution Timeline: How Parallel Does It Get?

Suppose the customer flow consists of steps A1 and A2, and the inventory flow consists of B1 and B2:

```text
Time       ────────────────────────────────────────────>

Flow A     [A1: 4 min][A2: 3 min]           COMPLETED
Flow B     [B1: 6 min][B2: 5 min]           COMPLETED
Split      |--------------------------------|  join
Summary                                     [C: 2 min]

Sequential duration of A+B: 7 + 11 = 18 minutes
Ideal split duration: max(7, 11) = 11 minutes
Full job with summary: about 11 + 2 = 13 minutes
```

This is only a modeled example: when sharing CPU, disk, connection pool, or downstream systems, each flow may run slower than when running alone. Thread creation overhead, transactions, checkpoints, and contention make actual duration longer than the ideal. Two flows do not guarantee twice the speed; if one branch is much longer, the shorter branch finishes early and waits at the join.

With independent durations `T_A` and `T_B`, a simple model is:

```text
T_sequential ≈ T_A + T_B
T_parallel_ideal ≈ max(T_A, T_B)
Speedup_ideal ≈ (T_A + T_B) / max(T_A, T_B) <= 2
```

The formula assumes zero resource contention between the two branches and ignores overhead. Do not use this formula to commit to an SLA without benchmarking.

## 7. Thread Safety: What Can Two Flows Share?

Two flows run on different threads **within the same ApplicationContext**; a singleton bean can be invoked concurrently by both branches. Spring Batch does not automatically make all business beans thread-safe.

| Resource | Safe Approach | Risk If Misconfigured |
|---|---|---|
| Stateful `ItemReader` | Each step owns its own reader with appropriate scope | Both flows fight over iterator/cursor, skewed checkpoints |
| `ItemProcessor` | Stateless, immutable, or state isolated per step | Shared mutable cache, unsynchronized counters |
| `ItemWriter` | Each writer keeps separate state or supports concurrent writes | Overwritten files, shared buffers, interleaved data |
| `ExecutionContext` | Keep data separate per `StepExecution`; use distinct keys | Both flows overwrite mutable values, lost updates |
| Database | Separate transactions, business locks, proper indexes and isolation | Deadlocks, lock waits, data overwrites |
| Output files | Separate output paths per branch/run; merge after join | Two threads truncate/append the same file concurrently |
| HTTP client | Concurrency-safe client; rate/connection limits | Connection exhaustion or rate limiting |

Example of two flows writing to the same file `/reports/current.csv`:

```text
Flow A -> writer A -> /reports/current.csv
Flow B -> writer B -> /reports/current.csv
```

If two writers create/truncate the same file or append without coordination, output can be lost or interleaved. A sound design is `/reports/customer.csv` and `/reports/stock.csv`, followed by a single `summaryStep` that reads both finalized outputs and creates the consolidated report.

**`@StepScope` does not mean each item gets its own bean**: it creates a bean per `StepExecution`. This is usually sufficient for two steps in two separate flows, but if a single step itself uses multi-threaded processing, thread safety must still be evaluated at the item level.

## 8. Transactions and Consistency When Two Branches Write in Parallel

Each step executes its own transactions. There is no single ACID transaction automatically spanning flow A, flow B, and the join. If A commits data while B fails, A's commits are usually **not automatically rolled back** just because the overall job ends as FAILED.

Example:

1. Flow A updates 50,000 customers and completes.
2. Flow B encounters a database error after writing 30,000 inventory records.
3. The job may end as FAILED, yet A's 50,000 customers and B's committed inventory rows still remain.

If the requirement is that **both datasets be published together**, use this strategy:

- **Staging by run ID:** each branch writes to its own staging table or partition keyed by the same `importRunId`.
- **Reconciliation after join:** the final step checks record counts, checksums, data quality, and the status of both branches.
- **Atomic publish at the business layer:** flip the version/snapshot pointer or batch status to `READY` after confirming both branches succeeded, inside an appropriately short transaction.
- **Never expose partial data:** downstream readers query only runs in the ready state.

This pattern avoids relying on a giant distributed transaction across the entire job. If there are non-DB side effects such as API calls, emails, or document generation, use idempotency keys or an outbox for safe retries.

## 9. How Does One Flow's Failure Affect the Other?

When a split launches two flows, they operate independently. A failure in one flow does not mean Spring Batch will immediately interrupt the other flow's thread. A split usually **waits for branches to return their statuses** to aggregate; what happens to the remaining branch depends on its progress and the application's stop/cancellation mechanisms.

| Flow A | Flow B | Expected Result at Split | Notes |
|---|---|---|---|
| COMPLETED | COMPLETED | Success | Step after split can proceed |
| FAILED | COMPLETED | Branch failure must be reflected | Does not automatically roll back B's commits |
| COMPLETED | FAILED | Branch failure must be reflected | A can remain COMPLETED so restart skips it |
| FAILED | FAILED | Failure | Must inspect logs/metadata of **both** flows |
| STOPPED | COMPLETED | Stopped status must be handled | Does not automatically advance to next step as success |

Exact precedence/aggregated status can be influenced by flow transitions, custom `ExitStatus`, and framework version. Do not build business rules purely by guessing from the table: test COMPLETE/FAIL/STOP scenarios and inspect the actual `BatchStatus`/`ExitStatus` in `JobRepository`.

A failing step B can leave a worker A waiting on I/O; stop handling must be designed so it does not hang indefinitely. Check timeouts on datasources, sockets, remote APIs, and interruption policies; requesting a job stop does not guarantee immediate cancellation of an external non-cancellable operation.

### Log Enough to Distinguish Failures Across Both Flows

Each log entry should include:

```text
jobName, jobExecutionId, stepName, stepExecutionId,
flowName, startTime, endTime, duration, batchStatus, exitStatus,
readCount, writeCount, skipCount, retryCount (if any)
```

Note that `flowName` is not necessarily a default field in every log. You can place the flow name in MDC or log it at orchestration/lifecycle hooks; `StepExecution` remains the core metadata unit for lookup.

## 10. Restarting When Only One Flow Fails

Example of the first run:

```text
JobExecution #101       FAILED
  loadCustomerStep       COMPLETED
  publishCustomerStep    COMPLETED
  loadStockStep          COMPLETED
  verifyStockStep        FAILED
```

When **restarting the same JobInstance** with metadata intact in the repository, steps that are already COMPLETED are usually skipped and the failed step re-runs (unless explicitly configured with `allowStartIfComplete(true)` or a transition changes behavior). For flow B, `loadStockStep` is already complete and usually does not need to re-read; `verifyStockStep` is where the failure needs recovery.

Conditions that must be met:

1. **Stable job and step names:** renaming a step between restarts causes the framework to treat it as a different step.
2. **Persistent JobRepository:** stores `JobInstance`, `JobExecution`, `StepExecution`, and `ExecutionContext`; do not use ephemeral metadata if production recovery is required.
3. **Versioned/snapshot inputs:** flow B must not accidentally read different data on rerun.
4. **Properly restartable reader/processor/writer:** stateful components must save/restore checkpoints accurately; side effects must be idempotent.
5. **Separate a new JobInstance from a restart:** launching with different identifying job parameters creates a new `JobInstance`, not a restart of the old FAILED one.

If flow A finishes while B fails, decide from a business perspective whether **keeping A's results** is acceptable. Staging data by run ID helps avoid publishing new results when only one branch succeeds.

### Do Not Overuse Shared JobExecutionContext

Two concurrently running steps have separate `StepExecutionContext`s. If both update the same `JobExecutionContext` entry to pass data, updates can collide or persist unpredictably. Prefer:

- `StepExecutionContext` for each step's internal checkpoints.
- Staging/manifest tables keyed by run ID for data that needs aggregation.
- A post-join step querying committed state rather than reading a mutable object modified by both threads.

## 11. Sizing Parallelism to Real Resources

Even though the example has only two flows, this is still a heavy data workload. Two flows increasing I/O simultaneously can make total duration **longer** than sequential execution if both contend on the same disk or target database.

| Resource | What to Measure | Bottleneck Signs |
|---|---|---|
| CPU | Utilization, runnable threads, GC pauses | CPU pinned at ceiling, heavy context switching |
| RAM/GC | Heap, allocation rate, item buffer count | Rising GC, out-of-memory, high p99 latency |
| Database | Active/waiting pool connections, lock waits, commit latency | Threads waiting for connections, deadlocks, flat throughput |
| Disk | Throughput, IOPS, queue depth, latency | Both branches reading/writing the same disk drive up latency |
| Network/API | Request rate, retries, timeouts, 429/5xx | Downstream overloaded or rate-limited |
| JobRepository | Metadata save time, optimistic locking errors | Too many concurrent StepExecutions/transactions |

**Controlled measurement approach:**

1. Run flow A alone and record `T_A`, throughput, and resource usage.
2. Run flow B alone and record `T_B`.
3. Run the A+B split, recording total duration and each branch's duration.
4. Compare against `T_A + T_B` and `max(T_A, T_B)`. If there is no improvement, locate the saturated shared resource.
5. Repeat with realistic data volumes and multiple runs so cache/network fluctuations are not mistaken for speedup.

With exactly two flows, an executor with two worker threads is usually sufficient. Setting the pool to 20 **does not create 20 flows**. If one flow contains a step processing millions of items and that step itself is the bottleneck, consider a multi-threaded step, local/remote partitioning, or remote chunking depending on the model, rather than increasing split threads.

### TaskExecutor Considerations in Production

`SimpleAsyncTaskExecutor` is commonly seen in split documentation examples, but it is not a thread pool that reuses workers; production configurations generally prefer `ThreadPoolTaskExecutor` to manage concurrency and queuing. For two flows, set `corePoolSize` and `maxPoolSize` large enough for two concurrent tasks. Do not reuse an executor already saturated by unrelated tasks if the job must meet an SLA.

The thread pool only schedules flows; database, HTTP, and JVM tasks still consume real resources. Separate limits may be needed in processors/writers and the connection pool. Never double concurrency at every layer without measuring.

## 12. Observability, Testing, and Troubleshooting

### Common Symptoms

| Symptom | Possible Cause | Where to Check |
|---|---|---|
| Two branches still run one after another | Synchronous executor used; pool has only one thread; flows chained with `next()` | Check `split(executor)` DSL and thread names/timestamps |
| Job ends FAILED even though one branch COMPLETED | The other branch failed; split aggregates failure | Inspect each `StepExecution` and root error |
| Report runs before the second branch finishes | Report is at the end of branch A rather than after the split | Move report to a post-join step |
| Results of both flows mix together | Stateful singleton writer/reader or shared output path | Scope, mutable state, transactions, and file paths |
| Enabling split makes the job slower | Shared DB/disk/API downstream became a bottleneck | Compare metrics when flows run alone vs together |
| Restart re-reads already processed data | Different JobInstance, changed step name, `allowStartIfComplete`, or non-idempotent writer | Inspect job parameters, metadata, and configuration |
| One step runs for a very long time after the other branch FAILED | Task waiting on I/O or not responding to stop | Set timeouts, inspect thread dumps and downstream |
| Optimistic locking in JobRepository | Component or listener updates shared metadata improperly | Inspect state access, transactions, listeners, and logging |

### Tests You Should Run

- **Concurrency test:** create two mock steps each sleeping for 3 seconds; compare timestamps to confirm the two branches overlap in time while each flow preserves its own order.
- **Failure test:** force `verifyStockStep` to FAIL, verify that `customerFlow` is not automatically rolled back, the job reflects failure, and `summaryStep` does not run as a success path.
- **Restart test:** restart the same `JobInstance`, verify that COMPLETED steps are skipped and side effects are not duplicated.
- **Contention test:** have both flows write to the DB concurrently and compare connection counts and lock waits against sequential runs.
- **Idempotency test:** replay a failure right after a commit, verifying no duplicates occur.

A proper test must observe **state in JobRepository**, committed data, and per-flow timelines; merely seeing two different thread names is not enough to prove performance or correctness.

## 13. Hands-On Exercise: Run Two Flows Then Consolidate

Build the `nightlyImportWithSummary` job consisting of:

- **Flow A:** `readCustomersStep` → `writeCustomersStep`.
- **Flow B:** `readStockStep` → `writeStockStep`.
- **Post-join Step C:** `publishSummaryStep`; publish only when both datasets are complete and reconciliation passes.

Use the same `importRunId` across steps, but write results to two separate staging tables with unique keys on run ID and business key. Use a two-thread pool and a fixed input snapshot. Perform these runs:

1. A takes 8 seconds, B takes 12 seconds. Measure sequential job duration vs split duration, verifying ordering A1→A2, B1→B2, and C running **after both**.
2. Force flow B to fail after one committed chunk. Confirm the job is FAILED, step C does not publish, and A's staging results remain without being visible downstream.
3. Fix the error and restart the same `JobInstance`. Verify COMPLETED steps are skipped, no duplicate writes occur, and C publishes only when conditions are met.
4. Increase write load from both flows to the same DB until connection wait/lock wait rises. Identify the threshold where split stops reducing total duration.
5. Add a real dependency from B to A (e.g., B needs a table populated by A) to see why the two branches are no longer independent. Fix the graph by placing the dependent step **after** the join or removing the split for the ordered segment.

Success criteria: timelines prove the two flows overlap, each flow preserves its own order, no partial data is published, failure/restart does not duplicate side effects, and pool sizing is backed by measured metrics.

## 14. Comparison with Other Spring Batch Scaling Approaches

| Technique | Parallel Execution Unit | Typically Used When |
|---|---|---|
| **Parallel steps with split** | Two or more independent **flows/steps** | A job has distinct business branches that can run concurrently |
| Multi-threaded step | Chunks within **a single step** | One step reading/processing many items needs concurrency; must verify reader/writer thread safety |
| Local partitioning | Multiple `StepExecution`s for **data partitions** | One large task can be split into independent partitions within one JVM |
| Remote partitioning | `StepExecution`s across **multiple worker processes** | Need multiple machines with separate data partitions |
| Remote chunking | Manager reads/splits chunks; workers **process chunks** | Reading is fast but processing/writing is heavy, suitable for message transport |

Choose split when you have **two independent business flows**; choose partitioning when you want to **divide one large dataset into many similar parts**. Both styles can be combined, but each layer of parallelism increases contention and operational overhead. For example, running two flows in parallel where each flow also partitions by file can spawn more workers than DB connections; concurrency must be bounded by total load.

## 15. Pre-Deployment Checklist

1. Both branches have no ordering-sensitive data dependency; if one exists, orchestrate properly before/after the join.
2. Step names are unique and stable across restarts; `JobRepository` uses persistent storage.
3. Stateful readers/writers/processors per branch are isolated, and thread safety is verified.
4. Each branch has appropriate transactions; committed data remains valid if the other branch fails.
5. Job parameters and input snapshots allow accurate restarts of the same `JobInstance`.
6. The executor has at least two threads when running two flows concurrently, while staying resource-bounded.
7. Metrics are collected for per-branch duration, throughput, retry/skip, connection/lock wait, and step status.
8. Aggregation step runs after the split; output is published by version/run ID after reconciliation.
9. Failure, stop, and restart have been tested on representative data, not only the happy path.

**Key takeaway:** `split()` parallelizes Spring Batch **orchestration**, not every item inside a step automatically. To realize real gains, the two flows must be business-independent, have enough resources to run together, keep state/transactions under control, and have a recovery strategy when only one branch fails.

## References

- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html), *Parallel Steps* section.
- [Spring Batch Reference — Controlling Step Flow](https://docs.spring.io/spring-batch/reference/step/controlling-flow.html).
- [Spring Batch Reference — Configuring and Running a Job](https://docs.spring.io/spring-batch/reference/job/configuring.html).
- [Spring Framework Reference — Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html).
