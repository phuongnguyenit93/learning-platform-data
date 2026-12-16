# Testing Ordering Only Where the Contract Requires It

## 1. Why is testing ordering error-prone?

In **Dataflow Programming**, data flows through many nodes and edges. Some pipelines must preserve order because ordering is part of business semantics; other pipelines only need to process all records and produce equivalent results, regardless of the order in which tasks finish.

If tests always assume outputs must appear in input order, they may fail legitimately when the runtime executes in parallel, changes partitioning, or completes asynchronous tasks on a different schedule. Conversely, ignoring order where the contract requires it lets bugs corrupt state or results.

Core principle:

**Assert ordering only where the contract of a source, operator, edge, or sink promises it. Everywhere else, verify content, cardinality, dependency relationships, or result invariants.**

```mermaid
flowchart TB
    C["Ordering contract"] --> D{"Is order guaranteed?"}
    D -->|"Yes"| O["Assert exact promised order"]
    D -->|"No"| U["Assert result set / invariants"]
    D -->|"Partial only"| P["Assert partial order / per-key order"]
    O --> R["Test matches semantics"]
    U --> R
    P --> R
```

Tests must not infer a guarantee merely because one run happened to produce a stable order. Coincidental ordering can vanish when changing thread count, partition count, batch size, executor, or runtime version.

## 2. Distinguishing types of ordering

The word "order" has multiple meanings. Before writing an assertion, identify which kind you are checking.

| Order type | Meaning | Example |
| --- | --- | --- |
| Source/encounter order | Order in which elements are supplied by the source. | Elements in a `List`. |
| Emission order | Order in which an operator emits outputs. | A Publisher emits item A then B. |
| Completion order | Order in which asynchronous tasks finish. | Request B returns before request A. |
| Per-key order | Order of events sharing the same key. | Commands on the same account. |
| Partition order | Order within a single partition/shard. | Offsets in one Kafka partition. |
| Global order | A single total order across all data. | System-wide sequence. |
| Event-time order | Order by event timestamp. | Event 10:01 arrives after event 10:02. |
| Causal/partial order | Before/after relation due to dependencies. | B runs only after A finishes. |

These order types do not imply one another. For example, a source with encounter order does not guarantee downstream async requests complete in that order. A Reactive Streams subscription serializing callbacks also cannot restore source order that was already shuffled before items reached the Publisher.

## 3. Where do ordering contracts live?

Ordering can be specified across multiple layers:

1. **Source contract:** what encounter order, offset, or sequence does the source have?
2. **Operator contract:** do map/filter preserve order? Does flatMap preserve order or not?
3. **Partition contract:** are records with the same key routed to the same partition?
4. **Scheduler contract:** which task dependencies must run first?
5. **Transport contract:** does the channel preserve send/receive order?
6. **Sink contract:** in what order are outputs written and committed?
7. **Business contract:** do results require ordering by time, version, or business sequence?

A sound test ties its assertion to the exact layer providing that guarantee.

### 3.1. Do not turn implementation details into contracts

Suppose a test currently observes `map` outputting in input order. If the API or runtime does not promise that, an ordering assertion tests an implementation detail. When the runtime optimizes with parallel execution, the test may fail even though results are valid.

### 3.2. State guarantees explicitly in the design

Instead of saying "the stream preserves order," state specifics:

- Preserves the source's encounter order.
- Preserves event order within each `accountId`.
- Does not guarantee order across different accounts.
- Guarantees output only after dependencies complete.
- Does not guarantee completion order of remote requests.

Precise scoping keeps both implementation and tests from over-interpreting guarantees.

## 4. Ordered and unordered in Java Streams

A Java `Stream` may have encounter order depending on its source and intermediate operations.

- A `List` stream has encounter order by element position.
- `HashSet` does not provide a guaranteed stable iteration order.
- **`unordered()`** tells the runtime downstream does not require preserving encounter order.
- **`forEachOrdered()`** requires the action to execute in encounter order when the stream is ordered.
- **`forEach()`** on a parallel stream does not guarantee actions run in encounter order.

### 4.1. When to use `forEachOrdered`?

```java
List<Integer> values = List.of(1, 2, 3, 4, 5);

values.parallelStream()
        .map(value -> value * 10)
        .forEachOrdered(System.out::println);
```

If the stream has encounter order, `forEachOrdered` executes actions in that order. However, enforcing order can constrain parallel execution of the terminal action. Use it only when output order is genuinely required.

### 4.2. When order does not matter

```java
long total = values.parallelStream()
        .unordered()
        .mapToLong(Integer::longValue)
        .sum();
```

For suitable aggregations, element order does not change the result's meaning. Do not force the runtime to maintain order just to test an intermediate sequence.

### 4.3. Checking unordered results

If the contract requires only the right multiset of elements, compare by multiset or frequency count rather than sorting mechanically before comparing.

For example:

```java
assertEquals(
        Map.of("a", 2L, "b", 1L),
        actual.stream().collect(Collectors.groupingBy(
                Function.identity(),
                Collectors.counting()
        ))
);
```

This checks both content and multiplicity, avoiding the duplicate-masking bug of converting directly to a `Set`.

## 5. Ordering in `CompletableFuture`

`CompletableFuture` models completion dependencies, not a default completion order among independent tasks.

### 5.1. Dependency chains with causal order

```java
CompletableFuture<String> result =
        loadCustomerAsync()
                .thenCompose(customer -> loadOrdersAsync(customer.id()))
                .thenApply(this::summarize);
```

`loadOrdersAsync` is called only after `loadCustomerAsync` completes successfully and supplies a `Customer`. `summarize` runs only after the order list is ready.

This is causal order induced by dependencies, not a promise that callbacks execute on the same thread.

### 5.2. Two independent tasks have no fixed completion order

```java
CompletableFuture<String> profile = loadProfileAsync();
CompletableFuture<String> recommendations = loadRecommendationsAsync();

CompletableFuture<String> combined =
        profile.thenCombine(
                recommendations,
                (p, r) -> p + " | " + r
        );
```

`profile` and `recommendations` can finish in either order. `thenCombine` requires only that both finish before constructing the combined result.

Tests must not demand `profile` finish before `recommendations` unless such a dependency contract exists.

### 5.3. `allOf` does not sort results by completion time

`allOf` waits for every future to complete. It does not produce a list ordered by completion time. If you need input order, keep the original list of futures and read results from that list after `allOf` completes.

If business logic needs completion order, build a dedicated completion-event collector and test those semantics directly.

## 6. Ordering in Reactive Streams

Reactive Streams requires signal serialization within a single subscription. That means a `Subscriber` will not receive concurrent `onNext` calls on the same subscription.

However, distinguish:

- Signal serialization: callbacks do not overlap concurrently on the same `Subscriber`.
- Emission order: the order in which a `Publisher` emits items.
- Source order: initial order before operators.
- Business order: the order required by business semantics.

An async operator may process items concurrently and emit results in completion order if its implementation has those semantics. The protocol does not automatically require every operator to preserve source order.

### 6.1. Testing signal serialization

You can use an atomic flag to detect concurrent `onNext` calls:

```java
AtomicBoolean inOnNext = new AtomicBoolean();

void onNext(Item item) {
    if (!inOnNext.compareAndSet(false, true)) {
        throw new AssertionError("Concurrent onNext");
    }
    try {
        process(item);
    } finally {
        inOnNext.set(false);
    }
}
```

This illustrates the protocol contract. Real tests should record failures in the test harness instead of throwing an exception on an arbitrary thread and hoping the test runner catches it.

### 6.2. Testing demand and order independently

A `Subscriber` can request batches of items and verify it never receives more than demanded. If the contract promises no payload order, assertions should check counts and contents as a multiset rather than asserting a sequence.

## 7. Ordering by key and partition

Many systems do not require global order. They only require preserving the order of events sharing the same key.

For example:

```text
Input:
  account-A: deposit 100 (seq 1)
  account-B: deposit  50 (seq 1)
  account-A: withdraw 30 (seq 2)
  account-B: withdraw 10 (seq 2)

Required:
  account-A: seq 1 before seq 2
  account-B: seq 1 before seq 2

Not required:
  relative order between account-A and account-B
```

### 7.1. Why does per-key order matter?

For account balances, a withdrawal may depend on an earlier deposit. If events for the same account are processed out of order, state can become wrong even when every individual record is valid.

### 7.2. Do not over-specify across keys

If `account-A` and `account-B` are independent, tests should not require all `account-A` events to appear before `account-B`. That limits parallelism and tests a guarantee the business does not need.

### 7.3. Testing per-key order

Group outputs by key, then check sequence order within each group:

```java
Map<String, List<Long>> sequencesByAccount =
        output.stream().collect(Collectors.groupingBy(
                Event::accountId,
                Collectors.mapping(Event::sequence, Collectors.toList())
        ));

assertEquals(List.of(1L, 2L), sequencesByAccount.get("account-A"));
assertEquals(List.of(1L, 2L), sequencesByAccount.get("account-B"));
```

This example assumes outputs within each key are collected in emission order. If an API provides only an unordered output collection, use sequence metadata and verify state/ordering logic at the proper boundary.

## 8. Event time is not arrival order

In stream processing, events may arrive out of order relative to their business timestamps:

```text
Arrival order:
  event-time 10:02
  event-time 10:01
  event-time 10:03

Event-time order:
  10:01 -> 10:02 -> 10:03
```

Watermarks express event-time progress under a lateness assumption. They do not automatically reorder every record.

### 8.1. What to test

- Timestamps are extracted from the right field.
- Watermark generators reflect the chosen out-of-order bound.
- Windows emit results accurately by event time.
- Late events are handled according to allowed lateness/side-output policies.
- Events arriving after the watermark are not silently treated as on-time.

### 8.2. Do not assert arrival order when the contract is event time

If a source can emit event 10:02 before 10:01, a test requiring the callback to receive 10:01 before 10:02 is wrong at the source boundary. Test the window outputs or ordering guarantees the operator actually provides after watermarking.

### 8.3. Watermarks and ties

Two events with the same timestamp may have no guaranteed relative order. If business rules require deterministic tie-breaking, add a sequence number or unique event ID and include it in the comparator/contract.

## 9. Global order is an expensive requirement

Global order demands a single total order across all partitions. In distributed systems, this may require:

- A sequence allocator/coordinator.
- A single partition or single writer.
- A reorder buffer.
- Barriers or cross-partition synchronization.
- Serialized output commits.

These mechanisms increase latency and memory while reducing parallelism.

Before demanding global order, ask whether per-key order or causal order suffices.

### 9.1. Test global order only when contracted

For example, an append-only log with a global sequence assigned by a sequencer. Then tests can verify strictly increasing sequences:

```java
for (int i = 1; i < output.size(); i++) {
    assertTrue(output.get(i - 1).sequence()
            < output.get(i).sequence());
}
```

If the system has no sequencer or global-order contract, this assertion invents a requirement that does not exist.

## 10. Partial order and happens-before

Many systems need specific before/after relationships rather than a total order.

For example:

- A must complete before B.
- B and C are independent.
- D runs only after both B and C.

```mermaid
flowchart LR
    A["A"] --> B["B"]
    B --> D["D"]
    A --> C["C"]
    C --> D
```

Required relations:

- A before B.
- A before C.
- B before D.
- C before D.

There is no requirement that B precede C or C precede B.

### 10.1. Test relationships instead of full sequences

Record timestamps or event markers at boundaries and assert only the required relationships. Avoid comparing a whole trace when the contract specifies only dependencies.

### 10.2. Happens-before in Java

The Java Memory Model defines happens-before relationships via synchronization actions such as lock/unlock, `volatile`, thread start/join, and concurrency utilities. Chronological order observed in logs does not substitute for happens-before.

If concurrency tests need to prove visibility or coordination, use synchronization primitives with clear semantics such as `CountDownLatch`, `CyclicBarrier`, `Semaphore`, or `BlockingQueue`.

## 11. Avoid testing with `Thread.sleep`

A test like:

```java
startPipeline();
Thread.sleep(500);
assertEquals(expected, output);
```

does not prove the pipeline has finished. Slow hosts may need more than 500 ms; fast hosts finish sooner. Tests become flaky or needlessly slow.

Instead, wait for a completion condition:

```java
CompletableFuture<Result> result = startPipeline();

Result actual = result.get(2, TimeUnit.SECONDS);
assertEquals(expected, actual);
```

Here the timeout caps test runtime to detect hangs; it is not a mechanism for controlling execution order.

### 11.1. Using `CountDownLatch`

When testing callbacks:

```java
CountDownLatch completed = new CountDownLatch(1);

publisher.subscribe(new Flow.Subscriber<>() {
    @Override
    public void onSubscribe(Flow.Subscription subscription) {
        subscription.request(1);
    }

    @Override
    public void onNext(Item item) {
        observed.add(item);
    }

    @Override
    public void onError(Throwable error) {
        failure.set(error);
        completed.countDown();
    }

    @Override
    public void onComplete() {
        completed.countDown();
    }
});

assertTrue(completed.await(2, TimeUnit.SECONDS));
```

In a complete test, `observed` and `failure` must be thread-safe or read only after the latch establishes a synchronization boundary. Never place assertions directly inside callback threads if the test framework does not guarantee propagating failures back to the test thread.

## 12. Using controllable executors to test async order

To verify B runs only after A, you do not need to rely on random timing. You can use manual futures:

```java
CompletableFuture<String> source = new CompletableFuture<>();
List<String> trace = new CopyOnWriteArrayList<>();

CompletableFuture<String> result = source.thenCompose(value -> {
    trace.add("next-started");
    return CompletableFuture.completedFuture(value + "-done");
});

assertTrue(trace.isEmpty());
source.complete("source");

assertEquals("source-done", result.join());
assertEquals(List.of("next-started"), trace);
```

Manual futures let the test decide exactly when dependencies finish. For `*Async` callbacks, pass a controllable executor or single-threaded executor to create a deterministic execution schedule.

### 12.1. A single-threaded executor does not prove thread safety

Single-threaded executors are useful for testing logic under a clear schedule, but they do not create true concurrency. Add multi-threaded tests or stress tests when checking for race conditions.

### 12.2. Avoid relying on the common pool in unit tests

If tests depend on `ForkJoinPool.commonPool()`, ordering and timing can be affected by other test workloads. Supplying an explicit executor provides better isolation and control.

## 13. Testing partial order with event traces

A practical approach is recording event markers and checking only the required relationships:

```java
record TraceEvent(String name, long sequence) {}

Map<String, Long> positions = trace.stream().collect(
        Collectors.toMap(TraceEvent::name, TraceEvent::sequence)
);

assertTrue(positions.get("A-complete") < positions.get("B-start"));
assertTrue(positions.get("B-complete") < positions.get("D-start"));
assertTrue(positions.get("C-complete") < positions.get("D-start"));
```

Do not assert `B-start` before `C-start` or vice versa if B and C are independent.

In distributed systems, per-process local sequences do not form a global clock. When causal tracing is needed, use correlation/parent spans or suitable logical sequences rather than comparing wall-clock timestamps across machines.

## 14. Testing order with buffering/reordering operators

Some operators intentionally preserve or alter order:

| Operator | Possible behavior |
| --- | --- |
| Sequential map/filter | Usually preserves encounter order if required by the API contract. |
| flatMap | May interleave outputs from inner streams. |
| Async enrichment | May emit in completion order or preserve input order depending on implementation. |
| batch | Groups multiple inputs and emits by batch boundaries. |
| window | Emits when triggers/window conditions fire, not necessarily in arrival order. |
| merge | Interleaves multiple sources by emission timing. |
| sort/reorder buffer | Actively sorts by comparator/sequence. |

### 14.1. Testing operators against contracts

If async enrichment promises to preserve input order, tests must deliberately create reversed completions and verify outputs still match input order.

If an operator promises completion order, tests should verify items emit as their tasks finish rather than imposing input order.

If an operator promises neither, test content and cardinality without locking the implementation to one schedule.

## 15. Deterministic tests for out-of-order completion

Example testing two async tasks completing in reverse input order:

```java
CompletableFuture<String> first = new CompletableFuture<>();
CompletableFuture<String> second = new CompletableFuture<>();

List<String> completionOrder = new CopyOnWriteArrayList<>();
first.thenAccept(completionOrder::add);
second.thenAccept(completionOrder::add);

second.complete("second");
first.complete("first");

assertEquals(List.of("second", "first"), completionOrder);
```

This test checks completion order of two manually controlled futures. It does not claim every pipeline must emit in completion order. If an operator must preserve input order, test its adapter with these two futures and assert against the adapter's contract.

## 16. Property-based testing for ordering invariants

With large inputs or many keys, a few fixed examples can miss edge cases. Property-based testing can generate:

- Many keys and sequences.
- Out-of-order arrivals.
- Duplicate sequences.
- Varying partition sizes.
- Randomly ordered task completions.
- Empty batches or partial trailing batches.

Properties to check:

1. Within each key, output sequences increase per contract.
2. No dropped or duplicated events if the contract requires observable exactly-once.
3. Predecessor dependencies always precede successors.
4. Unordered outputs still match the exact input multiset.
5. Window results contain no events outside their time range.

Property tests should use reproducible seeds so failing runs can be replayed.

## 17. Concurrency stress tests and their limits

Stress tests running repeatedly with varying thread counts, schedules, and inputs help catch race/order bugs. However:

- Passing many runs does not prove race-freedom.
- One execution schedule does not represent all interleavings.
- Stress tests do not replace defining contracts and checking invariants.
- Overly short timeouts can fail due to host load rather than logic bugs.

Combine deterministic unit tests, property-based tests, and stress tests. For complex Java concurrency, consider specialized concurrency testing tools in the project.

## 18. Ordering and retry/replay

Retries can cause an event to appear multiple times or arrive later than subsequent events. Checkpoint/replay in a stream processor restores state without necessarily reproducing the exact same physical execution schedule.

Tests must distinguish:

- Order in which events are supplied by the source.
- Order in which events are processed.
- Order in which side effects are committed.
- Order of records observed at the sink.

If the contract requires sink commits in sequence order, assert at the sink boundary. Checking operator callbacks alone is insufficient.

### 18.1. Idempotency and sequences

A consumer may use event IDs to deduplicate and sequences to detect gaps/reordering. This is business logic that must be tested independently of callback order.

### 18.2. Exactly-once does not imply global order

Exactly-once concerns observable/committed results not being lost or duplicated per semantics. It does not automatically guarantee all records commit in a single global order.

## 19. Java 17 example: testing per-key order without forcing global order

Suppose outputs are processed events. The contract requires preserving sequence order within each account, while different accounts may interleave.

Illustrative code, saved as `PerKeyOrderAssertions.java`:

```java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

public final class PerKeyOrderAssertions {
    record Event(String accountId, long sequence, String action) {}

    static void assertPerKeySequence(List<Event> output) {
        Map<String, List<Long>> byAccount = output.stream()
                .collect(Collectors.groupingBy(
                        Event::accountId,
                        Collectors.mapping(
                                Event::sequence,
                                Collectors.toList()
                        )
                ));

        byAccount.forEach((account, sequence) -> {
            for (int i = 1; i < sequence.size(); i++) {
                if (sequence.get(i - 1) >= sequence.get(i)) {
                    throw new AssertionError(
                            "Out-of-order events for " + account
                                    + ": " + sequence);
                }
            }
        });
    }
}
```

This test does not require `account-A` to appear before `account-B`. It checks only that sequences increase within each account.

If the output collection does not preserve emission order, sort by sequence and verify uniqueness/gaps per contract; never treat an arbitrary collection iteration order as evidence.

## 20. Java 17 example: testing partial order with `CompletableFuture`

The example below proves D starts only after both B and C complete. It imposes no order between B and C.

```java
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CopyOnWriteArrayList;

public final class PartialOrderTest {
    public static void main(String[] args) {
        CompletableFuture<String> source = new CompletableFuture<>();
        CompletableFuture<String> branchB = new CompletableFuture<>();
        CompletableFuture<String> branchC = new CompletableFuture<>();
        List<String> trace = new CopyOnWriteArrayList<>();

        CompletableFuture<String> result = source.thenCompose(value -> {
            trace.add("A-complete");
            return branchB.thenCombine(branchC, (b, c) -> {
                trace.add("D-start");
                return b + c;
            });
        });

        source.complete("A");
        branchC.complete("C");
        if (trace.contains("D-start")) {
            throw new AssertionError("D started before B completed");
        }

        branchB.complete("B");

        if (!"BC".equals(result.join())) {
            throw new AssertionError("Unexpected result");
        }
        if (trace.indexOf("A-complete") > trace.indexOf("D-start")) {
            throw new AssertionError("Dependency order violated");
        }
    }
}
```

The test explicitly controls when each branch finishes. C finishes before B, yet D runs only after both complete. No `sleep` or thread assumptions are needed.

## 21. Checklist for writing ordering assertions

Before adding an ordering assertion, answer:

1. Which contract promises this ordering?
2. Is the scope global, per-key, per-partition, or purely causal?
3. Does the order refer to arrival, emission, completion, or commit?
4. Does the operator buffer, run concurrently, or reorder?
5. Does the source have encounter order?
6. Can invariants be checked instead of a full sequence?
7. Does the test depend on `sleep`, the common pool, or a default scheduler?
8. If the test fails, can the failing schedule be reproduced?

If you cannot identify an explicit guarantee, do not assert strict ordering.

## 22. Common testing mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Asserting full output in input order without a contract | Tests flake when parallelism changes. | Check multisets or invariants. |
| Confusing signal serialization with source order | Misses reordering before the Subscriber. | Test each boundary against its contract. |
| Asserting completion order of independent tasks | Locks tests to an accidental schedule. | Check only dependencies or final results. |
| Enforcing global order when only per-key is needed | Restricts concurrency and introduces coupling. | Group by key and check per-group sequences. |
| Using a `Set` to compare results | Fails to catch duplicates. | Compare multisets/count maps. |
| Using `Thread.sleep` to wait for the pipeline | Flaky on slow/busy machines. | Futures, latches, barriers, and timeouts. |
| Testing only a single schedule | Misses other interleavings. | Control completions and add stress/property tests. |
| Using wall-clock timestamps for global order | Clocks across machines can skew. | Sequences or causal metadata. |
| Ignoring late events | Event-time windows/order break. | Test watermarks and late policies. |
| Not testing retry/replay at the sink | Duplicates or out-of-order commits. | Test delivery and idempotency at sink boundaries. |
| Asserting order from `HashSet` iteration | Relies on unguaranteed order. | Compare unordered contents. |
| Using a single-threaded executor to claim thread-safety | Creates no real concurrency. | Add concurrent/stress tests. |

## 23. Process for designing order-aware tests

### Step 1 — Extract ordering contracts

Read source/operator/edge/sink contracts and note ordering scopes. Distinguish source order, per-key, global, event-time, and causal order.

### Step 2 — Choose verification boundaries

Test ordering where the guarantee is created or must be preserved. Do not test a guarantee at a boundary not responsible for it.

### Step 3 — Choose appropriate assertions

- Exact sequence for total order.
- Per-key sequences for per-key order.
- Partial-order assertions for dependencies only.
- Multiset/count when unordered.
- Windows/invariants for event-time semantics.

### Step 4 — Control the schedule

Use manual `CompletableFuture`s, controllable executors, latches/barriers, or test schedulers. Avoid `sleep` and timing assumptions.

### Step 5 — Test out-of-order cases

Let later tasks finish before earlier ones; emit late events; interleave multiple keys; verify the operator preserves its contract.

### Step 6 — Test concurrency and retries

Run multiple workers, duplicates/replays, cancellations, and failures at different points. Inspect committed outputs, not just callbacks.

### Step 7 — Keep tests reproducible

Save seeds, event traces, and inputs when property/stress tests fail. Timeouts must be generous enough to avoid sensitivity to host speed.

## 24. Self-assessment exercises

**Exercise A — Contract.** A parallel stream processes a `List`, but the API only promises the sum. Should you assert the output order of `forEach`?

**Hint:** No. `forEach` on a parallel stream does not promise encounter order; verify contents/count or use `forEachOrdered` only if ordering is truly needed.

**Exercise B — CompletableFuture.** In what order do two independent futures complete?

**Hint:** No fixed order. Tests must not assume one future finishes before the other.

**Exercise C — Per-key.** Do two independent accounts need global ordering if each account must preserve sequence?

**Hint:** No. Check ordering only within each account.

**Exercise D — Reactive Streams.** Does serialized `onNext` signal delivery mean events follow source order?

**Hint:** No. Upstream operators may have reordered them; the protocol governs only signal serialization on the subscription.

**Exercise E — Event time.** Event 10:01 arrives after event 10:02. What test is appropriate?

**Hint:** Test timestamps, watermarks, windows, and late-event policies instead of demanding the source re-emit in event-time order.

**Exercise F — Partial order.** A must precede B and C; D must follow both B and C. Must B precede C?

**Hint:** No. B and C are independent; assert only the stated dependency relations.

**Exercise G — Test synchronization.** Why does `Thread.sleep(1000)` fail to prove a callback completed?

**Hint:** Sleep merely waits for time to pass rather than synchronizing on completion state. Use a future/latch with a timeout.

**Exercise H — Duplicates.** Why can converting outputs to a `Set` before comparing mask bugs?

**Hint:** Sets eliminate duplicates; use a multiset or frequency map to catch dropped/duplicated events.

## 25. Takeaways

**Ordering tests must mirror the ordering contract, not an accidental execution schedule.** Distinguish encounter, emission, completion, per-key, partition, global, event-time, and causal order. When a contract guarantees only partial order, verify partial order or invariants instead of forcing all outputs into a single sequence.

Use futures, latches, barriers, and controllable executors to write deterministic tests; avoid `Thread.sleep` and reliance on the common pool. For unordered guarantees, verify multisets/counts so duplicates and dropped records are still caught. Test protocol, operator, and sink boundaries separately to verify ordering exactly where the contract requires it.
