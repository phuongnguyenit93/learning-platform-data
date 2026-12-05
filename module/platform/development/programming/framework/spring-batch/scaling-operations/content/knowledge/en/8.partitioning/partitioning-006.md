# StepExecutionSplitter in Spring Batch Architecture

> **Chapter:** Partitioning
>
> **Module:** SPRING_BATCH_SCALING_OPERATIONS — Scaling Spring Batch for high-volume data workloads via multi-threaded steps, parallel steps, partitioning, and suitable distributed processing models. This lesson focuses on how `StepExecutionSplitter` creates and selects worker executions, maintains consistency across retry/restart, and supports bottleneck measurement and job operations on real resources.

## Learning Objectives

After this lesson, you will be able to:

1. Identify the placement and responsibility of `StepExecutionSplitter` in Spring Batch's manager–worker architecture.
2. Distinguish `Partitioner`, `StepExecutionSplitter`, and `PartitionHandler` by **inputs, outputs, and execution timing**.
3. Understand why the splitter must combine partition names, `ExecutionContext`, and `JobRepository` history rather than simply generating a fresh list of work units every time.
4. Configure a partitioned step using `SimpleStepExecutionSplitter` via Spring Batch builders and know when customization is needed.
5. Diagnose skipped partitions, wrong-range reruns, failed workers, and performance issues in both local and remote partitioning.

## 1. What Component Is StepExecutionSplitter?

A job processing 20 million records can be divided into multiple independent work units, such as ID ranges or files. In Spring Batch, **partitioning** creates worker step executions so each worker reads, processes, and writes one portion of the data.

`StepExecutionSplitter` is the component that **translates a partition plan into an executable set of `StepExecution`s**, accounting for history and restart rules. It does not run `ItemReader` or `ItemWriter` itself, does not pick servers for execution, and does not replace `Partitioner`.

~~~mermaid
flowchart TB
    J["JobExecution"] --> M["Manager PartitionStep"]
    M --> H["PartitionHandler.handle(splitter, managerExecution)"]
    H --> S["StepExecutionSplitter.split(managerExecution, gridSize)"]
    S --> P["Partitioner: Map<key, ExecutionContext>"]
    S <--> R[("JobRepository: StepExecution history<br/>and ExecutionContext")]
    S --> E["Set of worker StepExecutions to run"]
    E --> H
    H --> W1["Worker StepExecution: range-0000"]
    H --> W2["Worker StepExecution: range-0001"]
    H --> W3["Worker StepExecution: range-0002"]
    W1 --> R
    W2 --> R
    W3 --> R
    H --> M
~~~

The diagram illustrates **the flow of responsibility**. In the standard implementation, `PartitionStep` invokes `PartitionHandler.handle(...)`, the handler invokes the splitter to obtain worker executions, and then dispatches those executions locally or remotely. Do not assume the manager always calls `split()` directly outside the handler.

### Three Easily Confused Components

| Component | Inputs | Outputs | Question Answered |
| --- | --- | --- | --- |
| `Partitioner` | `gridSize` and data-splitting plan | `Map<String, ExecutionContext>` | **What work is split?** Which dataset does each partition read? |
| `StepExecutionSplitter` | `manager StepExecution`, `gridSize`, metadata history, and partitioner | `Set<StepExecution>` | **Which worker executions need to run in this pass?** |
| `PartitionHandler` | Splitter and manager execution | Processed/collected worker `StepExecution`s | **Where do they run, how, and how are results gathered?** |

If the partitioner produces wrong boundaries, the splitter cannot fix overlapping ranges on its own. If the handler has 8 threads but the splitter returns only 3 worker executions, the handler only has 3 logical work units to run in that pass. If a partition finished before the job failed, the splitter can recognize that via metadata to avoid rerunning already-completed slices under normal restart policy.

## 2. API Contract of StepExecutionSplitter

The `StepExecutionSplitter` interface belongs to Spring Batch and centers on two concepts: the name of the step being split, and creating/selecting worker executions.

~~~java
// Abbreviated API signature to focus on the contract.
public interface StepExecutionSplitter {
    String getStepName();

    Set<StepExecution> split(
            StepExecution managerStepExecution,
            int gridSize) throws JobExecutionException;
}
~~~

Where:

- `managerStepExecution` is the execution of the **manager partition step** in the current run, identifying the `JobExecution`/`JobInstance` and history to consult.
- `gridSize` is the grid size hint provided by the handler to guide work-unit count. It does not guarantee that exact number of partitions and is **not synonymous** with concurrent threads or containers.
- `Set<StepExecution>` holds the **worker step executions selected for execution**. It is neither a `Set` of business records nor the partitioner's raw data map.
- `getStepName()` identifies the name of the worker step managed by the splitter.

`StepExecution` holds the step name, metadata ID, status, counters, `ExecutionContext`, and link to `JobExecution`. Each worker has its own checkpoint in context; a `@StepScope` reader can access assigned values such as an ID range or file name.

### Example Data Flowing Across Components

The Partitioner produces:

~~~text
range-0000 -> {minId: 1,     maxIdExclusive: 25001}
range-0001 -> {minId: 25001, maxIdExclusive: 50001}
range-0002 -> {minId: 50001, maxIdExclusive: 75001}
range-0003 -> {minId: 75001, maxIdExclusive: 100001}
~~~

The Splitter uses these keys to identify worker step executions with logical names like:

~~~text
ordersWorkerStep:range-0000
ordersWorkerStep:range-0001
ordersWorkerStep:range-0002
ordersWorkerStep:range-0003
~~~

Each worker execution receives its corresponding context. On the first run, with no prior history and all partitions needing execution, the returned set contains all four workers. On a restart, **the set to run may contain fewer than four** because the splitter checks the history of already-completed partitions. New execution IDs assigned by the repository may differ from the prior run, yet **partition keys and logical data ranges** must remain stable.

## 3. What Does SimpleStepExecutionSplitter Do?

`SimpleStepExecutionSplitter` is the commonly used implementation for partitioned steps in Spring Batch. It combines a `Partitioner` with `JobRepository` to manage the `StepExecution`s corresponding to each partition.

You can think of the splitter's work in the following phases:

1. **Determine partition identities.** Partition names are supplied by `Partitioner`; in some restart paths, a `PartitionNameProvider` may supply only the list of names to avoid rebuilding full contexts.
2. **Consult metadata.** Using the current `JobInstance` and worker step/partition names, look up relevant execution history in `JobRepository`.
3. **Select partitions needing execution.** Partitions that never ran, failed, or remained incomplete may be selected per restart policy. Completed partitions normally do not rerun unless a policy like `allowStartIfComplete` permits it.
4. **Create appropriate worker StepExecutions.** New executions belong to the current `JobExecution`, carrying the partition identity and the right context for the slice. For rerun partitions, saved checkpoint state must be carried over appropriately.
5. **Return the execution set to the handler.** `PartitionHandler` decides local or remote execution and collects statuses from workers.

Internal details of these steps vary by Spring Batch version and restart configuration. This is an **operational mental model**, not literal source code identical across every version.

### Diagram of an Initial Run and Restart

~~~mermaid
sequenceDiagram
    participant P as PartitionStep
    participant H as PartitionHandler
    participant S as StepExecutionSplitter
    participant R as JobRepository
    participant W as Worker step
    P->>H: handle(splitter, managerExecution)
    H->>S: split(managerExecution, gridSize)
    S->>R: Check history by partition name
    R-->>S: Prior StepExecution + status/context
    S-->>H: Worker executions to run
    H->>W: Execute selected workers
    W->>R: Commit/checkpoint/update status
    W-->>H: Worker status
    H-->>P: Collected results
~~~

If `Partitioner` keeps changing keys or maps the same key to different data on restart, the splitter cannot infer business intent on its own. It sees **names and metadata**, so **the data-splitting plan must remain stable** across the recoverable unit of work.

## 4. Partition Names and ExecutionContext Determine Restartability

Partition names are the keys of `Map<String, ExecutionContext>`. Each key must be **unique within a single partition output** and **stable for the same logical slice** across restarts.

| Factor | What Must Be Preserved | Failure if Changed Arbitrarily |
| --- | --- | --- |
| Partition name | E.g., `range-0002` always represents the same slice in a plan | Splitter cannot accurately match worker execution history |
| Data boundaries | `[minIdInclusive, maxIdExclusive)` fixed per partition | Duplicate or missed items when resuming from checkpoints |
| Data source | Deterministic snapshot, file manifest, watermark, or input version | Restart reads a different dataset than the prior run |
| Checkpoint state | Worker `ExecutionContext` bound to the right partition | Reader resumes from a position outside the current work slice |
| Write condition | Stable business key and idempotency rules | Retries may duplicate side effects |

Two partitions with **different** names can still read the same IDs if the SQL filter is wrong. Conversely, calling `put("range-0000", ...)` twice on the same `Map` leaves only **one** entry because `Map` overwrites the previous key. Unique partition keys help the splitter identify work slices, **but do not automatically guarantee data is partitioned correctly**.

Prefer half-open intervals:

~~~sql
SELECT id, order_code
FROM orders
WHERE id >= :minId
  AND id < :maxIdExclusive
ORDER BY id;
~~~

For example, `[1, 25_001)` and `[25_001, 50_001)` do not overlap. `ORDER BY id` must use a **unique and stable** sort key if using a paging reader and requiring restart. And if source data mutates while workers read, splitting ranges does not replace snapshots or watermarks.

### Why Random UUIDs Are Usually the Wrong Choice

If code generates a fresh `UUID.randomUUID()` as the partition key on every `partition()` call, restart names will **fail to match history**. The splitter will lack stable identities to recognize already-completed slices. You can use a UUID **generated once and persisted in a manifest**; the problem is regenerating names on every retry/restart, not the UUID format itself.

`PartitionNameProvider` is useful when building full partition contexts is expensive. When supported, the set of names supplied on restart **must match** the originally generated names. It optimizes identity resolution, but does not fix partition overlaps or replace checkpoint persistence.

## 5. Java Example: Configuring the Splitter via the Manager Builder

In Spring Batch 5.x applications, the standard configuration supplies a `Partitioner` and worker `Step` to `StepBuilder`. The framework wires the appropriate splitter and handler via the builder.

The illustrative example below fixes four ranges to focus on the **partitioner → splitter → handler** relationship. In production, derive boundaries from a data plan/snapshot persisted for the `JobInstance`.

~~~java
import java.util.LinkedHashMap;
import java.util.Locale;
import java.util.Map;

import org.springframework.batch.core.Step;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ExecutionContext;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
class OrdersPartitionConfig {

    @Bean
    Partitioner ordersPartitioner() {
        return gridSize -> {
            Map<String, ExecutionContext> result = new LinkedHashMap<>();

            for (int i = 0; i < 4; i++) {
                long minId = 1L + i * 25_000L;
                long maxIdExclusive = minId + 25_000L;
                String key = String.format(Locale.ROOT, "range-%04d", i);

                ExecutionContext context = new ExecutionContext();
                context.putLong("minId", minId);
                context.putLong("maxIdExclusive", maxIdExclusive);

                if (result.putIfAbsent(key, context) != null) {
                    throw new IllegalStateException("Duplicate partition key: " + key);
                }
            }

            return result;
        };
    }

    @Bean
    ThreadPoolTaskExecutor ordersPartitionExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(8);
        executor.setThreadNamePrefix("orders-partition-");
        executor.initialize();
        return executor;
    }

    @Bean
    Step ordersManagerStep(
            JobRepository jobRepository,
            @Qualifier("ordersWorkerStep") Step workerStep,
            @Qualifier("ordersPartitioner") Partitioner partitioner,
            ThreadPoolTaskExecutor ordersPartitionExecutor) {

        return new StepBuilder("ordersManagerStep", jobRepository)
                .partitioner(workerStep.getName(), partitioner)
                .step(workerStep)
                .gridSize(4)
                .taskExecutor(ordersPartitionExecutor)
                .build();
    }
}
~~~

**In this configuration:**

- `ordersPartitioner` returns a `Map` with unique keys and contexts containing ID ranges.
- The partitioned step builder sets up worker-execution splitting logic, typically using `SimpleStepExecutionSplitter`; there is no need to call `split()` manually in application services.
- The local handler dispatches worker executions to `TaskExecutor`. Four partitions do not automatically mean 4× speed: CPU, memory, database pool, and I/O costs determine actual throughput.
- `ordersWorkerStep` is a separately defined step bean, e.g., a chunk step reading from `ExecutionContext` with matching transaction, processor, and writer settings.
- `gridSize(4)` is merely a hint; the example uses a fixed four-range plan to preserve identity across restarts. In real problems, specify rules for generating partitions when worker counts or data sizes change.

### Reader Consuming the Exact Range Bound by the Splitter to the Worker

Each worker `StepExecution` needs its own reader matching the range declared by the partitioner:

~~~java
@Bean
@StepScope
JdbcPagingItemReader<OrderRow> ordersByRangeReader(
        DataSource dataSource,
        @Value("#{stepExecutionContext['minId']}") Long minId,
        @Value("#{stepExecutionContext['maxIdExclusive']}") Long maxId) {

    return new JdbcPagingItemReaderBuilder<OrderRow>()
            .name("ordersByRangeReader")
            .dataSource(dataSource)
            .selectClause("SELECT id, order_code")
            .fromClause("FROM orders")
            .whereClause("WHERE id >= :minId AND id < :maxId")
            .parameterValues(
                    Map.of("minId", minId, "maxId", maxId))
            .sortKeys(Map.of("id", Order.ASCENDING))
            .rowMapper((rs, rowNum) -> new OrderRow(
                    rs.getLong("id"),
                    rs.getString("order_code")))
            .pageSize(500)
            .saveState(true)
            .build();
}
~~~

This example assumes `OrderRow` is a business data type, `orders.id` is unique, and the reader is imported from `org.springframework.batch.item.database` / `...builder`; `Order` is the sort-order enum from Spring Batch JDBC. `@StepScope` and `@Value` come from Spring Framework. Worker step/transaction manager/writer configuration is omitted to focus on consuming the partition context.

`@StepScope` instantiates the bean per **worker StepExecution**, giving each partition its own reader and checkpoint. If the worker step itself uses a **multi-threaded chunk step**, threads within that worker may share one step-scoped reader; thread safety must still be evaluated separately.

### When You Need Explicit SimpleStepExecutionSplitter Configuration

When building a `PartitionStep` manually or implementing a custom `PartitionHandler`, you may interact directly with `SimpleStepExecutionSplitter`. This pattern is oriented toward advanced integration paths:

~~~java
StepExecutionSplitter splitter = new SimpleStepExecutionSplitter(
        jobRepository,
        false,                 // allowStartIfComplete
        "ordersWorkerStep",
        ordersPartitioner);

// Handler is invoked by manager and uses splitter to select worker executions.
Collection<StepExecution> results =
        partitionHandler.handle(splitter, managerStepExecution);
~~~

The snippet above represents **framework/advanced-configuration internals**, not code to drop into every `@Bean`/business service or invoke arbitrarily. Variables `managerStepExecution` and `partitionHandler` are provided by the step execution machinery. If you use the standard builder from the previous example, avoid creating a second standalone splitter that duplicates coordination flow.

## 6. Restart: The Splitter Must Consult History Instead of Blindly Re-Splitting

Consider a job importing four data ranges under the same `JobInstance`:

| Partition key | Range | First Run | On Normal Restart |
| --- | --- | --- | --- |
| `range-0000` | `[1, 25001)` | `COMPLETED` | Not selected to rerun unless policy requires |
| `range-0001` | `[25001, 50001)` | `FAILED` | Creates/selects execution to rerun |
| `range-0002` | `[50001, 75001)` | `COMPLETED` | Not selected to rerun unless policy requires |
| `range-0003` | `[75001, 100001)` | `STOPPED` | Considered for continuation per restart policy |

In this hypothetical scenario, the splitter can return worker executions to run for `range-0001` and `range-0003`. Exact results depend on persisted statuses, restart settings, and overrides such as `allowStartIfComplete`. The key takeaway: **do not automatically rerun all four merely because the manager was restarted**.

### Scenarios to Distinguish

**Chunk rollback then retry:** A worker `StepExecution` may retry a chunk according to the step's retry/skip policy. This is error handling *inside the worker*; it does not mean the splitter is called on every item retry.

**Worker fails, job restarts:** A new `JobExecution` is created for the same `JobInstance` (if the job is restartable). The splitter consults metadata to determine which workers must continue/rerun. The new run's `StepExecutionId`s may differ, yet partition names must remain stable.

**A partition already completed:** Can be skipped on restart by default; `allowStartIfComplete` affects this decision. Do not turn on rerunning completed partitions just "to be safer" when the writer is not idempotent.

**Manager receives no reply from worker:** A worker may have committed several chunks while the manager is still waiting or disconnected. Before re-dispatching remote work, inspect metadata and enforce protections against concurrent execution/duplicate writes.

**Re-running the same data under a new JobInstance:** Prior executions do not automatically deduplicate a different `JobInstance`. If business rules allow source replay, the writer still needs an idempotency key to guard processed records.

### Restart Failure Caused by Changing the Partition Plan

Suppose `range-0001` initially represented `[25_001, 50_001)` and checkpointed at ID 39,000. After an incident, someone edits the code so the same key `range-0001` now represents `[40_001, 80_001)`. Even though the splitter matches the name from the repository, **the old checkpoint and new data range no longer match**; records may be skipped or processed twice.

Therefore, tie the partition plan to an input version, file manifest, or stable watermark. If re-splitting is unavoidable, treat it as **a new processing plan** with an explicitly defined replay/idempotency strategy.

## 7. StepExecutionSplitter in Remote Partitioning

When manager and workers live in separate JVMs, **the splitter still normally runs on the manager side**. The handler can use `MessageChannelPartitionHandler` to send worker requests through Spring Integration/a message broker.

~~~mermaid
flowchart LR
    M["Manager JVM"] --> S["StepExecutionSplitter"]
    S <--> R[("Shared JobRepository")]
    S --> H["MessageChannelPartitionHandler"]
    H --> Q["Broker / request channel"]
    Q --> A["Worker JVM A"]
    Q --> B["Worker JVM B"]
    A --> R
    B --> R
    A --> D[("Database / target")]
    B --> D
~~~

In this model, the splitter still returns the set of `StepExecution`s to run. The handler decides how to dispatch requests; workers must resolve the corresponding `StepExecution`/context and execute the worker step with the matching name. You can use a reply channel or repository polling depending on the integration configuration.

**Do not confuse with remote chunking:** Remote partitioning sends **requests to run a partition/worker step**; remote chunking sends **item chunks** read by the manager. The splitter belongs to the *partition execution* flow, not an item-level chunk splitter.

When multiple JVMs collaborate, operational concerns go beyond key splitting:

- The broker may redeliver requests or lose acknowledgements; design dedup/claiming and handling for ambiguous outcomes.
- Multiple workers write to a shared database; unique constraints, transactions, and idempotency reduce duplicate-write risks.
- `JobRepository` must be consistent enough for manager and workers to observe execution state; remote designs usually require a shared repository backend.
- Retry/restart must restrict the chance of **two workers processing the same partition** simultaneously, especially during timeouts and flaky networks.
- `gridSize`, broker queues, and worker slots are distinct quantities; increasing partition count does not automatically expand target database capacity.

## 8. Finding Bottlenecks and Measuring Splitter Outcomes

Because the splitter mostly creates/selects **execution metadata**, its cost is usually tiny compared to reading/processing/writing data. However, with very large partition counts or a slow repository, planning and coordination overhead can become noticeable.

| Symptom | Possibilities to Check | What to Observe |
| --- | --- | --- |
| Job takes long before workers start | Creating too many partitions, slow metadata queries, repository connection shortage | Partition/split time, JobRepository latency |
| Manager waits while few workers are active | Handler/executor/broker lacks slots or workers are failing | Active threads, queue depth, worker status |
| Restart reruns already-processed slices | Partition keys changed, metadata mismatch, `allowStartIfComplete` | Compare keys/contexts/statuses per JobInstance |
| Some data regions are never read | Duplicate keys overwriting entries, gaps in ranges, incomplete partitioner | Inspect map keys and reconcile against input |
| Workers write duplicate items | Overlapping ranges, shared reader, or non-idempotent replay | Check query predicates and unique business keys |
| Some partitions run much longer | Skewed data distribution, different query plans, lock contention | Per-partition duration, read/write counts, and DB waits |
| Increasing grid size does not speed up job | CPU/I/O/connection-pool bottleneck or rising coordination overhead | Benchmark concurrency against a fixed dataset |

Measure at least:

1. **Preparation time:** from manager start until the first worker begins executing; when needed, separate partition/split time from dispatch time.
2. **Worker progress:** `readCount`, `writeCount`, `filterCount`, skips, and `rollbackCount` per `StepExecution`, along with duration and status.
3. **Correctness:** unique input/output business IDs, duplicates/no-ops, checksums, or business invariants.
4. **Infrastructure:** CPU, heap/GC, thread pools, connection pools, disk/network, broker lag, and DB wait times.
5. **Recoverability:** how many partitions are `COMPLETED`, `FAILED`, `STOPPED`, and need retries on restart.

`readCount` and `writeCount` are **per-StepExecution counters**, not proof of database rows actually modified. The manager step can report very different counters than workers; when aggregating across restarts, distinguish attempted work volume from **unique** business outcomes.

## 9. Testing Splitter Correctness

A useful test suite covers the partition plan, repository, and worker execution:

| Scenario | Expected Check |
| --- | --- |
| Initial partition creation | Every key unique, right context, full input coverage, zero overlap |
| `gridSize` is 8 while partitioner fixes 4 ranges | Only 4 logical slices created; does not invent 4 extra ranges |
| Partition completes before incident | Not rerun against policy within the same JobInstance |
| Partition fails then restarts | New worker keeps the right partition key and appropriate checkpoint/context |
| Key or range accidentally changes on restart | Detected and inconsistent plan blocked |
| Two partitions receive a shared business ID | Reconciliation detects overlap despite distinct keys |
| Reader uses `@StepScope` | Each worker gets its exact context range without unintended cursor sharing |
| Local handler has only 2 threads for 8 partitions | Handler schedules finitely; all workers complete |
| Broker redelivers a partition request | System prevents concurrent overlap/duplicate writes and reports accurate status |
| Source changes between initial run and restart | Snapshot/cutoff/manifest per JobInstance preserves consistent input |

### A Practical Scenario

A job imports orders across four ranges. Initial run:

~~~text
ordersWorkerStep:range-0000  COMPLETED
ordersWorkerStep:range-0001  COMPLETED
ordersWorkerStep:range-0002  FAILED
ordersWorkerStep:range-0003  STOPPED
~~~

Operations then restarts the job. Answer the following:

1. Which component decides that `range-0002` and `range-0003` need to be re-executed?
2. Which component actually allocates threads or dispatches requests to workers?
3. What happens if on restart `range-0002` is renamed to a fresh UUID?
4. Can you conclude the job produces zero duplicates solely because the splitter skips `COMPLETED` partitions?

**Answer guidance:** `StepExecutionSplitter` works with metadata and restart policies to select worker executions; `PartitionHandler` handles actual execution/dispatch. A fresh key breaks the identity link to the old partition, risking missed or redundant processing. Even with accurate metadata, the writer still needs idempotency for replays, overlaps, or side effects outside the transaction.

## 10. Implementation Selection Checklist

Before increasing partition counts or moving from local to remote, check:

- **Partitioning plan:** Stable partition names, zero overlaps/gaps, and source data locked by snapshot or watermark when needed.
- **Metadata and restart:** `JobRepository` is reliable, contexts persist properly, and completed partitions are recognized per policy.
- **Handler:** Local `TaskExecutorPartitionHandler` or remote `MessageChannelPartitionHandler` matches CPU/I/O, worker count, network, and operational readiness.
- **Worker:** Readers/processors/writers withstand concurrency; `@StepScope` is applied wherever per-worker state is needed.
- **Target data:** Deduplication/idempotency, transactions, and business keys guard against retries or replays.
- **Performance:** Benchmarks exist on the same dataset for 1, 2, 4, and 8 workers alongside CPU, DB pool, I/O, rollback, and duration metrics.
- **Reconciliation:** Dashboards show per-partition progress, while completeness/correctness conclusions rely on source and target business IDs.

## References

- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): partitioning, manager/worker, and scaling mechanisms.
- [Spring Batch API — StepExecutionSplitter](https://docs.spring.io/spring-batch/docs/current/api/org/springframework/batch/core/partition/StepExecutionSplitter.html): `split()` and `getStepName()` contract.
- [Spring Batch API — SimpleStepExecutionSplitter](https://docs.spring.io/spring-batch/docs/current/api/org/springframework/batch/core/partition/support/SimpleStepExecutionSplitter.html): implementation backed by partitioner and repository.
- [Spring Batch API — PartitionHandler](https://docs.spring.io/spring-batch/docs/current/api/org/springframework/batch/core/partition/PartitionHandler.html): coordination contract for worker executions.
- [Spring Batch Reference — Step Scope and Late Binding](https://docs.spring.io/spring-batch/reference/step/late-binding.html): accessing `stepExecutionContext` inside workers.
- [Spring Batch Integration — Remote Partitioning](https://docs.spring.io/spring-batch/reference/spring-batch-integration/remote-partitioning.html): distributing workers via messaging.

> **Takeaway:** `Partitioner` defines **which work slices exist**, `StepExecutionSplitter` determines **which executions need to run in the current pass based on metadata and restart policy**, and `PartitionHandler` organizes **execution and result collection**. To scale safely, keep partition identities and inputs stable, verify concurrency safety, and reconcile data after retry/restart.
