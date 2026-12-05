# Listener Load

In a Spring Modulith application, an application event can be listened to by multiple modules. As event volume grows, each listener consumes CPU time, threads, memory, database connections, and capacity on dependent services. A slow-processing listener or an unbounded executor can build a backlog, increase latency for other listeners, and prevent the system from responding reliably.

Managing listener load means tuning how events are executed, how many tasks run concurrently, queue capacity, work intake rates, and resource limits. The goal is to match throughput to the application's actual capacity, maintain predictable latency, and prevent one group of listeners from exhausting resources needed by other modules. In Spring Modulith, clearly understanding the differences among synchronous listeners, `@ApplicationModuleListener`, Spring executors, and the Event Publication Registry is essential to choosing the right control points.

## Objectives

After this lesson, you will be able to:

- Identify sources of load during application event publishing and processing.
- Distinguish the cost of synchronous and asynchronous listeners.
- Configure bounded thread and queue executors for `@ApplicationModuleListener`.
- Estimate concurrency from throughput and processing time.
- Design backpressure, rejection policies, and dependency resource limits.
- Prevent slow listeners from impacting other listeners or modules.
- Control ordering, duplicate events, batching, and traffic spikes.
- Monitor executor backlogs and incomplete publications in the Event Publication Registry.
- Test behavior under high load, full queues, and slow listeners.

## 1. What Makes Up Listener Load?

Publishing an event does more than invoke a single method. Spring must look up matching listeners; a listener may run immediately on the publishing thread or be dispatched to an executor. When a listener executes, it may open a transaction, query the database, make HTTP calls, write logs, serialize payloads, or emit further events.

Primary sources of load include:

- **Event emission rate:** the number of events published per second and spike amplitude.
- **Fan-out:** one event can be handled by multiple listeners; a producer emitting 100 events/second with 5 listeners can generate roughly 500 listener executions per second.
- **Processing duration:** the longer a listener takes, the longer it holds threads, transactions, and resources.
- **Concurrency:** the number of listeners running at the same time.
- **Queueing:** the number of tasks waiting for a free executor thread.
- **Dependent resources:** connection pools, HTTP connections, broker clients, CPU, heap, and database locks.
- **Retries and redeliveries:** a failing event can trigger extra executions and rapidly amplify load.

Distinguish event publish rate from listener completion rate. A producer can publish far faster than listeners can process. When that happens, backlogs grow steadily even though the intake API still responds normally.

## 2. Synchronous vs. Asynchronous Listeners

Synchronous listeners run on the event-publishing thread. The producer must wait for the listener to finish; listener execution time and exceptions can directly impact the publishing business flow. This fits when the listener's outcome is immediately needed to decide next steps or when the work is tiny and must remain consistent within the same thread.

Spring Modulith's `@ApplicationModuleListener` is designed for asynchronous, transaction-bound module handling. This annotation combines async semantics with `@TransactionalEventListener` at the `AFTER_COMMIT` phase and a new transaction for the listener. As a result, the listener processes only after the publishing transaction commits successfully and runs decoupled from the producer thread.

```java
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderProjectionListener {

    private final OrderProjection projection;

    OrderProjectionListener(OrderProjection projection) {
        this.projection = projection;
    }

    @ApplicationModuleListener
    void on(OrderConfirmed event) {
        projection.update(event.orderId());
    }
}
```

Asynchronous handling prevents the producer from waiting for completion, but it does not make the cost disappear. Listeners still require threads, transactions, and dependent resources. If events arrive faster than they are processed, the executor accumulates queued tasks. Therefore, async execution must be paired with concurrency bounds, queue limits, and overload policies.

Do not use async merely to hide a slow listener. Identify whether the listener is slow due to CPU, database queries, network, or locks; then choose appropriate algorithmic optimizations, batching, caching, pool sizing, or traffic limits.

## 3. Configuring a Bounded Executor

Spring handles `@Async` through its async infrastructure. With `@ApplicationModuleListener`, ensure async processing is enabled in the application and the intended executor is selected. You can declare a `ThreadPoolTaskExecutor` as the default executor:

```java
import java.util.concurrent.ThreadPoolExecutor;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
@EnableAsync
class ListenerExecutorConfiguration {

    @Bean(name = "taskExecutor")
    ThreadPoolTaskExecutor taskExecutor() {
        var executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(8);
        executor.setMaxPoolSize(16);
        executor.setQueueCapacity(500);
        executor.setKeepAliveSeconds(60);
        executor.setThreadNamePrefix("event-listener-");
        executor.setRejectedExecutionHandler(
            new ThreadPoolExecutor.AbortPolicy()
        );
        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(30);
        return executor;
    }
}
```

This is an illustrative configuration, not optimal parameters for every application. Naming the bean `taskExecutor` lets Spring async discover the default executor by convention. If the application has multiple `TaskExecutor` beans, configure `AsyncConfigurer` to choose the default executor explicitly instead of relying on Spring's auto-detection. Inspect your actual Spring Boot and library configurations, as some executor beans may also serve MVC, scheduling, or background tasks.

Key parameters:

| Parameter | Effect |
|---|---|
| `corePoolSize` | Number of threads maintained under low or normal load |
| `maxPoolSize` | Maximum thread limit when load increases and the queue reaches its expansion condition |
| `queueCapacity` | Number of tasks that can wait before the executor rejects or applies another policy |
| `keepAliveSeconds` | Duration excess threads above core size remain alive while idle |
| `threadNamePrefix` | Helps identify listener threads in logs and thread dumps |
| `RejectedExecutionHandler` | Determines behavior when no more tasks can be accepted |
| shutdown settings | Specifies how long to wait for tasks to finish on application stop |

With `ThreadPoolExecutor`, while active threads are below core pool size, the executor normally creates new threads; after that, tasks go into the queue; only once the queue is full does it expand up to max pool size; if both queue and pool are full, the rejection policy applies. Consequently, an overly large queue can prevent the executor from ever scaling up to `maxPoolSize` during load spikes while inflating wait latency.

## 4. Estimating Concurrency and Processing Capacity

There is no single thread pool size right for every listener type. Start from event arrival rate, processing duration, and dependent resource capacity.

Little's Law describes the relationship between average tasks in the system, arrival rate, and residence time:

\[
L = \lambda \times W
\]

Where `W` is the average time a task spends in the system, including both waiting and processing. To estimate how many listeners execute concurrently, use the average processing time `S`:

- `L`: average number of tasks currently processing or waiting in the system.
- `λ`: task arrival rate, such as listener invocations per second.
- `W`: average time a task stays in the system, including wait time and execution time.

For example, a listener receiving 40 invocations per second that takes an average of 250 ms to execute, excluding queue wait time. The approximate number of concurrently executing tasks needed at steady state is:

\[
C_{active} \approx \lambda \times S = 40 \times 0.25 = 10
\]

The number 10 is only an average-load estimate. It does not account for bursts, processing time variance, retries, GC pauses, or database limits. If each invocation holds a database connection for the full 250 ms, the connection pool must cover that concurrency alongside other workloads. If an external service tolerates only 6 concurrent requests, increasing the listener pool to 16 can overload downstream instead of raising throughput.

For CPU-bound listeners, concurrency typically starts near the CPU cores allocatable to the workload and is tuned via benchmarks. For I/O-bound listeners, more threads than cores may be needed since threads spend time waiting on network or database; however, practical limits are connection pools and dependency capacity. Scale incrementally while watching throughput, latency, CPU, pool wait, and error rates.

## 5. Queue Capacity and Backpressure

An executor queue absorbs short bursts. It does not create extra processing capacity. If arrival rate stays above completion rate, the queue will fill regardless of its size; a large queue only delays overload and makes messages wait longer.

A simple approximation for queue wait time is:

\[
T_{queue} \approx \frac{Q}{C} \times S
\]

Where `Q` is queued tasks, `C` is active worker threads, and `S` is average processing time. This holds approximately when task durations are relatively uniform and workers run steadily; real traffic has more complex distributions and bursts.

Backpressure is the practice of slowing down or rejecting incoming work as the system nears capacity. Common options for listeners:

- Bounded queues to absorb bursts over a defined window.
- Rejection policies to avoid unbounded intake when pool and queue are full.
- Concurrency limits on listeners or external dependencies.
- Rate limits at producers or gateways when intake can be throttled.
- Retries with backoff to avoid adding load while dependencies are failing.
- Durable brokers or publication persistence so rejected or interrupted work can be recovered after rejection or restart.

`AbortPolicy` throws `RejectedExecutionException` when the executor cannot accept a task. This is a clear signal for the system to handle overload and observe rejections. `CallerRunsPolicy` executes the task on the submitting thread, creating natural backpressure, though it can slow down the event-emitting flow or post-commit callbacks. `DiscardPolicy` and `DiscardOldestPolicy` can drop tasks; never use them for business listeners without an independent durable storage and recovery mechanism.

When using `@ApplicationModuleListener`, test actual behavior when the executor rejects tasks: where the exception propagates, how the publication registry records status, and how the task can be recovered. Do not assume every rejection automatically becomes an incomplete publication without verifying the semantics of your version and configuration.

## 6. Isolating Load Across Listener Groups

A single shared executor is easy to manage, but one slow listener can occupy every thread and stall other listeners. For example, an email-sending listener backed up by a slow mail provider can delay projection updates or inventory processing.

Group listeners by load profile and criticality:

| Listener Group | Characteristics | Recommended Policy |
|---|---|---|
| Projection updates | Short database I/O, high volume | Moderate pool, batching if suitable, watch DB pool |
| External service calls | I/O-bound, variable latency | Timeouts, concurrency caps per downstream, retries with backoff |
| Heavy computation | CPU-bound | Dedicated pool near allocated cores, bounded queue |
| Email/notification delivery | Can be slow and non-blocking to core business | Dedicated pool or separate broker, retries and rate limits |
| High-priority work | Needs low latency | Dedicated pool or quota; prevent background jobs from starving resources |

If multiple executors are needed, explicitly configure which executor each listener group uses via an appropriate async mechanism. `@ApplicationModuleListener` relies on Spring's async semantics; when selecting executors per listener, you can design custom composed annotations or dedicated listener adapters built on `@Async` and `@TransactionalEventListener`. Preserve post-commit execution, transactional listener behavior, and Event Publication Registry tracking if business logic depends on those semantics. Do not tack on an arbitrary async annotation assuming all `@ApplicationModuleListener` behavior remains intact.

Do not create a dedicated thread pool for every event type when there are many event types. Each pool carries its own threads, queues, metrics, and shutdown lifecycle; too many small pools complicate configuration and fragment resources. Split pools only when there are clear differences in SLA, load, or priority.

## 7. Limiting Dependent Resources

Thread pools are not the only bottleneck. A listener may hold transactions and database connections, invoke HTTP clients, read files, or publish further messages. Increasing threads without increasing dependency capacity simply moves the queue from the executor into the connection pool or external service.

For instance, if an executor has 24 threads while the datasource has 10 connections, at most 10 listeners can use the database concurrently; remaining threads wait for connections and inflate latency. If an HTTP client has an 8-connection pool per host, setting listener concurrency to 32 builds wait queues inside the HTTP client.

Practical rules:

- Set timeouts on all network calls and potentially long-running queries.
- Align listener concurrency with connection pools and downstream quotas.
- Use bulkheads to isolate unreliable external services.
- Limit concurrent requests per tenant or task type when fairness is required.
- Do not hold a database transaction open while waiting on a long HTTP call if steps can be separated.
- Reduce query counts using batching or suitable projections while keeping transaction boundaries intact.
- Avoid chaining listeners that trigger unbounded cascades of events.

## 8. Batching and Coalescing Events When Appropriate

Some events represent fine-grained updates that can be grouped. For example, a dashboard projection listener might receive multiple `OrderLineChanged` events for the same order in a short span. Instead of updating the projection per event, you can collect order IDs and load the latest state in a batch.

Batching reduces database and network call overhead, but adds collection wait latency and can alter semantics. Do not batch events if each event represents an independent financial transaction, if individual event order matters, or if consumers must observe every transition.

Coalescing is only appropriate when the final outcome can be computed from the latest state. For instance, updating an aggregate cache can skip intermediate updates; sending payment notifications cannot collapse two separate payments into one.

When implementing batching:

- Set maximum batch size and maximum wait time limits.
- Retain event ID lists for traceability and deduplication.
- Define how partial batch failures are handled.
- Do not mark all publications successful if any event has not been processed per contract.
- Benchmark throughput and latency across batch sizes to find the balance.

## 9. Ordering and Idempotency Under High Load

Asynchronous listeners can process multiple events concurrently. An earlier published event is not guaranteed to finish first, especially when listener execution times vary. If two events for the same aggregate run in parallel, a newer event's state could be overwritten by an older event.

If business logic requires ordering:

- Include aggregate ID and sequence/version in events.
- Use conditional updates or optimistic locking to reject stale versions.
- Serialize processing by aggregate key or partition when the transport supports it.
- Limit global concurrency only when truly required; doing so can sharply cut throughput.
- Design listeners to be idempotent since retries and recovery may redeliver events.

For example, `OrderStatusChanged` version 12 must not overwrite a projection that already applied version 13. The listener should check the current version and apply updates only when the event is newer according to domain rules. If a sequence gap is detected, query the aggregate or trigger replay by policy rather than waiting indefinitely.

## 10. Event Publication Registry and Backlogs

The Event Publication Registry tracks publications per listener. It helps identify which listeners finished and which publications remain incomplete, especially when a listener fails or the application shuts down. However, the registry is not a thread pool and does not replace the executor queue.

Distinguish two kinds of backlogs:

| Backlog | Meaning | Where to Observe |
|---|---|---|
| Executor queue | Tasks submitted but without a free thread to execute yet | Executor metrics and thread pool instrumentation |
| Incomplete publication | Publications not yet marked completed by the listener | Event Publication Registry and `IncompleteEventPublications` |

A listener may be sitting in the executor queue without the publication being marked failed yet. An incomplete publication may represent a listener that ran and failed, or work requiring resubmission after restart. Do not infer executor queue depth from incomplete publication count.

With a persistent registry, incomplete publications can be queried and recovered in a controlled manner. Resubmission reruns the listener; if the listener is not idempotent, recovery can duplicate side effects. Enforce retry budgets, backoff, and an age threshold before automatically resubmitting. When running multiple instances, coordinate claiming/recovery so the same publication is not re-dispatched concurrently by multiple workers.

## 11. Controlling Traffic Spikes

Bursts can occur after application restarts, broker reconnections, batch imports, or a dependency recovering. Processing the entire backlog immediately can overwhelm the database and external services.

Burst-mitigation techniques:

- Cap concurrent listener executions.
- Use bounded queues with observable rejection policies.
- Throttle the resubmission rate of incomplete publications.
- Apply backoff and jitter to retries.
- Enforce rate limits per downstream or tenant.
- Distribute work by key/partition when supported by the broker.
- Prioritize critical events if the system has an explicit priority mechanism.
- Stagger consumer or scheduler startup in groups rather than enabling all at once.

Do not set huge queue capacities to hide producers consistently outpacing consumers. If queues grow persistently, safely scale processing capacity, shed or throttle incoming load, or offload suitable work to a durable broker.

## 12. Load Testing and Overload Behavior

Performance tests should reflect realistic production distributions: event size, fan-out, failure rates, dependency latency, and bursts. A test publishing empty events to measure dispatch speed does not represent listeners running transactions and I/O.

| Scenario | What to Verify |
|---|---|
| Low steady load | Thread pool does not spawn excess threads and latency meets targets |
| Load at expected capacity | Throughput and queue depth remain stable |
| Load exceeding capacity | Queue hits its bound and rejection/backpressure activates cleanly |
| Unusually slow listener | Pool and queue do not grow unbounded; alerts trigger |
| Slow downstream | Timeouts and concurrency limits protect connection pools |
| Elevated retries | Backoff/jitter prevents retry storms |
| Multiple listeners on one event | Fan-out load and publication states are observed individually |
| Shutdown with queued tasks | Waiting, stopping, or recovery behavior matches policy |
| Resubmitting incomplete publications | No duplicate side effects and recovery rate is throttled |
| Concurrent events for same aggregate | Version/sequence checks prevent stale overwrites |

In integration tests, use a real executor with a small queue to easily trigger rejection and verify behavior. In load tests, track latency percentiles, queue wait, CPU, heap, GC, database pools, and downstream services. Do not rely solely on average throughput; p95/p99 latency and backlog age usually reveal trouble sooner.

## 13. Observing Listener Load

Monitor the executor and the Event Publication Registry as two separate layers.

**Executor metrics:**

- Pool size, core size, and max size.
- Active thread count.
- Queue depth and queue capacity.
- Completed task count.
- Rejection or caller-runs counts.
- Queue wait time and listener execution duration.

**Event processing metrics:**

- Event arrival rate and listener invocation rate by event type/listener.
- Completion throughput and error rate.
- Incomplete publication count and age of the oldest publication.
- Retry/resubmit counts and recovery outcomes.
- Listener transaction duration and dependency call duration.
- Average fan-out and load skew across listeners.

Logs should capture event ID, listener name, event type, start/end timestamps, queue wait, execution duration, and correlation ID. Avoid using event ID or aggregate ID as high-cardinality metric labels; use stable labels like listener, event type, outcome, and dependency.

Key warning signs to watch:

| Symptom | Possible Cause | Investigation Direction |
|---|---|---|
| Active threads pinned at max | Under-provisioned pool or blocked listeners | Thread dumps, dependency latency, and pool sizing |
| Queue depth rising steadily | Arrival rate exceeds completion rate | Fan-out, processing duration, bursts, and downstream capacity |
| Rejections increasing | Queue and pool are full | Backpressure, producer throttling, and recovery policy |
| High CPU, growing queue | CPU-bound listener or heavy serialization | CPU profiling, reduce per-event work or batch |
| Low CPU but high active threads | Threads blocked waiting on I/O or locks | Database/HTTP pools, timeouts, and lock contention |
| Incomplete publications rising | Listener failures or recovery falling behind | Exceptions, retries, and registry storage |
| High p99 with normal throughput | Certain listeners or events take much longer | Break down by listener and event type |

## 14. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Unbounded executor | Threads and memory grow unchecked | Bounded pools and queues |
| Oversized queue | High wait latency and hard-to-drain backlogs | Size capacity to SLA and realistic bursts |
| Raising max pool without checking downstream | Database or external API overloads | Align concurrency with connection pools/quotas |
| Sharing one pool across very different workloads | Slow listeners starve critical listeners | Isolate by workload/SLA group |
| Using `DiscardPolicy` for business events | Tasks lost with no recovery signal | Explicit rejection and publication tracking |
| Retrying too aggressively on failing dependencies | Retry storms and amplified load | Backoff, jitter, timeouts, and circuit breakers |
| Looking only at thread count | Misses queue wait, dependency wait, and incomplete publications | Track the entire task lifecycle |
| Assuming async preserves event order | Aggregate state gets overwritten out of order | Sequence numbers, idempotency, and partitioning |
| Resubmitting entire backlog at once | Post-restart traffic burst | Throttle and cap recovery concurrency |

## 15. Listener Load Tuning Workflow

```mermaid
flowchart TD
    A[Measure event arrival and listener completion] --> B{Is backlog growing continuously?}
    B -->|No| C[Monitor latency and resources]
    B -->|Yes| D[Measure queue wait and execution time]
    D --> E{CPU-bound?}
    E -->|Yes| F[Profile CPU and optimize work]
    E -->|No| G[Check DB/HTTP pools and dependency latency]
    F --> H[Tune bounded concurrency]
    G --> H
    H --> I[Set queue capacity and rejection policy]
    I --> J[Load test and verify backpressure]
    J --> K[Monitor executor and incomplete publications]
```

Managing listener load starts with measuring arrival rate, completion rate, and processing duration. Configure bounded executors, choose concurrency based on CPU and dependency capacity, size queues appropriately for bursts, and define clear overload behavior. Combine idempotency, bounded retries, and the Event Publication Registry for safe recovery. As traffic evolves, tune using observed queue wait, latency, rejections, and actual backlogs rather than simply adding threads.

## References

- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Framework — Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html)
- [Spring Framework — `@Async` Annotation Support](https://docs.spring.io/spring-framework/reference/integration/scheduling.html#scheduling-annotation-support-async)
- [Java — ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html)
