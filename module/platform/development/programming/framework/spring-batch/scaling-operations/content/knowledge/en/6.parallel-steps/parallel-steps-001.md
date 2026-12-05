# Split Flows in a Job with Spring Batch

In a large-scale data processing system, not every task needs to wait for the preceding task to finish. For example, an end-of-day data ingestion Job needs to load **customers** and **orders** from two independent sources, and only then generate a consolidated report. If executed sequentially, the total processing time equals the sum of the durations of each task group. **Parallel Steps** allow you to organize independent Steps into **Flows that run concurrently within the same Job**, reducing wait time while preserving Spring Batch's state management, error handling, and restart mechanisms.

This lesson focuses on **split flows in a Job**: when to use them, how to configure them in Java, thread and resource constraints, failure handling, and verifying operational effectiveness. This is a way to scale Spring Batch within the **same application process**; to distribute workload across multiple processes or servers, a different architecture such as remote partitioning or remote chunking is required.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish between `Job`, `Step`, `Flow`, and `split`; explain parallelism boundaries and synchronization points.
2. Build two Flows consisting of Steps that run sequentially within each Flow but concurrently with the other Flow.
3. Configure a bounded `TaskExecutor`, and identify data, transaction, and thread safety constraints between branches.
4. Predict Job behavior when one Flow succeeds, another Flow fails, and when restarting the same `JobInstance`.
5. Measure execution time, evaluate bottlenecks, and choose parallel steps over multi-threaded steps or partitioning when appropriate.

## 2. Why Use Split Flows?

Suppose an end-of-day data ingestion pipeline has the following steps:

- **Customers** branch: `importCustomersStep` → `validateCustomersStep`.
- **Orders** branch: `importOrdersStep` → `validateOrdersStep`.
- Final step: `publishReportStep`, which should only run after both branches complete successfully.

If the entire pipeline is serialized, the orders branch must wait for the customers branch even though it does not need the customers branch's output to perform its own work. With a split flow, the two step sequences can be launched concurrently:

```mermaid
flowchart LR
    S((Job starts)) --> X{Split}
    X --> C1["importCustomersStep"]
    C1 --> C2["validateCustomersStep"]
    X --> O1["importOrdersStep"]
    O1 --> O2["validateOrdersStep"]
    C2 --> J{Synchronize Flows}
    O2 --> J
    J --> R["publishReportStep"]
    R --> E((Job ends))
```

**Two ordering levels to keep in mind:**

- **Within a Flow**, Steps still follow the declared order sequentially, unless the Flow has its own state routing.
- **Between Flows placed in a split**, Spring Batch submits the Flows to a `TaskExecutor` for concurrent execution. Before transitioning to the next state, the split **waits for all Flows to finish** and aggregates their execution results.

The synchronization point after a split is often called a *join* in flow models. This is built-in synchronization behavior of `split`; you do not need to build your own counter or `CountDownLatch` in business logic.

### Conditions for Two Branches to Be Truly Independent

Two Flows should only run concurrently if importing orders does not depend on **incomplete** results from the customers branch. If `importOrdersStep` must immediately look up customers imported by `importCustomersStep`, splitting the two Steps into concurrent branches can cause missing data, inconsistent queries, or foreign key errors.

Some ways to handle dependencies:

| Situation | Appropriate Design |
| --- | --- |
| Two separate sources writing to separate staging tables | Put them into two parallel Flows |
| Orders strictly depend on newly imported customer data | Import customers first, then process orders; or change the staging pipeline to decouple the dependency |
| Two branches produce independent results, and the report needs both | Split the two branches, place the report Step **after** the split |
| Need to divide the **same dataset** into multiple processing ranges | Consider partitioning instead of manually creating multiple Flows for each range |

## 3. Participating Spring Batch Components

| Component | Role in the Problem |
| --- | --- |
| `Job` | Overall processing unit, with `JobExecution`, status, and runtime parameters |
| `Step` | Unit of work with `StepExecution`, transactions, metrics, status, and restart mechanism |
| `Flow` | Navigation graph between Steps or other Flows; contains transitions based on `ExitStatus` |
| `FlowBuilder` | API for declaring order, conditions, and splitting of Flows |
| `TaskExecutor` | Determines which threads execute the Flows and the available concurrency level |
| `JobRepository` | Stores metadata for Jobs/Steps and supports tracking and restart |

`split` **does not automatically partition** a large Step into multiple data chunks, nor does it make a Step's `ItemReader` or `ItemWriter` inherently thread-safe across multiple threads. Each branch has its own Steps, each with its own `StepExecution` and transactions. Steps belonging to different branches may overlap in execution time.

## 4. Configuring a Split Flow in Java

The following example uses configuration based on modern Spring Batch `JobBuilder` and `FlowBuilder` (Spring Batch 5/6). Assume the four data import/validation `Step` beans and the `publishReportStep` bean are already defined using chunk-oriented Steps or Tasklets respectively. The code focuses on **how to wire Steps into Flows and a Job**.

```java
import org.springframework.batch.core.Job;
import org.springframework.batch.core.Step;
import org.springframework.batch.core.job.builder.JobBuilder;
import org.springframework.batch.core.job.builder.FlowBuilder;
import org.springframework.batch.core.job.flow.Flow;
import org.springframework.batch.core.job.flow.support.SimpleFlow;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.core.task.TaskExecutor;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
public class ParallelImportJobConfig {

    @Bean
    public Flow customersFlow(
            @Qualifier("importCustomersStep") Step importCustomersStep,
            @Qualifier("validateCustomersStep") Step validateCustomersStep) {
        return new FlowBuilder<SimpleFlow>("customersFlow")
                .start(importCustomersStep)
                .next(validateCustomersStep)
                .build();
    }

    @Bean
    public Flow ordersFlow(
            @Qualifier("importOrdersStep") Step importOrdersStep,
            @Qualifier("validateOrdersStep") Step validateOrdersStep) {
        return new FlowBuilder<SimpleFlow>("ordersFlow")
                .start(importOrdersStep)
                .next(validateOrdersStep)
                .build();
    }

    @Bean
    public ThreadPoolTaskExecutor flowExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(2);
        executor.setMaxPoolSize(2);
        executor.setQueueCapacity(0);
        executor.setThreadNamePrefix("batch-flow-");
        return executor;
    }

    @Bean
    public Flow importSplitFlow(
            @Qualifier("customersFlow") Flow customersFlow,
            @Qualifier("ordersFlow") Flow ordersFlow,
            @Qualifier("flowExecutor") TaskExecutor flowExecutor) {
        return new FlowBuilder<SimpleFlow>("importSplitFlow")
                .split(flowExecutor)
                .add(customersFlow, ordersFlow)
                .build();
    }

    @Bean
    public Job parallelImportJob(
            JobRepository jobRepository,
            @Qualifier("importSplitFlow") Flow importSplitFlow,
            @Qualifier("publishReportStep") Step publishReportStep) {
        return new JobBuilder("parallelImportJob", jobRepository)
                .start(importSplitFlow)
                .next(publishReportStep)
                .build()
                .build();
    }
}
```

**How to read this configuration:**

1. `customersFlow` declares `importCustomersStep` followed by `validateCustomersStep`. Similarly, `ordersFlow` handles the orders side.
2. `flowExecutor` provides two worker threads for the **two Flows** in the example. Because it is a Spring-managed bean, the container handles the executor's initialization/shutdown lifecycle.
3. `importSplitFlow` groups the two Flows and requests execution using the `TaskExecutor`. `.add(customersFlow, ordersFlow)` adds both branches to the same split.
4. `parallelImportJob` runs the split first; only after the split **completes successfully** does `publishReportStep` run.
5. The two `.build()` calls at the end have different responsibilities: completing the Job flow definition, then creating the `Job` object.

In Spring Batch versions supporting `.start(flow1).split(executor).add(flow2)`, you can also chain directly. Putting the split in its own `Flow` as shown above makes the synchronization boundary clear and makes it convenient to place the next Step after the split. Avoid attaching a split arbitrarily in the middle of an already complex chained Flow; structure the split section as a separate Flow.

### Why Must an Asynchronous TaskExecutor Be Provided?

Declaring a split is **not enough** to guarantee that two Flows run concurrently. If you use `SyncTaskExecutor`, Flows execute immediately on the calling thread and in practice run sequentially. An asynchronous `TaskExecutor` with sufficient execution capacity is required to observe overlap between the two branches.

A proactively bounded `ThreadPoolTaskExecutor` is usually easier to operate than unbounded thread creation. In the example:

- `corePoolSize = maxPoolSize = 2`: at most two threads for this executor.
- `queueCapacity = 0`: does not queue tasks beyond capacity; tasks may be rejected when the pool is busy, such as when multiple Jobs share the executor.
- Thread count is **not synonymous** with DB connection count; both must be sized alongside transactions and other Jobs in the application.

The two-thread configuration only illustrates **a single Job run with two branches**. With multiple concurrent JobExecutions or more Flows, you must measure load and choose appropriate pool/queue/rejection policies. An overloaded executor or rejected tasks can cause split execution to fail.

## 5. Execution Flow: Where Is Parallelism, Where Is Waiting?

Assuming each branch starts around the same time, the execution timeline may look like this (actual ordering depends on the scheduler and processing time):

```text
Thread batch-flow-1       Thread batch-flow-2           Job Orchestration
        |                         |                           |
 importCustomersStep       importOrdersStep             split starts
        |                         |                           |
 validateCustomersStep     validateOrdersStep                 |
        |                         |                           |
    COMPLETED                  COMPLETED                       |
        +-------------------------+---------------------------+
                                                              |
                                                     publishReportStep
                                                              |
                                                         Job ends
```

**Note on results:** `split` waits for all launched Flows to finish and then aggregates `ExitStatus`; a failure in one Flow does not mean Spring Batch will immediately stop or roll back the remaining Flows. Committed changes in other Steps are not automatically reverted.

Within each Step, Spring Batch still applies transactions, chunk commits, retries, skips, and checkpoints according to that Step's configuration. `split` only changes **how Flows are orchestrated**; it does not turn all Steps in a Job into a single shared transaction.

## 6. Data Independence and Thread Safety

When two Flows run on two threads, shared objects are a bigger source of bugs than the `split` API itself.

### 6.1. State of Readers, Processors, Writers, and Listeners

A Flow has its own Steps, yet it can accidentally share a stateful singleton bean. For example, if the `ItemReader` of branch A and branch B share a mutable read cursor, both can overwrite each other's current position. For stateful components:

- Prefer giving each Step its own appropriately scoped component; use `@StepScope` when state per `StepExecution` or runtime parameters is needed.
- Do not share mutable counters, buffers, caches, or file cursors between two branches without explicit synchronization.
- A shared bean should only be accessed concurrently if it is truly thread-safe, or if the branches' data is completely isolated.
- Check listeners and underlying services as well, not only the direct `ItemReader`/`ItemWriter`.

**Example bug:** two Steps write to `output.csv` using two independent `FlatFileItemWriter` beans pointing to the same path. Each writer assumes it owns the file; the result can be interleaved data or overwritten content. Better yet, write to `customers.csv` and `orders.csv`, then merge in a Step after the join.

### 6.2. Step and Job ExecutionContext

`StepExecutionContext` stores checkpoints and per-Step state; place values such as read offsets or processed batch counts here. `JobExecutionContext` is scoped to the entire Job. Concurrent branches should avoid modifying the same Job-level context keys; shared updates must not be treated as atomic increments/writes.

If the reporting Step needs information from both branches, you can:

1. Have each branch save results to separate staging tables or artifacts with an appropriate `jobExecutionId`/batch ID identifier.
2. Or write distinct keys to the context and organize data transfer/merging after all branches finish, with explicit synchronization if needed.
3. Have `publishReportStep` read results **after the split**, when no branch is still modifying the input data.

Do not use a global Java variable as a temporary data-passing channel between Flows: multiple JobExecutions in the same process could use that variable concurrently.

### 6.3. Transactions and Shared Resources

| Resource | Risk When Running in Parallel | Mitigation |
| --- | --- | --- |
| Same DB table | Lock contention, deadlocks, updating the same records | Partition data/key ranges, keep transactions short, use indexes and consistent lock ordering |
| Connection pool | Connection exhaustion when both Steps query or write | Size the pool for concurrent Steps/Jobs, leaving headroom for batch metadata transactions |
| Files and directories | Reading incomplete files, writing to the same destination | Use distinct paths per branch/run, publish output in a final step after completion |
| External APIs | Exceeding rate limits or mass timeouts | Limit concurrency, use retry with backoff, circuit breakers when needed |
| Memory and CPU | Increased GC, CPU contention, reduced throughput | Measure heap, chunk size, and worker count before increasing the pool |

**Idempotency is critical:** when a Job must restart, some data writes may already be committed. Favor business unique keys, controlled upserts, checkpoints, batch-ID tracking, and duplicate-prevention mechanisms. Parallel steps do not provide *exactly-once* semantics for external APIs, files, or databases merely because `JobRepository` stores state.

## 7. Failure, Retry, and Restart

Consider the first run of the same `JobInstance`:

| Step | Run 1 | When Restarting the Same JobInstance |
| --- | --- | --- |
| `importCustomersStep` | `COMPLETED` | Usually skipped |
| `validateCustomersStep` | `COMPLETED` | Usually skipped |
| `importOrdersStep` | `FAILED` after partial writes | Re-run according to restart and checkpoint configuration |
| `validateOrdersStep` | Not yet run | Runs once order import succeeds |
| `publishReportStep` | Not yet run because split failed | Runs after split succeeds |

This is standard behavior for a restartable Job where Steps do not set `allowStartIfComplete(true)`. Spring Batch stores `StepExecution` in `JobRepository`; when relaunching the **same JobInstance** in a restartable state, Steps that are already `COMPLETED` usually do not re-run. A failed Step must have a reader/writer and checkpoints designed to resume accurately; merely enabling restart in configuration does not solve duplicate writes in external systems.

Points to distinguish:

- **Retry** happens *within a single Step execution* when an error matches the retry policy; only if the limit is exceeded can the Step end as `FAILED`.
- **Restart** is a new `JobExecution` of the same `JobInstance` (keeping the corresponding identifying `JobParameters`), leveraging metadata from Steps that already ran.
- `allowStartIfComplete(true)` allows a completed Step to run again on restart; use deliberately because it can repeat side effects.
- A Flow can declare separate transitions for different `ExitStatus` values. The Job outcome and onward path depend on the **entire navigation ruleset**, and cannot be inferred from any single Step alone.
- If one Flow fails, the other Flow may still finish. Do not treat `split` as an emergency stop mechanism for all tasks or a distributed transaction with coordinated rollback.

In operations, before restarting you should be able to answer: *which Flow failed, which Step failed, how much data has already been committed, whether the target system has any non-rollbackable operations, and whether re-running will create duplicates?*

## 8. Measuring Bottlenecks Before and After Parallelization

Suppose the customers branch takes 12 minutes, the orders branch takes 8 minutes, and the reporting step takes 3 minutes. If the two branches are independent and resources are sufficient:

| Approach | Estimated Duration |
| --- | --- |
| Run both branches sequentially, then generate report | 12 + 8 + 3 = **23 minutes** |
| Split both branches, then generate report | max(12, 8) + 3 = **15 minutes** |
| Ideal time saved | **8 minutes**, before adding overhead and resource contention |

This is an **estimate**, not a speed guarantee. Increasing thread count may not help if the DB has already hit I/O limits, the connection pool is too small, or Steps lock the same data table.

To evaluate effectiveness, you should record:

1. `JobExecutionId`, Step/Flow names, `startTime`, `endTime`, and status; compare timelines to verify whether Steps in the two branches actually overlap.
2. Duration of each Step, records read/written, commits/rollbacks, retries/skips; find the longest Step on the path to the join.
3. CPU, heap/GC, active connections, connection/lock wait times, I/O, and target system rate limits.
4. Performance across multiple runs and when multiple Jobs run concurrently, not just on a single test with small data.

If branch A takes 12 minutes while branch B takes only 1 minute, optimizing B down to 10 seconds barely reduces total time after the split; the bottleneck has shifted to A or the post-join step.

## 9. How Does Split Flow Differ from Other Scaling Approaches?

| Technique | Unit of Parallelism | Best Suited When | Key Considerations |
| --- | --- | --- | --- |
| **Parallel Steps / split flow** | Multiple independent Flows/Steps of the same Job | There are several distinct groups of responsibilities with low cross-dependency | Must manage resources and state across branches |
| Multi-threaded Step | Work within **a single Step** | One Step processes many items and the read/write model supports concurrent execution | Check thread safety, transactions, and how the framework implements concurrency in the version in use |
| Local partitioning | Multiple `StepExecution`s processing data partitions of the **same Step logic** | Data has clear partitionable keys/ranges | Needs a `Partitioner`, balanced partitions, and checkpoints |
| Remote partitioning | `StepExecution`s distributed across multiple workers | Need to scale out across multiple processes/machines | Adds network, broker/middleware, and worker failure handling |
| Remote chunking | Chunks sent to workers from the manager | Want to distribute item/chunk processing | Needs transport mechanism and guaranteed reprocessing |

For example, importing customers and importing orders are **two different responsibilities** → split flow is suitable. Importing **100 million orders from the same source** by ID range → consider partitioning. Both techniques can also be combined, but total concurrency must be calculated across **all layers** to avoid multiplying workers beyond resource capacity.

## 10. Common Design Mistakes

1. **Placing a dependent Step inside a parallel branch:** a Step that needs data from another Flow will read incomplete data. Move that Step after the join or design explicit staging.
2. **Using a synchronous executor or too few workers:** code has `split` yet execution time remains sequential. Check thread names and actual timelines.
3. **Increasing pool size without measuring connections/locks:** more threads only increase timeouts, deadlocks, or DB latency.
4. **Sharing mutable components or target files:** both branches compete for state, causing lost checkpoints or corrupted data.
5. **Assuming one Flow failure rolls back other Flows:** each Step has its own commit boundary; business-level recovery or compensation strategies are needed.
6. **Restarting with different identifying JobParameters while expecting old Steps to be skipped:** that usually creates a **new JobInstance**, not reusing the previous instance's restart state.
7. **Inserting a split inside a complex Flow chain without separating boundaries:** may not be supported properly by the builder API. Use a dedicated `splitFlow` and link it to preceding/following Steps.
8. **Measuring Step duration alone while ignoring the Job:** total duration depends on the slowest branch, the join point, post-join steps, and contention with other Jobs.

## 11. Suggested Hands-On Exercise

Create three independent Step groups that can be tested with small datasets:

- Flow A: read customers file → validate record count.
- Flow B: read orders file → validate record count.
- After split: generate a consolidated report only when data from both sources is ready.

**Trial 1 — sequential:** chain the Steps in a single sequence, record start/end times. **Trial 2 — parallel:** create two Flows and a two-worker `ThreadPoolTaskExecutor`, compare timelines and overall Job duration. **Trial 3 — failure:** intentionally make `importOrdersStep` fail after a checkpoint, observe `JobRepository`, then restart the **same JobInstance**. Verify that the completed customers Flow does not re-run under default configuration, and the report only runs when the split completes.

When verifying, do not just compare total duration: cross-check total records, duplicate records, each Step's status, output data, and rolled-back transactions. A faster Job with missing data does not meet the goal.

### Self-Check Questions

1. In the diagram at the beginning of the lesson, why must `publishReportStep` be placed after the split?
2. Do two Flows still run in parallel if `SyncTaskExecutor` is passed to `split`?
3. Why can two Flows with separate Steps still encounter thread safety issues?
4. When `ordersFlow` fails, does Spring Batch automatically roll back the committed results of `customersFlow`?
5. When would you replace a split flow with partitioning?

## References

- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html), **Parallel Steps** section.
- [Spring Batch Reference — Controlling Step Flow](https://docs.spring.io/spring-batch/reference/step/controlling-flow.html), **Split Flows** section.
- [Spring Batch Reference — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/restart.html).
- [Spring Batch API — FlowBuilder](https://docs.spring.io/spring-batch/reference/api/org/springframework/batch/core/job/builder/FlowBuilder.html).
