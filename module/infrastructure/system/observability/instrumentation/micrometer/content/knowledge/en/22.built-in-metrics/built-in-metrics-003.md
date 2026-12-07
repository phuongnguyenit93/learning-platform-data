# Monitoring Executors, Active Threads, and Queued Tasks

An executor receives tasks and coordinates their execution across one or more threads. As load increases, an executor can exhaust its threads, accumulate tasks in a queue, or reject new tasks. If operators monitor only CPU and request latency, they may fail to notice queue growth until application latency has already climbed.

Micrometer provides binders to observe standard Java executors. For a `ThreadPoolExecutor`, metrics typically report active thread count, queued task count, completed task count, pool size, core/max pool size, and remaining queue capacity. These figures help identify executors with insufficient processing capacity, misconfigured queues, or backing-up workloads.

In the **OBSERVABILITY_INSTRUMENTATION_MICROMETER** module, this lesson focuses on binding executors to a `MeterRegistry`, interpreting the metrics, configuring bounded pools, building queries and alerts, and writing tests to verify that measurements reflect actual state.

## 1. Executors and Observable States

A `ThreadPoolExecutor` manages a set of worker threads and a task queue. When the application submits a `Runnable` or `Callable`, the executor decides whether to run it immediately, enqueue it, or reject it.

For `ThreadPoolExecutor`, processing typically follows this order:

1. If the number of running workers is less than `corePoolSize`, the executor may create a new worker to run the task.
2. Once `corePoolSize` is reached, new tasks are typically placed into the queue if space remains.
3. When the queue is full, the executor may create additional workers up to `maximumPoolSize`.
4. When both the queue and the pool reach their limits, new tasks are handled by the `RejectedExecutionHandler`.

Therefore, looking at active thread count alone is insufficient. A pool can have few running threads while the queue grows because tasks are blocked or slow; conversely, high active threads with a near-zero queue can be a healthy state when the pool is busy yet keeping up.

States to monitor include:

- Number of threads actively executing tasks.
- Number of tasks waiting in the queue.
- Number of completed tasks.
- Current number of threads in the pool.
- Core size and maximum size.
- Remaining queue capacity if the queue supports capacity queries.

## 2. Binding ExecutorService with Micrometer

Micrometer provides `ExecutorServiceMetrics` in the `binder.jvm` package to register meters for supported executors. You can use `monitor` to bind an executor to the registry:

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Tags;
import io.micrometer.core.instrument.binder.jvm.ExecutorServiceMetrics;

public class WorkerPoolFactory {

    public ThreadPoolExecutor create(MeterRegistry registry) {
        ThreadPoolExecutor executor = new ThreadPoolExecutor(
                8,
                32,
                60,
                TimeUnit.SECONDS,
                new ArrayBlockingQueue<>(200)
        );

        ExecutorServiceMetrics.monitor(
                registry,
                executor,
                "worker",
                Tags.of("pool", "worker")
        );

        return executor;
    }
}
~~~

In this example:

- The core pool has 8 threads.
- The maximum pool has 32 threads.
- Threads above core can remain idle for up to 60 seconds.
- The queue holds up to 200 tasks.
- The `pool` tag distinguishes this executor from other pools.

Bind once per executor. Do not call `monitor` on every task submission or on every metrics refresh; doing so can create duplicate registrations and complicate meter lifecycle management.

Exact meter names and tags depend on the binder and Micrometer version. The example uses an application-provided `pool` tag to distinguish pools; when using Prometheus, meter names may be normalized from dots to underscores and Counters/FunctionCounters may receive exporter-specific suffixes. Always inspect the export endpoint to confirm actual names.

## 3. Common Executor Metrics

For a supported `ThreadPoolExecutor`, the binder typically provides the following meters:

| Micrometer Meter | Meaning | Interpretation |
|---|---|---|
| `executor.active` | Number of threads currently executing tasks | Sustained high values can indicate the pool is constantly busy |
| `executor.queued` | Number of tasks waiting in the queue | Continuous growth signals backlog |
| `executor.completed` | Total tasks completed according to the executor's counter | Use rate for throughput; value may reset if the executor is recreated |
| `executor.pool.size` | Current number of threads in the pool | Shows how many workers the pool currently holds |
| `executor.pool.core` | Core pool size | Configured baseline worker threshold |
| `executor.pool.max` | Maximum pool size | Maximum allowed worker limit |
| `executor.queue.remaining` | Remaining queue capacity | Meaningful only when the queue reports a finite capacity |

Not every `ExecutorService` implementation exposes all of this information. `ThreadPoolExecutor` provides methods such as `getActiveCount()`, `getQueue()`, `getPoolSize()`, `getCorePoolSize()`, `getMaximumPoolSize()`, and `getCompletedTaskCount()`; another executor may lack equivalent concepts. Verify the actual meters registered by the binder.

Active, queued, and pool size values are approximate observations at read time and can change immediately afterward as threads start or finish tasks. Do not use them as an exact transaction count.

## 4. Reading Active Threads and Queued Tasks Together

The two most important indicators when investigating backlog are `executor.active` and `executor.queued`.

| Active | Queued | Possible Interpretation |
|---|---|---|
| Low | Low | Pool has spare capacity or traffic is low |
| High, near max | Low | Pool is busy without queue accumulation; check throughput and task duration |
| High, near max | Continuously rising | Processing capacity cannot keep up with submission rate, or tasks are slow |
| Low | High | Workers may be blocked, pool may not be scaling as expected, or queue fills before threads grow |
| High | High but steady | Backlog exists, yet the system may be processing steadily; inspect trends and wait times |

Do not conclude an incident from a single snapshot. A queue can spike briefly during a burst and drain as load subsides. A more concerning signal is a queue climbing across multiple scrapes while active threads stay pinned near the limit, throughput stalls, and task latency worsens.

Also understand how queue configuration affects how `ThreadPoolExecutor` scales. With an unbounded queue such as an unsized `LinkedBlockingQueue`, the executor typically keeps enqueueing after reaching `corePoolSize`; `maximumPoolSize` may never be reached as expected. A bounded queue gives the executor a chance to scale threads up to max once full, and then apply the rejection policy if still overloaded.

## 5. Spring Boot Configuration with ThreadPoolTaskExecutor

In Spring applications, `ThreadPoolTaskExecutor` is a common abstraction for running asynchronous tasks. You can configure core/max size and queue capacity:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
public class WorkerExecutorConfiguration {

    @Bean
    public ThreadPoolTaskExecutor workerExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(8);
        executor.setMaxPoolSize(32);
        executor.setQueueCapacity(200);
        executor.setKeepAliveSeconds(60);
        executor.setThreadNamePrefix("worker-");
        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(30);
        return executor;
    }
}
~~~

Spring manages the bean lifecycle and initializes `ThreadPoolTaskExecutor`. If you need to bind manually with `ExecutorServiceMetrics`, retrieve the underlying `ThreadPoolExecutor` after `ThreadPoolTaskExecutor` has initialized. You can use `SmartInitializingSingleton` to bind after all singletons have been created:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Tags;
import io.micrometer.core.instrument.binder.jvm.ExecutorServiceMetrics;
import org.springframework.beans.factory.SmartInitializingSingleton;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
public class WorkerExecutorMetricsConfiguration {

    @Bean
    SmartInitializingSingleton bindWorkerExecutorMetrics(
            ThreadPoolTaskExecutor workerExecutor,
            MeterRegistry registry) {

        return () -> ExecutorServiceMetrics.monitor(
                registry,
                workerExecutor.getThreadPoolExecutor(),
                "worker",
                Tags.of("pool", "worker")
        );
    }
}
~~~

Manual binding like this is necessary when the application does not automatically instrument that executor. Some Spring Boot versions auto-configure metrics for supported executor beans. Before adding a manual binder, check whether the registry already contains meters for that pool to avoid duplicate registrations or creating two sets of metrics describing the same executor.

If Spring Boot auto-instruments the executor, use the configuration mechanisms and tags supported by that version. Otherwise, the Micrometer binder can be attached once the executor is ready as shown above.

## 6. Choosing Queue Capacity and Pool Size

A queue that is too small can cause tasks to be rejected during brief bursts. A queue that is too large can hold many tasks waiting for a long time, increasing latency and memory usage while masking insufficient pool capacity.

Factors to consider:

- Average and p95/p99 execution duration of tasks.
- Task submission rate under normal and peak load.
- Whether tasks are CPU-bound or I/O-bound.
- Memory retained per task in closures, request context, or payloads.
- Business tolerance for delay.
- Policy when the queue is full: caller-runs, abort, discard, or custom handling.

There is no universal core/max size formula for every application. For CPU-bound tasks, worker counts typically stay close to available CPUs; for I/O-bound tasks, more workers can be used, but connection limits, downstream capacity, and memory must be accounted for. Benchmark with representative workloads.

For instance, a 200-element queue does not guarantee the application can safely absorb a 200-task burst. If each task retains a 2 MB payload, the queue can hold roughly 400 MB of payload data before even counting object overhead. Queue capacity must be evaluated by both item count and per-task memory footprint.

## 7. Observing the Pool with PromQL

After confirming the actual series names on the Prometheus endpoint, you can use queries like the following. The names below are examples after exporter normalization; substitute the exact names emitted by your application.

Active threads:

~~~promql
executor_active{pool="worker"}
~~~

Queued tasks:

~~~promql
executor_queued{pool="worker"}
~~~

Task completion rate:

~~~promql
rate(executor_completed_total{pool="worker"}[5m])
~~~

Ratio of active threads to maximum pool size:

~~~promql
executor_active{pool="worker"}
/
executor_pool_max{pool="worker"}
~~~

This ratio is only meaningful when maximum pool size is greater than 0 and both series share the same tags. It is a pool busyness signal, not CPU percentage.

With a bounded-capacity queue, you can estimate queue utilization by dividing queued tasks by the sum of used and remaining slots:

~~~promql
executor_queued{pool="worker"}
/
(
  executor_queued{pool="worker"}
  +
  executor_queue_remaining{pool="worker"}
)
~~~

This query is only appropriate when `queue.remaining` is exported and reflects a finite capacity. If the queue does not report remaining capacity or the metric does not exist, do not use this expression; track absolute `queued` alongside the configured capacity separately.

## 8. Building Trend-Based Alerts, Not Single-Threshold Alerts

A simple alert can detect a queue climbing steadily while the pool is nearly out of workers:

~~~promql
(
  executor_queued{pool="worker"} > 100
)
and
(
  executor_active{pool="worker"}
  /
  executor_pool_max{pool="worker"} > 0.9
)
~~~

In production, add `for` in the Prometheus rule to avoid alerting on brief spikes:

~~~yaml
groups:
  - name: executor-alerts
    rules:
      - alert: WorkerExecutorBacklog
        expr: |
          executor_queued{pool="worker"} > 100
          and
          executor_active{pool="worker"}
            / executor_pool_max{pool="worker"} > 0.9
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: Worker executor is saturated
          description: Worker queue is above 100 while active threads are near the configured maximum.
~~~

Thresholds of 100 and 90% are illustrative only. Choose thresholds based on queue capacity, SLAs, processing duration, and actual load levels. If max pool size can be 0 or series may be missing, add protective guards to the rule.

Alerts should also incorporate task latency, error rates, and rejected task counts. A growing queue whose latency remains within SLA may not require immediate action; a growing queue accompanied by rejected tasks and high latency is a much more serious signal.

## 9. Built-in Metrics Do Not Measure Every Executor Issue

Binders provide pool state and completed task counts, but typically do not supply every business-level metric you may need.

Measurements to consider adding when needed:

- Task wait time: time from submission until a worker begins execution.
- Task execution time: duration spent running a task.
- Rejected tasks: tasks rejected when the queue/pool is full.
- Task outcome: counts of succeeded and failed tasks.
- Task age: age of the oldest waiting task, if the queue source supports it.

You can use a `Timer` for execution duration and a `Counter` for rejections. To measure queue wait, record the submission timestamp using a monotonic clock and stop timing when the worker begins; do not use wall-clock timestamps to compute duration. Keep tags bounded such as `pool`, `task_type`, or `outcome`; do not put task IDs, request IDs, or user IDs into tags.

Example counting rejected tasks with a custom `RejectedExecutionHandler`:

~~~java
import java.util.concurrent.RejectedExecutionHandler;
import java.util.concurrent.ThreadPoolExecutor;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;

public class MeteredRejectionHandler implements RejectedExecutionHandler {
    private final Counter rejected;

    public MeteredRejectionHandler(MeterRegistry registry) {
        this.rejected = Counter.builder("executor.rejected")
                .description("Number of tasks rejected by an executor")
                .tag("pool", "worker")
                .register(registry);
    }

    @Override
    public void rejectedExecution(
            Runnable task,
            ThreadPoolExecutor executor) {
        rejected.increment();
        throw new java.util.concurrent.RejectedExecutionException(
                "Worker executor is saturated"
        );
    }
}
~~~

This represents one rejection policy option. If using `CallerRunsPolicy` or another custom handler, preserve the intended semantics: caller-runs executes the task on the submitting thread rather than rejecting it; you should not increment a `rejected` counter when the task is actually executed under that policy.

## 10. Testing Executor Metrics

You can test the binder with `SimpleMeterRegistry` and a single-worker `ThreadPoolExecutor` paired with a bounded queue. Use a `CountDownLatch` to hold the first task running while submitting a second task to the queue:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

import io.micrometer.core.instrument.Tags;
import io.micrometer.core.instrument.binder.jvm.ExecutorServiceMetrics;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class ExecutorMetricsTest {

    @Test
    void reportsActiveAndQueuedTasks() throws Exception {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        ThreadPoolExecutor executor = new ThreadPoolExecutor(
                1, 1, 0, TimeUnit.SECONDS,
                new ArrayBlockingQueue<>(2)
        );

        CountDownLatch started = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);

        try {
            ExecutorServiceMetrics.monitor(
                    registry, executor, "worker",
                    Tags.of("pool", "worker")
            );

            executor.submit(() -> {
                started.countDown();
                try {
                    release.await();
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                }
            });

            assertThat(started.await(2, TimeUnit.SECONDS)).isTrue();

            executor.submit(() -> { });

            double active = registry.get("executor.active")
                    .tag("pool", "worker")
                    .gauge()
                    .value();

            double queued = registry.get("executor.queued")
                    .tag("pool", "worker")
                    .gauge()
                    .value();

            assertThat(active).isEqualTo(1.0);
            assertThat(queued).isEqualTo(1.0);
        } finally {
            release.countDown();
            executor.shutdown();
            assertThat(executor.awaitTermination(2, TimeUnit.SECONDS)).isTrue();
            registry.close();
        }
    }
}
~~~

This test verifies state under a controlled scenario: one running task and one waiting task. In a real project, confirm meter names and tags for your Micrometer version. If another auto-instrumentation mechanism covers the executor, ensure tests do not bind the same executor twice.

Additional tests can cover full queue and rejection handler behavior, pool scaling from core to max when the queue fills, completed task counts after releasing the latch, and shutdown behavior while tasks remain queued.

## 11. Operations and Troubleshooting

When the queue grows or active threads stay high, inspect in this order:

1. Verify the exact executor/pool using tags and bean name.
2. View active, queued, pool size, core, and max over the same time range.
3. Compare completion rate against submission rate if the application has a separate submission metric.
4. Check task execution time and queue wait time to distinguish slow workers from a workload surge.
5. Inspect downstream dependencies such as database connection pools, HTTP client connection pools, or external services; workers may be blocked waiting on another resource.
6. Check the rejected counter and `RejectedExecutionException` logs.
7. Review queue capacity, core/max size, and rejection policy.
8. Check shutdown behavior, long-blocked tasks, or tasks that never finish.

Increasing `maximumPoolSize` does not always resolve a backlog. If workers spend most of their time waiting on a database whose connection pool only holds 10 connections, raising the executor to 100 threads can increase contention without improving throughput. Similarly, a larger queue may simply cause tasks to wait longer and consume more memory.

Identify the real bottleneck before changing configuration. Executor metrics show where tasks are waiting and how many workers are busy; Timers, database metrics, HTTP client metrics, and traces help pinpoint why each task takes so long.

## 12. Deployment Checklist

Before taking executor metrics to production, verify:

- The executor is bound exactly once to `MeterRegistry`.
- Each pool has a stable identifying tag with low cardinality.
- Active, queued, completed, pool size, core/max, and queue remaining (if available) metrics have been verified.
- Queue capacity is properly sized and the rejection policy is understood.
- Checked whether Spring Boot auto-instruments the executor to avoid duplicate binding.
- Dashboards view active and queued alongside throughput and latency.
- Alerts include sustained duration windows to prevent paging on brief spikes.
- Additional metrics exist for queue wait, execution time, and rejected tasks where needed.
- Tests cover active/queued states, full queue behavior, and shutdown.
- Actual meter names have been verified at the export endpoint and in the backend.

Executor metrics make task processing pressure visible before backlogs turn into user-facing failures. By tracking active threads, queued tasks, throughput, and execution duration together, operators can distinguish a normally busy pool from overload. Combining bounded queues, explicit rejection policies, and trend-based alerting helps executors stay responsive under rising load.
