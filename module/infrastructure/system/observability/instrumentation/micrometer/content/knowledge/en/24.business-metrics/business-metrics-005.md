# Measuring Queue Depth, In-Flight Tasks, and Wait Time Separately from Processing Time

A queue-processing worker needs to answer at least four questions: how many tasks are currently waiting, how many tasks are currently being processed, how long did each task wait before being picked up, and how long did the worker take to process it after starting. These four quantities describe different states and must be instrumented separately.

Micrometer provides Gauge to observe queue depth and active task count, Timer to record wait time and processing time, and Counter to count received, completed, failed, or rejected tasks. When these measurements are properly separated, dashboards can reveal whether workers lack consumption capacity, are processing slowly, or are bottlenecked in the waiting stage.

This lesson belongs to module OBSERVABILITY_INSTRUMENTATION_MICROMETER. This module teaches how to use Micrometer to instrument Java applications with counters, gauges, timers, distribution summaries, and controlled labels; integrate Spring Boot, export metrics to monitoring systems, control cardinality, test instrumentation, and interpret operational measurements.

## Learning objectives

After this lesson, you will be able to:

- Distinguish queue depth, in-flight tasks, queue wait time, and processing time.
- Choose Gauge for current values and Timer for per-task durations.
- Record enqueue timestamps with a monotonic clock to calculate wait time.
- Measure processing time separately after the worker begins executing the task.
- Track completed, failed, and rejected tasks with Counters.
- Design low-cardinality tags for queues and workers.
- Test meters using SimpleMeterRegistry.
- Interpret queue depth, in-flight count, and the two duration distributions to find bottlenecks.

## 1. Four quantities to measure separately

Consider a worker taking tasks from a queue and processing them. Each task goes through two main stages:

1. The task is placed in the queue and waits until a worker picks it up.
2. The worker starts processing and continues until completion or failure.

Beyond duration, at any point in time there are two counts to observe: the number of tasks sitting in the queue and the number of tasks currently being processed.

| Quantity | Question | Suitable meter | Meaning |
| --- | --- | --- | --- |
| Queue depth | How many tasks are currently waiting? | Gauge | Current number of elements in the queue |
| In-flight tasks | How many tasks are currently running? | Gauge | Number of tasks picked up by workers and not yet finished |
| Queue wait time | How long did a task wait before processing? | Timer | Time from enqueue until the worker starts processing |
| Processing time | How long did the worker take to process the task? | Timer | Time from start of processing until completion |

You can add Counters to track task flow:

- `worker.tasks.submitted`: number of tasks successfully put into the queue.
- `worker.tasks.rejected`: number of tasks rejected due to a full queue or rejection policy.
- `worker.tasks.completed`: number of completed tasks.
- `worker.tasks.failed`: number of tasks whose processing failed.

Queue depth and in-flight count are current values that can rise or fall, so use Gauge. Counter fits cumulative event totals. Timer records multiple duration samples and provides count, total time, mean, max, histograms, or percentiles depending on configuration.

## 2. Task lifecycle and measurement start/end points

Clearly define the timing milestones before writing instrumentation:

~~~mermaid
sequenceDiagram
    participant P as Producer
    participant Q as Queue
    participant W as Worker
    participant M as Micrometer

    P->>Q: Enqueue task
    Note over P,Q: Save enqueue timestamp
    M->>M: Queue depth increases
    W->>Q: Take task
    Note over W: Start queue wait sample
    M->>M: Record queue wait Timer
    M->>M: In-flight Gauge increases
    Note over W: Start processing Timer
    W->>W: Process task
    W->>M: Record completed or failed
    M->>M: Stop processing Timer
    M->>M: In-flight Gauge decreases
~~~

The two Timers have different boundaries:

- Queue wait starts when the task is accepted into the queue and ends when the worker has taken the task to begin processing.
- Processing starts right before invoking processing logic and ends after that logic completes or throws an exception.

Do not time the entire worker loop with a single processing Timer. If the Timer includes the `queue.take()` call, it will include the time the thread sat waiting while the queue was empty. That inflates processing time and no longer reflects task processing duration.

## 3. Queue depth is a Gauge

Queue depth tells how many elements are currently waiting in the queue. This is the value at the moment the registry samples it, not the total number of tasks ever submitted.

With a `BlockingQueue`, you can register a Gauge directly:

~~~java
import java.util.concurrent.BlockingQueue;

import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;

public final class QueueMetrics {

    private final BlockingQueue<?> queue;

    public QueueMetrics(
            MeterRegistry registry,
            BlockingQueue<?> queue,
            String queueName
    ) {
        this.queue = queue;

        Gauge.builder("worker.queue.depth", queue, q -> q.size())
                .description("Number of tasks currently waiting in the queue")
                .tag("queue", queueName)
                .register(registry);
    }
}
~~~

The Gauge reads `queue.size()` when the registry samples it. There is no need to call increment or decrement for this Gauge; the value is read from the observed queue object.

### Keep a strong reference to the observed object

Micrometer Gauges typically hold a weak reference to the observed object. If the queue is only a local variable with no strong references remaining, the Gauge may fail to read the intended value after the object is garbage-collected.

The example above keeps the queue in `this.queue`, so the queue stays alive alongside the QueueMetrics lifecycle. Similarly, if using an AtomicInteger as the Gauge source, keep the AtomicInteger in a component field.

Queue depth and in-flight are scraped independently, not as a transactional snapshot. In the brief instant between `take()` removing an element and the worker incrementing in-flight, a scrape might see both Gauges lower than the logical state immediately afterward. This is a property of concurrent state measurements; do not treat these two Gauges as an atomic inventory check.

### Watch out for the cost of size()

The complexity and accuracy of `size()` depend on the queue implementation. For some queues, this operation can be expensive or only reflect an approximate snapshot with multiple concurrent producers/consumers. Avoid calling an O(n) calculation on every scrape if the queue can grow very large.

If the queue does not provide a cheap and reliable size, you can maintain an AtomicInteger for queue depth. Increment after a successful enqueue and decrement exactly once upon a successful dequeue or removal. Updates must stay in the same operational path as the queue to avoid miscounting on failed enqueues, concurrent dequeues, or cancellations.

Queue depth should not use a Counter because the number of waiting items decreases when workers take tasks. Counters only increase and cannot represent current state.

## 4. In-flight tasks is a Gauge

In-flight tasks is the number of tasks workers have picked up and are actively processing. This value increments when a worker starts processing and decrements when processing finishes, even if an exception is thrown.

Use an AtomicInteger to share the count across worker threads:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;

public final class InFlightMetrics {

    private final AtomicInteger inFlight = new AtomicInteger();

    public InFlightMetrics(MeterRegistry registry, String queueName) {
        Gauge.builder(
                "worker.tasks.inflight",
                inFlight,
                AtomicInteger::get
        )
        .description("Number of tasks currently being processed")
        .tag("queue", queueName)
        .register(registry);
    }

    public void taskStarted() {
        inFlight.incrementAndGet();
    }

    public void taskFinished() {
        inFlight.decrementAndGet();
    }
}
~~~

The AtomicInteger object is kept in a field so the Gauge always has a data source. When multiple threads process the same queue, all must update the same in-flight counter for that queue. If each worker has its own AtomicInteger, the metric reflects tasks per worker; choose the tag scope and counter scope according to the question to be answered.

Always place the decrement of in-flight in a `finally` block. If you only decrement after successful processing, an exception can leave the active task count stuck high forever and make the Gauge report false values.

## 5. Measure queue wait time with a monotonic clock

Queue wait time is the duration from when a producer puts a task into the queue until a worker begins processing it. Store the enqueue timestamp with the task so the worker can calculate the duration when taking it out.

Within the same JVM, use `System.nanoTime()` to measure elapsed intervals:

~~~java
import java.util.concurrent.TimeUnit;

import io.micrometer.core.instrument.Timer;

public record QueuedTask<T>(
        T payload,
        long enqueuedAtNanos
) {
    public static <T> QueuedTask<T> create(T payload) {
        return new QueuedTask<>(payload, System.nanoTime());
    }

    public void recordQueueWait(Timer queueWaitTimer) {
        long waitNanos = System.nanoTime() - enqueuedAtNanos;
        queueWaitTimer.record(waitNanos, TimeUnit.NANOSECONDS);
    }
}
~~~

`System.nanoTime()` is a monotonic clock meant for measuring elapsed intervals. Its raw value is not a wall-clock timestamp and has no meaning compared to `Instant.now()`. Only take the difference between two nanoTime readings within the same process.

Do not use `System.currentTimeMillis()` or `Instant.now()` as the primary clock for internal duration calculations when nanoTime is usable. Wall clocks can be adjusted by NTP or OS operations, making durations negative or jump unexpectedly.

### Record queue wait upon dequeue

When the worker acquires a task, compute wait time before starting processing:

~~~java
QueuedTask<Task> item = queue.take();

long startedAt = System.nanoTime();
long waitNanos = startedAt - item.enqueuedAtNanos();

queueWaitTimer.record(waitNanos, TimeUnit.NANOSECONDS);
~~~

`startedAt` is captured right after `take()` returns. Thus, the measured time includes the time the task sat in the queue plus the brief scheduling delay until the worker begins execution. This is a practical definition of queue wait time.

Only record queue wait samples for tasks actually picked up by a worker. If enqueue is rejected, increment the rejected counter. If a task is cancelled while still in the queue, record cancellation with a separate Counter if analysis is needed; do not create a synthetic queue wait sample for a task that was never processed.

## 6. Measure processing time with a separate Timer

Processing time includes only the execution time of the processing logic. You can use Timer.Sample to start and stop the measurement in a `try/finally` block:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

Timer.Sample sample = Timer.start(registry);

try {
    processor.process(task);
} finally {
    sample.stop(processingTimer);
}
~~~

This ensures the Timer records whether the method exits normally or throws an exception. To distinguish success and failure, you can use two Timers with fixed outcome tags or one shared Timer combined with a failure Counter.

Example splitting by outcome:

~~~java
Timer processingSuccess = Timer.builder("worker.task.processing")
        .tag("queue", "invoice")
        .tag("outcome", "success")
        .register(registry);

Timer processingFailure = Timer.builder("worker.task.processing")
        .tag("queue", "invoice")
        .tag("outcome", "failure")
        .register(registry);

Timer.Sample sample = Timer.start(registry);
Timer resultTimer = processingSuccess;

try {
    processor.process(task);
} catch (RuntimeException ex) {
    resultTimer = processingFailure;
    throw ex;
} finally {
    sample.stop(resultTimer);
}
~~~

The `outcome` tag has only two fixed values so cardinality stays controlled. For systems with many exception types, do not use exception messages as tags. You can use the exception class if the set of classes is bounded or normalized into error groups.

If analyzing processing time by outcome is unnecessary, a single shared Timer is simpler. You can keep a separate Counter to count failed tasks.

## 7. Combine queue, in-flight, and Timers in one worker

The following example illustrates a worker using a BlockingQueue. All consumer threads call `runOne()` on the same worker object to share the in-flight Gauge. The code is abbreviated to focus on measurement boundaries:

~~~java
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Consumer;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

public final class InstrumentedWorker<T> {

    private final BlockingQueue<QueuedTask<T>> queue;
    private final AtomicInteger inFlight = new AtomicInteger();

    private final Timer queueWait;
    private final Timer processing;
    private final Counter submitted;
    private final Counter rejected;
    private final Counter completed;
    private final Counter failed;
    private final MeterRegistry registry;

    public InstrumentedWorker(
            MeterRegistry registry,
            BlockingQueue<QueuedTask<T>> queue,
            String queueName
    ) {
        this.registry = registry;
        this.queue = queue;

        Gauge.builder("worker.queue.depth", queue, q -> q.size())
                .description("Number of tasks currently waiting")
                .tag("queue", queueName)
                .register(registry);

        Gauge.builder(
                "worker.tasks.inflight",
                inFlight,
                AtomicInteger::get
        )
        .description("Number of tasks currently being processed")
        .tag("queue", queueName)
        .register(registry);

        this.queueWait = Timer.builder("worker.queue.wait")
                .description("Time tasks spend waiting in the queue")
                .tag("queue", queueName)
                .register(registry);

        this.processing = Timer.builder("worker.task.processing")
                .description("Task processing duration")
                .tag("queue", queueName)
                .register(registry);

        this.submitted = registry.counter(
                "worker.tasks.submitted", "queue", queueName);
        this.rejected = registry.counter(
                "worker.tasks.rejected", "queue", queueName);
        this.completed = registry.counter(
                "worker.tasks.completed", "queue", queueName);
        this.failed = registry.counter(
                "worker.tasks.failed", "queue", queueName);
    }

    public boolean submit(T payload) {
        QueuedTask<T> item = QueuedTask.create(payload);

        if (queue.offer(item)) {
            submitted.increment();
            return true;
        }

        rejected.increment();
        return false;
    }

    public void runOne(Consumer<T> processor)
            throws InterruptedException {

        QueuedTask<T> item = queue.take();

        long startedAt = System.nanoTime();
        queueWait.record(
                startedAt - item.enqueuedAtNanos(),
                TimeUnit.NANOSECONDS
        );

        inFlight.incrementAndGet();
        Timer.Sample sample = Timer.start(registry);

        try {
            processor.accept(item.payload());
            completed.increment();
        } catch (RuntimeException ex) {
            failed.increment();
            throw ex;
        } finally {
            sample.stop(processing);
            inFlight.decrementAndGet();
        }
    }
}
~~~

Record carrying the enqueue timestamp:

~~~java
public record QueuedTask<T>(
        T payload,
        long enqueuedAtNanos
) {
    public static <T> QueuedTask<T> create(T payload) {
        return new QueuedTask<>(payload, System.nanoTime());
    }
}
~~~

Key points in this example:

- Queue depth is read from the BlockingQueue itself.
- In-flight uses AtomicInteger and is updated on every processing exit path.
- Queue wait is recorded right after dequeuing the task.
- The processing Timer starts after queue wait has been recorded.
- The processing Timer stops in finally so runs throwing RuntimeException are included.
- Submitted increments only when the queue accepts the task.
- Rejected increments when offer returns false.
- Completed and failed reflect processing outcomes.
- The queue tag is a fixed value, containing no task IDs.

The example assumes `processor` throws RuntimeException for business/processing errors. If the application needs to handle checked exceptions, you can define a custom functional interface for the processor while keeping the `try/catch/finally` structure. If the worker retries tasks, decide whether Timers measure per attempt or the entire task lifecycle; do not mix the two semantics into a single metric.

## 8. Long-running tasks and LongTaskTimer

The in-flight Gauge answers how many tasks are currently processing. A standard Timer only records a sample when the task finishes, so dashboards do not yet see how long a still-running task has been executing.

If you need visibility into active long-running tasks, Micrometer offers LongTaskTimer. LongTaskTimer tracks the number of active tasks and their elapsed active time before completion. You can start a sample when the worker receives a task and stop it when the task ends.

~~~java
import io.micrometer.core.instrument.LongTaskTimer;

LongTaskTimer activeTaskTimer = LongTaskTimer
        .builder("worker.task.active")
        .tag("queue", "invoice")
        .register(registry);

LongTaskTimer.Sample activeSample = activeTaskTimer.start();

try {
    processor.process(task);
} finally {
    activeSample.stop();
}
~~~

LongTaskTimer adds visibility into long-running in-progress work. It does not replace the processing Timer if you still need the duration distribution of completed tasks. Nor is there a need to create a LongTaskTimer for every short task if the in-flight Gauge and regular Timer already answer all operational questions.

## 9. Tags and cardinality for queue metrics

A small tag set helps compare queues or worker pools:

| Tag | Suitable values | Avoid |
| --- | --- | --- |
| `queue` | invoice, email, image | Arbitrary user-created queue names |
| `worker` | import, notification, thumbnail | Rapidly changing thread IDs or worker instance IDs |
| `outcome` | success, failure, timeout | Exception messages |
| `priority` | low, normal, high | Unbounded free-form priority values |

Do not put task IDs, message IDs, user IDs, order IDs, or payloads into tags. Those IDs belong in logs or trace contexts, not metric dimensions.

If multiple instances consume the same queue, Resource attributes or instance tags can distinguish data sources depending on the backend. However, standardize the instance identification model at the registry/exporter level and avoid repeating unnecessary dimensions.

### Configure histograms for wait and processing time

A low mean queue wait does not guarantee every task is processed quickly. A few tasks may wait a very long time while most are picked up immediately. Histograms or percentiles help inspect the tail of the distribution.

Example configuring SLO boundaries:

~~~java
Timer queueWait = Timer.builder("worker.queue.wait")
        .tag("queue", "invoice")
        .serviceLevelObjectives(
                Duration.ofMillis(50),
                Duration.ofMillis(250),
                Duration.ofSeconds(1),
                Duration.ofSeconds(5)
        )
        .register(registry);
~~~

Choose thresholds based on business requirements. An email-sending queue might tolerate waiting several seconds, whereas a transaction-processing queue might need tighter thresholds. Histograms increase the number of time series across buckets and tag combinations, so enable them only for queues requiring distribution analysis.

## 10. Test with SimpleMeterRegistry

SimpleMeterRegistry is suited for checking Gauges and Timers in memory without a backend. The test below demonstrates keeping the four quantities separate:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.concurrent.LinkedBlockingQueue;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class WorkerQueueMetricsTest {

    @Test
    void recordsQueueDepthInflightAndSeparateDurations() {
        var registry = new SimpleMeterRegistry();
        var queue = new LinkedBlockingQueue<String>();
        var inFlight = new AtomicInteger();

        Gauge.builder("worker.queue.depth", queue, q -> q.size())
                .register(registry);

        Gauge.builder(
                "worker.tasks.inflight",
                inFlight,
                AtomicInteger::get
        ).register(registry);

        Timer queueWait = registry.timer("worker.queue.wait");
        Timer processing = registry.timer("worker.task.processing");

        queue.add("task-1");
        inFlight.set(2);

        queueWait.record(120, TimeUnit.MILLISECONDS);
        processing.record(45, TimeUnit.MILLISECONDS);

        assertThat(registry.get("worker.queue.depth")
                .gauge().value()).isEqualTo(1.0);

        assertThat(registry.get("worker.tasks.inflight")
                .gauge().value()).isEqualTo(2.0);

        assertThat(queueWait.count()).isEqualTo(1L);
        assertThat(queueWait.totalTime(TimeUnit.MILLISECONDS))
                .isEqualTo(120.0);

        assertThat(processing.count()).isEqualTo(1L);
        assertThat(processing.totalTime(TimeUnit.MILLISECONDS))
                .isEqualTo(45.0);
    }
}
~~~

The test uses fixed durations to verify that the two Timers are not mixed up. In tests for a real worker, call submit, run a consumer, and verify queue depth drops after dequeue, in-flight rises while the processor is running, and then drops when the processor finishes.

You can use CountDownLatch to hold the processor in a running state while the test reads Gauges. Avoid long sleeps because tests become slow and dependent on thread scheduling.

### Additional cases to test

- Empty queue: queue depth is 0.
- Successful enqueue: submitted increments and queue depth increases.
- Full queue: rejected increments, no queue wait recorded for the rejected task.
- Worker dequeue: queue depth decreases and queue wait records one sample.
- Processor succeeds: completed increments, processing Timer records one sample, in-flight returns to 0.
- Processor throws exception: failed increments, processing Timer still records, and in-flight returns to 0.
- Multiple workers running in parallel: in-flight reflects the total tasks active in the chosen scope.
- Task cancelled before dequeue: queue depth decreases and cancellation is recorded per policy.
- Retries: verify whether metrics record per attempt or across the entire task lifecycle.

## 11. Interpret metrics to locate bottlenecks

Do not look at queue depth in isolation. Combining queue depth, in-flight, queue wait, and processing time gives a much clearer picture.

| Observation | Possible interpretation | What to check |
| --- | --- | --- |
| Queue depth rising steadily, in-flight near worker limit | Producer rate exceeds consumer capacity | Scale consumers with control, optimize processing, or apply backpressure |
| Queue depth high, in-flight low | Workers are not picking up work, paused, or insufficient active consumers | Check thread pools, worker health, locks, and dependencies |
| Queue wait rising, processing time stable | Tasks wait longer before being processed | Check worker count, scheduling, and enqueue rate |
| Processing time rising, queue wait also rising | Slow worker processing causes backlog buildup | Check CPU, GC, database, and dependent services |
| Queue depth low but queue wait p95 high | Short bursts or variable wait times missed by Gauge snapshots | Check queue wait histogram over time windows |
| In-flight high but processing time low | Many concurrent fast tasks | Check concurrency limits and incoming load |
| Rejected increasing | Queue full or rejection policy active | Check capacity, producer rate, and backpressure |
| Failed increasing alongside processing time | Dependency errors or prolonged failing processing | Analyze exception classes, retries, and dependency latency |

Queue depth is a snapshot at scrape time. A queue can spike and drain between two scrapes; the queue wait Timer still retains wait-time samples of tasks that were dequeued. Therefore, combining Gauges and Timers reveals both current state and historical wait experience.

### PromQL examples

When using Prometheus with histograms enabled for Timers, you can query p95 queue wait:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, queue) (
    rate(worker_queue_wait_seconds_bucket[5m])
  )
)
~~~

P95 processing time:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, queue) (
    rate(worker_task_processing_seconds_bucket[5m])
  )
)
~~~

Current queue depth:

~~~promql
worker_queue_depth
~~~

Active tasks being processed:

~~~promql
worker_tasks_inflight
~~~

Task completion rate:

~~~promql
sum by (queue) (
  rate(worker_tasks_completed_total[5m])
)
~~~

Series names follow the Prometheus registry NamingConvention. Verify actual names at the scrape endpoint before putting queries into dashboards. If histograms are not enabled, p95 cannot be computed from count and sum series alone.

## 12. Distinguish queue wait, processing, and end-to-end time

For a task passing through a single queue and single processing step, end-to-end time can be approximated as:

`end-to-end = queue wait + processing time`

However, you cannot add percentiles of two distributions to obtain an end-to-end percentile. For instance, p95 queue wait plus p95 processing does not necessarily equal the p95 total duration of individual tasks. If end-to-end latency is required, measure it directly from acceptance to completion with a third Timer.

With retries, a task can go through multiple queue wait and processing cycles. Decide clearly:

- Queue wait and processing are recorded per attempt.
- End-to-end time is recorded once for the entire task lifecycle.
- Retry count is recorded with a Counter or an appropriate quantity.

Do not add per-attempt Timers together and call that total task time if there are backoffs, queue transfers, or waits between attempts.

### Same-JVM queues vs. distributed message brokers

Examples using `System.nanoTime()` are valid only when enqueue and dequeue happen in the same JVM. A nanoTime value cannot be passed from a producer process to a consumer process for comparison.

With Kafka, RabbitMQ, or distributed brokers:

- Use broker-provided timestamps or normalized event timestamps to estimate message age.
- Check clock synchronization and clock skew between producer and consumer.
- Prefer broker lag/consumer lag metrics when they already reflect system semantics accurately.
- Use tracing context to analyze multi-service journeys.
- Measure local processing time at the consumer with nanoTime as usual.

Do not subtract two nanoTime values obtained from two different JVMs.

## 13. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using Counter for queue depth | Cannot represent shrinking item count | Use Gauge |
| Wrapping both queue.take() and processing in one Timer | Processing time includes time thread spent waiting on an empty queue | Separate queue wait and processing Timers |
| Recording queue wait when producer enqueues | Measures item creation time, not actual wait time | Save enqueue timestamp and record upon dequeue |
| Using currentTimeMillis for internal durations | Clock adjustments can corrupt durations | Use System.nanoTime |
| Using nanoTime across two JVMs | The two readings do not share an origin | Use broker timestamps or distributed telemetry |
| Not decrementing in-flight in finally | Exceptions leave Gauge stuck at a high value | Decrement in finally |
| Gauge holding temporary objects | Weak reference may lose the data source | Keep queue or AtomicInteger in a field |
| Calling expensive queue.size() on large queues | Scrapes add load to the application | Check implementation or maintain a safe depth counter |
| Using task ID as a tag | Cardinality grows with task volume | Use bounded queue/worker/outcome tags |
| Counting retried tasks with unclear semantics | Counts and latencies become hard to interpret | Separate attempt-level and task-level |
| Looking only at queue depth | Misses wait times and processing speeds | Combine Gauge, Timer, and Counter |
| Adding p95 queue wait and p95 processing | Produces inaccurate end-to-end estimate | Measure end-to-end Timer directly if needed |

## 14. Implementation checklist

Before shipping worker metrics to production, verify:

1. Does queue depth reflect waiting tasks at sample time?
2. Does the in-flight Gauge increment on start and decrement in finally?
3. Does queue wait start at enqueue and end when the worker begins processing?
4. Does the processing Timer exclude empty-queue idle time and polling wait?
5. Do internal timestamps use nanoTime within the same JVM?
6. Is queue size cost acceptable for the queue implementation?
7. Do rejected enqueues, cancelled tasks, and retries have clear, separate semantics?
8. Do queue, worker, and outcome tags have bounded value sets?
9. Are histograms or SLO boundaries aligned with business needs?
10. Have tests verified success, failure, and concurrency paths?

## Conclusion

Queue depth and in-flight tasks are two Gauges describing current state; queue wait time and processing time are two Timers describing two distinct stages of the task lifecycle. Counters add counts for submissions, rejections, completions, and failures. Separating these measurements helps distinguish backlog due to insufficient consumer capacity from slow processing inside workers.

Store enqueue timestamps with nanoTime when queue and worker run in the same JVM, record queue wait immediately upon dequeue, and wrap only the processing logic with the processing Timer. Keep strong references to Gauge sources, decrement in-flight in finally, normalize tags, and test concurrent states. When total journey duration is needed, measure end-to-end directly instead of adding percentiles from the two component Timers.
