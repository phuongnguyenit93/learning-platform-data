# Single-Process and Multi-Process in Spring Batch

## Lesson Objectives

When data volume grows, the key decision is not just increasing the number of processing threads, but also **whether a job executes inside one process or is coordinated across multiple processes**. These two deployment models have very different resource limits, work-splitting strategies, recovery mechanisms, and operational costs.

After this lesson, you will be able to:

- Distinguish between thread, process, JVM, host, and worker in the context of Spring Batch.
- Identify single-process options: sequential processing, multi-threaded steps, parallel steps, and local partitioning.
- Explain how remote chunking and remote partitioning coordinate multiple processes.
- Choose the appropriate model based on the actual bottleneck, data partitionability, thread safety, and restart requirements.
- Design measurements, resource limits, and duplicate-write safeguards before scaling up.

## 1. Defining Boundaries: Thread, Process, and Host

**Single-process** means the executing components of a batch workload run within **a single operating system process**, typically one JVM hosting the Spring Batch application. That JVM may use one thread or many threads, but they share the same heap, classloader, and process lifecycle.

**Multi-process** means the workload is distributed or coordinated across **multiple independent processes**. In Java, each process is usually a separate JVM with its own heap, thread pools, and lifecycle. Processes may run on the same machine, across multiple machines, or in separate containers/pods. They require mechanisms for coordinating work, exchanging state, and handling cross-process failures.

Commonly confused setups:

| Case | Multiple Threads? | Multiple Processes? | Meaning for Spring Batch |
| --- | --- | --- | --- |
| One sequential step in one JVM | Not necessarily | No | Simplest baseline |
| One multi-threaded step with 8 threads in one JVM | Yes | No | Still single-process |
| Two flows running concurrently in the same JVM | Yes | No | Parallel steps are still single-process |
| One manager JVM and four worker JVMs | Possibly | Yes | Coordinated multi-process |
| Four JVMs independently launching four jobs | Possibly | Yes | Multiple processes, but **not necessarily** one distributed job |

**Terminology note:** “Multiple application instances” and “one distributed job” are not synonymous. If four instances launch a job with the same *identifying JobParameters*, they do not automatically split the data into 25% shares. Spring Batch uses `JobInstance` identity and `JobRepository` metadata to manage runs; work division must be designed into the job architecture, such as via partitioning.

### Key Components Involved

- **Job**: the batch business unit, consisting of one or more steps.
- **Step**: the unit of execution and checkpointing; in a chunk-oriented step, work typically follows read → process → write per chunk.
- **JobRepository**: stores metadata such as `JobInstance`, `JobExecution`, `StepExecution`, and `ExecutionContext` for tracking and restart support.
- **TaskExecutor**: executes work on threads; by itself, it does not make a system multi-process.
- **Manager**: the component that splits work or dispatches chunks/partitions.
- **Worker**: the component that executes assigned work; depending on the architecture, this may be an internal thread or a separate JVM.

## 2. Single-Process: Utilizing Resources Within One JVM

A single process can scale from sequential execution to several forms of parallelism without cross-JVM coordination.

### 2.1. Sequential Processing

In a standard chunk-oriented step, a single thread reads, processes, and writes items chunk by chunk. This approach is easy to understand, makes processing order deterministic, and is usually easier to diagnose. It is the **mandatory measured baseline** before optimizing.

Example: reading 2 million transactions from a source table, normalizing the data, and writing the results. Record total duration, items/second, query time, and chunk write time before adding concurrency.

A slow job does not necessarily lack CPU. The cause may be a query without an appropriate index, overly frequent commits, a rate-limited API call, or lock contention on a target table.

### 2.2. Multi-Threaded Step

With a multi-threaded step, multiple threads within the same JVM process chunks of **a single step**. The goal is to increase the number of chunks executing concurrently, suitable when work can run in parallel and data-access components support concurrency.

~~~mermaid
flowchart TB
    J[Spring Batch Job - single JVM] --> S[Multi-threaded Step]
    S --> C1[Thread 1: chunk A]
    S --> C2[Thread 2: chunk B]
    S --> C3[Thread 3: chunk C]
    C1 --> D[(Data source / destination)]
    C2 --> D
    C3 --> D
~~~

Illustrative configuration following common Spring Batch 5.x API style:

~~~java
@Bean
public TaskExecutor importExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(4);
    executor.setQueueCapacity(8);
    executor.setThreadNamePrefix("import-");
    executor.initialize();
    return executor;
}

@Bean
public Step importStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        ItemReader<InputRow> safeReader,
        ItemProcessor<InputRow, OutputRow> statelessProcessor,
        ItemWriter<OutputRow> safeWriter,
        @Qualifier("importExecutor") TaskExecutor importExecutor) {

    return new StepBuilder("importStep", jobRepository)
            .<InputRow, OutputRow>chunk(200, transactionManager)
            .reader(safeReader)
            .processor(statelessProcessor)
            .writer(safeWriter)
            .taskExecutor(importExecutor)
            .build();
}
~~~

**Important assumption:** `InputRow`/`OutputRow` are application DTOs; beans named `safeReader`/`safeWriter` **must actually be verified as thread-safe**. Bean names do not create thread safety. This example only illustrates attaching a `TaskExecutor` to a step; configuration details and concurrency limits must be checked against the Spring Batch version in use.

Risks to address:

1. **Stateful readers:** file pointers, cursors, line numbers, or mutable counters can cause multiple threads to read incorrectly or skip items. Many readers are not thread-safe by default.
2. **Stateful processors/writers:** mutable caches, counters, buffers, and non-thread-safe objects can corrupt written data. Pure-function processors and concurrency-safe writers scale much more cleanly.
3. **Chunk completion order:** chunks may commit out of read order; do not rely on write order if business rules require strict global ordering.
4. **Restart:** synchronizing the read operation does not automatically guarantee accurate checkpoints/restarts when chunks finish out of order. You must test mid-run failures and restarts.
5. **Transactions and connections:** each in-flight chunk needs appropriate transactional resources. A large thread pool with a small connection pool merely creates queues; too many connections can also slow down the DB.

Synchronized reader wrappers can be used where appropriate, but they can turn reading into a bottleneck and do not solve every restart issue. When clear data boundaries are required, **key-range partitioning** is usually easier to reason about than sharing a stateful reader.

### 2.3. Parallel Steps

If a job has branches that are **independent in data and execution dependencies**, multiple flows/steps can run concurrently within the same JVM. For example: one branch aggregates sales data while another aggregates inventory; a final step runs only after both required branches complete.

Parallel steps work well when branches are truly independent. Avoid running two steps in parallel if both update the same set of records without a locking and consistency strategy. Each step still needs its own metadata and restart rules.

### 2.4. Local Partitioning

In **local partitioning**, a manager splits one step into partitions, each with its own `ExecutionContext`, and assigns them to worker steps running on threads **within the same JVM**. Each partition can use its own reader and writer—for instance, one partition reads orders with IDs in `[1, 250000)` while another reads `[250000, 500000)`.

Compared to a multi-threaded step sharing a single reader, partitioning usually creates much clearer **data ownership boundaries**. Still, all partitions share the CPU, RAM, OS process, and host resource limits.

## 3. Multi-Process: Distributing Work Across Multiple JVMs

Multi-process fits when one JVM no longer has enough resources or when you want to separate workers for scaling, fault isolation, and independent deployment. The trade-off is the cost of networking, serialization, messaging, metadata coordination, and operating multiple processes.

Two distributed models are common in the Spring Batch ecosystem: **remote chunking** and **remote partitioning**. They differ in whether data is split **after reading** or whether workers **read their own slice of data**.

### 3.1. Remote Chunking: Manager Reads, Workers Process and Write

In remote chunking, the manager process performs reading and chunk assembly, then sends items/chunks over messaging middleware to workers. Workers receive chunks, process and write them, and send replies back so the manager can track progress.

~~~mermaid
flowchart LR
    D[(Source)] --> M[Manager JVM<br/>read + build chunks]
    M --> Q[[Message broker]]
    Q --> W1[Worker JVM 1<br/>process + write]
    Q --> W2[Worker JVM 2<br/>process + write]
    Q --> W3[Worker JVM 3<br/>process + write]
    W1 --> T[(Destination)]
    W2 --> T
    W3 --> T
    W1 -. reply .-> M
    W2 -. reply .-> M
    W3 -. reply .-> M
~~~

Key characteristics:

- **Advantages:** offloads heavy processing/writing from the manager; you can scale worker count when processing/writing is the bottleneck.
- **Limitations:** the manager must still read all items; manager read speed and message dispatch rate can cap overall throughput.
- **Data transfer cost:** item payloads traverse the broker, requiring serialization and management of message size, queue capacity, latency, and replies.
- **Reliability:** you must handle message redelivery, worker crashes after writing but before replying, message expiration, and broker interruptions. Never assume message delivery is “exactly once” by default.

Good fit: reading invoices from an already optimized source, where each invoice requires heavy CPU computation and independent writes; item sizes are moderate enough that broker transport is not overly expensive.

Poor fit: reading hundreds of millions of large items where DB reading itself is the bottleneck. Adding workers will hardly help because the manager still has to scan and transmit the entire dataset.

### 3.2. Remote Partitioning: Manager Splits Ranges, Workers Read Independently

In remote partitioning, the manager creates partitions and sends **work-slice descriptors** (such as ID ranges, region codes, or data dates) to worker JVMs. Each worker executes the step with **its own** reader/processor/writer and transactions over its assigned data slice.

~~~mermaid
flowchart TB
    M[Manager JVM<br/>Partitioner] --> Q[[Partition coordination]]
    Q --> W1[Worker JVM 1<br/>ID 1..250k]
    Q --> W2[Worker JVM 2<br/>ID 250k..500k]
    Q --> W3[Worker JVM 3<br/>ID 500k..750k]
    W1 --> D[(Data source / destination)]
    W2 --> D
    W3 --> D
    R[(Shared JobRepository<br/>execution metadata)] --- M
    R --- W1
    R --- W2
    R --- W3
~~~

For numeric-keyed data, a partition might receive context like:

~~~yaml
partitionId: orders-01
minIdInclusive: 1
maxIdExclusive: 250001
~~~

That partition's reader uses an illustrative predicate:

~~~sql
SELECT id, amount, customer_id
FROM orders
WHERE id >= :minIdInclusive
  AND id < :maxIdExclusive
ORDER BY id;
~~~

An **inclusive start, exclusive end** range prevents boundary overlaps. Partitions must cover the exact target dataset; choose boundaries by ID, date, tenant, or shard key based on data characteristics. If IDs have large gaps, row counts per partition can become heavily skewed.

Key characteristics:

- **Advantages:** workers read directly from the source, so the manager does not transmit every item over the network; well suited for large datasets splittable by stable keys.
- **Trade-offs:** each worker opens connections to the source/destination; aggregate DB load can rise sharply. You must control total connections, scans, locks, and bandwidth.
- **Restart and metadata:** partitions/`StepExecution`s require stable identifiers and shared metadata, typically via a persistent `JobRepository` accessible to the manager and involved workers. Coordination protocols, timeouts, and worker-disconnect handling must be configured properly.
- **Load balancing:** partition count can exceed worker count to reduce the risk of one worker getting an oversized slice. However, too many tiny partitions increase management overhead.

Good fit: a table of 40 million transactions with an ID key and proper index, splittable into independent ranges for workers to read, compute, and write. Each worker handles only its assigned key range.

**Key distinction:** remote partitioning distributes **work slices and data read boundaries**; remote chunking distributes **already-read items/chunks**. This is the decisive difference when evaluating manager load and messaging bandwidth.

### 3.3. Multiple Processes Running Independent Jobs

Another option is having multiple schedulers or application instances run **distinct JobInstances**, such as per tenant or per business date with distinct `JobParameters`. This is useful when workloads are independent and do not require a partition manager.

However, you must design against duplicate execution: identical `JobParameters` are not a work-splitting mechanism, and different `JobParameters` do not automatically guarantee non-overlapping source queries. When multiple jobs write to the same target, key constraints and idempotency at the data layer are essential.

## 4. Comparing Single-Process and Multi-Process

| Criterion | Single-Process | Multi-Process |
| --- | --- | --- |
| Deployment unit | One JVM executes the workload | Multiple JVMs, potentially across hosts/pods |
| Memory sharing | Threads share a single heap | Separate heaps, communicating via DB/messaging |
| Resource scaling | Bounded by CPU/RAM of one process and host | Can add workers across different hosts |
| Coordination overhead | Lower; mainly internal thread pools and steps/partitions | Higher; networking, messaging, worker lifecycle, metadata |
| Data risks | Shared state and thread safety | Duplicate work dispatch, message redelivery, overlapping partitions |
| Worker failure | A fatal JVM error can halt the entire job | Workers can die individually; needs timeouts/retries/reassignment |
| Observability | More centralized logs and metrics | Needs correlation IDs and cross-JVM metrics |
| Restart | Requires valid checkpoints within one process | Also needs partition/message IDs and synchronized state |
| Starting point | Moderate data, spare host capacity, simpler business logic | Large volume, clean data split, one JVM is a real limit |

**There is no rule that “multi-process is always faster.”** If the target DB or API is already saturated, multiplying workers can increase locks, timeouts, and retries, reducing throughput. Even though multi-process isolates failure domains, a distributed `JobExecution` can still be impacted if the manager or metadata store fails.

## 5. Choosing an Architecture from Measured Bottlenecks

Before selecting a model, record four groups of baseline metrics:

1. **Throughput and timing:** items/second, total processing time, per-step duration, p95/p99 chunk duration (if measurable).
2. **Application resources:** CPU, heap, GC pauses, active thread count, in-flight chunks, connection wait times.
3. **Sources/destinations:** query duration, rows scanned, I/O speed, lock waits, connection pools, external service rate limits.
4. **Coordination (if distributed):** broker lag, message transit latency, busy/idle workers, queued partitions, retries, and timeouts.

~~~mermaid
flowchart TD
    A[Measure single-thread baseline] --> B{Where is the main bottleneck?}
    B -->|Single JVM CPU| C{Can work be split independently?}
    C -->|Yes, host resources available| D[Try parallel steps / local partitioning]
    C -->|Yes, host constrained| E[Try remote partitioning or remote chunking]
    C -->|No| F[Redesign logic / data boundaries]
    B -->|Reader or DB query| G[Optimize query, indexes, read partitioning]
    G --> H{Can source handle multiple readers?}
    H -->|Yes| I[Try partitioning]
    H -->|No| J[Keep concurrency low, reduce source load]
    B -->|Writer / API / target DB| K[Optimize batch writes, locks, quotas, backpressure]
    D --> L[Re-measure throughput + errors + restart]
    E --> L
    I --> L
    K --> L
~~~

A practical roadmap:

- **Step 1:** run single-process sequentially on representative data, collect metrics, and verify output.
- **Step 2:** optimize algorithms, queries, batch writes, chunk size, and indexes before raising concurrency.
- **Step 3:** if work slices are independent, try small thread/partition counts (e.g., 2 then 4), watching throughput alongside DB load.
- **Step 4:** if the host/JVM becomes the limit and work partitions cleanly, move to remote chunking or remote partitioning depending on where reading occurs.
- **Step 5:** scale workers step by step, measure real speedup, and verify correctness under worker kills, disconnects, and restarts.

Hypothetical measurement example with **2 million items**, purely to illustrate decision-making:

| Configuration | Measured Throughput | Approximate Time | Interpretation |
| --- | ---: | ---: | --- |
| One JVM, one thread | 5,000 items/s | 400 seconds | Baseline |
| One JVM, 4 threads | 11,000 items/s | 182 seconds | Helpful, though less than 4x |
| Four worker JVMs | 12,000 items/s | 167 seconds | Minor gain over 4 threads |
| Eight worker JVMs | 10,500 items/s | 190 seconds | Likely created DB contention |

These numbers are **hypothetical**, not a Spring Batch benchmark. From this table, scaling from 4 to 8 workers is not worthwhile without addressing the DB bottleneck. You can calculate speedup = new throughput / baseline throughput, and approximate scaling efficiency = speedup / parallel processing units; this is a reference gauge, not the sole objective.

## 6. Data Correctness and Restartability Under Parallel Execution

Scaling is not only about running faster. In high-volume batch jobs, a duplicate write or missed record can be far more severe than a few extra minutes of runtime.

### 6.1. Complete and Non-Overlapping Partitioning

When partitioning by key, ensure:

- Every item belongs to **exactly one** partition within the run's data scope.
- There are no gaps or overlapping boundaries.
- The read dataset is clearly bounded: can data mutate during the run, or is a snapshot/high-watermark used?
- The partition key stays stable throughout the processing lifecycle; if a record changes partition between runs, define an explicit policy.

For a table continuously receiving new orders, you can lock a cutoff timestamp or maximum ID when the job starts, and read only within that range. That boundary must be persisted in the appropriate `JobExecution`/`ExecutionContext` so restarts do not silently alter the input dataset.

### 6.2. Thread Safety Is a Component-Level Responsibility

Do not assume every `ItemReader`, `ItemProcessor`, or `ItemWriter` is thread-safe. Inspect mutable state, connections/cursors, buffers, caches, `ItemStream` implementations, and restart compatibility. With local partitioning, instantiating readers per partition with isolated context reduces shared state; with a multi-threaded step, every shared component must be carefully audited.

### 6.3. Transactions, Retries, and Idempotency

**Chunk commit** is usually the transaction boundary for writing data. If a worker dies after committing to the DB but before sending acknowledgment over the broker, the manager may reassign the work depending on retry/ack mechanics. Hence, “a message processed once” does not guarantee “the business effect occurred exactly once.”

Essential safeguards:

- Use a **unique business key** at the destination, with atomic DB-enforced upserts or duplicate checks.
- For API side effects, pass an idempotency key if supported by the service.
- Classify retryable errors (transient network issues, timeouts) separately from data errors that must not retry endlessly.
- Ensure writer logic can rerun safely after a partial failure.
- Persist metadata/checkpoints durably, and monitor retries, skips, and stuck partition states.

PostgreSQL example where writing the same `transaction_id` multiple times still yields one logical record:

~~~sql
INSERT INTO payment_summary (transaction_id, total_amount)
VALUES (:transactionId, :totalAmount)
ON CONFLICT (transaction_id)
DO UPDATE SET total_amount = EXCLUDED.total_amount;
~~~

This example assumes `transaction_id` has a `UNIQUE`/`PRIMARY KEY` constraint and business rules permit overwriting on the same key. For cumulative updates, sending emails, or calling payment gateways, dedicated idempotency designs are needed; an `UPDATE` alone is not automatically safe.

### 6.4. JobRepository Metadata and Resource Contention

When multiple JVMs participate in a single job, metadata and transaction management must match the actual deployment topology. Remote partitioning generally requires participating processes to access a shared `JobRepository` to coordinate `StepExecution` states. Never rely on in-memory metadata if you expect reliable restarts across multiple processes.

Total potential connections must be controlled across **all** workers. For instance, 6 workers each with a max pool of 10 connections can open up to 60 connections from workers alone, excluding the manager and other applications. Actual pool sizes and thread counts must fit DB limits, query load, and concurrent transactions.

### 6.5. Fault Isolation and Restart Testing

Test at least these scenarios:

| Incident | What to Observe | Correctness Condition |
| --- | --- | --- |
| Kill a worker mid-processing | Which chunk/partition is marked failed and retried | No lost items, no duplicate side effects |
| Manager stops | Whether metadata suffices to resume or rerun is required | Resumes according to designed strategy |
| Broker disconnects | Queued messages, retries, expired replies | No loss of tracking for dispatched work |
| Target DB slow or locked | Connection waits, timeouts, retry storms | Backpressure engages without overloading DB |
| Source data mutates | Partition keys, snapshots, high-watermarks | Data boundaries do not shift unexpectedly |

Never assume any job can restart cleanly from its stop point merely by toggling a flag. Restartability depends on the reader, writer, `ExecutionContext`, transactions, partition identifiers, and idempotent business logic.

## 7. Operational Design for Multi-Process

Scaling across multiple JVMs requires explicit operational conventions:

**Identification and tracing.** Every log/metric should carry job name, `JobExecution` ID, `StepExecution` ID, and partition ID or chunk correlation ID. This links events across manager, broker, and workers without relying on hostnames.

**Backpressure.** Do not let the manager dispatch unbounded work when workers or the target DB slow down. Bound in-flight work, queue depth, concurrent transactions, and retry behavior. If queues keep growing, adding workers only helps if downstream resources still have capacity.

**Compatible deployments.** Manager and workers must agree on message formats, DTO versions, partitioning logic, and data schemas. Version skew can cause workers to fail deserialization or apply mismatched partition predicates.

**Backlog monitoring.** Track partitions waiting too long, unresponsive workers, chunks retrying repeatedly, read/process/write/skip counts, dead-letter queues if using messaging, and stalls with zero progress.

**Retry policies and error limits.** Use bounded retries, exponential backoff where appropriate, and separate poison messages from infrastructure failures. Provide a way to move failed work into an actionable state without creating infinite loops.

**Resource allocation.** Beyond CPU/RAM, account for total connection pools, disk throughput, network egress, broker quotas, and `JobRepository` load. Scaling out only works when shared resources can absorb the load.

## 8. Real-World Scenario: Aggregating 40 Million Transactions

A system needs to read 40 million transactions, compute fraud indicators, and write results to an analytics table. The decision flow might look like this:

**Phase A — Baseline:** running one sequential JVM shows CPU at only 35%, while source queries consume 70% of elapsed time. Adding compute workers right now will not fix the root issue. Prioritize index optimization and key-based reading.

**Phase B — Splitting data:** after optimization, the source supports independent ID-range queries. Lock a high-watermark, split into 32 partitions, and verify record distribution so no single partition is oversized.

**Phase C — Try local partitioning:** run 4 partitions concurrently on one host. If CPU nears saturation while the DB still has headroom, consider distributing partitions across multiple JVMs.

**Phase D — Remote partitioning:** deploy a manager and 4 worker JVMs, each reading its assigned ID ranges and writing to the target using a unique business key. Start with modest concurrency and scale up based on DB/CPU metrics.

**Phase E — Recovery testing:** intentionally terminate a worker mid-chunk, restart the failed work, and compare total input keys against valid output keys. Only scale further once results remain consistent.

If in Phase A the source read were fast while fraud indicator computation were CPU-intensive with small item payloads, **remote chunking** might fit better since the manager could read fast enough and ship items to workers for processing.

From this scenario, architectural choice depends on where time is spent, how cleanly data splits, and how much load sources/destinations can sustain.

## 9. Common Misconceptions

| Claim or Symptom | Accurate Analysis |
| --- | --- |
| “I configured a TaskExecutor, so the job is multi-process.” | `TaskExecutor` uses threads; if everything stays in one JVM, it is still single-process. |
| “Scaling from 4 to 16 workers will definitely be 4x faster.” | Throughput is bounded by DB, APIs, brokers, network, and non-parallelizable work. |
| “Four instances running identical JobParameters will auto-split data.” | No such automatic split exists; you need partitioning or explicitly separated job scopes. |
| “Using a synchronized reader is safe enough.” | It may prevent read data races, but commit order, checkpoints, and restarts still require testing. |
| “Remote partitioning only requires scaling replicas.” | It requires manager/workers, a partition strategy, shared metadata, coordination, and work identifiers. |
| “The broker acked the message, so data was written once.” | Broker ack and DB commit may not be atomic; target idempotency is still required. |
| “Partition count must equal worker count.” | You can have more partitions than workers for better load distribution, balanced against overhead. |
| “Multi-process solves DB bottlenecks.” | More workers can worsen DB contention unless queries and concurrency are controlled. |

## 10. Model Selection Checklist

Before deploying to production, confirm that:

- [ ] You have a baseline and bottleneck measured on a representative dataset size.
- [ ] You have identified independent work units and how duplicates/omissions are prevented.
- [ ] Reader, processor, writer, and all shared state have been audited for thread safety.
- [ ] Chunk size, concurrency, and connection pools match source/destination capacity.
- [ ] You clearly chose remote chunking vs. remote partitioning based on **data read boundaries**.
- [ ] `JobRepository`, `ExecutionContext`, transactions, retry/restart, and idempotency are designed together.
- [ ] Logs/metrics exist per job, step, partition/chunk, and worker.
- [ ] Worker kills, disconnects, retries, restarts, and output reconciliation have been tested.
- [ ] Scaling is validated by throughput, data accuracy, and operational cost—not just worker count.

## 11. Self-Check Questions

**1. Is a Spring Batch step running 12 threads inside a single pod multi-process?**

No. If all 12 threads belong to one JVM, it is single-process with concurrency. Pods/containers do not change the definition of process boundaries.

**2. Why does remote partitioning often fit very large tables splittable by ID?**

The manager only transmits range descriptors; each worker reads the rows in its own range directly. There is no need to push every item through a broker as in remote chunking. In return, the DB must be able to serve multiple concurrent readers.

**3. What should you do when scaling from 4 to 8 workers causes throughput to drop?**

Re-measure CPU, DB queries/locks/connections, broker metrics, and wait times. If the DB is saturated, lower concurrency or optimize the source/destination; adding workers cannot overcome a shared resource limit.

**4. Why is Spring Batch's restart mechanism alone not enough to guarantee zero duplicate writes?**

Restart tracks and resumes work, but failures between a data commit and coordination acknowledgment can cause a chunk/partition to be reprocessed. Writers still need idempotency and proper business constraints.

**Key takeaway:** *Single-process* scales by better utilizing resources within one JVM; *multi-process* splits work and operations across multiple JVMs. In Spring Batch, practical decisions should start with the bottleneck, per-worker data ownership, and safe retry/restart behavior.
