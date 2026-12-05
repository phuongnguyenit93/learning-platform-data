# Distinguishing CPU-bound and IO-bound Workloads

## 1. Demand Analysis Before Scaling Spring Batch

A Spring Batch job processing two million transactions in four hours will not necessarily run four times faster when scaled from one to four threads. If threads spend most of their time waiting on the database, adding threads can help utilize that wait time. If CPU is already saturated, adding threads beyond available hardware capacity only introduces extra context switching and contention. If the database is locked or the connection pool is exhausted, adding threads can make the system slower in both cases.

In the **Demand Analysis** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module, **distinguishing CPU-bound from IO-bound workloads** is the first step toward choosing the right multi-threaded step, parallel steps, partitioning, or distributed processing model. The goal is to measure the bottleneck, understand its impact on thread safety, retry/restart, and operations, and then choose an architecture based on actual CPU, memory, I/O, connections, and recovery capabilities.

The two terms describe **the resource currently limiting throughput**, not permanent labels of an application:

- **CPU-bound**: a significant portion of the workload's time uses CPU for computation, data transformation, encryption, compression, parsing, or complex validation. Increasing available CPU capacity or reducing computation can noticeably improve throughput.
- **IO-bound**: the workload frequently waits on I/O operations such as reading files, querying databases, writing results, calling APIs, or transferring data over the network. CPU may sit idle while threads wait.
- **Mixed workload**: a pipeline with multiple distinct stages. The reader may wait on the database, the processor may burn CPU, and the writer may wait on commits. The bottleneck can shift when concurrency changes or when one stage is optimized.

**Key takeaway:** classify through **measurement under representative load**, not simply by looking at the names `ItemReader` or `ItemProcessor`.

## 2. Signs for Identifying CPU-bound vs. IO-bound

| Perspective | Typical CPU-bound | Typical IO-bound | Things to Watch |
|---|---|---|---|
| CPU utilization | Near core/quota limit for sustained periods | Spare CPU available while the job is slow | Low CPU can also be caused by locks, pauses, or a single sequential thread |
| Thread state | Many `RUNNABLE` threads actively using CPU | Many threads waiting on sockets, disk, database, or pools | `RUNNABLE` in the JVM does not by itself prove active computation |
| Profiling | Many CPU samples in parsers, algorithms, serialization | High wall-clock time in JDBC, network, file I/O | CPU profiles and wall-clock profiles must be read separately |
| When adding threads | Scales up near the useful core count then saturates | Can continue scaling up to I/O or dependency limits | Connection pools, rate limits, and locks can block speedup |
| When increasing CPU quota/cores | Can improve if genuinely CPU-starved | Usually little effect when I/O is the bottleneck | GC and CPU throttling complicate diagnosis |
| When optimizing queries/batch writes | Minimal effect if SQL time is already small | Can yield large improvements | Must verify with query timings and execution plans |
| Scaling risks | GC, memory, context switching | DB saturation, connection timeouts, locks, and API overload | Both risk groups can appear at the same time |

Example of **CPU-bound**:

~~~java
public class RiskScoringProcessor
        implements ItemProcessor<Order, ScoredOrder> {

    @Override
    public ScoredOrder process(Order order) {
        // Assume the scoring engine performs heavy CPU computation,
        // without calling remote services or the database in this calculation.
        double score = riskEngine.calculate(order);
        return new ScoredOrder(order.id(), score);
    }
}
~~~

In this example, `riskEngine` is only an illustrative dependency. Heavy computation loops, allocations, and transformations causing `process(...)` to consume most of the CPU time is a symptom to verify with a profiler.

Example of **IO-bound**:

~~~java
public class CustomerLookupProcessor
        implements ItemProcessor<Order, EnrichedOrder> {

    @Override
    public EnrichedOrder process(Order order) {
        // Most of the wall time may be spent in the remote call.
        Customer customer = customerClient.fetch(order.customerId());
        return new EnrichedOrder(order, customer);
    }
}
~~~

Here `customerClient` is an illustrative business client; if it uses synchronous HTTP, each call can block a worker thread while waiting on the network. However, if the remote service rate-limits requests or is slow because it lacks CPU itself, adding Spring Batch threads may not generate additional throughput.

## 3. Inspect the Entire Pipeline, Not a Single Step

With a chunk-oriented step, a chunk goes through reading, processing, writing, and committing. Each stage has a different type of wait or cost.

~~~mermaid
flowchart LR
    A["Input: file / DB / API"] --> B["ItemReader"]
    B --> C["ItemProcessor"]
    C --> D["ItemWriter"]
    D --> E["Transaction commit"]
    B -.-> F["DB / file / network wait"]
    C -.-> G["CPU / allocation / GC"]
    D -.-> H["DB / downstream I/O"]
    E -.-> I["WAL / lock / fsync"]
~~~

For example, a single thread reads 1,000 records, processes 1,000 records, and writes them in chunks:

| Stage | Measured Wall Time | Signal |
|---|---:|---|
| Data read | 2.5 seconds | Waiting on query or socket |
| Processing | 8.0 seconds | CPU busy computing |
| Write + commit | 4.0 seconds | Waiting on I/O and transaction |
| Other | 0.5 seconds | Opening reader, framework loop, scheduling |
| **Total** | **15.0 seconds** | Mixed workload |

The numbers above are **illustrative for a single sequential run**, not a standard Spring Batch ratio. If most time is spent in the processor, start with CPU profiling; if most time is spent in JDBC, analyze SQL and the database. Once parallelism is increased, wait intervals can overlap and total time is no longer simply the sum of individual stage times.

With a multi-threaded step, reader/processor/writer execute across worker threads; with partitioning, each partition has its own `StepExecution`; with parallel steps, different steps run in independent flows. **Every form of parallelism is still constrained by shared resources.**

## 4. Measuring Bottlenecks with Comparable Metrics

### 4.1. Core Metrics

Establish a baseline with **one worker**, then measure before increasing concurrency.

| Category | Metrics to Record | Question Answered |
|---|---|---|
| Batch results | `readCount`, `writeCount`, `filterCount`, `skipCount`, `rollbackCount` | How many items passed through the pipeline, were filtered, skipped, or rolled back? |
| Timing | `JobExecution`/`StepExecution` duration, per-chunk time, p95/p99 when needed | Which stage is making the job slow? |
| Throughput | Items/second, bytes/second, chunks/second | Does adding workers produce more valid output? |
| CPU | Process CPU, core utilization, CPU throttling, GC CPU/time | Is the job short on compute capacity? |
| Memory | Heap, allocation rate, GC pauses, RSS, OOM | Does parallelism increase allocation pressure? |
| Executor | Active threads, queue length, rejections, task wait time | Are workers short on threads or queuing up? |
| Database | Query latency, DB CPU, wait events, locks, connection pool active/idle/wait | Is the job waiting on data resources? |
| Network / disk | RTT, bytes, IOPS, throughput, throttling | Which I/O channel is the limit? |

**Throughput** is commonly calculated as:

\[
\text{write throughput} = \frac{\text{successfully written items in the measurement window}}{\text{seconds in the measurement window}}
\]

For jobs whose `ItemProcessor` filters items (returns `null`) or configures skips, items read **do not equal** items written. If a writer writes multiple records per item or writes to different systems, define a throughput unit that fits the business domain.

CPU utilization should be interpreted against the **CPU quota/cores available to the process or container**, rather than only the host's total physical CPU. For example, a container capped at two vCPUs can be completely saturated even while a 32-core host dashboard reports very low overall CPU.

### 4.2. Distinguishing CPU Time from Wall-Clock Time

- **Wall-clock time** is the elapsed time from the start to the end of an operation. It includes computation, I/O waits, locks, scheduling, and pauses.
- **CPU time** is the amount of time the CPU actually spends executing the thread's or process's code during that interval. It excludes most time spent blocked waiting on I/O.

For example, an operation taking 100 ms wall-clock time while using only 4 ms of CPU is very likely waiting on a resource or being delayed. Conversely, an operation taking 100 ms wall-clock time and consuming nearly 100 ms of CPU on one thread may be CPU-heavy. Never conclude from a single sample: measure across multiple runs and rule out warmup, GC, lock contention, and external bottlenecks.

**Common observability tools:**

- **Java Flight Recorder (JFR)** or profilers supporting CPU sampling, allocation, and wait events: reveals CPU-heavy call stacks, GC, and blocking behavior.
- **Thread dumps** captured at multiple timestamps: helps detect threads waiting on JDBC/sockets, locks, or thread pools. A single snapshot offers little proof of a bottleneck.
- **Micrometer / Spring Boot Actuator** when integrated: tracks CPU, JVM, executors, connection pools, and Batch metrics matching your actual version and configuration.
- **Database monitoring**: execution plans, slow queries, lock waits, active connections, and I/O statistics; these metrics often explain why application CPU remains idle.
- **JobRepository**: cross-reference `BATCH_JOB_EXECUTION`, `BATCH_STEP_EXECUTION`, or `JobExplorer` with logs containing `jobExecutionId`/`stepExecutionId` to see which segments ran long, failed, or restarted.

Do not attach `jobExecutionId` or item IDs as **metric labels/tags** because cardinality grows without bound. Keep those specific IDs in logs or traces for correlation; only use metric tags with a bounded set of values.

### 4.3. Measuring Chunk Duration with a Listener

A `ChunkListener` can provide a wall-time baseline without changing business logic. Java 17, Spring Batch 5.x example:

~~~java
import java.util.concurrent.TimeUnit;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.batch.core.StepExecution;
import org.springframework.batch.core.ChunkListener;
import org.springframework.batch.core.scope.context.ChunkContext;
import org.springframework.stereotype.Component;

@Component
public class ChunkTimingListener implements ChunkListener {

    private static final Logger log =
            LoggerFactory.getLogger(ChunkTimingListener.class);

    // One start timestamp per thread executing a chunk.
    private final ThreadLocal<Long> startedAt = new ThreadLocal<>();

    @Override
    public void beforeChunk(ChunkContext context) {
        startedAt.set(System.nanoTime());
    }

    @Override
    public void afterChunk(ChunkContext context) {
        try {
            Long start = startedAt.get();
            if (start == null) {
                return;
            }

            long elapsedMs = TimeUnit.NANOSECONDS.toMillis(
                    System.nanoTime() - start);

            StepExecution step = context
                    .getStepContext()
                    .getStepExecution();

            log.debug(
                    "stepExecutionId={} stepName={} chunkWallMs={} " +
                    "readCount={} writeCount={} rollbackCount={}",
                    step.getId(),
                    step.getStepName(),
                    elapsedMs,
                    step.getReadCount(),
                    step.getWriteCount(),
                    step.getRollbackCount());
        } finally {
            startedAt.remove();
        }
    }

    @Override
    public void afterChunkError(ChunkContext context) {
        startedAt.remove();
    }
}
~~~

Attach the listener to an existing chunk step:

~~~java
return new StepBuilder("ordersStep", jobRepository)
        .<Order, Order>chunk(500, transactionManager)
        .reader(reader)
        .processor(processor)
        .writer(writer)
        .listener(chunkTimingListener)
        .build();
~~~

`Order`, `reader`, `processor`, `writer`, `transactionManager`, and `chunkTimingListener` in the second snippet are pre-existing business dependencies/beans. `ThreadLocal` avoids mixing timings between concurrent workers and is cleaned up in the completion/error callbacks.

**Measurement limitations:** this measures **total chunk wall time**, not CPU time, reader time, or writer time separately. `readCount`/`writeCount` are cumulative counters at callback time, not the item count of just the chunk that finished. Per-chunk `DEBUG` logging should only be enabled selectively; in production, prefer sampling or histogram aggregation. To pinpoint exact wait locations, combine profiling, JDBC metrics, and independent timing per stage.

## 5. Classification Experiment by Stepping Up Concurrency

Keep the dataset, schema/indexes, DB configuration, VM/container type, chunk size, and external load conditions fixed. Then run the same logic with one, two, and four workers; repeat across multiple runs and record the median and variance to avoid drawing conclusions from warmup or noisy neighbors.

**Scenario A — CPU-oriented:**

| Concurrent Workers | Hypothetical Throughput | CPU on a 4-vCPU Container | Assessment |
|---:|---:|---:|---|
| 1 | 100 items/s | ~1 vCPU busy | Single thread limits compute capacity |
| 2 | 195 items/s | ~2 vCPUs busy | Nearly linear scaling |
| 4 | 365 items/s | Nearly 4 vCPUs busy | Beneficial, approaching the limit |
| 8 | 370 items/s | Still near 4 vCPUs, high contention | Adding threads yields no meaningful gain |

**Scenario B — Database-wait-oriented:**

| Concurrent Workers | Hypothetical Throughput | Application CPU | DB Connection Wait |
|---:|---:|---|---|
| 1 | 100 items/s | Low | Low |
| 2 | 180 items/s | Spare capacity | Low |
| 4 | 260 items/s | Spare capacity | Starting to rise |
| 8 | 240 items/s | Spare capacity | High, with timeouts/locks |

These are **illustrative numbers** for recognizing trend shapes, not benchmarks or standard thresholds. In Scenario B, do not jump to "increasing the DB pool is enough": queries may be locking each other, the database may be out of CPU/I/O, or a downstream system may have request limits.

A suitable experimental workflow:

1. **Lock the target:** e.g., 2 million items in 30 minutes, strict data correctness, staying within the job's 20-DB-connection cap.
2. **Measure the baseline:** test with one worker and capture throughput, wall time, CPU, GC, read/write/skip counts, SQL latency, and connection waits.
3. **Locate time-consuming operations:** use profiling + logs and DB metrics to separate computation from waiting.
4. **Change one variable at a time:** increase workers, optimize SQL, or adjust chunk size—never change everything at once.
5. **Re-measure and compare:** track throughput, p95, partition duration distribution, errors, locks, memory, and downstream resources.
6. **Test failure/restart:** inject a failure mid-chunk or mid-partition; verify there are no duplicates/omissions and measure recovery cost.
7. **Select operating configuration:** pick a concurrency level with stable efficiency and resource headroom, rather than the fastest spike from a brief test.

## 6. Quantitative Models and Speedup Limits

### 6.1. Amdahl's Law: Not Everything Can Be Parallelized

If `s` is the fraction of time that must remain sequential and `N` is the number of workers handling the remainder under ideal assumptions:

\[
S(N) = \frac{1}{s + \frac{1-s}{N}}
\]

For example, if 20% of the program's time is sequential (`s = 0.2`), with four workers:

\[
S(4) = \frac{1}{0.2 + 0.8/4} = 2.5
\]

That means under the simple model, maximum speedup is only around **2.5x**, not four times. This is an ideal upper bound **excluding overhead**, cache misses, DB contention, locks, or network communication. In Spring Batch, throughput is further constrained by the reader, writer, JobRepository, transactions, and shared data sources.

### 6.2. Little's Law: Relating Work-in-Progress to Latency

In steady state, a system can be approximated by:

\[
L = \lambda W
\]

Where `L` is the average number of requests/items in the system, `\lambda` is the completion rate (items/second), and `W` is the average time each item spends in the system (seconds). If a single I/O call takes 20 ms and you want to sustain 400 calls/second in steady state, the minimum average number of concurrent waiting/in-flight I/O calls is approximately `400 × 0.020 = 8`.

This calculation **does not automatically imply you need exactly eight Spring Batch workers**: each worker also performs CPU work, chunk buffering, commits, and other calls; a single worker might issue multiple asynchronous requests or just one synchronous request. Use the model as a starting point for experiments, then constrain it by connection pools, rate limits, and downstream capacity.

## 7. Choosing a Spring Batch Scaling Model Based on the Bottleneck

| Measured Context | Recommended Approach | Conditions and Risks to Control |
|---|---|---|
| CPU-heavy processor, spare cores available | Partitioning on the same JVM or multi-threaded step | Thread-safe reader/writer, moderate overhead; CPU/heap not exhausted |
| CPU saturated on a single host, divisible workload | Remote partitioning / multiple JVMs or higher CPU quota | Data locality, messaging overhead, job metadata, retry, restart, idempotency |
| DB/API is slow but supports concurrent processing | Local partitioning with a bounded worker count | DB pool, locks, rate limits, indexes, transaction duration |
| A single SQL query or write is congested | Optimize SQL, indexes, batch writes, reduce round trips | Adding threads may not help; inspect execution plans and locks |
| Multiple steps are independent in data and ordering | Parallel steps / flows | Ensure no contention on the same table/records and respect dependencies |
| Data has disjoint key ranges | Partition by ID, date, tenant, or hash | Balance volume, avoid duplicates/gaps, keep partition names stable for restart |
| I/O depends on a strictly rate-limited service | Cap concurrency, retry with backoff, and throttle | Avoid retry storms, timeouts, and overloading the service |
| Low load where parallel overhead is large | Keep a single-threaded step | Simple configuration, easy verification, minimal resource contention |

**CPU-bound does not always mean using a multi-threaded step.** With a stateful `ItemReader` that is unsafe for concurrent calls, partitioning usually helps by creating separately scoped readers per partition with clearer checkpoints. If the job has multiple independent stages, parallel flows may fit better than splitting items within a single step.

**IO-bound also does not automatically require hundreds of threads.** With a DB allowing 16 connections, 100 workers holding cursors and committing transactions can saturate the pool, increase latency, and drop throughput. Total connections needed by readers, writers, JobRepository, and background tasks may exceed one connection per worker.

### Java Config Example: Bounding Resources During Partitioning

Assuming `workerStep` and `partitioner` are already declared, you can configure a manager step with eight partitions while limiting concurrency to four workers:

~~~java
@Bean
public ThreadPoolTaskExecutor partitionExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(4);
    executor.setQueueCapacity(8);
    executor.setThreadNamePrefix("orders-part-");
    return executor;
}

@Bean
public Step ordersManagerStep(
        JobRepository jobRepository,
        @Qualifier("ordersWorkerStep") Step workerStep,
        @Qualifier("ordersPartitioner") Partitioner partitioner,
        @Qualifier("partitionExecutor") ThreadPoolTaskExecutor executor) {

    return new StepBuilder("ordersManagerStep", jobRepository)
            .partitioner(workerStep.getName(), partitioner)
            .step(workerStep)
            .gridSize(8)
            .taskExecutor(executor)
            .build();
}
~~~

This snippet requires standard Spring Batch and Spring Framework imports along with the corresponding business beans; it illustrates only the manager side of the Java config. **`gridSize=8` is only a suggested number of work slices**, not eight concurrent threads. The `Partitioner` decides how contexts and actual partitions are created, while `ThreadPoolTaskExecutor` caps concurrency at four.

When testing an increase to eight workers, inspect **CPU/core quota, JDBC pool, DB waits, GC, and the wall time of the slowest partition**. If partitions are skewed (for example, 90% of items fall into one ID range), the slowest worker can dictate overall job duration even while other workers sit idle.

## 8. Common Traps That Skew Conclusions

### "Low CPU means IO-bound"

False in many cases. Low CPU can also come from `synchronized` locks, a thread pool short on workers, deadlocked tasks, scheduler throttling, database transaction locks, or a single worker running on a multi-core host. Check thread states, queues, and wait sources.

### "100% CPU means the processor needs optimization"

Not necessarily. CPU time can be spent in GC, driver compression/decompression, serialization, log formatters, or error retry loops. CPU profiling must confirm the actual hot stacks. Inside containers, CPU throttling can cause the process to hit its quota while wall time remains high.

### "If I/O is slow, just add threads"

If the DB is constrained by IOPS, hot-row locks, or API rate limits, increasing concurrency only creates longer queues and timeouts. Optimize queries, batching, backpressure, and data splitting instead. Retries without backoff can worsen an overload state.

### "Reading/writing more items means the job is faster"

`readCount` can increase while `writeCount` does not increase proportionally due to filtering, skipping, or rollbacks. A benchmark measuring only read throughput can miss data errors and side effects. Compare **committed/reconciled business outcomes**, not just processor invocation rates.

### "More partitions are always better for restarts"

Partitioning stores `StepExecution` per partition, enabling targeted restarts for failed ranges. However, changing partition boundaries or names between a failed run and its restart makes metadata matching risky. Lock down data ranges, design idempotent writers, and keep partition names deterministic.

### "A laptop benchmark represents production"

Laptops differ from servers in CPU quota, caches, disk I/O, network latency, connection pools, and data volume. Use a representative load environment, log configurations, run multiple trials, and control background processes. If running benchmarks after caches are warm, note it explicitly because results can differ from cold runs.

## 9. Hands-On Scenario: Deciding How to Scale an Order Processing Job

**Problem:** Spring Batch reads 3 million orders from a database, calculates fees, and writes to a target table. The SLA is 45 minutes; it currently takes 90 minutes. The application has a 4-vCPU limit, and the DB allows at most 20 connections for batch.

**Step 1 — Collect metrics:** run with one worker and measure reader/processor/writer durations, process CPU/core quota, GC, SQL latency, DB connections, throughput, and errors. Suppose the data shows 70% of wall time is spent in a read query lacking a proper index, while application CPU uses less than one vCPU.

**Step 2 — Fix the primary cause:** inspect the execution plan and add an appropriate index (after checking write impact), use paging/keyset pagination or stable partition boundaries suited to the schema, and cut query round trips. Re-measure before changing architecture.

**Step 3 — Test partitioning:** split data into non-overlapping ID or date ranges; start with two, then four workers. Log `jobExecutionId`, `stepExecutionId`, and the data range to spot slow workers. Do not split ID ranges assuming uniform distribution if actual keys have gaps.

**Step 4 — Control resources:** keep actual connections used by readers, writers, and JobRepository within the 20-connection budget; watch locks, p95 SQL latency, and queue waits. If the database saturates beyond four workers, stop raising concurrency and optimize I/O further.

**Step 5 — Verify data correctness:** use unique business keys, idempotent writers, clear source data cutoffs/snapshots, and a restart plan for failed partitions. Compare record counts and total monetary amounts before and after.

**Step 6 — Decide:** if after query optimization and four workers the job consistently finishes in 35–40 minutes, meeting the SLA with spare resource headroom, there is no need for distributed scaling just because more JVMs could be deployed. Only consider adding cores or remote partitioning if host CPU remains the bottleneck after optimization and the workload is separable.

Outcomes in this scenario only illustrate decision-making; they do not guarantee a specific speedup.

## 10. Operational Checklist and Self-Check Questions

Before accepting a concurrency change:

1. Do you have a representative baseline measuring **CPU time, wall time, and throughput** together?
2. Have you analyzed the reader, processor, writer, commit, and dependencies outside the JVM?
3. Do you have visibility into DB connection waits, locks, query latency, queues, GC, and container CPU throttling?
4. Does stepping through one, two, and four workers improve **successful write** throughput, or merely build queues?
5. Are the reader/processor/writer thread-safe or properly isolated via `@StepScope`/partitioning?
6. On restart, do input data boundaries, partition names, and checkpoints remain consistent?
7. Do writers/side effects have deduplication, bounded retries, and reconciliation for skips?
8. Does the result meet the SLA while leaving sufficient headroom for other systems?

**Question 1:** Application CPU is only 25%, yet one compression thread continuously maxes out a single core on a four-core host. Is this definitely IO-bound?

**Answer:** No. A sequential section or a single worker can be bottlenecked by **one core**, even when overall average CPU looks idle. Inspect per-thread/per-core CPU and whether compression can be parallelized.

**Question 2:** Running eight workers is twice as fast as one worker, after which SQL timeouts spike sharply. Should we increase to 16 workers?

**Answer:** There is no basis for doing so. Check DB saturation, connection pool, locks, indexes, transactions, and downstream limits first; adding more workers will likely just increase queues and errors.

**Question 3:** `ItemProcessor` takes 10 ms per item. Does that prove it is CPU-bound?

**Answer:** No. 10 ms is wall time, which can include waiting on API calls, database queries, or locks. Profile CPU time and instrument the calls inside the processor.

**Question 4:** Why do two jobs with the same item count and chunk size require different concurrency levels?

**Answer:** Because per-item CPU cost, I/O latency, data distribution, connection counts, transactions, side effects, memory usage, and restart requirements can all differ. Concurrency is a measurement-driven decision, not a constant applied across all jobs.

## 11. Key Points

**CPU-bound** describes when compute capacity limits throughput; **IO-bound** describes when waiting on reads, writes, databases, disk, or network dominates execution speed. Real-world Spring Batch workloads are often **mixed**, and bottlenecks can shift after optimizations. Therefore, before adopting multi-threaded steps, parallel steps, partitioning, or remote workers, measure throughput, CPU/core quota, per-stage wall time, queues, DB waits, and retry/restart overhead. The best scaling model is the one that improves **accurate business outcomes** within measured resource and SLA limits.
