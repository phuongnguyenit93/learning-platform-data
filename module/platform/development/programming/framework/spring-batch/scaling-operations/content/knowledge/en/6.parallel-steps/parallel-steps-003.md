# TaskExecutor for Split Flows in Spring Batch

> **Chapter:** Parallel Steps  
> **Scope:** Scaling Spring Batch for large data processing using independent steps/flows running in parallel within **a single process**, while controlling resources, thread safety, failures, and restartability.

## 1. Problem: When a Job Has Independent Processing Branches

Suppose a system runs an end-of-day data aggregation job consisting of three tasks:

1. Load customers, then validate customer data.
2. Load payment transactions, independent of customer loading in this example.
3. Publish a report only after **both branches** complete successfully.

If all steps are placed sequentially, the payment branch's wait time is added onto the customer branch's duration even though they are independent. **Parallel steps** solve this by grouping steps into separate `Flow`s, using `split` to run the flows concurrently, and then synchronizing before moving to the reporting step.

```mermaid
flowchart LR
    START([Job Starts]) --> SPLIT{split}
    SPLIT --> A1[loadCustomersStep]
    A1 --> A2[validateCustomersStep]
    SPLIT --> B1[loadPaymentsStep]
    A2 --> JOIN{Wait for flows}
    B1 --> JOIN
    JOIN --> REPORT[publishReportStep]
    REPORT --> END([Job Ends])
```

Key points:

- Within **customerFlow**, `loadCustomersStep` finishes before `validateCustomersStep`: ordering within the same flow is preserved.
- `customerFlow` and `paymentFlow` can run **concurrently** on different threads.
- `publishReportStep` is the convergence point: on the success path it runs only after the split has waited for the flows to finish and aggregated their statuses.
- This is **branch-level parallelism within a job**, not a single step processing chunks across multiple threads by itself.

If the customer branch takes 9 minutes, the payment branch takes 5 minutes, and reporting takes 2 minutes, ideal total duration can drop from **16 minutes** (9 + 5 + 2) to about **11 minutes** (max(9, 5) + 2). Actual duration must add overhead and account for I/O, CPU, and database contention.

## 2. What Does TaskExecutor Do in a Split Flow?

`TaskExecutor` is Spring's abstraction for executing a task. When declaring:

```java
new FlowBuilder<SimpleFlow>("splitFlow")
        .split(splitFlowExecutor)
        .add(customerFlow, paymentFlow)
        .build();
```

Spring Batch uses `splitFlowExecutor` to orchestrate **the flows**. Each flow continues managing its own steps according to its state-transition graph. All flows are awaited before the split decides the outcome and transitions onward.

| Component | Role | Unit Executed Concurrently |
| --- | --- | --- |
| `Flow` | Defines step ordering and state transitions within a branch | Different flows |
| `FlowBuilder.split(taskExecutor)` | Creates the branching and convergence point | One task per flow in the split |
| `TaskExecutor` | Determines how flows execute: synchronously or asynchronously | Threads executing flows |
| `JobRepository` | Persists `JobExecution`, `StepExecution`, and state for restarts | Metadata for each step/job |
| `Step` | Executes business logic, transactions, reader/processor/writer, or tasklet | Still runs normally inside its flow |

**Distinguish between the two executor placements:**

- `flowBuilder.split(taskExecutor)`: runs **multiple flows** in parallel; a single step inside each flow does not become multi-threaded because of this.
- `stepBuilder.taskExecutor(...)` or the corresponding concurrent chunk mechanism for your Spring Batch version: parallelizes work **inside a single step**; has a different thread safety contract and transaction handling. Do not confuse these two configurations.

By default, a synchronous executor such as `SyncTaskExecutor` runs on the calling thread and delivers no parallelism benefit. `SimpleAsyncTaskExecutor` is convenient for experimentation but can spawn unbounded new threads; long-running production workloads are generally better served by a bounded `ThreadPoolTaskExecutor`.

## 3. Complete Java Configuration Example

The example below uses the `JobBuilder`, `StepBuilder`, and `FlowBuilder` APIs of Spring Batch 5.x/6.x. The tasklets only print thread names to illustrate orchestration; in real implementations, replace the tasklet bodies with actual business logic with transaction handling and idempotency.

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

@Configuration(proxyBeanMethods = false)
public class SplitFlowJobConfig {

    // Two independent flows can occupy up to two workers from this pool.
    @Bean
    public ThreadPoolTaskExecutor splitFlowExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(2);
        executor.setMaxPoolSize(2);
        executor.setQueueCapacity(0);
        executor.setThreadNamePrefix("batch-split-");
        // Spring initializes and manages the executor bean lifecycle.
        return executor;
    }

    @Bean
    public Step loadCustomersStep(
            JobRepository repository, PlatformTransactionManager tx) {
        return demoStep("loadCustomersStep", repository, tx);
    }

    @Bean
    public Step validateCustomersStep(
            JobRepository repository, PlatformTransactionManager tx) {
        return demoStep("validateCustomersStep", repository, tx);
    }

    @Bean
    public Step loadPaymentsStep(
            JobRepository repository, PlatformTransactionManager tx) {
        return demoStep("loadPaymentsStep", repository, tx);
    }

    @Bean
    public Step publishReportStep(
            JobRepository repository, PlatformTransactionManager tx) {
        return demoStep("publishReportStep", repository, tx);
    }

    private Step demoStep(
            String name, JobRepository repository,
            PlatformTransactionManager tx) {
        return new StepBuilder(name, repository)
                .tasklet((contribution, chunkContext) -> {
                    System.out.printf("step=%s thread=%s%n",
                            name, Thread.currentThread().getName());
                    return RepeatStatus.FINISHED;
                }, tx)
                .build();
    }

    @Bean
    public Flow customerFlow(
            @Qualifier("loadCustomersStep") Step loadCustomers,
            @Qualifier("validateCustomersStep") Step validateCustomers) {
        return new FlowBuilder<SimpleFlow>("customerFlow")
                .start(loadCustomers)
                .next(validateCustomers)
                .build();
    }

    @Bean
    public Flow paymentFlow(
            @Qualifier("loadPaymentsStep") Step loadPayments) {
        return new FlowBuilder<SimpleFlow>("paymentFlow")
                .start(loadPayments)
                .build();
    }

    @Bean
    public Flow splitFlow(
            @Qualifier("customerFlow") Flow customers,
            @Qualifier("paymentFlow") Flow payments,
            @Qualifier("splitFlowExecutor")
                    ThreadPoolTaskExecutor executor) {
        return new FlowBuilder<SimpleFlow>("splitFlow")
                .split(executor)
                .add(customers, payments)
                .build();
    }

    @Bean
    public Job nightlyJob(
            JobRepository repository,
            @Qualifier("splitFlow") Flow parallelFlows,
            @Qualifier("publishReportStep") Step publishReport) {
        return new JobBuilder("nightlyJob", repository)
                .start(parallelFlows)
                .next(publishReport)
                .end()
                .build();
    }
}
```

**Reading the configuration in order:**

1. The four `Step` beans define business units with **unique step names**. Using `@Qualifier` avoids ambiguity when the application has multiple `Step` or `Flow` beans.
2. `customerFlow` chains two steps **sequentially**; `paymentFlow` contains one independent step.
3. `splitFlow` creates two branches and delegates execution to a pool of at most two threads. With two flows, `queueCapacity(0)` and two available workers are enough for a single split execution.
4. `nightlyJob` runs `splitFlow`; only when the split succeeds does `publishReportStep` run under the default configuration.
5. `JobRepository` and `PlatformTransactionManager` must be configured by the application. The example assumes Spring Batch infrastructure is already available.

Log output might appear like this (ordering between the two branches is **non-deterministic**):

```text
step=loadPaymentsStep thread=batch-split-2
step=loadCustomersStep thread=batch-split-1
step=validateCustomersStep thread=batch-split-1
step=publishReportStep thread=main
```

The actual thread name for `publishReportStep` depends on the thread launching the job, so `main` is just an example. Because the demo tasklets finish very quickly, log timestamps easily interleave; to **prove parallelism**, observe overlapping execution intervals rather than just two different thread names.

### Why Choose a Bounded Pool?

`SimpleAsyncTaskExecutor` is useful for understanding the mechanism because it requires no pool management, yet concurrent tasks can spawn more threads than expected. With `ThreadPoolTaskExecutor`, worker count can be controlled. Keep in mind:

- `corePoolSize`, `maxPoolSize`, and `queueCapacity` work together to determine when threads are created, queued, or rejected. A large queue can force flows to **wait sequentially** even when `maxPoolSize` is high.
- `queueCapacity(0)` prioritizes thread allocation (no queuing). If all workers are busy, new tasks may be **rejected**, failing the job if no appropriate coordination/recovery policy is in place.
- Two threads are only enough if the actual system does not have multiple jobs **sharing** the pool concurrently. For example, three concurrent job runs with two flows each can demand six tasks at once. In that case, limit concurrent jobs, resize the pool, or configure queuing deliberately.
- Do not size threads solely based on CPU core count. For I/O-bound workloads, measure the connection pool, API limits, and bandwidth; for CPU-bound workloads, measure CPU utilization.

## 4. State, Failure, and Restart at the Convergence Point

A split has **fork/join** semantics: it spawns branches, waits for all branches to finish, and aggregates `FlowExecutionStatus` to decide the next transition. Spring Batch does not provide a single transaction spanning the entire split.

| Scenario | What Happens |
| --- | --- |
| Both `customerFlow` and `paymentFlow` succeed | Split completes, `publishReportStep` can run |
| `loadCustomersStep` fails | `validateCustomersStep` does not run on the success path; `paymentFlow` may still continue its work |
| One flow fails, the other completes | Split waits for flows to finish; in the default flow, failure fails the job and the reporting step does not run |
| Application re-runs the failed **JobInstance** with the same identifying `JobParameters` | Spring Batch uses persisted metadata to decide which steps need to re-run; already `COMPLETED` steps are usually skipped by default |
| Data was written before one flow failed | Transactions already committed in the other branch do not automatically roll back; business logic must tolerate reruns |

**Do not confuse retry with restart:**

- **Retry** re-attempts a transient error *within a step* (e.g., a chunk configured with `faultTolerant().retry(...)`); the split's `TaskExecutor` does not automatically retry failed flows.
- **Restart** re-runs a failed or stopped `JobInstance`, relying on `JobRepository` and each step's status. Already completed steps are skipped unless `allowStartIfComplete(true)` is enabled or start behavior is overridden.
- **JobParameters** have identifying parameters. Use the same identifying parameters as the failed `JobInstance` to restart; creating new identifying parameters makes Spring Batch treat it as a different `JobInstance`, typically processing from scratch.

For example, `loadPaymentsStep` committed successfully while `validateCustomersStep` failed. On restart, the customer branch can re-run the unfinished step, while the `COMPLETED` `loadPaymentsStep` is skipped. Therefore each step's output should have stable business keys, conditional `upsert`/overwrite, or proper checkpoints to avoid duplicating transactions.

If custom error routing is needed (accepting one branch failure, generating a partial report, sending alerts), intentionally design transitions from `ExitStatus` and carefully test report publication conditions; that is a business requirement change, not default split behavior.

## 5. Thread Safety and Data Isolation

Parallel steps are generally easier to keep safe than multi-threaded steps if each flow manages its own reader, processor, writer, and data partition. However, **separate flows can still collide** when sharing singleton services, static variables, connection pools, database tables, or output files.

| Shared Source | Risk | Mitigation |
| --- | --- | --- |
| Singleton service holding mutable counters, lists, or caches | Race conditions and lost updates | Avoid per-run mutable state in singletons; use immutable data or proper synchronization |
| Two flows writing to the same table/rows | Lock contention, deadlocks, duplicate writes | Partition by business keys; short transactions; unique constraints; idempotency |
| `ItemReader`/`ItemWriter` with shared state cursors | Mixed read/write positions across steps | Give each step its own instance or state; do not share non-thread-safe stateful components |
| Job `ExecutionContext` shared across flows | Key overwrites, update races | Prefer `StepExecutionContext`; exchange large results via staging tables/files keyed by job |
| Connection pool or API client | Connection exhaustion, throttling, timeouts | Bound concurrency to resource capacity, monitor pools, and apply bounded retry/backoff |

Do not use `ExecutionContext` as an arbitrary shared memory space where two flows continuously read/write the same key. `StepExecutionContext` belongs to each step; passing results between branches requires a clear protocol. For example, each branch writes final results to a staging table keyed by `businessDate` and `jobExecutionId`, and `publishReportStep` reads those results **after the join point**.

If a step uses scoped beans (`@StepScope`, `@JobScope`), verify how the scope is activated in the executing thread and avoid relying on mutable state in shared beans. Do not assume `@StepScope` alone guarantees thread safety for every service the step invokes.

## 6. Measuring Performance and Identifying Bottlenecks

Do not conclude a split succeeded just because a job has multiple threads. Measure each branch individually and the whole job on the same dataset:

1. Record `startTime`, `endTime`, `BatchStatus` of `StepExecution`s and overall `JobExecution` duration before and after applying split.
2. Inspect the timeline: do the two flows actually overlap in time? Does the convergence point wait as expected?
3. Measure CPU utilization, active/waiting DB connections, I/O, lock waits, network latency, and thread/pool queue counts.
4. Compare throughput (records/second), errors, retries, rollbacks, and restart time—not just a single lucky run.
5. Test multiple pool sizes under realistic load; choose a configuration that gives good throughput while leaving headroom for other jobs.

For two independent flows:

```text
T_sequential ≈ T_customerFlow + T_paymentFlow + T_report
T_parallel   ≈ max(T_customerFlow, T_paymentFlow) + T_report + T_overhead
Speedup      = T_sequential / T_parallel
```

This is an **estimate**, not a guarantee. Two flows can contend on connections, CPU, or the same disk, slowing both down. If one flow takes 90% of total time, adding threads to the shorter flow barely reduces the critical path.

### Common Configuration Pitfalls

| Symptom | Likely Cause | How to Check |
| --- | --- | --- |
| Two flows still run back-to-back | Synchronous executor, pool/queue prevents concurrent execution | Log thread names and execution windows; inspect the actual injected executor |
| More threads yet slower job | CPU/DB/API contention, too many concurrent jobs | Compare CPU, DB waits, connection usage, and sequential baseline |
| Job fails with task rejection | Pool full, `queueCapacity(0)`, multiple jobs sharing executor | Check concurrent execution count and job-throttling policy |
| Report reads incomplete data | Both branches write shared output without protocol, or broken flow/transition | Check join point, step statuses, staging keys, and transaction commits |
| Restart produces duplicate data | Non-idempotent side effects or `JobParameters` creating a new `JobInstance` | Inspect output identifiers, unique keys, step metadata, and launch parameters |

## 7. Choosing Split Flow vs. Other Scaling Models

| Model | When to Use | Operational Notes |
| --- | --- | --- |
| **Parallel steps + split** | Job has **independent business branches**, each consisting of one or more steps | Easy to express ordering and join points, but scales only within one process |
| Multi-threaded step | One step has many items/chunks that can be processed concurrently | Check thread safety contracts of reader/processor/writer and transactions per API version |
| Partitioning | One dataset can be divided into independent partitions requiring deliberate work distribution | Needs non-overlapping key splitting and per-partition metadata management |
| Remote chunking | Distributes chunk processing to workers in other processes | Needs messaging middleware, delivery semantics, and duplicate handling |
| Remote partitioning | Distributes partitions/step executions across multiple workers | More complex around workers, communication, and status observability |

If the problem is "two independent import pipelines", split flow is natural. If the problem is "one 200-million-line file that needs to be split into 20 identical processing segments", partitioning is usually more suitable. If you need to scale across multiple machines, a `TaskExecutor` for `split` **does not automatically turn the job into distributed processing**.

## 8. Hands-On Exercises and Acceptance Criteria

**Exercise 1 — Observe the split.** Run `nightlyJob` with two flows; add start/end logging in each tasklet and controlled simulated delays. Confirm `validateCustomersStep` always runs after `loadCustomersStep`, while `loadPaymentsStep` can overlap; `publishReportStep` only starts once both flows have completed successfully.

**Exercise 2 — Resource bounds.** Run multiple concurrent `JobExecution`s sharing `splitFlowExecutor`. Observe pool saturation and tune concurrent job limits or queue settings; do not raise pool size beyond database capacity. Compare total duration, wait time, and connections used.

**Exercise 3 — Failure and restart.** Inject a conditional failure in `validateCustomersStep`, observe that the payment flow step can still complete and the report is blocked. Restart the exact `JobInstance`; verify `COMPLETED` steps are not reprocessed by default. Retry with outputs having unique keys to prove no duplicate records are generated.

**Self-check:**

- I can distinguish the executor in `split` from an executor inside a single `Step`.
- I can explain why one flow failing does not automatically roll back transactions in the other flow.
- I can choose thread limits based on both flow count **and** concurrent job count.
- I have evidence of overlapping execution windows, throughput, step statuses, and post-restart correctness.
- I know when to move to partitioning or a distributed worker model.

## 9. Official References

- [Spring Batch Reference — Scaling and Parallel Processing, Parallel Steps](https://docs.spring.io/spring-batch/reference/scalability.html)
- [Spring Batch Reference — Controlling Step Flow, Split Flows](https://docs.spring.io/spring-batch/reference/step/controlling-flow.html)
- [Spring Batch Reference — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/restart.html)
- [Spring Framework — ThreadPoolTaskExecutor](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/scheduling/concurrent/ThreadPoolTaskExecutor.html)

**Takeaway:** `TaskExecutor` determines **how flows run**; `FlowBuilder` determines **branches and ordering**; `JobRepository` helps control **state and restarts**. Scaling effectiveness depends on the actual independence of the workload and the shared resources consumed by the flows.
