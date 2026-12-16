# Using Shared State That Makes Results Depend on Execution Schedule

> **Main idea:** In dataflow, the runtime can schedule nodes and elements in many valid orders, run them in parallel across multiple workers, or re-execute portions of work after failures. If computations read and write a shared mutable variable together, results can depend on thread ordering, callbacks, partitions, or retries. Locks and atomics protect certain operations from race conditions within one process, yet they do not turn shared state into distributed state with stable semantics. The safe design prefers pure transformations, immutable results, aggregations with valid combine operations, and runtime-managed keyed/windowed state.

This lesson belongs to the **Common Pitfalls** chapter of the **DATAFLOW_PROGRAMMING** module. The module studies the dataflow programming paradigm, where dependencies are expressed as a graph and the runtime schedules work when input data is ready. This lesson focuses on the pitfall of using shared state to produce results, especially in pipelines with parallelism, asynchronous callbacks, distribution, retries, and backpressure. The goal is to distinguish memory safety from result determinism, and choose state management suited to business semantics.

## 1. Why Is Shared State Dangerous in Dataflow?

In a sequential program, a mutable variable is usually updated in an easily observable order. In dataflow, the runtime is free to execute independent branches under different schedules as long as graph dependencies are respected.

For example, two computations read inputs and update a shared total variable:

~~~java
static long totalCents = 0L;

void process(Payment payment) {
    totalCents += payment.amountCents();
}
~~~

Compound addition comprises separate read, compute, and write steps. If two threads update concurrently, one write can overwrite the other. Even if replaced with a thread-safe structure, update ordering can still differ across runs.

~~~mermaid
flowchart TD
    A["Payment A"] --> X["Shared total"]
    B["Payment B"] --> X
    C["Payment C"] --> X
    X --> R["Final result"]
    S["Runtime scheduler"] -. "order varies" .-> X
~~~

The issue is not just data corruption. Even without lost updates, logic like "take the last element", "pick the first result", "append in arrival order", or "read then increment state" can yield different outputs depending on the execution schedule.

### Learning objectives

After this lesson, you can:

1. Identify shared mutable state in graphs and callbacks.
2. Distinguish race conditions, visibility, atomicity, and nondeterminism.
3. Explain why parallelism, retries, and worker distribution change execution schedules.
4. Understand the limits of `synchronized`, `volatile`, `AtomicLong`, and `ConcurrentHashMap`.
5. Design pure transforms and immutable outputs.
6. Use Combine/reduce when the merge operation satisfies mathematical requirements.
7. Choose keyed/windowed state when state genuinely belongs to entities or time.
8. Make side effects idempotent and test across multiple schedules.

## 2. Dataflow Graphs Do Not Promise a Global Order

A dependency graph only requires downstream nodes to wait for the inputs they depend on. Independent nodes may execute in different orders or concurrently.

Example:

~~~mermaid
flowchart LR
    S["Read source"] --> A["Calculate tax"]
    S --> B["Calculate discount"]
    A --> C["Build total"]
    B --> C
    C --> D["Persist"]
~~~

Calculate tax and Calculate discount do not depend on each other. The runtime may run A before B, B before A, or simultaneously. Build total must wait for both results, yet there is no reason to assume an ordering between A and B's completions.

If logic combines two values deterministically, execution schedule does not alter the outcome. If logic relies on a shared variable to record "who finished last" or updates a structure in arrival order, outcomes can change.

### 2.1. Dependency order differs from arrival order

- **Dependency order:** mandatory ordering dictated by the graph.
- **Arrival order:** order in which data arrives from sources.
- **Execution order:** order in which workers actually process items.
- **Completion order:** order in which tasks finish.
- **Commit order:** order in which results are persisted at sinks.

These orders do not necessarily match. If business rules require a specific order, encode that order in the data and design a contract that guarantees it.

## 3. Race Conditions and Lost Updates

A race condition occurs when the result depends on how concurrent operations interleave.

Example: two threads increment a counter:

~~~java
static long processed = 0L;

void onElement() {
    processed++;
}
~~~

An increment is not atomic. Two threads can read 10, both compute 11, and both write 11. One update is lost.

Common symptoms:
- Counter is lower than actual events.
- Map entries get overwritten.
- Lists miss elements or contain duplicates.
- State transitions into invalid states.
- Test outputs vary with worker count.
- Bugs appear only under high load.

Races can be hard to reproduce because they depend on timing. Sequential tests or small datasets often hide them.

## 4. Atomicity Does Not Imply Determinism

`AtomicLong` can make incrementing a counter atomic:

~~~java
private static final AtomicLong processed = new AtomicLong();

void onElement() {
    processed.incrementAndGet();
}
~~~

This prevents lost updates for an independent increment within one process. However, it does not guarantee:
- Business ordering of events.
- Identical results across replays.
- A global counter across multiple workers.
- Exactly-once updates when tasks retry.
- Updating multiple fields together as one transaction.
- A calculation depending on prior values in a stable order.

Atomicity guarantees an operation executes indivisibly per its primitive's contract; determinism requires results not to change across valid schedules. These are two different properties.

## 5. Visibility and Memory Ordering

One thread may update a field without another thread seeing the new value unless proper synchronization is used. The Java Memory Model defines happens-before relationships governing visibility and ordering across operations.

Common mechanisms:
- `synchronized` lock/unlock.
- `volatile` read/write.
- Atomic classes and concurrency primitives.
- Concurrent collections.
- `CompletableFuture` completion dependencies.
- Executor submission and task completion contracts.

These mechanisms solve visibility within a single JVM/process. They do not create a shared store across machines or guarantee a distributed runtime executes something only once.

### 5.1. Volatile does not make compound updates atomic

~~~java
private volatile long total;

void add(long amount) {
    total = total + amount;
}
~~~

`volatile` provides visibility and ordering for individual field reads/writes under the Java Memory Model, yet the read-add-write sequence can still interleave. For atomic increments within one JVM, use `AtomicLong` or locks; for distributed aggregates, use an appropriate combine or state mechanism.

## 6. synchronized Protects Critical Sections, Not Business Ordering

~~~java
private final Object lock = new Object();
private long total;

void add(long amount) {
    synchronized (lock) {
        total += amount;
    }
}
~~~

This code ensures updates to `total` happen sequentially within a process sharing the same lock. However:
- Which thread acquires the lock first still depends on the scheduler.
- Locks do not synchronize workers across separate machines.
- Worker restarts lose in-memory variables.
- Retries can re-run the same event.
- Coarse locks reduce parallelism and throughput.
- Deadlocks can occur if locks are nested or held too long.

If integer addition does not overflow and only the final sum matters, addition order is mathematically irrelevant; aggregate/Combine is a better fit. If business order matters, local locks are insufficient to establish distributed ordering.

## 7. ConcurrentHashMap Can Still Produce Schedule-Dependent Results

`ConcurrentHashMap` protects map internals against concurrent access. It does not determine business outcomes when multiple events update the same key.

~~~java
ConcurrentHashMap<String, String> latestStatus =
    new ConcurrentHashMap<>();

void updateStatus(String orderId, String status) {
    latestStatus.put(orderId, status);
}
~~~

If events Created, Paid, and Cancelled arrive out of order, the final value depends on actual `put` order. The map stays thread-safe, yet business state may be wrong.

You can use `compute` for an atomic per-key update within one JVM, yet you still need explicit transition rules and source versions/sequences. Container thread safety does not replace a state transition contract.

## 8. Why Does Distribution Break Local Shared State?

In a distributed pipeline, a graph may be split into bundles, partitions, or tasks running across multiple workers/processes. Each worker may have its own:
- JVM.
- Classloader.
- Static fields.
- Heap.
- Local caches.
- Lifecycle and restarts.

A static counter on worker A is not shared with worker B. Even when all workers run identical code, each copy of state remains independent.

~~~mermaid
flowchart LR
    E["Input events"] --> W1["Worker 1<br/>local state"]
    E --> W2["Worker 2<br/>local state"]
    E --> W3["Worker 3<br/>local state"]
    W1 --> O["Output"]
    W2 --> O
    W3 --> O
~~~

Never use static fields or mutable singletons as global pipeline state. When distributed state is needed, use framework/runner-managed abstractions or an external store with a clear consistency contract.

## 9. Retries Can Repeat Side Effects and State Updates

Distributed runtimes can retry bundles/tasks upon failure. An operation may have executed a side effect before the worker recorded completion. On retry, the side effect can execute again.

Hazardous examples:
- Crediting a balance via an API call.
- Sending an email.
- Appending a row to a table.
- Incrementing a database counter.
- Publishing a downstream message.
- Updating a shared cache as though events arrive only once.

Do not rely on local variables to mark events as processed. Worker restarts or task retries can lose those markers.

### 9.1. Idempotency keys

A side effect can be designed to be idempotent using an event ID or business operation ID. The sink records processed keys and rejects duplicates via transactions/unique constraints.

Idempotency must be enforced at a durable boundary. An in-worker `ConcurrentHashMap` does not guard against duplicates across restarts or other workers.

## 10. Pure Functions and Immutable Results

A pure transform:
- Depends only on explicit inputs and configuration.
- Mutates no shared state.
- Returns new outputs.
- Produces no hidden side effects.
- Produces identical outputs for identical inputs and configuration.

Example:

~~~java
OrderSummary summarize(Order order) {
    return new OrderSummary(
        order.id(),
        order.items().size(),
        order.items().stream()
            .mapToLong(item -> item.quantity() * item.unitPriceCents())
            .sum()
    );
}
~~~

This function builds a new result from `Order`. It neither mutates a static accumulator nor updates a global map.

Immutable outputs allow the runtime to process elements in parallel, retry computations, and test inputs/outputs without reproducing specific thread schedules.

### 10.1. Pure does not mean state is never needed

Some problems genuinely need state:
- Per-customer totals.
- Deduplicating events by ID.
- Per-user sessions.
- Joining two streams.
- Tracking retry counts.
- Order state machines.

What matters is that state has clear ownership, keys, lifecycle, consistency, and recovery semantics. Never hide state inside global variables of a DoFn or callback.

## 11. Use Combine/Reduce for Aggregations

When computing sums, counts, min/max, or associative merges, express data as key/value pairs and use aggregation.

Local Java example:

~~~java
Map<String, Long> totals = payments.stream()
    .collect(Collectors.groupingBy(
        Payment::storeId,
        Collectors.summingLong(Payment::amountCents)
    ));
~~~

In Beam, you can emit KV pairs and use `Combine.perKey` or equivalent combining transforms:

~~~java
PCollection<KV<String, Long>> storeTotals =
    payments
        .apply("ToStoreAmount", MapElements.into(
            TypeDescriptors.kvs(
                TypeDescriptors.strings(),
                TypeDescriptors.longs()
            ))
            .via(payment ->
                KV.of(payment.storeId(), payment.amountCents())))
        .apply("SumByStore", Sum.longsPerKey());
~~~

The runner can compute partial aggregates across multiple workers and merge results. No shared `total` variable is needed.

### 11.1. Merge operations must satisfy requirements

For results to remain independent of merge order, the combine operation should be associative. If changing merge order alters results, also verify commutativity or define explicit ordering.

Examples:
- Integer addition: mathematically associative and commutative, though overflow must be considered.
- Min/max: associative and commutative.
- String concatenation: associative but not commutative.
- Subtraction: not associative.
- Division: not associative.
- Floating-point sum: not strictly associative due to rounding errors.

If an operation lacks the required properties, do not assume the runner can merge partial results in arbitrary order and produce identical outcomes.

## 12. Floating-Point Aggregation and Reproducibility

IEEE 754 floating-point numbers suffer rounding errors. Thus:

~~~java
double a = (1e16 + -1e16) + 1.0;
double b = 1e16 + (-1e16 + 1.0);
~~~

Two addition orders can yield different results due to finite precision. Parallel reduction alters merge order, so double sums can differ in the last few digits.

If reproducibility is needed:
- Use `BigDecimal` with explicit scale/rounding rules for monetary domains.
- Use integer minor units such as cents when range allows.
- Fix merge order if strictly necessary.
- Define numeric tolerances in tests.
- Avoid expecting bit-for-bit equality from distributed floating-point sums.

## 13. Use Keyed State Instead of Global Mutable State

In stream processing, state usually belongs to a key and has a defined lifecycle. For example, state for `customer-42` is isolated from `customer-77`.

~~~mermaid
flowchart TD
    I["Events"] --> K["Partition by key"]
    K --> A["State for customer A"]
    K --> B["State for customer B"]
    K --> C["State for customer C"]
    A --> O["Results"]
    B --> O
    C --> O
~~~

Keyed state helps:
- Identify logical ownership of state.
- Allow the runtime to partition and restore state.
- Scope state by key/window.
- Define timers and cleanup.
- Support checkpoint/recovery per runner capabilities.

In Beam, stateful DoFns use keyed/windowed state and timer APIs. In Flink, keyed state binds to keys and a managed state backend. Follow the specific semantics of your framework and runner.

### 13.1. State is not a static variable

Framework-managed state is persisted under runtime contracts and can be checkpointed or restored. Static variables live only in-process and lack the same lifecycle or consistency guarantees.

Do not mirror framework state into a static map to "optimize" if doing so breaks recovery or creates two sources of truth.

## 14. Window State and Event Time

State can be scoped by windows:
- Fixed windows for time-interval aggregates.
- Sliding windows for overlapping ranges.
- Session windows for activity separated by inactivity gaps.

Windows bound lifecycle and cleanup, while allowed lateness, triggers, and late events affect how long state is retained.

Do not use a single global accumulator across all windows if results must be separated by time. Encode window semantics in the graph and let the runner manage corresponding state.

## 15. CompletableFuture: Combine Results Instead of Mutating Shared Variables

`CompletableFuture` expresses dependencies between async results. Instead of each callback writing into a shared variable, return results and combine them via stages.

Race-prone pattern:

~~~java
AtomicReference<Invoice> sharedInvoice = new AtomicReference<>();

customerFuture.thenAccept(customer -> {
    sharedInvoice.set(buildPartialInvoice(customer));
});

ordersFuture.thenAccept(orders -> {
    sharedInvoice.updateAndGet(
        current -> mergeOrders(current, orders)
    );
});
~~~

Both callbacks can complete in either order. If `mergeOrders` assumes `current` already exists, or both branches touch overlapping fields, data can be missing or schedule-dependent.

Clearer dependency expression:

~~~java
CompletableFuture<Invoice> invoiceFuture =
    customerFuture.thenCombine(
        ordersFuture,
        this::buildInvoice
    );
~~~

`thenCombine` runs the combining function only after both futures complete normally. The result is built from two deterministic inputs regardless of which branch finished first.

### 15.1. thenApply, thenCompose, and async executors

- `thenApply` transforms a single result into another result.
- `thenCompose` chains a stage returning a `CompletionStage`, avoiding nested futures.
- `thenCombine` combines two independent stages.
- `thenApplyAsync`/`thenComposeAsync` run callbacks asynchronously on a specified or appropriate default executor.

Do not use async callbacks to enforce ordering. Dependencies are expressed by composing stages; executors decide scheduling within graph constraints.

## 16. Reactive Streams: Manage State per Subscriber and Key

Reactive Streams specifies a demand protocol between Publisher and Subscriber. It does not provide a global mutable state store.

A Subscriber may keep internal state while processing a sequence of elements, provided it:
- Honors the signal contract.
- Manages concurrency per the publisher/operator contract.
- Avoids sharing mutable state arbitrarily across subscriptions.
- Bounds buffers and in-flight work.
- Handles cancellation and terminal signals.
- Uses keyed aggregation or external state when distributed state is needed.

Within a single subscription, `onSubscribe`/`onNext`/`onError`/`onComplete` follow protocol serialization rules. Multiple subscriptions, multiple publishers, or callbacks outside the stream can still run concurrently. Never generalize a single-subscription guarantee into system-wide ordering.

## 17. Event Ordering Must Be Represented in the Data

If order state must transition `Created → Paid → Shipped`, never rely on "whichever event reaches the callback last wins".

Include sequence/version numbers or governed event timestamps in events:

~~~java
record OrderEvent(
    String orderId,
    long version,
    OrderStatus status
) {}
~~~

When updating, check version:
- Ignore events with versions older than current state.
- Accept the next version per policy.
- Detect gaps when versions jump.
- Handle duplicates idempotently.
- Buffer/reconcile out-of-order events if business rules require.

Event timestamps are not always reliable sequence numbers. If per-entity total order is needed, producers or data sources must issue versions/sequences with clear semantics.

## 18. Side Effects and Shared State in DoFns

A DoFn should process each element using its inputs and framework-provided state. Avoid:
- Static mutable counters for business totals.
- Static HashMaps storing per-key sums.
- Unbounded singleton caches.
- Calling APIs and marking "sent" in local memory.
- Relying on constructors running only once.
- Assuming a single DoFn instance serves all workers.
- Using mutable fields to communicate across bundles.

Runners can instantiate multiple copies, distribute bundles across workers, and retry tasks. Object lifecycle is not a pipeline state contract.

If caching is needed, bound size/TTL and treat the cache as a lossy optimization. Correctness must never depend on local caches surviving restarts.

## 19. When Are Locks or Atomics Still Appropriate?

Locks and atomics remain useful for single-process concurrency:
- Updating local metrics.
- Guarding bounded thread-safe caches.
- Managing resource lifecycles.
- Synchronizing an internal data structure.
- Performing a single JVM-local state transition.

Always answer:
1. Does the state live solely inside one process?
2. Is losing state on worker restart acceptable?
3. Can retries repeat the operation?
4. Do multiple processes update it concurrently?
5. Must the result be independent of ordering?
6. Is transactional or durable consistency required?

If the state is distributed business state, JVM locks are rarely the right tool. Prefer keyed state, database transactions, versioned compare-and-set, append-only logs, or workflow/state stores per contract.

## 20. Testing Schedule Independence

A single-threaded test cannot prove parallel safety.

Testing techniques:
- Run with varying parallelism levels.
- Shuffle input ordering.
- Run identical inputs repeatedly.
- Generate bursts to increase concurrency.
- Inject varying delays into independent branches.
- Retry identical events and verify idempotency.
- Restart workers/processes in test environments.
- Compare outputs by key/version instead of arbitrary order.
- Use property-based tests for aggregation laws.
- Verify invariants across all valid permutations.

If outputs change merely by raising workers from 1 to 8, the logic likely depends on execution schedule or unsafe shared state.

### 20.1. Do not check only total counts

Equal input and output counts do not prove no events were lost or duplicated. Check event IDs, keys/versions, checksums, or per-partition/window reconciliation.

## 21. Procedure for Fixing Shared Mutable State

1. **Locate state:** static variables, singletons, mutable fields, collections, and captured callback variables.
2. **Identify ownership:** does state belong to an event, key, window, worker, or the entire system?
3. **Define semantics:** do you need a sum, latest version, ordered history, or state machine?
4. **Define lifecycle:** creation, updates, expiration, checkpointing, and restoration.
5. **Isolate computation:** convert logic into pure transforms wherever possible.
6. **Produce immutable outputs:** each node returns results instead of mutating shared objects.
7. **Pick aggregation:** Combine/reduce if the merge operation satisfies mathematical requirements.
8. **Pick managed state:** keyed/windowed state when state must persist across events.
9. **Protect side effects:** idempotency keys and transactional/durable boundaries.
10. **Test schedules:** vary parallelism, input order, delays, and retries.
11. **Re-measure:** throughput, queues, contention, and correctness.
12. **Remove legacy state:** only after all callers adopt the new contract.

## 22. Practice Exercise: Worker-Schedule-Dependent Revenue Totals

A pipeline receives `PaymentEvent`s from multiple partitions. Legacy code uses a static `HashMap` to sum revenue by `storeId` and a `latestPayment` variable to store the most recently processed payment. When workers increase from 1 to 8, revenue totals are sometimes too low and `latestPayment` varies across runs.

Answer:

1. Why is a static `HashMap` not global state in a distributed pipeline?
2. Why can compound addition on `Long` lose updates?
3. If switched to `ConcurrentHashMap`, which issues are solved and which remain?
4. Why does `latestPayment` depend on execution order?
5. How can revenue be modeled with `KV<storeId, amount>` and `Combine.perKey`?
6. What condition must integer addition satisfy for order-independent merging?
7. If the business-latest payment is required, what version/timestamp field is needed?
8. Why doesn't `AtomicReference` prevent duplicate retries?
9. When should keyed state vs. a database transaction be used?
10. Which tests prove outputs stay unchanged when parallelism changes?

<details>
<summary>Suggested Solution</summary>

A static HashMap exists only inside one JVM/worker; other workers have separate copies. Concurrent HashMap updates can also lose updates or corrupt internal structures. ConcurrentHashMap improves structural safety and per-key atomic operations, yet neither creates global state nor defines business ordering. `latestPayment` uses last-write-wins by callback timing, making it unstable.

Map each payment to `KV(storeId, amount)` and use `Combine.perKey`/`Sum` so the runtime merges partial aggregates. Integer addition is associative and commutative within non-overflow bounds; if overflow is possible, add range/checked arithmetic rules. For the latest payment, use a source-issued version or sequence and update only when incoming version is newer. `AtomicReference` synchronizes only within one process, not across retries on other workers. Keyed state fits per-key/window state in a stream runtime; database transactions/conditional updates fit when state needs durability and cross-system sharing. Test with parallelism 1 and 8, input permutations, duplicates, delays, and retries; compare per-store aggregates and latest versions.

</details>

### Self-check questions

1. **Why doesn't dataflow guarantee global order?** Only dependencies constrain order; independent branches may follow different schedules.
2. **What is a race condition?** Results depending on how concurrent operations interleave.
3. **What does AtomicLong solve?** Atomic updates within one JVM, not global distributed state.
4. **Does synchronized coordinate multiple workers?** No; locks coordinate only threads sharing that monitor within one process.
5. **What does ConcurrentHashMap guarantee?** Structural safety and concurrent operations per contract, not schedule-independent business semantics.
6. **What is the benefit of pure transforms?** Outputs depend solely on explicit inputs/config, making them easy to parallelize, retry, and test.
7. **When should Combine be used?** When aggregation has a merge operation meeting associativity and semantic requirements.
8. **Why can floating-point sums differ?** Floating-point addition is not strictly associative due to rounding.
9. **How does keyed state differ from static fields?** Keyed state has runtime-managed ownership/lifecycle and can support checkpoints/recovery.
10. **How do retries affect side effects?** They can repeat them; idempotency or appropriate transactions are required.
11. **How do you guarantee the latest event?** Use version/sequence numbers or an ordering contract, not whichever callback finishes last.
12. **How do you test schedule independence?** Vary parallelism, permutations, delays, and retries, then compare results against the contract.

## 23. Terms to Remember

| Term | Meaning |
| --- | --- |
| **Shared mutable state** | Mutable state accessed concurrently by multiple tasks/threads/workers |
| **Race condition** | Outcome depending on interleaving order of concurrent operations |
| **Lost update** | One update overwritten by another update |
| **Atomicity** | Operation executed as an indivisible unit per contract |
| **Visibility** | Other threads observing memory updates per the Java Memory Model |
| **Happens-before** | Ordering/visibility relationship between operations |
| **Determinism** | Same inputs and contract yielding identical results under any valid schedule |
| **Pure function** | Function depending solely on explicit inputs with no hidden side effects |
| **Immutable result** | Result never mutated after creation |
| **Associative operation** | Combine operation satisfying associativity |
| **Commutative operation** | Combine operation satisfying commutativity |
| **Keyed state** | State owned per key within the runtime |
| **Window state** | State scoped by key and window |
| **Idempotency** | Repeated execution causing no extra unintended side effects |
| **Retry** | Re-executing work after a failure |
| **Execution order** | Order in which the runtime actually executes tasks |
| **Completion order** | Order in which tasks finish |

## 24. Conclusion

Using shared state that makes results depend on execution schedules is a common mistake when shifting from sequential thinking to dataflow. A graph only guarantees declared dependencies; independent nodes can run in parallel, callbacks finish out of order, workers have isolated local state, and retries can repeat side effects. Locks, volatile, atomics, and concurrent collections solve parts of in-process concurrency, yet do not automatically establish deterministic semantics or distributed state.

Prefer pure transforms and immutable results; use Combine/reduce when merge laws hold; use keyed/windowed state or durable stores when business state is needed; attach versions/sequences when order matters; make side effects idempotent. Finally, test across varying parallelism, input orders, delays, and retries. Correctness must come from data contracts and explicit dependencies, never from a lucky execution schedule.
