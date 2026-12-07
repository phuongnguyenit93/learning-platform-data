# Measuring ExecutorService Tasks with the Right Binder

`ExecutorService` manages asynchronous task execution across worker threads. To observe pool health and task execution duration, Micrometer provides `ExecutorServiceMetrics`. The `ExecutorServiceMetrics.monitor(...)` API registers meters appropriate for the executor implementation and returns a wrapped executor to measure task execution time.

For `ThreadPoolExecutor`, the binder can provide measurements such as active threads, pool size, queued tasks, completed tasks, and execution duration. For an implementation exposed only through the `ExecutorService` interface without pool details, internal metrics such as queue size or active threads may be unavailable. Therefore, choose a binder suited to the concrete executor type and retain the executor returned by `monitor(...)` so tasks are submitted through the instrumented layer.

## 1. What should be observed on an ExecutorService?

An executor has several distinct operational aspects. Measuring only the total number of completed tasks is not enough to tell whether a pool is overloaded.

| Aspect | Metrics to observe | Operational question |
| --- | --- | --- |
| Worker utilization | Active threads and pool size | How many workers is the pool using? |
| Queue | Queued tasks and remaining queue capacity | Are tasks piling up before being run? |
| Throughput | Completed tasks | How many tasks is the pool processing? |
| Execution duration | Timer for task execution | How long does a task typically run? |
| Pool limits | Core size and maximum size | Is the pool hitting its configured limits? |
| Task rejections | Rejection count | Is the system submitting more tasks than it can accept? |

These measurements have different meanings. `active` is the state at read time; `completed` is the number of finished tasks; `queued` is the number of tasks waiting for a worker. They should not be treated as interchangeable representations.

## 2. ExecutorServiceMetrics is the right binder for executors

Micrometer provides the `ExecutorServiceMetrics` class in the `io.micrometer.core.instrument.binder.jvm` package. This class can monitor an executor and provide a wrapper to record task execution duration.

Commonly used API:

```java
ExecutorService monitored = ExecutorServiceMetrics.monitor(
        registry,
        executor,
        "order-worker",
        Tags.of("component", "order-processing")
);
```

Parameters include:

- `registry`: the registry receiving the meters.
- `executor`: the actual executor the application wants to observe.
- `executorName`: a stable name to distinguish the pool.
- `tags`: additional low-cardinality tags.

The return value is the executor that the application must use after instrumentation. If you keep submitting tasks directly through the original `executor` variable, the execution timing provided by the wrapper may be bypassed. Keep and inject the `monitored` variable into task-submitting components.

Do not create a new `ExecutorServiceMetrics` for every task. Monitoring should happen once when initializing the pool; subsequent requests reuse the instrumented executor.

## 3. Creating and instrumenting a ThreadPoolExecutor

`ExecutorService` is a generic interface and does not define details like active threads, queue size, or pool size. `ThreadPoolExecutor` provides specific APIs to read these states, making it a suitable choice when deep observability of a worker pool is needed.

Example of creating a bounded pool and instrumenting it upon initialization:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.binder.jvm.ExecutorServiceMetrics;
import io.micrometer.core.instrument.Tags;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ExecutorConfiguration {
    @Bean(destroyMethod = "shutdown")
    ExecutorService orderExecutor(MeterRegistry registry) {
        ThreadPoolExecutor delegate = new ThreadPoolExecutor(
                4,
                8,
                60,
                TimeUnit.SECONDS,
                new ArrayBlockingQueue<>(500)
        );

        return ExecutorServiceMetrics.monitor(
                registry,
                delegate,
                "order-worker",
                Tags.of("component", "order-processing")
        );
    }
}
```

In the example, the pool has 4 core threads, can scale up to 8 threads, and holds at most 500 tasks in the queue. `ExecutorServiceMetrics.monitor(...)` registers the meters and returns the instrumented executor. Spring manages the bean and calls `shutdown()` when the application context stops.

Bounding the queue gives the system a clear backlog threshold. An unbounded queue can continue growing when the submission rate exceeds the processing rate, increasing memory usage and wait times. A pool with a bounded queue needs an appropriate rejection policy; by default, `ThreadPoolExecutor` uses `AbortPolicy` if no other policy is specified.

## 4. Submitting tasks through the instrumented executor

A business service simply injects the executor bean:

```java
import java.util.concurrent.ExecutorService;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class OrderAsyncProcessor {
    private final ExecutorService orderExecutor;

    public OrderAsyncProcessor(
            @Qualifier("orderExecutor") ExecutorService orderExecutor) {
        this.orderExecutor = orderExecutor;
    }

    public void processAsync(Order order) {
        orderExecutor.execute(() -> process(order));
    }

    private void process(Order order) {
        // Asynchronous business processing.
    }
}
```

Every task submitted via `orderExecutor` passes through the monitored executor. Do not obtain the delegate executor from elsewhere and use it interchangeably, as part of the workload would bypass the timing wrapper.

If the application has multiple pools for different kinds of work, create separate beans and assign a stable `executorName` to each pool, such as `order-worker`, `email-worker`, or `report-worker`.

## 5. Common meters

For `ThreadPoolExecutor`, Micrometer can register meters named `executor.*`. The exact set of meters depends on the executor type, Micrometer version, and what information the implementation exposes.

| Common meter | Meaning | Measurement type |
| --- | --- | --- |
| `executor` | Task execution time through the executor wrapper | Timer |
| `executor.completed` | Number of completed tasks according to pool statistics | Function counter or counter-like measurement |
| `executor.active` | Number of worker threads currently executing tasks | Gauge |
| `executor.queued` | Number of tasks waiting in the queue | Gauge |
| `executor.pool.size` | Total number of worker threads currently present | Gauge |
| `executor.pool.core` | Configured core pool size | Gauge |
| `executor.pool.max` | Configured maximum pool size | Gauge |
| `executor.queue.remaining` | Remaining capacity slots in a bounded queue | Gauge |

Some implementations may provide additional measurements such as idle threads, task steals, or `ForkJoinPool`-specific details. Do not assume every executor exposes every meter in the table. Check actual names and tags via `/actuator/metrics` or directly on the registry.

### 5.1. Reading active and pool size

`executor.active` shows how many workers are running tasks at sampling time. `executor.pool.size` shows the total number of existing worker threads. For a pool with a max size of 8, if active is consistently 8 and queued keeps rising, the pool may lack capacity or tasks may be running too long.

Do not conclude a pool is overloaded from a single high active sample. Look at trends over time, queue depth, task duration, and rejected count.

### 5.2. Reading queued and queue remaining

`executor.queued` reflects the current backlog. `executor.queue.remaining` reflects the remaining queue capacity if the queue supports a bounded capacity concept.

If `queued` increases steadily and `remaining` drops to 0, the executor is accepting tasks faster than it can process them. When the queue is full, the rejection policy may reject tasks or run them on the caller thread depending on the policy.

### 5.3. Reading completed and task duration

`executor.completed` is the number of completed tasks according to executor statistics. It does not mean every task succeeded in business terms. A task that ends with an exception can still be counted as completed at the executor level.

The `executor` timer records task execution time through the wrapper. This is the time the task runs on a worker according to instrumentation semantics; you should not assume it includes the full time the task sat in the queue before a worker picked it up.

If you need to distinguish succeeded, failed, and rejected tasks, create a separate business counter with a `result` tag that has a finite set of values.

## 6. Distinguishing queue wait time from execution time

An asynchronous task has at least two intervals to observe:

1. **Queue wait time**: from submission until a worker starts running the task.
2. **Execution time**: from when the worker starts running until the task ends.

`ExecutorServiceMetrics` provides pool state gauges and a task execution timer via the executor wrapper. If you need queue wait time, measure it separately at the submission point and the execution start point. Do not infer queue wait solely from the execution timer.

Example measuring queue wait with `System.nanoTime()`:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.TimeUnit;

public final class QueueWaitRecorder {
    private final ExecutorService executor;
    private final Timer queueWait;

    public QueueWaitRecorder(ExecutorService executor, MeterRegistry registry) {
        this.executor = executor;
        this.queueWait = Timer.builder("app.executor.queue.wait")
                .description("Time a task waits before a worker starts it")
                .tag("pool", "order-worker")
                .register(registry);
    }

    public void execute(Runnable task) {
        long submittedAt = System.nanoTime();
        executor.execute(() -> {
            queueWait.record(
                    System.nanoTime() - submittedAt,
                    TimeUnit.NANOSECONDS
            );
            task.run();
        });
    }
}
```

Queue wait is recorded as soon as the worker starts executing the task. Tasks rejected before entering the queue or cancelled before starting will not produce a sample in this timer; if you need to track those cases, instrument rejection and cancellation separately.

Do not use `currentTimeMillis()` to measure short intervals because the system clock can be adjusted. `System.nanoTime()` is suitable for measuring elapsed time.

## 7. Tracking rejected tasks

With a bounded queue, `ThreadPoolExecutor` can reject tasks when thread and queue limits are reached. Behavior depends on `RejectedExecutionHandler`:

| Policy | Behavior | Impact on metrics |
| --- | --- | --- |
| `AbortPolicy` | Throws `RejectedExecutionException` | Rejections can be counted at the submit site by catching the exception. |
| `CallerRunsPolicy` | Runs the task on the submitting thread | Can slow down the request thread and alter response times. |
| `DiscardPolicy` | Drops the rejected task | Requires a dedicated metric if you want to know tasks were dropped. |
| `DiscardOldestPolicy` | Drops the oldest task in the queue and retries submitting the new task | Requires a dedicated metric to observe evicted tasks. |

Example counting rejections at submission:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.RejectedExecutionException;

public final class MeasuredSubmission {
    private final ExecutorService executor;
    private final Counter rejected;

    public MeasuredSubmission(ExecutorService executor, MeterRegistry registry) {
        this.executor = executor;
        this.rejected = Counter.builder("app.executor.rejected")
                .description("Number of tasks rejected during submission")
                .tag("pool", "order-worker")
                .register(registry);
    }

    public void execute(Runnable task) {
        try {
            executor.execute(task);
        } catch (RejectedExecutionException exception) {
            rejected.increment();
            throw exception;
        }
    }
}
```

This code fits policies that throw `RejectedExecutionException`. For policies that drop tasks without throwing an exception, you need an instrumented `RejectedExecutionHandler`; you cannot rely on this catch block to count all discarded cases.

## 8. Binder limitations by executor implementation

`ExecutorService` only defines submit, execute, shutdown, and Future status operations. It has no common API to read queue size, active threads, or pool size. Therefore:

- `ThreadPoolExecutor` exposes plenty of information for the binder to register gauges.
- `ForkJoinPool` provides its own statistics such as parallelism, active/running threads, queued tasks, and steal count.
- A custom executor may not expose internal statistics; the binder cannot automatically infer queue depth or pool saturation if the implementation does not provide the data.

If you use a custom executor, provide custom meters based on the state APIs that executor supports. Avoid using reflection on internal fields of the JDK or libraries, as it easily breaks across version upgrades.

### 8.1. Do not instrument the same pool multiple times

Registering the binder multiple times for the same executor and the same registry can result in duplicate meter identities or conflicting measurement sources. Call `ExecutorServiceMetrics.monitor(...)` once in bean configuration and share the instrumented executor.

Do not create a new wrapper per service or per request. If multiple services submit tasks to one pool, inject the same instrumented executor bean.

## 9. Cardinality and tags for executors

Executor tags should identify the pool or workload group, not individual tasks. Suitable examples:

- `pool=order-worker`
- `pool=email-worker`
- `component=report-generation`
- `workload=background`

Avoid tags whose values change continuously:

- task ID or request ID;
- unbounded user ID, order ID, or tenant ID;
- thread names containing incrementing sequence numbers;
- exception messages or dynamically generated wrapper class names.

If there are 5 fixed pools and each pool has 3 finite tag values, the number of meters is predictable. If a new pool or tag is created per request, cardinality and storage costs can grow without bound.

The executor name passed to `monitor` should be stable. Additional tags should also have fixed values and not collide with dimensions the registry attaches automatically.

## 10. Executor lifecycle and shutdown

An executor is usually a shared resource throughout the lifetime of the application context. Create it in Spring configuration, inject it via constructor, and let Spring call shutdown when the application stops.

When using `ExecutorServiceMetrics.monitor(...)`, the bean should return the instrumented executor so everywhere uses the same wrapper. `destroyMethod = "shutdown"` invokes shutdown on the Spring-managed object; the wrapper returned by Micrometer delegates lifecycle operations to the underlying executor according to its implementation.

Do not close `MeterRegistry` from a service using the executor. The registry is managed by the application context or metrics configuration. Also do not allow the executor to continue accepting tasks after the context has stopped.

If the application needs to wait for running tasks to complete, configure an appropriate shutdown policy and timeout. `awaitTermination` can be called in the lifecycle owner after `shutdown`, but it needs a finite timeout so application shutdown cannot hang indefinitely.

## 11. Testing binder and executor metrics

You can use `SimpleMeterRegistry` to verify the binder registers meters, the wrapper executes tasks, and the registry receives data:

```java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Tags;
import io.micrometer.core.instrument.binder.jvm.ExecutorServiceMetrics;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

class ExecutorMetricsTest {
    @Test
    void registersMetricsAndMeasuresSubmittedTask() throws Exception {
        try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
            ThreadPoolExecutor delegate = new ThreadPoolExecutor(
                    1, 1, 0, TimeUnit.MILLISECONDS,
                    new ArrayBlockingQueue<>(10)
            );
            ExecutorService monitored = ExecutorServiceMetrics.monitor(
                    registry,
                    delegate,
                    "test-worker",
                    Tags.of("component", "test")
            );

            try {
                CountDownLatch completed = new CountDownLatch(1);
                monitored.execute(completed::countDown);

                assertThat(completed.await(2, TimeUnit.SECONDS)).isTrue();
                assertThat(registry.getMeters()).isNotEmpty();
                assertThat(registry.getMeters().stream()
                        .anyMatch(meter -> meter.getId().getName()
                                .startsWith("executor"))).isTrue();
            } finally {
                monitored.shutdownNow();
                monitored.awaitTermination(2, TimeUnit.SECONDS);
            }
        }
    }
}
```

This test verifies the instrumented path is used and meters exist in the registry. When testing more deeply, query the exact meter names and tags for your project's Micrometer version and verify that the timer count increases after the task completes.

### 11.1. Testing queue and rejection

To test queue depth or rejection, use a single-thread pool with a small queue and a task that holds the worker via a `CountDownLatch`. Submit additional tasks to build a backlog, then verify the queued gauge increases. Once the queue is full, submit another task and verify the rejection policy behaves as configured.

The test must release the latch in `finally` and shut down the executor regardless of whether assertions pass or fail. Avoid long `Thread.sleep()` calls to wait for state; latches and finite timeouts make tests more deterministic.

## 12. Reading executor metrics via Actuator or backend

In Spring Boot, if the metrics endpoint is exposed, you can inspect meters:

```bash
curl.exe http://localhost:8080/actuator/metrics
```

Then read a specific meter, for example:

```bash
curl.exe "http://localhost:8080/actuator/metrics/executor.active"
curl.exe "http://localhost:8080/actuator/metrics/executor.queued"
curl.exe "http://localhost:8080/actuator/metrics/executor.completed"
```

Actual meter names and tags may vary by implementation, version, and configuration. Retrieve names from the `names` list and use `availableTags` to find the `name` tag or corresponding pool tag before filtering.

With Prometheus, the registry may normalize names into forms such as `executor_active_threads` or similar conventions. Do not copy names directly from Actuator JSON into PromQL without checking `/actuator/prometheus`.

## 13. Interpreting overload signals

No single metric is sufficient to conclude an executor is overloaded. Combine signals:

| Observation | May indicate | Check further |
| --- | --- | --- |
| Active close to max for an extended period | Workers are consistently busy | Task duration, CPU, I/O blocking, and throughput |
| Queue growing steadily | Submission rate exceeds completion rate | Task arrival rate, completed rate, and queue capacity |
| Queue remaining frequently at 0 | Queue hitting its limit | Rejection count and caller-runs behavior |
| Task duration increasing | Work is running slower | Dependency latency, lock contention, GC, or CPU |
| Completed rate drops while active is high | Workers are held for a long time or blocked | Thread dumps, downstream calls, and deadlocks |
| Rejected count increasing | Pool cannot absorb current load | Pool limits, queue, backpressure, and producer rate |

Increasing thread count does not always solve the problem. If tasks mostly wait on I/O, adding threads can increase concurrency; if tasks are CPU-bound, adding threads can increase context switching. If the queue grows due to a slow downstream dependency, review timeouts, bulkheads, retries, and backpressure.

## 14. Common pitfalls

- **Instrumenting only the `ExecutorService` interface and expecting all pool gauges:** the interface does not expose queue size or active threads.
- **Ignoring the executor wrapper returned by `monitor`:** tasks bypass the timing instrumentation.
- **Submitting through the original executor at some call sites:** task duration data does not reflect all tasks.
- **Calling `monitor` multiple times on the same pool:** creates duplicate registrations and complicates meter identity management.
- **Using an unbounded queue:** backlog can grow indefinitely without clear capacity signals.
- **Treating `completed` as succeeded tasks:** tasks ending with exceptions can still count as completed.
- **Confusing execution time with queue wait time:** measure the two intervals separately.
- **Not measuring rejected tasks:** misses signals that the pool has hit its limit.
- **Attaching task ID or thread ID as tags:** cardinality grows with the number of tasks.
- **Not shutting down the executor:** threads stay alive after the application context stops.
- **Closing the registry from a service:** breaks the shared metrics lifecycle.

## 15. ExecutorService metrics implementation checklist

- [ ] Choose an implementation with suitable state APIs, typically `ThreadPoolExecutor` or `ForkJoinPool`.
- [ ] Create the executor once in the application lifecycle.
- [ ] Call `ExecutorServiceMetrics.monitor(...)` once with the registry and a stable pool name.
- [ ] Keep the returned executor wrapper and inject it everywhere tasks are submitted.
- [ ] Use a bounded queue and choose a deliberate rejection policy.
- [ ] Monitor active, pool size, queued, remaining capacity, and completed.
- [ ] Separate task execution time from queue wait time.
- [ ] Count rejections and business outcomes separately if needed.
- [ ] Keep tags low-cardinality; do not use task/user/request IDs.
- [ ] Let Spring or the lifecycle owner shut down the executor properly.
- [ ] Test meter registration, task execution, queue backlog, and rejection.
- [ ] Verify actual names and tags via Actuator or the export endpoint before creating dashboards.

`ExecutorServiceMetrics` turns worker pool state and task execution duration into observable metrics. Instrument the right executor once, use the returned wrapper, and monitor workers, queue, completed tasks, and rejections together. If you need to measure wait time before a task starts, add a separate queue-wait timer. Distinguishing these intervals and states helps determine whether a pool lacks workers, the queue is overloaded, or the tasks themselves are running slowly.
