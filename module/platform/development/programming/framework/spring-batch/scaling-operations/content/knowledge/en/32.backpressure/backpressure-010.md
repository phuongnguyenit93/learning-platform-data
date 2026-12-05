# Measuring Queue Waiting Time When Scaling Spring Batch

## 1. The Problem: Long Queue While the Job Still Reports Running

A Spring Batch job ingests 10 million rows using local partitioning to create 32 partitions. The manager submits worker steps to a `ThreadPoolTaskExecutor` configured with four core threads and a 100-task queue. The dashboard reports `queueSize=28` and `activeCount=4`. No errors appear, yet 95% of partitions miss the SLA.

Raising `queueCapacity` to 1,000 cuts rejections; however, the job **runs no faster**, and many partitions wait even longer before starting. The root cause may lie in the DB, worker service time, skewed partition sizes, or the executor preferring to enqueue before spawning more threads. Watching `queueSize` alone cannot answer:

- How long does a task wait from becoming runnable until a worker starts it?
- Is the task sitting in the **executor queue, JMS broker, client prefetch buffer**, or waiting to acquire a JDBC connection?
- Are p95/p99 wait times climbing even while average queue length stays small?
- Are rejected, timed-out, or canceled tasks **counted** in the charts?
- Should you throttle the producer, add workers, or fix a downstream bottleneck?

**Measuring queue waiting time** (*queue waiting time*, *queue delay*, *queue residence time*) is the first step toward **evidence-based backpressure**. It measures latency before a task/message begins processing, rather than measuring only execution time or pending counts.

This lesson belongs to the **Backpressure** chapter of the `SPRING_BATCH_SCALING_OPERATIONS` module. The module's goal is scaling Spring Batch for large data via **multi-threaded steps, parallel steps, partitioning, and distributed processing**, measuring bottlenecks, preserving thread safety and retry/restart semantics, and picking architectures suited to real resources. We must therefore measure queues at **exact boundaries** in the pipeline and interpret results alongside throughput, resources, and business correctness.

### Learning Objectives

After this lesson, you will be able to:

1. Define **enqueue/submit**, **dequeue/start**, **finish**, and **ACK** timestamps and their corresponding latencies.
2. Distinguish executor queue time, broker queue residence, listener/prefetch wait, JDBC connection-acquire wait, and end-to-end latency.
3. Use `TaskDecorator` and Micrometer to measure **start delay** for `ThreadPoolTaskExecutor` in Spring Framework 6.x.
4. Design cross-JVM measurement across JMS/Spring Integration when producers and workers live in separate JVMs, handling clock skew and redelivery.
5. Interpret queue size, queue wait p95/p99, rejections, and throughput using Little's Law without conflating metrics.
6. Test saturation, cancellation, failover, and automated throttling under downstream overload.
7. Build dashboards, SLOs, diagnostic runbooks, and pre-production checklists.

> **Scope:** Spring Batch **5.2.x**, Spring Framework 6.x, Spring Boot 3.x, Java 17+, Micrometer; JMS/Jakarta Messaging illustrates the transport layer. Executor config snippets can be reused for local partitioning or parallel flows. Accurate broker enqueue/dequeue measurement depends on the specific message broker; never assume a standard header alone measures broker queue residence.

## 2. Agree on "Where Is It Waiting?" Before Measuring

A unit of work passes through multiple queues and states. The label "queue time" only makes sense once **both start and end milestones** are defined.

```mermaid
flowchart LR
    P["Producer / Manager"] -->|"submit"| EQ["Executor task queue"]
    EQ -->|"worker pulls task"| T["Task starts running"]
    T -->|"acquire"| CP["JDBC pool: pending connection"]
    CP -->|"connection available"| DB[("DB transaction")]
    P -->|"publish"| MQ[("Broker request queue")]
    MQ -->|"delivery / prefetch"| PB["Consumer client buffer"]
    PB -->|"listener invoked"| L["Message listener"]
    L -->|"dispatch"| EQ2["Worker executor queue"]
    EQ2 --> T
    DB --> END["Business commit / reply / ACK"]
```

This is a **logical diagram of potential wait points**; it does not imply every job traverses both branches or every consumer has a secondary executor queue. A local partitioning job may traverse only the executor branch; remote chunking goes through a broker and possibly client prefetch, a listener, or another executor.

### 2.1. Dictionary of Intervals

| Metric Name | Start Milestone | End Milestone | What It Answers |
| --- | --- | --- | --- |
| **Executor submit-to-start delay** | Right before producer submits task | Right when worker begins `Runnable` | How long does a task wait for a pool thread/CPU? |
| **Executor queue residence** | Task is physically placed in executor queue | Task is removed from queue | How long did the task sit inside the queue structure? |
| **Broker queue residence** | Broker **receives/commits enqueue** of message | Broker **dequeues/dispatches** to consumer | How long did the message sit in the broker? |
| **Producer-to-listener latency** | Producer hands message for sending | Listener begins processing | Combined publish/network/broker/prefetch/listener delay, not pure broker wait |
| **Prefetch/client buffer wait** | Client receives/prefetches message | Listener begins processing | Message left broker queue yet still waited inside the consumer |
| **JDBC connection acquire wait** | Task requests connection from pool | Pool supplies a valid connection | Worker is waiting on DB connections even after executor task started |
| **Processing/service time** | Worker actively starts processing | Corresponding processing/transaction finishes | Consumer execution capacity |
| **End-to-end latency** | Business input is accepted | Side effects committed and/or outcome confirmed per contract | Full journey including multiple wait stages |

**Never label every interval in this table `queueWait`.** Name metrics with layer and boundary, such as `batch.executor.start.delay` or `batch.jms.producer_to_listener.age`, so dashboard readers know exactly what is measured.

### 2.2. Submit-to-Start Differs From Actual Queue Residence

With `ThreadPoolExecutor`, a task may be handed **directly to a newly created worker** without entering the queue. Submit-to-start time then includes scheduling/worker creation while **actual queue residence is 0**.

Likewise, `TaskDecorator` typically measures from when the task is wrapped until `Runnable.run()` begins. That number approximates submit-to-start delay—**not the exact enqueue timestamp** in `LinkedBlockingQueue`. Labeling it "exact internal queue residence" is inaccurate when tasks bypass the queue or submission overhead is significant.

At the broker layer, messages may be dequeued into a client prefetch buffer before a listener is ready. The broker reports queue depth 0 while end-to-end wait stays high. To separate them, capture timestamps from **both broker and consumer**, or at least define a clearly bounded end-to-end measurement.

### 2.3. ACK and DB Commit Differ From Processing Start

In remote chunking, a worker may:

```text
Broker receive → Listener invoked → ItemProcessor
→ ItemWriter → Business DB COMMIT → ChunkResponse publish
→ Request ACK → Manager receives reply → JobRepository progress
```

The relative ordering of some ACKs/replies depends on middleware and transaction configuration; this is merely an **illustrative timeline**. Queue wait stops at *processing start*, whereas manager wait for outcomes includes **DB write time and reply transit**. Never cite slow `ChunkResponse` arrivals as sole proof that the broker queue is congested.

## 3. Formulas, Time Units, and Measurement Pitfalls

For a task within the **same JVM/process**:

\[
W_{\mathrm{start}} = t_{\mathrm{runStart}}-t_{\mathrm{submit}}
\]

For messages and brokers observing enqueue/dequeue on the **same broker clock**:

\[
W_{\mathrm{broker}} =
t_{\mathrm{brokerDispatch}}-t_{\mathrm{brokerEnqueue}}
\]

When measuring in Java:

- Use `System.nanoTime()` for **intervals within one process**; it is monotonic for elapsed time, not an epoch timestamp.
- Use `Instant`/`Clock`/`System.currentTimeMillis()` when **timestamps must cross process boundaries**, accounting for **NTP/PTP synchronization, clock drift, skew, and serialization**.
- Never subtract `System.nanoTime()` values from **two different JVMs or machines**; they share no common epoch.
- Specify units clearly: `nanoseconds`, `milliseconds`, `seconds`; Micrometer `Timer` accepts durations while dashboards may render other units.

### 3.1. Never Silently Clamp Negative Values to Zero

If a consumer's clock lags the producer by 500 ms, `receiveEpochMs - sendEpochMs` can be negative. That **does not prove the message was processed before it was sent**; it signals clock skew, broken headers, or flawed measurement.

Emit a metric like `batch.message.timestamp.invalid` and keep traces for investigation. You may omit negative samples from latency histograms, yet **never clamp to 0 and hide bad data**. When true broker queue residence is needed, prefer metrics measured by the broker itself using one consistent clock.

### 3.2. Tail Latency Matters More Than a Standalone Mean

Suppose 99 tasks wait 10 ms and one task waits 10,000 ms. Mean:

\[
\overline{W}=\frac{99\times10+10\,000}{100}
=109{,}9\ \mathrm{ms}
\]

A mean around 110 ms conceals that **one task waited 10 seconds**. For batch SLAs, watch **p50, p95, p99, max, and threshold-breach ratios** alongside the mean.

Percentiles are computed over the **wait-time distribution of tasks**, not by taking `p99(queueSize)` and dividing naively into time. Queue length and queue wait are distinct quantities.

### 3.3. Watch Out for Survivor Bias and Censored Tasks

A `Timer` recorded **when a task starts** includes only tasks **that actually started**. Tasks stuck in the queue for minutes, timed out, canceled, rejected, or lost in a process crash **contribute zero duration samples to the Timer**.

An overloaded system can report `p95 queue wait=50 ms` for the lucky tasks that ran while 10,000 tasks sit waiting. Always combine:

1. **Start-delay histograms** for started tasks.
2. **Queue depth and oldest pending age** for unstarted tasks (with proper instrumentation).
3. **Accepted/rejected/canceled/expired counts** and queue timeout/backpressure events.
4. **Useful throughput, end-to-end delay**, and completed task counts.

Never conclude "the queue is uncongested" from a rosy timer while queue depth climbs and throughput stalls.

## 4. Queue Length, Queue Wait, and Little's Law

Let:

- `L_q`: **time-averaged** waiting tasks in the queue;
- `λ_completed`: steady-state throughput of tasks leaving the queue to start service;
- `W_q`: average wait time across that same population;
- `λ_in`: task arrival rate;
- `μ`: worker service capacity (tasks/s).

In a **steady-state** system satisfying Little's Law:

\[
L_q=\lambda_{\mathrm{throughput}}\times W_q
\]

For example, an executor serving **100 tasks/s** with an average queue depth of **80 tasks**:

\[
W_q\approx 80/100=0{,}8\ \mathrm{s}
\]

That 0.8 s is an **average**, not a guarantee that p95/p99 stays below 0.8 s. If task service times vary widely or multiple workloads share the pool, tail wait can be much higher.

### 4.1. When Producer Is Faster Than Consumer

Suppose the manager creates **150 tasks/s** while the executor can start and complete only **100 tasks/s** over 20 seconds; if capacity remains:

\[
\Delta Q\approx(150-100)\times20=1000\ \text{tasks}
\]

A queue capacity of 500 can fill in about 10 seconds starting from empty, assuming unchanged worker counts, arrival rate, and rejection policy. **Raising capacity to 5,000 only postpones filling up** without speeding up consumers.

When `λ_in > μ` persists, **steady-state Little's Law no longer applies** to a continuously bloating queue. Measuring **queue depth slope, rejection rate, oldest age, arrivals, and completions** then matters far more than an average `W`.

### 4.2. Distinguish Offered Load from Accepted Load

If a producer submits 1,000 tasks/s and the executor rejects 800 tasks/s, accepted tasks are only 200/s. A dashboard plotting only accepted tasks and queue wait looks calm while **80% of work is being turned away**.

Track at minimum:

```text
offered/submitted count
accepted count
rejected count
started count
completed count
canceled/expired count
queueSize gauge
queueWait histogram
```

Define these counters precisely to avoid double-counting retried attempts. `TaskExecutor` does not emit all of them out of the box; instrument at the admission boundary and handle races between submit, shutdown, and cancel.

### 4.3. Point-in-Time Queue Size Does Not Equal Wait Time

`queueSize=100` can mean a 10 ms wait at 10,000 tasks/s, or a 100-second wait at 1 task/s. Never naively convert a **standalone** queue-length snapshot into p99 wait.

Conversely, `queueSize=0` does not guarantee zero waiting: `SynchronousQueue` holds no tasks while producers may be **blocked on submit**, waiting on a semaphore, waiting on DB connections, or messages may sit in a client prefetch buffer.

## 5. Where Does Spring Batch Have Queues?

| Model | Potential Wait Points | Metrics to Measure |
| --- | --- | --- |
| **Multi-threaded step** | `TaskExecutor` receiving chunk iterations | Executor submit-to-start, active threads, queue depth, chunk processing/commit latency |
| **Parallel steps / split flows** | Executor queue holding flow/step tasks | Flow start delay, active flows, longest pending flow |
| **Local partitioning** | `TaskExecutorPartitionHandler` submitting worker `StepExecution` tasks | Partition dispatch→run start, executor queue delay, per-partition runtime |
| **Remote partitioning** | Manager dispatch, transport, worker listener, local executor | Request publish→delivery, listener wait, worker start, partition completion |
| **Remote chunking** | Broker request queue, consumer prefetch, worker executor, reply channel | Request age, broker queue residence, worker start, reply wait |
| **Job launch scheduler** | Scheduler/admission queue before `JobLauncher` | Requested launch→`JobExecution` actual start; never confuse with chunk queues |

Spring Batch's `BATCH_STEP_EXECUTION.START_TIME` and `END_TIME` track metadata step execution duration—**there is no built-in "executor queue wait milliseconds" column**. To see that a partition waited 12 seconds before a worker started, instrument the orchestration/executor boundary rather than reading only `READ_COUNT` and `COMMIT_COUNT` from `JobRepository`.

### 5.1. Never Confuse `gridSize`, `throttleLimit`, and `queueCapacity`

- `gridSize` belongs to **partitioning**, hinting partition split/dispatch scale.
- `queueCapacity` belongs to an **in-JVM executor**, bounding waiting `Runnable`s in the pool's queue.
- Legacy `throttleLimit` on multi-threaded steps is **deprecated in Spring Batch 5.2**; older configs may still affect concurrency, yet it is not a waiting-task count.
- Broker `queueDepth` and `consumerPrefetch` live in the messaging layer, independent of Spring Batch executor properties.

For example, with 24 partitions and an executor of `core=4, max=8, queueCapacity=20`, the manager can submit all 24 tasks and have them accepted while several partitions **haven't started yet**. Executor queue wait exposes that delay; bumping `gridSize` does not prove extra concurrency.

## 6. Hands-On: Measuring Executor Submit-to-Start with `TaskDecorator`

Spring Framework provides `TaskDecorator` to wrap `Runnable`s prior to execution. On `ThreadPoolTaskExecutor`, we can capture a timestamp when wrapping and compute elapsed time right before invoking the underlying task. This gives **start delay since decoration**, a practical proxy for submit-to-start time.

### 6.1. Java Configuration with Micrometer

This example uses a pool **dedicated to local partition worker steps**. The code leaves Spring Batch internals untouched:

```java
// TimedPartitionExecutorConfig.java
package example.batch.backpressure;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.TimeUnit;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
public class TimedPartitionExecutorConfig {

    @Bean("batchPartitionExecutor")
    public ThreadPoolTaskExecutor batchPartitionExecutor(
            MeterRegistry registry) {

        Timer submitToStart = Timer.builder(
                    "batch.executor.submit_to_start")
                .description("Time between task decoration and run start")
                .tag("executor", "batch-partition")
                .publishPercentileHistogram()
                .register(registry);

        Counter rejected = Counter.builder(
                    "batch.executor.rejected")
                .description("Rejected executor task submissions")
                .tag("executor", "batch-partition")
                .register(registry);

        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setThreadNamePrefix("batch-partition-");
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(16);
        executor.setKeepAliveSeconds(60);

        executor.setTaskDecorator(task -> {
            // Same JVM: use monotonic clock for elapsed time.
            final long preparedAtNanos = System.nanoTime();
            return () -> {
                long startDelayNanos =
                        System.nanoTime() - preparedAtNanos;
                submitToStart.record(
                        startDelayNanos, TimeUnit.NANOSECONDS);
                task.run();
            };
        });

        executor.setRejectedExecutionHandler((task, pool) -> {
            rejected.increment();
            throw new RejectedExecutionException(
                    "batch-partition executor cannot accept task"
                    + (pool.isShutdown()
                            ? " because it is shutting down"
                            : " because it is saturated"));
        });

        Gauge.builder("batch.executor.queue.depth",
                        executor, ThreadPoolTaskExecutor::getQueueSize)
                .tag("executor", "batch-partition")
                .register(registry);

        Gauge.builder("batch.executor.threads.active",
                        executor, ThreadPoolTaskExecutor::getActiveCount)
                .tag("executor", "batch-partition")
                .register(registry);

        Gauge.builder("batch.executor.threads.current",
                        executor, ThreadPoolTaskExecutor::getPoolSize)
                .tag("executor", "batch-partition")
                .register(registry);

        // Spring @Bean lifecycle will call initialize().
        // When instantiating manually outside container, call initialize().
        return executor;
    }
}
```

**Key points to understand:**

- `TaskDecorator.decorate` runs before the callback is invoked by a worker. `preparedAtNanos → run start` is **start delay**, which can include minor submission/thread-creation overhead. It does not distinguish whether a task entered the queue or handed off directly.
- `TaskDecorator` **does not necessarily receive the exact `Runnable` submitted by the caller**; it may receive an execution callback wrapper. Never cast it to a domain task type without verification.
- With `submit(Callable/Runnable)`, the wrapper may be a `FutureTask`; the decorator still measures start delay, though exceptions from `run()` may be captured inside the `Future` instead of thrown out of the wrapper. **Never use a catch around `task.run()` as a substitute for checking job failures.**
- The `Timer` records only when a task **starts**. Rejected tasks, tasks canceled before start, or queued tasks lost to crashes never record a sample; the rejection counter above is **supplementary**, not a replacement for pending age.
- The rejection handler runs both when the pool is full and on shutdown. This example embeds the reason in the exception; if you need categorized metrics, use a **reason counter with a finite set of values**.
- `publishPercentileHistogram()` enables histogram buckets for backends supporting quantiles; how p95/p99 appear depends on your exporter/Prometheus/registry configuration.

**Correctness:** If the executor refuses a partition task, let the exception propagate to `PartitionHandler`/manager. Never swallow rejections to keep dashboards green: unstarted work must follow the error/restart contract.

### 6.2. Wiring the Pool into `PartitionStep`

Spring Batch 5.2 example assuming `JobRepository`, `Partitioner`, and worker `Step` are already defined:

```java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.core.task.TaskExecutor;

@Bean
public Step managerStep(
        JobRepository jobRepository,
        @Qualifier("orderPartitioner") Partitioner partitioner,
        @Qualifier("partitionWorkerStep") Step worker,
        @Qualifier("batchPartitionExecutor") TaskExecutor executor) {

    return new StepBuilder("managerStep", jobRepository)
            .partitioner("partitionWorkerStep", partitioner)
            .step(worker)
            .gridSize(16)
            .taskExecutor(executor)
            .build();
}
```

Here `gridSize=16` is partitioning configuration; `core=4, max=8, queue=16` is pool execution configuration. A `Partitioner` may emit 16 `StepExecution`s, yet submit-to-start delays vary with the runtimes of partitions already picked up by workers.

If the task executor is shared with `@Async`, web requests, or other jobs, measured latency reflects **the whole pool**, not one Step alone. To isolate per workload, dedicate separate pools or attach **cardinality-controlled** tags at dispatch; never put every run's `jobExecutionId` as a default tag on long-lived histograms.

### 6.3. Why Not Measure via `@Around` on `ItemWriter`?

An interceptor around `ItemWriter.write(...)` measures **write duration** after a worker has already started. It has no visibility into how long the task waited in the executor beforehand. `ChunkListener.beforeChunk` similarly runs **after chunk iteration has begun**; it cannot infer when the producer submitted work.

Distinguish:

```text
manager submits task ---- [executor delay] ---- worker starts
                                               |
                                         beforeChunk
                                               |
                                       reader/processor
                                               |
                                            writer
                                               |
                                         DB COMMIT
```

To see both, instrument at the **executor boundary** for submit-to-start and at the **chunk/transaction boundary** for processing latency. When comparing metrics, spans may overlap depending on instrumentation points; never add timers together without mapping parent/child spans.

### 6.4. `queueCapacity` and Its Impact on Measurements

Under `ThreadPoolTaskExecutor`:

| Setting | Typical Behavior | Queue-Delay Interpretation |
| --- | --- | --- |
| `queueCapacity > 0` | Bounded `LinkedBlockingQueue`; prefers queueing past core | Mixes direct handoffs and queued tasks; `Timer` records start delay for both |
| `queueCapacity = 0` | `SynchronousQueue`; stores no waiting tasks | Queue depth stays ~0 yet rejections occur; start delay still includes thread scheduling |
| Huge `queueCapacity` | Pool may stick at core threads despite high max | Start delay climbs as backlog builds; max threads never rescue it |

Never plot `queueSize=0` with a "healthy" badge when `queueCapacity=0`: the pool may already be pinned at `maxPoolSize` rejecting every new task. Always watch rejections alongside active thread counts.

## 7. Hands-On Test: Measuring Wait While Holding a Worker

This test needs no database: it uses `CountDownLatch` to hold one worker busy, enqueues a second task, and verifies it had to wait. It tests **executor-level instrumentation**, not a full Batch job.

### 7.1. JUnit 5 Test

```java
// QueueStartDelayTest.java
package example.batch.backpressure;

import java.util.Queue;
import java.util.concurrent.ConcurrentLinkedQueue;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;
import org.springframework.core.task.TaskRejectedException;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

import static org.junit.jupiter.api.Assertions.*;

class QueueStartDelayTest {

    @Test
    void measuresWaitAndRejectsWhenPoolAndQueueAreFull()
            throws Exception {
        Queue<Long> observedNanos = new ConcurrentLinkedQueue<>();

        ThreadPoolTaskExecutor pool = new ThreadPoolTaskExecutor();
        pool.setCorePoolSize(1);
        pool.setMaxPoolSize(1);
        pool.setQueueCapacity(1);
        pool.setTaskDecorator(original -> {
            long preparedAt = System.nanoTime();
            return () -> {
                observedNanos.add(System.nanoTime() - preparedAt);
                original.run();
            };
        });
        pool.initialize();

        CountDownLatch firstStarted = new CountDownLatch(1);
        CountDownLatch releaseFirst = new CountDownLatch(1);
        CountDownLatch secondFinished = new CountDownLatch(1);

        try {
            pool.execute(() -> {
                firstStarted.countDown();
                try {
                    releaseFirst.await();
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                }
            });

            assertTrue(firstStarted.await(5, TimeUnit.SECONDS));

            pool.execute(secondFinished::countDown); // queued
            assertEquals(1, pool.getQueueSize());
            assertThrows(TaskRejectedException.class,
                    () -> pool.execute(() -> {}));   // no capacity

            Thread.sleep(150); // keep the second task queued
            releaseFirst.countDown();

            assertTrue(secondFinished.await(5, TimeUnit.SECONDS));
            assertEquals(2, observedNanos.size());
            assertTrue(observedNanos.stream().anyMatch(
                    n -> n >= TimeUnit.MILLISECONDS.toNanos(100)));
        } finally {
            releaseFirst.countDown();
            pool.shutdown();
        }
    }
}
```

**Why the 100 ms threshold:** the test deliberately holds the second task for ~150 ms so one observed delay must clear 100 ms. This is a lab assertion, not a production SLO; on noisy CI runners, use latches, repeated measurements, and generous headroom to prevent flakiness. `getQueueSize()` is sampled only after the first task starts and before releasing it.

### 7.2. Testing Other Task Scenarios

| Scenario | Setup | What to Verify |
| --- | --- | --- |
| Idle worker | `core=max=1`, submit short task | Low delay, task actually runs |
| Held worker | First task blocks on latch, second waits | Second task's delay grows with hold duration |
| Full queue | `core=1, max=1, queue=1`, submit 3rd task | Rejections increment; 3rd task records **zero start samples** |
| Zero-buffer queue | `queueCapacity=0` | `queueSize≈0`, yet start delay and rejections still record |
| Expanding pool | `core=1, max=4, queue=2` | New threads spawn only after queue fills; histogram includes non-queued tasks |
| Cancel before start | Submit via `Future`, cancel while queued | Never assume `Timer` recorded duration for canceled task |
| JVM crash | Kill process with pending tasks | RAM queue is lost; Spring Batch restart/reconciliation handles recovery |
| Shared pool | Two jobs submit concurrently | Shared pool tags do not separate latency per job automatically |

In load tests, do not watch only `max(queueSize)`. Drive **controlled submission rates**, measure p50/p95/p99 start delay, pending age, accepted/rejected counts, completed tasks/s, and CPU/JDBC pools to confirm root causes.

## 8. Measuring Message Age in JMS: Never Mislabel It Broker Queue Time

A remote-chunking manager sends `ChunkRequest`s over JMS. When a worker receives a message, several intervals occur:

```text
producer send call
   → provider/broker network + transaction commit
   → broker message ready
   → waiting in broker queue
   → broker dispatch / consumer prefetch
   → client buffer / listener scheduling
   → listener begins processing
```

A timestamp stamped at the producer and read at the listener measures **that entire span above**, **not isolated broker queue residence**. In Jakarta Messaging, `JMSTimestamp` marks when the message was **handed to the provider for sending**; it may precede actual network transmission or send-transaction commit.

### 8.1. Using `JMSTimestamp` to Measure Producer-to-Listener Age

A probe inside an **existing listener** can record message age from the JMS header:

```java
// JmsMessageAgeProbe.java
package example.batch.backpressure;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import jakarta.jms.JMSException;
import jakarta.jms.Message;
import java.time.Clock;
import java.util.concurrent.TimeUnit;

public final class JmsMessageAgeProbe {
    private final Clock clock;
    private final Timer firstDeliveryAge;
    private final Timer redeliveryAge;
    private final Counter invalidTimestamp;

    public JmsMessageAgeProbe(MeterRegistry registry, Clock clock) {
        this.clock = clock;
        this.firstDeliveryAge = Timer.builder(
                    "batch.jms.producer_to_listener.age")
                .tag("destination", "chunk-requests")
                .tag("delivery", "first")
                .publishPercentileHistogram()
                .register(registry);
        this.redeliveryAge = Timer.builder(
                    "batch.jms.producer_to_listener.age")
                .tag("destination", "chunk-requests")
                .tag("delivery", "redelivery")
                .publishPercentileHistogram()
                .register(registry);
        this.invalidTimestamp = Counter.builder(
                    "batch.jms.timestamp.invalid")
                .tag("destination", "chunk-requests")
                .register(registry);
    }

    public void recordAtListenerEntry(Message message)
            throws JMSException {
        long sentAtMs = message.getJMSTimestamp();
        long observedAtMs = clock.millis();

        if (sentAtMs <= 0 || observedAtMs < sentAtMs) {
            invalidTimestamp.increment();
            return;
        }

        long ageMs = observedAtMs - sentAtMs;
        Timer timer = message.getJMSRedelivered()
                ? redeliveryAge : firstDeliveryAge;
        timer.record(ageMs, TimeUnit.MILLISECONDS);
    }
}
```

Invoke `probe.recordAtListenerEntry(message)` **at the very start of the listener handling `ChunkRequest`**, before business logic; **never register a second competing listener on the same queue solely to measure latency** because that listener will steal messages from real workers.

This lets you observe message age and compare first-delivery vs. redelivery cohorts, with key caveats:

- `JMSTimestamp` can be **0** if the producer/provider disabled message timestamps; record `invalidTimestamp` rather than feeding 0 into histograms.
- Consumers and providers run on separate clocks; **clock skew can produce negative durations**. Sync with NTP/PTP, monitor skew, and never clamp negatives to 0.
- `JMSRedelivered` is a redelivery header—it does not imply a DB write failed to commit. A request may have committed before a pre-ACK worker crash caused redelivery.
- **Redelivery** age usually counts from the original timestamp, spanning multiple waits and processing attempts rather than just the latest broker dispatch wait.
- When brokers **prefetch many messages**, listener age includes client buffer wait. Broker queue depth may drop well before the app processes messages.
- This is not a built-in Spring Batch metric; it is application instrumentation at the transport boundary.

For true broker queue residence, read **broker-provided enqueue→dequeue/dispatch metrics** or broker event timestamps within one clock domain, then correlate with consumer age. Pick vendor-specific metrics with clear definitions instead of assuming every broker exposes an identical "QueueTime."

### 8.2. Broker Queue, JMS Reply, and Worker Executor Are Three Separate Queues

A `ChunkRequest` may wait 3 seconds in the broker, 1 second in client prefetch, 2 seconds in the worker executor, and take 5 seconds to process before replying. If the manager only measures `requestSend→replyReceive=12 seconds`, **you cannot claim the broker alone held it for 12 seconds**.

```text
request publish  ──────┐
                       │ broker delay
broker dispatch   ─────┤
                       │ client/prefetch delay
listener entry    ─────┤
                       │ executor start delay (if any)
worker start      ─────┤
                       │ process + DB commit
worker reply      ─────┤
                       │ reply broker + consumer
manager accounted ─────┘
```

In Spring Integration, `QueueChannel` may use an **in-RAM** queue or a configured backing store. Once a message is received/ACKed from the broker and queued inside an in-memory channel, broker `queueDepth` looks small even while the manager starves for replies. Instrument the **`QueueChannel` receive/poll boundary** if it is a major pipeline stage.

### 8.3. Never Mask Clock Skew with Client Timestamps

For cross-JVM correlation, you can carry headers like `producerSentAtEpochMillis`, `logicalOperationId`, and `traceId` through the broker. However:

- Define the timestamp header precisely: **pre-publish, post-publish, or broker-accepted**?
- Synchronize and monitor clocks across both JVMs.
- Messages can be intentionally delayed by `JMSDeliveryTime`/TTL or uncommitted send transactions, inflating age **without queue saturation**.
- Message IDs and correlation IDs may change on resends; never use them as sole business idempotency keys.
- Never attach `messageId`/`operationId` as unbounded metric labels; use sampled traces/logs instead.

When tracing spans carry clean timestamps, report **end-to-end age** and broker queue residence as **two separate metrics**.

## 9. Measuring Wait of Tasks Not Yet Started: Pending Age

This is the easiest blind spot with `TaskDecorator`: **only started tasks emit histogram samples**. A job can have 500 tasks stuck for 15 minutes in the executor while `batch.executor.submit_to_start` over the last minute shows only a handful of fast tasks.

### 9.1. Defining `oldestPendingAge`

At observation time `t_now`:

\[
\mathrm{oldestPendingAge} =
\max_{i \in \mathrm{pending}}
 (t_{\mathrm{now}}-t_{\mathrm{submitted},i})
\]

When the queue is empty with zero pending tasks, the metric may report **0 or no samples** by convention; dashboards must distinguish "no tasks" from "missing samples due to broken instrumentation."

Another approximation is **head-of-line age** if the queue is strictly FIFO. Yet `oldest pending` can diverge from `head-of-line` under priority queues, cancellations, fairness policies, mixed task classes, or handed-off tasks that haven't actually started.

### 9.2. Designing a Safe Pending Tracker

A `SubmissionTracker` can track each task's state under a unique internal token:

```text
Producer:
  t0 = System.nanoTime()
  tracker.register(taskToken, t0, state=SUBMITTING)
  try executor.execute(wrappedTask):
      tracker.markAcceptedIfStillPending(taskToken)
  catch TaskRejectedException:
      tracker.markRejectedAndRemove(taskToken)
      rethrow

Worker wrapper at run entry:
  tracker.recordStartDelay(taskToken, System.nanoTime()-t0)
  tracker.removeFromPending(taskToken)
  executeOriginalTask()

Cancel/expire/shutdown:
  tracker.removeFromPending(taskToken)
  record cancellation/timeout reason

Periodic sample:
  pendingCount
  oldestPendingAge
  readyQueueDepth
```

This is **design pseudocode**, not a built-in Spring Framework class. Watch the race: a task can **start before `execute(...)` returns**. Thus `markAcceptedIfStillPending` must never recreate an entry already removed by the worker; every state transition must be atomic. If using `Future.cancel(...)`, wire proper cleanup callbacks so tokens never leak indefinitely.

With thousands or millions of tasks, avoid scanning a huge `ConcurrentHashMap` on every scrape if it adds GC pressure. Options:

- Maintain a **bounded** queue/priority index of timestamps with deterministic removal.
- Sample representatively at a documented sampling rate while still counting exact total accepted/rejected/expired tasks.
- Use broker-native **oldest message age** metrics with clear scope labels.
- When exact executor visibility is needed, write a **`TaskExecutor` wrapper** with a lifecycle tracker and test every rejection/cancel/shutdown branch rather than reflecting into internal queues.

**Never let instrumentation stall the producer**: making every task wait on synchronous DB/network metric writes corrupts the very queue latency you are measuring.

### 9.3. Pending Age Differs From Started-Task Wait Time

| Metric | Whom Does It Cover? | Most Useful When |
| --- | --- | --- |
| Start-delay p95/p99 | Tasks that already started | Measuring served tasks' experience |
| `pendingCount` | Accepted tasks not yet started | Seeing current backlog depth |
| `oldestPendingAge` | Currently oldest pending task | Catching dead queues, starvation, and unobserved tails |
| `rejectedCount` | Tasks refused by the pool | Detecting overload/admission failures |
| `expiredOrCanceledCount` | Tasks expired/canceled before or during execution | Catching dropped work or SLA misses |
| `completedBusinessCount` | Business-completed logical operations | Separating queue drain from valid output |

To debug stalls, correlate **rising `pendingAge`**, `activeCount`, thread dumps, JDBC pending/lock waits, and downstream throughput over the same window. If pending age climbs while all workers sit blocked on the DB, enlarging the queue only delays rejections.

### 9.4. Measuring "Oldest Message" at the Broker

Some message brokers expose an oldest-waiting-message age metric. Exact names and semantics vary by vendor and version:

- Some measure from **enqueue time** to now on a consistent broker clock.
- Some count only **ready** messages; delivered/unacked messages vanish from ready-age metrics.
- Some measure from **producer timestamp** rather than enqueue time, making transactional sends and clock skew affect it.
- With priorities, delayed deliveries, DLQs, and redeliveries, the oldest message may be a single **poison message** rather than representative of p95.

Always cross-check broker documentation, ready queues, in-flight/unacked counts, DLQs, and listener processing delays. Never lump every broker queue under an un-scoped "Backlog time" label.

## 10. Distinguishing Executor Wait, JDBC Pool Wait, and Worker Processing

A worker task may start immediately and then **wait 5 seconds for a DB connection**. Plotting only executor start delay makes the system look healthy even while Batch throughput grinds to a halt.

```text
request submitted
  └─ executor submit-to-start: 10 ms
      └─ business DataSource getConnection(): 5.0 s
          └─ SQL execution + lock wait: 2.0 s
              └─ COMMIT: 0.1 s
                  └─ reply publish: 20 ms
```

Here the bottleneck is the **DB pool or DB**, not the executor queue. However, as more workers block on the DB, active executor threads hit max and **newly submitted tasks start waiting**, making executor wait climb **as a downstream symptom**.

### 10.1. HikariCP Connection-Acquire Metrics

Monitor at least:

- `active connections`: connections currently checked out;
- `idle connections`: free connections in the pool;
- `pending threads`: callers waiting for a connection;
- `acquire wait duration p95/p99` or connection timeouts;
- `connection usage duration`: how long connections are held (leak detection).

Exact meter names depend on HikariCP, Micrometer, Actuator, and registry settings. Verify your actual metrics configuration rather than assuming uniform naming across environments. **A connection-acquire timeout is not an executor task rejection**; it occurs after the task has already started.

### 10.2. Concurrent Tasks Do Not Equal Concurrent Transactions

A partition step may use multiple connections across reader, writer, and metadata, or hold none briefly. Across 8 worker JVMs with 10 active executor threads each, concurrent tasks can hit 80 while the business DB has only 40 connections available, blocking half the workers.

Before bumping `maxPoolSize` to cure queue waits, sum budgets across **all workers and all pools**, and inspect hot locks and transaction durations. Adding threads to a saturated DB usually worsens queue wait and total latency.

### 10.3. Where to Instrument in Spring Batch?

| Component | Where to Instrument | Avoid Misinterpretation |
| --- | --- | --- |
| `TaskExecutorPartitionHandler` | Executor wrapper/decorator on worker step submit | `StepExecution` runtime excludes accurate pre-start wait |
| Chunk-oriented worker step | `ChunkListener`, reader/processor/writer timers | Measures **active processing**, not task queue wait |
| `JdbcTemplate` / `DataSource` | Connection pool / JDBC tracing | Captures DB wait without blaming the executor |
| `JobRepository` | Repository transaction latency | Slow metadata DB can stall jobs even when business DB is healthy |
| Spring Integration `QueueChannel` | Channel send/receive/poll boundary | Pollable in-JVM channel wait differs from broker wait |
| Remote worker listener | Entry of inbound handler before executor handoff | Listener entry differs from broker dispatch time |
| Manager reply aggregation | Reply receive/accounting timestamps | Measures round-trip, not pure request queue wait |

In multi-threaded steps, `throttleLimit`/repeat concurrency and reader/writer thread safety also govern actual active work. Small queue wait alone does not prove a step runs at expected concurrency.

## 11. Designing Dashboards and SLOs for Queue Waiting Time

A reliable dashboard answers three questions: **is work arriving faster than capacity?**, **how long are tasks waiting?**, and **are business outputs completing accurately?**

### 11.1. Panels to Place Side by Side

| Panel | Metrics | Question Answered |
| --- | --- | --- |
| **Load/admission** | Offered tasks/s, accepted/s, rejected/s, canceled/s | Is work being turned away before execution? |
| **Executor** | `activeCount`, `poolSize`, `maxPoolSize`, `queueSize` | Is the pool hitting its ceiling or stuck at core threads? |
| **Queue delay** | Start-delay p50/p95/p99 and duration histogram | How long did started tasks wait? |
| **Pending age** | Oldest pending age, pending tasks count | Are tasks stuck waiting unseen by histograms? |
| **Business output** | Unique committed operations/s, missing/duplicate counts | Is useful throughput rising? |
| **Worker service** | Task duration p95/p99, CPU, GC, retries | Is service time growing due to errors or resources? |
| **Database** | Hikari pending/acquire, lock waits, commit latency | Is the true bottleneck in the DB? |
| **Broker** | Ready/unacked, oldest message age, redeliveries, DLQ, consumer lag | Are messages in the broker or client buffers? |
| **Recovery** | Failed/restarted partitions, outstanding replies, stale executions | Is there unrecovered post-failover work? |

For remote chunking, build separate panels for **requests**, **replies**, **worker-local executors**, and business DBs. Never lump multiple systems into a single opaque `queueLatency` chart where readers cannot tell which timestamps were subtracted.

### 11.2. Example SLOs and Guardrail Thresholds

**Hypothetical** examples, not universal standards:

```text
Executor start delay:
  p95 < 500 ms over a 5-minute window
  p99 < 2 s over a 5-minute window

Oldest pending task:
  < 10 s under normal load

Rejections:
  0 outside intentional admission-throttle events

Business:
  0 unauthorized missing/duplicate committed operations
  job completes before business deadline
```

A scheduled batch job may tolerate seconds of queue wait yet **cannot tolerate losing a partition**; a near-real-time SLA job may demand tighter p99 bounds. Set SLOs from **deadlines and cost of failure**, not web-API p95 defaults.

### 11.3. Prometheus/Micrometer Histograms

`Timer.publishPercentileHistogram()` enables backend histogram buckets. In Prometheus, when exported with matching metric names and `_bucket` series, you can query:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(batch_executor_submit_to_start_seconds_bucket{
      executor="batch-partition"
    }[5m])
  )
)
```

This **follows Micrometer-to-Prometheus naming conventions**; actual names vary with meter conventions, histogram settings, and registries. Verify against `/actuator/prometheus` or your live exposition endpoint first. Never run histogram queries if your backend receives only client-side percentile gauges.

Another query for rejection rate:

```promql
sum(
  rate(batch_executor_rejected_total{
    executor="batch-partition"
  }[5m])
)
```

Some exporters modify `_total`/`_count` suffixes or normalize names differently; inspect live output. Alongside a healthy-looking p95 chart, always check `queue.depth`, `oldest.pending.age`, and rejections to rule out survivor bias.

### 11.4. Cardinality: Never Tag Every Item or Job Execution

Relatively safe tags:

```text
executor = batch-partition | batch-chunk | batch-reply
step     = importOrdersStep | aggregateStep
outcome  = success | error | rejected | canceled
layer    = executor | broker | prefetch | jdbc
env      = staging | production
```

Avoid `operationId`, `JMSMessageID`, `jobExecutionId`, arbitrary filenames, or user IDs as long-lived metric labels: cardinality can explode into millions of series. Use **structured logs and trace spans** with proper retention and access controls to debug individual attempts.

### 11.5. Time Synchronization and Trace Propagation

Inside one JVM, `System.nanoTime()` measures durations reliably. Across processes, each span carries local clock durations while wall-clock timestamps require synchronization to stitch timelines and compute cross-JVM offsets.

For observability:

- Propagate trace/correlation IDs via Spring Integration/JMS headers per supported schema.
- Record **span start/end** at producers, broker instrumentation (where available), listeners, executors, DB acquires, writers, and replies.
- Never put secrets or PII payloads into spans.
- Emit dedicated **clock-offset alarms** rather than treating negative timestamps as zero latency.
- Never let instrumentation throw exceptions that block workers from ACKing or committing business messages if the metrics backend fails.

## 12. From Metrics to Backpressure: Where to Act?

**Backpressure** is a controlled response when downstream falls behind. Measuring queue wait is only the **signal**. Action must happen at **upstream/admission**, where work creation/dispatch can slow down or concurrency can be bounded without silently dropping tasks.

```mermaid
flowchart TD
    A["Sample throughput, queue delay, pending age, rejections"] --> B{"Queue age / wait breaches SLO long enough?"}
    B -->|"No"| N["Hold policy; check business throughput"]
    B -->|"Yes"| C{"Workers have spare downstream capacity?"}
    C -->|"Yes"| D["Consider small controlled concurrency bump"]
    C -->|"No"| E["Throttle upstream admission / producer rate"]
    D --> F["Watch DB locks, pools, CPU, error rates"]
    E --> G["Pause dispatch / lower in-flight / bounded retries"]
    F --> H{"SLO and correctness improve?"}
    G --> H
    H -->|"Yes"| I["Stabilize; ramp load slowly with hysteresis"]
    H -->|"No"| J["Roll back policy; investigate bottleneck"]
```

### 12.1. Do Not Add Threads Just Because Queue Wait Is High

If `activeCount = maxPoolSize`, CPU is 20%, `Hikari.pending = 40`, and DB lock waits are high, workers **are blocked**. Raising `maxPoolSize` spawns more threads competing for connections and locks, often worsening p99.

If worker CPU is 80–90%, GC is quiet, and DB has spare headroom, raising concurrency may lift throughput up to a point before context-switching overhead takes over. Test small increments and measure **unique business commits/s and tail latency**, not active thread counts alone.

### 12.2. Hysteresis to Prevent Control Oscillation

Illustrative **application policy** (not a default Spring Batch algorithm):

```text
Every 30 seconds:
  If queueWaitP95 > 2 s for 3 consecutive windows
  AND pendingAge keeps rising
  AND DB connections are near ceiling:
      cut admission permits / pause dispatching new partitions

  If queueWaitP95 < 500 ms for 5 consecutive windows
  AND pendingAge has dropped
  AND business throughput is steady:
      add a small increment of permits
```

This is **high-level logic**, not automation meant to mutate `JobRepository` or skip partitions. You can enforce explicit limits via a **Semaphore/RateLimiter at the producer**, releasing permits cleanly on completion, cancellation, or rejection. If using synchronous `Semaphore`s, forgetting to release on exceptions deadlocks the system.

### 12.3. Finite Queues and Rejections Are Signals, Not Recovery Policies

`ThreadPoolTaskExecutor` can use:

- `AbortPolicy`: explicitly rejects when full. Spring wraps it in `TaskRejectedException`; the Batch manager must treat the task as unaccepted.
- `CallerRunsPolicy`: executes the task on the producer thread when not shut down, creating backpressure while **altering execution context and slowing managers/listeners**; verify transactions, retries, and thread-local assumptions first.
- `DiscardPolicy` / `DiscardOldestPolicy`: risks **silently losing partitions/chunks**; unsuitable whenever data completeness matters.
- Bounded blocking admission: producer waits up to a limit before submitting, avoiding holding DB transactions/locks while waiting and propagating timeouts/errors cleanly.

A small queue surfaces overload **early**; it does not make business operations exactly-once by itself. If rejections trigger restarts, preserve the same `JobInstance`, immutable input snapshot, and idempotent writers.

### 12.4. Raising Broker Consumer Concurrency Can Cut Queue Wait Yet Hurt the DB

In remote chunking, if broker queue age climbs, adding consumers may shrink the **ready backlog** while simultaneously increasing:

- **Unacked/in-flight** messages inside listeners/clients.
- Active processing requests and DB transactions.
- Locks, contention, retries, rollbacks, and reply latency.
- Redeliveries when consumers time out or crash.

Raise consumer counts only when **the business DB, connection pool, CPU, and reply path** have headroom. Inspect producer-to-listener age, processing time, DB acquire wait, broker ready/unacked counts, and end-to-end completion together.

## 13. Case Studies: Same Queue Size, Completely Different Wait Times

Consider a `recalculateBalances` job with 40,000 logical operations where a manager submits `Runnable`s for partitions or work batches. All numbers below are **simulated examples**, not live benchmarks.

### 13.1. Scenario A — Queue Fills Because Core Threads Are Too Low

```text
ThreadPoolTaskExecutor:
  corePoolSize = 4
  maxPoolSize = 24
  queueCapacity = 10,000

Producer arrival rate = 60 tasks/s
Four active workers finish ~20 tasks/s
DB connection pool still has spare capacity
```

Because `ThreadPoolExecutor` normally **enqueues past core**, thousands of tasks pile up before threads scale past core; `maxPoolSize=24` never runs 24 threads. Metrics:

- `poolSize` hovers near 4 while `queueSize` climbs.
- Submit-to-start p95 and pending age climb together.
- Active DB connections remain low.
- Business throughput matches four workers, not 24.

The right fix is **verifying actual executor configuration**, picking higher core concurrency or a much smaller finite queue capacity, and re-testing DB/CPU/admission. Never simply bump `maxPoolSize=100` while leaving an enormous queue.

### 13.2. Scenario B — Queue Fills Because the DB Is Already Saturated

```text
Executor:  core=max=16, queueCapacity=32
HikariCP:  maximumPoolSize=8
DB:        multiple transactions holding hot-row locks
```

Metrics:

- `activeCount=16`, with several tasks blocked waiting for connections or DB locks.
- `queueSize≈32` and pending age climbs.
- Hikari pending/acquire p99 and DB lock waits are high.
- Worker CPU stays low, and adding threads fails to boost business commits/s.

This is **backpressure from the downstream DB**, not a shortage of executor threads. Lowering concurrency, tuning SQL/indexes, sharding hot keys, shortening transactions, or throttling dispatch beats enlarging queue capacity.

### 13.3. Scenario C — Low Broker Ready Count, High Message Age

In remote chunking, a worker listener prefetches 100 messages while processing only two requests concurrently:

- The broker pushes many messages into client buffers, dropping `ready queue depth` fast.
- 98 messages sit waiting inside the worker process.
- `JMSTimestamp→listener entry` climbs even though the broker reports low ready depth.
- Manager `requestSend→ChunkResponse` climbs even further with DB commit and reply latency.

Lower prefetch/credits or align concurrency/admission with processing and DB limits. Once clients prefetch heavily, **broker queue length no longer reflects end-to-end backlog**.

### 13.4. Scenario D — Rosy Histogram While the Job Is Actually Stuck

```text
Queue at 10:00:
  1,000 pending tasks, oldest pending = 8 min

10:00–10:05:
  Zero tasks start: Timer receives zero new samples
  Dashboard may still display stale p95 = 50 ms
  300 tasks miss deadlines and get canceled
```

If a dashboard holds a stale p95 across windows with **zero started tasks**, a low p95 **does not mean tasks waited 50 ms**. Always monitor zero-sample states, pending age, canceled/expired counts, and business coverage. In a FIFO queue, once a task finally starts after eight minutes, it emits a huge start delay.

### 13.5. Simple Sizing Calculation

With arrival `λ = 80 tasks/s` and service capacity `μ = 50 tasks/s` over 20 seconds:

\[
\Delta Q \approx (80-50)\times20=600\ \text{tasks}
\]

Starting empty with queue capacity 400, the queue hits full at roughly:

\[
t_{\mathrm{full}}\approx 400/(80-50)=13{,}3\ \mathrm{s}
\]

This approximation assumes constant rates, negligible mid-interval jitter, and no automatic backpressure. When full, admission must **pause, wait boundedly, or reject observably**. Raising capacity to 800 absorbs this 20-second burst, yet a 10-minute overload fills 800 too; size around **burst profiles and deadlines**, not one lucky peak.

### 13.6. Chunk Deadline Budget

Suppose a chunk has a 15-second end-to-end SLO:

```text
Execution admission/executor wait budget : 2 s
Broker/prefetch budget                   : 3 s
DB acquire + processing + commit         : 8 s
Reply/metadata margin                    : 2 s
Total illustrative budget                : 15 s
```

This is a **design budget breakdown**, not adding independent p99 values. `p99(A) + p99(B)` does not automatically equal `p99(A + B)` due to correlation and distributions. Verify SLOs by measuring **end-to-end duration per request/trace** alongside child spans.

A batch job may not require every chunk to finish in 15 seconds, yet overall job deadlines force budgeting across partition counts and skew. Long tail queue waits near the end of a job can eat the entire margin.

## 14. Designing Near-Production Queue-Wait Tests

Do not test only `queueSize` rising and falling. Test Suites must induce full failure windows proving **metrics and backpressure reflect reality**.

### 14.1. Test Matrix

| Case | Failure / Load Injection | What Must Be Observed |
| --- | --- | --- |
| **1. Idle executor** | Free workers, submit tasks one by one | Low start delay, small queue depth |
| **2. Queued executor** | Hold workers with latch, submit tasks | Start delay grows with hold time; pending age rises |
| **3. Saturated executor** | `core=max=2, queue=1`, submit extra | Rejected counter rises; rejected task emits zero start samples |
| **4. Direct handoff** | `queueCapacity=0`, submit too fast | `queueSize≈0`, yet rejections and active max report saturation |
| **5. Unbounded queue** | Small `core`, huge queue, high `max` | Pool stays near core; pending age/depth climb despite high max |
| **6. Caller-runs** | Enable `CallerRunsPolicy` in staging | Delay shifts to producer thread; verify transaction/ACK semantics stay intact |
| **7. Cancel queued task** | Cancel `Future` before run | Canceled count/cleanup increments; no fake start delay |
| **8. Shutdown with pending** | Stop app while queue holds tasks | Metrics/recovery identify unstarted tasks; RAM queue is not durable |
| **9. DB connection pressure** | Shrink Hikari max pool, keep executor pool | Executor wait climbs **after** DB acquire wait climbs |
| **10. Hot-row locks** | Two partitions update same DB aggregate | DB lock wait climbs; extra threads fail to lift useful throughput |
| **11. JMS prefetch** | Consumer prefetches many requests slowly | Broker ready drops while producer-to-listener age climbs |
| **12. Broker delayed delivery** | Enable message delivery delay | Separate intentional delay from broker saturation |
| **13. JMS redelivery** | Worker commits then crashes before ACK/reply | Redelivery age climbs; business writer stays idempotent |
| **14. Producer/consumer clock skew** | Simulate lagging consumer clock | Negative cross-JVM ages route to invalid/skew metrics |
| **15. Pending age vs. histogram** | Block workers for minutes, zero starts | Pending age climbs even though `Timer` emits no new samples |
| **16. Shared executor fairness** | Large job and tiny job submit together | Detect starvation / long waits on the tiny job |
| **17. Local partition restart** | Kill JVM while partitions sit queued | Same `JobInstance` restarts without losing work despite lost RAM queue |
| **18. Remote chunking reply** | Block replies after worker DB commits | Separate broker request age from reply wait / unknown outcomes |
| **19. Sustained overload** | Arrival persistently exceeds service rate | Observable backpressure/rejections, zero OOM |
| **20. Ramp-up recovery** | DB failover then gradual worker reconnect | Queue age recovers without a reconnect storm |

Never run failure injections that kill production DBs, brokers, or JVMs serving live traffic. Run in staging with synthetic data, backups, and bounded blast radius.

### 14.2. Measurement Contract

Before testing, publish a **measurement contract**:

```yaml
metric: batch.executor.submit_to_start
source: ThreadPoolTaskExecutor TaskDecorator
clock: System.nanoTime within same JVM
start: Runnable was decorated before executor dispatch
end: Runnable begins execution
unit: seconds when exported to metrics backend
samples: only tasks that started
excluded: rejected, canceled-before-start, still-pending
related:
  - batch.executor.queue.depth
  - batch.executor.rejected
  - oldestPendingAge
  - businessUniqueCommits
```

This is a **metric specification document**, not Spring Boot configuration YAML. Dashboards missing `samples`/`excluded` notes easily mislead operators.

### 14.3. Checking Additivity and Span Relationships

For a sample request, log:

```text
traceId=sample-123
producerAtEpochMs=...
brokerEnqueueAt=...          (if provider exposes)
brokerDispatchAt=...         (if provider exposes)
listenerEntryAtEpochMs=...
executorSubmitAtNano=...     (same JVM only)
executorRunStartAtNano=...
businessCommitAtEpochMs=...
replyReceivedAtEpochMs=...
```

Never subtract `nanoTime` from one process against another. Within one clock domain, verify intervals are non-negative. Across processes, combine trace context, NTP offsets, and per-hop measurements.

### 14.4. Testing Correctness Alongside Latency

A job with low p95 queue wait using `DiscardPolicy` can look "fast" simply because it **processed fewer items**. Every load/failover test must reconcile:

1. Logical operation IDs in the immutable input manifest.
2. Committed business operations in the unique ledger or destination source of truth.
3. Job/step `READ_COUNT`/`WRITE_COUNT`, skips, rollbacks, and checkpoints.
4. Broker ready/unacked/DLQ counts, pending replies, and redeliveries.
5. Accepted, started, rejected, canceled, expired, and crash-lost task counts.

Performance metrics **never substitute for data-completeness reconciliation**.

## 15. Runbook When Queue Wait Spikes Suddenly

### Phase A — Identify Layer and Scope

1. Pinpoint the exact job/step/run and confirm which executor/broker queue is affected.
2. Read start-delay p95/p99 **alongside sample count**, queue depth, pending age, and rejections.
3. If remote, separate **broker queue age**, JMS producer-to-listener age, worker executor delay, DB connection wait, and reply wait.
4. Determine whether it is a brief post-launch burst or **sustained overload**.
5. Check whether an old process, stale `JobExecution`, or worker failover created two concurrent dispatchers.

### Phase B — Find Where Workers Are Held

1. If executor active threads are near max, take controlled thread dumps: are tasks on CPU, JDBC pool waits, network, locks, or `Future.get`?
2. If `poolSize` stays near core while the queue grows, check `queueCapacity` and `ThreadPoolTaskExecutor`'s core→queue→max order.
3. If broker ready is low while age is high, inspect prefetch, listener concurrency, and client-local queues.
4. If Hikari pending or DB lock waits climb, fix the DB bottleneck before adding workers.
5. If business throughput holds steady and oldest age drops after a burst, avoid overly twitchy auto-tuning.

### Phase C — Protect Completeness and Shed Pressure

1. Temporarily **lower admission rate** or pause new dispatches per controlled policy.
2. Never purge request queues or drop queued `Runnable`s just to pretty up charts. Non-durable tasks can lose work permanently.
3. Never swallow `TaskRejectedException` or JMS send failures; let the scheduler/Batch know work was not accepted.
4. If stopping the job, follow safe stop/restart procedures ensuring old owners stopped/are fenced and committed work is reconciled.
5. Prevent retry storms via bounded retries with backoff/jitter and idempotent operations.

### Phase D — Tune One Variable at a Time

1. Executor: test `core/max/queueCapacity` or admission permits separately, changing **one parameter group** at a time.
2. DB: optimize queries, indexes, transactions, hot keys, JDBC pools, and connection usage; lower concurrency under heavy contention.
3. Messaging: tune consumer concurrency, prefetch, and message batching while evaluating ACK/reply semantics and DB capacity.
4. Partitioning: fix skew and grid/partition granularity at **valid run boundaries**, never altering partition ownership/input scope mid-restart.
5. Watch useful business throughput, p99 queue wait, pending age, rejections, and end-to-end SLAs after every change.

### Phase E — Verify Recovery and Write Postmortem

1. Pending age genuinely falls and queue depth trends back to healthy levels.
2. Unplanned rejections/cancellations subside; zero tasks remain stuck.
3. Throughput of **committed logical operations** climbs or returns to baseline.
4. Zero unauthorized missing or duplicate business effects outside approved skips.
5. Document SLO thresholds, load context, executor/broker/DB versions, backpressure impact, and recovery duration.

**Decision rule:** dropping queue wait after **dropping work** is not a valid recovery. Whenever Batch must process complete inputs, the runbook must prove unaccepted or canceled work still has a safe retry/restart path.

## 16. Anti-Patterns in Measuring Queue Waiting Time

| Anti-Pattern | Why It Is Wrong | Right Practice |
| --- | --- | --- |
| **Using queue depth as queue wait** | 100 tasks can mean 10 ms or 10 minutes depending on service rate | Measure real duration alongside queue depth and throughput |
| **Calling `submit→start` broker residence** | In-JVM tasks differ from broker messages | Name metrics per exact boundary |
| **Treating `JMSTimestamp` as broker enqueue time** | Set on provider handoff, possibly before broker commit/dispatch | Separate producer-to-listener age from broker metrics |
| **Subtracting `nanoTime()` across two JVMs** | No shared origin | Use `nanoTime` within one JVM; synced wall-clocks/tracing across processes |
| **Clamping negative timestamps to 0** | Masks clock skew or invalid headers | Increment invalid/skew counters and inspect clock sync |
| **Plotting only `Timer` of started tasks** | Pending/canceled/rejected emit zero samples (survivor bias) | Pair `Timer` with pending count/oldest age, rejections, cancellations |
| **Seeing `queueSize=0` and concluding no congestion** | `SynchronousQueue` or client prefetch buffers can show empty queues | Check active/max, rejections, broker unacked, pending age |
| **Watching p95 without sample counts** | Low samples while workers hang can look falsely fast | Display started counts/s, pending age, and sample volume |
| **Measuring at writer and calling it queue wait** | Writer starts well after queueing | Instrument executor/handler admission boundary |
| **One shared histogram across all layers** | Brokers, executors, and DB pools have different semantics | Separate queue, residence, acquire, service, and end-to-end |
| **Using `StepExecution.END_TIME - START_TIME` as executor wait** | Mostly execution lifecycle, not pre-start queueing | Instrument manager submit and worker start |
| **Raising `queueCapacity` to fix latency** | Allows larger backlogs without adding service capacity | Fix bottlenecks, apply backpressure, bound queues |
| **Raising max threads while DB pending is high** | Adds blocked threads and lock contention | Tune DB/transactions and admission first |
| **Using `DiscardPolicy` to "lower p99"** | Drops work so timers measure only survivors | Fail/reject transparently and use restart/reconciliation |
| **Adding a second listener to measure JMS queues** | Competing consumer steals real workers' messages | Instrument the existing listener or broker management API |
| **High prefetch while watching only broker ready count** | Many messages sit in client buffers | Measure producer-to-listener age and unacked/prefetched counts |
| **Tagging metrics with `eventId`/`JMSMessageID`** | Unbounded cardinality overloads metric backends | Use low-cardinality tags; put IDs in traces/audits |
| **Recording metrics via sync DB/API calls per task** | Instrumentation injects artificial backpressure | Use in-process Micrometer with decoupled scraping/export |
| **Reporting end-to-end p99 as sum of span p99s** | Percentiles do not sum directly | Measure end-to-end duration per request |
| **Changing worker count, prefetch, and queue size at once** | Impossible to tell which change helped | Run controlled single-variable benchmarks |
| **Treating redelivery wait as one queue residence** | Age may span multiple deliveries and processing tries | Separate first/redelivery, attempt timelines, and broker metrics |
| **Infinite auto-retry on rejection** | Creates retry storms and duplicate attempts | Bounded backoff, durable handoff, idempotency |
| **Measuring job throughput only in messages/s** | Retries/duplicates raise attempts without advancing unique output | Track ledgers/manifests and business commits/s |

### 16.1. Special Case: Ordering and Fairness

A FIFO queue holding a few huge partition tasks ahead of tiny tasks causes **head-of-line blocking**: tiny tasks wait a long time despite minimal data. Queue wait p99 can be skewed heavily by task duration variance.

Still, do not split long tasks blindly when partition scope/ordering requires a single stable owner and checkpoint. Inspect **per-partition runtime distributions, hot keys, input ordering, and executor fairness**, adjusting partition granularity only at clean run boundaries. With priority/fair queues, measure wait **per workload class** rather than one global histogram.

### 16.2. Special Case: "Accurate" Numbers Leading to Wrong Conclusions

A dashboard can accurately show:

```text
Executor queue wait p95 = 2 seconds
Broker ready messages   = 0
Database CPU            = 10%
```

Those three metrics **are not enough** to justify adding workers:

- Workers may be blocked on an external API off-DB; low DB CPU is expected.
- Broker ready=0 may be due to prefetch while clients hoard unprocessed messages.
- Another executor pool may be competing for HTTP resources.
- `CallerRunsPolicy` may be active, forcing the producer to run tasks and slow submissions so queue wait looks smaller.

Always connect metrics across the **trace/task lifecycle** and inspect offered/accepted/started/completed alongside downstream service times before acting.

## 17. Pre-Production Checklist for Queue Waiting Time

- [ ] Clearly identified which queue is measured: executor, broker ready, consumer prefetch, Spring Integration channel, JDBC pool, or job admission.
- [ ] Named metrics for **exact start/end milestones** with explicit units and clock domains.
- [ ] Within one JVM, used `System.nanoTime()` for elapsed times rather than subtracting jump-prone wall-clocks.
- [ ] Cross-process measurements use clock sync, invalid/skew counters, and never mix `nanoTime()` across JVMs.
- [ ] `TaskDecorator` measures submit/decorate-to-run, **never advertised** as exact internal queue residence.
- [ ] Queue wait `Timer` covers **started tasks only**; `pendingAge`/`pendingCount` expose unstarted backlogs.
- [ ] Counters cover accepted/rejected/started/completed/canceled/expired or a clear plan fills gaps.
- [ ] `TaskRejectedException` propagates to the Spring Batch manager/scheduler, never swallowed silently.
- [ ] `ThreadPoolTaskExecutor` distinguished from `SimpleAsyncTaskExecutor` and unqueued executors.
- [ ] Verified `ThreadPoolExecutor`'s core→queue→max→rejection rules and `queueCapacity=0`/`SynchronousQueue` behavior.
- [ ] Tracked p50/p95/p99/max wait and sample counts, not averages alone.
- [ ] Broker metrics use vendor-defined enqueue/dispatch age; `JMSTimestamp` is not mistaken for broker enqueue time.
- [ ] Monitored broker ready/unacked, prefetch, redeliveries, DLQs, and listener processing times.
- [ ] Remote chunking separates request age, worker executor wait, DB commit, and reply/accounting latency.
- [ ] Local partitioning measures partition dispatch→worker start on the real executor bean.
- [ ] Multi-threaded steps verified reader/writer thread safety and repeat concurrency.
- [ ] HikariCP acquire/pending, DB lock waits, CPU/GC, and `JobRepository` latency sit alongside queue wait.
- [ ] Dynamic tags like `itemId` or `JMSMessageID` are excluded from metrics to avoid cardinality explosions.
- [ ] Instrumentation never stalls workers with synchronous exports or alters business ACK semantics.
- [ ] Histogram buckets align with SLOs and live meter names are verified in the backend.
- [ ] End-to-end tracing exists rather than summing span p99s as a total p99.
- [ ] Tested idle executor, saturated queue, rejections, cancel-before-start, and JVM shutdown.
- [ ] Tested low `queueDepth` with high client prefetch wait, clock skew, and JMS redeliveries.
- [ ] Tested sustained overload and DB pool saturation; backpressure throttles producers instead of bloating queues.
- [ ] Restart/failover uses durable `JobRepository`, immutable input manifests, and idempotent writers for safe replay.
- [ ] Business ledger/manifest reconciliation confirms **zero lost and zero duplicated** logical operations.
- [ ] Runbooks define who/what may pause admission, tune concurrency, and resume jobs.
- [ ] Thresholds use hysteresis, cooldowns, and rollback plans; never auto-scale off a single `queueSize` snapshot.

## 18. Summary

**Measuring queue waiting time** measures the interval **before work begins**, across a precisely defined boundary. On `ThreadPoolTaskExecutor`, `TaskDecorator` captures **submit/decorate-to-start delay** using `System.nanoTime()` and Micrometer; on remote chunking/JMS, `JMSTimestamp` helps measure listener message age yet **never replaces broker enqueue→dispatch metrics**.

A low queue-wait p95/p99 **does not prove system health by itself**: `Timer` misses pending tasks that haven't started as well as rejected or canceled requests. Small queue depth **also does not prove low latency** when work sits in prefetch buffers, DB connection pools, or another queue.

Operate using **correlated metrics**: offered/accepted/rejected counts, queue depth, start-delay distributions, oldest pending age, worker service times, JDBC/broker resource waits, and **unique committed business throughput**. Under overload, throttle admission or adjust concurrency **deliberately** instead of merely raising queue capacity; preserve restartability and idempotency so backpressure or failover never turns into lost work or duplicate writes.

### Official References

- [Spring Framework 6.2 — `TaskDecorator` API](https://docs.spring.io/spring-framework/docs/6.2.14/javadoc-api/org/springframework/core/task/TaskDecorator.html) — decorating `Runnable`s to observe execution start times, including `FutureTask` caveats.
- [Spring Framework 6.2 — `ThreadPoolTaskExecutor` API](https://docs.spring.io/spring-framework/docs/6.2.14/javadoc-api/org/springframework/scheduling/concurrent/ThreadPoolTaskExecutor.html) — `setTaskDecorator`, core/max, queue capacity, and metric getters.
- [Java SE — `ThreadPoolExecutor`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html) — core→queue→max→rejection order.
- [Java SE — `System.nanoTime()`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/System.html#nanoTime()) — in-JVM elapsed time vs. wall-clock.
- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html) — multi-threaded steps, parallel flows, partitioning, and remote chunking.
- [Spring Batch 5.2 — Chunk-oriented Processing](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing.html) — read/process/write, transactions, and checkpoints.
- [Spring Batch 5.2 — Meta-Data Schema](https://docs.spring.io/spring-batch/reference/5.2/schema-appendix.html) — `StepExecution` counters, timestamps, and contexts.
- [Spring Integration — Messaging Channels](https://docs.spring.io/spring-integration/reference/channel.html) — `QueueChannel` and dispatch/poll boundaries.
- [Spring Integration — JMS Support](https://docs.spring.io/spring-integration/reference/jms.html) — inbound/outbound adapters, request/reply, and transactions.
- [Jakarta Messaging 3.1 — Specification](https://jakarta.ee/specifications/messaging/3.1/jakarta-messaging-spec-3.1.html) — meanings of `JMSTimestamp`, `JMSDeliveryTime`, and `JMSRedelivered`.
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html) — duration histograms, percentiles, and registries.
- [Micrometer — Gauges](https://docs.micrometer.io/micrometer/reference/concepts/gauges.html) — snapshot metrics for queue depth.
- [Spring Boot 3.4 — Metrics](https://docs.spring.io/spring-boot/3.4/reference/actuator/metrics.html) — Actuator and Micrometer integration.
