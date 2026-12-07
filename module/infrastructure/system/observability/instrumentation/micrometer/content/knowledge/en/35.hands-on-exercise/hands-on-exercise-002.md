# Encapsulate Queue Instrumentation with a MeterBinder Having a Clear Lifecycle

In a background processing application, a queue is where tasks wait before workers execute them. When a queue grows rapidly, the system needs to know how many tasks are waiting, how many tasks have been accepted, how many tasks were rejected, and the processing outcomes. These metrics help detect under-provisioned workers, full queues, or failing tasks.

This hands-on exercise builds a bounded queue and encapsulates its telemetry in a `MeterBinder`. The binder registers Gauges to read queue depth and FunctionCounters to read cumulative counters. State is kept in the same bean as the queue, has a clear lifecycle, and can be read by multiple registries without creating duplicate meters within the same registry.

This lesson belongs to the Synthesis Practice chapter of the Micrometer module, focusing on Counter, Gauge, Timer, DistributionSummary, controlled tags, Spring Boot integration, and exporting metrics to a monitoring system. The focus here is designing a MeterBinder that is reusable, safe at runtime, and easy to test.

## Expected Outcomes

After this hands-on exercise, you will have an `InstrumentedTaskQueue` component that:

- Holds a bounded queue and its state counters in the same object.
- Implements `MeterBinder` and registers meters in `bindTo(MeterRegistry)`.
- Exports the `worker.queue.depth` and `worker.queue.capacity` Gauges.
- Exports FunctionCounters for accepted, rejected, dequeued, completed, and failed tasks.
- Uses a `queue` tag with a stable set of values, containing no task ID or request ID.
- Can be automatically bound by Spring Boot to managed registries.
- Can be explicitly bound when using Micrometer standalone.
- Does not hold a Timer or Counter handle belonging to a single registry in a shared field.
- Has tests for queue behavior, meter values, and repeated binding.

## Practice Scenario

A service has an `orders` queue with a capacity of 3. Producers submit tasks to the queue; workers poll tasks and execute them. When the queue is full, new tasks are rejected. After each execution finishes, the system increments completed or failed.

~~~mermaid
flowchart LR
    P[Producer] --> Q[Queue orders, capacity 3]
    Q -->|poll| W[Worker]
    W -->|success| C[completed]
    W -->|exception| F[failed]
    Q -->|full| R[rejected]
    Q --> M[MeterBinder]
    M --> G[Gauge and FunctionCounter]
~~~

| Action | Business outcome | Metric changes |
|---|---|---|
| Submit task A | Queue accepts task | depth +1, accepted +1 |
| Submit tasks B and C | Queue accepts two more tasks | depth +2, accepted +2 |
| Submit task D | Queue is full, task rejected | rejected +1, depth unchanged |
| Worker polls task A | Task leaves queue | depth -1, dequeued +1 |
| Task A runs successfully | Processing complete | completed +1 |
| Task B throws exception | Processing failed | failed +1 |

Metrics are operational data. Do not put task contents, order IDs, user IDs, or request IDs into meter names or tags. The tag `queue=orders` is a stable value; if there are multiple queues, only use pre-configured queue names.

## Metric Design

| Metric | Meter type | Meaning |
|---|---|---|
| `worker.queue.depth` | Gauge | Number of tasks currently waiting |
| `worker.queue.capacity` | Gauge | Maximum capacity of the queue |
| `worker.queue.tasks.accepted` | FunctionCounter | Total tasks accepted by the queue |
| `worker.queue.tasks.rejected` | FunctionCounter | Total tasks rejected |
| `worker.queue.tasks.dequeued` | FunctionCounter | Total tasks polled from the queue by workers |
| `worker.queue.tasks.completed` | FunctionCounter | Total tasks processed successfully |
| `worker.queue.tasks.failed` | FunctionCounter | Total tasks that failed processing |

Gauges reflect the current state. FunctionCounters read monotonically increasing cumulative variables; the registry pulls the value when collecting metrics. Therefore, the state must outlive the meters and must not be arbitrarily reset during scrapes.

`FunctionCounter` is suitable when the component already owns a cumulative counter and wants Micrometer to read that value. If you prefer to call `increment()` directly on a meter, you can use `Counter`; however, when a `MeterBinder` is bound to multiple registries, holding a single Counter handle in a field will not represent all registries. This exercise uses FunctionCounter so that every registry registering the meters reads the same underlying state.

## Step 1: Create the Bounded Queue and Instrumentation State

Create the `InstrumentedTaskQueue` class. The queue uses `ArrayBlockingQueue` for fixed capacity. The depth counter is updated on submit and poll; cumulative counters use `AtomicLong`.

~~~java
import java.util.Objects;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;

public final class InstrumentedTaskQueue {

    private final ArrayBlockingQueue<Runnable> queue;
    private final int capacity;

    private final AtomicInteger depth = new AtomicInteger();
    private final AtomicLong accepted = new AtomicLong();
    private final AtomicLong rejected = new AtomicLong();
    private final AtomicLong dequeued = new AtomicLong();
    private final AtomicLong completed = new AtomicLong();
    private final AtomicLong failed = new AtomicLong();

    public InstrumentedTaskQueue(int capacity) {
        if (capacity <= 0) {
            throw new IllegalArgumentException("capacity must be positive");
        }

        this.capacity = capacity;
        this.queue = new ArrayBlockingQueue<>(capacity);
    }

    public boolean submit(Runnable task) {
        Objects.requireNonNull(task, "task");

        // Increment before offer so a consumer cannot decrement depth before
        // the producer increments it. Roll back immediately if the queue is full.
        depth.incrementAndGet();

        if (!queue.offer(task)) {
            depth.decrementAndGet();
            rejected.incrementAndGet();
            return false;
        }

        accepted.incrementAndGet();
        return true;
    }

    public Runnable poll() {
        Runnable task = queue.poll();

        if (task != null) {
            depth.decrementAndGet();
            dequeued.incrementAndGet();
        }

        return task;
    }

    public void recordCompleted() {
        completed.incrementAndGet();
    }

    public void recordFailed() {
        failed.incrementAndGet();
    }

    public boolean runNext() {
        Runnable task = poll();

        if (task == null) {
            return false;
        }

        try {
            task.run();
            recordCompleted();
        }
        catch (RuntimeException exception) {
            recordFailed();
            throw exception;
        }

        return true;
    }

    public int depth() {
        return depth.get();
    }

    public int capacity() {
        return capacity;
    }

    public long accepted() {
        return accepted.get();
    }

    public long rejected() {
        return rejected.get();
    }

    public long dequeued() {
        return dequeued.get();
    }

    public long completed() {
        return completed.get();
    }

    public long failed() {
        return failed.get();
    }
}
~~~

### Why Update Depth Before Offer?

The producer must increment `depth` before the task becomes available in the queue. If incremented after `offer`, another consumer could poll the task and decrement depth before the producer increments it, producing a temporary negative value.

By incrementing first and rolling back if the queue rejects, a sample might briefly observe depth incremented just before `offer` completes. This is a minor point-in-time inaccuracy of a Gauge in a concurrent system; the value stabilizes once the operation finishes. If business logic requires an absolutely consistent snapshot, synchronize both the queue operation and the counter, while measuring lock contention cost.

`ArrayBlockingQueue` is bounded and `offer` returns `false` when full. Do not increment `accepted` if the task is rejected. Do not increment `dequeued` if `poll` returns `null`.

`runNext()` is just a way to simulate a worker so the exercise is self-contained. In a real system, an executor might poll tasks in its own worker loop; in that case, increment `completed` or `failed` wherever execution finishes.

## Step 2: Implement MeterBinder

`MeterBinder` defines the `bindTo(MeterRegistry)` method. Each registry receives a bind call and manages its own meters. The binder only needs to register meters from the queue's state; it should not store a single Gauge or FunctionCounter handle and share it across multiple registries.

~~~java
import io.micrometer.core.instrument.FunctionCounter;
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.binder.MeterBinder;

import java.util.Objects;

public final class InstrumentedTaskQueueMetrics implements MeterBinder {

    private final String queueName;
    private final InstrumentedTaskQueue queue;

    public InstrumentedTaskQueueMetrics(
        String queueName,
        InstrumentedTaskQueue queue
    ) {
        this.queueName = Objects.requireNonNull(queueName, "queueName");
        this.queue = Objects.requireNonNull(queue, "queue");
    }

    @Override
    public void bindTo(MeterRegistry registry) {
        Gauge.builder(
                "worker.queue.depth",
                queue,
                InstrumentedTaskQueue::depth
            )
            .description("Number of tasks currently waiting in the queue")
            .baseUnit("tasks")
            .tag("queue", queueName)
            .register(registry);

        Gauge.builder(
                "worker.queue.capacity",
                queue,
                InstrumentedTaskQueue::capacity
            )
            .description("Maximum capacity of the queue")
            .baseUnit("tasks")
            .tag("queue", queueName)
            .register(registry);

        FunctionCounter.builder(
                "worker.queue.tasks.accepted",
                queue,
                q -> q.accepted()
            )
            .description("Total tasks accepted by the queue")
            .baseUnit("tasks")
            .tag("queue", queueName)
            .register(registry);

        FunctionCounter.builder(
                "worker.queue.tasks.rejected",
                queue,
                q -> q.rejected()
            )
            .description("Total tasks rejected by the queue")
            .baseUnit("tasks")
            .tag("queue", queueName)
            .register(registry);

        FunctionCounter.builder(
                "worker.queue.tasks.dequeued",
                queue,
                q -> q.dequeued()
            )
            .description("Total tasks taken from the queue")
            .baseUnit("tasks")
            .tag("queue", queueName)
            .register(registry);

        FunctionCounter.builder(
                "worker.queue.tasks.completed",
                queue,
                q -> q.completed()
            )
            .description("Total tasks processed successfully")
            .baseUnit("tasks")
            .tag("queue", queueName)
            .register(registry);

        FunctionCounter.builder(
                "worker.queue.tasks.failed",
                queue,
                q -> q.failed()
            )
            .description("Total tasks that failed processing")
            .baseUnit("tasks")
            .tag("queue", queueName)
            .register(registry);
    }
}
~~~

All meters share the `queue` tag to allow querying per queue. `queueName` must be a stable configured name, such as `orders`, `emails`, or `notifications`. Do not use task names or per-invocation generated IDs as tag values, as this creates high cardinality.

### Why Does the Binder Not Store Meter Handles?

Spring Boot may bind a `MeterBinder` to multiple registries. Each registry needs to create meters according to its own naming convention and configuration. If the binder stored a `Gauge` or `FunctionCounter` handle in a field, that field would only represent one registry and would be overwritten on subsequent binds.

Here, the binder only holds the queue state and queue name. Each time `bindTo` receives a registry, it registers meters into that registry. Re-registering the same Meter ID within the same registry is handled by the registry as an existing meter rather than creating a distinct new series.

Micrometer Gauges typically hold weak references to the measured object. The binder holds a strong reference to the queue via the `queue` field, and the Spring bean keeps the binder alive while the application runs. Thus, the queue state is not garbage collected while the meters are still in use.

## Step 3: Register the Binder in Spring Boot

Create beans for the queue and binder:

~~~java
import io.micrometer.core.instrument.binder.MeterBinder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class QueueMetricsConfiguration {

    @Bean
    InstrumentedTaskQueue ordersQueue() {
        return new InstrumentedTaskQueue(3);
    }

    @Bean
    MeterBinder ordersQueueMetrics(InstrumentedTaskQueue ordersQueue) {
        return new InstrumentedTaskQueueMetrics("orders", ordersQueue);
    }
}
~~~

Spring Boot automatically discovers beans of type `MeterBinder` and binds them to managed registries. When the application has a Prometheus registry, the queue's meters can appear on `/actuator/prometheus`. When the application has another registry, the binder may also be invoked for that registry.

Do not manually call `bindTo` for a bean that Spring Boot already auto-binds. If you both auto-bind and manually bind, the registry still manages duplicate Meter IDs within the same registry, but the configuration becomes confusing and tests might accidentally inspect the wrong registry.

### When Using Micrometer Standalone

In an application without Spring Boot, create a registry and bind explicitly:

~~~java
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;

InstrumentedTaskQueue queue = new InstrumentedTaskQueue(3);
InstrumentedTaskQueueMetrics binder =
    new InstrumentedTaskQueueMetrics("orders", queue);

SimpleMeterRegistry registry = new SimpleMeterRegistry();
binder.bindTo(registry);
~~~

With this approach, the registry lifecycle is managed by the application. When the application or test ends, close the registry if the implementation supports `close()`.

## Step 4: Run the Scenario and Observe Metrics

Use a queue with capacity 3:

~~~java
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;

InstrumentedTaskQueue queue = new InstrumentedTaskQueue(3);
SimpleMeterRegistry registry = new SimpleMeterRegistry();
new InstrumentedTaskQueueMetrics("orders", queue).bindTo(registry);

queue.submit(() -> System.out.println("task A"));
queue.submit(() -> System.out.println("task B"));
queue.submit(() -> System.out.println("task C"));

boolean accepted = queue.submit(() -> System.out.println("task D"));
// accepted == false because the queue is full.

queue.runNext(); // A completes.
queue.runNext(); // B completes.

double currentDepth = registry.get("worker.queue.depth")
    .tag("queue", "orders")
    .gauge()
    .value();
// currentDepth == 1.0

registry.close();
~~~

After two tasks complete, the expected state is:

| Metric | Value |
|---|---:|
| `worker.queue.depth{queue="orders"}` | 1 |
| `worker.queue.capacity{queue="orders"}` | 3 |
| `worker.queue.tasks.accepted{queue="orders"}` | 3 |
| `worker.queue.tasks.rejected{queue="orders"}` | 1 |
| `worker.queue.tasks.dequeued{queue="orders"}` | 2 |
| `worker.queue.tasks.completed{queue="orders"}` | 2 |
| `worker.queue.tasks.failed{queue="orders"}` | 0 |

The counters are cumulative. The depth Gauge can go up or down. If the queue is recreated when the application restarts, in-memory counters start again from 0; a Prometheus backend handles counter resets when using the `rate()` function.

### Testing a Failed Task

~~~java
InstrumentedTaskQueue failureQueue = new InstrumentedTaskQueue(1);
failureQueue.submit(() -> {
    throw new IllegalStateException("simulated failure");
});

try {
    failureQueue.runNext();
}
catch (IllegalStateException expected) {
    // The worker or caller decides how to handle the error.
}
~~~

After the task fails:

- `depth` decreases because the task was removed from the queue.
- `dequeued` increments.
- `failed` increments.
- `completed` does not increment.

This distinction is important: a task leaving the queue does not mean it completed successfully.

## Step 5: Test the Binder and Queue Behavior

Use `SimpleMeterRegistry` to verify Meter IDs, tags, and readable values. The first test verifies a full queue and task processing:

~~~java
import io.micrometer.core.instrument.FunctionCounter;
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class InstrumentedTaskQueueMetricsTest {

    @Test
    void exposesQueueStateAndMonotonicCounters() {
        InstrumentedTaskQueue queue = new InstrumentedTaskQueue(2);
        InstrumentedTaskQueueMetrics binder =
            new InstrumentedTaskQueueMetrics("orders", queue);

        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        binder.bindTo(registry);

        assertTrue(queue.submit(() -> { }));
        assertTrue(queue.submit(() -> { }));
        assertFalse(queue.submit(() -> { }));

        Gauge depth = registry.get("worker.queue.depth")
            .tag("queue", "orders")
            .gauge();

        Gauge capacity = registry.get("worker.queue.capacity")
            .tag("queue", "orders")
            .gauge();

        FunctionCounter accepted = registry.get("worker.queue.tasks.accepted")
            .tag("queue", "orders")
            .functionCounter();

        FunctionCounter rejected = registry.get("worker.queue.tasks.rejected")
            .tag("queue", "orders")
            .functionCounter();

        assertEquals(2.0, depth.value());
        assertEquals(2.0, capacity.value());
        assertEquals(2.0, accepted.count());
        assertEquals(1.0, rejected.count());

        assertTrue(queue.runNext());

        assertEquals(1.0, depth.value());
        assertEquals(1.0, registry.get("worker.queue.tasks.dequeued")
            .tag("queue", "orders")
            .functionCounter()
            .count());
        assertEquals(1.0, registry.get("worker.queue.tasks.completed")
            .tag("queue", "orders")
            .functionCounter()
            .count());

        registry.close();
    }
}
~~~

The second test verifies that failures are counted separately:

~~~java
@Test
void countsFailedTaskWithoutCountingItAsCompleted() {
    InstrumentedTaskQueue queue = new InstrumentedTaskQueue(1);
    SimpleMeterRegistry registry = new SimpleMeterRegistry();

    new InstrumentedTaskQueueMetrics("orders", queue).bindTo(registry);

    queue.submit(() -> {
        throw new IllegalStateException("expected");
    });

    try {
        queue.runNext();
    }
    catch (IllegalStateException expected) {
        // The failure was recorded on the queue; the test continues checking metrics.
    }

    assertEquals(0.0, registry.get("worker.queue.depth")
        .tag("queue", "orders").gauge().value());

    assertEquals(1.0, registry.get("worker.queue.tasks.failed")
        .tag("queue", "orders").functionCounter().count());

    assertEquals(0.0, registry.get("worker.queue.tasks.completed")
        .tag("queue", "orders").functionCounter().count());

    registry.close();
}
~~~

The test does not need sleep because FunctionCounter reads the AtomicLong directly. Each call to `count()` retrieves the current state value.

## Step 6: Test Repeated Binding and Multiple Registries

A binder should work properly when bound to each registry. The following test binds the same binder to two `SimpleMeterRegistry` instances and verifies that both see the same state:

~~~java
@Test
void canBindSameStateToMultipleRegistries() {
    InstrumentedTaskQueue queue = new InstrumentedTaskQueue(5);
    InstrumentedTaskQueueMetrics binder =
        new InstrumentedTaskQueueMetrics("orders", queue);

    SimpleMeterRegistry firstRegistry = new SimpleMeterRegistry();
    SimpleMeterRegistry secondRegistry = new SimpleMeterRegistry();

    binder.bindTo(firstRegistry);
    binder.bindTo(secondRegistry);

    queue.submit(() -> { });

    assertEquals(1.0, firstRegistry.get("worker.queue.depth")
        .tag("queue", "orders").gauge().value());

    assertEquals(1.0, secondRegistry.get("worker.queue.depth")
        .tag("queue", "orders").gauge().value());

    firstRegistry.close();
    secondRegistry.close();
}
~~~

You can bind the same binder twice to a single registry to verify that the registry does not turn meters with the same ID into two independent meters:

~~~java
@Test
void repeatedBindingDoesNotCreateDuplicateMeterIds() {
    InstrumentedTaskQueue queue = new InstrumentedTaskQueue(5);
    InstrumentedTaskQueueMetrics binder =
        new InstrumentedTaskQueueMetrics("orders", queue);

    SimpleMeterRegistry registry = new SimpleMeterRegistry();

    binder.bindTo(registry);
    int meterCountAfterFirstBind = registry.getMeters().size();

    binder.bindTo(registry);

    assertEquals(meterCountAfterFirstBind, registry.getMeters().size());

    registry.close();
}
~~~

This test verifies registry behavior with duplicate Meter IDs. In an application, you should still let the framework manage the bind lifecycle and avoid manually invoking the binder multiple times if Spring Boot already auto-binds it.

## Step 7: Verify with Actuator and Prometheus

If using Spring Boot and a Prometheus registry, expose the required endpoints:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,metrics,prometheus
~~~

Query the Gauge by its canonical name:

~~~bash
curl -s "http://localhost:8080/actuator/metrics/worker.queue.depth?tag=queue:orders"
~~~

Query the rejected counter:

~~~bash
curl -s "http://localhost:8080/actuator/metrics/worker.queue.tasks.rejected?tag=queue:orders"
~~~

Read the Prometheus exposition:

~~~bash
curl -s "http://localhost:8080/actuator/prometheus"
~~~

Prometheus may normalize dots to underscores and add suffixes based on meter type/unit. Therefore, search for the metric in the raw exposition instead of assuming the exported name matches the builder name. Actuator looks up metrics by the canonical Meter ID name.

Some PromQL queries after confirming the actual names in the exposition:

~~~promql
worker_queue_depth{queue="orders"}
~~~

~~~promql
rate(worker_queue_tasks_rejected_total{queue="orders"}[5m])
~~~

~~~promql
rate(worker_queue_tasks_completed_total{queue="orders"}[5m])
~~~

The PromQL names above are illustrative following the Prometheus naming convention. Verify against the application's export endpoint before putting them into dashboards or alerts.

## Step 8: Evaluate Lifecycle Design

A well-designed `MeterBinder` needs clear ownership:

| Object | Lifecycle | Who owns it? |
|---|---|---|
| InstrumentedTaskQueue | Service/bean lifecycle | Spring container or application |
| InstrumentedTaskQueueMetrics | Queue bean lifecycle | Spring container or application |
| Queue state counters | Lives with the queue | InstrumentedTaskQueue |
| Gauge/FunctionCounter in registry | Registry lifecycle | MeterRegistry |
| Registry | Application or test lifecycle | Spring Boot or registry initialization code |

Rules to follow:

- Do not create a new queue state each time `bindTo` is called; every registry must read the same queue state.
- Do not hold a meter handle from registry A to write to registry B.
- Keep a strong reference to the queue state because Gauges may hold weak references.
- Do not reset AtomicLongs when the registry scrapes.
- Do not register tag values that change per task.
- Close registries created by tests or applications when their lifecycle ends.
- Let Spring Boot manage binder beans if using auto-configuration.

MeterBinder does not have a `close()` method. It registers meters; meter lifecycles are tied to the registry. If the queue needs to stop workers or release resources, manage that lifecycle in the queue/service component using `SmartLifecycle`, `DisposableBean`, or `@PreDestroy` depending on your architecture. Do not treat registry shutdown as an automatic signal to stop the queue.

## Extension: Add a Timer for Task Execution Duration

Gauges and FunctionCounters tell us depth and counts, but do not answer how long a task takes to run. A Timer can be added in the worker service, where `MeterRegistry` is already available:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Component;

@Component
public class QueueTaskRunner {

    private final InstrumentedTaskQueue queue;
    private final Timer executionTimer;

    public QueueTaskRunner(
        InstrumentedTaskQueue queue,
        MeterRegistry registry
    ) {
        this.queue = queue;
        this.executionTimer = Timer.builder("worker.task.execution")
            .description("Execution duration of a task")
            .tag("queue", "orders")
            .register(registry);
    }

    public boolean runNext() {
        Runnable task = queue.poll();

        if (task == null) {
            return false;
        }

        try {
            executionTimer.record(task);
            queue.recordCompleted();
        }
        catch (RuntimeException exception) {
            queue.recordFailed();
            throw exception;
        }

        return true;
    }
}
~~~

This extension uses a Timer registered on the registry injected into the worker. With Spring Boot, the injected registry is typically a framework-managed composite registry. If managing multiple separate registries yourself, register the Timer on each registry or use Observation with corresponding handlers; do not store a Timer handle from one registry and assume it represents every other registry.

`Timer.record(Runnable)` records duration even when the Runnable throws an exception, while still propagating the exception to the caller. This is appropriate behavior for measuring the latency of both successful and failed tasks.

## Common Pitfalls to Avoid

| Mistake | Consequence | How to fix |
|---|---|---|
| Gauge points to a temporary object | Object may be GC'd and Gauge loses its value | Binder holds a strong reference to the queue |
| Binder stores a shared Counter handle | Unsuitable when the binder is bound to multiple registries | Register meters in each `bindTo` or use function-tracking meters |
| Creating a new queue inside `bindTo` | Registries observe different states | Create the queue once in the constructor/bean |
| Incrementing accepted before knowing offer succeeded | Counter counts rejected tasks | Only increment accepted after offer succeeds |
| Decrementing depth when poll returns null | Gauge can become negative or incorrect | Only decrement when poll retrieves a task |
| Counting dequeued tasks as completed | Tasks can fail after dequeueing | Separate dequeued, completed, and failed |
| Tag contains task ID | Cardinality grows with the number of tasks | Use stable queue names |
| Dynamic meter names per queue/request | Meter count grows uncontrollably | Keep meter names fixed and use bounded tags |
| Manually calling bindTo alongside Spring auto-bind | Confusing configuration and error-prone tests | Choose one binding management mechanism |
| Resetting counters on scrape | FunctionCounter may decrease and lose monotonic semantics | Only increment counters during state lifecycle |
| Not closing registries in tests | Test resources remain held | Close registries after tests |
| Assuming MeterBinder manages worker shutdown | Queue/threads may still run after context closes | Manage worker lifecycle separately using Spring lifecycle |

## Self-Completion Exercises

After finishing the main steps, try the following changes:

1. Create a second queue named `emails` with capacity 10; verify that both queues share the same meter names with different `queue` tags.
2. Create a `MeterFilter.maximumAllowableTags` to limit the set of queue names; observe what happens when registering a third queue.
3. Add a Timer for task execution and compare count, total time, max, and percentile histograms when distribution statistics are enabled.
4. Create a test with concurrent producers/consumers and verify that the final depth equals 0 after all tasks are processed.
5. Add a test for a failing task and verify that failed increments while completed does not.
6. Bind the binder to two different registry types if the project has appropriate dependencies; compare the Meter ID names with the exported names of each registry.

Do not pass arbitrary queue names from requests into tags. If queues are created dynamically, use a configured set of names or group by queue type to keep cardinality bounded.

## Completion Criteria

- [ ] Queue has positive capacity and rejects tasks when full.
- [ ] Depth increments on successful submit and decrements on successful poll.
- [ ] Accepted increments only when the queue accepts the task.
- [ ] Rejected increments when the queue is full.
- [ ] Dequeued, completed, and failed are clearly distinguished.
- [ ] MeterBinder registers two Gauges and five FunctionCounters.
- [ ] All meters use a `queue` tag with stable values.
- [ ] Queue state is kept alive throughout the entire time the meters are used.
- [ ] The same binder can be bound to multiple registries.
- [ ] Repeated binding in the same registry does not create duplicate Meter IDs.
- [ ] Tests verify queue state and meter values.
- [ ] Actuator and Prometheus exports are verified using the proper class/endpoint names.
- [ ] Worker shutdown and registry shutdown have clear ownership.

## Key Takeaways

- `MeterBinder` encapsulates meter registration for a component with clear state and lifecycle.
- `bindTo(MeterRegistry)` is called per registry; do not keep a single meter handle to share across multiple registries.
- Gauges read current state; FunctionCounters read monotonically increasing cumulative counters.
- Hold a strong reference to the queue state so Gauges do not lose the measured object.
- Use stable queue names as tags; never use task IDs or request IDs.
- Distinguish accepted, rejected, dequeued, completed, and failed to interpret queue state accurately.
- Spring Boot automatically binds MeterBinder beans; standalone Micrometer applications can bind manually.
- MeterBinder does not replace lifecycle management for workers or queue resources.
- Test queue behavior, Meter IDs, registry binding, and exported data.

After this exercise, the queue is not just a structure holding tasks, but a component whose telemetry is encapsulated with a proper lifecycle. When state is kept stable, meter names and tags are controlled, and the binder does not depend on a single registry, the application can scale its monitoring system without tangling queue processing logic.

## References

- [Micrometer: Meter Binders](https://docs.micrometer.io/micrometer/reference/concepts/meter-binders.html) — role and implementation of MeterBinder.
- [Micrometer: Gauges](https://docs.micrometer.io/micrometer/reference/concepts/gauges.html) — sampled values, weak references, and object lifecycle.
- [Micrometer: Function-tracking Counters](https://docs.micrometer.io/micrometer/reference/concepts/counters.html) — FunctionCounter and application-managed cumulative counters.
- [Micrometer: Meters](https://docs.micrometer.io/micrometer/reference/concepts/meters.html) — meter types, naming, and tag cardinality.
- [Spring Boot: Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html) — auto-configured registries, MeterBinder beans, and MeterRegistryCustomizer.
- [Java API: ArrayBlockingQueue](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ArrayBlockingQueue.html) — bounded queue and offer/poll behavior.
