# Parallel flows in a Spring Batch Job

When a batch job needs to execute multiple independent business branches, running steps sequentially can increase total processing time even when CPU, I/O, and database resources still have headroom. **Parallel flows** allow different *flows* to run concurrently **within the same Job**. Each flow contains one or more steps with its own ordering and transition conditions; Spring Batch uses `split(TaskExecutor)` to coordinate these flows concurrently and wait for them to finish.

This lesson belongs to the **Concurrency Models** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. The goal is not only to learn the `split` syntax, but also to understand when the model fits large data workloads, how to measure bottlenecks, ensure thread safety, handle retries/restarts, monitor status, and choose between parallel flows, multi-threaded steps, partitioning, or distributed processing.

> **Example version:** Java 17+, Spring Batch 5.x, and Spring Boot 3.x. The `JobRepository`, `PlatformTransactionManager`, and `DataSource` beans are assumed to be properly configured. For other library versions, check the builder APIs and auto-configuration before applying.

## 1. What is a parallel flow?

A **flow** in Spring Batch is a control branch consisting of steps and transition rules. For example, flow A imports orders and validates totals; flow B syncs customers. Two independent flows can run concurrently because neither has to wait for the other's output.

```mermaid
flowchart TD
    J["nightlyImportJob"] --> S["Split: TaskExecutor"]
    S --> A["ordersFlow"]
    S --> B["customersFlow"]
    A --> A1["loadOrdersStep"]
    A1 --> A2["validateOrdersStep"]
    B --> B1["loadCustomersStep"]
    A2 --> JOIN["Join: flows complete"]
    B1 --> JOIN
    JOIN --> END["Final Job status"]
```

In this diagram:

1. The Job starts at the `split` point.
2. Spring Batch dispatches `ordersFlow` and `customersFlow` to a `TaskExecutor`.
3. The two flows can execute on two different threads. Inside `ordersFlow`, `validateOrdersStep` still waits for `loadOrdersStep` to complete successfully.
4. The split aggregates results after the branches finish; one failing branch typically causes the whole Job to fail according to transition rules, even though the other branch may have completed and committed data.
5. If you want a shared step after the split, place that step **after the join point** in the Job graph, and explicitly decide how to handle cases where a branch does not complete.

**Parallel flow provides concurrency at the flow level, not automatically at the item level.** If `loadOrdersStep` is a sequential chunk step, items inside that step are still processed sequentially, even while another flow runs alongside it. You can combine parallel flows with partitioning or multi-threaded steps inside each flow, but you must recalculate resource limits.

## 2. Comparison with other concurrency models

| Model | Unit of concurrency | Suitable scenarios | Things to watch out for |
| --- | --- | --- | --- |
| Sequential steps | No parallel branches | Steps have direct dependencies | Total duration equals the sum of step chain |
| **Parallel flows** | Separate **business branches** within one Job | Importing independent orders and customers; multiple unrelated pipelines | DB contention, single-flow failure, hidden dependencies between branches |
| Multi-threaded step | Multiple chunks in one step | One large dataset where items can be processed concurrently | Stateful readers/writers and ordering/checkpoints |
| Local partitioning | Multiple `StepExecution` instances of the same worker step | Splitting a dataset into ID/file/tenant ranges | Non-overlapping partition design; per-worker resources |
| Remote partitioning | Worker partitions on other JVMs/nodes | Single JVM lacks CPU/RAM or scale-out is needed | Middleware, network connectivity, delivery/retry, and operations |
| Remote chunking | Chunks processed remotely | Distributing chunk processing over a messaging channel | Delivery guarantees, broker throughput, idempotency |

Quick selection by data characteristics:

- **Multiple independent branches with different objectives:** consider parallel flows.
- **One large source needing data-range splitting:** consider partitioning.
- **Wanting multiple chunks of the same step processed concurrently:** consider a multi-threaded step, checking thread safety especially carefully.
- **Single process lacks sufficient resources:** consider remote partitioning/chunking after measuring bottlenecks.

For example: an order import flow **should not** run in parallel with a revenue calculation flow that depends on those newly imported orders, unless you have designed explicit snapshots, synchronization boundaries, or dependencies. If flow B needs data committed by flow A, the two flows are not truly independent and the ordering must be expressed in the graph.

## 3. Components that form a parallel flow

### 3.1. `Flow`

`Flow` describes steps and state transition branches. A flow can contain one step or multiple sequential steps, as well as conditional transitions based on `ExitStatus`. Typically `FlowBuilder<SimpleFlow>` is used:

```java
Flow ordersFlow = new FlowBuilder<SimpleFlow>("ordersFlow")
    .start(loadOrdersStep)
    .next(validateOrdersStep)
    .build();
```

`next(...)` expresses a sequential dependency within the flow: the next step only runs upon an appropriate transition from the previous step. No two steps within this configuration automatically run in parallel with each other.

### 3.2. `split(TaskExecutor)`

Split orchestrates flows into concurrent branches. One way to declare a Job in Spring Batch 5:

```java
Job job = new JobBuilder("nightlyImportJob", jobRepository)
    .start(ordersFlow)
    .split(flowTaskExecutor)
    .add(customersFlow)
    .end()
    .build();
```

- `start(ordersFlow)` sets the first flow in the graph.
- `split(flowTaskExecutor)` configures concurrent execution for the branches.
- `add(customersFlow)` adds a flow to run in the same split group; when there are more independent branches, additional flows can be added.
- `end()` closes the flow definition section in the Job builder, after which `build()` creates the Job.

**Do not confuse `split` with `partitioner`.** Split does not divide an `ExecutionContext` into multiple data slices; each flow must define its own source, processing steps, and write boundaries.

### 3.3. `TaskExecutor`

`TaskExecutor` determines which thread executes each flow and the queueing rules. `ThreadPoolTaskExecutor` is usually more useful than an unbounded thread-creating executor when operating on large datasets:

```java
@Bean("flowTaskExecutor")
public ThreadPoolTaskExecutor flowTaskExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(2);
    executor.setMaxPoolSize(2);
    executor.setQueueCapacity(2);
    executor.setThreadNamePrefix("batch-flow-");
    return executor;
}
```

In an example with **two flows**, a two-thread pool gives both flows a chance to run concurrently. If a pool has only one worker thread, the two flows will have to wait for each other on the executor and will struggle to meet performance goals. Conversely, setting a 50-thread pool does not turn two flows into 50 units of work: the number of independent branches itself bounds parallelism.

Spring Batch does not guarantee that two flows start at the exact same millisecond; thread scheduling, the JVM, DB connection pools, and resources can stagger their startup. A synchronous executor like `SyncTaskExecutor` likewise creates no real parallelism.

## 4. Practical example: importing orders and customers in one Job

A nightly batch normalizes data from two staging tables:

- **`ordersFlow`:** copies orders with valid amounts into `clean_orders`, then verifies row counts.
- **`customersFlow`:** normalizes emails and writes them to `clean_customers`.
- Both pipelines use different source/target tables, so they can run concurrently.

This is a small `TaskletStep` example to illustrate orchestration; for massive datasets, large single-transaction SQL steps may need to be replaced with chunk-oriented steps, checkpointed bulk loads, or appropriate partitioning. Choosing the technique inside a step is independent of how flows are organized.

### 4.1. Preparing PostgreSQL data

```sql
CREATE TABLE source_orders (
    id BIGINT PRIMARY KEY,
    amount NUMERIC(18, 2) NOT NULL
);

CREATE TABLE clean_orders (
    id BIGINT PRIMARY KEY,
    amount NUMERIC(18, 2) NOT NULL
);

CREATE TABLE source_customers (
    id BIGINT PRIMARY KEY,
    email VARCHAR(255) NOT NULL
);

CREATE TABLE clean_customers (
    id BIGINT PRIMARY KEY,
    email VARCHAR(255) NOT NULL
);

INSERT INTO source_orders(id, amount) VALUES
(1, 120.50), (2, 42.00), (3, -10.00);

INSERT INTO source_customers(id, email) VALUES
(10, ' AN@EXAMPLE.COM '),
(11, 'b@example.com');
```

Expected outcome: `clean_orders` receives IDs 1 and 2; order 3 is **filtered out by the SQL condition**; `clean_customers` receives IDs 10 and 11 with normalized emails. This is a demo rule, not a default business or skip/recovery policy. If invalid records must be captured, add a dedicated quarantine/audit step.

### 4.2. Configuring the Job and two Flows

```java
package example.batch;

import java.util.Objects;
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
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
public class ParallelFlowJobConfiguration {

    @Bean("flowTaskExecutor")
    public ThreadPoolTaskExecutor flowTaskExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(2);
        executor.setMaxPoolSize(2);
        executor.setQueueCapacity(2);
        executor.setThreadNamePrefix("batch-flow-");
        return executor;
    }

    @Bean("loadOrdersStep")
    public Step loadOrdersStep(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            JdbcTemplate jdbc) {

        return new StepBuilder("loadOrdersStep", jobRepository)
            .tasklet((contribution, chunkContext) -> {
                jdbc.update("""
                    INSERT INTO clean_orders(id, amount)
                    SELECT id, amount FROM source_orders
                    WHERE amount >= 0
                    ON CONFLICT(id) DO UPDATE
                    SET amount = EXCLUDED.amount
                    """);

                return RepeatStatus.FINISHED;
            }, transactionManager)
            .build();
    }

    @Bean("validateOrdersStep")
    public Step validateOrdersStep(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            JdbcTemplate jdbc) {

        return new StepBuilder("validateOrdersStep", jobRepository)
            .tasklet((contribution, chunkContext) -> {
                Long expected = jdbc.queryForObject(
                    "SELECT COUNT(*) FROM source_orders WHERE amount >= 0",
                    Long.class);
                Long actual = jdbc.queryForObject(
                    "SELECT COUNT(*) FROM clean_orders",
                    Long.class);

                if (!Objects.equals(expected, actual)) {
                    throw new IllegalStateException(
                        "Order import count mismatch: " +
                        expected + " vs " + actual);
                }
                return RepeatStatus.FINISHED;
            }, transactionManager)
            .build();
    }

    @Bean("loadCustomersStep")
    public Step loadCustomersStep(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            JdbcTemplate jdbc) {

        return new StepBuilder("loadCustomersStep", jobRepository)
            .tasklet((contribution, chunkContext) -> {
                jdbc.update("""
                    INSERT INTO clean_customers(id, email)
                    SELECT id, LOWER(TRIM(email))
                    FROM source_customers
                    WHERE TRUE
                    ON CONFLICT(id) DO UPDATE
                    SET email = EXCLUDED.email
                    """);

                return RepeatStatus.FINISHED;
            }, transactionManager)
            .build();
    }

    // Two steps running sequentially in the orders branch.
    @Bean("ordersFlow")
    public Flow ordersFlow(
            @Qualifier("loadOrdersStep") Step loadOrdersStep,
            @Qualifier("validateOrdersStep") Step validateOrdersStep) {

        return new FlowBuilder<SimpleFlow>("ordersFlow")
            .start(loadOrdersStep)
            .next(validateOrdersStep)
            .build();
    }

    // A flow with a single step is also valid.
    @Bean("customersFlow")
    public Flow customersFlow(
            @Qualifier("loadCustomersStep") Step loadCustomersStep) {

        return new FlowBuilder<SimpleFlow>("customersFlow")
            .start(loadCustomersStep)
            .build();
    }

    // Both flows belong to the same Job, running on a two-thread pool.
    @Bean("nightlyImportJob")
    public Job nightlyImportJob(
            JobRepository jobRepository,
            @Qualifier("ordersFlow") Flow ordersFlow,
            @Qualifier("customersFlow") Flow customersFlow,
            @Qualifier("flowTaskExecutor") TaskExecutor executor) {

        return new JobBuilder("nightlyImportJob", jobRepository)
            .start(ordersFlow)
            .split(executor)
            .add(customersFlow)
            .end()
            .build();
    }
}
```

**Execution path explanation:**

1. `nightlyImportJob` uses `ordersFlow` and `customersFlow` as two branches of a split.
2. The executor has two worker threads, so the two flows can execute concurrently.
3. `ordersFlow` runs `loadOrdersStep`, then `validateOrdersStep` in sequence; `customersFlow` runs `loadCustomersStep` independently.
4. Each tasklet runs inside a transaction provided by `PlatformTransactionManager`, and outcomes are persisted to `JobRepository` metadata.
5. PostgreSQL's `ON CONFLICT` clause helps re-runs of the same IDs produce more consistent results, provided the source input data does not change unexpectedly.
6. After both flows finish, the Job aggregates statuses to determine the overall outcome. If one branch fails, the Job does not ignore the error and report `COMPLETED` by default.

In a Spring Boot application with only one Job bean, Boot can auto-launch the job; when there are multiple Jobs or controlled launches are desired, configure `spring.batch.job.name=nightlyImportJob` or use a dedicated launcher. **Do not both enable auto-launch and manually invoke `JobLauncher` for the same job instance** without duplicate-run protection.

**Limitations of the demo data:** The `clean_*` tables in the SQL use a single demo dataset. If operating across multiple days/batch windows, add `batch_id` or a snapshot marker to table keys, query filters, and identifying `JobParameters`. A full-table `COUNT(*)` comparison in `validateOrdersStep` only works when the target table is dedicated exclusively to the active dataset. For large datasets, replace full-table counts and single huge-transaction inserts with approaches suited to load and checkpoint requirements.

## 5. Join point: waiting for branches and managing post-split outcomes

**Join** is a logical synchronization point after all flows in the split have finished; it is not a step or a shared transaction commit. Each flow keeps its own status and transactions. You can design a post-processing step after the join, for instance generating a summary report once both orders and customers have been processed successfully:

```mermaid
flowchart TD
    S["prepareInputStep"] --> X["Split"]
    X --> A["ordersFlow"]
    X --> B["customersFlow"]
    A --> J["Join"]
    B --> J
    J -->|All flows succeed| C["publishSummaryStep"]
    J -->|A flow fails| F["Job FAILED / error branch"]
```

Placing `publishSummaryStep` after the split establishes a **temporal constraint**: the summary step starts only when branch results satisfy the transition condition. If a flow fails, you must define the policy: fail the whole job, route to an alert step, or use a custom `ExitStatus`. Do not let a summary step run early by sleeping or polling target tables.

Flows in Spring Batch can be connected via `FlowBuilder`, transitioned with `on(...)` / `to(...)`, or routed using a decision step when business logic is complex. You must examine the returned status of each branch; do not treat `split` as unconditionally `COMPLETED` regardless of outcomes.

### When one branch fails, what happens to the other?

Suppose `ordersFlow` fails at `validateOrdersStep`, while `customersFlow` has already written successfully:

- Committed work from `customersFlow` **is not rolled back** just because the orders flow failed.
- Spring Batch does not guarantee that all other branches are immediately cancelled; a still-running flow may continue until it finishes according to split coordination.
- The final Job status reflects the failure per the graph and status aggregator; normally the Job becomes `FAILED` when a branch fails without special handling.
- When restarting the same `JobInstance`, `JobRepository` metadata helps Spring Batch decide whether an already-completed step needs to run again. By default, a `COMPLETED` step is not re-executed on restart unless configured and permitted by conditions.

**There is no Job-wide transaction.** With multiple flows running in parallel, each step's transactions are independent. If the business requires branches to succeed or fail together at the data level, you must design two-phase commit, final publication, draft statuses, or compensation workflows; parallel flows do not automatically provide cross-branch atomicity.

## 6. Retry, restart, and JobRepository

### 6.1. Job instance and identifying parameters

A `JobInstance` is identified by **Job name + identifying JobParameters**. For example:

```text
jobName  = nightlyImportJob
batchKey = 2026-11-26
sourceVersion = v3
```

If a job fails, relaunching with the **same identifying parameters** can create a new `JobExecution` of the same instance, provided the Job is restartable and metadata state permits it. Generating a new `run.id` every time instead of restarting creates a different instance and can cause already-completed steps to run again from scratch. Once a job is `COMPLETED`, that instance cannot be relaunched through the normal flow.

Keep **step names** unchanged across restarts. Renaming `loadOrdersStep` or `loadCustomersStep` can cause Spring Batch to treat them as new steps that do not match previous metadata or recovery policies.

### 6.2. Retry inside each step

Parallel flow is orchestration; it **does not automatically add a retry policy to steps**. For a chunk-oriented step, you can configure:

```java
new StepBuilder("loadOrdersChunkStep", jobRepository)
    .<Order, Order>chunk(200, transactionManager)
    .reader(reader)
    .writer(writer)
    .faultTolerant()
    .retry(TransientDataAccessException.class)
    .retryLimit(3)
    .build();
```

This snippet illustrates an **alternative chunk step**, where `Order`, `reader`, and `writer` must be defined in the application; it is not meant to be pasted directly into the tasklet example above. If you use a tasklet, handle errors/retries at the appropriate layer or leverage Spring's retry mechanisms; `faultTolerant()` is an API on the chunk builder and does not apply directly to tasklets in the same way.

**Bounded retries** for transient errors such as deadlocks or timeouts prevent short glitches from failing the job. For permanent data errors or business rule violations, define fail, skip/quarantine, or source fixes; unbounded retries only increase runtime and DB load.

### 6.3. Recovery scenarios

| Scenario | Consequence | Handling |
| --- | --- | --- |
| `loadOrdersStep` fails before commit | Current transaction rolls back; orders flow stops per default transition | Fix the error and restart the same instance |
| `customersFlow` is `COMPLETED`, `ordersFlow` fails | Customer data remains committed | Restart using metadata; ensure writers are idempotent |
| Executor rejects additional tasks | Split cannot schedule all branches | Check thread/queue/rejection policy; fail clearly |
| JVM or pod is killed | All running flows stop; metadata may remain `STARTED` | Verify no process is still active; perform controlled recovery |
| Changing JobParameters on rerun | Creates a new JobInstance | Use new parameters only for a new batch window |
| A branch calls an external system before failing | Side effects may occur before the Job fails | Idempotency keys/outbox/compensation |

When a process is killed abruptly, Spring Batch does not always have time to write `FAILED` to `JobRepository`. Before intervening on metadata stuck in `STARTED`, verify that no job process is still running and follow proper operational procedures. Do not arbitrarily edit metadata tables directly to force a rerun.

## 7. Thread safety and data dependencies

Flows usually run on **different threads within the same JVM**; they may still use the same singleton beans in the Spring context. This introduces two classes of risks:

**Program state risks:**

- Readers, writers, or processors with mutable state must be checked for thread safety and appropriate scope. Sharing a cursor-based `ItemReader` between two flows is wrong if those flows process different streams.
- For chunk steps, use `@StepScope` so each `StepExecution` gets its own reader/state when appropriate.
- Do not use `static` variables or singleton fields to store `currentFlow`, `lastProcessedId`, or unsynchronized write buffers.
- `JdbcTemplate` and connection pools are designed for concurrent use, but operations must have proper transactions and data constraints.

**Resource and business dependency risks:**

- Two flows updating the same table, overlapping rows, or the same keys can cause deadlocks, race conditions, or inconsistent output.
- One flow reading another flow's data while the latter is writing may see an incomplete snapshot or varying behavior depending on the isolation level.
- Two flows writing to **the same file** or sharing an offset-based writer risk interleaved or overwritten writes.
- Independent steps must have clear boundaries: source, target table, file, partition key, and data cutoff timestamp.
- Independent failures do not imply partial output is acceptable: reconciliation and output publication rules must be defined.

Ensuring thread safety in Java is **not enough** to guarantee job correctness if two flows contend on the same data. You must combine data design, transaction isolation, locking/idempotency, and transition conditions.

## 8. Sizing and measuring parallel flow effectiveness

The practical goal is to reduce overall Job **elapsed time** while preserving throughput, stability, and recoverability.

If two independent flows have sequential durations `T_A = 14 minutes` and `T_B = 9 minutes`:

- Sequential execution: ideally around **23 minutes**.
- Parallel execution: ideally around **14 minutes**, plus scheduling/synchronization overhead.
- Ideal speedup is roughly `23 / 14 ≈ 1.64`, **not 2x**.

This estimate ignores contention. If both flows saturate the database, each branch's duration can rise significantly, even making the Job slower than sequential execution.

### Metrics to collect

| Group | Metrics | Used to find |
| --- | --- | --- |
| Job | Total elapsed time, `BatchStatus`, `ExitStatus` | Whether SLA actually improved |
| Flow | Start/end timestamps, slowest flow | Which branch is on the critical path |
| Step | `readCount`, `writeCount`, `skipCount`, `rollbackCount`, transaction duration | Which step is truly heavy |
| Executor | Active threads, queue size, rejected tasks | Whether concurrency capacity is sufficient |
| JDBC | Active/idle/pending connections, acquisition time, timeouts | Whether the connection pool is bottlenecked |
| DB | CPU, IOPS, slow queries, lock waits, deadlocks | Whether there is data-level contention |
| JVM | CPU usage/throttling, heap, GC pauses, thread count | Whether runtime resources are saturated |

**Sizing trap:** Two flows do not use just two connections. If each flow includes a chunk step with a cursor reader holding a connection, write transactions, `JobRepository` metadata calls, and auxiliary queries, connection usage can be much higher. Measure under representative load and leave headroom for other services sharing the DB.

Performance testing procedure:

1. Measure a sequential baseline using the same data snapshot, CPU/heap/DB, and workload.
2. Run the split with two flows and a two-thread pool; repeat enough times to remove warmup and cache noise.
3. Compare total elapsed time, per-step/flow duration, query latency, pending connections, CPU, and rollbacks.
4. Test a scenario where one flow is delayed to see how the Job stretches along the critical path.
5. Only increase flow/pool counts when **truly independent branches** exist and resources have headroom.
6. Test restarts, pod termination, and output data reconciliation; a fast configuration that produces wrong results fails the goal.

With three or more branches, a pool size smaller than the number of flows forces some branches to wait; a pool size larger than the number of flows creates no extra parallelism. If flows also use separate executors for multi-threaded chunks or partitioning, sum total expected workers so you do not oversubscribe DB/CPU.

## 9. Error handling and operational observability

A Job running splits should have logging/Micrometer or appropriate monitoring tools to trace each `StepExecution`:

```text
jobName=nightlyImportJob
jobExecutionId=...
stepName=loadOrdersStep
stepExecutionId=...
thread=batch-flow-1
status=COMPLETED
readCount=...
writeCount=...
elapsedMs=...
```

The flow name is not necessarily stored as an independent field alongside every `StepExecution`; if you need to trace branch names, proactively add them to MDC/logs or use step naming conventions. For multi-instance and multi-job applications, include `jobExecutionId`, step name, and batch window so logs do not mix.

Useful alerts include: a branch becoming `FAILED` or `STOPPED`; flow elapsed time exceeding baseline; rising retry/rollback counts; DB deadlocks; executor task rejections; JDBC pool timeouts; JVM out-of-memory or pod kills; and cross-branch reconciliation mismatches.

When deploying in Kubernetes:

- One batch `Job`/pod holds the entire parallel flow graph and its local thread pool.
- Increasing `replicas` of a `Deployment` does not add threads inside the same instance; each replica could launch another Job, causing duplicates.
- To scale out across multiple pods, you need a distributed architecture and job/worker coordination, not just increasing `split` parameters.
- Configure CPU/memory limits and JDBC connection sizing to match total concurrent load, and control graceful shutdown and process exit codes.

## 10. Common design mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Putting two data-dependent steps into two parallel flows | Reading incomplete data; nondeterministic results | Keep dependent steps sequentially in the same flow, or place after join |
| Using a synchronous executor or a single thread | Branches still run one after another | Use a pool with enough threads and verify actual concurrency |
| Thinking `split` splits one large dataset | One flow still processes the entire dataset | Use partitioning or another suitable model |
| Two flows sharing a stateful reader | Duplicate/missing records, race conditions | Separate readers/`@StepScope` and data ranges |
| Two flows writing to the same file or DB rows | Overwrites, deadlocks, or wrong output | Separate sources/targets, proper locking, transactions/idempotency |
| Assuming another flow rolled back when one flow failed | Partially committed data goes unhandled | Design publication states, compensation/restart |
| Increasing threads when DB is already saturated | Throughput drops, timeouts rise | Measure bottlenecks and bound concurrency |
| Changing JobParameters when intending to restart | Creates a new JobInstance; steps may rerun from scratch | Use matching identifying parameters and metadata |
| Monitoring only overall Job status | Cannot tell which flow is slow or failing | Monitor per-step/flow metrics and resource usage |

## 11. Practice exercises

### Exercise 1: Graph design

A Job consists of:

- Reading reference catalog data.
- Importing orders.
- Syncing customer information.
- Generating a revenue report requiring both orders and customer results.
- Sending a completion notification.

Identify which steps run in parallel and which must sit after the join point. Draw a Mermaid diagram showing dependencies clearly. Explain why generating the report before both branches complete is unsafe.

### Exercise 2: Measuring speed and resources

Suppose flow A takes 12 minutes and flow B takes 8 minutes sequentially. When running concurrently, each flow slows down by 20% because both share the DB.

1. Estimate sequential and parallel durations.
2. Compute the Job's speedup after subtracting an assumed 1-minute orchestration overhead.
3. Propose two metrics to confirm the DB is the bottleneck rather than CPU.
4. State the condition under which you should **not** increase pool size.

Hint: total parallel duration is governed by the longest branch, not the sum of both branch durations.

### Exercise 3: Failure and restart

Scenario: `ordersFlow` completed `loadOrdersStep`, then `validateOrdersStep` failed; `customersFlow` already completed and committed.

Describe the Job status, what output may already exist, which steps must run when restarting the same `JobInstance`, and the conditions required to guarantee no duplicate data appears. Also consider the case where the JVM is killed abruptly before metadata updates its status.

### Exercise 4: Architecture selection

There is a pipeline computing fees for 50 million transactions and a pipeline syncing 2 million customers. Both pipelines are independent; a single JVM has limited CPU and shares the source DB. Compare two options:

- Two flows running concurrently, each executing sequential chunks.
- Two flows running concurrently, where the fee-calculation flow also uses local partitioning.

Choose an option based on connection count, partition skew, CPU, DB contention, and restart requirements. Explain why more threads can degrade performance.

## 12. Pre-deployment checklist

- [ ] Flows are truly independent in data or have dependencies explicitly modeled.
- [ ] `split(TaskExecutor)` uses an executor with concurrency bounded appropriately for the number of branches.
- [ ] Steps within each flow have unique names and clear transition rules.
- [ ] Readers/writers/processors/listeners with mutable state have been checked for thread safety and scope.
- [ ] DB connection pool, concurrent transactions, lock waits, and CPU/heap have been measured under load.
- [ ] Post-join outputs are never published before all required branches complete.
- [ ] Failure in one branch does not leave another branch's committed data unrecoverable.
- [ ] Writers are idempotent or roll back cleanly; JobParameters remain stable for restarts.
- [ ] Logs/metrics capture duration, record counts, and errors per step/flow.
- [ ] Tested failure in one flow while another succeeds, executor saturation, and pod termination.
- [ ] Compared elapsed time against sequential execution and confirmed meaningful speedup.

**Conclusion:** Parallel flow lets multiple independent business branches within **a single Spring Batch Job** run concurrently via `split(TaskExecutor)`. It fits scenarios with distinct workflows that must finish inside one batch window while sharing `JobRepository` management. Success depends on accurate dependency graphs, independent step rollback/restart capability, safe shared-resource usage, and performance measurement. When a single large dataset must be split across identical processing steps, partitioning is a better complementary model.
