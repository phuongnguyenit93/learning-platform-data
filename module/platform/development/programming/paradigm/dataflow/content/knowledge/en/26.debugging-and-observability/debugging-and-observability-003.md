# Measuring Queue Depth and In-Flight Tasks

In a dataflow pipeline, the rate of work creation and the rate of work completion rarely stay equal at all times. A producer may emit data faster than consumers can process it; a stage may wait on a database; workers may be busy computing while many other tasks sit in a queue. Looking only at CPU or total processed records makes it hard to tell where the pipeline is bottlenecked.

Two crucial signals are **queue depth** and the **number of tasks in progress**. Queue depth shows how many work items are waiting to be picked up for execution. Active tasks show how many workers are currently executing. In-flight tasks typically include both waiting work and work that has started but not yet finished. Combined with queue wait time, execution time, throughput, and rejection count, these measurements distinguish worker shortage, slow tasks, downstream limits, or an overly fast producer.

This lesson belongs to the **Debugging and Observability** chapter of the DATAFLOW_PROGRAMMING module. It focuses on metric definitions, measurement in Java, `ThreadPoolExecutor`, `ForkJoinPool`, `CompletableFuture`, Flow/Reactive Streams, and distributed systems; it also explains Little's Law, saturation, alerting, dashboards, and diagnostic workflows.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish queue depth, active tasks, in-flight tasks, completed tasks, and rejected tasks.
2. Choose the right gauge, counter, and histogram for each metric type.
3. Measure queue depth, active workers, and queue capacity in `ThreadPoolExecutor`.
4. Distinguish queue wait time from execution time and end-to-end latency.
5. Apply Little's Law to relate throughput, work in the system, and wait time.
6. Recognize queue growth, worker saturation, downstream bottlenecks, and backpressure.
7. Measure the state of `ForkJoinPool` and the common pool.
8. Track work in `CompletableFuture` and Reactive Streams without double counting.
9. Design metrics by stage, worker pool, partition, and subscriber.
10. Build dashboards and alerts capable of distinguishing short bursts from sustained bottlenecks.
11. Test instrumentation accuracy and handle rejected/cancelled tasks.
12. Use metrics, thread dumps, and traces to pinpoint why a pipeline is slow.

## 2. Figures to Distinguish

A task goes through a lifecycle with typical states:

1. Submitted.
2. Accepted.
3. Waiting in queue.
4. Polled by a worker.
5. Executing.
6. Completed, failed, or cancelled.

The following metrics describe different parts of this lifecycle:

| Metric | Meaning | Typical Metric Type |
| --- | --- | --- |
| Submission attempts | Number of times callers submit tasks | Counter |
| Accepted tasks | Number of tasks accepted by the executor | Counter |
| Queue depth | Number of tasks waiting in the queue at measurement time | Gauge |
| Active tasks/workers | Number of tasks or workers currently executing | Gauge |
| In-flight tasks | Accepted tasks that have not yet finished | Gauge |
| Successful tasks | Total tasks completed normally | Counter |
| Failed tasks | Total failed tasks | Counter |
| Rejected tasks | Total rejected tasks | Counter |
| Cancelled tasks | Total cancelled tasks | Counter |
| Finished executions | Tasks whose worker reached a terminal path, including observed success/failure and cancellation | Counter |
| Queue wait time | Time from submission to execution start | Histogram |
| Execution time | Time from execution start to finish | Histogram |
| End-to-end latency | Time from receiving event to producing result | Histogram |

Do not use these concepts interchangeably. A queue depth of 0 does not mean the pipeline is idle: all workers might be busy. Active workers equal to 0 does not mean there is no work: a queue might be waiting because the executor has not started or is paused.

## 3. Queue Depth, Active, and In-Flight

Suppose an executor has 8 workers and a queue holding 120 tasks:

- Queue depth: 120.
- Active workers: at most 8, depending on how many workers are running.
- In-flight estimate: queue depth plus active workers, here at most roughly 128.
- Completed tasks: total tasks finished since the executor started.
- Rejected tasks: number of times tasks were refused because the queue/pool reached its limit or the executor shut down.

~~~mermaid
flowchart LR
    S["Task submitted"] --> Q["Queued tasks"]
    Q --> A["Active tasks"]
    A --> C["Completed"]
    A --> F["Failed"]
    S --> R["Rejected"]
    Q --> X["Cancelled or removed"]
~~~

For a simple executor with no cancelled or removed tasks from the queue, you can estimate:

\[
InFlight \approx QueueDepth + ActiveTasks
\]

This is typically an approximate snapshot because queue depth and active count are read closely in time rather than as an atomic read. A task may move from queued to active between the two reads.

At the business layer, in-flight may differ from executor task count. For instance, a callback may have returned after initiating an HTTP request; the executor has no running task, yet the logical operation is not finished. Therefore, clearly define measurement boundaries.

### 3.1. Queue Depth Is Not System-Wide Backlog

A distributed pipeline may hold work in many places:
- Worker executor queues.
- Publisher buffers.
- Broker message backlogs.
- Pending processing bundles.
- Requests awaiting downstream.
- Received but uncommitted events.
- State/windows holding data awaiting triggers.

A single worker's queue depth does not represent total backlog. Measure per boundary and use metrics appropriate to each underlying system.

### 3.2. Active Tasks and Active Workers Also Differ

A worker may run CPU-bound tasks, wait on I/O, or block on a lock. Active count only reports that a worker is busy by the executor's definition; it does not tell whether the worker is doing useful work.

Pair active count with execution time, thread state, CPU utilization, and downstream latency.

## 4. Gauge, Counter, and Histogram

Metrics must use the appropriate type:

- **Gauge:** a value that can go up or down, such as queue depth, active workers, in-flight tasks, and remaining capacity.
- **Counter:** a monotonically increasing cumulative number, such as submitted, succeeded, failed, rejected, and cancelled.
- **Histogram:** a distribution of durations or sizes, such as queue wait, execution time, batch size, and end-to-end latency.

Example metric names under one naming convention:

| Metric name | Type | Meaning |
| --- | --- | --- |
| dataflow_executor_queue_depth | Gauge | Waiting tasks |
| dataflow_executor_active_workers | Gauge | Busy workers |
| dataflow_executor_in_flight_estimate | Gauge | Queue + active snapshot |
| dataflow_executor_queue_capacity | Gauge | Queue capacity |
| dataflow_executor_submitted_total | Counter | Submission count |
| dataflow_executor_succeeded_total | Counter | Tasks completed normally |
| dataflow_executor_failed_total | Counter | Failed tasks |
| dataflow_executor_cancelled_total | Counter | Observed cancellations |
| dataflow_executor_rejected_total | Counter | Rejected tasks |
| dataflow_executor_finished_total | Counter | Tasks reaching an execution terminal path |
| dataflow_executor_queue_wait_seconds | Histogram | Wait duration |
| dataflow_executor_execution_seconds | Histogram | Execution duration |

### 4.1. Why Not Use Averages Alone?

Average queue wait can hide a group of very slow requests. For example, 99% of tasks wait 2 ms while 1% wait 3 seconds; the average may still appear acceptable.

Observe p50, p90, p95, and p99 against SLAs. Histograms allow computing quantiles in the metrics backend and comparing across worker pools or stages.

### 4.2. Consistent Counter Definitions

Define whether counters overlap. One clear set of definitions:

- `succeeded_total`: tasks that completed normally.
- `failed_total`: tasks that ran and threw an error.
- `cancelled_total`: tasks cancelled through instrumented paths.
- `rejected_total`: tasks not accepted.
- `submitted_total`: all submission attempts, including rejected ones.
- `finished_total`: tasks that went through an execution terminal path; includes success, failure, and cancellations observed after a worker picked up the task.

Under this definition, failed/cancelled are separate buckets and also included in `finished_total`. Do not subtract `succeeded` from `submitted` to infer in-flight without accounting for rejected, failed, cancelled, and removed tasks. Keep semantics consistent across metrics.

## 5. Little's Law: Relating Task Count and Time

Little's Law describes the relationship between the average number of items in a stable system, average throughput, and average time in the system:

\[
L = \lambda W
\]

Where:
- \(L\): average number of work items in the system.
- \(\lambda\): throughput, number of work items completed per second.
- \(W\): average time a work item spends in the system.

Considering only the queue:

\[
L_q = \lambda W_q
\]

Where \(L_q\) is average queue depth and \(W_q\) is average wait time before execution starts.

For example, a system completes an average of 200 tasks/sec and a task waits 0.25 seconds on average. Average queue depth is approximately:

\[
L_q = 200 \times 0.25 = 50
\]

This is an average relationship under steady-state conditions; do not use a single instantaneous queue depth snapshot to deduce exact wait time.

### 5.1. When the System Is Unstable

If the arrival rate consistently exceeds the processing rate, the queue grows over time and the system is not in a steady state. Little's Law cannot predict unbounded backlog growth; in that case inspect arrival rate, service rate, capacity, and observation duration.

### 5.2. Worker Pool Utilization

With \(c\) workers and each worker having an average service rate \(\mu\), theoretical capacity is roughly:

\[
Capacity \approx c \mu
\]

If arrival rate \(\lambda\) approaches capacity, queue wait typically rises sharply. When \(\lambda\) exceeds capacity for long enough, backlog grows unless backpressure, scaling, or admission control intervenes.

High utilization is not automatically an error. A CPU-bound pool can operate efficiently at high utilization; what is concerning is when queue wait, latency, and rejections rise together.

## 6. Measuring Queue Depth in ThreadPoolExecutor

`ThreadPoolExecutor` exposes useful observation methods:

- `getQueue().size()`: number of `Runnable` tasks currently in the queue.
- `getQueue().remainingCapacity()`: remaining capacity for bounded queues.
- `getActiveCount()`: approximate number of workers currently executing tasks.
- `getPoolSize()`: current number of workers.
- `getMaximumPoolSize()`: worker limit.
- `getLargestPoolSize()`: largest number of workers ever created simultaneously.
- `getTaskCount()`: approximate total tasks ever scheduled.
- `getCompletedTaskCount()`: approximate total tasks completed.

These values are suitable for observation and diagnostics, not atomic transactional snapshots. While reading them, workers may pick up tasks, new tasks may be submitted, or the queue may change.

### 6.1. Snapshot Example

~~~java
import java.util.concurrent.ThreadPoolExecutor;

record ExecutorSnapshot(
    int poolSize,
    int activeWorkers,
    int queueDepth,
    int queueRemainingCapacity,
    int maximumPoolSize,
    long taskCountEstimate,
    long finishedTaskCountEstimate,
    long inFlightEstimate
) {}

static ExecutorSnapshot snapshot(ThreadPoolExecutor executor) {
    int queueDepth = executor.getQueue().size();
    int active = executor.getActiveCount();

    return new ExecutorSnapshot(
        executor.getPoolSize(),
        active,
        queueDepth,
        executor.getQueue().remainingCapacity(),
        executor.getMaximumPoolSize(),
        executor.getTaskCount(),
        executor.getCompletedTaskCount(),
        (long) queueDepth + active
    );
}
~~~

`inFlightEstimate` is queue depth plus active count. Keep "estimate" in the name to remind readers this is an approximation, not an exact count at every instant.

### 6.2. Bounded and Unbounded Queues

With a bounded queue, you can compute the occupancy ratio:

\[
QueueOccupancy = \frac{QueueDepth}{QueueCapacity}
\]

For example, a queue with capacity 1,000 holding 800 tasks has 80% occupancy.

With an unbounded queue, `remainingCapacity` is usually huge or has semantics unhelpful for alerting. In that case monitor queue depth, growth rate, heap usage, and wait time. `Executors.newFixedThreadPool` uses an unbounded queue by default; it can accumulate backlog and cause memory pressure.

## 7. Instrumenting Task Wait Time and Execution Time

Queue depth tells you how many; wait time and execution time tell you where tasks spend time.

- Enqueue time: when the task is submitted to the executor.
- Start time: when a worker begins running it.
- Finish time: when the task finishes.

\[
QueueWait = StartTime - EnqueueTime
\]

\[
ExecutionTime = FinishTime - StartTime
\]

Use `System.nanoTime()` to measure intervals within the same JVM. Do not use `currentTimeMillis()` for durations because wall clocks can be adjusted.

A task with high queue wait and low execution time typically indicates insufficient capacity or a burst. Low queue wait and high execution time typically indicates slow tasks, blocking I/O, or heavy CPU work.

### 7.1. Distinguishing Queue Wait from End-to-End Latency

End-to-end latency may include:
- Event ingestion time.
- Admission wait.
- Executor wait.
- Processing time.
- Downstream wait.
- Retries.
- Commit/ack.
- Waiting for output emission.

Do not add up incompatible histograms or overlapping intervals. It is best to measure end-to-end directly by correlation ID while measuring each stage separately to decompose latency.

## 8. Java 17: Executor with Queue Wait and Execution Time Metrics

The following example creates a bounded `ThreadPoolExecutor`, wraps tasks to record wait and execution times, counts submissions/rejections/failures, and reads a snapshot. Rejection policy uses `AbortPolicy` so callers observe when a task is refused.

~~~java
import java.util.Objects;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CancellationException;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.LongAdder;

final class MeasuredThreadPool extends ThreadPoolExecutor {
    private final LongAdder submitted = new LongAdder();
    private final LongAdder rejected = new LongAdder();
    private final LongAdder succeeded = new LongAdder();
    private final LongAdder failed = new LongAdder();
    private final LongAdder cancelledObserved = new LongAdder();
    private final LongAdder queueWaitNanos = new LongAdder();
    private final LongAdder executionNanos = new LongAdder();

    MeasuredThreadPool(int workers, int queueCapacity) {
        super(
            workers,
            workers,
            0L,
            TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(queueCapacity),
            Executors.defaultThreadFactory(),
            new ThreadPoolExecutor.AbortPolicy()
        );

        if (workers < 1 || queueCapacity < 1) {
            throw new IllegalArgumentException(
                "workers and queueCapacity must be positive"
            );
        }
    }

    @Override
    public void execute(Runnable command) {
        Objects.requireNonNull(command);
        submitted.increment();

        TimedTask timed = new TimedTask(
            command,
            System.nanoTime(),
            queueWaitNanos,
            executionNanos
        );

        try {
            super.execute(timed);
        } catch (RejectedExecutionException rejectedTask) {
            rejected.increment();
            throw rejectedTask;
        }
    }

    @Override
    protected void afterExecute(Runnable task, Throwable error) {
        Throwable failure = error;
        boolean wasCancelled = false;

        if (failure == null
                && task instanceof TimedTask timed
                && timed.delegate instanceof Future<?> future
                && future.isDone()) {
            try {
                future.get();
            } catch (ExecutionException executionFailure) {
                failure = executionFailure.getCause();
            } catch (CancellationException cancelled) {
                cancelledObserved.increment();
                wasCancelled = true;
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
            }
        }

        if (failure != null) {
            failed.increment();
        } else if (!wasCancelled) {
            succeeded.increment();
        }

        super.afterExecute(task, error);
    }

    Snapshot snapshotMetrics() {
        int queueDepth = getQueue().size();
        int active = getActiveCount();

        return new Snapshot(
            submitted.sum(),
            rejected.sum(),
            succeeded.sum(),
            failed.sum(),
            cancelledObserved.sum(),
            queueDepth,
            active,
            getPoolSize(),
            getMaximumPoolSize(),
            getQueue().remainingCapacity(),
            (long) queueDepth + active,
            queueWaitNanos.sum(),
            executionNanos.sum(),
            getCompletedTaskCount()
        );
    }

    record Snapshot(
        long submittedAttempts,
        long rejected,
        long succeeded,
        long failed,
        long cancelledObserved,
        int queueDepth,
        int activeWorkers,
        int poolSize,
        int maximumPoolSize,
        int queueRemainingCapacity,
        long inFlightEstimate,
        long totalQueueWaitNanos,
        long totalExecutionNanos,
        long finishedTaskCountEstimate
    ) {}

    private static final class TimedTask implements Runnable {
        private final Runnable delegate;
        private final long enqueuedAt;
        private final LongAdder queueWait;
        private final LongAdder executionTime;

        private TimedTask(
                Runnable delegate,
                long enqueuedAt,
                LongAdder queueWait,
                LongAdder executionTime) {
            this.delegate = delegate;
            this.enqueuedAt = enqueuedAt;
            this.queueWait = queueWait;
            this.executionTime = executionTime;
        }

        @Override
        public void run() {
            long startedAt = System.nanoTime();
            queueWait.add(startedAt - enqueuedAt);

            try {
                delegate.run();
            } finally {
                executionTime.add(System.nanoTime() - startedAt);
            }
        }
    }
}
~~~

Usage:

~~~java
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

class PoolExample {
    private static void process(int taskId) {
        // Replace with the actual task body.
    }

    private static void shutdown(ThreadPoolExecutor pool)
            throws InterruptedException {
        pool.shutdown();
        try {
            if (!pool.awaitTermination(30, TimeUnit.SECONDS)) {
                pool.shutdownNow();
                if (!pool.awaitTermination(5, TimeUnit.SECONDS)) {
                    throw new IllegalStateException(
                        "Executor did not terminate"
                    );
                }
            }
        } catch (InterruptedException interrupted) {
            pool.shutdownNow();
            Thread.currentThread().interrupt();
            throw interrupted;
        }
    }

    public static void main(String[] args) throws Exception {
        MeasuredThreadPool pool = new MeasuredThreadPool(4, 128);
        CountDownLatch releaseWorkers = new CountDownLatch(1);

        try {
            try {
                for (int i = 0; i < 500; i++) {
                    final int taskId = i;
                    pool.execute(() -> {
                        try {
                            releaseWorkers.await();
                            process(taskId);
                        } catch (InterruptedException interrupted) {
                            Thread.currentThread().interrupt();
                            throw new IllegalStateException(interrupted);
                        }
                    });
                }
            } catch (RejectedExecutionException overloaded) {
                System.err.println("Executor capacity reached");
            }

            MeasuredThreadPool.Snapshot metrics = pool.snapshotMetrics();
            System.out.println("queueDepth=" + metrics.queueDepth());
            System.out.println("activeWorkers=" + metrics.activeWorkers());
            System.out.println("inFlightEstimate=" + metrics.inFlightEstimate());
            System.out.println("rejected=" + metrics.rejected());
        } finally {
            releaseWorkers.countDown();
            shutdown(pool);
        }
    }
}
~~~

This is illustrative instrumentation. For production:
- Export queue depth, active workers, remaining capacity, and counters via Micrometer/Prometheus or your metrics system.
- Use histograms to record queue wait and execution time distributions; total nanoseconds in the example only gives totals/averages when paired with sample counts.
- If tasks are removed or cancelled while still queued, instrument that remove/cancel path to update the corresponding metric.
- If using `CallerRunsPolicy`, tasks may run on the caller thread without passing through `beforeExecute`/`afterExecute`; measure that case separately. The example chooses `AbortPolicy` so rejections are observable.
- Snapshots from queue size and active count are approximate; `LongAdder` also does not create atomic snapshots.
- A `Future` cancelled while still in the queue may never pass through `afterExecute`; `cancelledObserved` in the example does not represent every cancellation.
- `getCompletedTaskCount()` is renamed `finishedTaskCountEstimate` in `Snapshot` because the JDK counts tasks that finished executing, including failed tasks; it is not a success-only counter.
- `finishedTaskCountEstimate` may update after `succeeded`/`failed` because `ThreadPoolExecutor` increments the completed count after `afterExecute` returns; snapshot fields are not an atomic transaction.

## 9. Measuring Active and In-Flight at the Business Layer

Executor active count only measures workers running a `Runnable`. A logical operation can outlive a single `Runnable`:
- A callback initiates an HTTP request and returns.
- A `CompletableFuture` awaits a stage from an async client.
- A reactive subscription has demand but no currently executing callback.
- An event awaits an ack or transaction commit.

If you need to measure logical in-flight, place counters at the business boundary:

~~~java
import java.util.concurrent.atomic.LongAdder;

final class OperationMetrics {
    private final LongAdder started = new LongAdder();
    private final LongAdder succeeded = new LongAdder();
    private final LongAdder failed = new LongAdder();
    private final LongAdder inFlight = new LongAdder();

    void begin() {
        started.increment();
        inFlight.increment();
    }

    void success() {
        succeeded.increment();
        inFlight.decrement();
    }

    void failure() {
        failed.increment();
        inFlight.decrement();
    }

    long inFlightEstimate() {
        return inFlight.sum();
    }
}
~~~

This snippet illustrates a simple lifecycle. Each operation must invoke exactly one terminal method. With cancellations, timeouts, retries, or racing callbacks, ensure only one terminal branch is recorded using atomic state/a once-guard. If a retry is a new attempt of the same logical operation, separate logical operation count from attempt count.

### 9.1. Do Not Count One Task Multiple Times

If the same operation is measured at the executor, stage, HTTP client, and sink, do not sum all gauges together to get a total in-flight count. Each metric must have a clear scope:
- Executor tasks in-flight.
- HTTP requests in-flight.
- Logical pipeline events in-flight.
- Sink commits in-flight.

They may be overlapping views of the same piece of work.

## 10. Measuring ForkJoinPool and CompletableFuture

`ForkJoinPool` uses a work-stealing model, so its metrics differ from `ThreadPoolExecutor`:

| API | Meaning |
| --- | --- |
| `getPoolSize()` | Current number of workers |
| `getActiveThreadCount()` | Approximate active workers |
| `getRunningThreadCount()` | Approximate workers executing and not blocked |
| `getQueuedTaskCount()` | Approximate tasks in worker queues |
| `getQueuedSubmissionCount()` | Approximate external submissions waiting |
| `getStealCount()` | Number of tasks stolen by workers from other worker queues |

These numbers are estimates for monitoring. Do not add queued tasks and queued submissions if your system's semantics overlap or cover different scopes.

`CompletableFuture` has no standard API to query total pending futures in the JVM. Instrument at operation creation and completion points while observing the executor running the callbacks.

### 10.1. The Common Pool

You can inspect `ForkJoinPool.commonPool()`. If queue or queued submissions grow, active workers hit the limit, and completion latency rises, check:
- Are callbacks blocking?
- Are `join`/`get` called inside workers?
- Are there overly heavy CPU tasks?
- Are multiple libraries sharing the pool?
- Is there nested parallelism?

Do not infer queue depth from the number of incomplete futures. A pending future may be waiting on network, a timer, or an unscheduled stage.

## 11. Measuring SubmissionPublisher and Reactive Streams

In Reactive Streams, queue depth may reside in the buffer of a publisher or processor. Subscriber demand reflects capacity to receive more items, though demand does not necessarily equal the number of buffered items.

`SubmissionPublisher` provides approximate observations:
- `estimateMaximumLag()`: estimated maximum backlog lag across subscribers.
- `estimateMinimumDemand()`: estimated minimum demand across subscribers.
- `getNumberOfSubscribers()`: current subscriber count.
- `isClosed()`: publisher closed state.

Lag/demand values are estimates, not exact per-buffer APIs. If per-subscriber or per-stage metrics are needed, instrument the publisher/processor explicitly.

### 11.1. Queue Depth and Demand Answer Different Questions

- Queue depth: how many items are waiting to be delivered/processed?
- Demand: how many more items has the subscriber requested?
- In-flight: how many items have been delivered but have not finished processing within the application boundary?

A subscriber may request `Long.MAX_VALUE` yet still process slowly; large demand does not mean high throughput. Conversely, zero demand may mean the subscriber intentionally paused intake rather than an error.

### 11.2. Backpressure and Buffer Saturation

If a producer consistently outpaces a subscriber:
- Buffers grow.
- Lag grows.
- Producers may block if using `submit`.
- `offer` may drop according to policy.
- Memory pressure increases if buffers are unbounded.

Track lag, demand, submit duration, and drop/reject counts together. Looking at queue depth alone does not reveal whether the publisher is applying backpressure properly or silently dropping data.

## 12. Queues in Distributed Pipelines

In multi-worker systems, each worker has its own queue. A pipeline-wide metric can hide a single congested partition.

Measure across levels:
- Pipeline/job.
- Stage/operator.
- Worker or worker pool.
- Partition/key group.
- Source/sink connector.
- Subscriber or downstream endpoint.

~~~mermaid
flowchart TD
    P["Pipeline metrics"] --> S1["Stage A"]
    P --> S2["Stage B"]
    P --> S3["Stage C"]
    S1 --> W1["Worker 1<br/>queue + active"]
    S1 --> W2["Worker 2<br/>queue + active"]
    S2 --> W3["Worker 3<br/>queue + active"]
    S3 --> K["Sink backlog / latency"]
~~~

### 12.1. Sum and Max Mean Different Things

- Sum queue depth shows total observed backlog.
- Max queue depth shows the hottest worker/partition.
- p95/p99 queue wait shows tail latency.
- Per-partition lag helps spot hot keys or skewed distribution.

One worker with very high queue depth can be masked by many idle workers if you only look at averages. Dashboards should include max and distributions, not just the mean.

### 12.2. Do Not Confuse Local Queues with Broker Lag

Consumer lag in Kafka, Pub/Sub, or another broker is the volume of data not yet confirmed/read by consumers per system semantics. It differs from a worker's internal queue. An event may be:
- Waiting in the broker.
- Polled and waiting for an executor.
- Executing in a worker.
- Waiting for the sink.
- Written but not yet acked/committed.

If you measure only one boundary, you can miss backlog accumulating at another boundary.

## 13. Bounded Queues, Capacity, and Admission Control

A bounded queue protects memory and creates an explicit overload point. When full, the executor must:
- Reject the task.
- Run the task on the caller if policy allows.
- Block the producer if a dedicated mechanism exists.
- Drop tasks according to an intentional policy.

Each choice affects latency and semantics.

| Policy | Impact | What to Monitor |
| --- | --- | --- |
| Abort/reject | Caller fails fast | Rejected count, retries |
| Caller runs | Producer slows down executing the task itself | Caller execution time, request latency |
| Block submission | Applies backpressure onto producer | Submit wait time |
| Drop newest/oldest | Loses some tasks | Drop count, data loss policy |
| Unbounded queue | Few rejections, but backlog can grow unboundedly | Queue growth, heap, queue wait |

Do not pick a policy just to keep the `rejected` metric at zero. With an unbounded queue, `rejected` may stay zero while latency and memory climb until the process fails.

### 13.1. Capacity Is Not an Optimization Target

A large queue absorbs short bursts but also makes tasks wait longer. A small queue detects overload early but may reject during bursts the system could have handled if allowed to wait.

Choose capacity based on:
- Latency SLA.
- Task size and memory footprint.
- Average and burst throughput.
- Recovery time when downstream slows down.
- Retry policy and downstream load capacity.

## 14. Reading Metric Patterns to Locate Bottlenecks

| Observation | Likely Cause | Check Next |
| --- | --- | --- |
| Queue grows, active = max, CPU high | CPU-bound or too few workers | Profile CPU, check parallelism |
| Queue grows, active = max, CPU low | Workers blocked on I/O or locks | Thread dump, downstream latency |
| Queue grows, active low | Workers not scheduled, pool paused, or broken task admission | Check executor lifecycle and task state |
| Queue low, active high, execution time rising | Slow task processing | Profile stage, I/O, locks |
| Queue low, active low, source lag high | Source/consumer or admission bottleneck | Check poll, fetch, and connector |
| Queue low, active low, end-to-end latency high | Waiting on network, timers, remote futures, or stages outside executor | Distributed trace and dependency latency |
| Rejections rising | Capacity or queue full, or executor shutting down | Check queue occupancy and lifecycle |
| Average stable, p99 rising | A subset of tasks/partitions is slow | Per-key/partition histogram |
| Queue growing on one worker | Hot key or skew | Check partition distribution |
| Completed rising but output flat | Filter/drop/retry or sink semantics | Count accepted/emitted/filtered/failed |
| Active low, business in-flight high | Many operations waiting on async I/O | Monitor HTTP/database requests |

Never conclude from a single metric. For instance, `active = max` with low CPU could be blocking I/O, or workers waiting on a lock or rate limiter. Thread dumps and traces confirm which one.

## 15. What Should a Dashboard Include?

A minimal executor dashboard should display:

1. Current queue depth and capacity.
2. Queue occupancy ratio.
3. Active workers and maximum workers.
4. In-flight estimate.
5. Submission rate and completion rate.
6. Rejection/failure rate.
7. Queue wait p50/p95/p99.
8. Execution time p50/p95/p99.
9. End-to-end latency.
10. CPU, heap, and GC.
11. Downstream requests in-flight and latency.

~~~mermaid
flowchart TD
    Q["Queue depth / occupancy"] --> D["Executor saturation"]
    A["Active workers"] --> D
    W["Queue wait p95/p99"] --> L["Latency"]
    E["Execution time"] --> L
    R["Reject / fail rate"] --> O["Overload signal"]
    D --> O
    L --> O
~~~

For distributed pipelines, add source backlog/lag, shuffle bytes, worker count, per-stage throughput, and sink throttling.

### 15.1. Alert on Trends and Sustained Duration

Useful alerts typically combine:
- High queue occupancy over a sustained window.
- Continuously increasing queue depth.
- Queue wait p95/p99 exceeding SLA.
- Rejection rate > 0 or abnormally rising.
- Completion rate trailing arrival rate over an extended period.
- Increasing source lag.
- Active worker saturation alongside rising latency.

Short bursts can be absorbed normally. Alerting whenever queue depth is non-zero generates noise. Use time windows, rates, and durations to detect sustained bottlenecks.

## 16. Tracing and Correlation

Metrics show magnitude and trends; traces show which stages a specific event traversed and where it waited.

Propagate correlation/trace IDs throughout:
- Source receive.
- Queue enqueue.
- Worker start.
- Transform execution.
- Async request start/end.
- Sink write.
- Ack/commit.

You can record queue wait and execution time as spans/events or attributes. Do not put event ID, user ID, or very high-cardinality keys into metric labels; they belong in controlled traces/logs.

### 16.1. Avoid High-Cardinality Labels

Metric labels should use stable dimensions:
- service.
- pipeline.
- stage.
- executor pool.
- region.
- worker class.

Avoid labels by `taskId`, `orderId`, `customerId`, or `traceId`. Every new value can create another time series, increasing monitoring memory usage and hurting query performance.

## 17. Testing Instrumentation and Metrics

Metrics can be wrong too. Test that:
- Successful submission increments `submitted`.
- Queue depth increases while tasks wait for workers.
- Active count increases when tasks start.
- Queue depth decreases when workers pick up tasks.
- Completed/failure counters increment on the right terminal outcomes.
- Rejection counter increments when the queue is full.
- Cancellations are recorded according to semantics.
- Queue wait and execution durations are non-negative.
- Snapshots may fluctuate slightly and must not be asserted as atomic invariants.
- Shutdown does not leave queued tasks abandoned while metrics report pending forever.

### 17.1. Controlled Executor

Use a `CountDownLatch` to hold the first task running, submit additional tasks to fill the queue, then read a snapshot. After releasing the latch, verify queue depth drops and completed count increases.

Do not use `Thread.sleep` to guess when tasks entered the queue. Use latches, barriers, or test hooks to control state.

### 17.2. Load Tests

Load tests should vary:
- Arrival rate.
- Task duration.
- Worker count.
- Queue capacity.
- Downstream latency.
- Error/retry rates.
- Key distribution.

Observe when queues begin growing, when p95 wait breaches SLA, and when rejections appear. These observations establish capacity and admission policy baselines.

## 18. Common Observability Mistakes

| Mistake | Why It Is Wrong | Fix |
| --- | --- | --- |
| Measuring only queue depth | Misses blocked or slow workers | Measure active, wait, and execution |
| Treating queue + active as an exact number | Snapshots are non-atomic | Label it an estimate |
| Unbounded queue with alerts only on rejects | Rejects may never appear before memory pressure | Alert on queue growth, wait, and heap |
| Counting submissions as accepted | Tasks may be rejected | Separate attempts, accepted, and rejected |
| `In-flight = submitted - completed` | Ignores rejects, failures, cancels, and removals | Define the full lifecycle |
| Counting logical events alongside executor tasks | One operation may spawn multiple tasks | Separate metric scopes |
| Watching only averages | Hides tail latency and hot partitions | Use histograms and per-stage/per-partition metrics |
| Summing queues across all layers | May count the same event multiple times | Define clear boundaries and ownership |
| Alerting whenever queue != 0 | Short bursts trigger alerts | Use duration, rate, and SLA |
| Putting `taskId` in metric labels | Creates high cardinality | Use traces/logs for granular IDs |
| Treating low CPU as an idle pool | Workers may be blocked | Check thread dumps and downstream traces |
| Not updating in-flight on cancel | Queued tasks may be removed before running | Instrument cancellation/removal paths |

## 19. Practical Exercise

An order-event processing service has:
- 8 I/O workers.
- Queue capacity 500.
- A CPU stage using 4 workers.
- Each event calls an external API then writes to a database.
- Average arrival rate is 300 events/sec.
- When the API slows down, the I/O queue grows rapidly and p95 latency breaches SLA.

Perform the following:

1. Identify the gauges, counters, and histograms to collect.
2. Define queue depth, active tasks, and in-flight at both executor and logical-event levels.
3. Explain why a queue depth of 0 does not prove the service has no bottleneck.
4. Compute queue occupancy when the queue holds 375 tasks.
5. Use Little's Law to estimate average queue wait if average queue depth is 150 and throughput is 300 tasks/sec.
6. Distinguish active workers = 8 with high CPU from active workers = 8 with low CPU.
7. Propose separate metrics for API in-flight, API latency, and database write latency.
8. Determine when a bounded queue should reject and when backpressure should be applied to the producer.
9. Design alerts for queue growth, p95 wait, rejections, and source lag.
10. Describe a test using `CountDownLatch` to verify queue depth and active count.
11. Explain why in-flight cannot be accurately derived as `submitted - completed` without accounting for rejected/cancelled tasks.
12. Propose a dashboard separating bottlenecks in the I/O executor, CPU stage, and sink.

### Reference Notes

- Queue occupancy = 375 / 500 = 75%.
- By Little's Law, \(W_q = L_q / \lambda = 150 / 300 = 0.5\) seconds, assuming averages belong to the same boundary and the system is stable.
- Active 8 with high CPU suggests CPU work or worker capacity limits; active 8 with low CPU suggests blocking I/O/locks or waiting on downstream.
- Logical event in-flight must be tracked from receipt to terminal outcome, not equated with running `Runnable`s.
- Rejected/cancelled/removed tasks must be tracked separately in lifecycle counters.
- Alerts need sustained duration and correlation to latency/SLA rather than single queue snapshots.
- `CountDownLatch` holds the first worker so subsequent tasks remain observable in the queue.

## 20. Key Takeaways

- Queue depth is waiting tasks; active tasks are currently executing tasks; in-flight generally includes both, though boundaries must be defined.
- `ThreadPoolExecutor` queue depth and active count are approximate snapshots, not atomic transactions.
- Use gauges for queue/active/in-flight, counters for submitted/completed/failed/rejected, and histograms for wait/execution/latency.
- Queue wait time distinguishes tasks waiting long from tasks executing long.
- Little's Law links average work count, throughput, and time in the system when stable.
- Bounded queues protect memory and establish clear overload points; unbounded queues can accumulate backlog.
- `ForkJoinPool`, `CompletableFuture`, and `SubmissionPublisher` have distinct metrics; do not infer pending futures from queue depth.
- Local queues differ from broker lag, async requests in-flight, and state/window backlogs.
- Observe per-stage/per-worker/per-partition metrics to catch hot keys and bottlenecks.
- Dashboards need queues, active counts, throughput, wait, execution, rejections, source lag, and downstream latency.
- Alerts should rely on sustained trends and SLAs rather than firing whenever a queue is non-zero.
- Metrics must define clear lifecycle, scope, and cardinality to avoid double counting or skewing interpretation.

When diagnosing a dataflow pipeline, answer three questions: **where is work waiting, what are workers doing, and how long does each task spend at each boundary**. Consistently measured queue depth, active/in-flight counts, queue wait, and execution time pinpoint the right bottleneck and guide appropriate remediation.
