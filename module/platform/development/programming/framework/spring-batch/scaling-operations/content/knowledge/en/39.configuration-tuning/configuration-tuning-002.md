# Choosing Pool Size Based on I/O in Spring Batch

In large-scale data processing jobs, increasing threads from 4 to 32 can improve throughput if workers are **waiting on I/O**, yet it can also lower throughput when the database runs out of connections, write locks contend, or an external service rate-limits requests. Therefore, **pool size** has no single optimal number for every Spring Batch job; it depends on the ratio of **CPU time to I/O wait time**, limits of shared resources, and how the job distributes work.

This lesson belongs to the **Configuration Tuning** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. The goal of the module is to scale Spring Batch using multi-threaded steps, parallel steps, partitioning, and distributed processing grounded in real resources, while preserving thread safety, retry/restart behavior, and operational stability. The content here focuses on **choosing pool size for I/O** using measurements, approximation formulas, Spring Batch configuration, and controlled load testing.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish Spring Batch's thread pool from the JDBC connection pool, HTTP connection pool, and distributed worker count.
2. Estimate useful concurrency from CPU time and I/O wait time; know when to apply Little's law.
3. Calculate a connection budget to avoid raising concurrency beyond database or external API limits.
4. Configure `TaskExecutor` and HikariCP for the needs of a multi-threaded step or partitioned step.
5. Run incremental load benchmarks, identify saturation points, and select a configuration with headroom.
6. Recognize risks of losing restartability, sharing state across threads, and raising pool size in ways that amplify timeouts, deadlocks, or cascading retries.

## 2. First, know which pool you are tuning

A Spring Batch job typically has **multiple layers of concurrency limits**:

| Layer | Example | What does it govern? | Pitfall |
| --- | --- | --- | --- |
| **Worker thread pool** | `ThreadPoolTaskExecutor` | Number of tasks/chunks/partitions that can execute concurrently in the same JVM | Adding threads when the writer is DB-bound only creates more waiting tasks |
| **JDBC connection pool** | HikariCP `maximumPoolSize` | Maximum concurrent DB connections granted by **one pool** | Failing to sum pools across multiple processes/pods and other applications |
| **HTTP client connection pool** | HTTP client connection manager | Number of concurrent connections to an API/host | Many threads with low HTTP max connections creates a hidden queue |
| **Remote worker concurrency** | Worker JVMs/pods × consumers/threads per worker | Total distributed tasks that can run | Scaling pod count multiplies total pressure on DB and APIs |
| **Broker prefetch / in-flight** | Kafka partitions, RabbitMQ prefetch | Number of messages delivered and not yet completed | Backlog shifts from the broker queue into worker memory |
| **Target-side limits** | DB max connections, API rate limits, IOPS | Actual capacity of the called system | Application pools cannot expand target-side resources |

In a **multi-threaded step**, `TaskExecutor` controls how many chunk tasks can execute in parallel (depending on execution mechanism and framework version). With **partitioning**, `PartitionHandler`'s pool controls how many partitions run simultaneously. These are different units of load: a single partition may still process multiple chunks sequentially, and a job may have multiple steps sharing a pool.

**Assigning "thread pool size = DB pool size" is not automatically right.** Some flows hold a connection throughout the transaction; others wait on HTTP without holding a JDBC connection; others require two connections simultaneously. You must measure **connection hold time**, concurrent DB tasks, and other components sharing the pool.

### 2.1. Resource path diagram

~~~mermaid
flowchart LR
    J["Spring Batch manager / step"] --> T["TaskExecutor<br/>N worker threads"]
    T -->|Chunk / partition| R["Reader + Processor + Writer"]
    R -->|JDBC borrow| P["HikariCP<br/>M connections"]
    R -->|HTTP call| H["HTTP client pool"]
    P --> D[("Database<br/>CPU / IOPS / locks")]
    H --> A["Remote API<br/>rate limit"]
    J --> JR[("JobRepository")]
    JR -.->|may share datasource| P
~~~

If the reader reads 10,000 records while the writer sends 10,000 HTTP requests, the bottleneck may lie in the network/API. If the writer executes bulk `INSERT`s into a table with hot locks, the bottleneck usually lies in the database. Two jobs that are both "I/O-bound" can require vastly different pool sizes.

## 3. CPU-bound and I/O-bound form a continuum

A chunk-processing task may spend time across a cycle like:

~~~text
Read data from DB -> transform JSON -> call API -> write DB -> commit
     I/O wait            CPU           I/O wait     I/O/lock
~~~

Let:

- `C` = time a task actually spends on CPU (CPU service time).
- `W` = time a task is blocked/waiting on I/O while **not using CPU**.
- `Ncpu` = useful CPU cores available to the workload (accounting for CPU quota and other processes).
- `Nthread` = concurrent worker threads.

The traditional estimate for blocking I/O workloads is:

\[
N_{\text{thread,heuristic}}
\approx N_{\text{cpu}}\left(1+\frac{W}{C}\right)
\]

This is a **starting point for experimentation**, not a hard cap or a formula that computes an optimal configuration. It assumes tasks are relatively independent, CPU/I/O times are measured accurately, non-CPU resources are not saturated, and adding threads can overlap wait times.

For example, a task uses an average of **20 ms CPU** and **80 ms blocked I/O**, and the application has a budget of roughly **4 CPU cores**:

\[
4\times (1+80/20)=20\text{ threads (initial suggestion)}
\]

If all 20 threads contend on a DB that allows at most 8 useful concurrent transactions, then 20 may not outperform 8–12. The CPU/I/O formula **knows nothing** about DB connections, lock contention, HTTP quotas, memory, or queues.

### 3.1. Comparing three workload patterns

| Workload | Majority of time | Pool testing direction |
| --- | --- | --- |
| Image transform / encryption / heavy compute | CPU | Start near useful CPU cores; extra threads rarely help |
| Read from S3 then call slow HTTP API | Network wait | Try concurrency above core count, while monitoring HTTP pool, timeouts, and rate limits |
| Bulk JDBC reads/writes | DB I/O, locks, or log flush | Scale cautiously within useful connection/transaction limits; measure DB wait and TPS |

When using **virtual threads** on compatible Java/Spring versions, the overhead of threads waiting on I/O can be lower than platform threads, but **database connections, network connections, quotas, DB locks, and target throughput do not vanish**. You still must bound concurrency to system capacity.

## 4. Using Little's law to check in-flight demand

For a stable system over a measurement window, Little's law states:

\[
L = \lambda \times W_{\mathrm{system}}
\]

Where:

- `L` = **average number of requests inside the system** (in-flight + waiting, depending on the chosen boundary).
- `\lambda` = average throughput, in requests/second.
- `Wsystem` = **average time** a request spends inside that boundary, in seconds.

For example, with a target of 200 HTTP requests/second and an average round-trip time of 120 ms from send to response:

\[
L \approx 200\times0.12 = 24
\]

This means roughly **24 active HTTP requests on average** are needed to sustain that throughput if average latency remains 120 ms. This helps check HTTP connection concurrency, rate limits, and downstream capacity; **do not directly infer** that the JDBC pool must be 24 if each HTTP request does not use JDBC.

Do not plug p95 latency into Little's law and call the result the **average in-flight count**: the formula uses the **mean**, whereas p95/p99 should be tracked separately for headroom, timeouts, and backlog risk.

### 4.1. When does the formula stop predicting outcomes?

When you raise `Nthread` and requests begin queuing at the DB, `Wsystem` increases. Then `L` may grow while `\lambda` stays flat or drops. This signals that the target resource is saturated and **increasing pool size merely shifts the queue** from one layer to another.

Also distinguish:

- **Service time**: time the resource spends actually servicing the request.
- **Queueing time**: time spent waiting for admission to the connection pool, broker, DB, or API.
- **End-to-end latency**: service time plus waiting intervals along the entire path.

"Increased I/O wait" caused by waiting for a **connection in HikariCP** does not mean you should grow the thread pool; on the contrary, you already have more threads than available connections.

## 5. Connection budgets must be calculated system-wide

Suppose PostgreSQL is permitted a total of 80 connections across all batch and business applications, excluding special connections reserved by the DB. Within that:

- 24 connections for the online system.
- 12 connections for another service.
- 8 connections reserved for administration, metadata, or load spikes.
- Roughly **36 connections** remain to allocate across batch processing instances.

With **3 batch pods**, setting `maximumPoolSize=12` per pod consumes **up to 36 connections** from those three pools alone. This is a **ceiling**, not a count guaranteed to stay open continuously. If the same pod has additional `DataSource`s, their connection totals must be added separately.

\[
\underbrace{\sum_i (\text{pod}_i \times \text{poolMax}_i)}_{\text{application ceiling}}
+ \text{other connection needs}
\le \text{safe DB connection budget}
\]

The number 80 is purely illustrative. **Do not set the budget equal to the DB's `max_connections`**: account for non-application connections, admin connections, DBMS reservations, and load levels appropriate for actual CPU/IOPS.

### 5.1. Headroom within a single JVM

A batch pod has a 12-connection pool but also uses that pool for `JobRepository`, job launchers, and monitoring tasks. If 12 workers simultaneously hold connections while waiting on a slow API, the manager may run out of connections to record metadata. Therefore:

1. Identify when workers **borrow** and **release** connections.
2. Measure `active`/`idle`/`pending` connections under representative load.
3. Reserve budget for the manager, background transactions, and other activity sharing the `DataSource`.
4. Size the worker pool enough to meet target throughput while **not overloading the DB**; if separating datasources/pools is necessary, evaluate transaction boundaries and metadata consistency.

**Transaction warning:** If a chunk transaction holds a JDBC connection while waiting 2 seconds on an API call, the connection sits occupied unnecessarily and may hold locks for a long time. A better fix may be **separating API I/O calls from long DB transactions**, or using an outbox/reconciliation pattern. Increasing the JDBC pool to 100 does not fix the root cause.

### 5.2. When the connection pool is smaller than the thread pool

This can make sense when only a small fraction of threads access the DB at once. However, if every thread holds a connection for the entire chunk transaction, the typical outcome is:

~~~text
16 worker threads
         |
         +---  8 holding connections, processing transactions
         |
         +---  8 waiting for a HikariCP connection
                 |
                 +-- timeout if wait exceeds connectionTimeout
~~~

Adding 16 more threads only creates more waiting requests. You must reduce concurrent tasks, shorten transactions, optimize queries, or expand DB capacity when measurements prove it necessary.

## 6. Tunable Spring Batch configuration example

The example uses **Spring Batch 5.x / Spring Boot 3.x** in a **multi-threaded step** style with a dedicated `TaskExecutor`. This is a configuration skeleton; the project must still define an appropriate `JobRepository`, `PlatformTransactionManager`, `ItemReader`, `ItemProcessor`, and `ItemWriter`.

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
import org.springframework.core.task.TaskExecutor;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
class BatchConcurrencyConfig {

    @Bean
    public TaskExecutor chunkTaskExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(8);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(16);
        executor.setThreadNamePrefix("batch-io-");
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
            @Qualifier("chunkTaskExecutor") TaskExecutor executor) {

        return new StepBuilder("importStep", jobRepository)
                .<InputRow, OutputRow>chunk(200, transactionManager)
                .reader(reader)
                .processor(processor)
                .writer(writer)
                .taskExecutor(executor)
                .build();
    }
}
~~~

`InputRow` and `OutputRow` are illustrative domain types. You can split out a worker step or partition handler when moving from a multi-threaded step to partitioning; **do not attach the same executor to every step without accounting for total concurrency limits**.

- `corePoolSize=8` and `maxPoolSize=8` establish a ceiling of 8 worker threads for this executor.
- `queueCapacity=16` is the executor's internal queue capacity; it does **not** raise parallel execution capacity to 24. A large queue can increase latency or retain many tasks/chunks in memory.
- `chunk(200)` is the transaction size by item count, **distinct from** thread count. Changing chunk size affects commit count, SQL batch size, memory, and lock duration.
- On some executor types, `maxPoolSize` only scales above `corePoolSize` once the queue is full; do not mistake raising max pool for always spawning more threads.
- Multi-threaded step mechanics and dispatch/throttle behavior depend on the Spring Batch version. `throttleLimit` is deprecated in Spring Batch 5; check your version before changing concurrency or `RepeatOperations`. **Configured thread count does not prove how many chunks actually run concurrently**: measure it.

### 6.1. HikariCP: another layer of limits

~~~yaml
spring:
  datasource:
    hikari:
      maximum-pool-size: 12
      minimum-idle: 4
      connection-timeout: 30000
      pool-name: batch-main-db
~~~

Meaning:

- `maximum-pool-size: 12` is the **concurrent connection ceiling** of this datasource within one application/pod. It is not 12 connections per worker or across the whole cluster.
- `minimum-idle: 4` configures the idle connections the pool tries to maintain; it does not force all 12 connections to stay open upfront.
- `connection-timeout: 30000` is the maximum wait time in milliseconds to **borrow a connection** before failing; it is not the maximum query execution time.
- `pool-name` helps identify the exact datasource in metrics.

**The pair of 8 worker threads + 12 JDBC connections is merely an illustrative baseline.** If each worker opens multiple transactions or holds extra connections concurrently, 12 may not be enough; if the database has low capacity, 12 may still be too high. Validate with real measurements.

### 6.2. Ensure thread safety and restartability before growing the pool

A multi-threaded step may complete chunks **out of read order**. Components holding mutable state must be verified explicitly:

- `ItemReader` implementations such as cursor-based file/stream readers are typically **not thread-safe by default**. Sharing a stateful instance across threads can cause duplicate reads, skipped records, or corrupted checkpoints.
- You can use partitioning to give each `@StepScope`/`StepExecution` its own reader if the data can be split into independent ranges.
- Synchronized reader wrappers protect `read()` calls but do not guarantee correct checkpoint/restart behavior across all multi-threaded models.
- `ItemProcessor`/`ItemWriter` and singleton services must not keep mutable instance fields for the "current item" when shared across threads.
- For chunk restart after a crash, readers/writers must keep `ExecutionContext` consistent; never casually set `saveState(false)` just to sidestep concurrency issues, as that can lose checkpoints.

If you cannot verify thread safety and restartability for a shared reader, **partitioning with an isolated reader per partition** is usually easier to reason about than adding threads to a step with shared state.

## 7. Pool size for local partitioning, parallel steps, and remote workers

### 7.1. Local partitioning

With `TaskExecutorPartitionHandler`, the executor controls how many **worker step executions** can run concurrently; `gridSize` represents the split factor/partition hint and is not a thread ceiling. For example, splitting into 16 partitions with a 4-thread pool typically runs at most four partitions at a time (within one manager using one executor as illustrated):

~~~text
16 partitions -> executor(4 threads) -> at most ~4 partitions running
                                      -> remainder waiting their turn
~~~

What about tuning the pool if one partition has a small share? Distinguish **partition skew**: if 15 partitions finish quickly while one partition is 20x heavier, increasing the thread pool only helps the initial phase; the tail bottleneck remains that oversized partition. In that case, balance the data ranges while keeping them stable for restarts.

### 7.2. Parallel steps

Two independent steps running in parallel may each use their own pool:

~~~text
step A: 6 threads
step B: 8 threads
-----------------
Concurrent worker tasks can reach roughly 14 in the same application
~~~

Do not treat each pool as an independent budget when they **access the same database**. Sum concurrent load across all steps, managers, retries, and background tasks; the connection pool alone can become the shared bottleneck.

### 7.3. Remote workers

With 5 worker pods, each allowing 8 chunk/partition executions, theoretical total concurrency is:

\[
N_{\text{total}}\approx 5\times8=40
\]

Effective concurrency may be capped by broker partitions/consumers, prefetch, connection pools, database load, or API rate limits. If each pod has Hikari `maximumPoolSize=12`, the ceiling from these pods alone is 60 DB connections; include them in the **system-wide DB** budget.

Whether using remote chunking or remote partitioning, consider retries and worker crashes. Redelivered messages or restarted partitions can create sudden load spikes above steady-state measurements. Test the system in **failure/recovery mode** as well, not only when all workers succeed.

## 8. Choosing initial sizes from measurements

Suppose a job has four useful CPU cores in a container and processes an average chunk as follows:

| Component of one chunk | Illustrative time |
| --- | ---: |
| CPU transform | 25 ms |
| DB read wait | 30 ms |
| HTTP API wait | 100 ms |
| DB write/commit wait | 45 ms |
| **Total chunk latency** | **200 ms** |

We have `C=25 ms` and wait time `W=175 ms`, so:

\[
N_{\text{thread,heuristic}}\approx4(1+175/25)=32
\]

This is only the **CPU-based** estimate. Now check non-CPU limits:

- The HTTP API only allows **120 requests/second**.
- The DB has a budget of **10 connections** allocated to this job.
- Connections are held for most of the chunk transaction; if every worker holds a connection, 32 threads will leave many waiting on the pool.
- Each chunk makes **2 HTTP calls**, so the API quota alone caps completion speed at roughly **60 chunks/second** before accounting for retries and errors.

Given these constraints, starting benchmarks with **4, 8, and 10 worker threads** makes far more sense than mechanically applying 32. If 8 threads already reach 50 chunks/second with stable API requests, raising to 32 may breach the quota, trigger 429s/retries, and reduce net speed.

### 8.1. Worked example with Little's law

If the target is **50 chunks/second** and average latency remains **0.20 seconds**, you need roughly:

\[
L=50\times0.20=10\text{ average chunks in flight}
\]

This suggests testing around **10 worker tasks**. However, to achieve that in practice, verify that chunks are not serialized by the reader, the transaction/DB can sustain the load, and the API handles 100 requests/second (2 requests/chunk). If latency climbs to 0.4 seconds under higher load, 10 tasks can only complete roughly 25 chunks/second, and you must locate the bottleneck before raising the pool.

## 9. Benchmark step by step and let results decide

Recommended procedure:

1. **Fix the workload**: input snapshot, item count, chunk size, error item ratio, and target system state. Ensure runs are repeatable or use a resettable data copy.
2. **Measure baseline** at low concurrency, e.g., 2 or 4; record throughput, latency, CPU, I/O, DB metrics, and retries/skips.
3. **Change one variable at a time**: 2 → 4 → 8 → 12 → 16 worker threads; hold chunk size and DB pool constant so you know where changes come from. When hitting a pool limit, stop to evaluate rather than pushing higher blindly.
4. **Pick near the knee point**: the level right before throughput flattens, p95 spikes, pending queues form, or errors/timeouts appear.
5. **Test failures and restarts**: crash a worker, inject DB slowdown, trigger chunk retries; inspect CPU, pending pool requests, and backlog behavior.
6. **Re-run under representative load** alongside real workloads sharing the DB/API; confirm the system-wide budget remains safe.

Table of **simulated numbers for interpretation**:

| Worker threads | Throughput (chunks/s) | DB pool pending p95 | p95 chunk latency | Assessment |
| ---: | ---: | ---: | ---: | --- |
| 2 | 10 | 0 | 230 ms | CPU and DB still have spare capacity |
| 4 | 19 | 0 | 250 ms | Near-linear growth |
| 8 | 34 | 0 | 320 ms | Throughput continues rising |
| 12 | 38 | 3 | 650 ms | Connection/DB contention emerging |
| 16 | 37 | 7 | 1,200 ms | More waiting, no speedup |

The numbers in this table are **not real benchmarks**. In this situation, investigate DB limits and level 8 before picking 12 or 16. Level 8 may deliver slightly lower peak throughput while offering superior latency, headroom, and recovery stability.

~~~mermaid
flowchart TD
    A["Measure CPU / I/O / DB / API baseline"] --> B["Estimate candidate concurrency"]
    B --> C["Cap by connections + quotas + memory"]
    C --> D["Benchmark changing one variable at a time"]
    D --> E{"Throughput up<br/>and latency/errors stable?"}
    E -->|Yes| F["Test next level if headroom remains"]
    F --> D
    E -->|No| G["Identify bottleneck<br/>pool / DB / API / locks"]
    G --> H["Pick pre-saturation config<br/>and verify restart"]
~~~

### 9.1. Why measure *completed* throughput?

Different observability signals can lead to different conclusions:

- High **tasks submitted/s** does not mean a fast job: the executor queue may simply be growing.
- High **requests sent/s** does not mean fast DB commits: the API may be returning errors/retries.
- High **items read/s** does not mean durable output: the writer may be blocked or transactions rolling back.
- **Chunks committed/s** and **successfully written items/s** align closer to business goals, though you must still reconcile total outputs to catch duplicates or omissions.
- **Job elapsed time** reveals end-to-end throughput, including startup, input reading, retries, and partition aggregation.

Pay special attention to **exact item correctness** after restarts; a fast configuration that corrupts checkpoints is never optimal.

## 10. Metrics and verification tools

### 10.1. Metrics to correlate at the same timestamp

| Group | Key metrics | How to read the signal |
| --- | --- | --- |
| **Batch** | Job/step/chunk duration, read/write/commit/rollback/skip counts | Lengthening chunks or rising rollbacks suggest bottlenecks or errors |
| **Executor** | Active threads, pool size, queue depth, rejected tasks | Active = max and growing queue: insufficient capacity or slow downstream |
| **HikariCP** | Active, idle, pending, total connections, acquire time/timeouts | Rising pending and acquire time: pool exhausted or connections held too long |
| **Database** | CPU, buffer/cache hit, locks, wait events, slow queries, connection usage | Saturated CPU/IOPS/locks: expanding the JDBC pool rarely helps |
| **API/HTTP** | In-flight, p50/p95/p99, 429/503, timeouts, rate limits | Rising 429s/retries: lower concurrency or rate-limit at the source |
| **JVM/OS** | CPU quota, GC pauses, heap, thread count, context switches, disk I/O | Excessive threads causing overhead or memory pressure |
| **Broker** | Ready/unacked queues, lag, consumer throughput, redeliveries | Growing backlog with busy workers: service capacity cannot keep up |

Some metrics depend on whether Micrometer/Actuator is enabled, whether the executor is instrumented, datasource naming, and library versions; verify that **real metrics exist** before drawing conclusions from them. HikariCP via Micrometer typically exposes names like `hikaricp.connections.active` and `hikaricp.connections.pending`; Prometheus exports may convert dots to underscores.

### 10.2. Logging by partition and chunk

A useful observation log entry:

~~~json
{
  "job": "dailyImportJob",
  "step": "writeOrders",
  "partition": "partition-07",
  "chunkItems": 200,
  "chunkElapsedMs": 410,
  "dbConnectionAcquireMs": 18,
  "remoteApiElapsedMs": 220,
  "writeRows": 200,
  "retryCount": 0
}
~~~

This is a **custom-designed log schema**, not default fields emitted by Spring Batch. When investigating, attach job execution ID, step execution ID, partition name, and trace ID; avoid logging sensitive customer data.

## 11. Frequently misdiagnosed bottlenecks

### 11.1. Expanding the pool while the database waits on locks

If SQL causes multiple workers to update **the same row** or hot index keys, more connections simply put more transactions into lock wait. Optimize key-based partition ranges, write ordering, transaction size, and indexes. Sometimes **reducing** concurrency increases TPS.

### 11.2. High Hikari active count but low DB CPU

Connections may be held inside a transaction while calling an external API or running other application code. Low DB CPU does not prove the DB pool is too small; analyze **connection hold time** and transaction lifetime.

### 11.3. Application CPU at 30%—adding threads may not help

Container CPU quotas, JVM GC, sequential readers, Java locks, DB pools, or HTTP pools can all block progress. Low CPU only shows threads are not executing on CPU; **it does not reveal what they are waiting on**.

### 11.4. Looking only at average latency

A steady average with a spiking p99 can cause chunk timeouts, worker retries, and prolonged `JobExecution`s. Track histograms, p95/p99, and error rates; batch workloads are prone to abnormally long tail partitions.

### 11.5. Setting a huge queueCapacity to prevent bottlenecks

A massive internal queue merely hides overload, inflates heap usage, and lengthens the time from task submission to execution. Prefer explicit concurrency bounds, backpressure, or pacing work dispatch according to real capacity.

### 11.6. Increasing retries without rate limiting

When an API returns 429 or the DB times out, bulk retries across many workers can trigger a **retry storm**. Use backoff with jitter, bounded retry counts, and appropriate rate limiters/circuit breakers; verify duplicate handling and restarts.

## 12. Tuning chunk size alongside pool size

These two parameters are related, not synonymous:

- **Chunk size**: number of items processed before a single commit (in standard chunk-oriented steps). Larger chunks cut commit overhead but hold transactions/locks and memory longer.
- **Pool size**: number of tasks allowed to execute concurrently. Larger pools increase pressure on transactions, DB connections, and downstream services.

If a 5,000-item chunk holds a connection for 20 seconds, scaling threads from 4 to 16 can put 16 long transactions in contention on the same table. Test **chunks of 100/500/1,000** based on record size and commit duration, then tune the pool from those results; avoid changing both simultaneously at first so you can isolate cause and effect.

Additionally, `fetchSize` (JDBC readers), `pageSize` (paging readers), JDBC writer batch size, indexing, and transaction isolation level strongly affect throughput. Tuning the connection pool without examining these variables may only treat symptoms.

## 13. Practical scenario: sizing the pool for an order-sync job

**Context:** Job `syncOrdersJob` splits 2 million orders into 20 partitions; each partition reads from PostgreSQL, calls an internal REST API, and writes status back to the DB. It runs via local partitioning on an 8-vCPU JVM with HikariCP capped at 16 connections and the REST service capped at 100 concurrent calls.

**Initial measurements (simulated):**

| Metric | Value |
| --- | --- |
| Useful CPU for job after background overhead | 6 cores |
| CPU per task | 30 ms |
| DB + HTTP wait per task | 120 ms |
| Partition count | 20 |
| Hikari max | 16 |
| DB connections reserved for manager and other tasks | 4 |
| Workers able to hold connections simultaneously (conservative estimate) | 12 |

By the CPU/I/O formula:

\[
N_{\mathrm{CPU/I/O}}\approx 6(1+120/30)=30
\]

However, the entire job only has 20 partitions; if each partition holds a JDBC connection most of the time and the worker budget is 12, **12 is a far more sensible exploratory ceiling** than 30. Test `poolSize=4, 8, 12` and measure commit speed, connection hold time, HTTP latency, and DB locks. If 8 concurrent partitions already reach near-maximum DB TPS, 8 may be a better choice than 12.

If you switch to remote partitioning across 3 worker pods, you cannot let each pod decide "12 fits" and multiply up to 36 without reviewing total database connections. **Pool size must be derived from total downstream capacity**, then divided across workers with room for headroom and autoscaling.

### 13.1. Critical thinking checks

- If REST latency drops from 120 ms to 30 ms, should you automatically increase the thread pool? **No.** The CPU share becomes relatively larger; the concurrency needed to hide I/O wait may actually decrease.
- If Hikari pending is 0 and throughput does not grow when adding threads, should you raise the JDBC pool? **No evidence for that.** Check CPU, HTTP quota, locks, writer behavior, and partition distribution.
- If Hikari pending rises, should you immediately raise `maximumPoolSize`? **Not necessarily.** Connections may be held too long; raising max can overload the DB or cause deadlocks.
- If a `JobExecution` has one partition 20x slower than the others, will a larger pool fix it? **Not necessarily.** Balance the data ranges or change the processing algorithm for that partition.

## 14. Decision and safe-deployment checklist

Before locking in a production configuration:

1. **Define the pool** being tuned and its scope: per step, per executor, per pod, or per database.
2. **Measure** CPU time, actual I/O time, connection wait time, commit throughput, p95/p99, and error rate.
3. **Calculate the total budget** for connections/HTTP/API across all worker pods and co-scheduled workloads sharing downstream systems.
4. **Set explicit limits** on threads, connections, in-flight calls, and queues; keep headroom for `JobRepository`, operations, and retries.
5. **Benchmark one variable at a time** using representative data and partition counts, recording the knee point.
6. **Verify thread safety** of reader/processor/writer and checkpoint/restart behavior before increasing concurrency.
7. **Test failures**: slow DB, API rate limits, worker crashes, retries, and job restarts to expose bottlenecks or duplicate output.
8. **Monitor and adjust** post-deployment based on live metrics; roll back configuration if latency/errors cross agreed thresholds.

An optimal pool size does not merely maximize items/second—it **maintains stability, stays within downstream budgets, and guarantees safe restarts** when failures occur.

## 15. Self-check questions

1. A step has a 32-thread `TaskExecutor` while Hikari `maximumPoolSize=8`. What happens if each chunk holds a JDBC connection from start to finish?
2. CPU time = 15 ms, blocked I/O = 45 ms, with 4 useful CPU cores. How many worker threads does the heuristic suggest? Why is that not the final answer?
3. A system processes 150 requests/second with an average time of 0.2 seconds. How many in-flight requests are present on average by Little's law? Does plugging p99=0.8 seconds into the formula still hold the same meaning?
4. Why does `poolSize=10` per pod not mean the system's total worker threads equal 10?
5. If throughput has plateaued while `hikaricp.connections.pending` rises and p95 chunk latency doubles, what do you measure and change first?
6. Why can increasing concurrency on a reader with a mutable cursor harm both throughput and restartability?
7. When an API returns 429 due to overload, should you enlarge the thread pool, enable unlimited retries, or tune concurrency/rate limits in a controlled manner?

**Hints:** (1) Many threads wait to borrow a connection and may time out. (2) `4×(1+45/15)=16` threads is an initial test point; DB/API/quotas still apply. (3) `30` requests on average; p99 cannot be used to compute average L. (4) Must multiply by pod count and include other steps. (5) Inspect connection hold time, DB locks/CPU/IOPS, and pool budget rather than raising blindly. (6) Shared data/checkpoints suffer contention. (7) Cap in-flight requests, apply rate limiting, backoff/jitter, and idempotency.

## References

- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): multi-threaded steps, parallel steps, partitioning, and related resource limits.
- [Spring Batch Reference — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/restart.html): state and checkpoints on restart, especially critical for parallel processing.
- [Spring Framework — Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html): `ThreadPoolTaskExecutor`, thread pools, and queues.
- [HikariCP — About Pool Sizing](https://github.com/brettwooldridge/HikariCP/wiki/About-Pool-Sizing): why more database connections do not always make the DB faster.
- [HikariCP — Configuration](https://github.com/brettwooldridge/HikariCP#configuration-knobs-baby): `maximumPoolSize`, `minimumIdle`, `connectionTimeout`, and pool knobs.
- [Little's Law — Queueing Performance Principle](https://en.wikipedia.org/wiki/Little%27s_law): relationship between throughput, average latency, and items in the system.

**Key takeaway:** Sizing a pool for I/O is a problem of **measurement and resource bounding**. Use the CPU/I/O ratio and Little's law to form a hypothesis, verify system-wide connections/quotas, and benchmark concurrency incrementally. The best choice is the point just before throughput saturates and wait times, errors, and operational costs start climbing sharply.
