# Why Scale Spring Batch

**Chapter:** Scaling Overview  
**Scope:** SPRING_BATCH_SCALING_OPERATIONS

Spring Batch is well suited for batch data processing workloads such as data ingestion, transaction reconciliation, report calculation, cross-system synchronization, or data migration. At small scale, a sequentially executed process is usually easy to build, monitor, and recover. However, as data volume grows, completion deadlines tighten, or the system needs to process multiple data sources concurrently, a sequentially executed step may no longer meet requirements.

Within the scope of **scaling Spring Batch for large data workloads**, the goal is not merely making a job run faster. You also have to measure the right bottleneck, use resources responsibly, ensure safety when multiple threads run concurrently, and preserve retryability, restartability, and operational stability. Common techniques include **multi-threaded steps**, **parallel steps**, **partitioning**, and distributed processing models suited to production systems.

## 1. Understanding What Scaling Truly Means

**Scaling** means increasing a system's capacity to complete the required processing workload. In batch processing, effectiveness is typically viewed through the following metrics:

| Metric | Meaning | Question to Answer |
| --- | --- | --- |
| Volume | Number of records, files, or business items to process in a run | How much data needs to be processed? |
| Throughput | Number of records successfully processed per unit of time, usually records/second | How fast does the system process? |
| Elapsed time | Duration from when the job starts until it completes | Does the job meet its deadline? |
| Batch window | Time window allocated for running the batch | Does it overlap with subsequent schedules or business operations? |
| Reliability | Ability to complete accurately and recover after failures | Can the job be rerun safely? |
| Resource efficiency | CPU, RAM, DB connections, I/O, bandwidth, and service quota usage | Does speeding up overload other systems? |

A faster job that writes duplicate transactions or cannot restart after a failure is **not** a success. Data correctness and operability are always core constraints of the scaling problem.

### How Does Spring Batch Process Sequentially?

In a simple **chunk-oriented step**, a single thread reads items with an **ItemReader**, processes them with an **ItemProcessor** (if present), and writes them with an **ItemWriter**. Items are grouped into chunks for transaction management and checkpointing.

~~~mermaid
flowchart LR
    A[Input: file / database] --> B[ItemReader]
    B --> C[ItemProcessor]
    C --> D[ItemWriter]
    D --> E[Output: database / file / service]
    F[JobRepository] -. run metadata and state .-> B
    F -. run metadata and state .-> D
~~~

This model has clear advantages: it is easy to understand, has low resource contention, has generally predictable processing order, and makes read/write state easy to manage. Its limitation is that a single processing thread cannot fully utilize the concurrency capacity of a machine or cluster across many types of workloads.

**Distinguish between two goals:**

- **Optimization:** doing the same amount of work at lower cost, such as eliminating N+1 queries, using appropriate pagination, batching writes, or removing unnecessary operations.
- **Scaling:** increasing processing capacity by adding concurrent execution or distributing work, such as multiple threads, multiple steps, or multiple workers.

In general, you should look for obvious optimization opportunities before increasing thread counts. If a query is missing an index or the Writer inserts row by row too slowly, doubling the number of workers may simply double the load on the database.

## 2. When Does Sequential Processing Become a Problem?

### 2.1. Data Grows While the Completion Deadline Stays Fixed

Suppose an end-of-day reconciliation system must process **12 million transactions**, achieving a measured throughput of **1,000 records/second** with a sequential step:

~~~text
Approximate time = 12,000,000 / 1,000 = 12,000 seconds
                 = 3 hours 20 minutes
~~~

If the batch window is reduced to **1 hour**, the theoretical minimum required throughput becomes:

~~~text
Minimum throughput = 12,000,000 / 3,600 ≈ 3,334 records/second
~~~

To leave headroom for data fluctuations, resource contention, and startup/shutdown overhead, the operations team may target a rate higher than the minimum. For example, reserving 20% capacity as headroom corresponds to a design capacity of roughly **4,167 records/second** (3,334 / 0.8). This is a planning example, not a throughput figure you automatically achieve simply by adding four threads.

### 2.2. Batch Overlaps Schedules and Impacts Business Operations

An overnight job that runs into peak business hours can hold DB connections, increase I/O, or cause lock contention with online transactions. Dependent downstream jobs are also delayed. In that case, the scaling goal is **finishing within the committed time window**, rather than merely shaving off a few minutes in a test environment.

### 2.3. A Single Thread Leaves Available Resources Underutilized

For example, a thread spends substantial time waiting on network reads or responses from external systems while CPU cores remain idle. Multiple independent tasks can take advantage of that waiting time. Conversely, if CPU is already saturated or the DB has reached its I/O limit, increasing concurrency on the same resource usually yields little benefit.

### 2.4. Multiple Independent Tasks Must Run Within the Same Timeframe

A job may consist of a customer normalization step, an order aggregation step, and an inventory reconciliation step. If these steps truly **do not depend on each other's data or results**, running them in parallel can shorten total elapsed time. If step B requires the output of step A, they must not be parallelized just because they belong to the same job.

### 2.5. Demand Exceeds the Limits of a Single Machine

When the CPU, RAM, thread capacity, or network bandwidth of a single JVM is insufficient, splitting data into independent segments for processing across multiple processes or machines can be more appropriate than continuing to push concurrency within one instance.

## 3. Measure Bottlenecks Before Deciding to Scale

The starting point is a **baseline**: measuring a representative run using realistic data, batch sizes, infrastructure configuration, and concurrent load.

A simple estimation formula:

~~~text
Job time ≈ initialization time
         + number of items / effective throughput
         + completion time
~~~

In a pipeline capable of concurrent execution, throughput is bounded by the slowest resource or stage. In a strictly sequential step, read, process, and write times can **add up** per item. Therefore, you must measure actual end-to-end throughput; do not take the throughput of the Processor alone as the throughput of the entire job.

### 3.1. Metrics to Record

- **At the job/step level:** start/end time, elapsed time, items/second, read count, write count, filter count, skip count, commit count, rollback count, and completion status. When analyzing numbers, distinguish between items read, items filtered, items skipped, and items written.
- **At the JVM level:** CPU, heap, garbage collection, active thread count, memory utilization, and wait times.
- **At sources/destinations:** file read speed, disk and network I/O, SQL latency, database locks, connection pools, queues, and timeout or rate-limit errors.
- **At the data level:** item distribution by type, payload size, percentage of expensive records, skew across groups, and retry counts.
- **At the operations level:** failure recovery time, restart count, duplicate or missing records during reconciliation, and impact on shared systems.

### 3.2. Recognizing Symptoms

| Symptom | Possible Cause | Verification Step |
| --- | --- | --- |
| Low CPU, high I/O wait time | Slow DB reads/writes, network, or external service | Measure I/O latency, SQL, pool usage, and wait time per stage |
| CPU near saturation on one core, other cores idle | CPU-bound work running sequentially | Profile Processor, test with a small concurrency level |
| Increasing threads does not increase throughput | DB/destination saturated, lock contention, pool too small, or poor work splitting | Compare throughput against CPU, DB waits, pool usage, and locks |
| A few partitions finish very late | Uneven data split or records with varying processing cost | Collect item count and execution time per partition |
| Speed improves but records are duplicated or missing | Reader/Writer not thread-safe; wrong data boundaries; non-idempotent retries | Reconcile by business key and test restart on failure |
| Job duration varies widely | Resource contention, network speed, adjacent batches, or uneven data | Measure multiple runs with comparable data and load schedules |

**Example:** Application CPU usage is only 25%, while the DB shows high I/O and lock waits. Quadrupling the thread count in the application can slow down the DB further, trigger timeouts, and increase total job duration. In this case, you need to address SQL bottlenecks, pagination, indexing, write volume, or DB access scheduling first.

## 4. What Scaling Approaches Does Spring Batch Offer?

There is no single concurrency configuration suitable for every job. Your choice depends on the **unit of work that can run independently**, relationships between steps, source/destination limits, and the level of operational complexity you can support.

| Model | Concurrent Unit | When Useful | Notable Conditions/Risks |
| --- | --- | --- | --- |
| **Multi-threaded step** | Multiple chunks/tasks within a single step | Items are independent, one step is slow, and spare resources exist | Reader/Writer, state, and processing order must be safe under concurrent thread access |
| **Parallel steps** | Independent steps/flows within a job | Multiple business branches have no dependencies on one another | Does not speed up a single long step; dependencies must be managed properly |
| **Local partitioning** | Multiple StepExecutions processing data slices on one machine | Data splits cleanly by ID, date, file, or region | Non-overlapping partitions, load balancing, stable identifiers on restart |
| **Remote partitioning** | Multiple workers processing partitions across processes/machines | Need to scale beyond a single JVM's limits | Coordination, connectivity, worker state, network errors, state persistence, and restart |
| **Remote chunking** | Manager reads and sends chunks for workers to process/write | Want to distribute processing/writing while reading can stay centralized | Bottleneck at manager, messaging, message redelivery, idempotency |

### 4.1. Multi-Threaded Step: Increasing Concurrency Within One Step

In this model, a single step allows multiple threads to process chunks. This can improve throughput if items are independent and components tolerate concurrent access.

However, **stateful ItemReaders** (e.g., holding a cursor, offset, or file position) are typically not thread-safe by default; **ItemWriters** may hold shared buffers or resources. Configuring a `TaskExecutor` alone is not enough. Even a **step-scoped** bean does not automatically become safe when multiple threads share **a single StepExecution**. You must inspect each implementation, synchronize where appropriate, or choose a partitioned design with separate readers.

The order in which items are processed and written may differ from the read order. If business logic requires global ordering, a specialized design is needed or sequential processing should be kept.

### 4.2. Parallel Steps: Running Independent Branches Concurrently

Suppose three branches A, B, and C take 30, 20, and 15 minutes respectively, share no outputs, and do not depend on each other:

- Sequential execution: approximately **65 minutes**.
- Parallel execution with sufficient resources: ideal duration close to **30 minutes**, plus coordination overhead.

If B must read data produced by A, B is **not** independent and should not be placed in parallel with A. Flow splitting must respect business ordering and per-branch failure states.

### 4.3. Partitioning: Splitting a Data Volume into Multiple Parts

Instead of having one reader process the entire dataset, a manager divides the input into partitions and assigns them to separate `StepExecution`s. For example:

~~~text
Transaction set by ID
├── P1: [1, 2,000,000]
├── P2: [2,000,001, 4,000,000]
├── P3: [4,000,001, 6,000,000]
└── P4: [6,000,001, 8,000,000]
~~~

Each partition can have its own reader, processor, and writer, with context indicating the data range to process. Partitions can run locally or be distributed to workers on other machines.

You must guarantee **no overlaps** and **no gaps** in data ranges; avoid partitioning by offset over a mutating dataset if offsets can shift. Splitting by stable IDs, finalized timestamps, or fixed file lists is usually easier to reason about. Do not assume four partitions will run four times faster: partitions may have skewed sizes, hit DB hotspots, or contend for shared resources.

### 4.4. Remote Partitioning and Remote Chunking: Distributing in Two Different Ways

~~~mermaid
flowchart TB
    subgraph RP[Remote partitioning]
      PM[Manager splits partitions] --> PW1[Worker 1: read-process-write]
      PM --> PW2[Worker 2: read-process-write]
      PM --> PW3[Worker 3: read-process-write]
    end
    subgraph RC[Remote chunking]
      CM[Manager: read and send chunks] --> Q[Messaging system]
      Q --> CW1[Worker 1: process-write]
      Q --> CW2[Worker 2: process-write]
    end
~~~

In **remote partitioning**, each worker handles a slice of input and can read, process, and write on its own. In **remote chunking**, the manager typically reads and sends items/chunks to workers via messaging, so the manager's read throughput and network bandwidth can become bottlenecks. Both require designs that handle worker disconnects, message redelivery, and job restarts.

**Note:** Spring Batch does not automatically turn a sequentially data-dependent process into safe parallel execution. Nor do distributed models eliminate the limits of shared databases, APIs, or storage infrastructure.

## 5. Why Increasing Worker Count Does Not Yield Linear Speedup

Consider the limit imposed by non-parallelizable work via **Amdahl's Law**. If the parallelizable fraction of work is **p** and there are **k** processing units, the ideal maximum speedup is approximately:

~~~text
Speedup = 1 / ((1 - p) + p / k)

Example: p = 0.9; k = 4
Speedup = 1 / (0.1 + 0.9/4) ≈ 3.08x
~~~

Even when 90% of the work can run in parallel, four workers only achieve about 3.08x speedup in this ideal model. In practice, speedup is further reduced by task creation, partition splitting, opening transactions, lock contention, data transfer, GC, unbalanced load, and retries.

Another major constraint is **the capacity of shared sources and destinations**. Suppose four workers can process a combined 4,000 items/second, but the DB can only sustain writes at 2,500 items/second. End-to-end throughput cannot be sustained at 4,000 items/second without changing the write design or increasing DB capacity. Adding more workers will create backlogs, consume connections, and potentially increase rollbacks.

### Limits to Identify Upfront

- **CPU:** processing cost per item; core count and contention with other applications.
- **Memory:** number of concurrent chunks and buffers, heap, GC, and preloaded data.
- **Connection pool:** total concurrent connections from readers/writers/metadata, including other workloads.
- **Database:** query/commit speed, indexes, logs, locks, IOPS, and sustainable write load.
- **I/O and network:** file read limits, bandwidth, latency, or concurrent request limits.
- **Downstream services:** quotas, rate limits, timeouts, and retry tolerance.
- **Data characteristics:** distribution skew, dependency conditions, processing order, and cross-record interactions.

If the goal is to process 12 million items in one hour while the destination can only write 2,500 items/second, even a fully parallel pipeline would still need at least **80 minutes** just to finish writing the data (12,000,000 / 2,500 / 60). You must optimize or scale the destination, change the write strategy, or adjust the batch window rather than just adding threads.

## 6. Data Safety and Restartability Are Part of Scaling

When adding concurrency, the difficulty lies not in spawning threads, but in ensuring **every item is processed correctly according to business rules**, even when a step fails.

### 6.1. Thread Safety and Shared State

Counters, collections, cursors, caches, buffers, or connections modified concurrently by multiple threads can cause race conditions. Before running a multi-threaded step, clarify:

1. Whether the specific Reader/Writer is documented as thread-safe.
2. Whether components hold mutable state across invocations.
3. Whether checkpoint state persistence and recovery are compatible with concurrent execution.
4. Whether output must maintain strict order or only produce correct results by business key.

Synchronization locks can protect an access path, but they also serialize that work and reduce scaling benefits. **Partitioning with dedicated resources per partition** is often easier to control when a reader is inherently unsuitable for sharing.

### 6.2. Chunk Transactions Do Not Mean the Whole Job Is One Transaction

In chunk-oriented processing, chunks commit in separate transactions. If a job fails midway, some chunks have already committed while the current chunk may roll back; on restart, part of the work may be re-executed depending on checkpoint persistence and source design. Side effects outside the transaction (API calls, emails, messages) make deduplication mechanisms even more critical.

Ways to preserve correctness:

- Use **stable business keys**, unique constraints, upserts, or proper processing-state checks.
- Design **idempotent** write operations: re-executing the same item does not produce incorrect side effects or duplicate data.
- Split partitions with clear, non-overlapping boundaries; ensure the input dataset stays consistent during the run.
- Configure bounded retries with appropriate backoff; distinguish transient failures from unrecoverable data errors.
- Control skip policies, and reconcile total succeeded/filtered/failed item counts instead of looking only at the `COMPLETED` status.

Do not assume that enabling retries or using a message broker guarantees **exactly-once** processing for every system. You must evaluate transactions, checkpoints, message redelivery behavior, and side effects for each component.

### 6.3. Restarts and Distributed Operations

**JobRepository** stores job/step execution metadata, but it cannot replace proper state design for each reader, writer, and partition. When scaling, test these scenarios: JVM termination after a chunk commit, worker disconnection, DB write failures, retry exhaustion, and restarting with the same job parameters.

Partitions need names/identifiers and a data-splitting scheme stable enough to distinguish completed segments from those needing re-execution. Parallel execution also requires visibility into individual `StepExecution` states, partition durations, and failure reasons to support incident investigation.

## 7. Choosing a Scaling Approach by Scenario

~~~mermaid
flowchart TD
    A[Measure baseline and define batch window] --> B{Main bottleneck?}
    B -->|Query / write / downstream| C[Optimize source or destination and re-measure]
    B -->|Multiple independent steps| D[Consider parallel steps]
    B -->|One heavy step, independent items| E{Can input be split stably?}
    E -->|Yes| F[Consider partitioning]
    E -->|Hard to split but components safe| G[Consider multi-threaded step]
    E -->|Unsafe / ordered| H[Keep sequential and optimize algorithm]
    F --> I{Are single-machine resources enough?}
    I -->|Yes| J[Local partitioning]
    I -->|No| K[Remote partitioning]
    B -->|Need distributed chunk processing| L[Evaluate remote chunking and manager bottleneck]
~~~

The diagram provides initial guidance; the final decision must be based on metrics, thread-safety constraints, and test results.

### Scenario A: Aggregating Multiple Independent Sources

A job generates three sets of reports from three independent data domains. Each step takes 20–40 minutes and does not use the others' results. **Parallel steps** are a natural fit because the independence boundary already exists at the step level. You still need to check whether the three branches contend for DB or write resources.

### Scenario B: Independent Computation on a Large Dataset

A step calculates fees per account; records have stable IDs and each account is processed independently. Splitting into partitions by ID range or account group gives each `StepExecution` its own input and checkpoint. If one JVM has enough resources, try **local partitioning** first. Only when single-machine limits are genuinely reached should you consider **remote partitioning** with its higher coordination overhead.

### Scenario C: Synchronizing via a Rate-Limited API

A writer calls an API that accepts only 200 requests/second. Eight threads generating 1,000 requests/second can cause the server to return 429 errors, trigger heavy retries, and make the job slower. You need rate limiting, request batching if supported by the API, backoff, and real throughput measurement. **Adding workers does not bypass the receiver's quota.**

## 8. A Verifiable Scaling Rollout Process

A reliable scaling process typically follows an iterative loop:

1. **Lock in measurable targets:** data volume, batch window, target throughput, error thresholds, and reconciliation requirements.
2. **Capture a baseline:** run on a representative dataset and record job/step, DB, JVM, and downstream metrics.
3. **Identify bottlenecks:** distinguish CPU-bound work, I/O-bound work, DB contention, ordering dependencies, or data skew.
4. **Fix obvious inefficiencies first:** such as SQL tuning, batch writes, fetch/chunk sizes, algorithms, indexes, or eliminating redundant API calls.
5. **Choose a concurrency model:** parallel steps, parallel chunks, local partitioning, or distributed processing aligned with true independence boundaries.
6. **Increase load in a controlled manner:** test concurrency levels incrementally, measuring end-to-end throughput, duration, and resources; stop when gains plateau or errors rise.
7. **Verify correctness:** reconcile counts and business totals, test retries/restarts, abrupt shutdowns, and duplicate handling.
8. **Operate and monitor:** alert on batch window overruns, stuck partitions, pool exhaustion, downstream errors, and abnormal rollbacks; keep a configuration ready to fall back to a safe concurrency level.

For example, a test results table should include columns for **worker count**, **job duration**, **items/second**, **CPU**, **DB latency**, **rollbacks/retries**, and **reconciliation discrepancies**. Only increase worker count if the actual throughput gain and stability are compelling.

## 9. Common Misconceptions

| Common Assumption | What to Remember |
| --- | --- |
| “Doubling threads doubles speed.” | Sequential portions, overhead, and shared resources limit speedup. |
| “Low CPU means I can add threads.” | DB, network, locks, or downstream quotas may already be the bottleneck. |
| “Using step scope makes every reader thread-safe.” | In a multi-threaded step, multiple threads can still access the same instance belonging to one StepExecution. |
| “Having JobRepository prevents duplicates on restart.” | Checkpoints, transactions, side effects, and idempotent design must still be verified. |
| “More partitions guarantee load balance.” | Per-item cost and data distribution can be heavily skewed. |
| “Remote processing is always better than local.” | Messaging, networking, monitoring, distributed failures, and operations carry their own costs. |

## 10. Key Takeaways When Starting Scaling Operations

Answer four questions before implementing: **(1)** Which requirement is the job missing? **(2)** What stage or resource do metrics show is the bottleneck? **(3)** Which parts of the work are truly independent and safe to run concurrently? **(4)** When a segment fails or reruns, does the data remain accurate?

Once those four questions are answered, choosing **multi-threaded steps**, **parallel steps**, **partitioning**, or a **distributed** model becomes an evidence-based architectural decision. Good scaling increases processing capacity within real resource limits while still meeting requirements for thread safety, retry/restart, reconciliation, and long-term job operability.
