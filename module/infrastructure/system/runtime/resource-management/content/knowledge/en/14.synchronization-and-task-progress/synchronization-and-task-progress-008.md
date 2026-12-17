# Atomic Operations, Concurrent Collections, and Contention Cost

When multiple threads read and update data concurrently, the problem is not limited to preventing two threads from overwriting each other. Applications must also guarantee consistent state, determine which operations happen-before others, choose appropriate data structures, and control synchronization overhead. An atomic variable can solve single-variable updates, yet it does not turn multi-step business logic into an atomic transaction. A concurrent collection protects operations on the collection itself, yet it does not automatically protect invariants outside that collection.

In the **RUNTIME_RESOURCE_MANAGEMENT** module, synchronization directly affects CPU, threads, heap, and task progress. Lock or CAS contention can stall workers, spike CPU from retries, lower throughput, and stretch latency. This lesson explains atomic operations, concurrent collections, and how to identify contention costs so you choose just enough synchronization.

## 1. Race Conditions and Data Invariants

A race condition occurs when outcomes depend on uncontrolled interleaving of concurrent operations. For example, two threads incrementing a variable:

~~~java
counter++;
~~~

This statement typically consists of three logical steps: read value, add one, and write back. If two threads both read 10, both compute 11 and write 11. The final result is 11 despite two increments; one update is lost.

The deeper issue is the **invariant**: a condition that must always hold true for application state. Examples:

- Remaining ticket count must never be negative.
- Debit and credit amounts must be updated as part of the same business operation.
- Each task may transition from `PENDING` to `RUNNING` only once.
- A key may map to only one valid initialized value.
- Total borrowed connections must not exceed the limit.

Choosing synchronization tools starts from the invariant that needs protection, not from asking "should I use `AtomicLong` or `synchronized`?". Incrementing a counter can use an atomic; checking and deducting inventory needs an atomic operation covering both condition and update; updating multiple structures together may require a lock or storage-layer transaction.

## 2. Atomic Operations and Linearizability

An atomic operation is observed as if it occurs at a single instant between its invocation and completion. Other threads never observe partial intermediate state of that operation. The logical point at which the operation takes effect is often called its *linearization point*.

For example, `AtomicInteger.incrementAndGet()` increments and returns the new value atomically:

~~~java
AtomicInteger counter = new AtomicInteger();

int value = counter.incrementAndGet();
~~~

If multiple threads call this concurrently, each increment is counted exactly once. Returned values never duplicate due to two increments reading and writing the same base value.

Atomicity here applies only to a single operation on the atomic variable. It does not automatically protect a sequence of statements:

~~~java
if (counter.get() < limit) {
    counter.incrementAndGet();
}
~~~

Two threads can both see a value below `limit` and both increment, exceeding the limit. This is a check-then-act bug: the check and the update are not part of the same atomic operation.

Distinguish:

- **Atomicity:** an operation is observed as an indivisible unit.
- **Visibility:** one thread's write can be observed by another thread under the memory model.
- **Ordering:** constraints on the observed order between memory operations.
- **Linearizability:** each concurrent operation can be ordered into a valid sequential history consistent with call and return times.

Java's atomic APIs provide memory semantics defined by the Java Memory Model. Never replace them with assumptions that reading/writing a plain variable is "fast enough" to be safe.

## 3. Using `AtomicLong`/`AtomicInteger` for Simple Updates

Classes in `java.util.concurrent.atomic` suit single pieces of state updated concurrently:

- `AtomicInteger`, `AtomicLong`: integer and long counters/values.
- `AtomicBoolean`: state flags.
- `AtomicReference<T>`: reference to an object.
- `AtomicStampedReference<T>`: reference paired with a stamp to help detect certain ABA scenarios.
- `LongAdder`, `LongAccumulator`: accumulating metrics under high update contention.

Example counting completed tasks:

~~~java
private final AtomicLong completed = new AtomicLong();

void onTaskCompleted() {
    completed.incrementAndGet();
}

long completedCount() {
    return completed.get();
}
~~~

If a counter requires exact point-in-time reads with atomic semantics, `AtomicLong` is a clear choice. If many threads update a statistical metric at very high frequency and snapshots do not need strict linearizability, `LongAdder` can reduce contention; a later section covers this trade-off.

Do not wrap every field in an atomic. If state is accessed by only one thread or is already guarded by a single lock, atomic wrappers add complexity without benefit.

## 4. CAS and Update Loops

Many atomic operations are built on compare-and-set (CAS). CAS updates a value only if the current value still matches the caller's expected value:

~~~java
boolean updated = atomic.compareAndSet(expected, newValue);
~~~

If another thread changed the value, CAS returns `false`. The caller can re-read state and retry.

Example of conditional increment:

~~~java
AtomicInteger counter = new AtomicInteger();

boolean tryIncrementWithinLimit(int limit) {
    while (true) {
        int current = counter.get();

        if (current >= limit) {
            return false;
        }

        int next = current + 1;
        if (counter.compareAndSet(current, next)) {
            return true;
        }
    }
}
~~~

CAS guarantees every successful increment is based on the checked value. The method returns `true` when a slot is claimed and `false` when the limit is reached. If many threads contend on updates, some CAS attempts fail and retry. Under high contention, the loop can burn CPU even though threads are not waiting on locks in the traditional way.

Define behavior when reaching the limit: e.g., return a rejection status, throw a business exception, or wait up to a deadline. Do not simply return the current count if callers need to know unambiguously whether the operation was accepted.

### CAS does not mean always faster than locks

CAS helps when operations are short and contention is low or moderate. When many threads continuously update the same variable, the cache line holding that variable must be synchronized across cores; repeated CAS failures waste CPU. A lock can perform better if critical sections are longer or contention is high because waiting threads get parked instead of retrying continuously.

Choose based on workload and measurements. "Lock-free" describes an algorithmic progress property, not zero cost or bounded execution time for every thread.

## 5. Updating Multiple Fields via `AtomicReference`

When multiple fields must change as a single unit, bundle them into an immutable object and use `AtomicReference` to swap the whole state at once.

Example configuration with a limit and in-use count:

~~~java
record CapacityState(int limit, int inUse) {}

private final AtomicReference<CapacityState> state =
        new AtomicReference<>(new CapacityState(100, 0));

boolean acquireOne() {
    while (true) {
        CapacityState current = state.get();

        if (current.inUse() >= current.limit()) {
            return false;
        }

        CapacityState next =
                new CapacityState(current.limit(), current.inUse() + 1);

        if (state.compareAndSet(current, next)) {
            return true;
        }
    }
}
~~~

Swapping the reference is the linearization point; callers observe a consistent `limit`/`inUse` pair rather than reading two separate fields at different moments.

The example uses Java `record` (available since Java 16). Add `release` and limit-update methods using the same CAS discipline; never decrement `inUse` below 0. Immutable structures prevent mutating state objects in place after publishing the reference.

With large state objects or very frequent updates, allocating a new object on every CAS can increase allocation pressure. In such cases, consider a lock protecting state, splitting independent state, or using another suitable data structure. Do not optimize allocations before measuring contention and GC.

## 6. Side Effects in Update Functions Can Execute Multiple Times

Methods like `updateAndGet`, `getAndUpdate`, or `accumulateAndGet` may invoke the update function multiple times when CAS fails and retries.

Safe example:

~~~java
AtomicInteger value = new AtomicInteger(10);

int updated = value.updateAndGet(current -> current + 5);
~~~

The function only computes a new value from input without external side effects.

Dangerous example:

~~~java
value.updateAndGet(current -> {
    sendEmail(); // May be called multiple times on CAS retries.
    return current + 1;
});
~~~

If the lambda re-runs, emails can be sent multiple times even though only one atomic update succeeded. Update functions should be pure and never perform I/O, write to databases, increment external counters, or mutate external state.

If a side effect must accompany a state transition, separate the steps: complete the CAS transition first, then emit the event via a mechanism with appropriate semantics; for critical business workflows, consider a transactional outbox or idempotency controls.

## 7. The ABA Problem and Proper Understanding

ABA occurs when one thread reads value A and pauses; another thread changes A to B and back to A. When the first thread runs CAS with expected value A, the comparison can succeed even though state transitioned through B in the meantime.

For simple counters, ABA may not matter if only the current value matters. For reference structures or algorithms depending on change history, ABA can lose information about the intermediate transition through B.

`AtomicStampedReference` attaches a stamp/version:

~~~java
AtomicStampedReference<String> reference =
        new AtomicStampedReference<>("A", 0);

int[] stampHolder = new int[1];
String current = reference.get(stampHolder);
int stamp = stampHolder[0];

reference.compareAndSet(
        current,
        "B",
        stamp,
        stamp + 1
);
~~~

On update, both the reference and the stamp are compared. Stamps must be incremented consistently. This is not a blanket solution to all concurrency issues; determine whether state history actually matters to the invariant.

## 8. `LongAdder` When Many Threads Update Metrics

`AtomicLong` has a single update point. For counters updated at very high frequency by many threads, CPU cores contend on the same cache line. `LongAdder` reduces contention by striping updates across multiple cells and summing on read.

~~~java
private final LongAdder requestCount = new LongAdder();

void onRequest() {
    requestCount.increment();
}

long requestCountSnapshot() {
    return requestCount.sum();
}
~~~

`LongAdder` suits statistical metrics such as request counts, completed tasks, or error counts where high update throughput matters. `sum()` returns the sum observed at read time, but is not a linearizable snapshot across all concurrent updates; the result may not reflect a single instant while threads are actively updating.

Never use `LongAdder` to enforce invariants like "never grant more than 100 permits" or financial balances requiring exact transactional updates. For decisions requiring a single exact atomic value, use appropriate primitives such as CAS, locks, or transactions.

### Quick comparison

| Criterion | `AtomicLong` | `LongAdder` |
|---|---|---|
| Updates | Single atomic variable | Striped across multiple cells when contended |
| Reading total | `get()` with atomic semantics | `sum()` is not a linearizable snapshot |
| High contention | Can contend on a single update point | Usually higher update throughput |
| Enforcing limits/invariants | Suitable when used with proper atomic ops | Unsuitable for decisions needing exact totals |
| Typical use cases | Sequences, state, quota counters | Statistical metrics, event frequencies |

`sumThenReset()` must also be used according to its semantics: it sums and resets cells, and should not be treated as an exact transactional cut across concurrent updates if an application requires lossless accounting. For statistics requiring zero event loss, design controlled snapshotting/aggregation.

## 9. What Problems Do Concurrent Collections Solve?

Concurrent collections provide thread-safe operations when multiple threads access the same data structure. They reduce the need to write manual locks for basic operations.

Options in `java.util.concurrent`:

- `ConcurrentHashMap`: concurrent map suitable for key-based lookups/updates.
- `ConcurrentLinkedQueue`: non-blocking linked queue suitable for non-waiting multi-producer/multi-consumer setups.
- `ConcurrentLinkedDeque`: non-blocking deque.
- `ConcurrentSkipListMap` and `ConcurrentSkipListSet`: ordered structures supporting concurrent access.
- `CopyOnWriteArrayList`: suitable when reads are very frequent and writes are very rare.
- `BlockingQueue` such as `ArrayBlockingQueue`, `LinkedBlockingQueue`: producer/consumer coordination with blocking operations and implementation-dependent capacity.

No single concurrent collection fits all workloads. Choose based on ordering, read/write ratio, blocking needs, capacity bounds, and iterator semantics.

## 10. `ConcurrentHashMap`: Per-Key Atomic Operations

`ConcurrentHashMap` allows concurrent reads and updates. Individual operations such as `get`, `putIfAbsent`, `remove(key, value)`, and `computeIfAbsent` have API-defined synchronization semantics.

Example computing a value if the key is absent:

~~~java
ConcurrentHashMap<String, Config> configs =
        new ConcurrentHashMap<>();

Config config = configs.computeIfAbsent(
        tenantId,
        id -> loadConfigFromStore(id)
);
~~~

`computeIfAbsent` combines checking and installing the value per key into one map operation. However, the mapping function should be short and avoid recursive map updates that could conflict. The function can make other threads wait on an update region related to the key/bin; if initializing many keys in the same region or if initialization is slow, throughput can suffer.

If `loadConfigFromStore` performs slow network or database I/O, consider decoupling loading from the map operation: store a future/promise as the value, or use a cache with explicit loading semantics and timeouts. Handle exceptional completion so failed entries are not retained permanently.

### `ConcurrentHashMap` does not protect invariants outside the map

The following is not atomic:

~~~java
if (!map.containsKey(key)) {
    map.put(key, createValue());
}
~~~

Two threads can both see the key absent and both call `createValue()`. If creating the value has side effects, those side effects may run twice. Use `putIfAbsent` or `computeIfAbsent` when semantics match.

Similarly, updating a map and incrementing a counter outside the map do not automatically form a transaction. If two changes must succeed or fail together, use a synchronization mechanism covering the whole invariant or store state in a single atomic value.

## 11. Concurrent Collection Iterators Are Not Full Snapshots

Many concurrent collections provide *weakly consistent* iterators. An iterator may observe some updates occurring after creation, but does not guarantee reflecting the entire collection at a single point in time.

This is usually fine for dashboards, background scans, or statistics that do not need an exact snapshot. However, if business logic requires iterating over an exact point-in-time set of elements, use an explicit snapshot or appropriate synchronization.

`CopyOnWriteArrayList` has different semantics: iterators traverse a snapshot of the underlying array at the time the iterator was created. This works well for listener lists read frequently and modified rarely; each write copies the whole array, incurring high write and memory allocation costs.

Do not assume all concurrent collections share the same iterator model. Read specific API contracts before building logic around element visibility timing.

## 12. Choosing Queues by Backpressure and Task Lifecycle

In runtime management, queues are part of the memory budget and task progress pipeline. Choosing a queue is not only about enqueue/dequeue speed.

| Queue | Characteristics | When to consider |
|---|---|---|
| `ArrayBlockingQueue` | Bounded, fixed array, optional fair lock | Explicit capacity and backlog control needed |
| `LinkedBlockingQueue` | Linked nodes, bounded or practically unbounded depending on constructor | Linked queue needed; must set explicit capacity if bounding |
| `SynchronousQueue` | Holds no elements; direct handoff required | Producers hand off tasks directly to ready consumers |
| `ConcurrentLinkedQueue` | Non-blocking, no built-in bounded capacity | Shared queue when callers manage load limits externally |
| `PriorityBlockingQueue` | Orders elements by priority, unbounded by default | Priority ordering needed; must bound backlog externally |

Unbounded queues can retain tasks, payloads, and contexts longer than expected, inflating heap usage. Bounded queues establish explicit limits, yet when full require clear policies for waiting, rejecting, caller-runs, or dropping. Backpressure must be designed alongside deadlines and task semantics.

`ConcurrentLinkedQueue` is thread-safe but does not bound element count. Adding a semaphore to cap queued tasks must be designed carefully so permits are released on dequeue, cancellation, and task drops; otherwise, permit counts drift from actual queue size.

## 13. What Is Contention Cost?

Contention happens when multiple threads compete for access to a shared resource or synchronization point. It can appear with:

- A lock protecting a shared data structure.
- A frequently updated atomic variable.
- A hot key in a `ConcurrentHashMap`.
- A queue with heavy producer/consumer traffic.
- A semaphore limiting a resource with too many waiting tasks.
- A cache line written alternately by multiple cores.

Costs can include:

- Threads blocking, parking, and unparking.
- Context switches and scheduler overhead.
- Failed CAS attempts and retries.
- Cache coherence traffic between CPU cores.
- Lock convoying when threads hold locks too long.
- Lower throughput and higher tail latency.
- Tasks holding objects/resources longer while waiting.

Thread-safe does not mean contention-free. A concurrency-correct data structure can still become a bottleneck when all requests target the same key or counter.

## 14. Lock Contention and CAS Contention

### Lock contention

When many threads need the same lock, only one thread enters the critical section at a time. Other threads must wait. If the critical section contains I/O, slow logging, or heavy computation, wait times escalate rapidly.

Keep critical sections short:

~~~java
synchronized (lock) {
    localState = sharedState;
}

// Compute outside lock if shared state protection is not needed.
Result result = calculate(localState);

synchronized (lock) {
    sharedState = merge(sharedState, result);
}
~~~

This example is only valid if splitting read/compute/merge preserves the invariant. Never move work outside a lock mechanically if state could mutate in a way that invalidates the computed result.

### CAS contention

With CAS, multiple threads attempt to update a value concurrently. Only one thread wins; others re-read and retry. As contention rises, retry counts climb and CPU is spent on work yielding no business progress.

CAS fits brief updates and simple state. For complex state or high contention, a lock can be simpler and more efficient. Measure rather than assuming CAS always beats `synchronized`.

## 15. False Sharing and Cache Lines

False sharing occurs when logically independent variables sit next to each other on the same cache line and are frequently written by different CPU cores. Cores must continually synchronize the cache line even though they update different logical variables.

For instance, per-worker counters placed contiguously in a structure: each worker updates its own counter, yet the counters share a cache line, degrading performance.

Some high-performance libraries or structures use padding or special layouts to reduce false sharing. Do not blindly add padding to every object: heap footprint grows and the JVM may reorder layouts. Confirm with appropriate benchmarks/profilers first; `LongAdder` is also designed to reduce accumulator contention by distributing updates.

## 16. Reducing Contention by Splitting Update Points

Commonly useful techniques:

- **Striping:** split a counter or lock into multiple stripes; update per stripe and aggregate on read.
- **Per-thread/per-task aggregation:** accumulate locally and merge in batches instead of updating shared state per item.
- **Key sharding:** partition data so all requests do not hit one region.
- **Batching:** combine multiple updates into one write.
- **Immutable snapshots:** build a new immutable state and publish one reference when writes are infrequent.
- **Shrinking critical sections:** keep I/O, logging, and callbacks outside locks.
- **Limiting concurrency:** avoid letting more threads contend for a resource than the resource can serve.

These techniques carry trade-offs. Striping complicates total reads; batching adds update latency; sharding makes cross-shard queries harder; immutable snapshots can increase allocations. Identify which metric is degraded and optimize that exact bottleneck.

## 17. Measuring Contention and Verifying Performance

Do not diagnose contention from high CPU or latency alone. Combine multiple signals:

- JFR events for Java monitor contention, thread parks, and locks.
- Thread dumps to spot many threads waiting on the same monitor or stuck at the same stack.
- CPU profiles to reveal hot CAS loops or retry paths.
- Allocation profiles if immutable structures or wrappers allocate excessively.
- Throughput and p95/p99 latency across concurrency levels.
- Queue depth, task age, and active worker counts.
- Application-instrumented retry/CAS failure counts.
- Lock wait ratios and hold durations where supported.

For microbenchmarks, use JMH and vary thread counts to locate saturation points. Measure at 1, 2, 4, 8... threads with consistent workloads. If throughput stops scaling while CPU or lock wait grows, you have hit contention or another resource limit.

Do not enable heavy profilers in production without assessing overhead. Start with properly configured JFR and validate in staging first.

## 18. Example: Choosing Tools by Invariant

| Requirement | Initial choice | Rationale and notes |
|---|---|---|
| Exact count of completed tasks | `AtomicLong` | Single atomic counter update |
| Very hot request counter for stats | `LongAdder` | High update throughput; `sum` is not a linearizable snapshot |
| Bounding active operations | `Semaphore` or CAS state | Guards check-and-acquire; must release exactly once |
| Immutable multi-field state | `AtomicReference` | Swaps entire snapshot atomically via CAS |
| Concurrently accessed cache map | `ConcurrentHashMap` | Use `computeIfAbsent`/`putIfAbsent` with right semantics |
| Read-heavy, write-rare listener list | `CopyOnWriteArrayList` | Snapshot iterators; writes copy array |
| Bounded producer/consumer backlog | `ArrayBlockingQueue` or bounded `LinkedBlockingQueue` | Explicit capacity and full-queue behavior |
| Updating multiple fields/structures under shared invariant | `synchronized`/`Lock` or transaction | Requires one synchronization boundary spanning the invariant |

These are starting points, not rigid rules. The right structure also depends on read/write ratios, hot keys, snapshot requirements, fairness, timeouts, and observed contention.

## 19. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using per-field atomics when invariant spans multiple fields | Combined state can be inconsistent | Bundle state in `AtomicReference` or protect with a lock |
| Check-then-act with `get()` then `incrementAndGet()` | Limit exceeded or duplicate updates | CAS loop, semaphore, or lock |
| Using `LongAdder` for quota enforcement | Decisions rely on non-atomic sums | Use `AtomicLong`/CAS or `Semaphore` |
| Calling I/O inside `computeIfAbsent` | Blocks map update region, increases waits | Use future/loading cache with timeouts |
| Treating concurrent iterators as snapshots | Misses elements or sees inconsistent time points | Use snapshots or synchronization if required |
| Using unbounded queues | Uncontrolled backlog and heap growth | Set capacity and backpressure |
| Assuming CAS always beats locks | Retries burn CPU under high contention | Benchmark locks vs. CAS on real workloads |
| Holding locks while calling external callbacks | Deadlocks or long lock waits | Move callbacks outside critical sections when invariants allow |
| Using key/task IDs as metric labels | High cardinality and metric memory bloat | Use bounded labels; put details in logs/traces |

## 20. Workflow for Choosing and Implementing Synchronization

1. **Write down the invariant:** state what must always remain true under concurrency.
2. **Define state scope:** a single variable, one state object, a collection, or multiple structures together.
3. **Choose semantics:** do you need atomic updates, snapshots, ordering, blocking, or backpressure?
4. **Pick the minimal structure:** atomic primitive, `AtomicReference`, concurrent collection, queue, semaphore, or lock.
5. **Check failure paths:** do exceptions, cancellation, timeouts, and shutdown preserve invariants?
6. **Instrument:** measure lock waits, CAS retries, queue depth, task age, and latency.
7. **Benchmark:** test production-equivalent concurrency, comparing throughput and tail latency.
8. **Test races:** run multiple threads under varied interleavings and verify invariants and final outputs.
9. **Monitor production:** correlate contention with CPU, GC, heap, and dependency metrics.

Never choose a structure solely because its name contains `Atomic` or `Concurrent`. Choose by required semantics and verify cost under realistic load.

## 21. Review Checklist

- [ ] Invariants are clearly documented before choosing synchronization primitives.
- [ ] No check-then-act on shared state without atomicity.
- [ ] Atomic operations are used only for the state scope they actually protect.
- [ ] Functions passed to `updateAndGet` have no side effects.
- [ ] CAS loops have termination conditions and handle contention properly.
- [ ] ABA is considered if algorithms depend on state history.
- [ ] `LongAdder` is used only for appropriate statistics, never for enforcing quotas.
- [ ] Concurrent collections are used according to their iterator and update semantics.
- [ ] Queues have explicit capacity and backpressure when backlog must be bounded.
- [ ] No slow I/O inside critical sections or mapping functions.
- [ ] Lock contention, CAS retries, and false sharing are investigated when performance drops.
- [ ] Benchmarked across concurrency levels and measured p95/p99.
- [ ] Concurrent tests verify invariants.

Atomic operations update single pieces of state linearizably; concurrent collections protect data-structure operations; contention reveals the cost when threads compete on the same synchronization point. Starting from invariants, selecting the right semantics, and measuring under representative load keeps state consistent without introducing unnecessary synchronization bottlenecks.
