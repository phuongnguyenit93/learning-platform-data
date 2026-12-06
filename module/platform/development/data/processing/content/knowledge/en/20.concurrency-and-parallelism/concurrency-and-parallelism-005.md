# Avoiding Races When Updating Shared Accumulators

> **Chapter:** Concurrency and Parallelism  
> **Module:** DATA_PROCESSING — Design data processing pipelines through normalization, filtering, transformation, grouping, joining, and aggregation combined with Java Collections and the Stream API; distinguish batch, streaming, and distributed processing while resolving state, time windows, backpressure, failures, and result verification.

## 1. Learning Objectives

After this lesson, you can:

1. Explain **race conditions**, **data races**, and **lost updates** when multiple workers update the same accumulator.
2. Distinguish **atomicity, visibility, happens-before, determinism, and idempotency**; understand why `volatile` does not make `count++` an atomic increment.
3. Identify hazards of `HashMap`, `ArrayList`, mutable holders, and side-effecting lambdas when using `parallelStream`.
4. Compare **worker-local state then merge**, **parallel collectors**, **`ConcurrentHashMap.merge/compute`**, **`synchronized/Lock`**, and **`AtomicLong/LongAdder`**.
5. Write a **Java 17** example demonstrating a controlled lost update and computing an accurate report via three safe strategies.
6. Define atomic boundaries for **count+sum**, **dedup+aggregate**, **group-changing UPDATEs**, and **checkpoint+sink**.
7. Analyze **hot keys, contention, partitioning, memory, backpressure, and replays** across batch, streaming, and distributed processing.
8. Test scaling worker counts / changing chunk sizes, verify invariants, and reconcile results by key.

## 2. Problem: Parallelizing Captured Revenue Totals

The pipeline receives validated `CAPTURED` events in the same currency unit **VND**, where each `eventId` represents **one distinct transaction**. We need transaction counts and total amounts by `accountId`.

| eventId | accountId | amountVnd |
| --- | --- | ---: |
| E01 | A | 100000 |
| E02 | B | 70000 |
| E03 | A | 50000 |
| E04 | B | 40000 |
| E05 | A | 30000 |
| E06 | B | 10000 |
| E07 | A | 20000 |
| E08 | B | 5000 |

**Correct** result for this dataset:

| Account | count | totalVnd |
| --- | ---: | ---: |
| A | 4 | 200000 |
| B | 4 | 125000 |
| **Total** | **8** | **325000** |

In a sequential loop, we can update each keyed total directly. However, when scaling from one thread to many and letting them **all mutate a shared `HashMap<String,MutableSummary>`**, the result can come up short on money even though every event was read and no exception was thrown.

**Business invariant:** increasing thread count, reordering processing, or splitting input into different chunks **must not change count/sum**, given the same input, contract, initial state, and rule version.

Note: this example focuses on accumulator races **after validation/dedup**. With at-least-once source delivery, add dedicated dedup/replay protection; using a concurrent map does not prevent adding a twice-delivered event twice.

## 3. Lost Update: One Line of Java Is Not One Atomic Operation

### 3.1. Two threads reading and overwriting each other

Suppose A's current total is 100000 VND. Two workers receive more events:

- Worker 1: +50000 VND.
- Worker 2: +30000 VND.

Easy-to-write code:

~~~java
totalVnd += amountVnd;
~~~

In reality, this comprises **read old value, add, and write new value**. One possible interleaving:

| Step | Worker 1 | Worker 2 | Shared value |
| ---: | --- | --- | ---: |
| 1 | Read 100000 | | 100000 |
| 2 | | Read 100000 | 100000 |
| 3 | Compute 150000 | | 100000 |
| 4 | | Compute 130000 | 100000 |
| 5 | Write 150000 | | 150000 |
| 6 | | Write 130000 | **130000** |

The true total is **180000**, yet **130000** remains. If the writes occur in the reverse order, the result is 150000. This is a **lost update**, not a rounding bug or missing source data.

`count++`, `sum += x`, and `map.get(key)` → compute → `map.put(key,newValue)` all suffer from the same issue when multiple threads touch state without synchronization at the right scope.

### 3.2. Race condition vs. data race

- **Race condition:** correctness depends on the timing/interleaving order of competing actions; can occur in JVM heap, database transactions, or distributed workflows.
- **Data race:** threads make conflicting accesses to the same memory location, at least one being a write, without an appropriate synchronization/happens-before relationship in the Java Memory Model.
- **Lost update:** a specific manifestation where one write overwrites another's effect.
- **Check-then-act race:** two threads both see a condition still hold and both act—for example, both checking that an `eventId` has not been processed yet.

Even if each individual read or write seems "fast," a business operation composed of **multiple operations** can still be non-atomic.

### 3.3. Shared HashMap and mutable value objects share the risk

Counterexample:

~~~java
// Assumes totals and payments are already declared.
Map<String, Long> totals = new HashMap<>();

payments.parallelStream().forEach(payment -> {
    long old = totals.getOrDefault(
        payment.accountId(), 0L
    );
    totals.put(
        payment.accountId(),
        Math.addExact(old, payment.amountVnd())
    );
});
~~~

Two problems exist:

1. A plain `HashMap` is **not thread-safe for concurrent modifications**.
2. The `get–add–put` sequence is **not atomic**, so updates can still be lost even if individual reads and writes were insufficiently wrapped in synchronization.

A `ConcurrentModificationException` is not required to prove it wrong: failure may show up solely as **wrong output amounts**. Fail-fast iterators are not a thread-safety guarantee.

If the map holds a `MutableSummary` with mutable `count` and `sum` fields, even replacing the map with `ConcurrentHashMap` **does not protect the mutable fields inside the value** when threads retrieve the same object and mutate it concurrently.

## 4. Atomicity, Visibility, Ordering, and Idempotency

### 4.1. Atomicity: an operation cannot be interleaved mid-way

**Atomicity** must be understood by **scope**:

- `AtomicLong.incrementAndGet()` is atomic for **one counter variable**.
- `ConcurrentHashMap.merge(key,value,fn)` is atomic at the scope of **updating one key** per the map's contract.
- A `synchronized` block is atomic across threads **contending on the same lock/monitor**.
- Two merges on **two different keys** do not automatically form a joint transaction.
- Marking an event processed in a set and then updating a total in another map is not automatically atomic either.

Example:

~~~java
count.incrementAndGet();
sum.addAndGet(amount);
~~~

These are two separate operations. Another thread can read the new `count` paired with the old `sum`. To expose a consistent snapshot of the **(count,sum)** pair, use a versioned state object with atomic replacement/reads, a lock, or a commit/snapshot protocol.

### 4.2. `volatile` solves visibility, not read-modify-write

~~~java
final class WrongFix {
    private volatile long totalVnd;

    void add(long amount) {
        totalVnd += amount; // STILL vulnerable to lost updates
    }
}
~~~

`volatile` establishes visibility/ordering guarantees for reads and writes of that field, yet **does not fuse** read–add–write into an atomic operation. It fits simple flags such as a stop signal, not multi-threaded total accumulation.

### 4.3. Happens-before lets completed results be safely published

Java provides synchronization edges via `synchronized`, `Lock`, atomic/concurrent classes, and task completion. For instance, after `Future.get()` returns upon task completion, the main thread can read a **separate result map** built by the worker and published through the `Future`.

However, waiting for all `Future`s on the main thread **does not undo lost updates that already occurred** if workers mutated an unsynchronized shared `HashMap`.

**Happens-before** between completion and the reader is no substitute for **atomicity during updates**.

### 4.4. Determinism and idempotency are distinct properties

- **Determinism:** given the same valid inputs, contract, and snapshot/rule version, produces the same **logical result** regardless of scheduling within permitted commutativity/associativity bounds.
- **Idempotency:** re-delivering the same event/change does not apply its **business effect** a second time.

A completely thread-safe `ConcurrentHashMap` still adds E01 twice if the source sends **E01 twice**. A pipeline deduplicating by `eventId` can still lose money if it crashes after recording the dedup marker and before updating the aggregate.

## 5. Race-Prone Spots in a DATA_PROCESSING Pipeline

| Stage | Risky implementation | Consequence |
| --- | --- | --- |
| Global count/sum | Multiple threads calling `count++`, `total += x` | Lost updates |
| Group-by by key | Shared `HashMap<Key,MutableSummary>` | Wrong totals, concurrent map corruption |
| Dedup | `contains(id)` then `add(id)` then accumulate | Two workers accept the same ID |
| Exact distinct | Unsynchronized shared `HashSet` | Wrong counts, corrupted state |
| Top-K | Multiple threads mutating one `PriorityQueue` | Lost candidates, broken heap invariants |
| Join | Two branches adding/removing pending keyed state | Missed matches or double matches |
| Window | Updating keyed state while timer evicts | Lost updates or bogus window recreation |
| UPDATE/DELETE | Subtracting from old group and adding to new in separate transactions | Half-applied business update |
| Sink | Multiple writers updating same key without versions | Stale result overwrites newer one |
| Checkpoint | Committing offset before state/sink finishes | Lost events after restart |

**Per-container thread safety is insufficient** for a workflow spanning multiple states, source offsets, and sinks. You must define proper **observation/commit boundaries**.

## 6. Preferred Principle: Avoid Sharing Mutable Accumulators When Possible

If an aggregation decomposes into local results followed by a merge, prefer this design:

~~~mermaid
flowchart TB
    S["Validated / deduplicated source"] --> P["Split into chunks or partitions"]
    P --> A["Worker A: local Map"]
    P --> B["Worker B: local Map"]
    P --> C["Worker C: local Map"]
    A --> M["Merge partial accumulators"]
    B --> M
    C --> M
    M --> V["Reconcile count/sum per key"]
    V --> O["Publish verified output"]
~~~

Reasons:

1. Each worker mutates **only its own local map**.
2. Zero shared-mutable-state contention across workers while computing partial summaries.
3. The coordinator awaits task completion and merges sequentially, or uses a pure associative combiner.
4. Any key's result is built from **the sum of partial results**, independent of scheduling order.

For `Summary(count,sum)`, the valid combine operation is:

\[
(c_1,s_1)\oplus(c_2,s_2)
=(c_1+c_2,\;s_1+s_2).
\]

The identity element is `(0,0)`. On `long`, addition must detect overflow. For fractional currency, use exact integer minor units or fixed-scale decimals per contract; never treat `double` as the default for money.

**Trade-off:** worker-local maps can consume \(P\times K\) state when P workers all encounter K keys. Large worker counts or huge key counts inflate peak heap/GC; in that case use key partitioning, spill, external aggregation, or a state backend.

## 7. Java 17: One Controlled Race and Three Correct Solutions

### 7.1. Demo scope

The Java 17 code below is **standalone and compilable** in a single file `SafeAccumulatorExample.java`. It:

- Uses a `CyclicBarrier` to force two tasks to **both read `count=0`** before writing, demonstrating a lost update **on a controlled schedule** rather than luck.
- Computes the same dataset via three safe approaches: **local map + merge after `Future.get`**, **parallel collector with valid combiner**, and **per-key `ConcurrentHashMap.merge`**.
- Verifies all three results with `Map.equals` and prints key-sorted output.
- Connects to no broker/sink, and does not simulate UPDATE/DELETE or cross-crash exactly-once. Input is treated as **already validated with distinct `eventId`s**.

### 7.2. Complete code

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.Callable;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.CyclicBarrier;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.stream.Collectors;

public class SafeAccumulatorExample {

    record Payment(String eventId, String accountId, long amountVnd) {
        Payment {
            if (eventId == null || eventId.isBlank()
                    || accountId == null || accountId.isBlank()
                    || amountVnd <= 0) {
                throw new IllegalArgumentException("Invalid payment");
            }
        }
    }

    record Summary(long count, long totalVnd) {

        static Summary one(Payment payment) {
            return new Summary(1L, payment.amountVnd());
        }

        static Summary combine(Summary a, Summary b) {
            return new Summary(
                Math.addExact(a.count(), b.count()),
                Math.addExact(a.totalVnd(), b.totalVnd())
            );
        }
    }

    // Demo DELIBERATELY triggering a lost update.
    static long forcedLostUpdate() throws Exception {
        class UnsafeCounter { long value = 0L; }

        UnsafeCounter counter = new UnsafeCounter();
        CyclicBarrier bothHaveRead = new CyclicBarrier(2);
        ExecutorService pool = Executors.newFixedThreadPool(2);

        try {
            Callable<Void> increment = () -> {
                long before = counter.value; // both read 0
                bothHaveRead.await();         // wait until both have read
                counter.value = before + 1L; // both write 1
                return null;
            };

            Future<Void> a = pool.submit(increment);
            Future<Void> b = pool.submit(increment);
            a.get();
            b.get();
            return counter.value;
        } finally {
            pool.shutdownNow();
        }
    }

    static Map<String, Summary> summarizeLocal(
        List<Payment> chunk
    ) {
        Map<String, Summary> local = new HashMap<>();
        for (Payment payment : chunk) {
            local.merge(
                payment.accountId(),
                Summary.one(payment),
                Summary::combine
            );
        }
        return local;
    }

    // Tasks only mutate local maps; main thread merges after get().
    static Map<String, Summary> withLocalMerge(
        List<Payment> source
    ) throws Exception {
        ExecutorService pool = Executors.newFixedThreadPool(2);
        try {
            List<Future<Map<String, Summary>>> futures =
                new ArrayList<>();

            final int chunkSize = 2;
            for (int from = 0; from < source.size();
                    from += chunkSize) {
                int to = Math.min(from + chunkSize, source.size());
                List<Payment> chunk = source.subList(from, to);

                futures.add(
                    pool.submit(() -> summarizeLocal(chunk))
                );
            }

            Map<String, Summary> merged = new HashMap<>();

            for (Future<Map<String, Summary>> future : futures) {
                // get() waits for the worker to finish.
                for (var entry : future.get().entrySet()) {
                    merged.merge(
                        entry.getKey(),
                        entry.getValue(),
                        Summary::combine
                    );
                }
            }

            return Map.copyOf(merged);
        } finally {
            pool.shutdownNow();
        }
    }

    // Collector builds partial results and combines with valid arithmetic.
    static Map<String, Summary> withParallelCollector(
        List<Payment> source
    ) {
        return source.parallelStream().collect(
            Collectors.toMap(
                Payment::accountId,
                Summary::one,
                Summary::combine
            )
        );
    }

    // Shared map with atomic per-key updates.
    static Map<String, Summary> withConcurrentMerge(
        List<Payment> source
    ) {
        ConcurrentMap<String, Summary> shared =
            new ConcurrentHashMap<>();

        source.parallelStream().forEach(payment ->
            shared.merge(
                payment.accountId(),
                Summary.one(payment),
                Summary::combine
            )
        );

        // Copy after stream finishes and no writers remain.
        return Map.copyOf(shared);
    }

    static void printTotals(Map<String, Summary> results) {
        results.entrySet().stream()
            .sorted(Map.Entry.comparingByKey())
            .forEach(entry -> System.out.printf(
                "%s count=%d totalVnd=%d%n",
                entry.getKey(),
                entry.getValue().count(),
                entry.getValue().totalVnd()
            ));

        Summary grand = results.values().stream().reduce(
            new Summary(0L, 0L),
            Summary::combine
        );
        System.out.printf(
            "count=%d totalVnd=%d%n",
            grand.count(), grand.totalVnd()
        );
    }

    public static void main(String[] args) throws Exception {
        long lost = forcedLostUpdate();
        if (lost != 1L) {
            throw new AssertionError(
                "Lost-update demo changed"
            );
        }
        System.out.println(
            "forcedLostUpdate=" + lost + "; correctCount=2"
        );

        List<Payment> source = List.of(
            new Payment("E01", "A", 100_000L),
            new Payment("E02", "B", 70_000L),
            new Payment("E03", "A", 50_000L),
            new Payment("E04", "B", 40_000L),
            new Payment("E05", "A", 30_000L),
            new Payment("E06", "B", 10_000L),
            new Payment("E07", "A", 20_000L),
            new Payment("E08", "B", 5_000L)
        );

        Map<String, Summary> expected = Map.of(
            "A", new Summary(4L, 200_000L),
            "B", new Summary(4L, 125_000L)
        );

        Map<String, Summary> local =
            withLocalMerge(source);
        Map<String, Summary> collector =
            withParallelCollector(source);
        Map<String, Summary> concurrent =
            withConcurrentMerge(source);

        if (!expected.equals(local)
                || !expected.equals(collector)
                || !expected.equals(concurrent)) {
            throw new AssertionError("Aggregation mismatch");
        }

        printTotals(local);
        System.out.println(
            "localMerge=PASS parallelCollector=PASS"
            + " concurrentMerge=PASS"
        );
        System.out.println("RECONCILIATION=PASS");
    }
}
~~~

Expected output:

~~~text
forcedLostUpdate=1; correctCount=2
A count=4 totalVnd=200000
B count=4 totalVnd=125000
count=8 totalVnd=325000
localMerge=PASS parallelCollector=PASS concurrentMerge=PASS
RECONCILIATION=PASS
~~~

### 7.3. Why does the lost update happen deterministically in the demo?

`CyclicBarrier` serves purely as **experiment orchestration**: both tasks must read `counter.value=0` before proceeding to the assignment. Hence both write `1`. Two tasks complete yet count stays **1**, demonstrating a non-atomic read-modify-write bug.

Changing `counter.value` to `volatile long` while keeping the **read → barrier → write** sequence still loses updates; visibility does not make a multi-step operation atomic.

### 7.4. Why is local merge safe?

- Each task creates its own `HashMap`; no other worker mutates that map.
- `source` is an unmodifiable list, and `Payment` and `Summary` are immutable `record`s.
- `Future.get()` waits for task completion and publishes results to the main thread.
- The main thread is the sole writer to `merged`; plain `HashMap.merge` is valid here.
- `Summary::combine` adds count and sum properly; `Math.addExact` detects overflow.
- `Map.copyOf` runs after merging finishes; it is not a durable checkpoint.

### 7.5. Why does the parallel collector fit?

`Collectors.toMap` takes a value mapper and a **merge function**. When workers or the framework combine partial maps, two summaries for the same key are added field-by-field. With an associative operation, the result does not depend on how chunks were grouped, and no shared mutable accumulator is mutated inside a `forEach` lambda.

**Note:** `parallelStream()` over a tiny set is not necessarily faster than `stream()`; the sample uses it to illustrate semantics. A parallel collector provides neither watermarks, checkpoints, distributed state, nor replay deduplication.

### 7.6. Why is concurrent merge safe?

`ConcurrentHashMap.merge` protects **single-key updates** per its thread-safety contract. Because `Summary` is immutable, no thread mutates fields inside a stored value object.

Remember:

- Per-key atomicity is **not** a cross-key or cross-map transaction.
- The merge function should be **pure, short, and side-effect-free**; avoid HTTP calls or sink writes inside it.
- `Map.copyOf(shared)` is only called **after** the parallel stream's terminal operation completes; iterating while writers are active does not yield a globally consistent snapshot.
- End-to-end exactly-once cannot be inferred from a concurrent container.

## 8. Choosing Synchronization Tools by Scope to Protect

| Mechanism | Suitable when | What it does NOT guarantee by itself |
| --- | --- | --- |
| `synchronized` | One simple critical section sharing one monitor | Not atomic across external services/sinks |
| `ReentrantLock` | Needs try/finally locking, timeouts, or custom fairness | Does not prevent deadlocks when acquiring multiple locks |
| `AtomicLong` | One counter/sum updated atomically | No atomic snapshot across two fields |
| `LongAdder` | High-contention metrics not needing exact point-in-time reads mid-write | `sum()` is not atomic while writers run |
| `ConcurrentHashMap.merge` | Atomic per-key update | Not atomic across multiple keys or dedup+sum |
| `AtomicReference<Summary>` | Atomic CAS on one immutable object | Lambda may retry; does not update sink atomically |
| Local accumulators | Batch with valid combiner, avoiding shared state | Uses local memory and merge step |
| Keyed single-writer state | Streaming operator with per-key owner | Requires checkpoints, rebalances, idempotent outputs |

### 8.1. `synchronized`: protecting count+sum together

~~~java
final class LockedTotals {
    private long count;
    private long totalVnd;

    synchronized void accept(long amountVnd) {
        long newCount = Math.addExact(count, 1L);
        long newTotal = Math.addExact(totalVnd, amountVnd);
        count = newCount;
        totalVnd = newTotal;
    }

    synchronized String snapshot() {
        return "count=" + count + ", totalVnd=" + totalVnd;
    }
}
~~~

`accept` and `snapshot` share **the same monitor**, so a reader never observes the pair halfway between assignments. However, a **global lock** across all accounts can bottleneck as workers scale; consider sharded/keyed locks or local combining when appropriate.

Never hold a lock for long network/database calls unless the spec truly demands it and latency/deadlock risks are accepted.

### 8.2. `AtomicLong` and overflow

~~~java
java.util.concurrent.atomic.AtomicLong total =
    new java.util.concurrent.atomic.AtomicLong();

total.updateAndGet(
    old -> Math.addExact(old, amountVnd)
);
~~~

This snippet assumes `amountVnd` is valid. The lambda in `updateAndGet` can be retried under compare-and-set contention: **never put side effects inside the lambda**. `Math.addExact` catches overflow; `addAndGet` is atomic but wraps silently on arithmetic overflow.

Two separate atomics for count and sum still fail to provide a consistent snapshot of **the pair** while writers are active. Use an immutable `Summary` with an atomic reference or keyed lock when needed.

### 8.3. `LongAdder` is a throughput tool, not a transaction

`LongAdder` excels for high-contention counters. Yet `sum()` called **while threads are updating** is not a strict atomic snapshot; two separate adders certainly do not form a co-versioned `(count,sum)` pair.

Nor does it dedup events or persist across crashes. For auditable monetary KPIs, use it only with well-defined quiescence/snapshot points or proper verification and durable persistence protocols.

### 8.4. `ConcurrentHashMap.compute` and immutable values

~~~java
ConcurrentHashMap<String, Summary> totals =
    new ConcurrentHashMap<>();

totals.compute(payment.accountId(), (key, previous) -> {
    Summary old = previous == null
        ? new Summary(0L, 0L) : previous;

    return new Summary(
        Math.addExact(old.count(), 1L),
        Math.addExact(old.totalVnd(), payment.amountVnd())
    );
});
~~~

This illustrative snippet assumes `Payment` and `Summary` are in scope, and is not a standalone program. `ConcurrentHashMap.compute` guards updates for one key. Keep the mapping function short, never mutate other keys or call external services inside it, and return **an immutable value object** holding count+sum.

If an UPDATE transfers funds from account A to B, two separate `compute` calls **do not** create a two-account atomic transaction.

## 9. Java Stream API: Valid Collectors Beat Side Effects into Shared Maps

### 9.1. `parallelStream` does not make an arbitrary lambda thread-safe

An error-prone pattern:

~~~java
// Counterexample: payments holds validated records.
Map<String, Long> sums = new HashMap<>();

payments.parallelStream().forEach(payment -> {
    long before = sums.getOrDefault(
        payment.accountId(), 0L
    );
    sums.put(
        payment.accountId(),
        Math.addExact(before, payment.amountVnd())
    );
});
~~~

`getOrDefault` and `put` calls can interleave, and `HashMap` is not thread-safe for concurrent writes. Swapping to `ConcurrentHashMap` while keeping **separate `get` then `put`** still leaves lost updates. Use **atomic per-key `merge/compute`** or eliminate the shared map via collectors/local state.

### 9.2. Limitations of `Collections.synchronizedMap`

A synchronized wrapper synchronizes **each individual method**, yet a sequence of **multiple calls** can still interleave:

~~~java
Map<String, Long> sums =
    java.util.Collections.synchronizedMap(
        new HashMap<>()
    );

// STILL INSUFFICIENT when multiple threads share sums:
long old = sums.getOrDefault(account, 0L);
sums.put(account, old + amount);
~~~

If using a synchronized wrapper, synchronize the entire critical section on **the wrapper's own monitor**:

~~~java
synchronized (sums) {
    long old = sums.getOrDefault(account, 0L);
    sums.put(account, Math.addExact(old, amount));
}
~~~

This snippet assumes valid `account` and `amount`. Whole-map locking serializes all keys, even independent A and B. For higher throughput, consider `ConcurrentHashMap.merge` or worker-local maps.

### 9.3. Combiners, identity, and associativity

During parallel reduce/collect, partial merge order can differ from sequential order. For integer `(count,sum)`:

\[
(0,0)\oplus x=x,\quad
(x\oplus y)\oplus z=x\oplus(y\oplus z),
\]

within non-overflow bounds. Thus `Summary::combine` works cleanly.

Operations that **must NOT be merged in arbitrary order**:

| Operation | Pitfall | Design fix |
| --- | --- | --- |
| Average | Unweighted average of averages | Merge `sum,count` then divide |
| Subtraction | `(a-b)-c` differs from `a-(b-c)` | Never use subtraction as an associative combiner |
| "Last event" | Depends on scheduler/encounter order | Max by event time + tie-breaker/version |
| Money with `double` | Different addition order changes rounding error | Integer units/`BigDecimal` and rounding policy |
| Side-effecting concatenation | Workers write out of order | Aggregate purely then sort/publish |
| Top-K with DELETEs | Keeping K candidates is insufficient to replace a deleted item | Index/changelog or recompute |
| Exact distinct | Requires per-ID state | Use sets/sorts/partitioning/contracted dedup store |
| Min/max with corrections | Removing extremum cannot reveal next extremum | Keep multiset/index or recompute |

On `long` integers, `Math.addExact` catches overflow instead of silently wrapping. In distributed runs, if an intermediate partial sum could overflow even though negative offsets keep the final math total in range, pick a numeric range/type safe **for all partial aggregations**, not just the final total.

### 9.4. `groupingByConcurrent` does not protect everything inside

`Collectors.groupingByConcurrent` creates a concurrent map and supports concurrent accumulation per collector characteristics. Still:

- `CONCURRENT` and `UNORDERED` have specific semantics; never assume sequential list output ordering.
- Never grab `List`/value containers being accumulated by the collector and mutate them from other threads.
- Classifier/merge functions must avoid shared mutable side effects.
- Traverse/publish results only after collection completes or under contract synchronization.
- If reports require deterministic ordering, **sort results after aggregation** instead of relying on concurrent map iteration.

`parallelStream()` also provides no checkpoints, watermarks, keyed state backend, or transactional sink. It is a Java data-stream API, not a full streaming engine.

### 9.5. `forEachOrdered` is not an architecture fix

`forEachOrdered` preserves encounter order on **ordered streams**, yet mutating shared external state as a side effect remains hard to test, hurts parallelism, and breaks on unordered sources. Prefer pure collectors/reductions or stateful stages with explicit owners and commit boundaries.

## 10. Dedup and Accumulator: Two Separately Correct Steps May Fail Together

### 10.1. Check-then-act race on event ID

An at-least-once consumer can deliver E02 to two workers. Broken pseudocode:

~~~text
if eventId not in seen:
    add eventId to seen
    add amount to summary
~~~

If both workers check before either adds the ID, both can **add the money**.

Using a concurrent set's atomic `add` prevents two threads from entering the branch in **one running process**:

~~~java
if (seenEventIds.add(payment.eventId())) {
    totals.merge(
        payment.accountId(),
        payment.amountVnd(),
        Math::addExact
    );
}
~~~

Yet **this is still not a transaction**. If `seenEventIds.add` succeeds and the process crashes or errors before updating `totals`, the event is marked "processed" while its money was never added. On replay, the consumer sees the ID already exists and **drops the contribution**.

Conversely, adding first and crashing before marking the ID causes replay to **add twice**. End-to-end correctness requires coordinating **dedup state, summary state, source progress, and sink commit**.

### 10.2. Ways to protect business boundaries

Depending on the system, choose:

1. **Keyed single-owner state:** same business key routes to one owner, handling ID checks and accumulator updates sequentially; checkpoints stay aligned with source progress.
2. **State-store/database transaction:** persist dedup marker and aggregate state in one transaction with suitable isolation and retries.
3. **Event sourcing + replay:** persist an immutable event log with IDs/versions and rebuild from snapshots/changelogs; use output versions to prevent duplicate writes on rerun.
4. **Chunk-local dedup + proven merge:** only if you guarantee one event cannot hit two partitions as **two independent events**, or perform a global dedup step before merging.
5. **Idempotent sink/changelog:** use stable keys to write new versioned totals or deltas carrying unique change IDs.

A `synchronized` block in one JVM does not protect **two independent JVMs** writing to a database. Distributed setups need owner fencing, database transactions, version preconditions, or explicit commit protocols.

### 10.3. Revisions are not duplicates

A payment `paymentId=P1` can have:

~~~text
eventId=E1 paymentId=P1 revision=1 amount=100000
eventId=E2 paymentId=P1 revision=2 amount=80000
~~~

If revision 2 is a **replacement state**, accurate aggregation must retract **100000** and add **80000**—a net impact of **−20000**, not adding 80000.

Deduplicating by `eventId` only tells you **E1 and E2 are distinct events**, not whether they are **two independent payments**. You need contracts for snapshot replacement, deltas/corrections, version ordering, and before images.

If a correction also changes account or event-time window, you may need to retract from **the old key** and add to **the new key**. Two separate `ConcurrentHashMap.merge` calls **do not make that cross-key move atomic**.

### 10.4. Avoiding half-updated snapshots

Consider an UPDATE moving `P1` from A/10:00 50000 VND to B/10:01 80000 VND:

~~~text
Initial state:
    A/10:00 += 50000
    B/10:01 += 0

Required move:
    A/10:00 -= 50000, count -= 1
    B/10:01 += 80000, count += 1
~~~

A reader observing between those two statements sees global total drop by 50000 or miss the 80000 increase. If a worker dies mid-way, a broken state persists.

Strategies include multi-key transactions where supported; emitting idempotent correction changelogs for consumers to materialize; or building **output revisions** published only after all groups in that revision are computed and reconciled. Ensure consumers **never** read interim states as complete snapshots.

## 11. Parallelism in Batch, Micro-Batch, and Distributed Processing

### 11.1. Splitting input chunks is not key partitioning

Two strategies:

- **Partition by file/chunk/source offset:** each worker handles a slice of records. The same account can span multiple chunks; at the end, **merge partial summaries**.
- **Partition by `GroupKey`:** every record with the same key routes to that key's owner. The owning worker updates state deterministically without two heap writers racing on one key.

In batch, local maps plus merge are straightforward. In streaming, keyed state persists **across micro-batches**; if each micro-batch starts from an empty map and publishes it as a final total, the same account splits into multiple wrong results.

### 11.2. Local aggregation then shuffle

~~~mermaid
flowchart LR
    S["Validated input"] --> P["Split source partitions"]
    P --> A["Worker 1 local count/sum"]
    P --> B["Worker 2 local count/sum"]
    A --> X["Shuffle by GroupKey"]
    B --> X
    X --> M["Merge partial summaries"]
    M --> Q["Reconcile count/sum"]
    Q --> O["Versioned output sink"]
~~~

If the same event ID sits in two partitions, **local combining does not globally deduplicate**. You need properly scoped dedup/idempotency before or alongside merging.

### 11.3. Keyed ownership and rescaling

When scaling workers from 2 to 8, an account can switch owners. If the new worker starts updating fresh empty state while the old worker still holds prior totals, the system can emit **two independent totals** for the same key.

A proper procedure must:

1. Lock in a valid source/state boundary.
2. Checkpoint and migrate/restore keyed state accurately.
3. Update partition ownership and timers.
4. Block old writers with **epochs/fencing/versions** once ownership is revoked.
5. Resume from consistent source progress; reconcile outputs by key and epoch.

You cannot substitute `synchronized` for cross-JVM fencing because monitors only operate **within a single JVM**.

### 11.4. Hot keys and lock contention

If account A generates 80% of events, `ConcurrentHashMap.merge("A",...)` still suffers heavy contention. Adding threads may only increase wait time without raising throughput.

Options:

- **Local combine** multiple contributions for A within a chunk before merging once.
- **Temporary sharding/salting:** split partial sums across subkeys, merging back into A at the final layer.
- **Keyed single-owner actor:** avoid multi-thread contention on state, while measuring the owner's throughput ceiling.
- **Batched I/O:** never write to the sink per individual event.
- **State backend/spill:** handle key counts exceeding heap.

Only shard by subkey when the operation **merges accurately**. Dedup, min/max with DELETEs, updating Top-K, or temporal joins carry stricter state and contract rules than count/sum.

## 12. Time Windows and Races with Timers

### 12.1. Same key, same window, two workers

An aggregation keyed by `(accountId, minuteStartUtc)` might receive:

~~~text
Worker 1: A/10:00 +100000
Worker 2: A/10:00  +50000
~~~

If both directly mutate a shared `MutableWindowAggregate` via `count++` and `sum += amount`, money can be lost. If they emit **partial states** that merge properly, the total must be **150000**.

Even when thread-safe, `GroupKey` must still match the grain: `(tenantId, accountId, windowStartUtc)` may be required so two accounts sharing an ID across different tenants never mix. **Thread safety does not guarantee correct grain.**

### 12.2. Eviction is a competing operation

A timer attempts to finalize/evict window A/10:00 right as a worker receives a valid late event:

~~~text
Timer:  close and delete window A/10:00
Worker: add an amount to window A/10:00
~~~

If state updates and timers are uncoordinated, the event can be lost or recreate an empty window emitting a bogus total. You must:

- Use normalized **event time** with explicit watermark/allowed-lateness policies.
- Serialize or atomically coordinate state updates and timers on the same keyed state.
- Specify when **early, on-time, and late correction** outputs emit.
- Once state is evicted, route to **backfill/quarantine/adjustment** per business rules.
- Keep the dedup horizon aligned with the replay horizon.
- Restore timers alongside state during checkpoints/rebalances.

**Watermarks are not mutexes** and do not strictly guarantee older events will stop arriving. They track event-time progress for policy-driven triggers and retention.

### 12.3. Session merges touch multiple state entries

In session windows, a late event can **bridge two sessions**. Beyond summing count/sum, you must:

- Merge the `[start,end)` intervals and their states.
- Update session identities/versions if needed.
- Retract or supersede previously published old session outputs.
- Upsert the merged session at the right revision.
- Checkpoint/commit these changes replayably.

A per-key atomic map merge **does not handle multi-session-ID and multi-sink-row transactions**.

## 13. Memory, Backpressure, and the Cost of Increasing Parallelism

### 13.1. Simple memory model

Let \(P\) be worker count, \(C\) records/chunk, \(K_p\) accumulators in worker \(p\), \(Q\) queued records, and \(B\) other buffers/state.

\[
M_{\text{working}}\approx M_{\text{runtime}}
+\sum_{p=1}^{P}\left(M_{\text{chunk},p}+M_{\text{state},p}\right)
+M_{\text{queue}}(Q)+B.
\]

This is a conceptual model, not an exact JVM byte formula. `HashMap` buckets, object headers, GC, off-heap memory, codecs, checkpoints, and serialization all require live measurement.

Raising P from 2 to 16 holds **many local maps simultaneously**, potentially inflating heap/RSS even when each chunk stays at 1,000 rows.

### 13.2. Performance trade-offs across approaches

| Option | Strength | Main risk |
| --- | --- | --- |
| Single global `synchronized` accumulator | Easy to prove in-JVM atomicity | Hot lock, low throughput |
| `ConcurrentHashMap.merge` | Parallel updates across distinct keys | Contention on hot keys |
| Worker-local accumulators | Zero shared-state mutation across workers | Local memory usage, merge overhead |
| Parallel collector | Concise, valid combiner | Scheduling/merge overhead, peak memory |
| Keyed state backend | Durable state for streaming | Shuffle, serialization, checkpoints |
| Database transactions | Business guarantees per DB isolation | Lock contention, random I/O, QPS limits |

A benchmark measuring only **events/s** does not prove the report is right. Measure count/sum reconciliation, lock wait, p95/p99 latency, heap/RSS, GC, queue depth, and replay performance together.

### 13.3. False sharing and contention

**False sharing** happens when threads update independent counters residing on the same CPU cache line, generating cache-coherence traffic. This is primarily a **performance** issue, never an excuse to remove locks or atomics required for correctness.

Tune padding, striping, `LongAdder`, or thread counts only after profiling confirms the bottleneck. Never switch to unsynchronized updates for faster benchmarks at the expense of correctness.

### 13.4. Backpressure when the source outpaces the sink

If the source generates 12,000 events/s while downstream/sink processes 9,000 events/s, backlog grows by roughly **3,000 events/s**. After 60 seconds, **180,000 events are waiting** without throttling.

Adding workers only helps if the bottleneck **is parallelizable**. If the sink is QPS-capped or one hot account must run serially, more threads only add queue/lock contention.

Solutions:

- Bounded queues, limits on **in-flight tasks/chunks**, and record size caps.
- Pause/pull from brokers or durable spooling when sources cannot slow down.
- Retries with backoff, managed connection pools, and I/O batch quotas.
- Monitor source lag, queue depth, throughput, state size, and checkpoint duration.
- Never silently drop **valid CAPTURED events** just to avoid OOM.

Bounding element counts in a queue does not bound bytes if individual records can be huge; enforce explicit data-size contracts.

## 14. Checkpoints, Replays, and End-to-End Exactly-Once

### 14.1. Two different sources of error

**Heap race**: two workers update a total concurrently, losing one contribution even though the source sent no duplicates.

**Replay**: the same event is redelivered due to network errors/restarts and counted twice even though state updates are fully atomic.

**Both** can strike the same pipeline. Fixing races with `ConcurrentHashMap` does not fix replays; fixing replays with dedup does not fix races when multiple keys/states update inconsistently.

### 14.2. State scope to recover

~~~text
Source progress:
    topic / partition / offset or source snapshot / position

Processing state:
    dedup marker / business revision
    keyed count+sum / windows / timers
    rule version / reference snapshot version

Output:
    output key / revision
    transaction or commit marker
~~~

Example:

~~~text
1. Read E01
2. Add to account A total: +100000
3. Write result to sink
4. Crash before offset checkpoint
5. Broker redelivers E01
~~~

If the sink only accepts "add 100000" without idempotency, E01 can be added **twice**. If the ID is marked in a separate store before adding and a crash hits between them, **the contribution can be lost**.

Keep checkpoints/source progress consistent with state, while sinks enforce transactions, upserts, idempotency keys, or committed output changelogs accordingly.

### 14.3. Exactly-once does not come free from locks or atomics

- `synchronized` guards a critical section in one JVM.
- `ConcurrentHashMap.merge` guards per-key updates in one map.
- Streaming engine checkpoints can protect engine-managed state and source progress.
- External databases/object stores/APIs each have **their own commit protocols**.

**End-to-end exactly-once** can only be claimed when the entire chain—source, state, output visibility, and replay—is designed and verified together. Never infer it from a single component.

### 14.4. Is output a delta or a replacement total?

A sink may receive:

~~~text
Delta:
    key=A@10:00, changeId=C101, +50000

Replacement total upsert:
    key=A@10:00, revision=3, totalVnd=150000
~~~

With **deltas**, consumers need idempotency by `changeId` so retries never add twice.

With **replacement totals**, consumers must keep the latest valid revision; **never sum old and new revisions** as separate revenues. With UPDATE/DELETE or session merges, also emit retractions/tombstones for superseded output keys.

## 15. Solution Selection Matrix

| Problem | Solution direction | What to verify |
| --- | --- | --- |
| Small batch, single sum | Sequential loop/`stream().reduce` | Count/sum, overflow |
| Large batch, multiple CPUs | Local maps + valid combiner/merge | Peak memory, associativity |
| Parallel Stream by account | `Collectors.toMap` with pure merge function | No side effects, per-key output |
| Threads updating the same map | `ConcurrentHashMap.merge/compute` + immutable values | Per-key atomicity, hot keys |
| Single scalar counter | `AtomicLong` or `LongAdder` per requirement | Exact snapshot vs. approximate metric |
| `(count,sum)` pair | Immutable `Summary` under lock/atomic per-key update | Readers see same-revision pair |
| Dedup and totals committed together | Transactions or keyed owner/checkpoints | No loss or duplication on crash |
| UPDATE changing account/window | Versioned transaction/correction changelog | Retract old, add new, consistent output |
| Streaming windows/sessions | Keyed state + timers, watermarks, checkpoints | Late-event/eviction races |
| Distributed group-by | Local combine + shuffle by `GroupKey` | Exactly one final output per key |
| Hot key at 80% load | Pre-aggregation / two-stage merge | Throughput and correctness |
| Low-QPS sink | Batched I/O and bounded queues | Replay/idempotency and latency |

**Practical priority:** design ownership and minimize shared mutable state first; pick atomic primitives matching the exact scope; then reconcile and benchmark. Badly parallelizing an accumulator can make KPIs "faster" by **dropping contributions**, not improving performance.

## 16. Testing, Reconciliation, and Detecting Races

### 16.1. Lesson invariants

**Invariant 1 — Count:** with eight distinct `CAPTURED` `eventId`s, total count must equal **8**.

**Invariant 2 — Total amount:**

\[
\sum_{\text{input}}amountVnd
=\sum_{\text{groups}}totalVnd
=325000\ \mathrm{VND}.
\]

**Invariant 3 — Exact per key:** A=(4,200000), B=(4,125000); checking only the grand total misses errors that shift money between groups.

**Invariant 4 — Worker/chunk independence:** identical input and rules must produce the same map across 1, 2, 4, 8 workers or chunk splits `[2,2,2,2]`, `[3,3,2]`, `[5,3]`.

**Invariant 5 — No unsynchronized shared mutable state mutations:** use worker-local state, per-key atomic operations, or properly scoped locks/transactions.

**Invariant 6 — Consistent `(count,sum)` pair at publication:** publish only after workers finish or at valid commit/snapshot boundaries, never mid-update.

**Invariant 7 — No silent overflow:** `Math.addExact` or big-number types raise errors instead of wrapping money.

**Invariant 8 — Idempotent replay:** identical events/changelogs contribute once within contract scope, even after post-sink crashes.

**Invariant 9 — Consistent versions/clocks:** outputs of a run share the same rule/timezone/reference versions; windows and late-event policies do not depend on arbitrary scheduling.

**Invariant 10 — Valid key ownership on rebalance:** never let old and new workers emit two final totals for one logical key.

### 16.2. Test matrix

| Scenario | Expectation | Bug to catch |
| --- | --- | --- |
| Two workers read `count=0` then write `old+1` | Simulation yields 1 instead of 2 | Lost update |
| `volatile long count` with `count++` | Never treated as atomic | Confusing visibility with atomicity |
| `HashMap` written inside `parallelStream.forEach` | Rejected in design | Shared-state race |
| Worker-local maps then merge | A=200000, B=125000 | Dropped partial result |
| Parallel collector with `Summary.combine` | Matches sequential oracle | Broken combiner |
| Concurrent `ConcurrentHashMap.merge` on same key | Exact single effect per distinct input | Get-put race |
| Synchronized wrapper with `get-put` outside lock | Insufficient | Check-then-act |
| Two separate `AtomicLong`s for count/sum | Not an atomic pair | Reading half-updated snapshot |
| `LongAdder.sum()` while writers run | Observed estimate, not committed snapshot | Misusing throughput counter |
| `parallelStream` with varied chunk sizes | Same logical result | Order-dependent reduce |
| Average of partial averages | Must detect error | Missing counts in combiner |
| Same `eventId` hits two workers | Only one contribution | Dedup race |
| Crash after dedup before aggregation | No lost event | Divergent marker and sum |
| Crash after sink before checkpoint | No double-add | Non-idempotent replay |
| UPDATE moving A to B | Both groups match revision | Half-applied transaction |
| Timer eviction as late event arrives | Policy applied, no valid event lost | Window state race |
| Rebalance while key holds state | Single valid owner or fencing | Two final results |
| Hot key taking 80% load | Contention/backpressure plan exists | Adding threads stalls system |
| Sum exceeds `Long.MAX_VALUE` | Signals overflow | Silent money wraparound |
| Producer faster than sink | Bounded queue, lag monitored | Unbounded RAM growth |

### 16.3. Actively forcing interleavings instead of hoping luck reveals races

Race conditions can **never appear** in dev yet erupt under production JIT, GC, CPU scheduling, or high throughput.

Effective verification steps:

1. Use `CountDownLatch`/`CyclicBarrier` to **force two workers to read the same stale value**, reproducing lost updates deterministically.
2. Replace with local merge or atomic per-key updates and compare against a **sequential oracle**.
3. Vary worker counts and chunk sizes; compare **entire `(count,sum)` maps**, not just one grand total.
4. Test multiple events on one account, many independent accounts, and **hot keys**.
5. Inject duplicates, `eventId` conflicts, and out-of-order business revisions.
6. Inject crashes between dedup, aggregation, checkpoints, and sink commits.
7. Test key/window-changing UPDATEs and session merges with output retractions.
8. Measure lock contention, queue depth, heap/RSS, GC, and p95/p99 latencies under representative load.

**Stress tests help, yet never mathematically prove zero races.** Sound design rests on provable ownership, atomicity, and explicit contracts.

### 16.4. Operational metrics

| Metric/metadata | Role |
| --- | --- |
| `recordsIn/accepted/filtered` | Processed data scope |
| `duplicateEventIds`, `conflicts` | Dedup/replay health |
| `countByKey`, `sumByKey`, `grandTotal` | Reconciliation |
| `workerCount`, `partitionCount`, `inFlightChunks` | Parallelism level |
| `lockWait`, `mergeDuration`, `contentionRate` | Synchronization bottlenecks |
| `hotKeyRate`, `skewRatio` | Key distribution |
| `heapPeak`, `RSS`, `GCpause` | Memory/GC |
| `queueDepth`, `sourceLag`, `sinkLatency` | Backpressure |
| `checkpointDuration`, `restoreCount` | Recovery |
| `sinkRetries`, `outputRevision` | Publication/idempotency |
| `schema/rule/referenceVersion` | Semantic reproducibility |
| `reconciliationMismatch` | Alert on numeric discrepancy |

Never log sensitive financial payloads just to hunt for races; record protected identifiers, error codes, keys/partitions/offsets, and versions under access policies.

## 17. Pre-Parallelism Checklist

For each `groupBy/reduce/join/window` stage, answer:

1. **What is the grain?** Event, payment, business revision, or result row; is dedup run before aggregation?
2. **Which shared mutable states exist?** `Map`, `Set`, mutable values, caches, timers, output buffers?
3. **What is the required atomic boundary?** One field, one key, `(count,sum)` pair, two keys, or dedup+aggregate+sink?
4. **Can local state be split and merged?** Does the combiner have associativity, identity, clear currency types, and overflow checks?
5. **If sharing is required, which tool fits?** Locks, atomics, `ConcurrentHashMap.merge`, keyed owners, or DB transactions?
6. **Can readers observe state mid-write?** If yes, what snapshot/commit point guarantees consistency?
7. **Does state span micro-batches and workers?** Are rebalances and checkpoints handled cleanly?
8. **Are there UPDATE/DELETE/late events?** How are old contributions retracted, timers/evictions coordinated, and corrections/output revisions handled?
9. **What if the broker redelivers after a crash?** Are dedup markers, state, source offsets, and sinks aligned at one boundary?
10. **How are resources bounded?** P workers, C records/chunk, K keys, queues, hot keys, heap/RSS, and sink QPS?
11. **Is there a golden baseline for reconciliation?** Use a sequential/immutable-snapshot oracle and compare per key.
12. **On failure, can bogus data publish?** Define fail/quarantine, rollback, retries, backfills, and manifests explicitly.

A sufficiently clear design statement:

> "Validated/deduplicated VND CAPTURED payments are partitioned across batch workers; each worker mutates only a local `Map<GroupKey,Summary>`. Partial summaries merge with exact `(count,sum)` arithmetic, overflow detection, and per-key reconciliation before publication. In streaming, keyed state has one authoritative owner per key, with checkpoints aligned to dedup, source progress, and sink revisions. UPDATE/DELETE uses before/after images rather than blindly adding after images. Hot keys, contention, queue lag, and reconciliation checks are continuously monitored."

## 18. Practice Exercises

**Exercise 1 — Lost update.** Initial total is 100000 VND. Worker A adds 50000 and worker B adds 30000, both having read 100000 before writing. Which wrong values can end up stored?

**Answer:** **130000** or **150000**, depending on who writes last; the true total must be **180000 VND**.

**Exercise 2 — `volatile`.** Is changing `long count` to `volatile long count` while keeping `count++` across threads enough?

**Answer:** No. Visibility does not turn read-modify-write into an atomic operation; use atomic increments, locks, or local reductions.

**Exercise 3 — Shared HashMap.** Only swapping `HashMap` to `ConcurrentHashMap` while keeping separate `get` then `put`—has the lost update been fixed?

**Answer:** Not yet. You must use `merge/compute` with atomic per-key semantics or worker-local state.

**Exercise 4 — Worker-local.** Two workers produce partials A=(2,150000) and A=(2,50000). What is the proper merge?

**Answer:** A=(4,200000); never emit two partials as two separate final totals.

**Exercise 5 — Two atomics.** One `AtomicLong` for count, one for sum. If a reader reads while workers update, is the pair guaranteed consistent?

**Answer:** No. Use a snapshot/lock or store an immutable `Summary` updated atomically per key.

**Exercise 6 — Dedup.** Two workers both check `!seen.contains(E01)` and then both add the money. What bug is this?

**Answer:** Check-then-act race; the same E01 can contribute twice. Use atomic decisions committed consistently with the aggregate.

**Exercise 7 — Crash.** E01 is added to the dedup store, then the process crashes before adding to the total. On replay, E01 is treated as already seen. What went wrong?

**Answer:** **Lost contribution.** Keep dedup and totals inside the same transaction/checkpoint boundary.

**Exercise 8 — Average.** Worker 1 has sum=300, count=2; worker 2 has sum=100, count=1. What is the overall average?

**Answer:** \((300+100)/(2+1)=400/3\approx133.33\), not the simple average of the two averages.

**Exercise 9 — Hot key.** Account A makes up 80% of traffic. Will scaling workers from 4 to 32 definitely run faster?

**Answer:** No. Key A can suffer heavy lock contention; benchmark and consider local combining/two-level aggregation or a keyed owner.

**Exercise 10 — Group move.** P10 moves from A/10:00 50000 to B/10:01 80000. Do two separate `ConcurrentHashMap.merge` calls ensure a consistent snapshot?

**Answer:** Not yet. Retract from the old group and add to the new group via an appropriate transaction/changelog/revision without exposing half-updated state.

**Exercise 11 — Parallelism and overflow.** Every update is properly locked, yet the `long` sum exceeds range. Will the result remain right automatically?

**Answer:** No. Synchronization only prevents races; overflow still needs `Math.addExact` or an exact big-number type.

**Exercise 12 — Late event.** A timer is about to delete window A/10:00 just as a worker receives a valid late event for that same window. What must be protected?

**Answer:** Coordinate updates and timers on keyed state, apply watermark/allowed-lateness policies, and checkpoint/correct properly; never let eviction and updates race freely.

**Exercise 13 — Output.** A sink receives total A revision 2 = 150000 and revision 3 = 180000. May both be summed to 330000?

**Answer:** No, if they are **replacement totals**. Select the latest valid revision or use contracted changelogs/retractions.

**Exercise 14 — Oracle.** With the eight sample payments, what must A, B, and overall totals equal?

**Answer:** A=(4,200000 VND), B=(4,125000 VND); grand total **8 entries, 325000 VND**. Reconcile every key, not just the grand total.

---

**Takeaway:** A shared accumulator can lose updates because **read–compute–write is not atomic**, even if written in one line of Java or executing without exceptions. In DATA_PROCESSING, prefer **worker-local state + valid combiners** or **atomic per-key updates with explicit owners/locks**. When coordinating multiple states, dedup, group-changing UPDATEs, checkpoints, and sinks, extend the design to **transactions/replay/idempotent outputs**. Thread safety inside one JVM is necessary within its scope, yet **never guarantees business correctness or end-to-end exactly-once on its own**.
