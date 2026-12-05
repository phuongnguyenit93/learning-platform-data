# Resource Exhaustion Testing in Spring Batch

## 1. Purpose and Context

**Resource exhaustion** occurs when one or more resources required by a batch job run out or approach their limits: CPU, heap, threads, JDBC connections, buffers, disk space, I/O, network connections, or dependent service capacity. Even before full exhaustion hits, the system typically enters **saturation**: queues lengthen, wait times climb, and adding more workers stops increasing throughput.

Within the **SPRING_BATCH_SCALING_OPERATIONS** module, scaling Spring Batch via multi-threaded steps, parallel steps, partitioning, or distributed processing makes sense only when aggregate load fits inside real resource budgets. This test discipline helps pinpoint saturation thresholds, set concurrency caps, evaluate self-recovery, and prove data stays accurate when a job runs short on resources.

After this lesson, you will be able to:

- Build targeted pressure tests for individual resources inside an isolated test environment.
- Distinguish CPU, heap/GC, connection pool, thread pool, database, disk, and external system bottlenecks using metrics.
- Measure throughput degradation, latency, error rates, and restart quality as concurrency increases.
- Choose concurrency, queue, chunk, partition, and backpressure limits backed by evidence.
- Define stop conditions and pass criteria so tests remain safe and reproducible.

> **Scope:** Controlled load testing in staging/test environments using synthetic or authorized datasets. Never intentionally exhaust resources on shared production systems.

## 2. Where Does Resource Exhaustion Appear?

A job can read data faster than it writes, spawn too many in-flight chunks, or force dozens of partitions to fight over one connection pool. Common patterns:

| Resource | Exhaustion Mechanism | Signals to Measure | Typical Consequence |
|---|---|---|---|
| CPU | Too many processors, serialization, compression, or CPU thread contention | CPU utilization, load/runnable threads, throughput | CPU near 100%, flat throughput, rising per-chunk duration |
| Heap / GC | Large chunks, many concurrent items, queued object buildup, unbounded caches | Heap used/committed, old-gen, GC pauses/time, OOM | Frequent GC, long pauses, `OutOfMemoryError` |
| Worker threads | Executor overloaded or unbounded queue | Active threads, queue depth, rejected tasks, thread dumps | Tasks pile up, latency climbs, may stop accepting work |
| JDBC connections | Concurrent transactions exceed pool or database limits | Active/idle/pending connections, acquisition latency, timeouts | Connection waits, timeouts, rollbacks, job failure |
| Database | Queries/transactions contend on locks, CPU, IOPS, or DB connections | Lock waits, deadlocks, slow queries, DB CPU/IO, txn duration | Slow writes, rising retries/rollbacks, falling throughput |
| Disk and file handles | Temp files, sorts/spills, excessive logs, unclosed reader/writer handles | Disk free, IOPS, I/O wait, open files/handles | `IOException`, disk full, blocked reads/writes |
| Network, API, broker | Too many requests, connections, unacked messages, or rate limits | Request latency, timeouts, 429/5xx, consumer lag, in-flight | Retry storms, growing backlog, falling throughput |

Two frequently overlooked points:

1. **Shared resources do not live solely inside workers.** `JobRepository`, metadata connection pools, business databases, message brokers, and external APIs all have limits. Concurrent jobs must sum their combined demand.
2. **Exhaustion can stem from queued backlog rather than active work.** An unbounded queue can mask overload for minutes before blowing heap or dragging out job completion.

For example, a job reads 2 million records, splits into 12 partitions, and processes multiple chunks per worker. If every partition writes to a database through an 8-connection pool, threads block waiting for connections. Bumping from 12 to 24 partitions can increase wait times and timeouts while reducing successfully written records per second.

## 3. Defining Resource Budgets Before Testing

No single thread count or chunk size fits every workload. Before each test, document explicit budgets:

| Parameter | Meaning During Testing |
|---|---|
| Concurrent jobs/steps | Total load-generating sources in one JVM and across the cluster |
| Chunk size | Items held and processed inside one transaction/chunk |
| Actual active workers | Governed by executor config, Step task throttling, and queue state |
| Grid size / partition count | Logical work splitting; does not automatically equal active workers |
| Connection pool | App-wide connection cap; reserve headroom for `JobRepository` and other tasks if shared |
| Memory per item | Includes object graphs, temporary processor/writer data, and JVM overhead |
| External rate limits / DB capacity | Throughput ceiling of the slowest pipeline stage |

For homogeneous workloads, use rough estimates **for test planning**—never as exact memory guarantees:

~~~text
In-flight item memory (approx.)
  ≈ concurrent chunks × chunk size × average retained bytes per item

Total memory
  ≈ JVM baseline + in-flight item memory + queues/buffers/caches
    + reader/writer/driver memory + GC overhead

Connection demand (approx.)
  ≈ truly concurrent DB transactions/requests
    + connections reserved for metadata/health checks/other tasks
~~~

Hypothetical example: 8 concurrent chunks × chunk size 500 × 4 KiB average item + temp data yields ~15.6 MiB for active item payloads alone. That excludes object retention, intermediate structures, JDBC buffers, queues, GC, and other batch jobs. Measure actual heap rather than deciding from a single multiplication.

For JDBC, a thread may not hold a connection across its entire lifecycle, yet concurrent writes still demand connections simultaneously. When multiple datasources exist, measure each pool and total DB capacity. Across multi-JVM workers, multiply pool budgets by instance count against cluster-wide DB limits.

**Principle:** Start low, then step up concurrency while watching both the application and dependencies. When throughput stops improving while wait times or errors climb, you have crossed past the efficient region.

## 4. Designing Repeatable Tests

### 4.1. Preparing the Baseline

Build a representative dataset: small and large items, realistic size distributions, enough rows to clear JVM and DB startup phases, and skewed partitions if production has skew. Every run must share identical input data, infrastructure config, and DB state. Use isolated job instances/parameters and output namespaces so runs never read leftovers from prior runs.

Record JDK and Spring Batch versions, JVM heap flags, container CPU/memory limits, pool config, chunk size, parallelism, worker/instance counts, DB config, co-located traffic, and run timestamps. Warm up when appropriate; run multiple iterations per configuration to separate random noise from real trends.

At baseline, measure sustainable throughput (items/sec), completion time, p95/p99 chunk or write duration, heap/GC usage, CPU, pending connections, queue depth, and error rates. Always verify actual output record counts rather than relying on `COMPLETED` status alone.

### 4.2. Test Matrix

| Test Type | Execution Method | Question to Answer |
|---|---|---|
| Load ramp | Step 1 → 2 → 4 → 8 → 12 workers or architecture equivalent | At what point does throughput stop scaling proportionally? |
| Stress | Push past expected load briefly under safety caps | Which resource saturates first? In what order do errors appear? |
| Spike | Suddenly spike partition/job count or item volume, then drop | Does the queue drain backlog and recover latency? |
| Soak/endurance | Sustain high yet valid load across many job cycles | Are there memory leaks, connection leaks, handle growth, or throughput drift? |
| Resource constraint | Reduce CPU quota, heap, pool size, or I/O bandwidth **in a controlled test** | How does the system degrade—clean backpressure/timeouts or crashes? |
| Recovery/restart | Fail a run cleanly at a controlled point, restore resources, and restart | Any duplicate writes, omissions, corrupt checkpoints, or infinite retries? |

Change only **one primary variable group** per sweep. For example, to evaluate the JDBC pool, fix partition count and chunk size while stepping pool size across 4, 8, and 12; test concurrency interactions separately afterward. Changing pool, chunk, CPU, and worker count together obscures causality.

### 4.3. Guardrails and Stop Conditions

Before running, define **automatic stop thresholds** appropriate for the environment: heap nearing limits with continuous GC, timeouts exceeding agreed thresholds, DB latency impacting shared services, low disk free space, or runaway queue growth. Set test timeouts, item/job caps, retry limits, and resource quotas. Triggering disk-full or DB disconnects must happen strictly against isolated test resources.

Capture logs, metrics, and `JobRepository` state even on failed runs; never wipe state before analyzing restarts.

## 5. Configuration Example for Controlling Pressure

The snippet below shows configuring a **bounded-thread, bounded-queue `TaskExecutor`** for a multi-threaded step. The `StepBuilder` API reflects Spring Batch 5.x conventions; verify APIs if using a different version.

~~~java
import java.util.concurrent.ThreadPoolExecutor;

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
class ResourceTestBatchConfig {

    @Bean
    ThreadPoolTaskExecutor batchWorkerExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(8); // Prevent unbounded queue growth
        executor.setThreadNamePrefix("batch-resource-test-");
        executor.setRejectedExecutionHandler(
            new ThreadPoolExecutor.CallerRunsPolicy()
        );
        return executor;
    }

    @Bean
    Step resourceTestStep(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            ItemReader<String> threadSafeReader,
            ItemProcessor<String, String> processor,
            ItemWriter<String> writer,
            @Qualifier("batchWorkerExecutor") TaskExecutor executor) {

        return new StepBuilder("resourceTestStep", jobRepository)
            .<String, String>chunk(200, transactionManager)
            .reader(threadSafeReader)
            .processor(processor)
            .writer(writer)
            .taskExecutor(executor)
            .build();
    }
}
~~~

Configuration notes:

- **4 threads and queue 8** is a starting point for observation, not an optimal universal setting. Step up gradually in tests alongside connection pool and CPU measurements.
- **`CallerRunsPolicy`** forces the submitting thread to execute the task when the executor fills, providing backpressure. Verify actual Step behavior when switching rejection policies; it does not replace global rate/admission controls.
- **Chunk 200** bounds items per chunk and transaction scope. Larger chunks cut commit overhead while increasing memory footprint and rollback replay cost.
- **Reader and writer must be thread-safe.** Many `ItemReader` and `ItemWriter` implementations hold state and are not thread-safe by default. For stateful readers, use partitioning with dedicated per-`StepExecution` readers or proper synchronization—never assume `@StepScope` creates a separate reader per thread.
- **Pool size alone does not guarantee concurrent chunk count.** Some Spring Batch versions/configs enforce step-level concurrency limits (such as legacy throttle mechanisms). Measure active threads and in-flight chunks and check your exact version's APIs, especially above 4 workers.

In parallel steps or partitioning, total load equals all active workers combined, not one Step's executor threads. In remote partitioning or remote chunking, also account for instance counts, prefetch, consumer concurrency, and per-worker connections. A bounded queue in one process does not guarantee cluster-wide backpressure.

## 6. Collecting and Interpreting Metrics

Synchronize timestamps across at least three layers:

| Layer | Metrics / Observations | Meaning |
|---|---|---|
| Spring Batch | Job/Step start-end, `readCount`, `writeCount`, `filterCount`, `skipCount`, `commitCount`, `rollbackCount`, exit status | How the job progresses; whether unusual commits/rollbacks/skips occur |
| JVM / application | CPU, live threads, heap/old-gen, GC time/pauses, executor active, queue depth, rejections, retry counts | Internal saturation, long object retention, or excessive queueing |
| Dependent systems | JDBC active/idle/pending and acquisition timeouts, DB CPU/locks/IO, disk, network, API 429/5xx, broker lag | Whether the bottleneck sits outside or inside the JVM |

Export metrics via Micrometer/Actuator, JFR, GC logs, datasource pool instrumentation, and OS/cluster dashboards per your stack. Exact metric names depend on libraries and versions; avoid brittle dashboards tied to one mutable name. For `ThreadPoolTaskExecutor`, inspecting `activeCount`, `poolSize`, and `queue.size` directly at runtime is also helpful.

Derived metrics:

~~~text
Throughput (items/s) = successfully written items / measured duration (seconds)
Error rate           = failed operations / total attempted operations
CPU efficiency       = successfully written items / CPU-seconds consumed
Backlog trend        = pending count at window end - pending count at window start
Restart recovery     = time from resource restoration until job completes accurately
~~~

Count **successfully written items** by committed outputs and reconcilable target state. Processors filter, retry, and roll back—never subtract `writeCount` from `readCount` and call the gap data loss. When intentional skips exist, follow business reconciliation rules.

Read metric **time series**, not isolated snapshots:

- High steady CPU, many runnable threads, no connection bottleneck: points to CPU saturation or contention.
- Sawtooth heap after GC whose baseline keeps climbing, plus denser full GCs: inspect object retention in buffers, caches, and queues.
- JDBC pending climbs while active stays pinned at max and acquisition time grows: pool or database overloaded. Enlarging the pool blindly can shift contention onto the DB.
- Queue grows continuously while throughput stays flat: producer outpaces consumers; throttle input or increase true processing capacity.
- Rollbacks/retries climb alongside lock waits and query latency: likely DB contention and a retry storm.

A "connection timeout" log shows connection checkout failed, yet **is not enough** to conclude you simply need a larger `maximumPoolSize`. Distinguish an undersized pool, long-held transactions, lock contention, and an overloaded database.

## 7. Analyzing Illustrative Results

Assume identical dataset and chunk size 200 while scaling only active workers. The table below contains **hypothetical numbers for reasoning practice**, not real Spring Batch benchmarks:

| Active Workers | Throughput (items/s) | p95 Chunk (ms) | Avg JDBC Pending | Rollbacks |
|---:|---:|---:|---:|---:|
| 2 | 1,800 | 240 | 0 | 0 |
| 4 | 3,300 | 260 | 0 | 0 |
| 8 | 4,100 | 520 | 3 | 2 |
| 12 | 3,700 | 1,400 | 9 | 28 |

From 2 to 4 workers, throughput scales strongly. From 4 to 8, gains taper and p95 roughly doubles. From 8 to 12, throughput **drops** despite more workers while JDBC pending and rollbacks spike—signaling saturation or overload along the data access path. Next, inspect transaction hold times, pool max, DB locks/IO/CPU, and co-located DB workloads.

Do not immediately conclude "4 is best" from this table alone: also weigh SLO deadlines, multi-run stability, spare headroom, and impact on other jobs. If enlarging the pool cuts pending waits yet DB lock waits keep climbing, optimizing queries/indexes, transaction scope, or write partitioning beats adding connections.

### Short Diagnostic Workflow

1. **Hold workload constant** and compare runtime and throughput against baseline.
2. **Identify which metric spiked first:** CPU, heap/GC, executor queue, JDBC pending, DB locks, or network timeouts.
3. **Check shared resources** across steps/jobs/instances for competing non-test workloads.
4. **Adjust one limit** (workers, chunk size, pool, prefetch, rate limit) and re-run on identical data.
5. **Reconcile outputs and restarts**, even after throughput improves.

## 8. Testing Exhaustion Behavior and Restartability

Resource exhaustion tests correctness, not just speed. When connection pools exhaust, apps hit timeouts; when heap truly exhausts, processes can die before flushing checkpoints. In chunk-oriented steps, commits and `ExecutionContext` underpin resumption, yet restartability still hinges on reader/writer contracts and transaction boundaries.

Recovery test scenario:

1. Run a job with **fixed input** and clear output identity keys.
2. After partial commits, inject a controlled resource constraint in the test environment (e.g., shrink pool/CPU quota or sever a test dependency). Log timestamps and `StepExecution` states.
3. Verify the job stops/fails as expected with bounded timeouts and retries; capture last committed progress, errors, and rollbacks.
4. Restore the dependency and restart via standard Spring Batch mechanisms, ensuring job instance/parameters never accidentally spawn a fresh independent run.
5. Reconcile counts, unique keys, checksums/business totals, and side effects. Confirm queues, threads, connections, and heap return to baseline after completion.

Pay special attention to:

- **Idempotency:** Chunks may replay after failures or restarts; writes need business keys, UPSERTs, deduplication, or equivalents to prevent duplicate writes.
- **Retries:** Retry transient errors only, with sensible max attempts, backoff, and jitter. Blindly retrying against a saturated DB makes things worse. Separate config/bad-data errors from transient faults.
- **Timeouts:** Align connection acquisition, SQL, external I/O, and job/test timeouts consistently. Too long stalls threads; too short triggers false failures.
- **Skips:** Never use unbounded skips to force `COMPLETED` during resource shortages. Skips belong strictly to audited data rules.
- **Leaks:** Across multiple passing and failing runs, open connections, threads, file handles, and post-GC heap must return to steady baseline.

If the entire process dies from OOM, final logs and metadata may never flush. When evaluating restartability, include controlled process kills and verify actually committed state instead of assuming JVM crashes always leave neat exit statuses in `JobRepository`.

## 9. Setting PASS/FAIL Criteria

Lock criteria against system SLOs before testing. **Illustrative example only:**

| Item | Example Pass Criterion |
|---|---|
| Throughput | Sustain at least 3,000 items/sec over steady window at target load |
| Latency | p95 chunk processing under 800 ms at target load |
| Resource stability | Zero OOMs, sustained post-GC heap growth, or runaway queue growth |
| Dependencies | Zero connection acquisition timeouts; DB lock waits within agreed threshold |
| Correctness | Outputs reconcile accurately; zero lost or duplicated business side effects |
| Recoverability | After lifting resource constraints, restart finishes within target RTO with zero duplicates |
| Overload handling | Under overload, pressure stays bounded, errors surface clearly, and system recovers once load eases |

In stress tests, **zero errors at every load level is not required**. What must be proven is that saturation thresholds are quantified, errors stay bounded, cascading collapse does not occur, and the system recovers cleanly. A job failing cleanly with explicit timeouts and alerts when pushed past quota can be the expected passing behavior.

Every test report should document: workload and input data; topology and versions; workers/chunks/partitions/pools/quotas; charts for throughput, p95/p99, heap/GC, CPU, and queues/JDBC; saturation onset timestamp; initial error and cascading errors; reconciliation/restart results; proposed config changes; and follow-up validation runs.

## 10. Hands-On Exercise

**Scenario:** A 5-million-record import job runs with 4 partitions, chunk size 250, and a 10-connection JDBC pool. The team wants to scale to 16 partitions to cut runtime, while the app also needs connections for metadata and background tasks.

Execute in a test environment:

1. Measure baseline at 4 partitions; record throughput, p95 chunk duration, heap, CPU, active/pending JDBC connections, rollbacks, and target row count.
2. Test 8 then 16 partitions with chunk size and workload fixed. Measure **actual active workers** rather than inferring concurrency from `gridSize`.
3. Re-test with concurrency capped to match pool and DB budgets; watch queues and connection waits.
4. Inject a controlled dependency outage; recover, restart the job, and reconcile output against baseline.
5. Recommend a maximum safe configuration with headroom, presenting concrete evidence why it outperforms alternatives.

**Self-check questions:** If scaling workers from 8 to 16 raises CPU slightly while spiking JDBC pending, rollbacks, and p99, which database metrics do you inspect first before enlarging the connection pool, and why? If post-GC heap climbs higher after every GC cycle during a soak test, how do you inspect object retention across queues, caches, and readers/writers?

## 11. Takeaways

Resource exhaustion testing must pinpoint the **first limiting resource**, **degradation onset threshold**, **overload response**, and **accurate post-recovery completion**. Raising concurrency accelerates batches only up to a point; beyond it, queueing, contention, and retries slow everything down. Base scaling decisions on time-series metrics and repeatable tests while keeping spare headroom for `JobRepository` and shared components.
