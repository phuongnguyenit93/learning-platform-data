# Complexity of Parallel Models in Spring Batch

## Lesson Objectives

Scaling Spring Batch for large data volumes is not merely increasing the number of threads or workers. Every parallel model introduces new work into the system: data splitting, state synchronization, contention control, error handling, restarts, and operating multiple components. If you only look at speed during a happy-path run, an architecture that seems faster may turn out to be more expensive and harder to recover.

This lesson belongs to the **Scaling Overview** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. Its scope focuses on **the complexity of parallel models** in Spring Batch: multi-threaded steps, parallel steps, local partitioning, remote chunking, and remote partitioning. The emphasis is evaluating the trade-offs among **performance, data correctness, thread safety, retry/restart, and operations** against real infrastructure resources.

After this lesson, you will be able to:

- Explain why parallelism reduces runtime under certain conditions while increasing coordination overhead and failure states.
- Distinguish computational complexity from deployment, data-splitting, transactional, recovery, and observability complexity.
- Compare Spring Batch parallel models without assuming distributed models are always better.
- Estimate speedup limits using Amdahl's Law, critical path, shared bottlenecks, and coordination overhead.
- Make architectural choices from measurements of CPU, DB, I/O, locks, queues, retries, and SLA requirements.
- Design experiments proving that a model is both faster and behaves accurately under failure.

## 1. “Complexity” Has Multiple Dimensions

A sequential job has a predictable execution path: read, process, write, commit, and continue. When parallelizing, multiple items may be processed simultaneously; however, the outcome depends on how threads/workers interact with data and infrastructure.

Never use a single “complexity” score to evaluate models. Distinguish at least six dimensions:

| Dimension | Question to Answer | Example |
| --- | --- | --- |
| **Computational** | How do total work and the longest execution path change? | CPU per item; remaining sequential steps |
| **Coordination** | Who splits, dispatches, and collects results? | `TaskExecutor`; `Partitioner`; broker |
| **Data/State** | Does each worker own an isolated data slice? | Shared reader, ID range, checkpoint |
| **Concurrency** | Which operations contend for shared resources? | Connection pool, indexes, locks, heap |
| **Failure and recovery** | If a worker dies mid-chunk, who retries and could it duplicate writes? | Retries, restarts, idempotent writer |
| **Operations** | How many components must be deployed and diagnosed? | Multiple JVMs, queues, tracing, alerts |

For example: moving from a sequential step to a **multi-threaded step** may only add a `TaskExecutor` in configuration, yet if the `ItemReader` holds shared state, designing restarts can become far harder. Conversely, **partitioning** requires writing a `Partitioner` and managing multiple `StepExecution`s, yet clear data boundaries can make troubleshooting and recovery easier.

**Guiding rule:** increase complexity only when there is a measured bottleneck and enough benefit to offset the costs of deployment, failure handling, and operations.

## 2. Distinguishing Parallelism, Concurrency, and Distribution

Three related but distinct concepts:

- **Concurrency:** multiple units of work can be in progress and interleaved; does not necessarily use multiple CPU cores simultaneously.
- **Parallelism:** units of work genuinely execute at the same instant, such as across multiple CPU cores or workers.
- **Distribution:** units of work run across multiple processes/JVMs/machines and require mechanisms to communicate or share metadata across process boundaries.

**Multi-threaded steps** and **parallel steps** typically operate within one JVM: multiple threads still share a heap and OS process. **Local partitioning** also runs worker `StepExecution`s on threads within one JVM. **Remote partitioning** and **remote chunking** add process boundaries and network communication.

~~~mermaid
flowchart TB
    J[Spring Batch Job]
    J --> S[Single-process]
    J --> D[Multi-process]
    S --> T[Multi-threaded step]
    S --> F[Parallel steps]
    S --> L[Local partitioning]
    D --> C[Remote chunking]
    D --> R[Remote partitioning]
    T --> B1["Thread safety + chunk concurrency"]
    F --> B2["Dependencies between flows"]
    L --> B3["Data splitting + multiple StepExecutions"]
    C --> B4["Broker + data sent over network"]
    R --> B5["Broker/coordination + workers read directly"]
~~~

An application with four pods running **independent jobs** is also multi-process, yet that does not mean a single `JobInstance` is split four ways. To distribute a job, the architecture must define **who owns which slice of data**, **how state is persisted**, and **how worker failures are handled**.

## 3. Speedup Limits: Amdahl's Law and Critical Path

### 3.1. Amdahl's Law

If fraction \(s\) of total runtime is strictly sequential and the remainder can be perfectly parallelized across \(p\) processing units, the speedup bound is:

\[
S(p) \leq \frac{1}{s + \frac{1-s}{p}}
\]

Hypothetical example assuming **20% of job runtime must stay sequential**:

| Processing Units \(p\) | Ideal Max Speedup | Notes |
| ---: | ---: | --- |
| 1 | 1.00× | Baseline |
| 2 | 1.67× | Cannot reach 2× |
| 4 | 2.50× | Cannot reach 4× |
| 8 | 3.33× | Diminishing marginal returns |
| 16 | 4.00× | Many more units for minor gain |
| Approaches infinity | 5.00× | Capped by the 20% sequential portion |

The formula **excludes** brokers, serialization, DB contention, GC, and rollbacks; real-world speedup is usually lower. Nor does it guarantee adding workers always increases speed: systems can slow down under heavy contention.

The sequential fraction is not only single-threaded Java code. It can also be a central reader, a final aggregation step, mandatory status updates, or a shared resource allowing only limited concurrent transactions.

### 3.2. Total Work and Longest Path

With multiple flows or partitions, distinguish:

- **Total work:** total computation, I/O, and transactions across all work units.
- **Critical path:** the longest chain of dependent work, setting the lower bound on completion time.
- **Coordination overhead:** time spent splitting work, starting workers, sending messages, updating metadata, and aggregating.
- **Contention/recovery:** time spent waiting on shared resources and re-executing after failures.

A useful qualitative design model:

\[
T_{\mathrm{job}}
\approx T_{\mathrm{setup}}
+ T_{\mathrm{critical}}
+ T_{\mathrm{coordination}}
+ T_{\mathrm{contention}}
+ T_{\mathrm{recovery}}
\]

This is a qualitative model, **not an exact prediction formula**: components can overlap in time and depend on data distribution. Its goal is forcing designers to account for costs beyond single-item processing time.

### 3.3. Shared Resource Bottlenecks

If a job has read, process, and write stages, sustainable throughput cannot exceed the capacity of the slowest stage, once expressed in equivalent items/second:

\[
R_{\mathrm{end-to-end}} \leq
\min(R_{\mathrm{read}},\,R_{\mathrm{process}},\,R_{\mathrm{write}},\,R_{\mathrm{transport}})
\]

In models without a broker, drop the transport limit from the comparison. The formula assumes 1:1 flow across stages; if the processor filters or fans out items, normalize flow rates before comparing.

For example, if the source reads at most 15,000 items/s, workers process 40,000 items/s, yet the target DB writes at most 12,000 items/s: adding compute workers will not push end-to-end throughput past **12,000 items/s** without improving the write stage.

## 4. Baseline: One Sequential Step

A **single-threaded chunk-oriented step** is usually the right starting point because data paths, execution order, and checkpoints are easier to inspect:

~~~mermaid
flowchart LR
    A[Read] --> B[Process]
    B --> C[Write]
    C --> D[Commit]
    D -. "Next chunk" .-> A
~~~

Its strengths are minimal shared concurrent state, simple configuration, and straightforward root-cause analysis. Its drawback is that a single thread may leave multiple CPU cores or I/O wait time unexploited.

A baseline must have metrics: **item counts, job/step duration, throughput, CPU, heap/GC, query latency, write latency, connection waits, and rollbacks**. If CPU is only 10% while the DB is heavily locked, adding threads may worsen the problem.

Do not treat “the job has millions of rows” as an automatic reason to move to a distributed model. The decision must rest on **work-splitting feasibility and the actual bottleneck**.

## 5. Multi-Threaded Step: Fewer Moving Parts, Harder State

A multi-threaded step uses a `TaskExecutor` to run multiple chunks of the same step across threads. This parallelization model stays relatively close to the sequential architecture because it keeps one process/JVM and existing job infrastructure.

~~~mermaid
flowchart TB
    S[Multi-threaded Step] --> T1["Thread 1: chunk A"]
    S --> T2["Thread 2: chunk B"]
    S --> T3["Thread 3: chunk C"]
    T1 --> DB[(Database)]
    T2 --> DB
    T3 --> DB
~~~

### Added Costs

**Thread safety:** if the reader holds mutable cursors, file positions, counters, or buffers, multiple threads can read duplicates or skip items. `ItemProcessor` and `ItemWriter` must also be audited if they share state. Never assume every Spring Batch `ItemReader` is thread-safe.

**Ordering:** chunks may finish out of read order. If business rules require strict global ordering or ordered writes across records, redesign or keep appropriate sequential processing.

**Transactions:** concurrent chunks may use separate transactions/connections; the DB must handle the higher number of active transactions. Size the `TaskExecutor` and connection pool together.

**Restart:** synchronizing `read()` calls does not automatically guarantee accurate checkpoints when chunks finish out of order. You must test process kills, rollbacks, and restarts on realistic data.

### Illustrative Spring Batch 5.x Configuration

~~~java
@Bean
public TaskExecutor batchExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(4);
    executor.setQueueCapacity(8);
    executor.setThreadNamePrefix("batch-");
    executor.initialize();
    return executor;
}

@Bean
public Step concurrentStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        ItemReader<InputRow> reader,
        ItemProcessor<InputRow, OutputRow> processor,
        ItemWriter<OutputRow> writer,
        @Qualifier("batchExecutor") TaskExecutor batchExecutor) {

    return new StepBuilder("concurrentStep", jobRepository)
            .<InputRow, OutputRow>chunk(250, transactionManager)
            .reader(reader)
            .processor(processor)
            .writer(writer)
            .taskExecutor(batchExecutor)
            .build();
}
~~~

This example assumes `InputRow`, `OutputRow`, and the required beans and imports are declared; **reader/processor/writer must be verified as thread-safe before use**. APIs, concurrency limit options, and configuration methods may differ across Spring Batch versions.

**When to choose:** chunks are independent, shared components are thread-safe, CPU/I/O headroom exists, and one JVM has sufficient resources.

**When to avoid:** reader holds state that is hard to synchronize, strict ordering is mandatory, strict restart requirements exist, or the DB is already saturated.

## 6. Parallel Steps: Easy When Flows Are Independent, Hard When Dependent

Parallel steps run **independent flows/steps** concurrently, typically via split flows and a `TaskExecutor` inside one JVM. Unlike a multi-threaded step, this model does not necessarily split one dataset into concurrent chunks; it exploits independence across **business branches**.

Example:

~~~mermaid
flowchart TB
    J[Job start] --> A[Split]
    A --> S1[Flow 1: compute sales report]
    A --> S2[Flow 2: compute inventory report]
    S1 --> C[Continue when branches meet completion condition]
    S2 --> C
    C --> E[Final output export step]
~~~

### Complexity from Dependency Graphs

If two flows read separate tables and write to separate destinations, complexity is relatively low. If flow A feeds staging data to flow B, running them concurrently can cause race conditions or missing data. If both write to the same summary table, unique keys, isolation levels, and transactions still require careful control.

Ideal duration of two independent branches:

\[
T_{\mathrm{parallel\ flows}}
\approx \max(T_A, T_B) + T_{\mathrm{join}} + T_{\mathrm{overhead}}
\]

Compared to sequential execution of roughly \(T_A + T_B\), potential savings are bounded by the longer branch and shared resources. If one branch takes 40 minutes and the other 2 minutes, running them in parallel will not eliminate the 40-minute branch.

**When to choose:** a job has independent business branches, branch count is modest, and each step manages its own inputs and checkpoints cleanly.

**What to avoid:** creating dozens of tiny flows solely to spawn threads; graph configuration and dependency overhead may outweigh benefits. Branches must terminate under proper flow conditions before downstream aggregation runs.

## 7. Local Partitioning: More Coordination, Less Shared State

Partitioning splits a **worker step** into multiple independent data slices. A manager creates partition names and an `ExecutionContext` for each slice; worker `StepExecution`s execute the same step definition while receiving separate inputs. In **local partitioning**, workers run on threads within the same JVM.

~~~mermaid
flowchart TB
    M[Manager Step] --> P[Partitioner]
    P --> A["partition-0<br/>ID [1, 1001)"]
    P --> B["partition-1<br/>ID [1001, 2001)"]
    P --> C["partition-2<br/>ID [2001, 3001)"]
    A --> W1[Worker StepExecution 0]
    B --> W2[Worker StepExecution 1]
    C --> W3[Worker StepExecution 2]
    W1 --> DB[(Source and destination)]
    W2 --> DB
    W3 --> DB
~~~

### New Complexity Introduced

1. **Boundary definition:** each item must fall into exactly one partition, avoiding both overlaps and gaps.
2. **Load balancing:** equal ID spans do not guarantee equal record counts; one heavy partition can drag out the entire job.
3. **Stable identifiers:** partition names, bounds, and high-watermarks must stay consistent across restarts of the same `JobInstance`.
4. **Metadata:** the manager and each worker `StepExecution` require separate state and checkpoints in `JobRepository`.
5. **Resources:** multiple readers querying the DB concurrently can increase connections, I/O, and lock contention.

### Condensed Partitioner Example

~~~java
@Bean
public Partitioner rangePartitioner() {
    return gridSize -> {
        Map<String, ExecutionContext> partitions = new LinkedHashMap<>();

        long minInclusive = 1L;
        long maxExclusive = 1_000_001L;
        long total = maxExclusive - minInclusive;
        int count = Math.max(1, gridSize);
        long width = (total + count - 1L) / count;

        for (int index = 0; index < count; index++) {
            long from = minInclusive + index * width;
            if (from >= maxExclusive) {
                break;
            }
            long to = Math.min(from + width, maxExclusive);

            ExecutionContext input = new ExecutionContext();
            input.putLong("minIdInclusive", from);
            input.putLong("maxIdExclusive", to);
            partitions.put("part-" + index, input);
        }
        return partitions;
    };
}
~~~

Illustrative example following common Spring Batch 5.x API style, assuming standard Java and Spring Batch imports. The worker reader must read `minIdInclusive`/`maxIdExclusive` via **@StepScope** and apply the filter predicate; merely creating a `Partitioner` does not split data automatically. In production systems, bounds must be locked stably for the run rather than recomputing a changing `MAX(id)` on restart.

Local partitioning generally has **higher implementation overhead than a multi-threaded step**, yet makes data behavior easier to reason about when each partition has an isolated reader. Manager and workers still share the blast radius if the JVM crashes.

### Grid Size Does Not Equal Concurrent Worker Count

**Grid size** influences how many partitions are generated; actual concurrency depends on the `TaskExecutor`, `PartitionHandler`, and deployment settings. Having **more partitions than threads** lets idle threads pick up remaining slices, though too many tiny partitions inflate metadata creation and management overhead.

## 8. Remote Chunking: Complexity in Data Transport

In **remote chunking**, the manager typically performs **reading** and builds chunks; networked workers receive item chunks to **process/write** and return replies. This works well when processing/writing is easily distributed and a central reader is fast enough.

~~~mermaid
flowchart LR
    DB[(Source)] --> M["Manager JVM<br/>read + build chunks"]
    M --> Q[[Message middleware]]
    Q --> W1["Worker JVM 1<br/>process/write"]
    Q --> W2["Worker JVM 2<br/>process/write"]
    Q --> W3["Worker JVM 3<br/>process/write"]
    W1 --> T[(Destination)]
    W2 --> T
    W3 --> T
    W1 -. "result" .-> M
    W2 -. "result" .-> M
    W3 -. "result" .-> M
~~~

### Added Layers of Complexity

- **Serialization and payloads:** items/chunks must share compatible formats between manager and workers; large payloads strain network, memory, and broker capacity.
- **Broker and queues:** monitor queue depth, message age, retries, timeouts, dead-letter queues, and broker outage recovery.
- **Idempotency:** a worker may commit successfully while its reply is lost; redelivering that work can repeat side effects unless the writer prevents duplicates.
- **Compatibility:** if manager and workers run mismatched DTO versions or protocols, messages can fail deserialization.
- **Manager bottleneck:** no matter how many workers you add, one manager process still reads and dispatches every item; reader/transport speed caps throughput.

In terms of complexity, scaling workers from 4 to 8 is relatively convenient **if** the broker and target DB still have headroom. However, operations must prepare for message backlogs, worker disconnects, and mismatches between DB commits and broker acks.

**When to choose:** items are small enough to ship over a broker, reading is not the bottleneck, and processing/writing consumes significant CPU or I/O while being safe to retry.

**When to avoid:** the source read is huge/slow, items carry heavy network payloads, or cross-DB-and-broker consistency is needed without a solid idempotency design.

## 9. Remote Partitioning: Complexity in Range Splitting and Distributed Metadata

In **remote partitioning**, the manager divides data via `ExecutionContext`s and coordinates worker JVMs to read, process, and write their own slices. Unlike remote chunking, the manager does not read and transmit every item via messages.

~~~mermaid
flowchart TB
    M["Manager JVM<br/>Partitioner"] --> Q[[Partition coordination]]
    Q --> W1["Worker JVM 1<br/>range A"]
    Q --> W2["Worker JVM 2<br/>range B"]
    Q --> W3["Worker JVM 3<br/>range C"]
    W1 --> DB[(Source / destination)]
    W2 --> DB
    W3 --> DB
    R[(Persistent JobRepository)] --- M
    R --- W1
    R --- W2
    R --- W3
~~~

### Complexity to Manage

**Correct work splitting:** partition names and source bounds must remain stable; verify zero overlaps, zero gaps, and balanced slices. Workers read directly, which can raise aggregate load on the source DB.

**Distributed coordination:** you need a mechanism for the manager to dispatch execution requests and for workers to pick up the right `StepExecution`, update status, and reply. Depending on your stack, Spring Batch Integration with messaging/partition handlers can be used; verify version-compatible configuration.

**Metadata and restarts:** a persistent, accessible `JobRepository` tracks `StepExecution`s and `ExecutionContext`s. Workers dying mid-chunk require detection, timeout, and safe retry/restart policies.

**Deployment:** manager and workers may deploy separate packages/configs; keep step names, serializers, context keys, transactions, and security policies aligned.

**Capacity planning:** every worker opens connections, allocates heap, queries indexes, and writes to the target. Scaling out CPU will not help if the DB and network are already saturated.

Because the manager sends **work descriptors** rather than full item payloads, remote partitioning is attractive when datasets split cleanly by ID, date, tenant, or shard. However, if boundaries are unstable, records migrate between slices mid-run, or workers contend on the same target table, correctness gets substantially harder.

## 10. Comparing Complexity Across Models

The table below is a **relative qualitative assessment**, assuming a large-data chunk-oriented job, shared DB infrastructure, and restart requirements. “Low”, “medium”, and “high” are not absolute scores; actual complexity shifts with data traits and system design.

| Model | Data Splitting | Concurrency / State | Coordination & Deployment | Failure Handling / Restart | Typical Bottlenecks |
| --- | --- | --- | --- | --- | --- |
| **One sequential step** | Low | Low | Low | Usually easiest | Single thread, I/O |
| **Multi-threaded step** | Minimal built-in data isolation | **High** if sharing mutable reader | Low–medium | Harder with out-of-order commits | Thread safety, DB |
| **Parallel steps** | Low if flows independent; high if dependent | Medium | Medium | Per flow and join condition | Critical path, shared resources |
| **Local partitioning** | **Medium–high**: needs accurate boundaries | Medium with isolated readers | Medium | Per partition/`StepExecution` | Single JVM, DB |
| **Remote chunking** | Manager keeps reading items | Medium at workers | **High**: broker, payloads, workers | **High**: delivery, retries, idempotency | Manager, broker, target DB |
| **Remote partitioning** | **High**: accurate, stable partitions | Medium per worker | **High**: manager, workers, repository | **High**: metadata and worker disconnects | Source/destination, coordination |

Models cannot be ranked into a single fixed “better” hierarchy. For instance:

- For three completely independent reports, **parallel steps** can be simpler than writing partitioning.
- For a large table with clean ID keys, **local partitioning** can be easier to verify for correctness than a multi-threaded step sharing a cursor.
- For massive datasets where a central reader is slow, **remote partitioning** usually makes more sense than remote chunking.
- When one JVM still has spare CPU and the DB is already saturated, you should **not** move to remote partitioning just to add more workers.

### Complexity Growth by Architecture

~~~mermaid
flowchart LR
    A["Sequential step<br/>baseline"] --> B["Multi-threaded step<br/>state/thread safety"]
    A --> C["Parallel steps<br/>flow dependencies"]
    B --> D["Local partitioning<br/>range + metadata"]
    C --> D
    D --> E["Remote partitioning<br/>network + worker lifecycle"]
    A --> F["Remote chunking<br/>broker + payload"]
~~~

Arrows show **possible scaling directions to consider**, not mandatory steps. You can jump straight from the baseline to whichever model fits the problem; there is no need to implement every intermediate tier.

## 11. Hidden Sources of Complexity Often Overlooked

### 11.1. Shared Mutable State

File cursors, writer buffers, mutable caches, processor counters, or non-thread-safe singletons can trigger rare bugs that surface only as concurrency rises. Audit thread safety at the **component and underlying resource level**, not just in `StepBuilder`.

With partitioning, use **@StepScope** for readers relying on `ExecutionContext` so each `StepExecution` gets its own instance. This reduces shared state, though it does not automatically make other beans or DB queries safe.

### 11.2. Data Changing While the Job Runs

Splitting by ID ranges only holds if the input definition is stable. If orders are inserted, updated, or moved across tenants while workers read, “every ID belongs to one range” is not enough to determine which records belong in the run.

You may need a high-watermark, snapshot transaction, cutoff timestamp, or change-handling policy. Those control values must stay consistent across restarts. Never re-query a fresh `MAX(id)` on each worker restart and silently shift the scope.

### 11.3. Contention at the Destination

Workers may read independent ranges yet still update the same summary row, index page, or batch key. Splitting data at the source does not guarantee zero contention at the destination.

For example, 10 partitions updating a single “daily revenue total” row serialize transactions on that DB row. Writing partition outputs independently and merging them in a controlled follow-up step is usually cleaner.

### 11.4. Idempotency and Redelivery

In distributed systems, this sequence can happen:

1. A worker receives a partition/chunk.
2. The worker writes data and commits successfully.
3. The worker dies before the manager receives confirmation.
4. The manager or orchestrator retries the work unit.

If the writer is not safe to repeat, data can be duplicated or double-counted. `JobRepository` manages execution state, yet does not turn side effects across separate resources into an “exactly-once” transaction.

Solutions depend on business rules: unique business keys, upserts, API idempotency keys, transactional outbox, or reconciliation jobs. **Retry and restart logic must be designed alongside write logic.**

### 11.5. Rapid Growth in Failure States

A sequential job focuses mostly on step status, exceptions, and checkpoints. With multiple JVMs, you add network, broker, worker, repository, and DB states. A worker **may still be processing** while the manager **waits for a reply**, or a message may be redelivered after a timeout.

Adding workers also multiplies concurrent transactions, connections, and log streams to correlate. Operational complexity can rise even if per-item processing logic stays unchanged.

## 12. Evaluating Through a Decision Matrix

To select a model, start with concrete questions:

| Question | If the Answer Is… | Direction to Consider |
| --- | --- | --- |
| Are multiple steps completely independent? | Yes | Parallel steps |
| Are items/chunks independent and components thread-safe? | Yes, and one JVM has headroom | Multi-threaded step |
| Can input be split by ID, date, tenant, or file? | Yes, with stable boundaries | Local/remote partitioning |
| Hit CPU/RAM limits on a single JVM? | Yes, after internal optimization | Remote partitioning or remote chunking |
| Manager reads source very fast, process/write is heavy? | Yes; network item shipping is viable | Remote chunking |
| Input is huge, and each worker can read the source? | Yes; DB tolerates the load | Remote partitioning |
| Target database is already saturated? | Yes | Optimize writes, SQL, connections/locks first |
| Source cannot be read concurrently safely? | Yes | Keep concurrency low or change source distribution |

### Illustrative Decision Tree

~~~mermaid
flowchart TD
    A[Measure sequential baseline] --> B{Which bottleneck?}
    B -->|DB or API| C["Optimize queries, batch writes,<br/>quotas, locks"]
    B -->|CPU/JVM| D{Work independent?}
    B -->|Multiple independent flows| E[Parallel steps]
    D -->|No| F["Redesign data boundaries<br/>or algorithms"]
    D -->|Yes| G{Single JVM has spare resources?}
    G -->|Yes, thread-safe components| H[Try multi-threaded step]
    G -->|Yes, clean range split| I[Try local partitioning]
    G -->|No| J{Workers can read source directly?}
    J -->|Yes| K[Remote partitioning]
    J -->|No; manager reads fast enough| L[Remote chunking]
    C --> M[Re-benchmark + fault injection]
    E --> M
    F --> M
    H --> M
    I --> M
    K --> M
    L --> M
~~~

This is a thinking framework, not an automated architecture selector. Verify ordering rules, consistency needs, deployment complexity, and your team's operational readiness before committing.

## 13. Real-World Problem: Processing 12 Million Transactions

A system processes **12 million transactions**, enriches customer details, and writes results to a data warehouse. The SLA is **15 minutes** after input data is finalized.

Minimum theoretical throughput to meet the SLA:

\[
R_{\mathrm{required}} = \frac{12,000,000}{15 \times 60}
\approx 13,333\ \mathrm{items/s}
\]

In practice, reserve headroom for startup, retries, aggregation steps, and load variance. Suppose the team measured these capacities (all **hypothetical numbers**):

| Stage | Measured Max Throughput | Meaning |
| --- | ---: | --- |
| Reading source DB via multiple independent queries | 17,000 items/s | Has headroom above SLA |
| Processing per worker JVM | 5,000 items/s | Scalable by adding workers |
| Writing target DB | 15,000 items/s | Shared job-wide limit |
| Broker for partition metadata | Adequate capacity in tests | Not a current bottleneck |

With **four workers**, theoretical aggregate processing capacity reaches 20,000 items/s, yet final throughput cannot exceed:

\[
\min(17,000,\ 4 \times 5,000,\ 15,000) =
15,000\ \mathrm{items/s}
\]

Even ideally, minimum runtime is about **800 seconds (13 minutes 20 seconds)** before overhead and errors. The 15-minute SLA has very slim margin. Scaling from four to eight workers cannot break past the 15,000 items/s write ceiling.

### Execution Roadmap

**Phase 1 — Baseline:** one sequential step hits only 5,500 items/s. Single-JVM CPU is high while the target DB has headroom. The team confirms stable ID-range reads are feasible.

**Phase 2 — Local partitioning:** test four partitions and four threads in one JVM. Throughput rises, yet CPU/RAM approach host limits; audit heap/GC and DB queries. Choosing partitioning gives each worker its own reader, checkpoint, and data slice.

**Phase 3 — Remote partitioning:** split workers into multiple JVMs while keeping the ID-based input contract. Test two and then four workers; throughput approaches the target DB's 15,000 items/s ceiling.

**Phase 4 — Optimize the new bottleneck:** improve write batching/indexes and write strategy. If the target DB reaches 18,000 items/s, the 17,000 items/s source read becomes the next bottleneck; theoretical max becomes 17,000 items/s, or **about 706 seconds (11 minutes 46 seconds)** before overhead.

**Phase 5 — Failure testing:** kill a worker mid-chunk, restart incomplete partitions, reconcile business keys, and measure total recovery time. Accept the architecture only if both normal runs and real failures meet reliability goals.

This scenario shows that the extra complexity of moving from local to remote partitioning only pays off when **JVM limits are genuine**. After that, the bottleneck shifts to the target DB; adding more workers will not help.

## 14. Benchmarking Properly to Judge Whether Complexity Pays Off

Speedups must be measured alongside cost and risk. At minimum, collect:

| Category | Metrics and Evidence |
| --- | --- |
| **Results** | Job elapsed time, read/write throughput, SLA met or missed |
| **Parallelism** | Active workers/threads, queue depth, incomplete partitions |
| **CPU/Memory** | Per-JVM/host CPU, heap usage, allocation, GC pauses |
| **Database** | Query latency, active connections, lock waits, deadlocks, transaction duration, write latency |
| **Coordination** | Broker lag, message age, dispatch/response latency, timeouts, metadata latency |
| **Correctness** | Unique business key count, missing/duplicate records, skips/retries/rollbacks |
| **Recovery** | Restart duration, reprocessed work volume, accurate resume behavior |
| **Cost** | CPU-hours, RAM, replica count, broker/DB capacity, operational effort |

### Testing Procedure

1. Run the **baseline** on representative data, saving configuration and results.
2. Optimize queries, readers, writers, commit intervals, and indexes before multiplying workers.
3. Hold the dataset fixed and change **one key variable at a time**: threads, partitions, or workers.
4. Test 1, 2, 4, 8 (only if infrastructure permits), measuring speedup and **parallel efficiency**.
5. Watch bottlenecks shift from CPU to DB, network, or broker.
6. Run fault injection: kill workers, drop connections, slow down DB, and inject bad data.
7. Reconcile business keys and verify restarts before deciding to keep a more complex architecture.

With \(p\) processing units and baseline throughput \(R_1\), you can track:

\[
\mathrm{Speedup}(p) = \frac{R_p}{R_1}, \qquad
\mathrm{Efficiency}(p) = \frac{\mathrm{Speedup}(p)}{p}
\]

These calculations are meaningful when comparing the same workload, units, and equivalent business output. Low efficiency may stem from sequential portions, contention, or overhead; never use it alone to declare a model “wrong.”

**Caution:** multiplying workers may cut total runtime while sharply raising resource use and cost. If 4 workers already meet the SLA and 8 workers are only 3% faster, weigh that marginal gain against higher operational cost and a larger failure surface.

## 15. Retry/Restart and Data Correctness Are Part of Complexity

Speed is worthless if a failure causes a job to drop or duplicate records.

### Responsibilities by Model

- **Multi-threaded step:** control shared reader/processor/writer state, chunk ordering, and checkpointing under out-of-order commits.
- **Parallel steps:** define flow dependencies, join conditions, and whether steps can rerun independently.
- **Local partitioning:** input partitions must be stable; each `StepExecution` has its own `ExecutionContext` and reader with zero data overlap.
- **Remote chunking:** manage message redelivery, worker commits with lost acks, and broker payloads/replies.
- **Remote partitioning:** manage partition ownership, `StepExecution` metadata, worker disconnects, and manager/worker version alignment.

### Scenario: Worker Dies After Commit

Suppose a worker writes a chunk successfully yet dies before reporting status to the manager. Depending on the coordination model, the work may be checked, retried, or re-executed. You need:

- **Idempotent writers** keyed by business key, e.g., using unique constraints/upserts where appropriate.
- **Stable input** across restarts (snapshots, high-watermarks, clear ID/tenant ranges).
- **Durable checkpoints**, proper `ItemStream` implementations, and an appropriately configured `JobRepository`.
- **Bounded retries** with classification of recoverable errors.
- **Reconciliation** of records and business keys after job completion, rather than trusting `COMPLETED` status alone.

For side effects over HTTP/email or systems outside DB transactions, use idempotency keys, outbox patterns, or specialized mechanisms. Never assume `JobRepository` and a message broker combine separate resources into an “exactly-once” transaction.

## 16. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| “Eight threads make the job eight times faster.” | Sequential portions, contention, overhead, and shared limits intervene; Amdahl gives only an ideal upper bound. |
| “Multi-process is always faster than single-process.” | If DB/broker/API is saturated, adding processes can slow execution down. |
| “Multi-threaded step has less code, so it is simplest.” | Mutable readers and out-of-order checkpoints can make correctness/restart harder than partitioning. |
| “Adding TaskExecutor means distributed.” | A `TaskExecutor` inside one JVM only adds local concurrency; distribution needs multiple processes and proper coordination. |
| “Multiple pods running a job auto-split data.” | You need partitioning or distinct `JobInstance`s and inputs; replicas do not automatically split source ranges. |
| “Remote chunking lets many workers read the DB.” | In the standard model, the manager reads and sends items/chunks; workers process/write. |
| “Remote partitioning is just scaling worker replicas.” | You must design the `Partitioner`, `ExecutionContext`, `StepExecution`, coordination protocol, and restarts. |
| “Non-overlapping source partitions mean no write contention.” | Workers may still update the same target key, table, or index page. |
| “Broker ack means zero risk of duplicate writes.” | Ack and DB commit may not be atomic; idempotency is still required. |
| “Partition count must equal worker count.” | You can create more partitions than workers for better load balancing, though too many partitions add overhead. |
| “Happy-path runtime is enough to choose an architecture.” | You must evaluate retries, restarts, correctness, SLAs, cost, and operations. |

## 17. Checklist Before Moving Up a Complexity Tier

- [ ] Baseline and bottleneck identified with real metrics.
- [ ] Independent work units that can run in parallel separated from strictly sequential parts.
- [ ] Reader, processor, writer, and all shared objects audited for thread safety.
- [ ] Clear, non-overlapping, restart-stable input boundaries defined if using partitioning.
- [ ] Chunk size, thread/worker count, and total connection pools balanced against DB limits.
- [ ] `JobRepository`, `StepExecution`/`ExecutionContext`, and checkpoints satisfy recovery requirements.
- [ ] Message transport, serialization, retries, timeouts, and idempotency verified if using distributed models.
- [ ] Logs/metrics include `JobExecution` ID, `StepExecution` ID, partition/chunk, and worker.
- [ ] Tested worker kills, rollbacks, disconnects, and restarts with output reconciliation.
- [ ] Measured throughput, elapsed time, speedup, resource cost, and SLA compliance before committing.

## 18. Self-Check Questions

**1. Why can a four-thread step be harder to restart than four partitions with separate readers?**

A multi-threaded step may share a mutable reader and commit chunks out of order, making checkpoints and rereads hard to reason about. Partitioning isolates inputs/`StepExecution`s along stable boundaries, letting each slice manage its own state. Still, partitioning requires sound data splitting and retry design.

**2. With 20% sequential time, why can't 16 workers guarantee 16x speedup?**

By Amdahl's Law, ideal speedup with 16 units is capped around 4x; real-world overhead and contention reduce actual gains even further.

**3. When are parallel steps more appropriate than partitioning?**

When a job has multiple independent business flows, each processing its own dataset or output. Partitioning fits better when splitting **a single step or one large dataset** into independent slices.

**4. How do remote chunking and remote partitioning differ in data transfer cost?**

Remote chunking ships items/chunks read by the manager over a broker, incurring payload cost and a central reader bottleneck. Remote partitioning ships work descriptors; workers read the source directly, reducing item transfer load at the cost of higher concurrent DB read pressure.

**5. Why does scaling from four to eight workers fail to increase throughput if the target DB has hit its limit?**

Because pipeline throughput cannot exceed the slowest stage. Adding workers only speeds up stages that are no longer the bottleneck, and can worsen lock and connection contention.

**6. Is a job reporting COMPLETED after retries enough to conclude data is accurate?**

No. Reconcile records/business keys, verify external side effects, confirm idempotency, and verify input stability across restarts.

**7. Should you pick a multi-process model as soon as data reaches 100 million rows?**

There is no universal row-count threshold across systems. Evaluate item size, required throughput, reader/writer behavior, measured bottlenecks, data partitionability, reliability, and operational cost.

---

**Key takeaway:** Parallel models in Spring Batch trade **runtime** for **coordination, state management, and failure-handling complexity**. Multi-threaded steps add concurrency within one step; parallel steps exploit independent flows; partitioning divides data into clear work slices; remote models scale across JVMs at the cost of networking and distributed operations. Choose the simplest model **measured and proven** to meet your workload's throughput, data correctness, and restart requirements.
