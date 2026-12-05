# Choosing Pool Size Based on CPU When Scaling Spring Batch

## 1. Why is pool size both a performance and safety decision?

A Spring Batch job processing 8 million records currently takes 4 hours. You add a `TaskExecutor` and increase the worker count from 1 to 16, hoping to cut execution time by 16x. The result can be the opposite: CPU contention spikes, the JVM spends excessive time context switching, the connection pool gets exhausted, database lock waits increase, and the job ends up taking 5 hours.

The reason is that **pool size controls the number of tasks that can run concurrently; it does not create additional CPU or I/O bandwidth**. Configuration tuning must start from the **actual usable CPU capacity**, the proportion of time workers spend waiting, and the limits of downstream/related systems.

In the `SPRING_BATCH_SCALING_OPERATIONS` module, the same principle applies to **multi-threaded steps**, **parallel steps**, **local partitioning**, and **remote workers**, though each model uses executors differently and operates within different resource boundaries.

After this lesson, you will know how to:

- Distinguish physical CPUs, logical CPUs, vCPUs, container CPU quotas, and CPU capacity shared with other workloads.
- Estimate a **starting pool size** for CPU-bound and I/O-bound tasks, then refine it with measurements.
- Configure `ThreadPoolTaskExecutor`, `gridSize`, chunk size, and bounded queues in Spring Batch.
- Read CPU utilization, throttling, throughput, queue wait, DB pool, and lock wait metrics to locate the saturation point.
- Maintain thread safety, retry/restart behavior, and idempotency when increasing parallelism.

> **Core principle:** there is no single best pool size for every job. Formulas provide a **starting point for experimentation**; production configurations must be measured on the same workload and under the same resource limits.

## 2. Counting the actual CPUs the job can use

First, determine the **effective** CPU rather than only looking at the host machine's core count.

| Concept | Meaning | Notes for Spring Batch |
| --- | --- | --- |
| **Physical core** | Physical processing core | Can serve multiple hardware threads, but throughput does not always scale linearly |
| **Logical CPU / vCPU** | CPU unit provided by the OS/VM to the process | Use as an initial baseline; a vCPU does not necessarily correspond to a dedicated physical core |
| **CPU quota** | Container CPU-time limit within a period | A pod may see many CPUs while only being allowed an average of 2 CPUs; exceeding the quota causes throttling |
| **CPU request / shares** | Priority or resource share under contention | Not synonymous with a hard CPU limit or an absolute core guarantee |
| **CPU affinity / cpuset** | Set of logical CPUs on which the process is allowed to run | May restrict capacity below the CPU count reported by the host |
| **Actual available CPU** | Capacity not consumed by other jobs, applications, or sidecars | Must be measured during the batch window, including when other concurrent jobs are running |

For example: on a 32-vCPU host machine, a Kubernetes pod is limited to **4 CPUs**, and a batch application has 16 CPU-bound workers. Even though the host has plenty of CPU, the container typically only has around 4 CPU-time units of capacity; 16 workers cannot simultaneously perform 16 useful CPU-time units of work. The scheduler may time-slice them, and the CFS quota can throttle the container.

In modern Java, `Runtime.getRuntime().availableProcessors()` is typically container-aware, but the result still depends on the JDK, cgroup configuration, and JVM options. Always **observe both the JVM-reported value and the actual quota/limit**; do not treat the return value as a throughput guarantee.

```java
int visibleProcessors = Runtime.getRuntime().availableProcessors();
System.out.println("JVM visible processors = " + visibleProcessors);
```

In a Linux/cgroup v2 environment, `cpu.max` typically indicates the quota and period. For example, `200000 100000` means an average limit of **2 CPUs**; `max 100000` means no quota of this type is applied. This is only one source of information; you also need to check cpuset, JVM settings, and actual CPU usage. On Kubernetes, inspect the `requests/limits` resources of the container running the job.

**The job's CPU budget** also depends on components sharing the same process: GC, `JobRepository`, scheduler, web server (if any), telemetry, and multiple jobs launched in the same JVM. If the container limit is 4 CPUs, dedicating all 4 threads to a CPU-bound stage may fit when the job nearly monopolizes the process; if there are many background tasks, start by testing 2–3 threads and measure.

## 3. Classifying the workload: CPU-bound or I/O-bound?

Do not choose pool size based on framework names or record counts; you need to know where workers spend their time.

| Workload | What is the CPU doing? | Wait time | Starting pool direction |
| --- | --- | --- | --- |
| **CPU-bound** | Encryption, compression, computation, complex parsing, image processing, heavy rule evaluation | Low | Close to effective CPU count, minus capacity reserved for other processes |
| **I/O-bound** | Reading/writing SQL, S3, filesystem, HTTP with significant response latency | High | Can exceed CPU count, but bounded by connections/bandwidth/rate limits |
| **Mixed** | Deserialization + business processing + SQL commit | Moderate | Measure CPU/wait ratio per phase; scale up incrementally |
| **External bottleneck** | Mostly waiting on DB locks, connections, or downstream quotas | High without producing throughput | Adding threads can make it worse; fix the bottleneck first |

### Quick measurement approach

For each worker/chunk, collect or sample:

1. **CPU processing time**: thread CPU time or profiler data, time spent in `ItemProcessor` and computational sections.
2. **Wait time**: query latency, connection acquisition wait, HTTP latency, lock wait, file I/O, job/task queuing time.
3. **Final throughput**: items completed and **successfully** committed per second, not just the number of `process()` calls.

Note: `Thread.sleep()`, socket waits, or connection waits do not necessarily appear as the JVM `BLOCKED` thread state. Observing thread states is only one signal; combine it with tracing, DB metrics, and a profiler. Conversely, high CPU utilization does not guarantee the processor is the bottleneck: GC, serialization, lock contention, or logging can also consume CPU.

## 4. Calculating the starting pool size

### 4.1. For CPU-bound: start near the effective CPU count

A practical rule of thumb:

\[
P_{\text{start}} \approx N_{\text{effective CPU}}
\]

Where `P` is the number of **concurrent** CPU-bound workers and `N` is the available CPU-time after accounting for other processes/jobs. If a job runs on a pod limited to 4 CPUs and nearly monopolizes the JVM, test `P = 2, 3, 4`; only increase to `6, 8` if benchmarks prove significant wait time or other gaps. SMT/hyper-threading can help some workloads, but it **does not double speed** compared to physical cores.

Why can too many threads slow things down? The CPU count stays the same, while context switching, cache contention, memory allocation, JVM contention, and GC cycles all increase; in containers, throttling also comes into play.

### 4.2. For I/O-waiting tasks: use the wait-to-compute ratio

A commonly used heuristic when processing can genuinely overlap:

\[
P_{\text{start}} \approx N_{\text{CPU}}\times U_{\text{target}}
\times\left(1+\frac{W}{C}\right)
\]

Where:

- `N_CPU`: effective CPU dedicated to the worker group under consideration.
- `U_target`: target CPU utilization, e.g., 0.75–0.85 depending on required headroom.
- `W`: time a worker **waits** per item/task.
- `C`: time a worker spends **computing on CPU** for the same unit of work.

Example: a pod has 4 CPUs, target `U_target = 0.8`, and a worker uses 25 ms of CPU and waits 75 ms on I/O. Then:

\[
P_{\text{start}} \approx 4\times0.8\times(1+75/25)
=12.8
\]

You can start testing around **12–13 workers**, **only if** the database, connection pool, upstream services, and memory allow it. The number 13 is **not** a mandatory recommendation; if the connection pool only provides 6 connections for that stage, latency rises under load, or downstream limits concurrent requests to 5, choose a lower value.

This formula also has limitations: skewed latency distributions, correlated blocking, garbage collection, lock-holding transactions, and queuing/batching mechanisms can cause measured results to diverge sharply from estimates. For mixed workloads, use it to define the **range of values to benchmark**.

### 4.3. Effective worker count is bounded by multiple budgets

```text
CPU budget      ─┐
DB connections  ─┤
Heap / memory   ─┼──> safe and useful worker count
Downstream rate ─┤
File / network  ─┤
Transaction lock┘
```

Practical examples:

- One worker holds 1 DB connection while a chunk transaction is open. 8 workers may need around 8 connections for data work, plus connections for metadata, other steps, and auxiliary systems. Some flows use **more than one connection**; measure this at runtime.
- Each worker holds a chunk of 500 items, with each item/object graph averaging 20 KiB in a phase. The chunk data alone across 8 workers can approach **80 MiB** (`8 × 500 × 20 KiB`), excluding reader buffers, pages, writers, metadata, and GC overhead.
- If a target service only allows 100 requests/second, increasing from 4 to 20 workers may generate more timeouts/429s instead of increasing useful throughput.

## 5. Do not confuse pool size with gridSize, chunk size, and Job count

| Setting | What it governs | What it does **not** guarantee |
| --- | --- | --- |
| `corePoolSize` | Baseline number of threads the executor can keep alive, depending on situation and configuration | CPUs or partitions matching the thread count |
| `maxPoolSize` | Upper thread limit of the executor | Automatic scaling up to max under every queue configuration |
| `queueCapacity` | Number of tasks allowed to wait in the queue | Extra throughput or free memory |
| `gridSize` (partitioning) | Hint for the initial number of partitions `Partitioner` creates | Creating the same number of threads or nodes |
| `chunk(size)` | Target size of each transaction chunk | Determining the number of concurrent workers |
| `pageSize` / `fetchSize` | Data fetch batching from the source by the reader | Determining parallelization |
| Concurrent `JobExecution` count | Number of jobs sharing application/infrastructure resources | Dedicated CPU/DB pools per job if actually shared |

**A critical detail with `ThreadPoolTaskExecutor`:** under `ThreadPoolExecutor` behavior, new tasks are typically queued once `corePoolSize` is reached, and additional threads beyond core are only created when the queue is full (unless using special queue setups). If the queue is unbounded, `maxPoolSize` may **have virtually no effect**. For batch jobs needing predictable concurrency, the easiest approach to control is setting **`corePoolSize = maxPoolSize`**, using a bounded queue, and monitoring task rejections.

For example, `gridSize = 16`, fixed pool `4`: a manager may have 16 worker `StepExecution`s, yet only **at most around 4 worker tasks** run concurrently on this executor while the rest wait. If you have **three jobs sharing a pool of 4**, all three share those 4 threads rather than automatically getting 12 dedicated threads.

## 6. Configuring ThreadPoolTaskExecutor for local partitioning

The example below uses Spring Batch 5.x (such as 5.2) and Spring Framework. Assume the application already has a `JobRepository`, a `cpuWorkerStep` bean, and a `cpuPartitioner` bean with **non-overlapping** input partitioning. The snippet focuses on pool management as that is the goal of this lesson.

```java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.TaskExecutor;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
public class CpuTuningConfiguration {

    @Bean("cpuPartitionExecutor")
    public ThreadPoolTaskExecutor cpuPartitionExecutor(
            @Value("${batch.tuning.pool-size:4}") int poolSize) {
        if (poolSize < 1) {
            throw new IllegalArgumentException("pool-size must be positive");
        }
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(poolSize);
        executor.setMaxPoolSize(poolSize);
        executor.setQueueCapacity(32); // bounded backlog; must monitor rejection
        executor.setThreadNamePrefix("batch-cpu-");
        executor.initialize();
        return executor;
    }

    @Bean
    public Step cpuManagerStep(
            JobRepository repository,
            @Qualifier("cpuPartitioner") Partitioner partitioner,
            @Qualifier("cpuWorkerStep") Step workerStep,
            @Qualifier("cpuPartitionExecutor") TaskExecutor executor) {
        return new StepBuilder("cpu.manager", repository)
                .partitioner("cpu.worker", partitioner)
                .step(workerStep)
                .gridSize(16)
                .taskExecutor(executor)
                .build();
    }
}
```

In `application.yml`:

```yaml
batch:
  tuning:
    pool-size: 4
```

**Explaining the numbers:**

- `pool-size: 4` is a starting configuration **assuming** the job has a budget of roughly 4 CPUs. It should not be copied verbatim into every environment.
- `gridSize(16)` creates smaller partitions to distribute work and reduce load skew; **it does not run 16 threads** when the pool is 4.
- `queueCapacity(32)` keeps the backlog bounded. If multiple jobs/managers submit tasks concurrently or the grid value is very large, the executor may reject tasks once all 4 threads are busy and the queue is full; Spring will raise an error instead of growing an unbounded queue. Bound both concurrent job executions and dispatched partitions; do not handle rejections with blind retries.
- The worker step and `Partitioner` must guarantee data-range independence on their own. A properly sized pool cannot save a stateful singleton reader with shared state.

To choose the pool per environment, set different values via deployment configuration or benchmarks. For instance, a 2-CPU pod starts at `2`, while a 4-CPU pod tests `2, 3, 4`. Do not automatically compute `availableProcessors() * 4` and apply it across all jobs: wait ratios and downstream limits can differ drastically.

### Multi-threaded step and parallel steps

- **Multi-threaded step:** an executor can serve multiple chunks of the **same StepExecution**. You must verify reader/processor/writer/listener statefulness, checkpoints, and read ordering. Even `@StepScope` does not necessarily create a separate instance per thread because it is scoped per `StepExecution`.
- **Parallel steps (split flows):** the executor manages parallel flows/steps; each flow may have its own executor. The total CPU-bound threads across flows still share **the same pod/JVM CPU budget**.
- **Local partitioning:** `TaskExecutorPartitionHandler` coordinates multiple worker `StepExecution`s within one JVM. `gridSize` determines the number of work slices, while the pool determines concurrency.
- **Remote partitioning:** the **manager** CPU and **worker node** CPUs are two separate budgets. The manager's pool does not represent the CPU capacity of the entire cluster; concurrency must be bounded separately on the workers while accounting for shared DB/downstream services.

## 7. Designing experiments to find the optimal pool size

Choosing pool size should rely on controlled experiments. Keep the **dataset, complexity, CPU quota, DB instance, indexes, transaction policy, and concurrency of other workloads** relatively constant across runs.

Procedure:

1. **Baseline:** run with one worker; capture throughput, job duration, CPU, GC, DB latency, connection wait, lock wait, and reconciliation data.
2. **Classify the bottleneck:** use a profiler, tracing, OS/container metrics, and DB metrics to estimate compute time versus wait time.
3. **Select a test range:** CPU-bound typically tests `1, 2, 3, 4, 6, 8` with around 4 CPUs; I/O-bound can test a wider range while respecting DB/downstream limits.
4. **Run long enough:** benchmark on a sufficiently large dataset, avoiding conclusions from the first few chunks (JVM warm-up, cold caches, or unstabilized connection pools). Repeat each configuration if needed to estimate variance.
5. **Compare both throughput and correctness:** measure committed items/second, job duration, p95/p99 latency, retries, rollbacks, and reconciliation of record counts/business keys.
6. **Pick the point before saturation:** prefer stable throughput with headroom for DB, GC, and other workloads over an unsustainable peak in a single benchmark run.

### Example hypothetical benchmark results

Suppose a predominantly **CPU-bound** job runs in a 4-CPU container sharing a healthy database. These numbers **only illustrate how to make decisions**, not actual measurements or universal recommendations:

| Pool size | Avg CPU | Throughput (item/s) | Relative job duration | Guidance |
| ---: | ---: | ---: | ---: | --- |
| 1 | 26% | 850 | 100% | Baseline, plenty of free CPU |
| 2 | 51% | 1,640 | 52% | Near-linear scaling |
| 3 | 75% | 2,320 | 37% | Good efficiency |
| 4 | 92% | 2,760 | 31% | Potentially a good choice |
| 6 | 100% | 2,730 | 31% | No throughput gain, little headroom |
| 8 | 100% | 2,490 | 34% | Contention/GC/throttling needs investigation |

In this scenario, **pool 3 or 4** is worth considering; choose 3 if the pod has other responsibilities or experiences spikes, or choose 4 if tail latency/GC/retry metrics remain healthy and CPU is nearly dedicated to the job. Do not conclude "pool 4 is optimal" for an I/O-bound workload.

### Reading the metrics flow

```mermaid
flowchart TD
    A[Increase worker count] --> B{Did throughput increase?}
    B -->|Yes, errors/latency still healthy| C[Record metrics and try next level]
    B -->|No| D{Is CPU saturated?}
    D -->|Yes| E[Reduce/keep pool; inspect GC, contention, throttling]
    D -->|No| F{Is DB/downstream waiting or rate-limited?}
    F -->|Yes| G[Optimize I/O, indexes, locks, connection pool, quotas]
    F -->|No| H[Check queue, sequential reader, partition skew, synchronization]
    C --> I[Compare stability and headroom]
    E --> I
    G --> I
    H --> I
```

Do not look solely at **CPU utilization**; it reflects CPU usage within the scope of the reported metric. If a container is throttled, CPU can show 100% of quota while workers are stalled. If CPU is low yet throughput does not increase, the culprit is usually I/O, queuing, locks, or a sequential step.

## 8. Observability tools and metrics

| Group | Metrics/observation points | Investigation question |
| --- | --- | --- |
| **CPU/container** | CPU usage vs. quota, `nr_throttled`, throttled time, run queue | Are workers getting enough CPU-time? |
| **JVM** | Thread count, GC pause/heap occupancy, allocation rate, CPU profile | Does increasing the pool worsen GC/contention? |
| **Executor** | Active thread count, pool size, queue size, completed task count, rejected tasks | Are tasks waiting in the queue or getting rejected on submission? |
| **Spring Batch** | `readCount`, `writeCount`, `commitCount`, `rollbackCount`, `skipCount`, duration per `StepExecution`/partition | What is the successful commit throughput, and are any partitions abnormally slow? |
| **Database** | Active/idle connections, connection acquisition latency, SQL p95, lock waits, deadlocks, IOPS | Does the DB bottleneck before CPU? |
| **Downstream** | RPS, p95/p99 latency, 429/503 responses, timeouts, retries | Has concurrency exceeded quotas or processing capacity? |
| **Business results** | Expected ID count, actual written record count, duplicate/conflict count | Did increasing the pool produce wrong or duplicate results? |

Example metadata query to compare per-partition durations within a single execution (schema/table names may vary by setup):

```sql
SELECT step_name, status, read_count, write_count,
       commit_count, rollback_count, start_time, end_time
FROM BATCH_STEP_EXECUTION
WHERE job_execution_id = :jobExecutionId
ORDER BY start_time, step_name;
```

The same `JobExecutionId` can show the manager step alongside multiple worker `StepExecution`s. One partition processing 90% of the data while others sit idle indicates **data skew**; increasing the pool generally will not fix a single trailing partition holding up the entire job.

When using Spring Boot Actuator/Micrometer, you can instrument the executor, JVM, and datasource; exact metric names depend on dependencies, versions, and bindings. Do not assume every metric is enabled out of the box. In logs/spans, attach `jobName`, `jobExecutionId`, `stepName`, `partitionId`, and avoid abusing individual item IDs as labels that cause excessive cardinality.

## 9. Limits that often hit before CPU

### Database pool and transactions

If 8 workers run chunks concurrently, the required connection count does not automatically equal 8 across every architecture. Each worker may need connections for reading, writing, transactions, and the framework also performs metadata access. Budget for the **actual peak connection count** and keep headroom for `JobRepository`, other steps, and co-located applications.

Suppose a Hikari pool has 10 connections and 8 workers hold 8 connections throughout a chunk; only 2 remain for metadata and other workloads. Scaling up to 16 workers can cause tasks to wait on connections, prolong commits, and hold locks longer. In that case, measure and optimize SQL/transactions, or cap concurrency before adding threads.

### Chunk size and memory

Pool size and chunk size jointly affect memory, transaction duration, and rollback cost:

- Larger chunks can reduce commit overhead but increase lock duration, heap retention, and the amount of work re-executed after a rollback.
- Smaller chunks reduce rollback scope but increase commit frequency and metadata/transaction overhead.
- Paging/cursor readers have their own buffers and thread-safety constraints; each worker partition should have independent state, commonly using `@StepScope` on readers bound to `ExecutionContext`.

If a large pool causes each worker to hold many objects, GC may consume CPU; reducing chunk size or pool size can improve throughput here. Measure allocation/heap rather than guessing.

### Long queues do not make jobs finish faster

A queue is a **buffering mechanism**, not an execution resource. When many tasks are waiting, queue wait time before a worker starts can grow; a high `maxPoolSize` paired with an unbounded queue does not raise concurrency. A bounded queue makes limits explicit, though you must plan how many jobs/partitions are submitted to avoid rejections.

### Retry and restart when scaling

- Faster, more concurrent workers can trigger more deadlocks, timeouts, and rate limits; retries must not be used to mask a persistent bottleneck.
- Each chunk commits independently. With partitioning, one partition can end up `FAILED` while others are already `COMPLETED`. Restarting the same `JobInstance` relies on `JobRepository` and a stable `ExecutionContext`; it does not automatically roll back the entire job.
- Readers/processors/writers/listeners must be thread-safe for the chosen execution mode. `@StepScope` does not mean one instance per thread in a multi-threaded step.
- Writers need duplicate-write protection by business key, such as unique constraints/UPSERT/idempotency keys. Increasing the pool is no substitute for non-overlapping partitions or idempotency.

## 10. Common configuration mistakes

| Symptom | Likely cause | How to inspect/fix |
| --- | --- | --- |
| CPU 100%, throughput drops when adding threads | CPU-bound saturation; context switching, GC, or throttling | Reduce pool, profile CPU/GC, check quota and throttling |
| Low CPU, many threads, yet job remains slow | DB/HTTP wait, locks, queue, or sequential reader | Measure wait/latency, connection acquisition, SQL, and active executor threads |
| `maxPoolSize = 32` but only 4 threads run | `corePoolSize = 4`, queue is large/not full | Understand `ThreadPoolExecutor` thread-growth policy; try core=max if fixed concurrency is needed |
| `gridSize = 32` but only 8 concurrent workers | Executor pool capped at 8 | Distinguish partition count from concurrency |
| Tasks rejected when multiple jobs run concurrently | Bounded queue full or executor shutting down | Limit concurrent tasks/jobs; monitor queue/rejections; avoid infinite retries |
| Frequent connection timeouts/DB locks | Workers contending on DB or overly long transactions | Optimize queries/indexes, reduce pool/chunk, review DB connection budget |
| One partition runs much longer than the rest | Data skew in partitioning or an overly heavy key/file | Partition evenly by **actual workload**, split into smaller partitions |
| Duplicate writes on retry/restart | Non-idempotent writer, overlapping partitions | Unique constraints, stable business IDs, fault-injection testing |
| Adding remote nodes barely changes manager CPU | CPU work happens on remote workers; manager only coordinates | Monitor per-node CPU, broker, and shared DB |

## 11. Practice exercises

**Exercise 1 — Choosing a CPU-bound starting point.** A job has a 6-vCPU quota, its processor uses CPU nearly full-time, and makes no API calls. The application also runs a small reporting job. Propose an initial pool size range to benchmark, and explain why `12` threads will not automatically deliver twice the speed of `6`.

**Exercise 2 — Calculating with I/O.** A job has 4 CPUs and a 0.75 CPU target. A worker needs 15 ms of CPU and waits roughly 45 ms on the DB. Calculate the pool using the heuristic `N × U × (1 + W/C)`. If the DB only has 8 connections safely available for this job, how many workers will you test first? Why not pick the mathematical value outright?

**Exercise 3 — Finding the bottleneck.** When increasing the pool from 4 → 8, throughput rises only 2%; CPU stays at 58%, while connection acquisition p95 jumps from 200 ms → 1,500 ms. Analyze the metrics to decide between adding CPU, expanding the thread pool, optimizing the DB, or reducing concurrency. Explain how to validate the change with a controlled benchmark.

**Exercise 4 — Partitioning and restart.** A manager has `gridSize = 24` and a 6-thread executor. One partition fails while 23 partitions complete. Explain the number of concurrent workers, which metadata must be preserved to restart the right `JobInstance`, and why the writer must handle receiving the same business ID again.

## 12. Checklist when deciding pool size

- [ ] Document the **effective CPU** count, quota/cpuset, and any jobs sharing the CPU budget.
- [ ] Classify CPU-bound, I/O-bound, or mixed using a profiler and real wait metrics.
- [ ] Pick a **test range**, rather than hardcoding a single "formula" number across all environments.
- [ ] Verify `corePoolSize`, `maxPoolSize`, `queueCapacity`, task rejections, and jobs submitted to the executor.
- [ ] Distinguish `gridSize`, pool size, chunk size, and concurrency per Step/flow/node.
- [ ] Account for DB connections, heap, transaction duration, downstream rate limits, and metadata.
- [ ] Measure successful commit throughput, tail latency, CPU throttling, GC, and queue/lock waits.
- [ ] Reconcile data after benchmarks and test faults/retries/restarts to prove correctness.
- [ ] Finalize a pool size with headroom and record the **benchmark conditions** for future tuning comparisons.

## 13. Key takeaways

For **CPU-bound** workloads, worker pools generally start near the **effective CPU** count. For **I/O-bound** workloads, more workers than CPUs may be needed to overlap wait time, yet useful parallelism remains capped by the database, memory, network, locks, and downstream services. In Spring Batch, `gridSize` defines work splitting, `TaskExecutor` caps concurrency, and chunk/transaction settings along with data design determine overhead and restartability. **The best pool is one that delivers stable throughput gains while keeping results accurate and resources within limits**.

**References:**

- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html)
- [Spring Framework — `ThreadPoolTaskExecutor` API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/scheduling/concurrent/ThreadPoolTaskExecutor.html)
- [Java Platform — `ThreadPoolExecutor` API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html)
- [Kubernetes — Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/)
