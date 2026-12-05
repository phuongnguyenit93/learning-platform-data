# Limiting the Number of Concurrently Running Branches

## 1. Problem and Objectives

In Spring Batch, **parallel steps** enable a `Job` to run multiple independent **flows** concurrently via `split` and a `TaskExecutor`. For example, an end-of-day reporting job includes six branches: importing orders, customers, products, inventory, payments, and shipments. Running all six simultaneously can cut total duration, yet it can also exhaust the JDBC connection pool, spike CPU/GC, cause database deadlocks, or push partner APIs past quota.

Therefore, the operational question is not "what is the maximum number of threads we can open?" but rather: **how many concurrent branches should we allow so the job finishes on time, with accurate data, and under stable resource usage?**

This lesson belongs to the **Parallel Steps** chapter of the `SPRING_BATCH_SCALING_OPERATIONS` module. Its scope is **bounding the number of flows executed concurrently inside a split**, while accounting for sibling jobs, per-step internal executors, retry/restart, and infrastructure capacity. This differs from increasing threads **inside a single multi-threaded step**.

### After This Lesson, You Will Be Able To

1. Distinguish the number of configured flows from the number of flows actually running simultaneously.
2. Design a `ThreadPoolTaskExecutor` with appropriate `corePoolSize`, `maxPoolSize`, and `queueCapacity` for a split.
3. Recognize queue saturation, `TaskRejectedException`, `CallerRunsPolicy` risks, and starvation when nesting splits.
4. Estimate branch counts from CPU, DB connections, network/API quotas, and critical-path duration.
5. Measure actual concurrency, test bounds, and verify correctness when a branch fails or a job restarts.

## 2. Bounding the Right Unit: Flow, Step, or Chunk?

In Spring Batch, three parallelism layers are easily confused:

| Parallelism Layer | Unit of Work | Typical Configuration | Metadata Characteristics |
| --- | --- | --- | --- |
| **Parallel steps** | Independent `Flow`s inside a `split` | `FlowBuilder.split(taskExecutor).add(...)` | Each `Step` in a flow has its own `StepExecution` |
| **Multi-threaded step** | Work inside **one Step** | `StepBuilder.taskExecutor(...)` | Still a single `StepExecution` for that step |
| **Partitioning** | Multiple dataset partitions | `PartitionStep`, `Partitioner`/`PartitionHandler` | Each partition has its own `StepExecution` |

**In this lesson, one branch is one flow at the split level.** A flow may contain multiple steps chained sequentially via `.next(...)`. Two flows can run together, while sequential steps **within the same flow** do not run in parallel by default.

Example:

```mermaid
flowchart TB
    J["Job: nightlyImportJob"] --> S["Split: flow.import.parallel"]
    S --> F1["Flow orders"]
    S --> F2["Flow customers"]
    S --> F3["Flow products"]
    S --> F4["Flow inventory"]
    F1 --> A1["orders.extract"]
    A1 --> A2["orders.validate"]
    F2 --> B1["customers.extract"]
    B1 --> B2["customers.normalize"]
    F3 --> C1["products.load"]
    F4 --> D1["inventory.load"]
    A2 --> G["Join: wait for all flows to finish"]
    B2 --> G
    C1 --> G
    D1 --> G
    G -->|Success| P["warehouse.publish"]
```

If a split has **4 flows** while the executor has only **2 available workers**, typically at most two flows execute through that executor at a time, and the remaining two wait (if queue capacity permits). Spring Batch **waits for the flows to finish** before aggregating exit statuses and deciding the transition to `warehouse.publish`.

Having `4 flows` does not automatically mean four active threads. Nor do four flows automatically mean four concurrent database transactions: transaction counts depend on individual steps, execution timing, and sub-pools.

## 3. The Executor Determines How Many Branches Can Run

Spring Batch documentation allows passing a `TaskExecutor` to `split`. If a synchronous executor such as `SyncTaskExecutor` is used, branches run one after another on the caller thread. True parallelism requires an asynchronous executor capable of running multiple tasks.

### 3.1. Comparing Executors for Split

| Executor | Behavior | Impact on Branch Count |
| --- | --- | --- |
| `SyncTaskExecutor` | Runs immediately on caller thread, sequentially | No real parallelism |
| `SimpleAsyncTaskExecutor` | Spawns a new thread per task; unbounded concurrency by default | Easy for testing, but can spawn excessive threads |
| `SimpleAsyncTaskExecutor` with `setConcurrencyLimit(3)` | Up to three concurrent tasks in the executor; excess submissions block waiting for a slot by default | Bounded, yet **does not reuse platform threads** |
| `ThreadPoolTaskExecutor` fixed pool of 3 | Reuses up to three worker threads with a queue | Well suited for enforcing a cap and observing steady load |
| `ThreadPoolTaskExecutor` elastic pool 2–6 | Can grow workers to six based on queue state | Active branch count varies; requires understanding queue behavior |

A `TaskExecutor` governs only tasks submitted to **that specific executor instance**. If other executors concurrently run multi-threaded chunks or three pods are running, account for total system resources.

### 3.2. Fundamental Rules of ThreadPoolTaskExecutor

For a pool backed by `ThreadPoolExecutor` with a positive queue capacity, task acceptance essentially follows this sequence:

1. If worker count is below `corePoolSize`, create a worker.
2. Once core is reached, try placing the task into `queue`.
3. If the queue is full and worker count is below `maxPoolSize`, create an extra worker.
4. If both queue and pool are full, apply the **rejection policy**.

```mermaid
flowchart TD
    A["Split submits a Flow task"] --> B{"Workers < corePoolSize?"}
    B -->|Yes| C["Create worker to run Flow"]
    B -->|No| D{"Queue has space?"}
    D -->|Yes| E["Enqueue Flow task to wait"]
    D -->|No| F{"Workers < maxPoolSize?"}
    F -->|Yes| G["Create additional worker"]
    F -->|No| R["Rejection policy"]
    E -.->|"When a worker is free"| C
```

An easily missed detail: with `core=2, max=6, queue=100`, if eight flows are submitted almost simultaneously, the pool **may run only two flows** while six wait in the queue. It has no trigger to grow to six threads because the queue is not full yet. Never look at `maxPoolSize` alone to predict concurrency.

## 4. Fixed Configuration: Three Branches Running, Others Waiting

For predictability, start with a **fixed pool**, where `corePoolSize == maxPoolSize`. Suppose a split has **6 flows** but you want at most **3 concurrent flows**:

```java
@Configuration
class ParallelFlowExecutorConfig {

    @Bean("importFlowExecutor")
    ThreadPoolTaskExecutor importFlowExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setThreadNamePrefix("batch-flow-");

        executor.setCorePoolSize(3);
        executor.setMaxPoolSize(3);
        executor.setQueueCapacity(6);

        // Never silently drop tasks on overload.
        executor.setRejectedExecutionHandler(
                new ThreadPoolExecutor.AbortPolicy());

        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(60);
        return executor; // Spring manages bean lifecycle
    }
}
```

**Reading the configuration accurately:**

- At most **3 pool workers** run submitted flow tasks concurrently.
- At most **6 tasks wait in the pool's queue**.
- If all workers are busy and the queue is full, a new task is rejected. `ThreadPoolTaskExecutor` normally throws `TaskRejectedException` per Spring's contract.
- A queue of 6 does not create six extra threads.
- This cap applies to **one executor bean**, not the entire cluster or all business tasks.

If running **a single 6-flow split** while the pool is idle, typically three flows get workers and three queue up; `queueCapacity=3` could *also* suffice under that ideal condition. Choosing queue 6 leaves buffer room, yet **never infer it guarantees capacity for two concurrent jobs**: when multiple splits share the executor, submitted tasks can exceed nine (3 running + 6 queued).

### 4.1. Why Not Configure a Huge Queue?

Large queues reduce rejections during short bursts, yet increase wait times, consume heap, and mask actual processing throughput. For instance, `core=2, max=8, queue=1000` may stick to two workers while six potential threads never spin up. For deadline-sensitive batches, deep backlogs can push execution past the operational window while dashboards show "zero errors".

### 4.2. Why Not Set maxPoolSize Alone?

`ThreadPoolTaskExecutor` defaults to `corePoolSize=1` and a very large queue. Setting only `maxPoolSize(8)` usually keeps execution near one worker whenever the queue does not fill. Always specify **core, max, and queue**, and inspect `activeCount`, `poolSize`, and queue depth under real load.

## 5. Fuller Example: FlowBuilder and JobBuilder

Below is an illustrative configuration using Spring Batch 5.x–6.x Java DSL with **four business flows** and one consolidation step. The `Step` beans are assumed to be defined separately with proper names and transaction managers; the code focuses on the **split** boundary. Java imports and data source details are omitted.

### 5.1. Defining Each Independent Flow

```java
@Bean("ordersFlow")
Flow ordersFlow(
        @Qualifier("ordersExtractStep") Step extract,
        @Qualifier("ordersValidateStep") Step validate) {

    return new FlowBuilder<SimpleFlow>("flow.orders")
            .start(extract)
            .next(validate)
            .build();
}

@Bean("customersFlow")
Flow customersFlow(@Qualifier("customersLoadStep") Step load) {
    return new FlowBuilder<SimpleFlow>("flow.customers")
            .start(load)
            .build();
}

@Bean("productsFlow")
Flow productsFlow(@Qualifier("productsLoadStep") Step load) {
    return new FlowBuilder<SimpleFlow>("flow.products")
            .start(load)
            .build();
}

@Bean("inventoryFlow")
Flow inventoryFlow(@Qualifier("inventoryLoadStep") Step load) {
    return new FlowBuilder<SimpleFlow>("flow.inventory")
            .start(load)
            .build();
}
```

Step names such as `orders.extract` and `customers.load` should be stable and unique within the job so metadata and restarts stay clear. Note that **the two steps in ordersFlow run sequentially**; a single worker executes that entire flow according to its graph, even while other flows run concurrently.

### 5.2. Creating a Split Bounded to Two Branches

```java
@Bean("boundedSplitExecutor")
ThreadPoolTaskExecutor boundedSplitExecutor() {
    ThreadPoolTaskExecutor pool = new ThreadPoolTaskExecutor();
    pool.setThreadNamePrefix("import-split-");
    pool.setCorePoolSize(2);
    pool.setMaxPoolSize(2);
    pool.setQueueCapacity(4);
    return pool;
}

@Bean("boundedParallelFlow")
Flow boundedParallelFlow(
        @Qualifier("ordersFlow") Flow orders,
        @Qualifier("customersFlow") Flow customers,
        @Qualifier("productsFlow") Flow products,
        @Qualifier("inventoryFlow") Flow inventory,
        @Qualifier("boundedSplitExecutor") TaskExecutor executor) {

    return new FlowBuilder<SimpleFlow>("flow.import.parallel")
            .split(executor)
            .add(orders, customers, products, inventory)
            .build();
}

@Bean("nightlyImportJob")
Job nightlyImportJob(
        JobRepository repository,
        @Qualifier("boundedParallelFlow") Flow parallel,
        @Qualifier("warehousePublishStep") Step publish) {

    return new JobBuilder("nightlyImportJob", repository)
            .start(parallel)
            .next(publish)
            .build()
            .build();
}
```

**Expected behavior when the pool is idle:** the first two flows acquire workers while the others wait. As soon as a worker frees up, a queued flow starts. Actual start/completion order depends on the scheduler, queue, individual flow durations, and sibling jobs sharing the pool.

Specifically, `warehousePublishStep` **does not run immediately when one flow finishes**. Split waits for all flows to finish, aggregates exit statuses, and transitions onward only per flow rules. If one branch fails without an error-handling transition, the publish step normally cannot run.

### 5.3. Do You Need Multiple FlowBuilders Just to Cap Branch Count?

There is no need to alter flow counts or manually merge two flows into one just to hit concurrency 2. Keep **clean business boundaries** and use a bounded executor so capacity stays easy to tune. However, when branches have data dependencies, declare `next(...)`/joins properly: never force dependent steps into two independent flows just to go faster.

## 6. Estimating Branch Count from Critical-Path Duration

Optimal branch count also depends on **uneven durations** across flows. One 20-minute flow and five 1-minute flows behave differently from six 5-minute flows.

Suppose you have six independent flows with hypothetical runtimes:

| Flow | Task | Duration |
| --- | --- | ---: |
| A | Normalize orders | 12 minutes |
| B | Sync customers | 10 minutes |
| C | Load products | 7 minutes |
| D | Compute inventory | 6 minutes |
| E | Reconcile payments | 5 minutes |
| F | Sync shipments | 4 minutes |

Total sequential runtime across all flows is **44 minutes**. If the executor allows multiple flows concurrently without resource contention, ideal split time approximates the **makespan** of scheduling six flows onto the available workers.

| Split Workers | Hypothetical Schedule in Order A→F | Split Duration |
| ---: | --- | ---: |
| 1 | A→B→C→D→E→F | 44 minutes |
| 2 | A/B; when B finishes take C; when A finishes take D; then E/F | 22 minutes |
| 3 | A/B/C, then D/E/F as workers free up | 16 minutes |
| 4 | A/B/C/D, then E/F | 12 minutes |
| 6 | All run together | 12 minutes |

This is an **illustrative calculation**, excluding submission overhead, database locks, GC, retries, and timing variance. Because branch A itself takes 12 minutes, even infinite workers **cannot shrink the split below 12 minutes** without optimizing branch A. When scaling from 4 to 6 workers yields no total time reduction, resource costs rise with zero benefit.

If the downstream publish step takes 3 minutes, total job duration in the four-worker scenario is at least around **15 minutes**. Optimizing branches off the critical path may not reduce overall job runtime.

### 6.1. Do Not Confuse Concurrency with Throughput

For independent flows, look at:

```text
Job completion rate = completed JobExecutions / time
Split makespan ≈ last flow end time - split start time
```

Do not sum `readCount` across flows to report "items/s" when each flow reads different record types or steps have different business meanings. Split-level optimization focuses on **join time**; step-level optimization examines item/s throughput within that step.

## 7. How Many Branches Are Safe? The Resource Budget

Setting `core=max=6` does not mean the system has headroom for six flows. Each flow may consume database connections, file descriptors, HTTP thread pools, or heavy CPU.

### 7.1. CPU-Bound

If all six flows perform heavy CPU computation and the container only has four vCPUs, running six flows on six platform threads can increase context switching without meaningfully improving makespan. Initial estimates should reflect real CPU quotas and reserve headroom for GC, `JobRepository`, schedulers, and sibling jobs.

### 7.2. Database-Bound

Suppose the connection pool has **12 connections** total, while the web app/scheduler/`JobRepository` normally need about **4**. If each flow can hold **2 connections** at once, the remaining budget for flows is roughly:

```text
connections available for flows = 12 - 4 = 8
initial flow limit <= floor(8 / 2) = 4
```

This is a **rough estimate**, not a rule enforced automatically by Spring JDBC. Actual connection usage depends on transactions, readers/writers, pool sharing, and sub-threads. If a flow contains a step using an internal `TaskExecutor`, peak load can far exceed "one flow = one thread".

### 7.3. API / Network-Bound

If two flows both call a partner API capped at **6 concurrent requests**, setting the split pool to 3 does not guarantee at most three requests: a single flow might open multiple concurrent HTTP calls itself. Enforce limits at the **API client boundary** using a rate limiter/semaphore, client pool, or shared quota. Across multiple JVMs/pods, enforce quotas cluster-wide.

### 7.4. Decision Budget Table

| Resource | What to Check | Action Near Saturation |
| --- | --- | --- |
| CPU | vCPU quota, CPU utilization, run queue, GC | Reduce branches or optimize CPU-bound branch |
| DB | Active/pending connections, query/commit time, locks/deadlocks | Reduce concurrency, tune indexes/SQL, or partition data |
| HTTP/API | P95 latency, 429s, request rate, concurrent calls | Rate limit, backoff, and bound individual clients |
| Heap | Peak live objects, GC pauses, queue backlog | Use bounded queues, reduce batch/chunk sizes and in-memory state |
| Broker / file I/O | Throughput, lag, bandwidth, file locks | Adjust consumer count, backpressure, or stream distribution |
| JobRepository | Metadata transactions, pool/DB locks, status updates | Measure metadata bottleneck separately; avoid launching too many concurrent jobs |

## 8. Exceeding the Cap: Queuing, Rejection, and Backpressure

When a split has more flows than workers, the executor must **queue**; when running flows plus queued flows exceed executor capacity, a task can be **rejected at submission time**.

### 8.1. Example: Two-Worker Pool, Queue Capacity One

Suppose a split submits **4 flows** nearly instantaneously while the pool is idle:

```text
Pool: core=2, max=2, queue=1
Flow 1 -> worker 1
Flow 2 -> worker 2
Flow 3 -> queue
Flow 4 -> rejected if no worker/queue slot has freed up
```

**This is a possible scenario**, not a guaranteed order/count when workers finish rapidly. With `AbortPolicy`, `ThreadPoolTaskExecutor` can throw `TaskRejectedException`. Do not confuse a submission failure with a business error inside a step: inspect `JobExecution`/logs and address saturation before restarting.

If you want at most two flows running concurrently while still accepting all four into the queue in a single burst, set `queueCapacity >= 2` **for the single-job idle-pool case**. If two `JobExecution`s share the pool, queue demand rises; no finite queue can absorb unbounded load.

### 8.2. Choosing a Rejection Policy

| Policy | When Pool and Queue Are Full | Suitable for Batch? |
| --- | --- | --- |
| `AbortPolicy` | Rejects task and throws error | Acceptable if job fails cleanly with a restart runbook |
| `CallerRunsPolicy` | Submitting thread may run the flow task directly | **Can break the assumption** of at most N running business flows |
| `DiscardPolicy` | Drops task silently | Unsuitable when all branches are required |
| `DiscardOldestPolicy` | Drops oldest queued task | Unsuitable for jobs requiring complete data |
| Submission throttling / job concurrency limit | Reduces inbound pressure | Suitable with explicit scheduler/admission control |

**Warning on CallerRunsPolicy:** the pool still has no more than N workers, yet the thread calling the executor can execute a flow **in addition to those N workers**. If "at most two business flows running concurrently" is a hard constraint, do not rely solely on `maxPoolSize=2` when this policy is active. Moreover, the calling thread may carry a different context/transaction; test thoroughly before adopting it.

**Never use silent-drop policies** to make a job "lighter"; the publish step could run on incomplete data without other guards. Under overload, prefer observable failures or reducing admitted `JobExecution`s.

### 8.3. Coordination from the Scheduler

A practical architecture may enforce:

- Each job runs at most 3 branches in its split.
- Only 1 `JobExecution` of this job type runs at a time.
- If another run is requested, the scheduler waits or places it in a bounded queue with a timeout.
- Reserve connection budget for other jobs/applications.

**Limiting concurrent jobs** is often just as important as limiting branches per job. Do not let a scheduler spawn extra instances with randomized parameters merely to bypass an already running job.

## 9. Shared Pools, Multiple JVMs, and Nested Splits

### 9.1. Dedicated Pool per Job vs. Shared Pool?

Suppose Job A and Job B each have four flows:

| Architecture | Flow Worker Cap When Both Jobs Active |
| --- | --- |
| Dedicated executor per job, `core=max=2` | Up to **4 flow workers total** |
| Both jobs share **one** executor, `core=max=2` | **Shared pool cap = 2**, though flows contend in the queue |
| Two apps/pods, each with executor `core=max=2` | Up to **4 flow workers across cluster**; depends on scheduler and load |

A shared pool enforces a JVM-wide budget, yet introduces a **fairness problem**: one job with six queued flows can monopolize the queue, starving an urgent job. Dedicated pools isolate load, though CPU/DB budgets still sum at the application level.

### 9.2. Nested Splits Can Cause Starvation / Deadlock

This is a major risk when capping tightly without checking the **dependency graph**.

Suppose an outer split runs two flows on a **2-worker pool**. Each outer flow then creates an **inner split using the same pool** and waits for its child flows to finish:

```text
Shared pool: 2 workers, queue still has room

worker-1: runs outerFlow-A -> waits for innerFlow-A1/A2
worker-2: runs outerFlow-B -> waits for innerFlow-B1/B2

queue: innerFlow-A1, A2, B1, B2
       (waiting for free workers; no workers are free)

=> Risk of thread-starvation deadlock
```

This dangerous condition occurs even though the queue is not full and CPU may be nearly idle. Prevention: **flatten the flow graph** when possible, or assign separate executors with explicit budgets per nesting level and test the case where all branches wait. Never try to fix this with a larger queue, because a queue cannot run tasks while every worker is blocked waiting on tasks sitting inside that very queue.

### 9.3. Flows Containing a Multi-Threaded Step Inside

A split capped at **3 flows** where each flow runs a **multi-threaded step** with an 8-worker executor can generate far more load than three threads. Capacity math must include *every executor layer*:

```text
Flow-level concurrency: at most 3 running flows
In-step concurrency: depends on each step's TaskExecutor
Actual DB/API load: sum of all callers across branches/steps/pods
```

Do not mechanically multiply 3 × 8 and claim there are always 24 database transactions. Spring Batch 5.x/6.x have different multi-threaded step semantics, and active tasks depend on workload. Yet **3** is clearly no longer the ceiling of business activity.

## 10. When One Branch Fails: Pool Limits Do Not Change Restart Semantics

In a split, Spring Batch **waits for all flows to finish** and aggregates statuses before proceeding. One `FAILED` flow **does not automatically cut off** other running flows immediately; committed transactions in sibling branches remain intact.

Example with four flows and a two-worker pool:

```text
Execution #1:
ordersFlow      COMPLETED
customersFlow   FAILED (after several committed chunks)
productsFlow    COMPLETED
inventoryFlow   COMPLETED
split           FAILED
publishStep     NOT STARTED

Restart same JobInstance, if eligible:
Already COMPLETED steps are usually skipped by default.
FAILED step is retried per checkpoint/policy.
publishStep runs only when split completes successfully.
```

**Note:** "skipped" here means **not re-executing an already completed step**, not creating a new `BatchStatus.SKIPPED` status. If a step sets `allowStartIfComplete(true)`, behavior differs. If the job uses `.on("FAILED").end()`, it can finish `JobExecution` with `BatchStatus.COMPLETED` and prevent restarting the same `JobInstance` like a normal failure.

Pool limits prevent overload; they **do not create a shared transaction across flows**. If orders wrote 100,000 rows and customers fails, order data does not roll back automatically. Writers must be **idempotent**, publish steps must reconcile all branches, and staging/snapshots should be used when data consistency is required.

When `TaskRejectedException` occurs before a branch starts, inspect metadata to see which steps **actually ran**; never assume every flow created a `StepExecution`. After tuning pool/scheduler settings, test restarts against a real `JobRepository` and reconcile unique records.

## 11. Measuring Actual Concurrency Instead of Guessing from Config

### 11.1. Metrics You Should Collect

| Layer | Metrics | Purpose |
| --- | --- | --- |
| Split executor | `poolSize`, `activeCount`, queue depth, rejection count | Verify branch limits are actually enforced |
| Flow/Step | Start/end timestamps, status, exit code, duration | Inspect overlap and critical path |
| Job | Duration, active `JobExecution` count, restart count | Control SLA and admission |
| JVM | CPU, RAM/GC, thread count, container throttling | Detect concurrency overhead |
| Database | Active/pending connections, lock waits, commit latency | Detect downstream saturation |
| External API | P95/P99 latency, timeouts, 429/503s, quota usage | Detect exceeding external capacity |

Example pool snapshot:

```java
void reportSplitPool(ThreadPoolTaskExecutor pool) {
    int size = pool.getPoolSize();
    int active = pool.getActiveCount();
    int queued = pool.getThreadPoolExecutor().getQueue().size();

    // Emit size, active, and queued to metrics.
    // Correlate with execution windows of each Flow/Step.
}
```

This is a **point-in-time snapshot**, insufficient by itself to prove limits are always respected. Export metrics via Micrometer/Actuator or equivalent monitoring and track trends across cycles. If queue size stays 0 due to `SynchronousQueue`, rejections can still happen when the pool is full.

### 11.2. Querying Step Timestamps to Verify Overlap

With the default Spring Batch JDBC schema:

```sql
SELECT
    se.JOB_EXECUTION_ID,
    se.STEP_NAME,
    se.STATUS,
    se.START_TIME,
    se.END_TIME,
    se.READ_COUNT,
    se.WRITE_COUNT
FROM BATCH_STEP_EXECUTION se
WHERE se.JOB_EXECUTION_ID = :job_execution_id
ORDER BY se.START_TIME, se.STEP_EXECUTION_ID;
```

If `orders.extract` and `customers.load` have **overlapping** time intervals, that is evidence they processed concurrently; however, to confirm **peak concurrent flows**, aggregate durations across all steps in each flow, or log `flow-start/flow-end` events. Because a flow can hold multiple sequential steps, looking at a single step's `START_TIME` does not show the full duration a worker was held.

Flow names typically **do not have a dedicated `BATCH_STEP_EXECUTION` row**. Use naming conventions or logging to map `stepName` back to its flow. If the framework/schema is customized, adjust the query accordingly.

## 12. Testing Concurrency Limits

A thorough load test must verify **speed and correctness**, not just `JobExecution` returning `COMPLETED`.

### 12.1. Test Measuring Active Branch Count

Create a `Tasklet` for **test environments** that tracks active executions using atomics:

```java
final class ConcurrencyProbe {

    private final AtomicInteger active = new AtomicInteger();
    private final AtomicInteger peak = new AtomicInteger();

    void enter() {
        int current = active.incrementAndGet();
        peak.accumulateAndGet(current, Math::max);
    }

    void leave() {
        active.decrementAndGet();
    }

    int peakConcurrency() {
        return peak.get();
    }
}
```

In each test tasklet, around the section holding the flow worker, call:

```java
probe.enter();
try {
    // Test-only: briefly keep branch busy to observe overlap.
    Thread.sleep(250);
    return RepeatStatus.FINISHED;
} finally {
    probe.leave();
}
```

With four independent flows, a `core=max=2` pool, no `CallerRunsPolicy`, and no child executors in the test, **expect `peakConcurrency() <= 2`**. To prove actual parallelism, also verify `peakConcurrency() == 2` is reached when load is present and the executor is free.

Never set a barrier requiring **all four flows to enter simultaneously** when the pool only has two workers: two flows will block waiting for two others that have not received threads, deadlocking the test. Every latch/barrier in tests must have timeouts aligned with the concurrency cap.

### 12.2. Scenarios to Run

| Test | Expected Outcome |
| --- | --- |
| 4 flows, pool 2, sufficient queue | At most 2 flow workers active at once; all branches execute |
| 4 flows, pool 1 | Branches run nearly sequentially; no speedup expected |
| 4 flows, pool 2, queue 1 | Rejects on burst submit; clear error, never silently dropped |
| Pool shared across 2 `JobExecution`s | Total workers stay within pool config; evaluate fairness and queue |
| Using `CallerRunsPolicy` | Verify whether an extra flow executes on the submitter thread |
| Nested split sharing one pool | Include timeout test to catch starvation/deadlock |
| One flow `FAILED`, others running | Split does not publish without prerequisites; metadata/restart accurate |
| Restart after one flow `COMPLETED` | No duplicate writes; completed steps skipped by default |
| DB pool smaller than demand | Errors/latency detected; no infinite retries |
| Scale up pods running the job | Verify cluster-wide API/DB budgets and admission |

Active-branch tests should also verify that **every branch has a distinct identifier** and the join step runs only when business conditions hold. Avoid sharing mutable fields or a non-thread-safe file writer across flows.

## 13. Process for Choosing a Practical Branch Limit

1. **Split work by independent responsibilities:** e.g., importing customers, products, inventory; never split steps coupled to the same data sequence arbitrarily.
2. **Measure sequential baseline:** per-flow and per-step durations, CPU/DB/API bottlenecks, unique record counts, and total job duration.
3. **Start with a low cap:** use a fixed pool of 2 or 3 workers, a bounded queue, and an explicit rejection policy.
4. **Measure the critical path:** which flow dictates join time? Optimizing that flow may help more than adding workers.
5. **Scale incrementally:** test 2 → 3 → 4 workers while holding inputs, environment, chunk size, and sibling jobs constant.
6. **Check shared resources:** DB pool, rate limits, broker, heap, CPU, and sibling pods/`JobExecution`s.
7. **Test failures:** one flow failing, timeouts, task rejections, stop/restart, and post-publish data accuracy.
8. **Pick a stable operating point:** meet SLA with headroom and recoverability; avoid maximizing thread counts at all costs.

### When to Choose a Different Architecture?

| Situation | Better Option Than Simply Adding Flow Workers |
| --- | --- |
| Multiple **genuinely independent** business phases | Parallel flows with a bounded pool |
| One step processes millions of homogeneous items with no separate business branches | Multi-threaded step or local chunking depending on version |
| Data can be sliced by ID/date/tenant requiring per-slice checkpoints | Local partitioning |
| Need multiple machines/workers | Remote partitioning or remote chunking |
| Bottlenecked by shared CPU/DB/API | Optimize queries/rates/quotas, add capacity, or reduce concurrency |
| Flows depend on each other's data | Preserve `next(...)` ordering and proper publish boundaries |
| Nested splits cause starvation | Flatten flow graph or isolate executors and test budgets |

**Parallel flows are not distributed processing**: adding workers inside one JVM does not add CPU on other machines. To expand total capacity across nodes, use a distributed architecture with appropriate `JobRepository`/broker coordination, security, and idempotency.

## 14. Operational Scenario: Importing Six Nightly Sources

An enterprise imports data from six systems within a **25-minute** window. At peak, each source can hit PostgreSQL and HTTP services. The initial design ran all six flows on an unbounded `SimpleAsyncTaskExecutor`; every failover or API timeout caused CPU, DB connections, and retries to spike sharply.

Engineering revised it following this process:

1. Measured each flow's runtime; identified one 12-minute order import flow as the critical path, while others took 4–10 minutes.
2. Configured a fixed 3-worker `ThreadPoolTaskExecutor` with queue 6. Under healthy runs, total split duration was roughly 16 minutes, plus 3 minutes for reconciliation/publish → ~19 minutes, meeting the 25-minute target.
3. Measured peak active workers and queue depth; verified the DB pool was not exhausted and APIs did not return 429s.
4. Checked whether sibling jobs shared the executor/DB; where shared, budgeted totals rather than counting only this job's three workers.
5. Intentionally failed one source after committing several chunks. Verified remaining branches finished, publish did not run, and the Job stayed restartable.
6. After fixing source data, restarted the exact `JobInstance` and reconciled unique record counts.
7. Considered raising pool size to 4 only if evidence showed meaningful total runtime improvement without higher timeouts, contention, or data errors.

Lesson from this scenario: **lowering concurrency can increase stability and make jobs complete more reliably**, even when an idealized many-thread run looks faster.

## 15. Common Misconceptions

| Claim | Reality |
| --- | --- |
| "6 flows in a split means 6 always run simultaneously." | Depends on executor, queue, scheduler, and shared load. |
| "A 2-worker pool means only 2 threads in the whole app." | Limits only that pool's workers, excluding other executors/pods. |
| "Setting `maxPoolSize(8)` guarantees running up to 8 flows." | Not when core is small and the queue is not full. |
| "Queue 100 increases concurrency to 100." | Queue only holds waiting tasks. |
| "A pool with more workers than flows makes the job faster." | No; split-level parallelism is still bounded by flow count and critical path. |
| "`CallerRunsPolicy` guarantees all work still runs inside the pool." | False; the submitting thread can execute a flow task itself. |
| "One flow failing rolls back sibling flows." | No automatic split-wide transaction exists. |
| "Already completed steps always re-run on restart." | Normally completed steps are skipped unless configured otherwise. |
| "Multiple flows mean multiple `JobInstance`s." | One job still has one `JobInstance` per identifying `JobParameters`. |
| "Capping the split pool alone caps API calls." | False if flows spawn child executors, multiple pods run, or multiple sources call APIs. |
| "A bigger queue fixes nested split deadlocks." | No; workers waiting on queued tasks still cannot free themselves. |

## 16. Self-Check Questions

**Question 1.** A split has 5 flows; `ThreadPoolTaskExecutor` uses `core=max=2`, `queue=3`. When the pool is idle and tasks have not finished yet, how many flows run simultaneously?

*Hint:* At most two flow workers, with three flows waiting. The pool does not allocate five workers simply because five flows exist.

**Question 2.** With `core=2, max=8, queue=100` and eight flows, does the pool usually spin up all eight workers immediately?

*Hint:* No; after the two core workers, the remaining flows enter the queue since it is not full yet.

**Question 3.** Two `JobExecution`s share a two-worker pool. Each job has four flows. How many total flow workers does that pool run?

*Hint:* Never more than the two workers managed by that pool; watch fairness and note the queue may reject or hold tasks for a long time.

**Question 4.** Why can a two-worker pool used by both an outer split and nested inner splits hang even when CPU is idle?

*Hint:* Both outer flows occupy all workers while waiting for inner flows sitting in the queue; no worker is free to execute the inner flows.

**Question 5.** One flow takes 12 minutes, while five other flows take 1–10 minutes. Why might raising workers from four to six fail to reduce split runtime?

*Hint:* The 12-minute branch remains the critical path and cannot be shortened merely by starting the other branches earlier.

## 17. Pre-Production Checklist

- [ ] Boundaries of `Flow`, `Step`, and `Job` are cleanly defined and not confused with in-step concurrency.
- [ ] `split` uses a suitable asynchronous `TaskExecutor`, not accidentally `SyncTaskExecutor`.
- [ ] `corePoolSize`, `maxPoolSize`, and `queueCapacity` are explicitly configured and benchmarked.
- [ ] Queue/rejection behavior is observable; discard policies are never used for required branches.
- [ ] Total capacity is budgeted across concurrent `JobExecution`s, child executors, and multiple pods/JVMs.
- [ ] Nested splits, thread starvation, and fairness under shared executors have been analyzed.
- [ ] CPU, DB connection pool, and API quotas retain headroom at the target branch count.
- [ ] Metrics track active/queued/rejected pool stats, per-flow/step duration, and critical path.
- [ ] A single branch failure does not publish incomplete data; publish runs only after a successful join.
- [ ] Writers are idempotent; restarts of the exact `JobInstance` are tested with real metadata.
- [ ] Stop/shutdown, timeouts, overload, and concurrent sibling jobs have been tested.
- [ ] Concurrency is chosen for SLA and data correctness, not merely maximum thread count.

## References

- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): parallel steps, `split`, `TaskExecutor`, and awaiting flow completion.
- [Spring Batch Reference — Controlling Step Flow](https://docs.spring.io/spring-batch/reference/step/controlling-flow.html): Java `FlowBuilder`, `JobBuilder`, split flows, and transitions.
- [Spring Framework Reference — Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html): synchronous/asynchronous executors, `SimpleAsyncTaskExecutor`, `ThreadPoolTaskExecutor`.
- [Spring Framework API — ThreadPoolTaskExecutor](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/scheduling/concurrent/ThreadPoolTaskExecutor.html): core/max/queue bounds, metrics, and lifecycle.
- [Java Platform API — ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html): queue/rejection policies and worker management.
- [Spring Batch Reference — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/restart.html): restarts and step re-execution rules.

**Key takeaway:** the number of concurrent branches in Spring Batch is determined by **ready flows, the executor actually driving the split, and remaining available resources**. Capping with a fixed thread pool plus a bounded queue is a controllable starting point, yet you must account for multiple jobs, nested splits, child executors, and downstream systems. The goal is **completing jobs on time and remaining safely restartable**, not running as many branches as possible.
