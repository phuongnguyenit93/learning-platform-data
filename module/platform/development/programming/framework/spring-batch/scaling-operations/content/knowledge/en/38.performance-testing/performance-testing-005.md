# Benchmarking Queue Capacity in Spring Batch: Measuring Backlog, Tail Latency, and Overload Thresholds

When migrating a Spring Batch job from sequential execution to a multi-threaded step or partitioning, teams often bump `queueCapacity` from 100 to 10,000 thinking "more waiting room will make it faster." In a load test, task rejections might drop, yet the job still finishes slowly, heap usage climbs, trailing partitions wait a long time, and when the database drops connections, thousands of queued tasks retry at once. **A larger queue does not create extra processing capacity; it only changes where and how long backlog accumulates.**

**Benchmarking queue capacity** is a controlled load-testing workflow that varies queue size under equivalent conditions, measuring **committed business throughput, queue wait time, end-to-end latency, rejections, memory, retry/restart behavior, and downstream dependency impact** to pick a bounded queue size matching SLAs. The right result is neither the largest possible capacity nor always zero, but the ability to absorb bursts **without sacrificing data correctness or recoverability**.

This lesson belongs to the **Performance testing** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module: scaling Spring Batch with multi-threaded steps, parallel steps, partitioning, remote partitioning, and remote chunking for large workloads. Examples target **Spring Batch 5.x, Spring Framework 6.x, and Java 17**, while distinguishing `ThreadPoolTaskExecutor` queues from broker backlogs. Always verify your exact version, transaction boundaries, thread safety, load numbers, and retry policies before promoting any configuration to production.

**By the end of this lesson, you should be able to:** identify which queue you are benchmarking, calculate capacity, build reproducible tests, measure P50/P95/P99 queue wait, locate saturation points, choose a configuration with headroom, and prove zero lost or duplicated items on rejections or worker crashes.

## 1. "Queue Capacity" of Which Queue?

Multiple queues coexist in Spring Batch. They **do not share a single parameter**:

| Queue | Who Produces Work? | Who Consumes Work? | Typical Configuration / Limit |
| --- | --- | --- | --- |
| **Local TaskExecutor queue** | Partition manager, split flow, app executor | Threads in one JVM | `ThreadPoolTaskExecutor.setQueueCapacity(...)` |
| **Chunk scheduling / repeat** | Framework processing multiple chunks | Chunk workers or executor per Spring Batch version | Step executor, repeat policy, and concurrency |
| **Remote partition request queue** | Manager/partition handler | Remote partition workers | Broker capacity, dispatch window, consumer concurrency |
| **Remote chunking request queue** | Manager reader emitting `ChunkRequest` | Workers processing/writing chunks | Broker backlog/retention/prefetch, in-flight cap |
| **Reply queue** | Remote workers | Manager reply consumer | Reply routing, consumer count, retention |
| **HTTP/JDBC pool wait queue** | Tasks needing connections | Connection pool | Max connections and checkout/lease timeout |
| **Scheduler backlog** | Cron/upstream producer | Job admission/coordinator | Run-level queue, priorities, business deadlines |

**Benchmarks must name the exact queue being varied.** A `queueCapacity=128` setting in a local executor does not prove the broker can hold 128 messages or Hikari allows 128 connections.

If tasks are submitted synchronously and the caller blocks, backpressure can emerge naturally at the producer. If a producer publishes unboundedly to a broker, shrinking the local consumer queue may simply **push backlog back into the broker**; always measure end-to-end.

## 2. Capacity, Concurrency, Backlog, and Throughput Are Four Different Variables

| Term | Unit | Meaning |
| --- | --- | --- |
| **Queue capacity (Q)** | waiting tasks/messages | Work units allowed to queue before admission/rejection triggers |
| **Active concurrency (C)** | in-flight tasks | Work units actively occupying worker slots |
| **Arrival rate (λ)** | tasks/sec | Rate at which the source submits work into the measured boundary |
| **Service/completion rate (μ_total)** | tasks/sec | Worker completion rate under measured conditions |
| **Queue occupancy (Lq)** | tasks | Tasks waiting in the queue, excluding active tasks |
| **Queue wait (Wq)** | ms/sec | Time from submit/accept until a worker starts executing |
| **End-to-end latency (W)** | ms/sec | Time from accept until durable output/response |
| **Rejection** | tasks/s and % | Tasks refused because executor/admission is full |
| **Backpressure** | flow control | Upstream signal slowing or pausing workload submission |

**Do not confuse `queueSize=0` with "no work."** Workers may be 100% busy while the producer is blocked, preventing new tasks from entering the queue. Conversely, an empty executor queue does not rule out an exhausted downstream HTTP connection pool.

**Do not confuse `threadCount=16` with 16 chunks/s capacity.** A worker finishing a chunk in 400 ms ideally handles 2.5 chunks/s, but if DB lock contention or API throttling raises latency to 1 second, capacity drops sharply.

## 3. Diagram: Where the Queue Sits in a Partition Step Pipeline

```mermaid
flowchart LR
    SRC["Job / Partition manager"] --> A{"Admission"}
    A --> Q["Bounded executor queue (Q)"]
    A -->|Idle worker available| W["Active worker threads (C)"]
    Q --> W
    W --> R["Reader + Processor + Writer"]
    R --> T["Business transaction / commit"]
    T --> JR["JobRepository checkpoint"]
    R --> DEP["DB / HTTP / upstream broker"]
    Q -.->|Queue age / depth| O["Metrics"]
    W -.->|Busy / completion / rejection| O
    DEP -.->|Pool wait / latency| O
    JR -.->|Commit / rollback / status| O
```

In a `ThreadPoolExecutor`, whether a submitted task runs immediately or queues also depends on core size, max size, and queue policy. The diagram shows logical flow, **not a guarantee that every task passes through the queue before a thread runs it**.

When the queue fills, the system may reject, block the producer, run on the caller thread, or buffer in a broker depending on implementation. **Queue-full behavior** is a mandatory benchmark output—never treat it as a minor detail.

## 4. What Little's Law Helps Explain (and What It Doesn't)

Under Little's Law in steady state:

\[
L=\lambda W
\]

For a queue, you can approximate:

\[
L_q=\lambda_q W_q
\]

Where `Lq` is average waiting tasks, `λq` is steady-state task throughput passing through the queue, and `Wq` is average queue wait time. Always use **identical observation boundaries and time windows**; never mix pre-rejection arrival rate with post-rejection completion rate.

Ideal capacity when `C` workers serve each task in `S` seconds:

\[
\mu_{\mathrm{ideal}}\approx\frac{C}{S}
\]

For example, 12 workers averaging 0.2 seconds per task:

\[
\mu_{\mathrm{ideal}}\approx\frac{12}{0.2}=60\text{ tasks/s}
\]

If a producer continuously submits 80 tasks/s against an effective capacity of 60, backlog grows in this simple model at:

\[
\frac{dB}{dt}\approx80-60=20\text{ tasks/s}
\]

With a queue of 200 starting empty:

\[
T_{\mathrm{fill}}\approx\frac{200}{20}=10\text{ seconds}
\]

This is an **unstable overload state**, so steady-state Little's Law cannot predict long-term bounded latency; `T_fill` is merely an estimate from constant rates. In reality, retries, tail latency, worker availability, and dispatch bursts shift when the queue fills.

**Key takeaway:** Increasing queue capacity from 200 to 2,000 only delays saturation by roughly 10× when arrival exceeds service rate; it does not turn 60 tasks/s into 80 tasks/s.

## 5. What Does Queue Capacity Affect?

A queue that is too small can:

- Reject tasks during brief bursts even when downstream can catch up afterward.
- Fail the manager/dispatcher early if the handler lacks appropriate backpressure.
- Trigger unnecessary retry/redispatch overhead.
- Struggle to absorb GC, network, or database jitter.

A queue that is too large can:

- Create severe **P99 queue wait**, causing jobs to miss SLAs even with zero rejections.
- Inflate memory footprint, GC pauses, and pending future/`StepExecution` retention costs.
- Mask API/DB bottlenecks for minutes, delaying operator detection.
- Trigger retry storms when thousands of queued tasks release simultaneously.
- Prolong shutdown/drain and complicate restarts/checkpoints.
- Starve other jobs/flows sharing the same executor.

A well-sized queue is a **balance point**: large enough to absorb legitimate bursts, yet small enough to propagate overload signals promptly without breaching memory, queue-age/SLA, or dependency budgets.

## 6. Understand ThreadPoolTaskExecutor Mechanics Before Benchmarking

With a standard `ThreadPoolTaskExecutor` backed by JDK `ThreadPoolExecutor` and a **positive queue capacity**:

1. While active threads are below `corePoolSize`, the executor typically creates core threads for new tasks.
2. Once core threads are busy, new tasks typically **enter the queue** until it is full.
3. Only once the queue is full can the executor scale threads up to `maxPoolSize`.
4. When both `maxPoolSize` and the queue are full, the rejection policy applies.

Example:

```text
corePoolSize = 4
maxPoolSize  = 12
queueCapacity = 32

Once 4 tasks are running:
- Subsequent tasks fill the 32 queue slots.
- Only after the queue is full can the pool scale from 4 to 12.
- When all 12 threads are busy and 32 tasks are queued:
  new tasks may be rejected.
```

**Common measurement trap:** Setting `core=4, max=12, queue=10,000` and benchmarking 200 tasks may run on **only 4 threads** because the queue never fills enough to trigger `maxPoolSize`. Raising queue capacity in that setup can actually **reduce throughput** compared to a smaller queue because it stops the pool from scaling up to max.

Additional cases to document explicitly:

- `queueCapacity=0` typically uses direct handoff (`SynchronousQueue`); with no buffered queue, thread scaling and rejection behave differently from positive-capacity queues.
- A huge or unbounded `queueCapacity` allows unbounded wait times; avoid accidental unbounded settings.
- `SimpleAsyncTaskExecutor` is not a reusable thread pool; do not apply `ThreadPoolTaskExecutor` queue benchmarks to it.
- `TaskRejectedException` is thrown by Spring's adapter on rejection; never catch and ignore it.
- `CallerRunsPolicy` slows down the producer but **changes which thread runs the task**, so verify thread-bound transactions and Spring Batch lifecycles carefully.

Never compare `queueCapacity=16` against `queueCapacity=1024` with `core=4, max=12` and blame memory/backlog alone: **effective concurrency may have changed**.

## 7. Write Measurable Hypotheses Before Running

A proper benchmark needs falsifiable hypotheses, for example:

> With 8 active partition workers, chunk P95 around 300 ms, bursts lasting up to 2 seconds, and spare database headroom, increasing queue capacity from 16 to 64 will eliminate burst rejections without pushing P99 queue wait past 3 seconds or cutting committed throughput by more than 5%.

Define measurement criteria:

| Category | Metric | Example Criterion |
| --- | --- | --- |
| Throughput | Unique business items committed/s | No significant regression vs. baseline |
| Queue | P50/P95/P99 queue wait, max age | P99 within allocated waiting budget |
| Rejection | Rejected tasks/% | Zero at target load; deterministic behavior under overload |
| Resources | Heap used, allocation/GC P99, CPU | Within memory budget |
| Dependencies | Hikari pending, HTTP 429/503, DB locks | Does not push overload upstream/downstream |
| Correctness | Missing/duplicate operation keys | Zero discrepancies after retry/restart |
| Recovery | Time to drain, successful restart | Within RTO/runbook |
| SLA | End-to-end job elapsed time | Fits inside batch window |

**Never use "the queue never filled" as your pass criterion:** an intentionally bounded queue should fill during an overload test, failing fast to protect stability. What you must verify is **zero lost work and policy-compliant overload behavior**.

## 8. Load Phases You Must Benchmark

One 10-minute steady-rate run is insufficient. Build a matrix:

1. **Sequential baseline:** One worker, zero/tiny queue, establishing intrinsic latency.
2. **Steady under capacity:** Arrival rate below worker service rate.
3. **Near saturation:** Arrival rate at roughly 70–95% of measured capacity.
4. **Burst:** Sudden 2–10× arrival spike over a short interval.
5. **Sustained overload:** Arrival > service long enough to fill the bounded queue.
6. **Downstream slowdown:** Raise API/SQL latency while holding input rate constant.
7. **Retry storm:** Inject production-like transient failure rates and backoff.
8. **Worker crash/restart:** Kill JVM while tasks sit queued and in-flight.
9. **Warm recovery/drain:** Stop the producer and measure queue drain time.
10. **Scale-out/scale-in:** Vary worker/JVM counts and verify cluster-wide quotas.

Important: Bounded batches often exhibit **"manager submits a burst then waits"** arrival patterns, unlike continuous streaming producers sending 80 tasks/s. Test both **bulk dispatch** and **rate-controlled arrival** if your production system encounters both.

## 9. Benchmark Input Variable Matrix

Record at minimum:

| Variable | Example Value | Hold Constant When Comparing Queue Capacity? |
| --- | --- | --- |
| Dataset | 2.4 million records, same key distribution | Yes |
| Chunk size | 200 items | Yes |
| Partition count / gridSize | 16 / 32 | Yes within a series |
| Core/max threads | 8 / 16 | Yes when isolating queue |
| Queue capacities | 0, 8, 32, 128, 512 | Primary variable |
| Input arrival shape | burst/steady/overload | Same profile |
| DB connection pool | 24 | Yes |
| HTTP concurrency/rate limit | 16, known quota | Yes |
| Retry policy | 3 attempts with jitter | Yes |
| JVM heap/GC/CPU | 2 GiB heap, 4 vCPU | Yes |
| Worker replicas | 1, then 4 | Yes per topology |
| Logging/sampling | Identical low-cardinality metrics | Yes |
| Failure injection | 429s, DB slowdown, crashes | Same test schedule |

To compare queue sizes cleanly, never alter pool size, chunk size, worker replicas, and HTTP latency at the same time. That mixes **four separate experiments**, making causal attribution impossible.

## 10. Bounded ThreadPoolTaskExecutor Configuration Pattern

In Spring Framework 6.x / Spring Boot 3, configure a dedicated executor for partition work:

```java
import java.util.concurrent.ThreadPoolExecutor;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
public class PartitionExecutorConfig {

    @Bean(name = "partitionExecutor")
    public ThreadPoolTaskExecutor partitionExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();

        executor.setCorePoolSize(8);
        executor.setMaxPoolSize(16);
        executor.setQueueCapacity(32);
        executor.setThreadNamePrefix("partition-");
        executor.setRejectedExecutionHandler(
                new ThreadPoolExecutor.AbortPolicy());
        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(60);

        // Managed as a Spring bean: framework handles init/destroy lifecycle.
        return executor;
    }
}
```

**Snippet limitations:** This creates only the executor bean; Job, Step, Partitioner, DataSource, and transaction manager must be provided by the application. Spring Batch does not automatically ensure every partition enters the queue if the manager submits too many and the executor rejects them.

**Do not default blindly to `CallerRunsPolicy`**: running a partition task on the manager thread alters transaction, scheduling, and timeout behavior relative to normal execution. When rejection occurs, the job must record recoverable failure state—never catch it and pretend the task succeeded.

## 11. Wiring the Executor into Local Partitioning in Spring Batch 5.x

Example manager step configuring `TaskExecutorPartitionHandler` via builder:

```java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Bean
public Step partitionManagerStep(
        JobRepository jobRepository,
        Partitioner partitioner,
        @Qualifier("workerStep") Step workerStep,
        @Qualifier("partitionExecutor")
        ThreadPoolTaskExecutor partitionExecutor) {

    return new StepBuilder("partitionManagerStep", jobRepository)
            .partitioner("workerStep", partitioner)
            .step(workerStep)
            .gridSize(16)
            .taskExecutor(partitionExecutor)
            .build();
}
```

**Meaning:** `gridSize` is passed to the partitioner/handler; the partitioner determines actual partitions created and the executor governs active concurrency. **Never treat `gridSize` as queue capacity** or assume every partition executes concurrently.

In benchmarks, record `StepExecutions` created, partitions actually submitted/completed, active threads, rejections, and per-partition elapsed times. If `Partitioner` emits more work units than expected, the queue can saturate right during dispatch.

With local partitioning, each `StepExecution` needs isolated reader/writer state or proper thread safety. Queue capacity **never fixes** a shared cursor reader causing missing or duplicate records.

## 12. Testing Queue Saturation with a Deterministic Probe

Before load-testing full Spring Batch jobs, verify pure executor semantics. Java/Spring example, **for test environments only**—never run in production jobs:

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

import org.springframework.core.task.TaskRejectedException;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

public final class QueueSaturationProbe {

    public static void main(String[] args) throws Exception {
        ThreadPoolTaskExecutor pool = new ThreadPoolTaskExecutor();
        pool.setCorePoolSize(2);
        pool.setMaxPoolSize(4);
        pool.setQueueCapacity(3);
        pool.setRejectedExecutionHandler(
                new ThreadPoolExecutor.AbortPolicy());
        pool.initialize();

        CountDownLatch release = new CountDownLatch(1);
        CountDownLatch firstTwoStarted = new CountDownLatch(2);

        Runnable blockedTask = () -> {
            firstTwoStarted.countDown();
            try {
                if (!release.await(30, TimeUnit.SECONDS)) {
                    throw new IllegalStateException("Test timed out");
                }
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            }
        };

        try {
            // Ensure both core workers are genuinely busy.
            pool.execute(blockedTask);
            pool.execute(blockedTask);
            if (!firstTwoStarted.await(5, TimeUnit.SECONDS)) {
                throw new AssertionError("Core workers did not start");
            }

            // Queue holds exactly 3 waiting slots.
            pool.execute(blockedTask);
            pool.execute(blockedTask);
            pool.execute(blockedTask);

            // Queue is full, so the executor can scale up to max=4.
            pool.execute(blockedTask);
            pool.execute(blockedTask);

            // Four active threads + three queued tasks; eighth task rejects.
            try {
                pool.execute(blockedTask);
                throw new AssertionError("Expected task rejection");
            } catch (TaskRejectedException expected) {
                System.out.println("Rejection is bounded");
            }

            System.out.println("Active=" + pool.getActiveCount()
                    + ", queued=" + pool.getQueueSize());
        } finally {
            release.countDown();
            pool.shutdown();
        }
    }
}
```

This test demonstrates behavior when tasks block on a latch; it **does not measure Spring Batch throughput**. If your environment hits races against the 30-second timeout, inspect test infrastructure first. Never use arbitrary `sleep` calls instead of latches to prove queue saturation.

In integration benchmarks, also verify that **`TaskRejectedException` transitions `StepExecution` to a recoverable `FAILED` state**, never silently dropping tasks and marking the job `COMPLETED`.

## 13. Instrumenting Queue Wait with TaskDecorator

Measuring queue occupancy alone does not tell you how long a task waited. `TaskDecorator` lets you timestamp submission and measure elapsed delay until the runnable begins executing in the pool.

```java
import java.util.concurrent.TimeUnit;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.core.task.TaskDecorator;

public final class QueueWaitTaskDecorator implements TaskDecorator {

    private final Timer queueWaitTimer;

    public QueueWaitTaskDecorator(MeterRegistry metrics) {
        queueWaitTimer = Timer.builder("batch.executor.queue.wait")
                .description("Submit-to-run scheduling delay")
                .tag("pool", "partition")
                .publishPercentileHistogram()
                .register(metrics);
    }

    @Override
    public Runnable decorate(Runnable delegate) {
        long submittedAtNanos = System.nanoTime();

        return () -> {
            queueWaitTimer.record(
                    System.nanoTime() - submittedAtNanos,
                    TimeUnit.NANOSECONDS);
            delegate.run();
        };
    }
}
```

Attach it to the executor **before Spring initializes the bean**:

```java
executor.setTaskDecorator(new QueueWaitTaskDecorator(meterRegistry));
```

In your config, inject `MeterRegistry` into the bean method or use a DI factory; this single-line snippet **only illustrates attachment** and should not be copied outside executor setup.

**Measurement boundary:** From decorator creation at task submission until execution starts—capturing scheduling delay, not business work duration, broker queue wait, or metadata checkpointing. Rejected tasks never execute, so the timer **records zero observations** for rejections; track rejections with a dedicated counter/event.

Test decorator semantics whenever executors wrap futures, callbacks, or custom tasks, because the decorated task may differ from the original runnable. Never use `TaskDecorator` to mutate `ExecutionContext` or transaction state.

## 14. Adding Executor Gauges and Rejection Metrics

A `MeterBinder` observing pool state:

```java
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.binder.MeterBinder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Bean
public MeterBinder partitionExecutorMetrics(
        @Qualifier("partitionExecutor")
        ThreadPoolTaskExecutor executor) {

    return registry -> {
        Gauge.builder("batch.executor.queue.size",
                        executor, ThreadPoolTaskExecutor::getQueueSize)
                .tag("pool", "partition")
                .register(registry);

        Gauge.builder("batch.executor.active",
                        executor, ThreadPoolTaskExecutor::getActiveCount)
                .tag("pool", "partition")
                .register(registry);

        Gauge.builder("batch.executor.pool.size",
                        executor, ThreadPoolTaskExecutor::getPoolSize)
                .tag("pool", "partition")
                .register(registry);
    };
}
```

Spring Boot can auto-bind `MeterBinder` beans when Micrometer auto-configuration is active; if managing registries manually, call `bindTo(registry)` accordingly. Check actual exported metric names (Prometheus converts dots to underscores and appends unit suffixes).

**Rejection counter:** Wrap dispatch/`TaskExecutor` or install a custom rejected execution handler that increments a low-cardinality `Counter` and *rethrows*, rather than recording a metric and dropping the task. Avoid double-counting in both handler and caller. In Spring Batch, rejections must surface in lifecycle/failure state, never hidden as "temporary queue full."

## 15. Multi-Threaded Chunk Steps and Parallel Flows Benchmark Differently from Local Partitioning

For multi-threaded steps, adding a `TaskExecutor` changes concurrency behavior depending on Spring Batch version; check exact 5.x semantics, `ItemReader/ItemProcessor/ItemWriter` thread safety, and how repeat/chunk tasks are scheduled. **Never assume every item enqueues a separate task.**

For parallel steps, the executor may queue **flow/step tasks** that run far longer than individual chunks; a queue capacity of 16 is not equivalent to 16 queued chunks. If flow A occupies all worker threads, flow B waits even if its business SLA is higher.

For local partitioning, the executor queue typically holds **partition step** tasks, each potentially running for minutes. Hence P99 queue wait can be measured in minutes and directly impacts the critical path.

| Model | Queued Unit to Label | Latency to Check |
| --- | --- | --- |
| Multi-threaded step | Chunk/repeat tasks per implementation | Chunk scheduling wait and commit latency |
| Parallel steps | Flow/step executions | Flow-start delay, join wait |
| Local partitioning | Partition `StepExecution` task | Dispatch-to-start, partition duration, manager elapsed |
| Custom async processor/writer | Item/callable/writer batch per config | Future wait, ordered writer behavior |

**Never mix per-item latency and per-partition latency** in one histogram; comparisons must preserve units and boundaries.

## 16. Two-Tier Benchmarking: Microtest and End-to-End Job

**Tier A: Isolated executor microbenchmark**

- Uses synthetic tasks with fixed or controlled service-time distributions.
- Measures task rejections, queue wait, active threads, and core/queue/max behavior.
- Varies queue capacity independently of database/API behavior.
- Validates semantics, memory overhead, and timer instrumentation.
- **Never conclude from Tier A alone that the Spring Batch job will scale proportionally.**

**Tier B: Integrated Spring Batch workload**

- Runs real Jobs/Steps against a JDBC `JobRepository` and `DataSource`.
- Uses datasets matching production size, skew, retries, and update patterns.
- Matches source/target databases, pool sizes, and API/broker profiles.
- Measures committed business outcomes and `JobExecution/StepExecution` statuses.
- Tests failure/restart to prove zero lost or duplicated items.
- Evaluates all candidates on identical data/versions, hardware, and sufficient duration.

**Tier C (if remote): End-to-end topology**

- Manager → broker → workers → business target → reply/metadata.
- Measures queues at **both broker and local executors**, prefetch, consumer concurrency, and unacked counts.
- Tests worker pod crashes, broker outages, redeliveries, and HPA/rolling deployments.
- Evaluates durable backlog/disk growth, retention, and cluster-wide quotas.

An optimal number from Tier A is only a **candidate** to test in Tiers B/C—never production-ready proof on its own.

## 17. Recording Baselines and Normalizing Measurement Conditions

Every benchmark run should record:

```yaml
# Illustrative experiment manifest managed by the benchmark harness.
experimentId: queue-bench-2026-11-26-a
application: spring-batch-scaling
batchVersion: "5.2.x"
jdkVersion: "17"
topology: local-partitioning
datasetVersion: ledger-snapshot-17
expectedItems: 2400000
chunkSize: 200
partitions: 32
executor:
  corePoolSize: 8
  maxPoolSize: 16
  queueCapacity: 32
databasePool:
  maxConnections: 24
loadProfile: burst-plus-steady
retryLimit: 3
durationMinutes: 15
metrics:
  histogram: true
  warmupMinutes: 3
```

This is an illustrative descriptive file for the lesson, **not a configuration automatically loaded by Spring Batch**. Always record code/image versions, JVM flags, CPU limits, data distributions, database indexes, network latency, retry policies, random seeds, and run order.

**Never run all candidates simultaneously against the same database** to compare throughput: they compete for pools and locks and invalidate the test. If sharing an environment across sequential tests, verify equivalent capacity and baseline state.

**Warmup and caches:** Initial runs may be slower due to JIT, connection setup, and DB buffer caches; warm up adequately, repeat experiments, and randomize candidate order to reduce bias.

## 18. Java: Creating a Controlled Burst and Tracking Rejections

This is an **executor-only microbenchmark**; it does not run a Spring Batch job. It fixes `core=max=8` to compare queue capacities **without confounding worker count changes**, submits 200 tasks simulating 200 ms I/O, and ensures no task vanishes uncounted.

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

import org.springframework.core.task.TaskRejectedException;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

public final class ExecutorBurstExperiment {

    public static void runOnce(int queueCapacity) throws Exception {
        ThreadPoolTaskExecutor executor =
                new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(8);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(queueCapacity);
        executor.initialize();

        int requests = 200;
        CountDownLatch accounted = new CountDownLatch(requests);
        AtomicInteger accepted = new AtomicInteger();
        AtomicInteger rejected = new AtomicInteger();
        AtomicInteger completed = new AtomicInteger();
        AtomicInteger peakQueue = new AtomicInteger();

        try {
            for (int i = 0; i < requests; i++) {
                try {
                    executor.execute(() -> {
                        try {
                            Thread.sleep(200); // Simulated I/O, NOT real DB.
                            completed.incrementAndGet();
                        } catch (InterruptedException ex) {
                            Thread.currentThread().interrupt();
                        } finally {
                            accounted.countDown();
                        }
                    });
                    accepted.incrementAndGet();
                    peakQueue.accumulateAndGet(
                            executor.getQueueSize(), Math::max);
                } catch (TaskRejectedException ex) {
                    rejected.incrementAndGet();
                    accounted.countDown();
                }
            }

            if (!accounted.await(30, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                        "Benchmark tasks did not settle");
            }
            System.out.printf(
                    "queue=%d accepted=%d rejected=%d completed=%d peakObserved=%d%n",
                    queueCapacity, accepted.get(), rejected.get(),
                    completed.get(), peakQueue.get());
        } finally {
            executor.shutdown();
        }
    }

    public static void main(String[] args) throws Exception {
        for (int capacity : new int[]{0, 8, 32, 64, 256}) {
            runOnce(capacity);
        }
    }
}
```

**Do not misinterpret the output:**

- `peakObserved` is sampled only right after submit and can miss peaks between samples; serious tests sample periodically or instrument queue depth.
- `Thread.sleep(200)` only simulates worker hold time, not DB locks, network jitter, GC, or commits.
- `accepted + rejected = requests` must hold; `completed` should also reconcile, noting interrupted tasks here may skip incrementing `completed`, and shutdown tests should separate aborted counts.
- Small queues see more rejections; this example **counts** rejections instead of dropping them. In real Spring Batch, **never catch `TaskRejectedException` and silently mark a partition done**.
- A loop burst does not measure steady arrival rates; never extrapolate microtest outputs straight to production throughput.

To simulate steady rates, use a load driver with an **open-loop arrival schedule** and a monotonic clock, also logging submission stalls if the producer blocks. Use a closed-loop driver only when production truly waits for each task to finish before sending the next.

## 19. Open-Loop vs. Closed-Loop Load Drivers Yield Different Conclusions

| Load Driver | How Tasks Are Emitted | Suitable For | Measurement Risk |
| --- | --- | --- | --- |
| **Open-loop** | Emits on a schedule/rate independent of completion | Testing overload, backlog, bursts, rate limiters | Must handle and count rejections explicitly |
| **Closed-loop** | Emits next task only after previous completes | Simulating finite users/producers with natural backpressure | Masks overload because arrival rate slows down |
| **Bulk dispatch** | Manager submits hundreds of partitions rapidly | Local partition manager, startup spikes | Peak queue depends on partition count and submission order |
| **Event-driven** | Upstream/broker emits messages as data arrives | Remote chunking, messaging integration | Must measure broker queue and sender backpressure |

**Coordinated omission:** A closed-loop benchmark slows task emission whenever the service slows down, understating latency experienced by scheduled real-world arrivals. For open-loop tests, record **scheduled arrival** timestamps, measure latency from scheduled/accepted to completion per SLA, and count dropped/rejected tasks.

Never spawn unbounded futures in the load driver to chase "100,000 tasks/s": **the driver itself can become the bottleneck**. Monitor driver CPU/GC/memory and verify the source matches the intended profile.

## 20. Measuring Queues Properly: Queue Size Alone Is Not Enough

Minimum metric table when benchmarking a local executor:

| Metric | Source | Why It Is Needed |
| --- | --- | --- |
| `queue.size/current/peak` | Executor queue | Detect queue occupancy |
| `queue.wait P50/P95/P99` | TaskDecorator/histogram | Measure tail latency before execution starts |
| `active threads / pool size` | Executor | Observe real effective concurrency |
| `submitted/accepted/rejected/completed` | Dispatcher + executor | Account for every submitted task |
| `task service duration` | Runnable/partition listener | Separate queue wait from processing |
| `queue drain time` | After stopping producer | Recovery and shutdown cost |
| `heap used/GC pauses/allocations` | JVM metrics/JFR | Queue memory/retention |
| `Hikari active/pending/acquire/usage` | Connection pool | Identify workers waiting on the DB |
| `HTTP 429/503/in-flight/P99` | Client/upstream | Real rate/concurrency caps |
| `JobRepository metadata latency` | DB/traces/metrics | Contention from many StepExecutions/chunks |
| `committed items/s` | Business output/operation ledger | Useful throughput after rollbacks/retries |
| `duplicates/missing keys` | Reconciliation | Never trade correctness for speed |

**Accounting must balance** at the observation boundary:

\[
N_{\mathrm{submitted}}
=N_{\mathrm{accepted}}+N_{\mathrm{rejected}}
\]

Once all tasks settle (or hold terminal states):

\[
N_{\mathrm{accepted}}
=N_{\mathrm{success}}+N_{\mathrm{failed}}+N_{\mathrm{cancelled}}
\]

Never invent numbers for `cancelled/unknown` just to make the equation balance. In Spring Batch, a partition task can fail and later restart; attempt counts do not equal unique partitions or unique business records.

## 21. Prometheus: Queue Wait Histograms, Depth, and Rejections

Suppose custom Micrometer Timer `batch.executor.queue.wait` exports as `batch_executor_queue_wait_seconds` with histogram buckets enabled. Example Prometheus query:

```promql
# P99 queue wait on the partition pool over 5 minutes:
histogram_quantile(
  0.99,
  sum by (le, pool) (
    rate(batch_executor_queue_wait_seconds_bucket{
      pool="partition"}[5m])
  )
)
```

Actual metric names vary by registry, naming convention, and exporter. Always **check the real exported metric name** before copying queries. A P99 over just three tasks in 5 minutes is meaningless; check count/volume alongside max/oldest age.

Example rejection rate using a custom counter `batch_executor_task_rejected_total`:

```promql
sum by (pool) (
  rate(batch_executor_task_rejected_total{
    pool="partition"}[5m])
)
```

**Never conclude the queue has zero wait just because the histogram has no samples:** if tasks are rejected before running, `TaskDecorator` records no wait observations. Monitor rejections and queue depth together.

A good dashboard pairs two views: **queue occupancy + queue wait** alongside **committed throughput + resource saturation**. If queue wait rises while throughput stays flat, the queue is merely buffering backlog; if throughput drops, look for a downstream bottleneck.

## 22. Memory Benchmarking: What Objects Does the Queue Retain?

Not every queued task costs 100 bytes. A `Runnable` can capture a `List<Item>`, DTOs, partition contexts, futures, logging contexts, or references to large responses.

Rough estimate:

\[
M_{\mathrm{queue}}\approx
Q_{\mathrm{occupied}}\times M_{\mathrm{retainedPerTask}}
\]

For example, if an average pending task retains **16 KiB** across its object graph and the queue holds 4,000 tasks:

\[
M_{\mathrm{queue}}\approx4000\times16\text{ KiB}
\approx62.5\text{ MiB}
\]

This illustrates *retained bytes*, not simply reference slots in `LinkedBlockingQueue`. Queues also hold node objects, futures, headers, and wrapper overhead; measure with **JFR allocations and heap histograms/retained size** under real load.

If a `Runnable` accidentally captures a `Chunk` of 10,000 DTOs, memory footprint balloons far higher. Never equate serialized broker message size with in-heap Java object footprint.

**Memory benchmarks must record:** JVM heap/GC, peak old-gen occupancy, full GC pauses, OOM events, executor queue occupancy, and retained-size samples. Setting `capacity=10000` does not allocate 10,000 payloads upfront; the danger is how many tasks are **allowed to stay retained** during overload.

## 23. Local Partitioning: gridSize, Queued Partitions, and Stragglers

In local partitioning, the manager creates `StepExecution` instances via `Partitioner`; `gridSize` is an input to the partitioner/handler, **not worker thread count or queue slots**.

A test with `gridSize=128`, executor max=8, and queue=32 can experience:

- Long partition queue waits even when each partition runs fast.
- Manager submitting more tasks than the executor accepts, triggering rejections.
- 128 `StepExecutions` creating `JobRepository` metadata overhead.
- The final partition holding 10× median data, dictating when the manager finishes its join.
- Dropped partitions if custom handlers swallow rejections improperly.

Therefore measure concurrently:

```text
manager dispatch time
  + executor queue wait per partition
  + partition processing/commit time
  + manager aggregation/metadata update time
  = critical-path stage elapsed (simplified model)
```

Never sum queue wait across all 128 partitions into wall-clock duration; queued and running work overlap, and critical path follows the real dependency chain. Inspect per-partition start/finish timelines and max/median skew.

**Testing strategy:** Hold generated partition count fixed (e.g., 32) and vary Q=0/8/32/128. Then hold Q fixed and vary partition count 16/32/64. This isolates queue capacity effects from task granularity and metadata overhead.

## 24. Multi-Threaded Step: Verify Thread Safety Before Tuning Queues

With a multi-threaded step, attaching a `TaskExecutor` requires checking your Spring Batch version/configuration to verify **what unit of work runs in the executor** and where transaction boundaries lie. Non-thread-safe readers or writers corrupt data even when queue P99 looks great.

Verify:

- Does a stateful reader read every source key once and only once under concurrency?
- Does the processor contain shared mutable caches, counters, or state races?
- Does the writer use thread-confined transactions/buffers properly?
- Can `ExecutionContext` checkpoints restart cleanly after mid-chunk crashes?
- Are remote side effects protected against duplicates on chunk rollback?
- Does the queue-wait timer measure actual chunk work or only a framework wrapper?

In Spring Batch 5.x, legacy `throttleLimit` is deprecated for multi-threaded steps; do not tweak it while ignoring executor/`RepeatOperations` contracts and thread safety. **Performance benchmarks must never skip output reconciliation.**

## 25. Parallel Steps: Queue Fairness and Shared Executors

Two parallel flows may share an executor or contend on the same API/DB. If Flow A submits 100 long tasks while Flow B has 2 short tasks, Flow B can wait behind Flow A even if Flow B has a tighter business SLA.

Benchmark questions:

1. Is the executor dedicated to the partition manager or shared with split flows/schedulers?
2. Does a FIFO queue cause **head-of-line blocking** for short tasks behind long ones?
3. Is there job-level admission control so Job A cannot monopolize all slots?
4. Do flows with different SLAs need separate resource budgets?
5. Does shrinking the queue improve scheduling fairness or merely raise rejections?
6. Should executors, priority queues, or rate budgets be separated by work class?

**Never assume a priority queue is safe for Spring Batch**: reordering dispatch can break business assumptions if steps/partitions rely on data ordering. Prioritize only independent tasks with clear ownership and restart semantics.

## 26. Remote Partitioning: Broker Queues Are Not Executor Queues

In remote partitioning, the manager dispatches requests for workers to execute **partition `StepExecutions`**. One JVM's local queue metric does not show how many requests sit queued across the cluster's broker.

Measure across layers:

| Layer | Queue / Capacity | Metrics |
| --- | --- | --- |
| Manager | Request dispatch window, pending partition futures | Active partitions, dispatch-to-ack |
| Broker | Topic/queue depth, bytes, retention, partitions | Oldest age, lag, unacked |
| Worker consumer | Prefetch, consumer concurrency, executor queue | Delivered-but-not-running wait |
| Business DB/API | Connections, in-flight calls, rate budget | Checkout wait, 429/503, transaction P99 |
| Metadata DB | Shared `JobRepository` updates | `StepExecution` create/update latency |

Broker queues can be **durable** and consume disk/storage; local executor queues are typically **volatile in-JVM**. When a worker JVM crashes, pending local tasks are not magically re-executed accurately just because the broker survived. Recovery relies on metadata, broker delivery/ACK semantics, and idempotent writers.

**Crucial experiment:** Manager dispatches 200 partitions to 8 worker slots. Measure dispatch duration, broker oldest age, worker receive-to-start, partition execution P99, and manager completion. Then change **broker prefetch** without changing worker count to see backlog shift between the broker and worker-side queues/unacked slots.

## 27. Remote Chunking: In-Flight Caps and Prefetch Matter More Than Single Queue Depth

In remote chunking, **the manager reads items**, packages `ChunkRequests`, and sends them over a broker to workers that process/write and return `ChunkResponses`. The manager can easily produce faster than workers consume.

If broker prefetch=100 while the worker executor has only 8 threads, most prefetched messages wait **after broker delivery**, shrinking visible broker queue depth while increasing end-to-end latency. If the reply path stalls, the manager holds many outstanding requests even after writers commit.

Measure every boundary when benchmarking:

```mermaid
sequenceDiagram
    autonumber
    participant M as Manager / Reader
    participant Q as Broker
    participant W as Worker
    participant D as Business DB / API
    M->>Q: Publish ChunkRequest
    Note over Q: Broker queue wait
    Q-->>W: Deliver (possibly prefetched)
    Note over W: Consumer queue / executor wait
    W->>D: Process + write
    D-->>W: Commit / outcome
    W->>Q: Publish ChunkResponse
    Q-->>M: Reply
    Note over M,D: Correlate reply, update checkpoint
```

Distinct variables to track:

- Manager `maxInFlightChunks` if your implementation supports windowing/credits.
- Broker queue capacity **in both messages and bytes**, retention, TTL/DLQ.
- Consumer concurrency/prefetch and local executor queue.
- Reply queue age, correlation timeouts, and redeliveries.
- Writer throughput, business transaction commit duration, and API quotas.

**There is no single `queueCapacity` property governing an entire remote chunking pipeline.** Tests must specify which middleware holds each queue, where caps sit, and how backpressure propagates back to the manager.

If a worker commits and the reply is lost, replay may process the chunk again. Every candidate queue capacity must pass **idempotency + checkpoint/restart** tests, not just "messages processed/s."

## 28. Preliminary Formulas for Sizing Capacity by Burst, Latency, and Memory

Evaluate three constraints together:

**(A) Burst absorption:** Given peak arrival `λ_peak`, sustainable service rate `μ_safe`, and burst duration `T_burst`, extra backlog is roughly:

\[
Q_{\mathrm{burst}}\approx
\max(0,\lambda_{\mathrm{peak}}-\mu_{\mathrm{safe}})
\times T_{\mathrm{burst}}
\]

**(B) Queue wait budget:** Under FIFO with steady service rate `μ_safe` and allowed queue wait `Wq_budget`:

\[
Q_{\mathrm{latency}}\lesssim
\mu_{\mathrm{safe}}\times W_{q,\mathrm{budget}}
\]

**(C) Memory budget:** With retained bytes per pending task `M_task` and memory budgeted for the queue `B_queue`:

\[
Q_{\mathrm{memory}}\lesssim
\frac{B_{\mathrm{queue}}}{M_{\mathrm{task}}}
\]

Example:

- Peak arrival 90 tasks/s, safe completion 60 tasks/s over a 2-second burst.
- Burst backlog needs roughly `(90 - 60) × 2 = 60 tasks`.
- Queue wait budget of 2 seconds ⇒ `Q_latency ≲ 120` in this simple model.
- Memory budget 80 MiB at 1 MiB/task ⇒ `Q_memory ≲ 80`.
- Candidate `Q=64` absorbs roughly the 60-task burst while staying under both remaining bounds.

This is **not a formula proving P99**: real queues have stochastic arrivals/service times, varying task sizes, and retries—always test under real load. If `Q_burst` exceeds `min(Q_latency, Q_memory)`, **no queue size can satisfy all bounds simultaneously**—lower admission rate, raise safe capacity, relax deadlines, or change protocols.

## 29. Picking the Winner from a Benchmark Table

Example with **hypothetical data**, using `core=max=16`, identical workload, I/O latency, and burst profile. Rejections are **explicitly accounted for** and rejected tasks are never counted as completed:

| Queue Cap | Burst Rejections | Queue Wait P99 | Peak Queue | Committed Throughput | Notes |
| ---: | ---: | ---: | ---: | ---: | --- |
| 0 | 44 tasks | 0.01 s | 0 | 72 items/s | No buffer; high rejections |
| 16 | 28 tasks | 0.22 s | 16 | 72 items/s | Better, still drops during burst |
| 64 | 0 | 0.76 s | 60 | 72 items/s | Absorbs valid burst cleanly |
| 256 | 0 | 0.76 s | 60 | 72 items/s | No improvement over 64 |

This table **illustrates candidate selection logic**, not real Spring Batch or hardware measurements. When producers retry/requeue rejected tasks, final business throughput may require a longer window; never compare tables lacking consistent recovery semantics.

**Interpretation:** `Q=256` adds nothing over `Q=64` for a burst accumulating 60 tasks, while allowing 4× larger backlog during a **prolonged outage**. `Q=64` should advance to near-saturation and failure tests before finalizing. If the pool scales concurrency differently as queue changes (`core < max`), run a separate test to remove that confounder.

**Never pick a winner solely because `rejected=0`.** If P99 queue wait hits 90 seconds under a 10-second SLA, an oversized queue performs worse than controlled fail-fast behavior.

## 30. Fault Injection: When the Queue Fills Right as a Dependency Breaks

A production-ready benchmark must verify failure windows:

| Scenario | Test Injection | Required Assertions |
| --- | --- | --- |
| 2-minute overload | Producer runs at 2× worker speed | Queue stays bounded, overload visible, no OOM |
| Executor rejection | All worker slots and queue full | Job/Step records failure or reschedules safely; zero silent drops |
| Worker crash with non-empty queue | Kill JVM with 100 pending tasks | Work tracked via durable state; recovery drops nothing |
| DB pool exhaustion | Hold connections open in test DB | Queue wait and Hikari pending clearly distinguishable |
| API 429 + backoff | Stub rate-limit 30% of calls | No retry storm; total attempts bounded |
| Partition skew | One partition 10× larger | Queue P99 and critical path analyzed |
| Manager crash post-dispatch | Kill manager while partitions run | No reassignment while old owner still has side effects |
| Broker redelivery | Same `ChunkRequest` delivered twice | Writer idempotent by operation key |
| Reply loss after commit | Worker commits then drops reply | Reconciliation prevents duplicates |
| Metadata DB outage | Checkpoint slow or failing | Never reports false `COMPLETED`; controlled restart |
| HPA scale-out | Scale 4→12 replicas under load | Cluster stays within DB/API quotas |
| Shutdown/drain | Stop producer, graceful shutdown | Queue drains before deadline, zero lost work |
| Long GC pause | Pause worker for several seconds | Timeouts/alerts avoid false dead-worker failover |
| Poison item | One permanently failing input | Routed to DLQ/quarantine per rule, no infinite retries |

**Never induce deadlocks, kill shared databases, or exceed partner production quotas.** Use isolated DBs/brokers, stubbed external APIs, fault-injection hooks/latches, and representative snapshots.

## 31. Rejection and Backpressure Must Have Explicit Business Semantics

In Spring Batch, a rejected task **must never be treated as processed**. Common policies:

| Policy | Behavior When Queue Is Full | Watch Out For |
| --- | --- | --- |
| `AbortPolicy` / `TaskRejectedException` | Signals error explicitly to caller | Propagate so manager/`StepExecution` fails and recovers properly |
| `CallerRunsPolicy` | Caller executes the task directly | Can stall manager and alter transaction/thread affinity; test thoroughly |
| Bounded blocking submit with timeout | Waits for a slot instead of immediate reject | Avoid deadlocks if caller holds locks/DB connections |
| `DiscardPolicy` / `DiscardOldestPolicy` | Risks silently dropping tasks | **Unsuitable** for batches requiring complete processing |
| Durable broker + bounded dispatch | Persists work and throttles consumer dispatch | At-least-once semantics; ACK/retry/replay/idempotency still required |

If Java code catches `TaskRejectedException` and merely logs a warning, the manager may mark a partition successful even though it never ran—that is **data loss**, not backpressure. Every rejection must end in **durable rescheduling, restartable failure, or approved quarantine**.

If using `CallerRunsPolicy` for backpressure, a partition step may execute on the manager/dispatch thread, affecting critical path, locks, and transaction semantics. Never assume it is universally safe across handlers.

## 32. Case Study: A Huge Queue Cannot Rescue Sustained Overload

Suppose a job processes **3,600,000 records** at chunk size 200:

\[
N_{\mathrm{chunks}}=\frac{3,600,000}{200}=18,000
\]

A manager can emit `60 ChunkRequests/s`. There are 12 worker slots, averaging `0.25 s` per chunk when downstream is healthy:

\[
\mu_{\mathrm{safe}}\approx
\frac{12}{0.25}=48\text{ chunks/s}
\]

Ideal backlog growth:

\[
\Delta B/\Delta t\approx60-48=12\text{ chunks/s}
\]

**Assuming an initially empty broker/local buffer:**

| Queue Capacity | Estimated Time to Fill | Approximate Queue Wait When Full |
| ---: | ---: | ---: |
| 12 | 1 second | 12/48 = 0.25 s |
| 48 | 4 seconds | 48/48 = 1.0 s |
| 240 | 20 seconds | 240/48 = 5.0 s |
| 1,200 | 100 seconds | 1,200/48 = 25.0 s |

Numbers follow a **constant-rate FIFO model**, excluding network, replies, retries, and HTTP/DB degradation. If the manager stops emitting once the buffer fills, backlog simply builds upstream. Without backpressure and bounded broker quotas, the problem just relocates.

### Should Workers Scale from 12 to 24?

If chunk latency stays 0.25 s and downstream has headroom, ideal capacity reaches 96 chunks/s—above the 60/s arrival rate ⇒ the queue drains.

But if raising concurrency slows API/DB responses to 0.60 s per chunk:

\[
\mu_{\mathrm{actual}}\approx
\frac{24}{0.60}=40\text{ chunks/s}
\]

**Even lower than the original 48 chunks/s**, causing backlog to grow faster. Measuring downstream P95, pool pending, 429s, and lock waits distinguishes these two outcomes.

### Decision

- Pick a bounded queue sufficient for valid bursts—such as 48 or 64—**if queue wait and memory budgets allow**.
- Add admission/rate limiting at the manager so steady dispatch stays within safe completion rate.
- If >48 chunks/s throughput is required, optimize downstream or add **benchmarked** capacity rather than enlarging the queue.
- Test rollbacks and lost replies after business commits; never blindly re-run all 18,000 chunks on a manager timeout.
- Keep the final goal as **3.6 million unique business records committed** within the batch window, not merely "manager published 18,000 messages."

## 33. Runbook When a Queue Capacity Benchmark Shows Unexpected Results

1. **Identify the queue:** Local executor, broker, reply queue, connection wait, or manager in-flight? Record exact units (task/chunk/partition).
2. **Inspect the source:** Arrival profile, open/closed loop, submit latency, and test driver CPU/GC.
3. **Snapshot configuration:** Core/max threads, queue capacity, rejection policy, `gridSize`, chunk size, and worker replicas.
4. **Measure execution:** Active threads, peak queue depth, queue wait histogram, task processing P95/P99, and rejections.
5. **Check pool expansion:** With `core < max`, a large queue can prevent the pool from reaching `maxPoolSize`.
6. **Inspect downstream:** Hikari acquire/usage, SQL locks, HTTP 429/503, API P99, and `JobRepository` contention.
7. **Confirm durability:** Local queues vanish on JVM death; how does the broker queue handle retention and ACKs?
8. **Check retries:** Are client retries, Spring Batch retries, and broker redeliveries amplifying request counts?
9. **Reconcile outputs:** Accepted, rejected, failed, completed; unique business keys with zero omissions or duplicates.
10. **Check tail latency:** Do P99 queue wait/oldest age or time-to-drain breach SLA/RTO?
11. **Change exactly one variable:** Queue capacity, core/max threads, or prefetch/consumer concurrency—never all at once.
12. **Repeat benchmarks:** Warmup, multiple runs, identical dataset/seed, randomized order, logging variance/confidence.
13. **Select candidate:** Favor sustainable committed throughput, bounded wait/memory, and recoverability—not the biggest queue.
14. **Close the loop:** Record config, thresholds, alerts, rollback plan, and fault-regression tests.

If the queue stays huge while utilization is low, inspect **core threads, producer blocking, executor sharing, and dependency waits** before enlarging capacity. If queue depth is zero while CPU/DB hits 100%, **processing capacity** is the likely bottleneck.

## 34. Common Pitfalls When Benchmarking Queue Capacity

1. **Comparing queue 16 vs. 1024 when `core < max`**, changing active thread counts unintentionally.
2. **Equating queue capacity with worker count**, confusing buffering with concurrency.
3. **Assuming bigger queues boost throughput** when service rate hasn't changed.
4. **Checking average queue size only**, ignoring P99 wait and oldest age.
5. **Ignoring rejected tasks**, measuring only completed tasks and claiming 100% success.
6. **Catching and swallowing `TaskRejectedException`**, silently dropping partitions/items.
7. **Using unbounded queues** out of fear of rejections, causing high memory/GC and tail latency.
8. **Comparing `Thread.sleep` microbenchmarks to production DB workloads** lacking locks, commits, and checkpoints.
9. **Running multiple candidates against one DB concurrently**, skewing results via contention.
10. **Skipping warmup** or running once, drawing conclusions from JIT/cache transients.
11. **Using closed-loop drivers for open-loop peak traffic**, masking overload.
12. **Not logging source rate during rejections**, making throughput look artificially clean as the driver backs off.
13. **Summing latencies of parallel partitions** into wall-clock job duration.
14. **Ignoring `JobRepository` overhead**, missing contention from many `StepExecutions`.
15. **Computing per-item writer latency from per-chunk writer calls**, mixing units.
16. **Raising broker prefetch and claiming queue depth shrank**, while backlog simply moved to unacked messages.
17. **Omitting reply queues and in-flight caps in remote chunking**.
18. **Varying queue size without fixing chunk size and partition ranges**, obscuring causality.
19. **Raising `gridSize` and queue size simultaneously**, confounding metadata, skew, and worker count.
20. **Watching CPU alone**, missing Hikari pending, HTTP 429s, and DB waits.
21. **Ignoring retained objects**, letting pending tasks capture huge payloads and cause OOM.
22. **Skipping shutdown/crash tests with non-empty queues**, leaving replay behavior unknown.
23. **Letting `CallerRunsPolicy` run partition manager tasks untested**, altering thread and transaction behavior.
24. **Trusting `StepExecution COMPLETED` as exactly-once business output**, skipping unique-key reconciliation.
25. **Ignoring throughput after retry/restart**, optimizing happy-path speed while duplicating writes.
26. **Failing to measure queue age when idle**, triggering false stuck alerts or missing data lag.
27. **Acting on a P99 from a handful of samples** to alter production configs.
28. **Ignoring cluster-wide pool limits when scaling workers**, breaching upstream quotas.
29. **Lacking SLA bounds**, calling `rejections=0` a win despite multi-minute waits.
30. **Lacking producer backpressure**, merely shifting backlog onto the broker or database.

## 35. Pre-Production Queue Capacity Benchmark Checklist

- [ ] Exact queue under test identified: executor, broker, reply queue, connection wait, or scheduler.
- [ ] Units (task/chunk/partition/message) and submit/receive/commit boundaries clearly defined.
- [ ] Sequential baseline and current production baseline captured.
- [ ] Core/max threads, queue capacity, rejection policy, and `gridSize`/partition count recorded.
- [ ] When isolating queue size, effective concurrency held fixed or core/queue/max interaction measured explicitly.
- [ ] Dataset, partition distribution, chunk size, and source snapshot held consistent.
- [ ] Open-loop burst, steady, near-saturation, overload, and appropriate closed-loop profiles covered.
- [ ] Warmup, repeated runs, non-fixed run order, and variance/confidence documented.
- [ ] Submitted, accepted, rejected, completed, failed, and cancelled/unknown tasks accounted for.
- [ ] Queue occupancy, peak depth, P50/P95/P99 wait, and oldest age measured.
- [ ] Worker active/pool size and processing/commit/rollback latencies measured.
- [ ] Heap/GC/allocations/JFR captured to evaluate queue retained memory.
- [ ] Hikari active/pending/acquire/usage, SQL locks, and upstream HTTP 429/503/P99 collected.
- [ ] `JobRepository` metadata updates and `StepExecution` overhead measured.
- [ ] Committed business records/s and missing/duplicate key reconciliation verified.
- [ ] Rejection policy never silently drops items or partitions.
- [ ] For local partitioning, executor saturation and manager `StepExecution FAILED`/restart tested.
- [ ] For multi-threaded steps, reader/processor/writer proven thread-safe and restartable.
- [ ] For parallel flows, fairness, head-of-line blocking, and shared resources checked.
- [ ] For remote partitioning, broker lag/unacked/prefetch and partition checkpoints measured.
- [ ] For remote chunking, manager in-flight caps, `ChunkRequest/Reply`, and lost responses measured.
- [ ] Retry/rollback/redelivery, failure windows, and idempotency verified.
- [ ] Worker crashes with non-empty queues, `JobRepository` outages, and shutdown/drain tested.
- [ ] Queue wait/memory budgets, burst backlogs, and SLA windows calculated.
- [ ] Alerts configured for queue age, rejections, and deadline risk—not queue depth alone.
- [ ] Benchmark results archived alongside configuration, version, and seed.
- [ ] Rollback plan ready if the new config degrades throughput or correctness.

## 36. References

- [Spring Framework — Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html): `TaskExecutor`, `ThreadPoolTaskExecutor`, `TaskDecorator`, and rejection semantics.
- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): multi-threaded steps, parallel flows, and partitioning/`TaskExecutorPartitionHandler`.
- [Spring Batch — Chunk-Oriented Processing](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing.html): chunk transactions and item read/process/write.
- [Spring Batch — Monitoring and Metrics](https://docs.spring.io/spring-batch/reference/monitoring-and-metrics.html): job/step/chunk metric boundaries.
- [Spring Batch — Configuring a JobRepository](https://docs.spring.io/spring-batch/reference/job/configuring-repository.html): metadata checkpointing and transactions.
- [Spring Batch — Domain Language](https://docs.spring.io/spring-batch/reference/domain.html): `JobExecution`, `StepExecution`, `ExecutionContext`.
- [Spring Batch — Transactions and Retry](https://docs.spring.io/spring-batch/reference/transaction-appendix.html): retry/rollback and transaction boundaries.
- [Java SE — ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html): core threads, queueing, `maximumPoolSize`, and rejection policies.
- [Java SE — BlockingQueue](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/BlockingQueue.html): queue capacity and producer/consumer contracts.
- [Java SE — CountDownLatch](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/CountDownLatch.html): controlled concurrency testing/benchmarking.
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): histograms and percentile timing.
- [Micrometer — Gauges](https://docs.micrometer.io/micrometer/reference/concepts/gauges.html): observing queue depth and active workers.
- [Prometheus — Histogram Quantiles](https://prometheus.io/docs/practices/histograms/): aggregating P95/P99 across instances.
- [PostgreSQL — Monitoring Database Activity](https://www.postgresql.org/docs/current/monitoring-stats.html): lock waits and database resource pressure.
- [HikariCP — About Pool Sizing](https://github.com/brettwooldridge/HikariCP/wiki/About-Pool-Sizing): connection limits, contention, and throughput.
- [Spring Kafka Reference](https://docs.spring.io/spring-kafka/reference/): consumer lag, concurrency, and redelivery.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/): consumer prefetch, ACKs, and RabbitMQ resource controls.
- [OpenTelemetry — Traces](https://opentelemetry.io/docs/concepts/signals/traces/): end-to-end manager/broker/worker latency.

> **Key takeaway:** Benchmarking queue capacity is not about finding the largest possible queue. Measure **queue wait, rejections, real concurrency, committed throughput, memory, and retry/restart behavior** under the same workload. With `ThreadPoolTaskExecutor`, an oversized queue can **prevent the pool from scaling from core to max**, while in remote chunking, backlog may simply shift from the broker to unacked messages or worker executors. Choose a **bounded queue sized to absorb bursts**, enforce backpressure whenever sustained arrival exceeds service rate, and sign off only once **SLAs, `JobRepository` lifecycles, and zero-loss/zero-duplicate business outputs** are all verified.
