# Thread Pools and Worker Count in Spring Batch

A Spring Batch job running sequentially takes 90 minutes to process data, while the batch window is only 30 minutes. The development team increases `maxPoolSize` from 4 to 32 and creates 64 partitions. The result is not what they expected: throughput barely moves, `HikariCP` shows many threads waiting for connections, retry counts climb, and application CPU sits only at a moderate level. The problem is not lacking a "large enough" number, but that **the thread pool, running worker count, independent units of work, and capacities of different resource pools are misaligned**.

The lesson **"Thread Pools and Worker Count"** belongs to the **Resource pool** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. The overall objective is to scale Spring Batch for large data workloads using multi-threaded steps, parallel steps, partitioning, remote chunking, and appropriate distributed models; measure bottlenecks, preserve thread safety, support retry/restart, and operate jobs within real resource constraints. The focus here is **understanding and tuning concurrency properly** rather than assuming more threads automatically mean faster execution.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **thread**, **executor thread pool**, **worker count**, **task queue**, **partition count**, **chunk size**, and **JDBC connection pool**.
2. Explain the meaning of `corePoolSize`, `maxPoolSize`, and `queueCapacity` in `ThreadPoolTaskExecutor`.
3. Understand concurrency across multi-threaded steps, parallel steps, local partitioning, remote partitioning, and remote chunking.
4. Identify concurrency limits driven by CPU, I/O, database, API quotas, memory, partition count, and framework policies.
5. Estimate concurrency demand using throughput/SLA, Little's law, and I/O wait ratios.
6. Configure a bounded executor in Spring Batch 5.2.x without defaulting to unbounded thread creation.
7. Recognize risks of thread safety issues, queue backlogs, pool exhaustion, retry storms, and deadlocks.
8. Benchmark using `committed throughput`, latency, pool utilization, connection counts, and output correctness.
9. Establish a runbook for scaling workers up/down, handling overload, and recovering from failures without corrupting checkpoints.

## 2. Terminology: Not Every Number Is a "Worker"

A statement like "the job has 16 workers" lacks context: does that mean 16 Java threads, 16 remote JVMs, 16 partition `StepExecution` instances, or 16 message consumers?

| Concept | Definition | What It Is **Not** Equivalent To |
| --- | --- | --- |
| `Thread` | An execution thread inside a JVM | Does not automatically have a dedicated CPU core |
| `TaskExecutor` | Mechanism for dispatching tasks to threads | Does not prove readers/writers are thread-safe |
| `ThreadPoolTaskExecutor` | Executor using a thread pool with scale-up/scale-down/queue policies | Not a JDBC pool |
| `corePoolSize` | Core thread count managed by the executor | Not the partition count |
| `maxPoolSize` | Thread ceiling of **that executor** | Not the system-wide concurrency ceiling |
| `queueCapacity` | Capacity of waiting tasks in the executor | Not the number of tasks processed simultaneously |
| `worker count` | Number of active business execution units; scope must be specified | Not automatically equal to `maxPoolSize` |
| `gridSize` | Hint to the partitioning mechanism for how many work slices to create | Not worker count or threads |
| `chunk size` | Input items per normal commit cycle in a chunk-oriented step | Not thread count |
| `HikariCP.maximumPoolSize` | JDBC connection ceiling in **one DataSource pool** | Not worker count or cluster-wide ceiling |
| Broker consumer concurrency | Number of requests that can be fetched/processed concurrently by the adapter | Prefetch is not equivalent to consumer count |

**Convention in this lesson:** "worker concurrency" (`C`) is the number of work units executing concurrently at the **measured boundary**, such as the number of worker `StepExecution` instances running in local partitioning. For remote chunking, `C` is the number of chunk requests executing concurrently across consumers; for remote partitioning, it is the number of executing remote worker `StepExecution` instances.

### 2.1. A Pipeline Has Multiple Queues and Pools

~~~mermaid
flowchart LR
    S["Partitioner / Chunk dispatch"] --> EQ["Executor queue"]
    EQ --> TP["Worker threads"]
    TP --> CP["JDBC pool<br/>connections"]
    CP --> DB[("Database")]
    TP --> HC["HTTP client pool<br/>in-flight requests"]
    HC --> API["External API"]
    TP --> BR[("Broker / Remote workers")]
~~~

This is a conceptual diagram: not every job calls HTTP, JDBC, and a broker simultaneously. It illustrates that **a task accepted by the executor is not necessarily doing useful work**: a thread may be waiting on a DB connection, an HTTP response, a lock, or a message reply.

A long queue at the executor layer and a long queue at the JDBC pool layer have different root causes. When fixing a bottleneck, inspect the right queue instead of blindly raising `maxPoolSize`.

## 3. Worker Count in Each Spring Batch Model

Spring Batch scaling models have **different units of parallelization**.

| Model | Concurrent Unit of Work | How Concurrency Is Controlled | State/Checkpoint Concerns |
| --- | --- | --- | --- |
| Sequential chunk-oriented step | One chunk stream | Without an executor, typically runs sequentially | Single `StepExecution`; reader checkpoints are easier to control |
| **Multi-threaded step** | Multiple chunk tasks of the same step | `TaskExecutor` plus dispatch/repeat limits for the version | Multiple chunks typically share one `StepExecution`; reader/processor/writer must be thread-safe |
| **Parallel steps** | Independent step branches/flows | Split-flow executor and number of ready branches | Each step has its own `StepExecution` |
| **Local partitioning** | Multiple worker `StepExecution` instances in one JVM | `TaskExecutorPartitionHandler` / `taskExecutor` + partition count | Each partition has its own `StepExecution`/`ExecutionContext` |
| **Remote partitioning** | Worker `StepExecution` on separate JVMs/pods | Partition count, broker, consumer capacity, replica count | Shared `JobRepository`, stable partition names/checkpoints |
| **Remote chunking** | Chunk requests processed by worker processes | Message consumer concurrency, replica count, in-flight requests/backpressure | Manager reads items; request/reply, retries, and idempotency |

### 3.1. Multi-Threaded Step: Workers Are Chunk Tasks

A chunk-oriented step can dispatch multiple chunk-processing turns through a `TaskExecutor`. Chunks may complete **out of read order**.

~~~text
Shared StepExecution
  ├─ thread-1: chunk A -> commit
  ├─ thread-2: chunk B -> commit
  ├─ thread-3: chunk C -> commit
  └─ thread-4: chunk D -> commit
~~~

If using a `FlatFileItemReader` or `JdbcCursorItemReader` with a shared mutable cursor without proven thread safety, raising the pool from 1 to 8 can lose or duplicate items. `@StepScope` is scoped per **`StepExecution`**, and does not automatically create a separate reader for each chunk thread. Restart testing after out-of-order chunk commits is mandatory for stateful readers.

**Version note:** Spring Batch's `throttleLimit` was marked deprecated in the 5.x line. Effective concurrency can be bounded by the repeat operations/step implementation layer alongside the executor. When changing throttling behavior, consult the `StepBuilder.stepOperations(...)` and `RepeatOperations` APIs for your exact version rather than assuming `maxPoolSize` is the only limit.

### 3.2. Parallel Steps: Workers Are Independent Branches

A job with three independent branches—such as importing invoices, importing accounts, and importing price lists—can run `Step` executions in parallel flows. Even if the split-flow executor has 16 threads, **if only three branches are ready**, it cannot invent 13 additional branches of work.

Parallel steps fit when there are independent business pipelines. If all three branches hit the same database, connections and locks from all three steps still add up. Do not allocate up to 16 threads per branch while ignoring shared limits.

### 3.3. Local Partitioning: Workers Are StepExecutions

A manager splits data into 40 partitions. The executor has at most eight threads, so typically **no more than eight worker `StepExecution` instances** can execute concurrently on that executor; the rest wait their turn.

~~~text
P = 40 logical partitions
C = 8 concurrent worker StepExecutions
K = 500 items/chunk in each worker

Not:
  40 partitions = 40 threads
  or 500 items/chunk = 500 threads.
~~~

Each worker has its own `ExecutionContext`, allowing a `@StepScope` reader to be configured per file/ID range. This controls shard-level state far better than most multi-threaded steps sharing a cursor.

### 3.4. Remote Partitioning: Workers May Be Pods, Not Just Pod Count

Suppose there are six worker pods, each allowing its listener to process up to two concurrent `StepExecutionRequest` messages. **Configured maximum intake capacity** may be 12 requests, but **actual** concurrency is further bounded by ready partitions, resources/`StepExecution` ownership, and duplicate request handling.

If only eight partitions are pending, the system cannot usefully run 12 worker `StepExecution` instances. If each pod runs only one worker step at a time, six pods correspond to at most around six running partitions. Therefore, always record explicitly:

~~~text
remote worker replicas = 6
max concurrent step requests per replica = 2
configured execution capacity = 12
eligible partitions = 8
actual useful concurrency <= 8
~~~

Manager and workers must use compatible `JobRepository` metadata. Do not scale by letting two generations of workers concurrently process an old `StepExecution` after a manager restart without checking liveness/fencing.

### 3.5. Remote Chunking: Workers Are Consumers Processing Chunks

With RabbitMQ/JMS, the number of worker replicas, consumer threads **per replica**, and broker partitioning/routing produce concurrency. `Prefetch=100` can make a consumer hold many **unacknowledged** messages; it does **not** create 100 execution threads.

With a Kafka consumer group, the number of active consumers for a topic cannot usefully exceed its assigned partition count at that time; one consumer can hold many records without spawning a worker thread per record.

When scaling remote chunking, monitor **request queues, reply queues, correlation latency**, and worker idempotency. A chunk may be redelivered if a worker already committed to the DB but lost its reply or ACK.

## 4. ThreadPoolTaskExecutor Mechanics: Core, Max, and Queue

Spring Framework's `ThreadPoolTaskExecutor` wraps pooling mechanics similar to Java's `ThreadPoolExecutor`, with three critical parameters:

- `corePoolSize`: number of core threads maintained.
- `maxPoolSize`: maximum threads the executor can create.
- `queueCapacity`: number of tasks that can wait in the queue before the executor creates threads beyond core, according to the queue policy.

Suppose the configuration is:

~~~java
ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
executor.setCorePoolSize(4);
executor.setMaxPoolSize(12);
executor.setQueueCapacity(20);
executor.setThreadNamePrefix("batch-worker-");
executor.initialize();
~~~

Typical behavior for a `ThreadPoolExecutor` with a positive queue capacity:

1. The executor creates threads up to core as demand arrives.
2. Beyond core, new tasks are typically **placed in the queue** while space remains.
3. Once the queue is full and room remains to grow worker threads, the executor adds threads beyond core up to max.
4. Once both threads and queue are at capacity, new tasks are **rejected** according to the policy.

~~~text
corePoolSize = 4
maxPoolSize  = 12
queueCapacity = 20

  active<=4 -> excess tasks usually go into the queue
  queue full -> can create additional threads 5..12
  active=12 and queue=20 -> further submissions are rejected/handled by policy
~~~

**Common mistake:** configuring `core=4, max=32, queue=1000` and expecting 32 threads to immediately process the batch. With a deep queue, thread count can stay near core while 1,000 tasks wait; `maxPoolSize` is only reached once the queue is full. That is one reason why setting a "huge max" fails to speed up execution.

### 4.1. queueCapacity = 0 Is Not a Default Cure-All

`queueCapacity=0` makes the executor prefer handing tasks directly to threads rather than buffering in a positive-capacity queue, so threads can scale quickly up to `maxPoolSize`. However, if submissions exceed capacity, rejections also occur faster.

Do not set `queueCapacity=0` with an enormous or unbounded `maxPoolSize` just to avoid backlogs: the application can spawn too many threads, exhaust stack memory, thrash CPU/DB, and trigger retry storms. Whether the queue is small or large, you still need **downstream limits** and controlled rejection handling.

### 4.2. Is Queue Size Parallelism?

No. With `core=max=8` and `queue=64`:

- At most eight tasks execute concurrently in the pool.
- Up to 64 additional tasks can **wait** in the pool's queue.
- The sum 72 is not concurrency.
- Queued tasks still accumulate end-to-end latency and retain heap references.
- If a job must finish inside a short window, a deep queue can mask the fact that the system is already missing its SLA.

A task should count as "making progress" when it actually commits work, not merely when it is submitted successfully.

### 4.3. Rejection Policy and Backpressure

When the executor is saturated, `ThreadPoolExecutor.AbortPolicy` typically throws an exception, while `CallerRunsPolicy` shifts task execution onto the calling thread in certain situations. Understand the consequences:

| Policy | Typical Impact | Spring Batch Warning |
| --- | --- | --- |
| Explicit fail/reject | Signals immediately that work cannot be accepted, fitting designed retry/stop logic | Needed so the job reflects failures instead of silently losing work |
| Caller-runs | Slows the submitting thread, creating local backpressure | Can block the manager/step thread, affecting transactions/context and scheduling |
| Bounded queue | Limits task backlog; creates a pressure feedback point | Deep queues still add latency and consume heap |
| Unbounded thread growth | Temporarily appears to shrink the queue | Easily exceeds CPU, DB pool, memory, and API quotas |

Do not use `DiscardPolicy` or silent task-dropping mechanisms for batch processing unless a logic layer guarantees no data loss and proper error reporting. Spring Batch needs to know accurately which units of work executed.

## 5. Example Executor Configuration for Spring Batch 5.2.x

The examples below assume Spring Batch 5.2.x, Spring Boot 3.x, and Java 17+. Real applications must define `JobRepository`, a transaction manager, and actual readers/processors/writers.

### 5.1. Fixed Executor for a Multi-Threaded Step

~~~java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.ItemReader;
import org.springframework.batch.item.ItemWriter;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
public class BatchWorkerPoolConfig {

    @Bean("chunkTaskExecutor")
    public ThreadPoolTaskExecutor chunkTaskExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(8);
        executor.setThreadNamePrefix("batch-chunk-");
        executor.initialize();
        return executor;
    }

    @Bean
    public Step transformStep(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            ItemReader<InputRow> safeReader,
            ItemProcessor<InputRow, OutputRow> safeProcessor,
            ItemWriter<OutputRow> safeWriter,
            @Qualifier("chunkTaskExecutor")
                    ThreadPoolTaskExecutor executor) {

        return new StepBuilder("transformStep", jobRepository)
                .<InputRow, OutputRow>chunk(200, transactionManager)
                .reader(safeReader)
                .processor(safeProcessor)
                .writer(safeWriter)
                .taskExecutor(executor)
                .build();
    }
}
~~~

`InputRow`/`OutputRow` are project data types; this snippet illustrates step wiring rather than a standalone runnable app. Names like `safeReader`, `safeProcessor`, and `safeWriter` **do not guarantee thread safety** — each implementation must be verified.

Why start with `core=max=4`?

- Clear concurrency ceiling.
- No surprises from a positive queue preventing `maxPoolSize` from being utilized.
- Easy to benchmark 1/2/4/8 threads under controlled conditions.
- Possible to maintain separate configurations for different job workloads.
- Only consider elastic pools or scaling CPU/DB after measuring.

Do not enable multi-threading on a shared stateful `FlatFileItemReader`/`JdbcCursorItemReader` without verifying checkpoint/restart behavior. Synchronizing `read()` on a reader can avoid races in some cases but still risks becoming a bottleneck and affecting commit ordering. For shardable inputs, **partitioning with a per-`StepExecution` reader** is usually easier to reason about.

### 5.2. Executor for Local Partitioning

~~~java
@Bean("partitionExecutor")
public ThreadPoolTaskExecutor partitionExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(6);
    executor.setMaxPoolSize(6);
    executor.setQueueCapacity(12);
    executor.setThreadNamePrefix("batch-partition-");
    executor.initialize();
    return executor;
}

@Bean
public Step managerStep(
        JobRepository jobRepository,
        @Qualifier("orderPartitioner") Partitioner partitioner,
        @Qualifier("orderWorkerStep") Step workerStep,
        @Qualifier("partitionExecutor") ThreadPoolTaskExecutor executor) {

    return new StepBuilder("managerStep", jobRepository)
            .partitioner("orderWorkerStep", partitioner)
            .step(workerStep)
            .gridSize(24)
            .taskExecutor(executor)
            .build();
}
~~~

This snippet assumes imports for `Step`, `JobRepository`, `StepBuilder`, `Partitioner`, and annotations as in the previous example. With 24 logical partitions and a 6-thread executor, the manager can execute at most around six worker steps concurrently through this pool; remaining partitions wait. `gridSize(24)` is only a hint: the partitioner may inspect a fixed manifest and produce a different shard count.

Each worker typically has a `@StepScope` reader and an `ExecutionContext` holding its own file or range. That is the key difference from a multi-threaded step sharing reader state.

### 5.3. Should All Steps Share One Executor?

Sharing one pool can enforce a total thread cap and prevent over-allocating threads across many steps; however, if a long job holds all worker threads, urgent jobs can **starve**. Using **separate pools per workload/SLA** provides isolation, but total thread capacity can balloon when multiple jobs run simultaneously.

| Option | Benefit | Risk |
| --- | --- | --- |
| One shared bounded executor | Easy to control total thread ceiling | Starvation, hard to prioritize critical jobs |
| Separate pools per job/step | Isolation, simpler latency/SLA measurement | Multiple pools hitting max concurrently overload host/DB |
| Shared pool + admission control | Caps total in-flight work with priorities | Requires scheduling/fairness design |
| Autoscaled remote workers | Adds compute across pods | Downstream DB/API quotas accumulate; worker overlap/restarts |

When using multiple executors, calculate **total concurrent concurrency** across jobs whose windows can overlap, not just the largest single executor.

## 6. Distinguishing Thread Pools from JDBC Connection Pools

Suppose Spring Batch has 12 chunk workers, but the HikariCP datasource allows at most six connections:

~~~text
Executor: 12 running threads
  ├─ 6 threads holding JDBC connections
  └─ 6 threads may be waiting to borrow a connection

HikariCP: maximumPoolSize = 6
Database: also serving load from online traffic and JobRepository
~~~

If most chunks always need JDBC, raising worker threads from 12 to 24 may only increase `pending` and `connectionTimeout`. CPU can still remain low because threads are blocked.

### 6.1. Connections Needed Per Worker Are Not Always One

A worker may simultaneously need:

- One connection holding a JDBC cursor for the reader.
- One connection for the writer/chunk transaction.
- Another connection for auditing or calling a separate datasource.
- Metadata DB connections for `JobRepository` depending on infrastructure setup.
- HTTP/broker connections entirely separate from JDBC.

Depending on `JdbcCursorItemReader`, driver, transaction manager, and resource lifecycle, a reader cursor may hold one connection while the writer needs another. **Do not automatically set `HikariCP.maximumPoolSize = workerCount`**. Measure connection acquire/hold times in a realistic environment alongside transaction boundaries.

### 6.2. Calculating the System-Wide Budget

Suppose the database has a budget of **80 connections for the batch subsystem** after reserving capacity for online workloads.

There is one manager JVM with a max pool of 8 and 6 worker pods, each with HikariCP `maximumPoolSize=10`:

\[
C_{\text{configured}}=8+6\times10=68.
\]

The configured ceiling of 68 sits within the assumed budget of 80. However, this is only the **maximum connections those pools can open**; it does not prove the DB has enough CPU, IOPS, lock capacity, or query throughput for 68 connections.

If an autoscaler scales from 6 to 10 worker pods without shrinking per-pod pools, the ceiling grows to:

\[
C_{\text{configured,new}}=8+10\times10=108,
\]

exceeding the budget of 80. Therefore, worker autoscaling must enforce a **global DB connection budget** or explicit per-pod allocation rules.

### 6.3. Other Pools Also Have Their Own Ceilings

- HTTP clients have max connections per route/host and max in-flight limits.
- Kafka/RabbitMQ listener concurrency, prefetch, broker partitions, and rate limits impose additional bounds.
- File handles and OS descriptors have limits.
- The executor queue and JDBC pool pending count are two separate queues that must be observed independently.
- JVM heap limits item/chunk buffers when many workers hold data simultaneously.
- Thread stack memory grows with platform thread count (distinct from heap usage).

## 7. Sizing by Workload Type: CPU-Bound vs. I/O-Bound

There is no single "standard pool size" for every job. First classify how tasks spend time:

**CPU-bound:** most time is spent parsing, compressing, encrypting, computing, or transforming on the CPU. When a process is given four effective CPU cores, spawning 100 platform threads doing continuous computation generally will not multiply throughput by 25. Too many threads cause context switching, cache contention, and memory pressure.

**Blocking I/O-bound:** threads spend most of their time waiting on DB, HTTP, disk, or network; you can use more threads than CPU cores to hide wait times when downstream still has capacity.

**Mixed:** a chunk involves both CPU and I/O; measure and break down the actual time spent rather than seeing low average CPU and concluding threads must be increased.

### 7.1. Rule of Thumb for Blocking I/O

A starting formula:

\[
N_{\text{threads}}\approx
N_{\text{CPU}}\left(1+\frac{W}{C_{\text{cpu}}}\right),
\]

where `W` is blocking I/O wait time and `C_cpu` is average useful CPU time per task.

For example, a machine with 4 effective CPU cores, where each task uses 25 ms of CPU and waits 75 ms on I/O:

\[
N\approx4(1+75/25)=16\text{ threads}.
\]

**Do not blindly set `pool=16`**: this formula assumes independent tasks, no DB/API bottleneck, and no other contention. If an external API only allows 8 concurrent requests, or the JDBC pool is already exhausted, 16 threads may be too many.

In Kubernetes containers, use the **actual CPU quota/cgroup capacity allocated to the pod**, rather than reading `Runtime.availableProcessors()` and assuming the entire host node's CPU belongs to batch when configuration says otherwise.

### 7.2. Little's Law: Concurrency from Throughput and Latency

For a steady system layer:

\[
L=\lambda\times T,
\]

where:

- `L`: average number of in-flight requests/chunks.
- `\lambda`: completion rate of requests/chunks per second.
- `T`: time a request/chunk spends inside **the exact measured boundary** (seconds).

If 50 chunks/s are needed and each chunk takes an average of 0.2 s on a worker, average active chunks needed are roughly:

\[
L=50\times0.2=10.
\]

This is not the exact consumer count to deploy in production, because of p95/p99 variance, retries, queue waits, broker latency, and headroom. **Do not include queue waiting time in `T` and treat the resulting `L` as the number of threads to create**; distinguish in-flight work at workers from messages/tasks merely waiting.

### 7.3. Effective Limit Is the Minimum of Multiple Ceilings

A practical view:

\[
C_{\mathrm{effective}}\le
\min(
C_{\mathrm{ready\ work}},
C_{\mathrm{executor}},
C_{\mathrm{framework}},
C_{\mathrm{CPU/IO}},
C_{\mathrm{DB/API}},
C_{\mathrm{broker}}
).
\]

This expression is a conceptual model, not a formula for directly adding or subtracting mismatched units. When validating with metrics, convert each constraint into the same **unit of work/concurrency at the measured boundary**.

If the database has hit its IOPS ceiling, enlarging the thread pool will not raise `C_DB/API`. If there are 4 partitions and a 32-thread executor, `C_ready work` is at most 4.

## 8. From SLA to Worker Count

Suppose a job must process **1,200,000 items**. The end-to-end window is 40 minutes, allocating 5 minutes for preparation, 5 minutes for validation/publishing, and **30 minutes for processing**.

Required throughput over 30 minutes:

\[
R_{\mathrm{required}}=
\frac{1,200,000}{30\times60}
\approx667\text{ items/s}.
\]

A single-worker baseline achieves **120 committed items/s**, so ideal workers assuming linear scaling:

\[
C_{\mathrm{ideal}}=
\left\lceil\frac{667}{120}\right\rceil=6.
\]

However, six workers only have an ideal ceiling of `6×120=720` items/s — a thin margin, and throughput rarely scales linearly.

### 8.1. A Hypothetical Benchmark

| Concurrent Workers | Committed Throughput (items/s) | p95 Chunk Latency | JDBC Pending | Assessment |
| ---: | ---: | ---: | ---: | --- |
| 1 | 120 | 1.8 s | 0 | Baseline |
| 2 | 235 | 1.9 s | 0 | Nearly linear |
| 4 | 455 | 2.1 s | 0 | Headroom remaining |
| 6 | 610 | 2.8 s | 1 | Below 667 requirement |
| 8 | 690 | 3.6 s | 3 | Barely meets target, little recovery buffer |
| 10 | 708 | 5.4 s | 7 | Near DB saturation |
| 12 | 680 | 8.0 s | 11 | Adding workers lowers throughput |

These are **illustrative hypothetical numbers**, not a Spring Batch benchmark. At 8 workers, ideal item-processing time at measured throughput is:

\[
T\approx \frac{1,200,000}{690}
\approx1,739\text{ s}\approx29\text{ minutes}.
\]

That leaves only about one minute within the 30-minute processing window, unlikely to suffice for retries or a worker restart. Never declare an SLA "safe" just because a single sample run finished in 29 minutes.

To retain 20% spare capacity over minimum throughput, the design target could be roughly `667/0.8≈834` items/s. The benchmark table shows scaling to 12 workers **fails to reach** this target. Next steps should be optimizing queries/transactions, adding verified DB capacity, reducing API cost, or adjusting the work window — **not simply adding more threads**.

### 8.2. Checking Resources Before Choosing C

Suppose this workload also has these constraints:

- 8 effective CPU cores for the batch pod pool.
- DB budget of 24 connections for workers.
- Each worker can simultaneously require up to two JDBC connections in the current implementation.
- API limit of 30 in-flight requests.
- 16 ready logical partitions.

From the connection budget, a **conservative** worker limit is roughly `floor(24/2)=12` if a worker truly holds two connections simultaneously and all workers hit the DB together. Yet to hit 834 items/s, if each item makes an API call averaging 50 ms, then by Little's law:

\[
L_{\mathrm{API}}\approx834\times0.05=41.7
\]

average in-flight requests, **exceeding the API limit = 30**. At that point, the throughput target is infeasible with one API request per item at that latency, regardless of executor thread count. You must change the API strategy, cut latency, apply valid batching/caching, request higher quota, or revise the SLA.

These limits are **capacity-check assumptions**, not universal optimal numbers for all systems.

## 9. Chunk Size and Worker Count: Tune Two Dimensions Separately

With `chunk(200)` workers, 8 concurrent workers does not mean 1,600 items commit in **one shared transaction**. Each worker chunk has its own transaction. If each partition worker step processes chunks sequentially, there may be roughly eight concurrent chunk transactions, depending on resource lifecycles.

| Change | Potential Benefit | Risk |
| --- | --- | --- |
| Increase chunk size | Fewer commits/log overhead, larger JDBC batches | Higher memory, transaction duration, locks, rollback scope |
| Increase worker count | Hides I/O waits, uses more cores | DB/API contention, thread safety issues, queue/retry pressure |
| Increase partition count | Balances skew, keeps workers busy | Metadata/startup overhead, complex restart plans |
| Increase JDBC pool | Cuts connection wait times if DB has capacity | DB CPU/IOPS/locks may saturate |
| Increase broker consumers | Drains queue faster if workers+DB have capacity | Higher API/DB quota usage, redelivery, correlation overhead |

When benchmarking, **keep chunk size fixed** and test worker levels 1/2/4/8 first, then adjust chunk size based on transaction efficiency. Changing every parameter simultaneously makes it hard to identify why throughput changed.

### 9.1. Buffer Memory Grows with Concurrency

For example, if each processed item averages 8 KiB, chunk size is 500, and concurrency is 12:

\[
M_{\mathrm{payload}}\approx
12\times500\times8\text{ KiB}
=48,000\text{ KiB}\approx46.9\text{ MiB}.
\]

This covers only logical payload size, **excluding** object overhead, input/processed copies, reader buffers, transaction resources, JDBC driver buffers, serialization, and GC. If items are much larger images or JSON documents, concurrency can trigger JVM OOM before CPU or DB hits its ceiling.

### 9.2. High Partition Count Is Not High Concurrency

If `P=1,000` partitions exist but the executor has 8 threads, concurrent worker `StepExecution` instances on that executor remain capped around 8. The rest queue sequentially across waves. Too many tiny partitions can make `StepExecution`, `ExecutionContext`, reader open/close, and `JobRepository` metadata overhead dominate runtime. Thus pool tuning always requires sensible partition granularity.

## 10. Thread Safety When Increasing Workers

Increasing threads inside the same JVM changes assumptions about shared mutable state.

### 10.1. Reader, Processor, Writer

| Component | Problem When the Same Instance Is Called Concurrently | Mitigation |
| --- | --- | --- |
| Stateful `ItemReader` | Cursor, page index, or buffer suffers data races | Prove thread safety; synchronize `read` when appropriate or split into per-partition readers |
| `ItemProcessor` | Mutable counters, cache, `currentItem` | Stateless/immutable design, thread-safe clients |
| `ItemWriter` | Shared buffer, transaction state, or updating the same row | Thread-safe implementation, DB transactions, unique keys/versions |
| Listeners | Counters, mutable diagnostic state | Concurrency-safe metrics, log per `StepExecution` |
| `ExecutionContext` | Multiple threads writing the same key without a contract | Do not mutate shared state outside the designed lifecycle |
| HTTP clients | Small pool/rate limit, not thread-safe | Contract-compliant client, bounded in-flight and timeouts |

Example of **unsafe** code:

~~~java
public final class UnsafeProcessor
        implements ItemProcessor<InputRow, OutputRow> {

    private long processed; // unsynchronized, not transaction-aware

    @Override
    public OutputRow process(InputRow row) {
        processed++;
        return transform(row);
    }
}
~~~

Replacing `long` with `AtomicLong` only fixes one kind of data race; it **does not** make the counter equal committed item count. The counter can increment before rollback/retry, resets on JVM restart, and does not reconcile against actual output.

### 10.2. StepScope Is Per StepExecution, Not Per Thread

In a multi-threaded step, multiple chunk threads typically share **the same `StepExecution`**, so `@StepScope` does not automatically create a separate reader instance per thread. With partitioning, each partition has its **own `StepExecution`**; a `@StepScope` reader gets a dedicated context per partition, which is much friendlier for checkpointing. Shared singleton writers/services must still be verified for thread safety.

### 10.3. Commit Order Is No Longer Guaranteed

Two chunks or two partitions may commit out of order. If the same account receives version 1 and version 2 updates from two workers, the older update committing later can overwrite the newer result. Partition by key, apply optimistic locking/version checks, or enforce appropriate business rules; do not rely on reader delivery order.

### 10.4. Idempotency Is a Prerequisite for Retry/Restart

For instance, `UPDATE balance = balance + amount` is not idempotent: a retried worker can credit the balance twice. For deterministic outcomes keyed by business ID, use unique constraints and source-version upserts where valid. Side effects outside the DB transaction must use idempotency keys/outbox or compensating/reconciliation mechanisms.

**High worker counts do not make a non-idempotent operation safe.** They increase the probability of races, locks, and timeouts and make failures harder to reproduce.

## 11. Deadlocks and Starvation Caused by Pool Configuration

### 11.1. Thread Starvation

Suppose an executor has 4 threads. Each task holds a thread, submits a child task **to the exact same executor**, and then calls `future.get()` to wait. If all 4 parent tasks are waiting, no free thread remains to run the child tasks. The child tasks sit in the queue and the system can **hang forever**.

~~~text
Pool max = 4
thread-1: parent A -> waits child A (queued)
thread-2: parent B -> waits child B (queued)
thread-3: parent C -> waits child C (queued)
thread-4: parent D -> waits child D (queued)

No free thread to execute children -> starvation deadlock
~~~

Solution: avoid nested blocking submissions into the same exhaustible pool; use separate executors, non-blocking execution, or provably bounded thread/queue/timeout isolation.

### 11.2. Holding JDBC Connections While Waiting on External I/O

If a transaction acquires a DB connection and then makes an HTTP API call taking 3 seconds, 8 workers can hold all 8 connections while DB CPU sits idle. Other workers wait to borrow connections and the job slows down. You cannot simply raise the pool to 50 if the DB is constrained.

Inspect transaction boundaries and separate API calls from JDBC connection-holding regions if your retry/idempotency model permits. Any transaction scope change must be carefully reviewed because failures between the API and DB can leave the two systems out of sync.

### 11.3. Overlapping Scheduled Jobs

Two jobs running in overlapping windows, each with `pool max=12`, can create up to 24 executor threads on the same pod — excluding Step threads, framework infrastructure, and application threads. If both share Hikari `pool max=12` and DB quotas are tighter, they can contend for connections and raise missed deadlines.

Apply scheduler-level admission control, concurrency budgets per `JobInstance`, or priority-based workload isolation. Do not rely solely on each job having a "properly sized private pool."

## 12. Multi-Layer Backpressure

**Backpressure** limits the rate of work generation when downstream is processing slowly, preventing wait times from turning into unbounded backlogs.

~~~mermaid
flowchart LR
    M["Manager dispatch"] --> Q["Bounded task/request queue"]
    Q --> W["Bounded workers"]
    W --> D["DB / HTTP / Broker capacity"]
    D --> W
    W --> A["Completion / reply / commit"]
    A --> M
~~~

In multi-threaded steps/local partitioning, a bounded-queue `ThreadPoolTaskExecutor` provides one admission layer. However, if the step layer keeps submitting or pending counts grow large, you still must understand how the framework handles rejections and limits repeat operations.

In remote chunking, the manager must cap **in-flight chunk requests** and backlog depth; each worker replica must bound consumer concurrency/prefetch and DB connections. In remote partitioning, partition requests must be bounded/coordinated with worker capacity and `JobRepository`.

### 12.1. What Is Not Effective Backpressure

- Unbounded queues with no alerts.
- Infinite retries when an API returns 429 or the DB times out.
- Autoscaling pods based on queue depth without factoring in DB connection budgets.
- Continuously raising `maxPoolSize` simply because the queue still has items.
- Dropping rejected tasks and letting the job report success.
- Using large broker prefetch and assuming you have many consumers.

### 12.2. What Helps

- Bounded executor queues and explicit rejection handling.
- Limiting in-flight requests with semaphores/bulkheads/rate limiters where appropriate.
- Exponential backoff with jitter for transient errors and finite retry budgets.
- Autoscaling constrained by a **global downstream budget ceiling**.
- Measuring queue age, not just queue length.
- Separating priority workloads so urgent jobs do not starve.
- Observable stops/failures instead of silently dropping work.

## 13. Do Thread Pools Solve CPU Core Limits?

No. A pool schedules Java tasks; CPU processing capacity is determined by cores/quotas, caches, memory bandwidth, GC, and SIMD/vectorization/algorithms.

### 13.1. CPU-Bound

If a JVM is allocated 4 cores and is already near 400% host-equivalent CPU or saturated on its cgroup CPU quota, increasing from 4 to 16 runnable platform threads does not materialize 12 extra cores. There might be a tiny gain during brief I/O pauses, or throughput may drop due to context switching.

### 13.2. Blocking I/O-Bound

If threads spend most of their time waiting on the network, the pool can exceed core count when the DB/API still has capacity. However, distinguish:

- **Overlap-friendly waits:** external APIs responding independently with spare quota.
- **Scarce-resource waits:** Hikari pending due to connection exhaustion, long DB lock waits.
- **Failure waits:** retries/backoff, dead-lettering, broker outages.

Only the first case clearly benefits from added concurrency. The latter two usually require fixing source/target bottlenecks or admission control.

### 13.3. Virtual Threads Do Not Create Downstream Capacity

On Java 21+, virtual threads can reduce the cost of maintaining many **blocking I/O** operations in certain setups. However:

- They do not make CPU-bound work exceed cores/quotas.
- They do not create extra JDBC connections or raise API quotas.
- They do not automatically fix thread safety or checkpoint/restart logic.
- They do not replace in-flight limits and backpressure.
- You must verify compatibility with Spring Batch, Spring Framework, libraries/drivers, and actual blocking mechanisms.

This lesson uses platform-thread `ThreadPoolTaskExecutor` as an operationally straightforward baseline for Spring Batch 5.2.x/Java 17+. If using virtual threads, evaluate them against your exact Java/Spring versions and keep semaphores/rate limiters to avoid oversubscribing the database.

## 14. Worker Count and Restartability

More workers deliver higher throughput, yet **failure scope and checkpointing** change by model.

| Model | When One Worker Fails | What Must Be Verified |
| --- | --- | --- |
| Multi-threaded step | One chunk fails/rolls back in shared `StepExecution` | Do shared reader state and out-of-order commits lose/duplicate items? |
| Local partitioning | One partition `StepExecution` fails (`FAILED`) | Restart targets the right partition; context/reader state is immutable |
| Remote partitioning | Worker pod dies mid-`StepExecution` | Old worker has stopped, `JobRepository` status is accurate, no two generations run together |
| Remote chunking | Worker wrote data but reply/ACK was lost | Request redelivery causes no duplicate effects; manager correlation is accurate |
| Parallel steps | One branch fails | Are already `COMPLETED` branches prevented from re-running or causing side effects? |

### 14.1. The "Scale Up During Restart" Trap

Suppose the manager created 32 partitions and 8 workers; one partition failed. On restart, you can scale worker pods to 16 to recover faster, **but do not change the names/ranges of the existing 32 partitions**. Partition names and `ExecutionContext` are used to match state in `JobRepository`.

Changing `gridSize`, shard counts, and mappings to match the new worker count within the same `JobInstance` can corrupt checkpoints or overlap data. Scaling execution capacity is distinct from repartitioning a snapshot.

### 14.2. Stale Workers Still Running

If the manager times out while a remote worker is still writing to the DB, launching a new worker for the same partition without checks can cause **double execution**. Use liveness/ownership checks, fencing tokens where needed, idempotent writers, and pre-restart runbooks. Never manually edit `BATCH_STEP_EXECUTION.STATUS` to "mark completed" without reconciling outputs.

### 14.3. Graceful Shutdown

When deploying or scaling down:

1. Stop accepting new work via listener/scheduler mechanisms.
2. Give in-flight chunks/partitions a chance to complete or stop per Spring Batch's contract.
3. Wait a bounded time and log state/timeouts.
4. Never let messages ACK early before business outputs commit.
5. If forced to kill the process, restart using metadata + idempotency; do not assume uncommitted work produced zero side effects.

`ThreadPoolTaskExecutor` offers lifecycle settings like `setWaitForTasksToCompleteOnShutdown` and `setAwaitTerminationSeconds`, but their usage must align with actual termination/grace periods. Do not assume calling `shutdown()` guarantees all remote workers also stopped.

## 15. Observability: Measure Effectiveness, Not Just Thread Counts

Collect metrics across **the executor, Batch, datasources, and downstream**:

| Layer | Metrics | Signals |
| --- | --- | --- |
| Executor | `poolSize`, `activeCount`, queue size, completed tasks, rejected tasks | Is the pool saturated, queue growing, or starving? |
| Spring Batch | `readCount`, `writeCount`, `commitCount`, `rollbackCount`, skip/retry | Is progress sustainable or rolling back repeatedly? |
| Throughput | **Committed items/s** and bytes/s | Does adding threads actually raise real output? |
| Chunk latency | p50/p95/p99, read/process/write/commit time | Where is the bottleneck, and is the tail degrading? |
| HikariCP | Active/idle/pending, acquire latency, timeout count | Are threads waiting for connections or is the DB strained? |
| Database | CPU, IOPS, lock waits, query latency, WAL/redo, transaction time | Has the DB reached saturation? |
| HTTP | In-flight, p95/p99 latency, 429/503, retry rate | Are quotas/rate limits blocking scaling? |
| Broker | Ready/unacked messages, oldest age, redeliveries, DLQ, reply lag | Are remote workers or routing slow? |
| JVM/OS | CPU quota, RSS/heap, GC pauses, thread count, context switches | Are CPU/memory oversubscribed? |
| Data quality | Unique business keys, missing keys, totals/checksums | Are races/restarts corrupting data? |
| SLA | Remaining work, ETA, processing window, recovery buffer | Is sustainable throughput achieved? |

Exact Micrometer/Actuator metric names depend on version and enabled instrumentation. `ThreadPoolTaskExecutor` can expose pool metrics, though not every executor or broker exports identical metrics. Attach `jobExecutionId`/`stepExecutionId` and partition names to logs/traces for investigation, and avoid metric labels with individual item IDs due to high cardinality.

### 15.1. Inspect Queue and Throughput Together

| Executor Active | Queue Depth | Committed Throughput | Likely Situation |
| --- | --- | --- | --- |
| Low | High | Low | Restrictive dispatch/pool config, stuck tasks, thread starvation |
| High | High | Low | Threads waiting on DB/API/locks or heavy retries |
| High | Near 0 | High | Pool busy and work steadily consumed |
| Low | Near 0 | Low | Insufficient work, slow reader/manager dispatch, or job nearly done |
| High | High | High but p99 rising | Backlog/timeout risk; inspect SLA and recovery buffer |

You cannot conclude from one row of the table alone; combine CPU, DB waits, pool pending, and retries. For instance, `active=8` does not prove 8 useful workers if all 8 are blocked inside `getConnection()`.

### 15.2. Compute ETA from Remaining Work

A basic ETA:

\[
ETA_{\mathrm{seconds}}\approx
\frac{\text{remaining valid items}}
     {\text{recent committed items per second}}.
\]

When partitions are skewed, an average ETA can be overly optimistic if one huge shard remains running sequentially. Include validation/publishing time and a recovery buffer when checking deadlines, track the longest-running partition, and alert **at-risk** before the job becomes `FAILED`.

## 16. Benchmark Plan for Choosing Worker Count

Follow this order to reduce noise:

1. **Lock a data snapshot** and independent expected outputs (IDs/totals/checksums).
2. **Run 1 worker** to measure per-chunk CPU, I/O, DB connection hold time, and baseline committed throughput.
3. **Fix chunk size**, e.g., 200, without changing it simultaneously.
4. **Sweep concurrency 1 → 2 → 4 → 6 → 8 → 10**, keeping workload and background DB load consistent.
5. For each level, record total duration, p95/p99, Hikari pending, CPU, locks, retries, and output reconciliation.
6. Identify where throughput gains flatten while latency/timeouts spike — **the practical saturation point**.
7. If partitioning, tune partition count `P` independently of worker concurrency `C` to reduce skew without creating too many tiny partitions.
8. Test **peak data**, skew, backfills, overlapping jobs, and downstream faults.
9. Test **process crash/restart**, ensuring higher concurrency causes no duplicate/missing business effects.
10. Pick the configuration meeting the deadline **with headroom**, documenting resource assumptions and scale-down runbooks.

### 16.1. Sample Experiment Matrix

| Run | Chunk Size K | Partition Count P | Concurrent Workers C | Measurements to Watch |
| --- | ---: | ---: | ---: | --- |
| A | 200 | 32 | 1 | Baseline |
| B | 200 | 32 | 2 | Does throughput nearly double? |
| C | 200 | 32 | 4 | Are DB/pools beginning to strain? |
| D | 200 | 32 | 8 | Do p95/p99 and retries spike? |
| E | 200 | 64 | 8 | Do finer partitions reduce skew? |
| F | 500 | 64 | 8 | Does commit overhead drop, and how do memory/locks behave? |

Only compare throughput across runs when inputs and external conditions are controlled. If multiple runs write to the same output table, use separate snapshots/output namespaces or controlled resets; never let leftover results produce false speedups.

### 16.2. Verify the True Completion Criteria

Technical job success is not enough:

~~~text
Completed item count and distinct business IDs
    == expected snapshot values

No missing IDs
No duplicate business side effects
No stale-version overwrites
Restarted run final output == clean-run final output
SLA including validation/publish/recovery budget is met
~~~

`readCount` can inflate due to retries and rollbacks, so never rely solely on `readCount/s` as sustainable processed throughput.

## 17. Troubleshooting Scenarios

| Symptom | Possible Cause | Investigation Before Tuning |
| --- | --- | --- |
| `maxPoolSize` raised yet pool keeps only core threads | Positive queue still has space; executor prefers queuing | Check `corePoolSize`, queue depth, submission rate |
| High active threads, low CPU, high Hikari pending | Threads waiting on JDBC connections | Measure connection hold time, DB waits, optimize transaction/pool budget |
| CPU quota pegged, throughput drops when adding threads | CPU-bound oversubscription | Lower concurrency, optimize algorithms, or allocate more CPU |
| Deep broker queue, idle workers | Routing/consumer/prefetch/deserialization error | Check listeners, queue bindings, consumer health |
| Deep broker queue, busy workers, high DB locks | Writer DB is the bottleneck | Reduce in-flight work, optimize SQL/indexes/locks |
| Sharp rise in p99 chunk latency | Contention, GC, slow external calls | Analyze thread dumps, DB/APM traces, and GC |
| Thread pool rejected tasks | Pool + queue saturated | Admission/backpressure, clear error handling, never drop work |
| Worker pods scaled up yet DB timeouts rise | Total connection quota exceeded | Calculate `replicas × pool per pod` plus background load |
| One partition runs endlessly while threads sit idle | Partition skew or hot keys | Inspect shard sizes, query plans, and per-partition metrics |
| Job restart loses/duplicates items | Unsafe reader/`ExecutionContext`, non-idempotent writer | Pause publishing, reconcile checkpoints and outputs |
| Scale down causes duplicate requests | Worker ACK/reply/commit out of sync | Inspect broker redelivery, idempotency, graceful shutdown |

### 17.1. Safe Concurrency Scale-Up Runbook

- Record current configuration and baseline measurements.
- Confirm genuine CPU/DB/API headroom and identify the current bottleneck.
- Change **one parameter** slightly (e.g., workers 4 → 6) and canary on a representative snapshot.
- Monitor queue depth/age, committed throughput, p99, Hikari pending, rollbacks/retries.
- Verify output correctness and restart testing.
- If throughput does not improve or errors increase, roll back to the previous configuration.
- When changing remote worker count between restarts, keep the partition plan, names, and `ExecutionContext` stable.

## 18. Common Misconceptions

| Claim | Correction |
| --- | --- |
| "Pool max=32 means 32 threads run immediately." | The queue may absorb tasks before the pool scales past core. |
| "Queue capacity=100 means concurrency=100." | The queue holds waiting tasks; it does not run them in parallel. |
| "gridSize=64 means 64 workers." | Grid size is a partition-count hint; worker concurrency is a separate variable. |
| "Chunk size=1000 means 1000 threads." | Chunk size is the commit boundary for items. |
| "8 workers need exactly 8 JDBC connections." | Readers/writers/`JobRepository` may need multiple connections or hold them longer. |
| "Adding threads always speeds up the job." | Only when CPU/DB/API are unsaturated and work is truly independent. |
| "@StepScope creates a separate reader per chunk thread." | It scopes per `StepExecution`, not per thread. |
| "Prefetch=100 means 100 consumers processing." | Prefetch is merely how many messages the broker delivers ahead of ACKs. |
| "Autoscaling pods does not affect the database." | Total JDBC pools and transaction concurrency scale with replicas. |
| "AtomicLong counter equals committed item count." | Rollbacks/retries skew counters, and values are lost on restart. |
| "A bounded thread pool is enough backpressure system-wide." | Broker backlogs, JDBC pending waits, API queues, and retries can still build up. |
| "Virtual threads will fix every bottleneck." | They do not add CPU, DB connections, or API quotas. |
| "Job COMPLETED means worker count is optimal." | You must verify SLA headroom, throughput, cost, and data correctness. |

## 19. Pre-Production Checklist

- [ ] Clearly defined worker count according to the **specific execution model**.
- [ ] Baseline committed throughput and end-to-end processing SLA established.
- [ ] `corePoolSize`, `maxPoolSize`, and `queueCapacity` configured with bounds; thread growth and rejection conditions understood.
- [ ] `gridSize`, partition count, chunk size, and worker concurrency are not conflated.
- [ ] CPU/quota, RAM, JDBC pool, and API/broker limits calculated **cluster-wide**.
- [ ] Readers/processors/writers/listeners are concurrency-safe across shared scopes.
- [ ] Worker `StepExecution` uses isolated per-partition contexts where state isolation is needed.
- [ ] Checkpoint/restart tested after rollbacks and process crashes.
- [ ] Writers are idempotent or protected against duplicate side effects.
- [ ] Queues/backpressure/rate limits, bounded retries, and DLQs configured for remote topologies.
- [ ] Tested C=1/2/4/8 with fixed chunk size and input, measuring the saturation point.
- [ ] Measured p95/p99 chunk latency, Hikari pending, DB locks, GC, and queue age.
- [ ] Tested concurrent overlapping jobs, peak/backfill runs, and partition skew.
- [ ] Alerts configured for at-risk ETA, retry storms, pool exhaustion, and rejected tasks.
- [ ] Runbooks ready for scaling concurrency up/down, graceful shutdown, fencing stale workers, and config rollback.
- [ ] Partition identities/manifests are not altered solely to raise worker count during a restart.

## 20. Self-Check Questions

1. Why might `maxPoolSize=32` still result in the executor running only 4 threads?
2. Does `queueCapacity=20` mean the executor runs 20 additional tasks concurrently?
3. With 40 partitions, an 8-thread local executor, and `chunk(500)`, roughly how many worker `StepExecution` instances can be active at most?
4. When should you use more threads than CPU cores? When can doing so be harmful?
5. Does `@StepScope` create a dedicated reader for each chunk thread in a multi-threaded step?
6. With 6 worker pods each using Hikari pool max=10 and a manager pool max=8, what is the total configured ceiling?
7. Needing 50 chunks/s with an average worker processing latency of 0.2s, what is the average number of in-flight chunks per Little's law?
8. An executor shows active=12, low CPU, yet high Hikari pending. What should you investigate before adding more threads?
9. Why does remote chunking `prefetch=100` not create 100 worker threads?
10. With 4 partitions and 32 remote worker replicas, can 32 useful `StepExecution` instances run concurrently?
11. How can raising chunk size from 200 to 1,000 both help and hurt?
12. A worker is retried after successfully sending an email but before updating its checkpoint. How do you avoid sending two emails?
13. Why can increasing pod count without budgeting total DB connections reduce throughput?
14. A job reaches 667 items/s when the SLA requires 667 items/s and restarts typically take 3–5 minutes. Is there enough headroom?
15. Why is changing `gridSize` and partition mappings during a restart of the same `JobInstance` dangerous?
16. What are the first three metrics to inspect when adding threads fails to raise throughput?
17. Why is `readCount`/second not a standalone metric for measuring speedup?
18. What should you test when sharing one executor across multiple jobs in the same window?

**Answer hints:** (1) With a positive queue, tasks are queued before the pool grows past core. (2) No, it holds waiting tasks. (3) Around eight, depending on dispatch mechanics. (4) Blocking I/O with downstream headroom; harmful when CPU/DB/API are saturated. (5) No, scope is per `StepExecution`. (6) `6×10+8=68`. (7) 10. (8) Connection hold/acquire times, DB locks, and transaction boundaries. (9) Prefetch is outstanding deliveries, not consumers. (10) No if only four partitions are ready. (11) Reduces commit overhead but increases memory/lock/rollback scope. (12) Idempotency keys/outbox or target-side deduplication. (13) `replicas × pool` can exceed budget and increase lock contention. (14) No, recovery/validation buffers must still be subtracted. (15) Metadata/checkpoints are bound to the old identity plan. (16) Executor queue/active, DB pool pending/locks, CPU/API latency. (17) Retries/rollbacks and read-ahead may not produce committed output. (18) Starvation/fairness, total concurrency, shared DB/CPU, and behavior when one job monopolizes all threads.

## References

- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): multi-threaded steps, parallel flows, partitioning, remote processing.
- [Spring Batch 5.2 Reference — Scaling](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): local/remote concurrency configuration and `throttleLimit` notes.
- [Spring Framework Reference — Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html): `ThreadPoolTaskExecutor` and task execution mechanics.
- [Spring Framework Javadoc — ThreadPoolTaskExecutor](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/scheduling/concurrent/ThreadPoolTaskExecutor.html): `corePoolSize`, `maxPoolSize`, `queueCapacity`, and monitoring.
- [Java SE — ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html): queuing policies and thread creation/rejection.
- [Spring Batch Reference — Step Scope and Late Binding](https://docs.spring.io/spring-batch/reference/step/late-binding.html): `@StepScope` and `ExecutionContext`.
- [Spring Batch Reference — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/restart.html): checkpoints and restarts.
- [HikariCP — About Pool Sizing](https://github.com/brettwooldridge/HikariCP/wiki/About-Pool-Sizing): why more DB connections do not mean higher throughput.

**Key takeaway:** **The thread pool is a scheduling mechanism; worker count is the actual concurrency of the right unit of work; database/API resource pools are separate limits.** Distinguish core/max/queue from `gridSize` and chunk size, scale concurrency against throughput/SLA while always summing CPU, JDBC connections, and broker/API quotas across the entire cluster. A good configuration is not the one with the most threads, but the one that **completes work with accurate data, restarts safely, keeps headroom for incidents, and avoids saturating shared resources**.
