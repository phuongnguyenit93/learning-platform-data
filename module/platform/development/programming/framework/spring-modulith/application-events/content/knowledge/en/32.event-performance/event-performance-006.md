# Executors and Thread Pools

In Spring Modulith, application events are commonly handled by listeners running asynchronously after the business transaction commits. This lets the source module complete its request without waiting for every listener to finish. However, listeners still require threads to execute. Executors and thread pools determine how many tasks can run concurrently, how many wait, how the system behaves under overload, and how long the application needs to shut down safely.

If the thread pool is too small, publications slow down and backlogs grow. If the pool is too large, listeners can contend for CPU, database connections, or external service limits. If the queue is unbounded, the system can accumulate too many tasks in memory whenever event emission outpaces processing. Therefore, executor design must be aligned with transactions, the Event Publication Registry, retries, and dependency capacity.

## 1. Where Does the Executor Sit in the Event Lifecycle?

A common flow in Spring Modulith consists of:

1. The source module persists business changes within a transaction.
2. The source module publishes an application event.
3. The transaction commits; publications to transactional listeners are tracked per the Event Publication Registry configuration.
4. Listeners are dispatched asynchronously to an executor.
5. A thread from the pool executes the listener in its own transaction.
6. When the listener completes, the registry marks the publication complete according to framework semantics.

`@ApplicationModuleListener` is a convenient annotation for listeners invoked after commit, asynchronously, and in a dedicated transaction per Spring Modulith semantics. It combines mechanisms such as `@Async`, `@TransactionalEventListener` at the `AFTER_COMMIT` phase, and a `REQUIRES_NEW` transaction.

```mermaid
flowchart TD
    A[Source module] --> B[Business transaction]
    B --> C[Publish application event]
    C --> D[Commit]
    D --> E[Event Publication Registry]
    E --> F[Executor queue]
    F --> G[Thread in pool]
    G --> H[Dedicated listener transaction]
    H --> I[Listener completes]
    I --> J[Publication marked complete]
```

The executor is responsible for scheduling and supplying threads to run tasks. The Event Publication Registry tracks publication status. These two components solve different problems: an in-memory queue is not durable event storage, and the registry is not a thread scheduler.

When using `@ApplicationModuleListener`, verify that async support is enabled and check which executor Spring selects in your actual configuration. If the application defines multiple executors, do not assume listeners automatically pick the pool name your team intends; configure it using the mechanism supported by your Spring version and verify with integration tests.

## 2. Distinguishing Executor, ThreadPoolTaskExecutor, and Thread Pool

`Executor` is an abstraction that accepts a `Runnable` for execution. It does not mandate whether the task runs immediately, on a new thread, or gets queued.

`ThreadPoolTaskExecutor` is Spring's implementation backed by Java's thread pool. It manages thread counts, queues, thread keep-alive times, thread naming, and task rejection policies. It is typically the right choice when you need control over `@Async` execution in a Spring application.

| Concept | Role |
| --- | --- |
| `Executor` | Contract for submitting tasks to an execution target. |
| `TaskExecutor` | Spring's executor abstraction, integrated with framework task mechanisms. |
| `ThreadPoolTaskExecutor` | Spring executor managing a thread pool and queue. |
| Core pool size | Baseline number of threads maintained according to pool policy. |
| Maximum pool size | Maximum thread limit once the queue fills and pool expansion triggers. |
| Queue capacity | Number of tasks that can wait in the queue. |
| Rejection policy | How new tasks are handled when both the pool and queue are full. |

One pool can execute multiple listeners concurrently. Each thread processes one task at a time. When all threads are busy, new tasks are queued or rejected depending on configuration.

## 3. Understanding Core Size, Max Size, and Queue Capacity

With `ThreadPoolTaskExecutor`, task intake normally follows this order:

1. If fewer than `corePoolSize` threads are running, the pool can create a new thread to run the task.
2. Once core size is reached, new tasks are placed in the queue if space remains.
3. Once the queue is full, the pool expands threads up to `maxPoolSize`.
4. If the queue is full and the pool has reached max size, the task is rejected according to the rejection policy.

This means queue capacity directly determines when the pool expands. A very large queue keeps the pool at core size for a long time while holding many waiting tasks. A small queue causes threads to scale up sooner, though it can also expose dependencies to higher concurrency.

Example configuration:

```java
executor.setCorePoolSize(8);
executor.setMaxPoolSize(16);
executor.setQueueCapacity(200);
```

With this illustrative setting, the pool maintains 8 core threads, the queue holds up to 200 waiting tasks, and the pool can scale up to 16 threads when the queue fills. These are not default numbers suitable for every application. Measure processing times, I/O ratio, CPU, connection pools, and real load before choosing values.

If queue capacity is negative or the implementation uses an unbounded queue, tasks can accumulate indefinitely and scaling toward `maxPoolSize` will not happen as expected. For event workloads, a bounded queue generally provides a clear overload boundary and makes alerting easier.

## 4. Configuring ThreadPoolTaskExecutor for Listeners

An explicit configuration can use `AsyncConfigurer` to specify the default executor for methods running through Spring's async infrastructure:

```java
import java.util.concurrent.Executor;
import java.util.concurrent.ThreadPoolExecutor;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.AsyncConfigurer;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
@EnableAsync
class EventAsyncConfiguration implements AsyncConfigurer {

    @Bean(name = "applicationTaskExecutor")
    ThreadPoolTaskExecutor applicationTaskExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(8);
        executor.setMaxPoolSize(16);
        executor.setQueueCapacity(200);
        executor.setKeepAliveSeconds(60);
        executor.setThreadNamePrefix("app-event-");
        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(30);
        executor.setRejectedExecutionHandler(
                new ThreadPoolExecutor.AbortPolicy());
        return executor;
    }

    @Override
    public Executor getAsyncExecutor() {
        return applicationTaskExecutor();
    }
}
```

This is an illustrative configuration. Bean names, executor selection, and Spring Boot/Spring Modulith integration depend on the versions and async settings in use. In Spring Boot, the `applicationTaskExecutor` bean also plays a role in several other async features; if the application uses an executor for MVC, WebFlux, scheduling, or other background tasks, consider isolating workloads instead of accidentally sharing one pool.

If the project already defines an `AsyncConfigurer`, extend the existing configuration rather than introducing a competing one. If executor settings are managed via properties, keep values in environment configuration so they can be tuned per environment.

`@EnableAsync` activates Spring's `@Async` processing. Confirm async configuration is genuinely active in the application and listeners are dispatched asynchronously as intended. Do not define a separate executor bean without verifying that listeners actually use it.

## 5. Sizing Pools by Workload Type

There is no single formula for choosing thread counts. Distinguish CPU-bound work from primarily I/O-bound work.

**CPU-bound** work uses CPU continuously, such as encryption, heavy calculations, or large data transformations. Overly large pools cause threads to compete for CPU and increase context switching. A common starting point is close to available CPU cores, followed by measurement and tuning.

**I/O-bound** work spends substantial time waiting on databases, HTTP, or filesystems. More threads than CPU cores may be needed because one thread waits on I/O while others continue executing. However, practical limits usually come from connection pools, rate limits, and dependent service capacity.

A common heuristic for I/O workloads is:

\[
N_{threads} \approx N_{cores} \times \left(1 + \frac{T_{wait}}{T_{compute}}\right)
\]

Where `T_wait` is average wait time and `T_compute` is actual CPU processing time. This is only a starting point for experimentation, not a value to apply mechanically. If a listener waits on a database pool with only 10 connections, creating 100 threads will not increase database throughput; it can simply increase waiting threads and timeouts.

When sizing a pool, evaluate together:

- CPU cores allocated to the container or VM, not just host machine cores.
- Listener CPU time versus I/O wait time.
- Database connection pool size and connections reserved for synchronous requests.
- Concurrency limits of external APIs.
- Average and peak event throughput.
- p95/p99 processing time and acceptable backlog levels.
- Number of application replicas; total concurrency is the sum of pools across all replicas.

## 6. Bounded Queues and Backpressure

Queues hold waiting tasks while all threads are busy. A large queue absorbs short load spikes, but does not add long-term processing capacity. If events arrive steadily faster than listeners complete, the queue will grow until full.

A bounded queue establishes an explicit limit. When full, the application needs a response policy: reject tasks, throttle emitters, pause upstream sources, or rely on publication/recovery mechanisms to retry later. Never let the system silently accumulate millions of tasks in heap.

Backpressure can be applied at multiple layers:

- Bound the number of waiting tasks in the executor.
- Cap concurrent calls to dependencies with bulkheads/semaphores.
- Slow down producers or consumers at the messaging layer if a broker is present.
- Separate listener groups with different workloads so one group cannot consume all capacity.
- Monitor queue depth and waiting task age to detect overload before running out of memory.

`ThreadPoolTaskExecutor`'s queue is in-memory. Waiting tasks can be lost if the process stops abruptly. For events requiring reliable delivery, durable publication state and resubmit/recovery workflows are what you must rely on; do not treat an executor queue as a durable queue.

## 7. Choosing a Rejection Policy Deliberately

When the pool reaches max size and the queue is full, `RejectedExecutionHandler` decides what happens to new tasks.

| Policy | Behavior | Impact to Understand |
| --- | --- | --- |
| `AbortPolicy` | Throws `RejectedExecutionException`. | Makes overload explicit; the application must observe it and have an appropriate handling/recovery path. |
| `CallerRunsPolicy` | The submitting thread executes the task itself. | Applies backpressure to the caller, but can run listeners on the publishing/dispatch thread and alter latency or execution semantics. |
| `DiscardPolicy` | Drops the new task without reporting an error. | Risks silent work loss; unsuitable without another guarantee mechanism. |
| `DiscardOldestPolicy` | Drops the oldest queued task and retries submitting the new task. | Can drop a waiting event and break ordering; avoid for business work requiring complete processing. |

For business listeners, do not pick a policy simply because it avoids throwing errors. `DiscardPolicy` and `DiscardOldestPolicy` can silently lose tasks without sufficient signals. `CallerRunsPolicy` can run tasks on the submitting thread, blocking event-publishing requests and breaking async execution assumptions.

`AbortPolicy` is usually easy to observe under overload, but verify how submission failures are handled along the exact Spring Modulith dispatch path and Event Publication Registry. Test rejections on your actual version; do not assume every rejection is recorded by the registry identically to an exception thrown inside a listener.

## 8. Separating Executors by Workload Group

If all listeners share one pool, one slow workload can consume all threads and delay other listeners. For instance, an email-sending listener might wait on a slow external API while a projection-updating listener only needs a brief database transaction.

Workloads can be grouped by profile:

| Group | Characteristics | Configuration Guidance |
| --- | --- | --- |
| Database projection | Short transactions, dependent on connection pool. | Cap concurrency based on connections allocated to projections. |
| External HTTP | Network waits, subject to rate limits and timeouts. | Separate bulkhead, explicit concurrency caps, and timeouts. |
| CPU-heavy | Heavy computation or large data transformation. | Small pool close to available CPU cores. |
| Notification | Can be slow and have independent retries. | Separate capacity if traffic could impact critical listeners. |

Assigning listeners to specific executors must use mechanisms supported by your running Spring version. `@ApplicationModuleListener` already carries its own async semantics; do not stack a second `@Async` or replace the global `ApplicationEventMulticaster` without verifying how annotations compose. If per-listener executors are required, design an explicit custom annotation/configuration or dispatch adapter, then test transaction phases, exception propagation, and publication completion.

Splitting pools adds configuration and total thread count. Split only when justified by isolation, latency, or dependency limits; many small pools do not automatically make a system more stable.

## 9. Thread Pools and Listener Transactions

`@ApplicationModuleListener` executes listeners after the source transaction commits and inside a dedicated transaction per Spring Modulith semantics. The thread pool does not extend the source transaction until listeners finish; each listener gets its own transaction.

This has several consequences:

- A listener failure does not roll back the already-committed source transaction.
- Listeners can be retried or recovered after the source transaction has ended.
- Database connections are acquired for listener transactions while listeners run; active threads can increase concurrent connections.
- Long-running listeners hold threads and may hold connections/transactions longer than necessary.
- Calling external services while holding a database transaction open ties up connections during network waits.

Keep listener transactions short. When long HTTP calls are needed, consider decoupling external calls from the database transaction, while designing intermediate states, idempotency, and error handling to avoid consistency gaps. Do not wrap all network work in a long database transaction simply because the listener runs on its own thread.

## 10. Thread Naming and Thread Dump Diagnostics

Setting a distinct `threadNamePrefix` makes listener threads easy to identify in logs, thread dumps, and observability tools. For example, prefix `app-event-` names threads `app-event-1`, `app-event-2`, and so on.

When investigating a stalled pool, thread dumps can reveal:

- Multiple threads waiting on the same HTTP client or socket read.
- Multiple threads waiting for database connections.
- Threads blocked on synchronized locks or monitors.
- CPU-bound tasks occupying execution time continuously.
- A thread pool with no active workers despite a growing queue, suggesting misconfiguration or dead threads.

A thread dump is a snapshot at one point in time. Capture several dumps separated by short intervals and correlate them with queue depth, active count, latency, and event logs. A thread in `WAITING` state is not necessarily an error; healthy thread pools also have idle workers waiting for tasks.

## 11. Propagating MDC and Context Across Thread Pools

Thread pools reuse threads. MDC, security contexts, or trace contexts must not be assumed to transfer automatically from request threads to listener threads. Without propagation, listener logs can lack correlation IDs; without cleanup afterward, subsequent tasks on that thread can inherit stale context.

A `TaskDecorator` can copy MDC from the submitting thread to the worker and restore the prior context after the task finishes:

```java
import java.util.Map;

import org.slf4j.MDC;
import org.springframework.core.task.TaskDecorator;

class MdcTaskDecorator implements TaskDecorator {

    @Override
    public Runnable decorate(Runnable task) {
        Map<String, String> submittedContext = MDC.getCopyOfContextMap();

        return () -> {
            Map<String, String> previousContext = MDC.getCopyOfContextMap();
            try {
                if (submittedContext == null) {
                    MDC.clear();
                } else {
                    MDC.setContextMap(submittedContext);
                }
                task.run();
            } finally {
                if (previousContext == null) {
                    MDC.clear();
                } else {
                    MDC.setContextMap(previousContext);
                }
            }
        };
    }
}
```

Attach the decorator to the executor:

```java
executor.setTaskDecorator(new MdcTaskDecorator());
```

This example covers MDC only. If the application uses Micrometer Tracing, Observation, or Spring Security, use the corresponding context propagation mechanisms to carry all required context. MDC is only one slice of context and does not replace propagation for security or tracing.

## 12. Graceful Shutdown and In-Flight Tasks

When the application stops, the executor needs a policy for running and queued tasks. `ThreadPoolTaskExecutor` supports settings such as `setWaitForTasksToCompleteOnShutdown(true)` and `setAwaitTerminationSeconds(...)` to wait for tasks over a bounded period.

Points to decide:

- Stop accepting new tasks before shutdown?
- Wait for running tasks to complete or interrupt them?
- Does the maximum wait duration align with listener processing times?
- How will remaining queued tasks be handled if the timeout expires?
- How will incomplete publications be recovered on the next startup?

Graceful shutdown reduces interrupted tasks, but does not make an in-memory queue durable. If the process is killed abruptly or the wait timeout expires, tasks may remain unfinished. The Event Publication Registry and the application's recovery mechanism must be configured and tested so incomplete publications can be reprocessed.

Do not set an infinite shutdown wait. During rolling deployments, drain time must fit within the platform's termination grace period. If a listener routinely takes several minutes, consider splitting long-running work into a durable stateful workflow instead of tying up a pool thread for too long.

## 13. Do Virtual Threads Replace Thread Pools?

Virtual threads from Java 21 can reduce the overhead of managing many blocking I/O tasks. They help when an application has many listeners primarily waiting on networks or databases. However, virtual threads do not make CPUs faster and do not raise connection pool sizes, rate limits, or dependency throughput.

When considering virtual threads:

- Verify Java, Spring Boot, and Spring Framework version support for your configuration.
- Measure latency, throughput, memory, and concurrent calls before and after switching.
- Still bound concurrency toward databases and external APIs using connection pools, semaphores, or bulkheads.
- Audit blocking libraries and areas that may pin carrier threads for your Java version.
- Do not spawn unbounded waiting work merely because virtual threads are cheaper than platform threads.

Virtual threads are a different execution model from traditional platform thread pools. An executor suitable for virtual threads can be used per your platform, while still requiring backpressure and resource limits at dependencies. Choose based on benchmarks and workload characteristics rather than treating virtual threads as a default cure-all for every listener.

## 14. Observing Thread Pools and Event Backlogs

To evaluate an executor, monitor both thread utilization and event processing outcomes. Looking only at CPU or thread counts does not tell you where listeners are stalling.

Recommended metrics:

| Metric | Meaning |
| --- | --- |
| Pool size | Number of worker threads currently in the pool. |
| Active thread count | Number of threads actively executing tasks. |
| Queue depth | Number of tasks waiting to be processed. |
| Queue wait time | Time from task submission until execution starts. |
| Task execution duration | Listener execution duration. |
| Completed task count | Number of tasks completed per executor counters. |
| Rejected task count | Number of tasks rejected when the pool could accept no more. |
| Publication pending/oldest age | Count of incomplete publications and age of the oldest one. |
| Listener error rate | Proportion of listeners ending in failure. |

Use Micrometer/Actuator or custom instrumentation to export executor metrics to your monitoring system. Exact metric names depend on Spring Boot and Micrometer versions and how the executor is bound. With `ThreadPoolTaskExecutor`, values like active count, pool size, and queue size can be read from the executor; rejected counts typically need recording via a rejection handler or custom instrumentation.

Do not put `eventId`, `aggregateId`, or correlation IDs into metric tags due to high cardinality. Use logs/traces to investigate individual events, and metrics to track trends across bounded dimensions like executor, listener, or event type.

## 15. Alerting When a Pool Is Overloaded

Alerts should be based on trends and duration rather than a single instantaneous queue depth sample. Queues can spike briefly during bursts and drain afterward.

Conditions worth monitoring:

- Queue depth increases steadily without draining over a window.
- Active threads stay pinned at max size for an extended duration.
- Rejected task count increases.
- Queue wait time or listener duration p95/p99 exceeds SLO.
- Pending publications and oldest publication age rise simultaneously.
- Database pool or dependency latency/timeouts climb.

When an alert fires, locate the bottleneck before enlarging the pool. If the queue grows because the database has few connections, adding threads may only make more tasks wait on connections. If an external dependency rate-limits requests, raising concurrency may drive error rates higher. You may need to shed load, isolate pools, scale dependency capacity, or optimize the listener.

## 16. Testing Executors and Thread Pools

Tests should verify both async semantics and behavior under high load:

- **Async dispatch:** listeners run on configured executor threads rather than the request thread when async semantics are required.
- **After commit:** listeners trigger only after the source transaction commits.
- **Separate transaction:** listener mutations occur in the appropriate transaction.
- **Queue capacity:** when the pool is busy, tasks queue within configured bounds.
- **Rejection:** when pool and queue are full, the rejection policy executes and emits observable signals.
- **Concurrency limit:** concurrent listener executions do not exceed expected bounds.
- **Shutdown:** the application waits for tasks up to configured time and incomplete publications have a recovery path.
- **Context propagation:** MDC/trace context is present inside the listener and cleared after task completion.
- **Isolation:** slow workloads do not starve critical listeners when separate pools are designed.
- **Dependency saturation:** timeouts and bulkheads prevent listeners from holding resources indefinitely.

For asynchronous tests, do not use fixed `Thread.sleep` calls to guess when listeners finish. Use latches, futures, Awaitility, or suitable test synchronization with bounded timeouts. After-commit tests must run real transactions that actually commit instead of rolling back test transactions at method end.

## 17. Production Pool Tuning Workflow

When listeners slow down or backlogs grow, proceed in sequence:

1. Identify the executor and listener group using that pool.
2. Measure queue depth, active count, queue wait time, and listener duration.
3. Inspect CPU, database connection pools, and dependency latency/rate limits.
4. Pinpoint whether the bottleneck is CPU, I/O, queue, database, or external service.
5. Adjust one controlled set of parameters, such as queue capacity or max pool size.
6. Monitor throughput, error rates, rejections, publication age, and resource usage after the change.
7. Keep the new configuration if SLOs improve without overloading dependencies; otherwise roll back and address the root bottleneck.

Do not raise core size, max size, queue capacity, and timeouts all at once without data. Changing many variables simultaneously makes it hard to tell which change helped or hurt.

## 18. Common Mistakes

- Using an unbounded queue and letting backlogs grow until heap is exhausted.
- Increasing thread counts without considering database connection pools or external rate limits.
- Assuming `maxPoolSize` will be used even while the queue still has capacity.
- Using `CallerRunsPolicy` without realizing tasks can run on the submitting thread.
- Using `DiscardPolicy` or `DiscardOldestPolicy` for business events without a clear recovery mechanism.
- Assuming the executor queue serves as durable event storage.
- Sharing one pool between CPU-heavy and slow I/O listeners without testing isolation.
- Failing to propagate or clear MDC/context across reused threads.
- Not waiting for tasks on shutdown, or waiting indefinitely on shutdown.
- Treating virtual threads as a way to eliminate backpressure and dependency limits.
- Monitoring only thread counts while ignoring queue wait time, publication backlogs, and listener duration.

## Executor Design Checklist

- [ ] Identified which listeners run asynchronously and which actual executor Spring selects.
- [ ] Async support is enabled and configured appropriately for the Spring/Spring Modulith version.
- [ ] Core size, max size, and queue capacity are chosen based on workload measurements.
- [ ] Queue is bounded and paired with an explicit backpressure/rejection policy.
- [ ] Rejections do not silently drop business tasks.
- [ ] Pool sizing aligns with CPU, database connections, and dependency limits.
- [ ] Workloads with different profiles are capacity-isolated when isolation is needed.
- [ ] Listener transactions are short and avoid holding connections during long I/O waits where possible.
- [ ] Thread naming and context propagation support diagnostics.
- [ ] Graceful shutdown is time-bounded and pending publications have a recovery path.
- [ ] Metrics exist for pool, queue, rejections, listener duration, and publication backlogs.
- [ ] Integration tests cover after-commit, concurrency, rejection, shutdown, and context propagation.

Executors and thread pools form the execution foundation for asynchronous listeners. When pools are appropriately bounded, queues and rejections are explicitly managed, dependencies are protected with bulkheads, and the Event Publication Registry tracks incomplete work, a Spring Modulith application can process events more reliably under real production load.

## References

- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Framework — Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html)
- [Spring Framework — `@Async` Annotation Support](https://docs.spring.io/spring-framework/reference/integration/scheduling.html#scheduling-annotation-support-async)
- [Java — ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html)
