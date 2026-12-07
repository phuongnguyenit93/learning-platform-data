# Immutable Number Objects and Re-registering with the Same Identity

A Gauge in Micrometer measures a value at the moment the registry collects metrics. Unlike a Counter that accumulates events, a Gauge typically represents state that can rise or fall, such as queue depth, open connection count, or active task count.

For a Gauge to reflect updated state, the object it observes must provide values that can change for as long as the meter exists. A common mistake is registering a Gauge with an immutable number object such as `Integer`, `Long`, or `Double`, then creating a new number object and re-registering with the same name and tags hoping the value will be replaced. A registry manages meters by identity; when the same meter already exists, a subsequent registration usually returns the existing meter and does not replace the observed object. As a result, the Gauge keeps reading the initial value.

This article explains the relationship between the observed object, the immutability of `Number`, and meter reuse in the registry. The proper implementation is to maintain a mutable object with a sufficiently long lifecycle, update state inside that object, and let the Gauge read the new value via a getter function.

## 1. A Gauge Reads Current State

A Gauge is a meter used to observe a value at sampling time. Examples:

- Number of elements currently in a queue.
- Number of open database connections.
- Number of running tasks.
- Number of active threads.
- Current buffer size.

A Gauge value can increase or decrease. When a queue receives more work, depth increases; when a worker takes work to process, depth decreases. Therefore, a Gauge fits the current state of a resource.

A Gauge does not record every change occurring between two scrapes. If queue depth spikes from 10 to 100 and drops back to 10 before the next scrape, the backend may only observe the value 10 on both samples. If you need to count how many times the queue grew, record a separate Counter; if you need the distribution of how long a job waited, consider a Timer.

## 2. The Object Observed by a Gauge

When registering a Gauge using the builder, the application supplies:

1. The meter name and tags.
2. The object to observe.
3. A function that reads a numeric value from that object.

Example with a queue object:

~~~java
Gauge.builder("orders.queue.depth", queue, Queue::size)
        .description("Current number of orders waiting in the queue")
        .register(registry);
~~~

The registry retains the registered Gauge. When a value is needed, the Gauge calls `Queue::size` on the provided object. Thus, if the `queue` object itself changes contents, the Gauge can read the new size without registering the meter again.

The reader function should be lightweight, fast, and free of side effects. Do not perform network queries, database calls, or expensive computations inside a Gauge reader function, as the backend may sample many meters on each scrape cycle.

### The Object Needs a Sufficiently Long Lifecycle

A Micrometer Gauge typically holds a weak reference to the observed object. This prevents the registry from keeping every application object alive forever just because a Gauge points to it.

Consequently, the application must retain a strong reference to the measured object for as long as observation is desired. If the object is reclaimed by the garbage collector, the Gauge has no data left to read and may return `NaN`.

For example, keep the queue object in a bean that lives with the application:

~~~java
@Component
final class OrderQueueMetrics {
    private final BlockingQueue<Order> queue;

    OrderQueueMetrics(BlockingQueue<Order> queue, MeterRegistry registry) {
        this.queue = queue;

        Gauge.builder("orders.queue.depth", this.queue, BlockingQueue::size)
                .description("Current number of orders waiting")
                .register(registry);
    }
}
~~~

The `queue` field holds a strong reference throughout the bean's lifecycle. The Gauge can read the current size of that exact queue.

## 3. Why Immutable Numbers Are Unsuitable for Updating a Gauge

Classes such as `Integer`, `Long`, `Double`, and `BigDecimal` are immutable: once created, the value inside the object never changes. Reassigning a new number does not update the old object; it merely makes the variable reference a different object.

Example:

~~~java
Integer depth = Integer.valueOf(10);
depth = Integer.valueOf(20);
~~~

After the assignment, the `depth` variable references the value 20. The original `Integer` object still holds the value 10. If a Gauge was registered with the original `Integer` object, reassigning a local variable does not change the object the Gauge is observing.

Example of incorrect registration with an `Integer` value:

~~~java
Integer queueDepth = Integer.valueOf(10);

Gauge.builder("orders.queue.depth", queueDepth, Integer::doubleValue)
        .register(registry);

queueDepth = Integer.valueOf(20);
~~~

The Gauge still observes the `Integer` object passed at registration time, which has the value 10. The assignment `queueDepth = Integer.valueOf(20)` only changes the reference variable in application code. It does not change the object bound to the Gauge.

The issue is not that `Integer` is not a `Number`. An `Integer` can supply a numeric value to a Gauge, but it cannot change its value after creation. If state changes over time, an updatable object is required.

## 4. Re-registering with the Same Identity Does Not Replace the Observed Object

`MeterRegistry` manages registered meters by identity, typically determined by the name and tag set within a registry. When an application re-registers a Gauge with the same name and tags, the registry reuses the existing meter rather than creating a new competing meter with the same identity.

This is helpful because the same measurement is not duplicated whenever multiple components request it. However, it also means that re-registering a Gauge with a new object does not replace the object the old Gauge is observing.

Example:

~~~java
Gauge.builder("orders.queue.depth", Integer.valueOf(10), Integer::doubleValue)
        .register(registry);

Gauge.builder("orders.queue.depth", Integer.valueOf(20), Integer::doubleValue)
        .register(registry);
~~~

Both builders use the same name and the same empty tag set in the same registry. The second registration does not replace the old Gauge with the new `Integer` object. The previously registered meter continues to be used, so the observed value remains bound to the initial object.

The same happens if the new object is another `AtomicInteger`:

~~~java
AtomicInteger first = new AtomicInteger(10);
AtomicInteger second = new AtomicInteger(20);

Gauge.builder("orders.queue.depth", first, AtomicInteger::get)
        .register(registry);

Gauge.builder("orders.queue.depth", second, AtomicInteger::get)
        .register(registry);
~~~

Both `first` and `second` retain strong references within the example's scope. This isolates meter reuse behavior without confusing it with garbage collection of the object.

Do not expect the second registration to switch the Gauge to the new `AtomicInteger`. The registry recognizes this as the same meter by name and tags; the object attached to the existing meter remains the first one.

Rules to remember:

- Same registry, same name, and same tags: re-registration requests usually return the existing meter.
- Different tags: that is a different meter identity and can create a separate time series.
- Different registry: the meter belongs to another registry and does not share the meter object registered in the first registry.
- Same name and tags but incompatible meter type: a registration conflict may occur; do not use one identity for different meanings or meter types.

## 5. The Right Way: Keep a Mutable Object and Update That Same Object

A common approach is to use `AtomicInteger` or `AtomicLong`. These are mutable objects whose internal value can change without changing the object reference.

~~~java
@Component
final class OrderQueueMetrics {
    private final AtomicInteger queueDepth = new AtomicInteger();

    OrderQueueMetrics(MeterRegistry registry) {
        Gauge.builder("orders.queue.depth", queueDepth, AtomicInteger::get)
                .description("Current number of orders waiting")
                .register(registry);
    }

    void onOrderEnqueued() {
        queueDepth.incrementAndGet();
    }

    void onOrderDequeued() {
        queueDepth.updateAndGet(depth -> Math.max(0, depth - 1));
    }
}
~~~

Here:

- The Gauge is registered once in the constructor.
- The `queueDepth` field holds the same `AtomicInteger` object throughout the bean's lifecycle.
- Enqueue/dequeue events update the value inside the object.
- The Gauge calls `AtomicInteger::get` when sampled and reads the latest value.

There is no need to call `Gauge.builder(...).register(registry)` after each queue change. Just update the observed object.

If state can change concurrently from multiple threads, `AtomicInteger` provides safe update operations for simple cases. For more complex state, use appropriate synchronization structures and ensure the reader function returns a consistent value.

## 6. Using a State Object Instead of an Immutable Number

State is not always a simple integer. You can create a state-managing object and let the Gauge read through a method:

~~~java
final class WorkerPoolState {
    private final AtomicInteger activeWorkers = new AtomicInteger();

    int activeWorkers() {
        return activeWorkers.get();
    }

    void workerStarted() {
        activeWorkers.incrementAndGet();
    }

    void workerStopped() {
        activeWorkers.decrementAndGet();
    }
}
~~~

Register the Gauge on the state object itself:

~~~java
final class WorkerPoolMetrics {
    private final WorkerPoolState state = new WorkerPoolState();

    WorkerPoolMetrics(MeterRegistry registry) {
        Gauge.builder("worker.pool.active", state, WorkerPoolState::activeWorkers)
                .description("Number of active workers")
                .register(registry);
    }

    void workerStarted() {
        state.workerStarted();
    }

    void workerStopped() {
        state.workerStopped();
    }
}
~~~

When a worker starts or stops, the application invokes update methods on `state`. The Gauge always reads from the same `WorkerPoolState` object.

Another option is to keep a reference to `AtomicInteger` inside the state-owning component. Do not create a new `Integer` on each update and hope the Gauge automatically tracks the new reference variable.

## 7. Using AtomicReference When the Referenced Value Needs Replacement

If state needs to hold a replaceable `Number` value, you can use `AtomicReference` as a stable mutable object:

~~~java
final class QueueDepthGauge {
    private final AtomicReference<Integer> currentDepth =
            new AtomicReference<>(10);

    QueueDepthGauge(MeterRegistry registry) {
        Gauge.builder(
                "orders.queue.depth",
                currentDepth,
                reference -> reference.get().doubleValue()
        ).register(registry);
    }

    void update(int depth) {
        currentDepth.set(depth);
    }
}
~~~

The Gauge observes the `AtomicReference` object held in a field of `QueueDepthGauge`. That object is never replaced; the internal value is swapped for a new `Integer`. The reader function calls `get()` to retrieve the current value and converts it to a `double`.

This approach is useful when the value is computed or replaced as an object. For a simple numeric counter, `AtomicInteger` or `AtomicLong` is usually clearer.

If `AtomicReference` can contain `null`, define behavior when reading `null`. Do not let the Gauge function throw an exception during a scrape. You can keep a default value, or use a state type that guarantees a valid number is always present.

## 8. Re-registering the Same Meter Across Multiple Components

There are cases where multiple beans need to reference a single Gauge. Standardize on one place that owns the state and one place that registers the meter, then inject that component into the components that need to perform updates.

~~~java
@Component
final class QueueState {
    private final AtomicInteger depth = new AtomicInteger();

    QueueState(MeterRegistry registry) {
        Gauge.builder("jobs.queue.depth", depth, AtomicInteger::get)
                .description("Current number of jobs waiting")
                .register(registry);
    }

    void increment() {
        depth.incrementAndGet();
    }

    void decrement() {
        depth.updateAndGet(value -> Math.max(0, value - 1));
    }
}
~~~

Workers only call `increment()` and `decrement()` on the `QueueState` bean. They do not need to re-register the Gauge themselves. This prevents each worker from creating its own separate state object while using the same name and tags, causing the registry to keep only the first Gauge.

If you truly need a separate Gauge per meaningful group, represent the group with a tag having a bounded set of values, such as `queue=priority` or `queue=standard`. Each group needs a state object that lives long enough. Do not use random IDs or job IDs as tags to create a separate Gauge per object.

## 9. Common Tags and Gauge Identity

Gauge identity can include common tags applied by the registry. Therefore, two builder calls that appear to have the same name and custom tags can still become two different meters if the registry adds different common tags before registration.

Example:

~~~java
registry.config().commonTags("application", "order-service");

Gauge.builder("orders.queue.depth", queueDepth, AtomicInteger::get)
        .tag("queue", "priority")
        .register(registry);
~~~

Common tags like `application` and specific tags like `queue` both contribute to classifying time series. Configure common tags before registering meters and keep the value set stable.

Do not vary common tags per request or per tenant if doing so creates uncontrolled cardinality. If you need to observe multiple queues, choose a classification dimension with a bounded count and manage the corresponding state objects.

## 10. A Gauge Can Return NaN or Unhelpful Values

Because a Gauge may hold a weak reference to an object, reclamation of the object can render the measured value invalid. Some reader functions can also return `NaN` when there is no data or when the object no longer exists.

When a Gauge shows `NaN` or disappears from collection results, check:

1. Does the application still retain a strong reference to the observed object?
2. Was the Gauge registered with a temporary object living only inside a method?
3. Does the reader function return a valid value without throwing exceptions?
4. Was another Gauge with the same name and tags registered earlier, causing the registry to retain the old object?
5. Is there any filter or exporter configuration preventing the meter from being exported?

Example of avoiding a temporary object:

~~~java
void registerQueueGauge(MeterRegistry registry) {
    AtomicInteger temporaryDepth = new AtomicInteger(5);

    Gauge.builder("orders.queue.depth", temporaryDepth, AtomicInteger::get)
            .register(registry);
}
~~~

When the method finishes, if no other strong reference points to `temporaryDepth`, the garbage collector can reclaim it. Move the state into a field of a longer-lived bean.

## 11. Testing Gauges and Duplicate Registration Behavior

`SimpleMeterRegistry` helps verify whether a Gauge reads updated values from the same mutable object:

~~~java
SimpleMeterRegistry registry = new SimpleMeterRegistry();
AtomicInteger depth = new AtomicInteger(10);

Gauge.builder("orders.queue.depth", depth, AtomicInteger::get)
        .register(registry);

assertThat(registry.get("orders.queue.depth").gauge().value())
        .isEqualTo(10.0);

depth.set(25);

assertThat(registry.get("orders.queue.depth").gauge().value())
        .isEqualTo(25.0);
~~~

This test confirms the Gauge reads the new value from the same `AtomicInteger`.

You can test same-identity registration behavior using two different objects:

~~~java
SimpleMeterRegistry registry = new SimpleMeterRegistry();

AtomicInteger first = new AtomicInteger(10);
AtomicInteger second = new AtomicInteger(20);

Gauge.builder("orders.queue.depth", first, AtomicInteger::get)
        .register(registry);

Gauge.builder("orders.queue.depth", second, AtomicInteger::get)
        .register(registry);

assertThat(registry.get("orders.queue.depth").gauge().value())
        .isEqualTo(10.0);
~~~

The example demonstrates that the second registration does not replace the object attached to the existing Gauge. If the application needs the value 20, it must update the `first` object being observed or redesign state ownership; registering the `second` object with the same identity does not perform a replacement.

A complete test suite should verify:

- The Gauge reads the right initial value.
- Updating the same mutable object changes the Gauge value.
- Re-registering the same name and tags with a new object is not assumed to replace the old object.
- The observed object has a sufficiently long lifecycle.
- Tags distinguishing Gauge groups are bounded and standardized.
- The reader function is fast and safe when invoked from the metrics collection thread.

## 12. Choosing Between Number, Atomic, and State Objects

| State storage approach | Mutates value internally? | Suitable for an updating Gauge? | Notes |
|---|---|---|---|
| `Integer`, `Long`, `Double` | No | Unsuitable if value needs to change | Immutable objects; re-registering same identity does not replace old object |
| `AtomicInteger` | Yes | Yes | Suitable for concurrently changing integers |
| `AtomicLong` | Yes | Yes | Suitable for large numbers or `long`-typed state counters |
| `AtomicReference<Integer>` | Can replace referenced value | Yes | Must ensure inner value is non-null |
| Custom state object | Depends on implementation | Yes | Use reader function to access state; keep object alive long enough |
| Mutable collection or queue | Yes | Yes | Reader function can fetch size; consider cost and consistency |

Using `Atomic` is not automatically better in every case. Choose the structure that matches how state is updated. If state is already managed by a queue or connection pool, you can observe that object directly instead of creating a separate numeric variable that can easily drift from true state.

## 13. Common Mistakes

**Registering a Gauge with an `Integer` and reassigning the variable to a new `Integer`.** The Gauge still observes the initial object. Use `AtomicInteger` or a mutable object and update that object.

**Creating a new `AtomicInteger` and re-registering with the same name and tags.** The registry may reuse the old Gauge; the new object does not automatically replace the observed object. Keep one stable state object.

**Registering a Gauge on every enqueue/dequeue.** Repeated registration is not how values are updated. Register once, then mutate state.

**Not keeping a strong reference to the object.** The Gauge can return `NaN` when the object is reclaimed by the garbage collector. Keep the object in a field of a bean or component with an appropriate lifecycle.

**Using a Gauge to count total events.** A Gauge is a snapshot of current state. Use a Counter for cumulative events.

**Putting expensive logic in the reader function.** The reader function is called during metrics sampling. Keep it fast, side-effect-free, and free of network dependencies.

**Creating a Gauge for every dynamic ID.** This causes cardinality to grow rapidly. Use tags with bounded value sets or a few representative group meters.

## 14. Checklist When Registering a Gauge

Before introducing a Gauge into the application, verify:

- [ ] The measured value is a current state that can increase or decrease.
- [ ] The observed object can provide new values via a reader function.
- [ ] If using a `Number`, the object can mutate internally; do not rely on swapping a reference variable.
- [ ] The same meter is registered once and the observed object is reused.
- [ ] It is understood that the registry does not replace the object when re-registering the same name and tags.
- [ ] The application keeps a strong reference to the object throughout the measurement period.
- [ ] The reader function is fast, safe, and free of side effects.
- [ ] Tags have low cardinality and describe stable state groups.
- [ ] Unit tests verify both object updates and duplicate registration behavior.

## 15. Conclusion

A Gauge reads the current value from an object registered under a name and tags. When using an immutable `Number` like `Integer` or `Long`, the Gauge only sees the value of the object at registration time. Assigning a new `Number` to a variable or re-registering with the same identity does not replace the object the registry holds for the Gauge.

Maintain a mutable object with a sufficiently long lifecycle, such as `AtomicInteger`, `AtomicLong`, `AtomicReference`, or a custom state object. Register the Gauge once, update that same object, and let the reader function fetch new values. This keeps meter identity stable, ensures the Gauge reflects accurate state, and avoids duplicate meters or unnecessary cardinality.
