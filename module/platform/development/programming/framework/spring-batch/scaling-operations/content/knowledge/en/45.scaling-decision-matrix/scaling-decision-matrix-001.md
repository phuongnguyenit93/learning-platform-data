# When to Use a Multi-Threaded Step in Spring Batch?

A batch job processing 20 million records takes four hours. Operators want to cut it down to one hour. Increasing the thread count is an option, but **increasing concurrency only helps when the parallelized work is the actual bottleneck, the components are safe for concurrent execution, and downstream resources have headroom**. If the database has already hit its I/O limit, the target API is returning `429`, or the reader holds unsafe state, adding threads can make the job slower and harder to restart.

This lesson is **When to Use a Multi-Threaded Step** in the **Scaling Decision Matrix** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. It provides decision criteria between multi-threaded step, parallel steps, local chunking, local/remote partitioning, and remote chunking, tied to bottleneck measurement, thread safety, retry/restart, operational characteristics, and resource limits. The core principle is to **choose the smallest option that addresses the actual bottleneck**, then verify it with data.

> **Version note:** Spring Batch **5.2.x** and **6.1.x** differ significantly in how a multi-threaded step works. In 5.2.x, chunks can be read, processed, and written on different threads. According to the 6.1.x documentation, the reader and writer of a multi-threaded step still run sequentially on the main thread, while `ItemProcessor` invocations can run concurrently on worker threads. Do not use the decision matrix or configuration code of one version to infer the behavior of the other. The examples below explicitly state the version.

## 1. Quick Answer: When Is It Worth Choosing?

**A Multi-Threaded Step is the best fit when:**

1. Items can be processed independently without requiring strict processing or completion ordering.
2. There is a step with many items, and **the part that can actually run concurrently in the version being used** accounts for most of the execution time.
3. The processor and shared dependencies have no race conditions; for 5.2.x, the reader and writer must also be thoroughly verified.
4. There is genuine spare resource capacity: CPU, connection pool, I/O bandwidth, API quota, locks, and target write throughput.
5. Mechanisms exist to bound running/queued work; retry, rollback, and restart have been tested.
6. You want to utilize more capacity **within a single JVM** without operating a broker or a distributed worker cluster.

**Do not choose it yet** if the sequential job already meets its SLA, if the bottleneck lies in a stage that remains sequential, if the output strictly requires deterministic ordering, or if splitting the data into independent partitions is the safer way to exploit parallelism. Specifically in 6.1.x, a very slow writer is usually a reason **not** to choose a multi-threaded step to solve a writer bottleneck.

## 2. Know Which Spring Batch Version You Are Using

The term "multi-threaded step" stays the same, but the concurrency boundary changes across versions; this directly affects throughput gains, thread-safety requirements, and transactions.

| Question | Spring Batch 5.2.x | Spring Batch 6.1.x |
| --- | --- | --- |
| Where does the parallel work happen primarily? | **Chunks** are executed on different threads, covering the read/process/write phases of each chunk | **`ItemProcessor`** invocations run concurrently; read/write are executed sequentially by the main thread |
| Components to review for sharing | Reader, processor, writer, listeners, and shared dependencies within the same step | Processor and shared dependencies; reader/writer are invoked sequentially as described in the 6.1 documentation |
| Transaction | Chunks are processed under the step's transaction model; multi-threaded interactions must be tested | Spring transactions are thread-bound; a processor on a worker thread **does not directly participate** in the main thread's chunk transaction |
| If the bottleneck is the writer | May benefit provided the writer/data store supports concurrent writes | Multi-threaded step does not parallelize the writer; consider local chunking/partitioning |
| Configuration | `StepBuilder...chunk(size, transactionManager)...taskExecutor(...)` | `StepBuilder...chunk(size).transactionManager(transactionManager)...taskExecutor(...)` |
| `throttleLimit(...)` | Deprecated since 5.0; documentation recommends custom `RepeatOperations` with a bounded executor if a replacement is needed | Do not copy 5.2 throttling patterns directly to 6.1; check the actual API and scheduler |

**Conceptual model** (the diagrams below simplify orchestration and transaction details):

```mermaid
flowchart TB
    subgraph V5[Spring Batch 5.2.x]
        S5[Step] --> C51[Thread A: read → process → write chunk 1]
        S5 --> C52[Thread B: read → process → write chunk 2]
        S5 --> C53[Thread C: read → process → write chunk 3]
    end
    subgraph V6[Spring Batch 6.1.x]
        S6[Main thread: read] --> P61[Worker A: process item]
        S6 --> P62[Worker B: process item]
        S6 --> P63[Worker C: process item]
        P61 --> W6[Main thread: write]
        P62 --> W6
        P63 --> W6
    end
```

In **6.1.x**, a processor accessing the database with `MANDATORY` propagation can fail if it assumes the main thread's chunk transaction is already present on the worker thread. If the processor needs its own transaction, you must design the transaction appropriately and evaluate commit/rollback consequences; if you need to process **an entire chunk** concurrently in its own transaction, look at **local chunking** (introduced in Spring Batch 6.0), where the delegate `ChunkProcessor` must handle its corresponding fault tolerance and transaction boundaries.

## 3. Measure the Bottleneck Before Adding Threads

Ask: where does an item spend its time? Break down the time into **read**, **process**, **write**, **commit/repository**, **resource wait**, and **retry**. Measure with representative data, the same transaction configuration, and sufficient duration to exclude startup and cache warm-up effects.

| Baseline symptom | Interpretation to verify | Preferred direction |
| --- | --- | --- |
| `process` dominates, CPU has idle cores | Processor can be parallelized if independent and thread-safe | **Multi-threaded step**, especially in 6.1.x |
| `process` mainly calls APIs and waits on I/O | In-flight requests can be increased in a controlled way if quota allows | Multi-threaded step + concurrency/rate limits, timeouts |
| Reader/query takes long, DB connections wait long | Adding processing threads will not fix the read source | Optimize query/indexes, paging; consider key-based partitioning |
| Writer/commit is the bottleneck | Check whether the writer and DB tolerate concurrent writes | Batch writes, transaction tuning, local chunking/partitioning when appropriate |
| Two independent processing branches belong to different `Step`s | No need to split items within the same step | **Parallel steps** |
| Data can be split into independent ID/file/date ranges | Each partition can read and checkpoint independently | **Local partitioning**, then consider remote partitioning |
| Single JVM runs out of RAM/CPU while downstream has capacity | Machine limit, not just lack of threads | Remote partitioning/remote chunking depending on data read boundaries |
| Target API returns frequent `429`/`503` or DB locks rise | Downstream is already saturated | Throttle dispatch rate, add backpressure, retry backoff; do not add threads yet |

### A Speedup Bound Calculation

Suppose a sequential step takes around **100 ms/item**, consisting of 10 ms read, 75 ms process, and 15 ms write. If only 75% of the time is parallelizable, an approximation using **Amdahl's law** for `N` workers gives:

```text
Speedup(N) ≤ 1 / ((1 - p) + p/N)

p = 0.75
N = 4: speedup ≤ 1 / (0.25 + 0.75/4) ≈ 2.29x
N = 8: speedup ≤ 1 / (0.25 + 0.75/8) ≈ 2.91x
N → ∞: theoretical ceiling 4x (when 25% is non-parallelizable)
```

This is a **first-order estimate**, not a benchmark guarantee: in practice there is pipeline overlap, orchestration overhead, GC, connection wait, and latency variance. In 6.1.x, this analysis is a reminder that parallel processing does not make the sequential read/write stages disappear. In 5.2.x, results also depend on concurrent read/write capability and contention on shared state.

Another rule of thumb is `throughput ≈ concurrent tasks / task latency`, **valid only when the system is in steady state with sufficient work**. For example, 8 workers averaging 0.2 seconds/item have a theoretical capacity of about 40 items/second at that stage; if the writer can only write 25 items/second, overall job throughput still cannot exceed the writer ceiling. Never use this formula as justification for adding workers indefinitely.

## 4. Decision Matrix: Multi-Threaded Step or Another Model?

The matrix below serves as guidance **before experimental measurement**. Each row describes a common scenario; the final choice must be based on measurements and your Spring Batch version.

| Primary scenario | Multi-threaded Step | Alternative worth considering | Decision rationale |
| --- | --- | --- | --- |
| CPU-heavy processor; independent items; many cores; fast read/write | **Strong fit** | Local partitioning if data already has natural boundaries | Minimal infrastructure components, scales the exact slow stage |
| Processor performs slow I/O while downstream still has quota | **Conditional fit** | Local chunking / remote chunking | Must bound in-flight work and prevent retry storms |
| Stateful non-thread-safe reader on 5.2.x | **Requires caution** | Synchronized reader wrapper if reader is fast enough; partitioning | Shared reader can cause duplicate or skipped items |
| Slow writer on 6.1.x | **Does not solve bottleneck** | Local chunking or partitioning | Multi-threaded step writer remains sequential |
| Need to process an entire chunk in its own transaction on 6.1.x | **Not a natural fit** | Local chunking with a delegate managing transactions | Worker-thread processors do not inherit the chunk transaction |
| Data can be split into independent key/file ranges | **Usable**, though not the default preference | Local/remote partitioning | Clearer per-partition scope and checkpoints |
| Two independent ETL branches, each a separate step | **Unnecessary** | Parallel steps | Separate work at the flow level instead of adding concurrency inside one step |
| Single JVM out of resources, need additional machines | **Insufficient** | Remote partitioning / remote chunking | Multi-threaded step only utilizes resources of a single JVM |
| Requires output ordering or side effects depending on previous items | **Usually unsuitable** | Sequential, locally ordered partitions + sort/merge step | Concurrency breaks ordering and cross-item state assumptions |
| Current step meets SLA and runs reliably | **Not needed yet** | Keep sequential, monitor metrics | Avoid adding complexity without proven benefit |

**Three early-elimination questions:**

1. **Is the bottleneck inside the part that will actually run in parallel?** If not, do not choose it just because the step processes many items.
2. **Can the same item run multiple times and multiple items run concurrently while still producing correct results?** If not, fix thread safety and idempotency first.
3. **Can shared resources handle the new concurrency?** If downstream is already saturated, rate limiting matters more than adding workers.

## 5. Comparing Scaling Approaches by Work Boundary

A sound decision starts by choosing **which unit can execute independently**: item, chunk, partition, step, or whole process.

| Scaling approach | Parallel execution unit | Infrastructure | Pros | Trade-offs |
| --- | --- | --- | --- | --- |
| **Multi-threaded step (5.2.x)** | Chunks within one step | Single JVM + executor | Minimal code changes, no data partitioning needed | Shared reader/writer/processor must be audited; transaction/resource contention |
| **Multi-threaded step (6.1.x)** | Processor invocations | Single JVM + executor | Ideal when processor is the slow stage while keeping reader/writer simple | Reader/writer remain sequential; processor worker threads do not inherit chunk transaction |
| **Parallel steps** | Multiple independent steps/flows | Single JVM + executor | Reflects distinct tasks, clear job structure | Does not automatically split one large step into parts |
| **Local chunking (6.0+)** | Chunks dispatched to a delegate across threads | Single JVM + executor | Can offload full chunk processing to worker threads | Delegate owns transaction/fault tolerance; must verify executor lifecycle |
| **Local partitioning** | `StepExecution` per partition | Single JVM + `TaskExecutorPartitionHandler` | Clear data boundaries, context, and checkpoints per partition | Requires an accurate `Partitioner`, avoiding overlapping data ranges |
| **Remote partitioning** | `StepExecution` per partition across processes | Broker/channel + shared repository + workers | Easy to add machines; each worker reads/writes its assigned range | Adds orchestration, messaging, observability, versioning, and distributed ops |
| **Remote chunking** | Chunks sent from manager to remote workers | Broker + workers + reply/commit design | Useful when manager reads fast and workers handle heavy processing/writing | Manager can bottleneck on reader; messages carry data; complex delivery/idempotency |

Do not adopt remote chunking just to run across multiple machines: if the **reader** is already the bottleneck, the single manager remains the limit. Conversely, if data has clear partition boundaries and each worker can query independently, **remote partitioning** usually distributes read capacity more cleanly. Both still require evaluating message delivery guarantees, retry/restart behavior, and side effects.

## 6. Pilot Configuration for Spring Batch 5.2.x

The example below configures a step with a chunk size of 100 and attaches a bounded-thread executor. This is an **illustrative configuration skeleton for 5.2.x**; it assumes reader, processor, writer, `JobRepository`, and transaction manager beans already exist.

```java
@Bean
public ThreadPoolTaskExecutor batchTaskExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(4);
    executor.setQueueCapacity(8);
    executor.setThreadNamePrefix("batch-chunk-");
    executor.initialize();
    return executor;
}

@Bean
public Step importStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        ItemReader<InputRow> reader,
        ItemProcessor<InputRow, OutputRow> processor,
        ItemWriter<OutputRow> writer,
        @Qualifier("batchTaskExecutor") TaskExecutor taskExecutor) {

    return new StepBuilder("importStep", jobRepository)
            .<InputRow, OutputRow>chunk(100, transactionManager)
            .reader(reader)
            .processor(processor)
            .writer(writer)
            .taskExecutor(taskExecutor)
            .build();
}
```

`InputRow`/`OutputRow` represent domain models; Spring class imports are omitted. You should review the **default `throttleLimit` and `RepeatOperations` mechanism** in 5.2.x: the documentation notes that `throttleLimit` has been deprecated since 5.0 and suggests using `StepBuilder#stepOperations` with a custom `RepeatOperations` backed by a bounded-queue executor when replacing the default throttling mechanism. Simply setting `setQueueCapacity(8)` does not mean Spring Batch itself will safely handle every queue-full scenario. You must test rejection/timeout/failure, cancellation, and restart.

### Conditions for the 5.2.x Example to Be Correct

- Check the Javadoc and concurrency behavior of the **reader, processor, writer, listeners**, and shared dependencies. Many stateful readers/writers are not suitable for direct concurrent calls from multiple threads.
- If an `ItemReader` is not thread-safe, you can consider `SynchronizedItemStreamReader` or synchronizing `read()`; however, synchronization can turn the reader into a bottleneck and **does not automatically guarantee safe restart** if read/commit order changes.
- Do not rely on item or chunk ordering during concurrent execution. If the business logic requires ordering, define how output is constructed or reassembled by key.
- Size the pool within the limits of DB connections, I/O, API quotas, and memory. Multiple chunks may be processing or rolling back simultaneously.
- After increasing thread counts, test mid-chunk failures, retry/skip, and restart, and reconcile the **committed dataset**, rather than checking only that the job ended with `COMPLETED`.

## 7. Pilot Configuration for Spring Batch 6.1.x

According to the 6.1.x documentation, `TaskExecutor` supports invoking `ItemProcessor` on worker threads; reader/writer still execute on the main thread. The configuration below changes the transaction API compared to 5.2.x:

```java
@Bean
public Step transformStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        ItemReader<InputRow> reader,
        ItemProcessor<InputRow, OutputRow> processor,
        ItemWriter<OutputRow> writer,
        @Qualifier("batchTaskExecutor") TaskExecutor taskExecutor) {

    return new StepBuilder("transformStep", jobRepository)
            .<InputRow, OutputRow>chunk(100)
            .transactionManager(transactionManager)
            .reader(reader)
            .processor(processor)
            .writer(writer)
            .taskExecutor(taskExecutor)
            .build();
}
```

`batchTaskExecutor` can reuse the bounded pool bean defined in the 5.2.x example; the processor invocation and result-handling mechanics differ from 5.2.x. Because transactions are thread-bound, **processor worker threads are not inside the main thread's chunk transaction**. Therefore:

- Ideally, the processor performs **side-effect-free** validation, computation, or transformation; inputs and dependencies must be safe for concurrent invocation.
- If the processor opens its own transaction or calls external services, clearly distinguish commit timing from error retry points; prevent duplicate writes using an appropriate idempotency key, unique constraint, or outbox.
- Do not expect `TransactionSynchronizationManager` or `@Transactional(propagation = MANDATORY)` inside the processor to pick up the main thread's transaction.
- If the reader or writer is the bottleneck, pick a different approach. Do not assume 8 processor threads equal 8 writers.
- API changes or framework upgrades must be verified with integration tests; do not simply rerun a benchmark and assume the old semantics still hold.

**Stateless processor example** for both versions:

```java
record RawOrder(long id, BigDecimal gross, BigDecimal discount) {}
record NetOrder(long id, BigDecimal net) {}

public final class NetOrderProcessor
        implements ItemProcessor<RawOrder, NetOrder> {

    @Override
    public NetOrder process(RawOrder item) {
        BigDecimal net = item.gross().subtract(item.discount());
        if (net.signum() < 0) {
            throw new IllegalArgumentException("Invalid discount: " + item.id());
        }
        return new NetOrder(item.id(), net);
    }
}
```

`BigDecimal` is immutable, `net` is a local variable, and each call produces a new result instance. This is an easy case to parallelize **at the processor level**; however, overall job correctness still depends on the reader/writer, transactions, and data source. `@StepScope` **does not by default create a separate processor instance per worker thread** within the same `StepExecution`.

## 8. Resource Budgeting and Backpressure Before Increasing Concurrency

Do not pick a thread count by dividing the record count by an arbitrary constant. Budget for **shared** resources, including concurrent jobs and online applications sharing the same infrastructure.

| Resource | Questions to answer | Risk when exceeding limits |
| --- | --- | --- |
| CPU/cores | Is the processor CPU-bound? How many physical cores remain after OS and other services? | High context switching, CPU saturation, increased GC |
| DB connection pool | How many connections does each concurrent task hold, and for how long? | Pool wait, timeouts, long-held locks |
| API quota | What are the cluster-wide max requests/second and max concurrent requests? | `429`/`503`, retry storms |
| RAM | How much memory does each chunk and temporary item occupy, and how many chunks are in-flight? | Queue bloat, GC pressure, OOM |
| Writer/downstream | Can the DB absorb additional transaction/write contention? | Stagnant throughput, deadlocks/rollbacks |
| JobRepository | How do metadata/checkpoint write rates and step/chunk counts scale? | Metadata becomes a bottleneck |

**Budget example:** The DB can allocate at most 20 total connections to this workload group, other services must keep at least 8, and each chunk worker consumes at most 1 connection at a time. The DB-derived ceiling is roughly `20 − 8 = 12` concurrent workers **across all processes sharing that connection budget**, before subtracting metadata and miscellaneous connections. If the target API only tolerates 6 concurrent requests, the effective limit may be 6 or lower. This is an initial input for measurement, not a hard number to apply blindly.

Whenever you increase threads, measure **submitted work, queued work, and committed work**. A pool of 4 workers with a queue of 8 only bounds executor capacity; it does not automatically establish safe backpressure between the reader/step and the producer. When the queue is full, you must explicitly define whether to wait, reject, or fail in a restartable way; never swallow errors and drop items. With remote chunking/partitioning, analogous boundaries live in broker queues, prefetch settings, consumer concurrency, and the manager's dispatch rate.

## 9. Thread Safety, Retry, and Restart Are Prerequisites for Approval

Increasing concurrency changes execution schedules; bugs hidden in a sequential step can surface under real load.

| Area | Verification questions |
| --- | --- |
| `ItemProcessor` | Are there `currentItem` fields, non-atomic counters, mutable formatters/caches, a shared `EntityManager`, or non-idempotent side effects? |
| `ItemReader` (especially 5.2.x) | Can cursor/paging/checkpoint withstand concurrent calls and rollbacks? Could items be skipped or read twice? |
| `ItemWriter` (especially 5.2.x) | Is shared buffer/batch state safe? Do concurrent updates cause lost updates, deadlocks, or wrong write ordering? |
| Transaction | Which work runs inside a transaction and which does not, especially for processors on worker threads in 6.1.x? |
| Retry/skip | Can an item be passed to `process` again after an error/rollback? Would any side effect execute twice? |
| Restart | After a JVM crash, can reader context or partition progress be recovered without duplicate output? |
| Distributed side effects | Have DB unique constraints, idempotency keys, outbox patterns, or deduplication been tested under redelivery? |
| Ordering | Is global ordering required? If so, can it be placed in a verifiable sort/merge step? |

Example to avoid:

```java
public class UnsafeProcessor implements ItemProcessor<RawOrder, NetOrder> {
    private RawOrder current; // Shared mutable state

    @Override
    public NetOrder process(RawOrder item) {
        current = item;
        // Another thread can overwrite current before the next statement runs.
        return new NetOrder(current.id(), current.gross());
    }
}
```

With two items A and B, A's output may carry B's ID or gross amount. `volatile` does not make compound operations atomic. Moving item state into local variables and returning a new object is usually far cheaper than wrapping the entire `process()` method in `synchronized` (full synchronization eliminates processor parallelism).

**Rule:** A thread-safe processor **does not imply** a thread-safe step, and a thread-safe step **does not imply** retry/restart safety. If you need to retain business state across items, consider storing it in a transactional, properly locked mechanism or designing by partition instead of using a singleton field.

## 10. Experimental Process for Making the Decision

### Step 1 — Set Measurable Goals

For example: process 2 million records within 45 minutes; output exactly 2 million valid, deduplicated IDs; API error rate under 0.1%; DB connection wait p95 under 100 ms; do not increase online workload latency beyond budget. Correctness and reliability targets must be clear **before** comparing throughput.

### Step 2 — Run the Sequential Baseline

Record total duration, **successfully committed** items/second, read/process/write latency, CPU, heap/GC, DB pool utilization, locks, API quota usage, retries, skips, rollbacks, and `JobRepository` writes. Save dataset size, commit interval, machine specs, and framework version for reproducibility.

### Step 3 — Increase Concurrency in Controlled Steps

Test 2, 4, 8 workers or levels appropriate for the machine. Change only **one primary variable** at a time; keep the same dataset, chunk size, retry policy, warm-up, and quota. On 5.2.x, watch reader/writer contention; on 6.1.x, watch processor utilization and the sequential read/write bottleneck.

### Step 4 — Compare Using a Results Table

The table below uses **hypothetical numbers** to illustrate how to read results, not a Spring Batch benchmark:

| Processor threads | Job duration | Commit throughput | DB pool wait p95 | Retry | Interpretation |
| ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 60 min | 556 items/s | 4 ms | 0.01% | Baseline |
| 2 | 35 min | 952 items/s | 8 ms | 0.02% | Good speedup |
| 4 | 24 min | 1,389 items/s | 25 ms | 0.02% | Gains still clear |
| 8 | 23 min | 1,449 items/s | 160 ms | 0.30% | Near ceiling; contention and errors rise |

If the SLA is 30 minutes, 4 threads may be a better choice than 8: the duration difference is tiny, while pool wait and retries jump sharply. Never choose the highest configuration just because throughput was a few percent higher in a single run.

### Step 5 — Test Failure Conditions

- Deliberately fail a chunk in the writer, trigger processor retries, inject API timeouts, and restart the job; verify committed output by ID/value.
- Slow down the database or workers to confirm queues do not grow unbounded and the executor does not silently swallow rejections.
- Terminate the application mid-job and rerun using the proper `JobParameters` and restart procedure; verify idempotency.
- For partitioning, verify that partition boundaries do not overlap and `StepExecution`s recover accurately.
- Verify ordering if required by the business; **`BatchStatus.COMPLETED` alone does not prove output correctness**.

## 11. Four Concrete Decision Scenarios

### Scenario A: CPU-Heavy Data Normalization

A job reads 3 million records from a file; each item requires string normalization and hashing. Reader and writer are fast; the processor consumes about 85% CPU time on a single core, and the machine has 7 idle cores. Items are independent, and file output ordering is not required.

**Decision:** try a multi-threaded step first, especially on 6.1.x, because the parallelized stage is the processor itself. Keep the processor stateless, benchmark 2/4/8 threads, and measure commit throughput, CPU/GC, and output ordering if consumers impose constraints. If the writer becomes the bottleneck after adding workers, optimize the writer or switch models; do not keep cranking up processor threads.

### Scenario B: Database Import with a Slow Reader

A job reads a 50-million-row table using an unindexed query; reading takes 70% of total time, while processing is trivial. A manager suggests increasing processor threads from 4 to 32.

**Decision:** do not use a multi-threaded step to address this problem. On 6.1.x, reading stays sequential; on 5.2.x, a shared reader/cursor can cause contention or concurrency bugs. Prioritize reviewing the execution plan, indexes, paging, key-based partitioning, and data snapshots first. If the table can be split into independent ID ranges, local partitioning usually provides cleaner read and checkpoint boundaries.

### Scenario C: 12 Workers Calling an API with a 100 req/s Quota

Each item calls a third-party API; 4 workers already approach 100 requests/second and occasionally receive `429`. Someone proposes using 24 threads to clear the backlog.

**Decision:** the dispatch rate has already hit the quota, so increasing concurrency will likely trigger a retry storm. Add a rate limiter/backpressure across **all JVMs sharing the quota**, concurrency bounds, timeouts, and retry backoff. Optimize with batch APIs or caching if appropriate; only scale workers after verifying the API or quota policy allows it. Even if `ItemProcessor` is thread-safe, side effects during retries must still be idempotent.

### Scenario D: Concurrent Writes Across Partitioned Data

A job generates reports for 24 regions; each region has an independent key set and a partitioned destination table. The bottleneck is in write/commit, while the processor is lightweight.

**Decision:** prefer **partitioning** by region (local when a single JVM has capacity, remote when more machines are needed) and control locks and connections. On 6.1.x, a multi-threaded step only increases processor concurrency and does not directly address the writer. Even on 5.2.x, you must prove the writer is thread-safe and the database tolerates concurrent writes before comparing options.

## 12. Quick Decision Flowchart

```mermaid
flowchart TD
    A[Job misses SLA] --> B{Measured bottleneck<br/>and baseline?}
    B -- No --> M[Measure read / process / write / pool / retry]
    M --> B
    B -- Yes --> C{Independent<br/>flows/Steps?}
    C -- Yes --> PS[Parallel Steps]
    C -- No --> D{Data splittable into<br/>independent partitions?}
    D -- Yes --> E{Single JVM has enough<br/>CPU / RAM / DB?}
    E -- Yes --> LP[Local Partitioning]
    E -- No --> RP[Remote Partitioning]
    D -- No --> F{Bottleneck inside<br/>parallelizable part?}
    F -- No --> O[Optimize read/write, I/O, DB, or API]
    F -- Yes --> G{Thread-safe and<br/>retry/restart-safe?}
    G -- No --> H[Redesign state / idempotency]
    H --> G
    G -- Yes --> I{Spare resources and<br/>concurrency bounds?}
    I -- No --> J[Shed load, backpressure, optimize bottleneck]
    I -- Yes --> K[Test multi-threaded Step per version]
    K --> L[Benchmark + failure/restart tests]
```

This diagram is a starting point, not a rigid rule: partitioning can still fit even when items are independent and the processor is heavy; local chunking fits better than a 6.x multi-threaded step if you need to execute an **entire chunk** inside a delegate's transaction. When you need to offload processing to other machines while a single manager reads fast, remote chunking is also a candidate. The decision must weigh infrastructure complexity, operational cost, and data consistency requirements.

## 13. Pre-Approval Checklist for Multi-Threaded Step

- [ ] Confirmed Spring Batch **5.2.x, 6.1.x, or specific version** and its actual concurrency mechanics.
- [ ] Sequential baseline misses SLA; bottleneck lies in the part that can be parallelized.
- [ ] Each item is independent or has provable synchronization/ordering; does not rely on arbitrary completion order.
- [ ] Processor and dependencies are thread-safe; on 5.2.x, reader/writer/listeners have also been thoroughly audited.
- [ ] On 6.1.x, reviewed processor transaction boundaries on worker threads.
- [ ] CPU, DB connection pool, API quota, RAM, broker, and JobRepository have remaining resource budget.
- [ ] Bounded active tasks, bounded queue, and defined policy when full.
- [ ] Retry/skip/rollback/restart tested by reconciling committed data by key, not only job status.
- [ ] Benchmarked across multiple thread counts and chose a level meeting SLA with headroom for other workloads.
- [ ] Compared against parallel steps, partitioning, local chunking, and remote chunking before finalizing the architecture.

**Selection principle:** use a multi-threaded step when it parallelizes **the exact slow stage** on spare resources, with verified correctness and restartability. If the bottleneck sits in a stage that stays sequential, data already has clear partition boundaries, or you need more machines, another model will likely solve the problem better.

## Official References

- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): chunk-level multi-threaded step, concurrency requirements for reader/writer, deprecated `throttleLimit`, and partitioning models.
- [Spring Batch 6.1 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): multi-threaded processor, sequential reader/writer, thread-bound transactions, local chunking, and scaling strategies.
- [Spring Batch — Chunk-oriented Processing](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing.html): chunks, reader/processor/writer, and write boundaries.
- [Spring Batch — Configuring Skip Logic](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/configuring-skip.html): retry/skip on read, process, or write failures and processor re-invocation.
