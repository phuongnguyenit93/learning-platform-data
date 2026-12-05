# Waiting for All Flows to Complete in Spring Batch Parallel Steps

## Learning Objectives

After this lesson, you will be able to:

- Explain the **synchronization point (join/barrier)** of `split`: Spring Batch waits for parallel flows to **finish** before moving to the next step.
- Build a job with two independent flows running in parallel and an aggregation step executed only **after both flows**.
- Distinguish "finished" from "succeeded", especially when one branch is `FAILED` or `STOPPED`.
- Understand transaction scopes, `StepExecution`, restarts, thread safety, and the impact of `TaskExecutor` in the parallel steps model.
- Design measurements and tests around the join point for large-data workloads, without confusing joining flows with synchronizing multiple `JobExecution`s.

## 1. Problem: Two Independent Streams, One Step Depending on Both Results

A sales report preparation job needs to:

1. Flow A: load order data and build a lookup index.
2. Flow B: update the exchange rate table.
3. Step C: generate the report from **both the prepared order data and the updated exchange rates**.

Flow A and Flow B do not depend on each other, so they can run concurrently. However, Step C **must not run** merely because the faster flow finished; it must wait for all flows prior to the join point.

```mermaid
flowchart LR
    S["Job starts"] --> X["split: TaskExecutor"]
    X --> A1["Flow A: loadOrdersStep"]
    A1 --> A2["Flow A: buildIndexStep"]
    X --> B1["Flow B: refreshRatesStep"]
    A2 --> J{{"JOIN: wait for all flows to finish"}}
    B1 --> J
    J --> OK{"Does split status allow continuing?"}
    OK -->|"Success"| C["publishReportStep"]
    OK -->|"Failed / Stopped"| F["Do not run next step on default success path"]
```

Here `split` is a Spring Batch **flow orchestration construct**; it is not an SQL operation, does not create a shared transaction, and is not like `partitioning` (splitting a single worker step across multiple data ranges).

In the `SPRING_BATCH_SCALING_OPERATIONS` module, parallel steps are a sensible choice when large tasks are **independent in data and side effects**, yet a downstream consolidation point needs results from all of them. If two tasks are actually two halves of the same dataset, partitioning may be a better fit.

## 2. `split` Performs the Join Automatically

With Spring Batch 5.x, `FlowBuilder` lets you declare a split containing multiple `Flow`s and a `TaskExecutor` to run them in parallel. **Only when all flows in the split finish executing does the split return a status to the parent flow/job**, from which the next transition is evaluated.

There is no need to write your own `while` loop polling `StepExecution`, call `Thread.join()`, or create a `CountDownLatch` just to wait for the branches of `split`. Joining is built into how `split` orchestrates its member flows.

Suppose the tasks have the following durations:

| Task | Assumed Duration | Dependency Relationship |
| --- | ---: | --- |
| `loadOrdersStep` | 10 minutes | First step of Flow A |
| `buildIndexStep` | 4 minutes | Waits for `loadOrdersStep` in Flow A |
| `refreshRatesStep` | 6 minutes | Flow B, independent of Flow A |
| `publishReportStep` | 3 minutes | Runs only after a successful join |

If run sequentially, total time is about **23 minutes**. If enough resources exist and both flows actually run in parallel, the split phase takes nearly `max(10 + 4, 6) = 14` minutes; then reporting takes 3 minutes, totaling around **17 minutes** plus overhead. This is only an illustrative calculation, not a real-world speed guarantee.

```text
Time (minutes):    0             6              10             14    17
Flow A:            [ loadOrdersStep (10 min)   ][ buildIndexStep (4) ]
Flow B:            [ refreshRatesStep (6 min)  ]
JOIN:                                                           |
publishReportStep:                                               [---]
```

**"Waiting for all flows to finish" does not mean "waiting for all flows to succeed".** If one flow fails, the join still has to be separated from the decision of whether to run the next step. In the default configuration below, a failed branch prevents the split from reaching a success status to transition normally to `publishReportStep`.

### Three Synchronization Levels Often Confused

| Mechanism | What Does It Wait For? | What Does It NOT Wait For / Protect? |
| --- | --- | --- |
| `.next(step)` within **one flow** | Previous step in the same flow finishes per transition | Does not force other flows to run sequentially |
| `.split(executor).add(flowA, flowB)` | The **member flows of the split** finish | Does not synchronize different `JobExecution`s |
| `@Scheduled` or external scheduler | Triggers execution according to configured schedule | Does not automatically block two `JobExecution`s of different instances from running together |

The join point exists only **inside the split construct of a single job execution**, not as a system-wide global lock.

## 3. Job Configuration Example: Two Parallel Flows, Post-Join Step

The snippet below uses Java 17, Spring Framework, and the builder style of **Spring Batch 5.x**. We define four small tasklet steps to illustrate structure; replace them with real chunk-oriented steps when processing millions of records.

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
class ParallelFlowJobConfiguration {

    // Each Step has a unique name in JobRepository.
    // The tasklet here only logs to keep focus on flow and join.
    private Step demoStep(String name, JobRepository repository,
                          PlatformTransactionManager transactionManager) {
        return new StepBuilder(name, repository)
                .tasklet((contribution, chunkContext) -> {
                    System.out.printf("step=%s, thread=%s%n",
                            name, Thread.currentThread().getName());
                    return RepeatStatus.FINISHED;
                }, transactionManager)
                .build();
    }

    @Bean
    Step loadOrdersStep(JobRepository repository,
                        PlatformTransactionManager transactionManager) {
        return demoStep("loadOrdersStep", repository, transactionManager);
    }

    @Bean
    Step buildIndexStep(JobRepository repository,
                        PlatformTransactionManager transactionManager) {
        return demoStep("buildIndexStep", repository, transactionManager);
    }

    @Bean
    Step refreshRatesStep(JobRepository repository,
                          PlatformTransactionManager transactionManager) {
        return demoStep("refreshRatesStep", repository, transactionManager);
    }

    @Bean
    Step publishReportStep(JobRepository repository,
                           PlatformTransactionManager transactionManager) {
        return demoStep("publishReportStep", repository, transactionManager);
    }

    @Bean("ordersFlow")
    Flow ordersFlow(@Qualifier("loadOrdersStep") Step loadOrders,
                    @Qualifier("buildIndexStep") Step buildIndex) {
        return new FlowBuilder<SimpleFlow>("ordersFlow")
                .start(loadOrders)
                .next(buildIndex) // Sequential INSIDE Flow A.
                .build();
    }

    @Bean("ratesFlow")
    Flow ratesFlow(@Qualifier("refreshRatesStep") Step refreshRates) {
        return new FlowBuilder<SimpleFlow>("ratesFlow")
                .start(refreshRates)
                .build();
    }

    @Bean("parallelFlowExecutor")
    ThreadPoolTaskExecutor parallelFlowExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(2);
        executor.setMaxPoolSize(2);
        executor.setQueueCapacity(4);
        executor.setThreadNamePrefix("batch-flow-");
        executor.initialize();
        return executor;
    }

    @Bean("splitPreparationFlow")
    Flow splitPreparationFlow(
            @Qualifier("ordersFlow") Flow ordersFlow,
            @Qualifier("ratesFlow") Flow ratesFlow,
            @Qualifier("parallelFlowExecutor") TaskExecutor executor) {

        return new FlowBuilder<SimpleFlow>("splitPreparationFlow")
                .split(executor)
                .add(ordersFlow, ratesFlow)
                .build();
    }

    @Bean
    Job reportingJob(
            JobRepository repository,
            @Qualifier("splitPreparationFlow") Flow split,
            @Qualifier("publishReportStep") Step publishReport) {

        return new JobBuilder("reportingJob", repository)
                .start(split)
                .next(publishReport) // Only evaluated after the split has joined.
                .end()
                .build();
    }
}
```

### Reading the Configuration in Orchestration Order

1. `ordersFlow` has `loadOrdersStep → buildIndexStep`: under this configuration, the second step does not run until the first transitions successfully.
2. `ratesFlow` contains only `refreshRatesStep` and can run concurrently with `ordersFlow`.
3. `splitPreparationFlow` declares `.split(executor).add(ordersFlow, ratesFlow)`: Spring Batch orchestrates both flows via the executor.
4. `reportingJob` declares `.start(split).next(publishReport)`: **the transition point from the split to `publishReportStep` is the join**.
5. If all steps before the join finish successfully along default transitions, `publishReportStep` runs. If one branch fails or is stopped, see Section 4 for how it is handled.

The demo `Step`s do not represent heavy business logic; in a real application, replace `demoStep` with `StepBuilder(...).<Input, Output>chunk(...)` beans configured with dedicated readers, processors, writers, and checkpoints. **Do not create a single long-running transaction** to process millions of records just because the example uses a simple tasklet.

### Use a Resource-Bounded Executor

For two parallel flows, an executor with two worker threads is a reasonable starting point. `SimpleAsyncTaskExecutor` can be used for a small demo, but production requires controlling concurrency, queuing, DB connection counts, and cancellation capability. `ThreadPoolTaskExecutor` helps set clearer bounds.

Maximum thread count is **not the same** as the number of flows that can run concurrently and effectively. If a flow also uses an internal executor for partitioning, total tasks and connections can surge sharply. If two flows share an executor with a queue that is too small, or nested tasks wait on each other inside a saturated pool, the system can stall. Prefer allocating executors per workload layer and measuring under real load.

## 4. When One Flow Is `FAILED` or `STOPPED`

Consider the same `splitPreparationFlow` with two branches:

- Flow A: `loadOrdersStep` has completed, `buildIndexStep` throws an exception and becomes `FAILED`.
- Flow B: `refreshRatesStep` is still running and completes normally afterward.

Spring Batch **does not automatically roll back Flow B just because Flow A failed**. Previously committed steps retain their data in independent transactions. Normally, the split waits for inner flows to finish, aggregates statuses, and passes the result to the parent job; without explicit failure-handling transitions, `publishReportStep` will not run on the success path.

```mermaid
sequenceDiagram
    participant S as Split coordinator
    participant A as Orders flow
    participant B as Rates flow
    participant P as Publish step
    S->>A: Start
    S->>B: Start
    A->>A: loadOrders COMPLETED
    A->>A: buildIndex FAILED
    A-->>S: FAILED
    Note over S,B: Split still evaluates the remaining branch result
    B->>B: refreshRates COMPLETED
    B-->>S: COMPLETED
    Note over S: Split status is not successful
    Note over P: Does not run via default next()
```

For severe code/infrastructure failures such as JVM crash, interrupted executor, or a hung task that never returns, **there is no guarantee the join will ever complete**. "Wait for all" is the semantics while Spring Batch can still coordinate the flows; it does not imply an automatic timeout or that the system can forcibly kill an infinite worker.

| Flow Statuses | After Join | Next Step on Default Success Path |
| --- | --- | --- |
| A `COMPLETED`, B `COMPLETED` | Split succeeds | Can run |
| A `FAILED`, B `COMPLETED` | Split fails | Does not run |
| A `COMPLETED`, B `FAILED` | Split fails | Does not run |
| A `STOPPED`, B `COMPLETED` | Split stops or is handled per flow status | Does not continue as a normal success |
| One flow hangs on I/O | Join may wait indefinitely without proper timeout/cancel | Does not run |

The table describes the **default transition** configuration of the example. If you change transitions with `.on(...)`, `.end()`, `.fail()`, or custom statuses, job outcomes may differ. In particular, avoid declaring a catch-all wildcard transition that marks everything `COMPLETED`, masking a failure in one branch.

### You Cannot "Roll Back All Flows" with One Shared Transaction

```text
Orders flow:  chunk 1 COMMIT; chunk 2 COMMIT; chunk 3 FAILED/ROLLBACK
Rates flow:   chunk 1 COMMIT; chunk 2 COMMIT; step COMPLETED
Job:          FAILED
```

Even though `JobExecution` ends as `FAILED`, chunks already committed in both flows are **not retroactively undone**. Transactions belong to the step/chunk and executing thread; there is no transaction spanning the entire split. Therefore:

- You need idempotent writers, unique keys, or `UPSERT` so restarts can re-run safely.
- DB transactions are shared only within the actual thread/transaction manager scope; placing two flows in one job does not create a distributed transaction.
- If Flow B generates a report or artifact depending on Flow A, they are **not independent** and should not be placed in two parallel branches.

## 5. `StepExecution`, Transactions, and Shared Data

Each executing `Step` has its own `StepExecution` and metadata state. Each chunk typically has its own transaction according to the step's `PlatformTransactionManager` configuration. When flows run on different threads, one flow's transaction **does not automatically propagate to the other flow**.

### Which Data Scopes Are Private and Which Are Shared?

| Component | Scope | Design Implication |
| --- | --- | --- |
| `StepExecutionContext` | Per `StepExecution` | Holds offsets, checkpoints, and step-specific parameters; do not use as an automatic "shared variable" |
| `JobParameters` | Shared for one `JobInstance` | Suitable for immutable `businessDate`, snapshot ID |
| `JobExecutionContext` | Per `JobExecution` | Flows can see the job context, but **concurrent writes to the same key** risk races/lost updates |
| Spring singleton bean | Can be used across multiple flows | Do not store per-step mutable state without guaranteed thread safety |
| `@StepScope` bean | Per `StepExecution` | Useful for stateful readers/writers and per-step late binding |
| Transaction/JDBC connection | Bound to the thread and manager-managed transaction | Does not transfer transactions between two flows via `TaskExecutor` |

In the example, both flows can write to **two independent tables**, and only then does `publishReportStep` read the results. If one flow writes `JobExecutionContext['result']` concurrently with another flow using the same key, values can overwrite each other. Use separate keys (such as `orders.ready` and `rates.ready`) or write status to business tables with proper constraints and transactions; avoid depending on flow completion order.

When step data needs to be promoted to the job context, `ExecutionContextPromotionListener` can be configured per step, but concurrency, key collisions, and persistence timing must be evaluated. The fact that `publishReportStep` runs after the join does not automatically turn arbitrary in-memory changes inside flows into durable metadata if the application manipulates the context improperly.

### Do Not Share Stateful Readers

Two flows may run steps using the **same reader class**, yet they should have reader beans/state scoped appropriately to each step's `StepExecution`. Do not keep a singleton `JdbcCursorItemReader` and open/close it from multiple flows expecting the join to protect it: the join only coordinates **when flows finish**, not internal reader resource locks.

If both branches write to the same table, analyze locks, unique constraints, update ordering, and deadlocks. Independence in **execution order** does not mean independence in **resources**.

## 6. Restarting After One Flow Fails

Suppose the first run has these statuses:

| Step | Flow | First Run Result |
| --- | --- | --- |
| `loadOrdersStep` | A | `COMPLETED` |
| `buildIndexStep` | A | `FAILED` |
| `refreshRatesStep` | B | `COMPLETED` |
| `publishReportStep` | Post-join | Not yet run |

When restarting the **same `JobInstance`** with the same identifying `JobParameters`, Spring Batch can skip `COMPLETED` steps under the default restart policy and re-run the unsuccessful step. Once all branches reach statuses allowing a successful transition, `publishReportStep` runs.

Do not interpret restart as "re-running both flows from the beginning" or "undoing all previously executed steps". Steps may be skipped or re-run depending on metadata, `allowStartIfComplete`, checkpoints, and transition configuration. Changing a `Step` or `Flow` name, changing identifying parameters, or pointing to a fresh repository can break recovery expectations.

**Examples of data integrity on restart:**

- `loadOrdersStep` already wrote 100,000 orders successfully; it should not re-import and duplicate records when the job restarts.
- `buildIndexStep` can resume from a checkpoint or rebuild the index idempotently.
- `refreshRatesStep` completing early does not guarantee exchange rates remain valid if external sources changed 24 hours later. You need a snapshot or watermark consistent with the report version.
- `publishReportStep` should read only from an eligible dataset and identify already-published reports to prevent double publishing.

If business data must be recomputed from scratch, design a **new job instance** and a valid reset mechanism rather than arbitrarily deleting `BATCH_*` metadata or forcing the same instance to re-run after completion.

## 7. Scaling Effectively and Handling Bottlenecks

Parallel steps reduce **critical-path duration** when two branches are independent, yet actual speedup can fall short of expectations if both contend on the same DB or storage system.

An estimation example:

```text
Sequential:      A(14 min) + B(6 min) + C(3 min) = 23 minutes
Parallel:        max(A=14 min, B=6 min) + C(3 min) = 17 minutes
Ideal speedup:   23 / 17 ≈ 1.35x, before overhead and contention.
```

Flow B finishes at minute 6 while Flow A takes 14 minutes, so Flow B **does not determine** when publishing can start. Optimizing Flow B from 6 down to 2 minutes barely changes total runtime; you must optimize Flow A (the critical path) or the publishing step.

| Observed Symptom | Common Cause | What to Measure / Address |
| --- | --- | --- |
| Flow A is many times slower than Flow B | Skewed workload or poor query in A | Per-step duration, SQL plan, item counts, I/O |
| Running both flows together is slower than sequential | Saturated DB connection pool, locks, or disk throughput | Connection wait, DB lock wait, disk IOPS, chunk p95 |
| `publishReportStep` starts late even after steps logged completion | One flow still has cleanup/transitions running, or hidden steps remain in the flow | `StepExecution`/flow statuses and timestamps from `JobRepository` |
| One flow waits a long time for a thread | Undersized thread pool, long queue, nested executor | Active threads, queue depth, rejected tasks |
| Frequent `FAILED` runs on one branch | Resource errors, races, unstable data | Error/rollback count per step; check restart/idempotency |
| No report data available after join | Transaction/side effect not durable, external system eventual consistency | Verify commits, acks, source consistency, and readiness checks |

**Having two flows does not automatically mean allocating only two connections.** Each flow may run multiple chunks, hit multiple datasources, or use writers holding separate connections. Size the connection pool based on driver behavior, transaction managers, and actual concurrent steps. If a flow also uses partitioning with multiple workers, resource consumption multiplies across both parallelism layers.

When two steps share a data dependency or require business ordering, keep them in the **same flow** via `.next(...)`. Place in `split` only flows that can progress independently.

## 8. Error-Prone Ways of "Waiting for All"

### Mistake 1: Manually polling status instead of using split

```java
// Anti-pattern illustration; do not use as the primary join mechanism.
while (jobExplorer.findRunningJobExecutions("ordersJob").size() > 0) {
    // polling / sleep...
}
```

`JobExplorer` reads metadata; it does not represent a barrier between **flows of the same split**. If you mistakenly check the `JobExecution` of the currently running job itself, the loop will even wait forever because that job has not finished yet. Express dependencies using `FlowBuilder` instead of polling.

### Mistake 2: Launching async subtasks manually inside a step

```java
// Wrong if the next step requires the results to be ready.
executor.execute(() -> doWorkAsync());
return RepeatStatus.FINISHED;
```

Once the tasklet returns `FINISHED`, Spring Batch can mark the step complete **while the child task is still running**. `split` waits only for framework-managed flows/steps; it does not detect fire-and-forget `Runnable`s submitted by application code. If async work must happen inside a step, the application must await completion, propagate failures, and manage transactions/restarts itself—or replace it with proper split/partitioning.

### Mistake 3: Using a shared flag variable

```java
// Cannot represent completion of multiple StepExecutions.
static boolean done = false;
```

Even if replaced with `AtomicBoolean`, a flag still lacks per-flow status, rollback, restart support, and persistent metadata. Across multiple instances, this variable is not shared at all. Use Batch-managed `StepExecution`/`JobRepository` state and explicit flow declarations.

### Mistake 4: Assuming `split` synchronizes multiple JobExecutions

If the scheduler launches `reportingJob` with `businessDate=2026-11-25` and concurrently with `businessDate=2026-11-26`, each `JobExecution` has its **own split and join**. No barrier automatically forces the 26th's job to wait for the 25th's job.

When you need to prevent two jobs from writing to an exclusive resource concurrently, use proper identifying parameters, scheduler/distributed locks, or job-level orchestration policies outside `split`'s join.

### Mistake 5: Writing the same JobExecutionContext key from both flows

```text
Flow A writes jobContext["ready"] = "orders"
Flow B writes jobContext["ready"] = "rates"
Step C reads jobContext["ready"]
```

The final value depends on write timing, not a properly aggregated state. Separate the keys or persist results to a durable store, then have the post-join step verify full readiness criteria before publishing.

## 9. Testing to Prove the Join Works

Verification covers **ordering**, **failure states**, and **data correctness**. Seeing two logs interleave is not enough to prove the downstream step truly waited for both flows.

1. Create Flow A with a mock step sleeping 2 seconds, Flow B with a mock step sleeping 5 seconds, and `publishReportStep` recording a timestamp. Verify the publish timestamp is **later than both completion timestamps**.
2. Flip the durations: Flow A 5 seconds, Flow B 2 seconds. Results must preserve the same invariant regardless of which flow finishes first.
3. Make Flow A throw an exception after some operations while Flow B completes. Confirm `publishReportStep` does not run via the default transition and committed transactions in Flow B are not unintentionally rolled back.
4. Test `STOPPED`/stop mechanisms supported by your version. Inspect the join and job status rather than assuming workers stop instantaneously.
5. Restart the same `JobInstance` after Flow A fails. Verify completed steps are skipped or re-run per configuration, and `publishReportStep` executes only when all prerequisites are satisfied.
6. Run with a single-thread pool, then increase to two threads. Verify correctness remains identical while comparing total runtime; one thread forces both flows to queue and loses parallel gains.
7. Test writers with side effects: connection open/close, transactions, rollbacks, DB constraints, idempotency, and report output after retries—not only job status.
8. Measure throughput, chunk p95, DB connection waits, and lock contention when scaling up `TaskExecutor` or when flows contain multiple partitions.

For production observability, log `JobExecution`, `StepExecution`, thread, start/end timestamps, `BatchStatus`, `ExitStatus`, and read/write/commit/rollback counts. Set a correlation key by business date to trace data across flows within the same job. If using `ThreadLocal`-based tracing/MDC, ensure context propagation works with the executor because worker threads do not automatically inherit all logging context.

## 10. Parallel Steps, Partitioning, and Multi-Threaded Step: Choosing Right

| Option | Parallel Execution Unit | Wait / Completion Point | When Appropriate |
| --- | --- | --- | --- |
| **Parallel steps via split** | Independent **flows**, each able to contain multiple sequential steps | `split` waits for member flows before transitioning | Preparing two independent datasets before an aggregation step |
| **Partitioning** | Multiple `StepExecution`s of the same worker step, each handling a data slice | Manager step/`PartitionHandler` waits and aggregates worker results | Splitting a large dataset by range, file, or tenant |
| **Multi-threaded step** | Tasks/chunks/processors within a single step depending on Spring Batch version | The step/internal coordinator itself tracks completion | Processing many items concurrently rather than separate pipelines |
| **Remote partitioning** | Worker steps running across multiple processes/JVMs | Manager coordinates and aggregates partitions over remote infrastructure | Data exceeds a single host's capacity |
| **Parallel JobExecution** | Multiple logical runs of one or more jobs | No shared join by default | Independent data windows and system can handle concurrency |

For large workloads, split and partitioning can be combined, but total resources must be calculated. For instance, two flows each having four partitions means up to eight worker steps contending on the DB; size thread pools and connection pools based on the real concurrency graph.

## References

- [Spring Batch Reference – Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): parallel processing, parallel steps, partitioning.
- [Spring Batch 5.2 Reference – Parallel Steps](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): configuring split flows with `TaskExecutor`.
- [Spring Batch – Configuring a Job](https://docs.spring.io/spring-batch/reference/job/configuring.html): transitions between steps, flows, and end states.
- [Spring Batch – Job and Step Metadata](https://docs.spring.io/spring-batch/reference/schema-appendix.html): `JobExecution`, `StepExecution`, checkpoints, and restarts.

## Key Takeaway

**`split` in Spring Batch both enables independent flows to run in parallel and creates a join barrier before a dependent downstream step.** The join waits for all flows to finish, and the aggregated status determines the transition path; it does not turn failure into success, does not roll back committed chunks, and does not synchronize separate `JobExecution`s. To scale properly, model dependencies clearly, keep per-flow data and transactions safe, handle restart/idempotency, and measure real resource bottlenecks.
