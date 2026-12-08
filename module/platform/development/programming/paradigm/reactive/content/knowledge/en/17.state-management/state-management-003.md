# Mutable Variables in Lambdas and Data Race Risks

Lambdas make reactive pipelines concise: `map` transforms elements, `filter` selects elements, `flatMap` invokes another Publisher, and `doOnNext` observes signals. However, a lambda can read or modify state outside itself. When many signals are processed concurrently, or the same pipeline is used by multiple Subscribers, shared mutable variables can become a source of race conditions, lost updates, and hard-to-reproduce bugs.

Java requires local variables captured by a lambda to be `final` or *effectively final*. This rule only prevents reassigning the variable reference; it does not make the referenced object immutable or thread-safe. An array, collection, domain object, or counter can still be modified across multiple threads.

This topic belongs to the **State** chapter of REACTIVE_PROGRAMMING. The module builds reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure, while practicing Mono, Flux, operator composition, schedulers, error handling, and pipeline testing in the Java ecosystem. When writing lambdas in a pipeline, identify whether state belongs to a single subscription or is shared across multiple threads, and choose the appropriate management strategy.

## Lambda capture does not mean immutable state

A lambda can capture a local variable if it is `final` or effectively final:

```java
int multiplier = 10;

Flux<Integer> scaled = Flux.range(1, 3)
    .map(value -> value * multiplier);
```

`multiplier` is not reassigned after initialization, so the lambda is allowed to use it. Its value does not change within the lambda's scope; this example has no shared state to update.

However, an effectively final reference can still point to a mutable object:

```java
int[] total = {0};

Flux<Integer> values = Flux.range(1, 3)
    .doOnNext(value -> total[0] += value);
```

The variable `total` is not reassigned, yet element `total[0]` is mutated. The compiler accepts this snippet because the array reference is effectively final. That does not guarantee the addition is safe if multiple threads update this element concurrently.

Common capture cases include:

| Captured value | Can it mutate? | What to watch out for |
|---|---|---|
| Effectively final primitive variable | Cannot be reassigned inside lambda | Reading the value is usually safe since it does not change |
| Reference to an immutable object | Object state cannot change | Safe for sharing across threads |
| Reference to an array or collection | Yes | Elements can be updated concurrently |
| Reference to an object with setters or mutable fields | Yes | Requires synchronization management or avoiding sharing |
| `AtomicInteger`, `AtomicLong`, `LongAdder` | Yes, via their synchronized APIs | Choose the right type for consistency and contention needs |

## Why do data races appear in reactive pipelines?

Reactive Streams requires signals of a single subscription to be serialized: a Subscriber does not receive overlapping `onNext` calls for the same subscription. This allows a sequential pipeline to process signals without locking every local variable it owns.

However, you cannot extrapolate that serialization into a guarantee that every lambda in the application runs on a single thread. Many situations introduce concurrent execution:

- `parallel()` splits a stream into multiple rails, and `runOn` can execute those rails across multiple workers.
- `flatMap` can have multiple inner Publishers active simultaneously; their callbacks may execute on different threads.
- A single Publisher can be subscribed to independently by multiple Subscribers; subscriptions can run concurrently.
- Different pipelines can capture the same shared service or mutable object.
- Callbacks from event listeners or external sources can be invoked by multiple threads.

A race condition occurs when the result depends on the interleaving order of operations without proper synchronization. An operation like `counter++` is not a single atomic step; conceptually it consists of reading the value, computing the new value, and writing it back. Two threads can read the same value and overwrite each other's result.

Beyond race conditions, there is the Java Memory Model visibility issue: if one thread writes state and another reads it without an appropriate *happens-before* relationship, the reading thread is not guaranteed to observe the latest value. Switching schedulers or using lambdas does not automatically synchronize shared objects.

## Bug example: updating a shared counter across parallel rails

The following code captures an array and updates its element from parallel rails:

```java
import reactor.core.publisher.Flux;
import reactor.core.scheduler.Schedulers;

int[] total = {0};

Flux.range(1, 10_000)
    .parallel()
    .runOn(Schedulers.parallel())
    .doOnNext(value -> total[0] += value)
    .sequential()
    .blockLast();

System.out.println("total=" + total[0]);
```

Each rail may update `total[0]` on a different worker. Addition is not atomic, so some updates can be lost. The result can vary across runs and is not guaranteed to equal the mathematical sum of the sequence.

Replacing the array with an `ArrayList<Integer>` and calling `add` from multiple rails does not fix the issue; `ArrayList` does not support concurrent updates. Using a `HashMap` or a similar mutable domain object carries the same risk if multiple callbacks modify its internal structure or fields simultaneously.

What needs fixing is state ownership. If the sum is simply the result of transforming a stream, there is no need to place a shared accumulator outside the lambda. Let the pipeline aggregate the values after the parallel results are merged.

## Prefer immutable transformations and in-pipeline aggregation

Instead of mutating an external variable, transform each element into a new result and use an aggregation operator:

```java
import reactor.core.publisher.Flux;
import reactor.core.scheduler.Schedulers;

Mono<Long> total = Flux.range(1, 10_000)
    .parallel()
    .runOn(Schedulers.parallel())
    .map(value -> expensiveCalculation(value))
    .sequential()
    .reduce(0L, Long::sum);
```

Independent computations run across rails. `sequential()` merges the results into a single Flux; the downstream `reduce` aggregates the values along that subscription's serialized signal sequence. There is no shared mutable accumulator managed by an external lambda.

For streams that do not require parallelism, `reduce` is also a clean way to compute a sum:

```java
Mono<Integer> sum = Flux.range(1, 100)
    .reduce(0, Integer::sum);
```

`reduce` keeps the accumulator scoped to the subscription and emits one result when the source completes. If you need to emit accumulated state after every element, `scan` expresses that process:

```java
Flux<Integer> runningTotals = Flux.range(1, 5)
    .scan(0, Integer::sum);
```

The output is `0, 1, 3, 6, 10, 15`. This style expresses state transitions as part of the pipeline, making it easier to test than mutating external variables in `doOnNext`.

For collections, use per-subscription collection operators like `collectList()` when gathering finite data:

```java
Mono<List<Order>> allOrders = orderSource()
    .collectList();
```

Do not use `collectList()` on infinite sources or sources that can emit unbounded data, because the collection will keep growing. If batch processing is needed, use `buffer` or `window` with appropriate bounds.

## When a shared counter is needed, choose synchronization primitives

Sometimes shared state is a genuine requirement, such as a metric counting processed events. In that case, use structures that support concurrent updates.

### `AtomicInteger` and `AtomicLong`

```java
import java.util.concurrent.atomic.AtomicLong;
import reactor.core.publisher.Flux;
import reactor.core.scheduler.Schedulers;

AtomicLong processed = new AtomicLong();

Flux.range(1, 10_000)
    .parallel()
    .runOn(Schedulers.parallel())
    .doOnNext(value -> processed.incrementAndGet())
    .sequential()
    .blockLast();

long count = processed.get();
```

`incrementAndGet()` is an atomic operation, so concurrent increments do not overwrite one another. `AtomicLong` is suitable when an exact count updated across multiple threads is needed.

However, atomics do not turn an arbitrary sequence of operations into a transaction. For example, `if (balance.get() >= amount) balance.addAndGet(-amount)` can still fail because the check and the update are two separate operations. For multi-step invariants, use an atomic update such as `updateAndGet`, a lock, or a different state management model.

### `LongAdder` for high-contention metrics

When contention is high and the goal is counting metrics, `LongAdder` typically offers better throughput than `AtomicLong` because it distributes updates across multiple cells and sums them on read:

```java
import java.util.concurrent.atomic.LongAdder;

LongAdder receivedEvents = new LongAdder();

eventSource()
    .doOnNext(event -> receivedEvents.increment())
    .subscribe();

long observedCount = receivedEvents.sum();
```

`LongAdder` fits statistics such as received events, retry counts, or dropped records. `sum()` is not a strict atomic snapshot while threads are still updating; if an instantaneously consistent value is required for a business decision, choose another mechanism.

## Shared collections and maps need thread-safe structures

If multiple callbacks need to update a shared map, use `ConcurrentHashMap` instead of `HashMap`:

```java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.LongAdder;

ConcurrentHashMap<String, LongAdder> countsByType = new ConcurrentHashMap<>();

eventSource().subscribe(event ->
    countsByType
        .computeIfAbsent(event.type(), ignored -> new LongAdder())
        .increment()
);
```

`computeIfAbsent` ensures creating a mapping for a key is handled safely when multiple threads contend. `LongAdder` handles counter updates per event type. Even so, the map can still grow unboundedly if the number of `event.type()` values is infinite or driven by uncontrolled input; a thread-safe structure does not automatically manage state lifecycle or capacity.

If you need to update a value per key in a single atomic operation, `ConcurrentHashMap.compute` can be appropriate:

```java
ConcurrentHashMap<String, Integer> attemptsById = new ConcurrentHashMap<>();

attemptsById.compute(requestId, (key, oldValue) ->
    oldValue == null ? 1 : oldValue + 1
);
```

The remapping function in `compute` must be short, non-blocking, and avoid calling back into the same map in a way that causes recursion or deadlock. If the stored values are mutable objects, map thread safety does not mean mutations inside those objects are safe.

## Locks and `synchronized`: use when protecting multi-step invariants

When state must preserve an invariant spanning multiple fields, individual atomics may not suffice. You can use `synchronized` to protect the entire read and write operation:

```java
final class Inventory {
    private int available;

    Inventory(int initial) {
        this.available = initial;
    }

    synchronized boolean reserve(int quantity) {
        if (quantity <= 0 || available < quantity) {
            return false;
        }
        available -= quantity;
        return true;
    }

    synchronized int available() {
        return available;
    }
}
```

The lock protects the check and update as a critical section. However, do not hold a lock while making network API calls, waiting on a database, or performing long-running work. If a reactive callback running on an event loop or shared worker is blocked by a lock, many other pipelines can stall. Keep critical sections short and consider moving state management to an actor or a serialized processing stream.

## Isolating state per subscription

If each Subscriber needs its own state, do not put the accumulator in a shared mutable object outside the Publisher. Create state inside a `defer` factory or use operators with per-subscription state:

```java
Flux<Summary> summaries = Flux.defer(() -> {
    Map<String, Long> counts = new HashMap<>();

    return eventSource()
        .doOnNext(event -> counts.merge(event.type(), 1L, Long::sum))
        .map(event -> new Summary(event.id(), Map.copyOf(counts)));
});
```

Each subscription calls the factory and creates a new map, so subscriptions do not share the same map. This example assumes each subscription processes signals sequentially and `eventSource()` provides a fresh Publisher or a multi-subscribable source. If the pipeline uses `parallel()` or multiple callbacks concurrently update `counts`, the local map can still suffer races; "local to the lambda" does not mean "single-threaded."

If per-element state is needed without keeping history, prefer `scan`, `reduce`, `collect`, or specialized operators. If state must span multiple subscriptions, manage its lifecycle explicitly and use appropriate synchronization structures.

## `flatMap` and captured mutable state

`flatMap` can run multiple inner Publishers concurrently. Therefore, the mapper lambda or inner Publisher callbacks can execute on different threads depending on the source and scheduler:

```java
List<Result> results = new ArrayList<>();

requests()
    .flatMap(request -> callRemote(request)
        .doOnNext(results::add))
    .then()
    .block();
```

`ArrayList` is captured by the inner Publishers' callbacks. If multiple inner publishers emit concurrently, multiple threads can call `add` on the same list. This is unsafe and can corrupt the structure or lose elements.

If a collection of results is genuinely needed, let Reactor collect them:

```java
Mono<List<Result>> results = requests()
    .flatMap(this::callRemote, 8)
    .collectList();
```

`collectList()` gathers elements into a per-subscription collection and emits the list only when the source completes. The limit `8` controls how many inner Publishers run concurrently. If input order must be preserved, consider `concatMap` instead of `flatMap`.

If each result can be processed immediately without retaining the entire list, continue transforming or writing data element by element. Avoid accumulating all results on the heap when the source can be large or infinite.

## Sharing a pipeline does not mean safe state sharing

A Publisher can be shared across multiple Subscribers via `share`, `publish().refCount(...)`, or similar mechanisms. If an upstream lambda captures a shared mutable object, multiple subscribers or callbacks can still interact with that object according to the source's lifecycle. Determine whether state sits before or after the sharing boundary.

```java
AtomicLong totalSeen = new AtomicLong();

Flux<Event> shared = eventSource()
    .doOnNext(event -> totalSeen.incrementAndGet())
    .share();
```

Here, the counter sits upstream of `share`, so it counts signals passing through the shared source once per upstream emission. If `doOnNext` is placed after `share`, each Subscriber runs its own callback for the same event and the counter increments by the number of downstream observations. Operator placement determines the metric's meaning, while `AtomicLong` remains necessary if updates can arrive concurrently.

Do not use a shared mutable variable to pass business data between Subscribers. Emit data through Publishers, use `Context` for subscription-bound metadata where appropriate, or use a state store with a clear synchronization protocol.

## Side effects in lambdas must be intentional

Operators such as `map` and `filter` should be used primarily for pure transformations. Placing side effects in `doOnNext` clearly expresses observation or integration, but does not automatically make side effects thread-safe or exactly-once.

A callback can be re-executed if the source is re-subscribed, a retry happens, or multiple subscriptions run concurrently. If the side effect writes data, sends notifications, or charges money, idempotency keys, transactions, or deduplication mechanisms are needed. Do not assume a lambda executes only once just because it appears once in the source code.

When a side effect must execute asynchronously and can fail, represent it as a Publisher inside `flatMap` or `concatMap` instead of making blocking calls inside `doOnNext`:

```java
Flux<Void> writes = events()
    .concatMap(event -> repository.save(event).then());
```

`concatMap` preserves order and moves to the next element only after the current save completes. If concurrent saves are allowed, use `flatMap` with an appropriate concurrency limit and ensure the repository supports that load.

## Testing race conditions and state correctness

Race conditions are often hard to reproduce with a single manual run. Write tests with sufficiently large element counts and check the invariants that must hold, while avoiding the claim that a single test proves code is completely thread-safe.

Example testing an atomic counter across parallel rails:

```java
import java.util.concurrent.atomic.AtomicLong;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.core.scheduler.Schedulers;
import static org.junit.jupiter.api.Assertions.assertEquals;

class SharedStateTest {
    @Test
    void atomicCounterDoesNotLoseConcurrentIncrements() {
        AtomicLong count = new AtomicLong();

        Flux.range(1, 10_000)
            .parallel()
            .runOn(Schedulers.parallel())
            .doOnNext(value -> count.incrementAndGet())
            .sequential()
            .blockLast();

        assertEquals(10_000L, count.get());
    }
}
```

The test verifies that `AtomicLong` does not lose increments in the constructed scenario. For complex business logic, test invariants such as never overselling inventory, never processing duplicate event IDs, or non-negative totals; test both multiple subscriptions and multiple pipelines accessing the state simultaneously.

For logic expressible with pure operators, testing the output directly is usually simpler:

```java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class ReductionTest {
    @Test
    void computesTotalWithoutExternalMutableState() {
        StepVerifier.create(Flux.range(1, 4)
                .reduce(0, Integer::sum))
            .expectNext(10)
            .verifyComplete();
    }
}
```

The second test needs no shared accumulator; the result is expressed directly by the pipeline. This is usually easier to test and reason about.

## Common design mistakes

**Assuming effectively final makes an object thread-safe.** The capture rule only restricts reassigning the reference variable; the referenced object can still be mutable.

**Updating an array or collection from multiple rails.** Operations like `counter[0]++` or `list.add` are not automatically atomic. Use aggregation operators or appropriate synchronization structures.

**Using atomics for multi-step invariants.** Atomics protect single operations or defined update functions; they do not automatically turn check-then-write sequences into transactions.

**Confusing serialized signals with a single-threaded application.** One serialized subscription does not prevent other subscriptions, inner Publishers, or rails from running concurrently.

**Using `LongAdder` for decisions requiring an exact snapshot.** `LongAdder` suits high-contention metrics; `sum()` during concurrent updates is not a strict atomic snapshot.

**Creating a new map/list inside a lambda while still running in parallel.** Per-subscription state may be isolated across subscriptions, but if multiple callbacks in the same subscription mutate it concurrently, a race still occurs.

**Putting side effects in `map` and assuming they run once.** Retries, resubscriptions, or multiple subscriptions can invoke the lambda repeatedly. Design idempotent side effects and clear lifecycles.

**Holding a lock while calling external services.** Long locks can block workers and degrade pipeline responsiveness. Keep critical sections short and never perform blocking I/O inside a lock.

## Self-check

1. Why does Java allow a lambda to capture an effectively final array variable while still not guaranteeing array elements are safe when multiple threads update them?
2. Reactive Streams serializes signals for a single subscription. Why does that not protect a mutable object shared across multiple subscriptions or rails?
3. Why can `counter++` lose updates when called from multiple workers?
4. When should you use `reduce` or `scan` instead of an accumulator variable outside the lambda?
5. Compare `AtomicLong` and `LongAdder`: which fits high-contention metrics, and which fits atomic updates to an exact value?
6. Why does `ConcurrentHashMap` not automatically make mutable objects stored inside the map thread-safe?
7. A `flatMap` invokes multiple inner Publishers that all add results to an `ArrayList`. Where is the risk, and which operator can replace it?
8. Why can a side effect inside a lambda execute multiple times even though the lambda expression is written only once?

When you clearly define who owns state, how long state lives, and which callbacks can run concurrently, you can favor immutable data and aggregation operators, reach for atomics or synchronized collections only when sharing is genuinely needed, and avoid race conditions in reactive pipelines.
