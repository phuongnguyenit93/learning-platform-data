# Verifying Correctness Before Increasing Parallelism

> **Chapter:** Concurrency and Parallelism  
> **Module:** DATA_PROCESSING  
> **Focus:** Establish correctness criteria and reference results before scaling threads or workers; prove that transformations, accumulators, state, and output side effects suffer no data loss, double counting, reordering bugs, or race conditions.

## Learning Objectives

After this lesson, you can:

1. Distinguish **concurrency** from **parallelism**, **business correctness** from **thread safety**, and **result reproducibility** from **deterministic execution schedules**.
2. Establish **data contracts, invariants, sequential oracles, and reconciliation checks** for pipelines performing normalize → filter → transform → group → aggregate.
3. Determine which operations may **partition and merge partials** versus which require **per-key ordering**, transactions, or other synchronization.
4. Detect **lost updates, data races, visibility bugs, unsafe publication, non-atomic compound actions, shared mutable collectors, and post-retry double counting**.
5. Write **Java 17** code reconciling a sequential processor against multi-worker processors using `ExecutorService`, `Future`, Collections, and the Stream API.
6. Build **differential, property-based, metamorphic, randomized interleaving, and stress/fault-injection** tests; distinguish bug-finding power from mathematical proofs of correctness.
7. Design staged parallelism increases across **batch, streaming, and distributed processing**, covering keyed state, windows, backpressure, checkpoints, sinks, and final reconciliation.

## 1. Start from Correctness, Not from Thread Count

A pipeline processing 10,000 records/second accurately is far more valuable than one hitting 100,000 records/second while dropping 1% of transactions or double-adding after worker restarts.

When migrating:

~~~text
read → normalize → validate → dedup → filter → aggregate → sink
~~~

from single-threaded to multi-threaded execution, ask:

- Is every input record classified into **exactly one branch**?
- Within **what scope** are `eventId` or versions guaranteed unique?
- Are computations **order-dependent**?
- Do tasks concurrently read/write a shared `Map`, `List`, accumulator, or sink?
- Are partial merges **associative/commutative** or backed by a valid combiner?
- Under timeouts, retries, replays, and failovers, can a business contribution be counted twice?
- Can published results be observed **partially updated** while threads are writing?
- With windows/event time, do all workers use identical period definitions, watermarks, and lateness rules?

**Never conclude a parallel algorithm is correct simply because it runs faster, throws zero exceptions, and matched a total once.**

### 1.1. Why does this matter in DATA_PROCESSING?

The DATA_PROCESSING module designs pipelines using Java Collections and the Stream API while understanding batch, streaming, and distributed processing. The same concurrency flaw manifests differently across contexts:

| Context | Typical mistake | Consequence |
| --- | --- | --- |
| Single-JVM batch | Multiple threads mutating shared `HashMap` | Lost updates, corrupted state, unstable sums |
| Parallel Stream | `forEach` adding into shared `ArrayList` | Dropped elements, thread-safety violations |
| Keyed streaming | `UPDATE v3` commits before `UPDATE v2` | Wrong materialized state |
| Window aggregation | Worker emits two snapshots and downstream **sums** both | Window revenue doubled |
| Distributed fan-in | Two task attempts of one partition both mark success | Partials merged twice |
| Source + sink | Sink commits before offset commits; restart replays | Effects written twice |

Parallelization must therefore be treated as an **implementation refactoring**: observable behavior for users and downstream systems must strictly preserve the locked contract.

## 2. Concurrency, Parallelism, and Distinct Engineering Goals

| Concept | Meaning | Example |
| --- | --- | --- |
| **Concurrency** | Multiple activities with overlapping lifecycles; need not execute simultaneously on CPU | One worker interleaving multiple requests |
| **Parallelism** | Multiple computations truly running simultaneously on separate execution units | Three cores processing three partitions |
| **Thread safety** | Concurrent access preserves the data structure's designed safety invariants | Thread-safe container used per its API contract |
| **Determinism** | Observable output is determined by inputs/contracts rather than schedule within permitted bounds | Same input and rule version yield identical reports |
| **Idempotency** | Repeating an action creates no extra unwanted business effect | Upserting same `(key,version)` keeps one result |
| **Atomicity** | Group of changes applies all-or-nothing as a single observable unit | Committing state + output in one transaction |
| **Ordering** | Preserving required sequence of operations | `SET` before `ADD` for the same account |

**A thread-safe API does not mean business logic is right.** `ConcurrentHashMap` protects documented API calls, yet splitting `get → compute → put` into three separate steps does not make the overall sequence atomic.

### 2.1. Parallelism is not always beneficial

When each item only performs a tiny addition, task splitting, buffering, synchronization, merging, and scheduling overhead can outweigh the computation itself:

~~~text
T_parallel ≈ T_work/P + T_partition + T_schedule
             + T_coordination + T_merge + T_contention
~~~

This formula is a **mental model**, not an exact JVM runtime predictor. With I/O, network, skew, GC, and memory bandwidth, real latency varies widely. Benchmark parallelism only after proving correctness.

## 3. Write the Processing Contract Before Writing `parallelStream()`

Suppose a source emits commands keyed by `accountId`:

~~~text
Event = (deliveryId, accountId, sequence, operation, argument)
operation ∈ {SET, ADD}
~~~

Contract:

1. `accountId` belongs to the supported key set and normalizes deterministically.
2. For **each key**, `sequence` starts at 1 and increments **contiguously by 1**; this is an **example-specific assumption**, not a general property of broker offsets or CDC log positions.
3. Version 1 must be `SET` with a non-negative value.
4. `SET(x)` replaces the current value with `x`; `ADD(x)` adds `x` with overflow checks; state after every step must stay non-negative.
5. Same `(accountId,sequence)` with same `(operation,argument)` is a replay; **do not re-apply**.
6. Same `(accountId,sequence)` with a differing payload is a **CONFLICT**; block publication instead of picking whichever arrived last.
7. Missing intermediate versions trigger **INCOMPLETE/VERSION_GAP**; never skip ahead.
8. Independent keys can run concurrently, yet events for **each key** must fold strictly in `sequence` order.
9. Upon completion, results must match the **sequential oracle** both per key and in grand total.

### 3.1. Why not define correctness solely as one grand total?

If A should be 90 and B should be 75, checking:

~~~text
A + B = 165
~~~

**is insufficient**: `A=100,B=65` also sums to 165. Reconcile:

- Values **per key**.
- `lastAppliedSequence` per key.
- Counts of applied, duplicate, invalid, conflict, and gap events.
- Sink outputs matching versions/snapshots.

A correct grand total can mask two offsetting errors.

### 3.2. Separate safety from liveness

**Safety:** never apply a version twice, never invert `SET/ADD` order, never allow negative state, never publish partials as final.

**Liveness:** given sufficient valid inputs and worker resources, the system progresses toward completion or reports controlled failures rather than hanging forever.

For instance, holding every record in `PENDING` forever "so nothing is ever applied wrong" might preserve partial safety while failing liveness and memory bounds.

## 4. Using a Sequential Oracle as the Verification Standard

An **oracle** is a reference computation with explicit inputs and rules used to verify optimized implementations.

Sound workflow:

~~~mermaid
flowchart TD
    A["Same input snapshot + rulesVersion"] --> B["Sequential path - oracle"]
    A --> C["Parallel path - candidate"]
    B --> D["Per-key state, counts, output"]
    C --> E["Per-key state, counts, output"]
    D --> F{"Compare invariants and results"}
    E --> F
    F -->|Match| G["Eligible to proceed to benchmarking"]
    F -->|Mismatch| H["BLOCK: investigate before scaling parallelism"]
~~~

For a trustworthy oracle:

1. Inputs are **frozen** at the exact same snapshot/range/offset and schema.
2. Normalization, validation, dedup, and business filtering obey the exact same contract.
3. Order-sensitive state transitions are explicitly defined.
4. Reference outputs retain enough granularity to catch per-key and classification errors.
5. Oracle code stays reasonably independent of parallel code so identical bugs aren't blindly copied into both.
6. Checked against small hand-calculated test cases.

**An oracle matching the contract does not prove the pipeline read the full source.** Two implementations missing the exact same partition still match each other. Add manifest/range/offset/snapshot coverage checks to prove completeness.

### 4.1. Oracles do not have to be prohibitively slow

A simple sequential `for` loop, keyed `TreeMap`, and sort by sequence build a solid reference on small/medium datasets; you don't need the oracle to match production scale on every run.

At large scale:

- Run property/differential tests across many randomized small inputs.
- Reconcile reproducible per-key/per-partition samples.
- Use control totals and independent point-in-time snapshots.
- On discrepancy, replay only the failing slice through the sequential path.

Never treat an arbitrary checksum alone as absolute proof; hashes can collide and say nothing about whether business rules are right.

## 5. When Can Work Be Split and Partials Merged?

Parallelization commonly decomposes:

\[
Input=P_0\cup P_1\cup\dots\cup P_{n-1}
\]

computes partial results \(R_i\), and combines:

\[
Result=R_0\oplus R_1\oplus\dots\oplus R_{n-1}
\]

For equivalence, know **what \(\oplus\) is**, whether partitions overlap, and whether state depends on cross-partition order.

### 5.1. Associativity and identity

**Associativity**:

\[
(a\oplus b)\oplus c=a\oplus(b\oplus c)
\]

**Commutativity**:

\[
a\oplus b=b\oplus a
\]

**Identity** \(e\):

\[
a\oplus e=e\oplus a=a
\]

A structure with an associative merge and identity element is a **monoid**, which underpins `reduce()` and collectors in parallel processing.

| Problem | Suitable state/merge | Warning |
| --- | --- | --- |
| Record count | `long count`, add | Must drop replays; check overflow |
| Integer VND sum | `long` or `BigInteger`, add | Uniform units; never add duplicate snapshots |
| Average | `(sum,count)` then divide | Never take unweighted average of averages |
| Min/max | `min`/`max`, handle empty sets | `DELETE`/retractions need richer state |
| Distinct count | Key set or compatible sketch | Never sum distinct counts across overlapping partitions |
| Top-K | Proven mergeable structure | Tie-breakers and candidate limits matter |
| Per-key `SET`/`ADD` | Fold by sequence | Not a commutative addition |
| CDC `UPDATE/DELETE` | Old/new state, retraction/version | Never sum all `after` images |

### 5.2. Integer overflow and non-associative floating-point

Mathematically, integer addition is associative. Java `long` is bounded, so validate ranges:

~~~java
long revenue = amounts.stream()
    .mapToLong(Long::longValue)
    .reduce(0L, Math::addExact);
~~~

`Math.addExact` catches overflow; with mixed large positive and negative values, **merge order can determine whether an intermediate sum overflows** even if the final total fits. When full merge-tree independence is needed across wide ranges, use `BigInteger` or explicit contribution bounds.

With `double`, addition is **not strictly associative** due to rounding:

~~~text
(1e16 + -1e16) + 1 = 1
1e16 + (-1e16 + 1) = 0  (in standard double arithmetic)
~~~

Changing reduction order can alter trailing digits. Money should use integer minor units or decimals per contract—never switch to `double` "to parallelize easier."

### 5.3. Non-commutative stateful operations

Starting from state 0:

~~~text
SET(100) → ADD(20) = 120
ADD(20) → SET(100) = 100
~~~

Splitting these two commands across two workers and summing results destroys state semantics. **Preserve per-key order or replace with a mathematically proven composition.**

## 6. How Do Race Conditions Commonly Appear?

### 6.1. Lost updates on counters

~~~java
// UNSAFE illustration when shared across threads.
long[] count = {0L};
input.parallelStream().forEach(event -> count[0]++);
~~~

`count[0]++` executes **read → add → write**, which is not atomic. Two threads can both read 10 and write 11 despite processing two events, yielding a final count lower than reality.

**Never treat the snippet above as a reliable benchmark or test.** Failures may stay hidden on single runs depending on JVM and thread scheduling.

### 6.2. `HashMap` and `ArrayList` are not thread-safe

~~~java
Map<String, Long> totals = new HashMap<>();
events.parallelStream().forEach(event -> {
    totals.merge(event.key(), event.argument(), Long::sum);
});
~~~

This is an **anti-pattern**: `HashMap` does not support concurrent updates like this, risking wrong sums, lost entries, or structural corruption.

Likewise:

~~~java
List<Event> accepted = new ArrayList<>();
events.parallelStream().forEach(accepted::add);
~~~

Never assume a plain `List` safely grows and preserves elements under concurrent multi-thread adds.

### 6.3. `volatile` does not turn multiple steps into a transaction

~~~java
volatile long counter;

void increment() {
    counter++; // Still read-modify-write, not atomic.
}
~~~

`volatile` provides **visibility and ordering** guarantees under the Java Memory Model for that variable, yet **does not make `counter++` atomic**.

If the problem genuinely needs one shared counter, `AtomicLong.incrementAndGet()` or `LongAdder.increment()` fits. Yet neither **atomically coordinates** **counter + keyed state + source offset + external sink** together as one transaction.

### 6.4. `ConcurrentHashMap` does not replace business contracts

~~~java
ConcurrentHashMap<String, Long> totals =
    new ConcurrentHashMap<>();
totals.merge("PEN", 10L, Math::addExact);
~~~

`ConcurrentHashMap.merge` provides per-key concurrency safety within its API bounds. Still:

- If an event replays, `merge` cheerfully adds it again.
- If `UPDATE` must retract an old group contribution, one `merge` does not transition old and new groups atomically.
- If two versions of an order arrive out of order, a thread-safe map does not know which version must win.
- If you need a consistent multi-key snapshot at a single epoch, iterating the map mid-update does not guarantee **an atomic cut**.

**Thread-safe data structure ≠ correct processing algorithm ≠ end-to-end exactly-once.**

### 6.5. Not seeing an error does not mean zero errors

Data races depend on thread schedules and memory states. Passing 100 runs cannot mathematically prove zero races.

Barriers, varied seeds, mixed loads, and tools like `jcstress` raise odds of catching anomalies. Yet reliable systems rest on **reasoning about ownership, visibility, atomicity, and happens-before**, not lucky test runs.

## 7. Java Memory Model and Data Ownership

### 7.1. What is happens-before?

The Java Memory Model defines **happens-before** edges specifying when one thread's writes are guaranteed visible to another thread. Guarantees arise from:

- Matching `synchronized` monitor lock/unlock pairs.
- `volatile` write/read pairs on the same variable per JMM rules.
- Synchronization primitives such as `CountDownLatch` and `BlockingQueue` per API contract.
- `Future.get()` upon task completion: task actions happen-before successful result retrieval per `Future` contracts.

**Happens-before is not "wall-clock earlier."** An action can execute earlier in real time without safe publication to another thread if synchronization is missing.

### 7.2. Immutable data shrinks synchronization scope

`record` types holding primitives/`String`s and exposing no mutable internals make messages safer:

~~~java
record Event(
    String eventId, String key,
    long sequence, Operation operation, long argument
) {}
~~~

`record` enforces shallow immutability across field references and primitives; it **does not deep-copy** arrays, mutable `List`s, or externally mutable objects.

Using `List.copyOf(...)` for task inputs prevents structural list mutation after handoff, though **elements inside must also obey immutability semantics**.

### 7.3. Ownership by key

An easy-to-prove model:

~~~text
Key A → one owner processes A v1,v2,v3,v4 sequentially
Key B → one owner processes B v1,v2,v3 sequentially
Key C → one owner processes C v1,v2,v3,v4 sequentially
~~~

Three owners execute in parallel. Each owner:

1. Maintains local state, sharing zero mutable accumulators with other owners.
2. Receives all operations for its assigned keys within scope.
3. Applies the locked version sequence.
4. Returns a **complete result** to the coordinator.
5. Coordinator fans in only after tasks complete or per commit protocol.

This is **keyed parallelism**, not randomly scattering operations of one entity across arbitrary workers.

## 8. Refactoring Pipelines Properly Before Parallelizing

### 8.1. Normalization and validation split more easily than keyed state

**Pure** steps like string normalization, numeric parsing, and validation parallelize cleanly when:

- Mutating no global variables.
- Reading no unversioned mutable configuration.
- Having no dependence on side-effect order.
- Never dispatching async `emit` over reusable buffers about to be overwritten.
- Routing all errors to branches with explicit reasons and lineage.

Example:

~~~java
List<Normalized> records = raw.parallelStream()
    .map(this::normalizeAndValidate)
    .toList();
~~~

This is illustrative, not a complete program. **Result order** and `toList()` semantics must follow Stream contracts; never infer that side effects inside `map` run in source order. Filtering out bad records while classifying failures requires an explicit collector/accumulator.

### 8.2. Dedup must share scope with uniqueness

If `eventId=E-01` appears in both partitions P0 and P1, each worker keeping a private `HashSet` **fails to stop both partitions from accepting** E-01.

The contract must choose one of:

- Route by dedup key to a single owner so all replays hit the same state.
- Deduplicate globally before fan-out.
- Use a properly scoped idempotency store / unique constraint.
- Reconcile and deduplicate at fan-in before summing, while source details remain.

**Per-worker local state alone fails whenever worker data overlaps.**

### 8.3. Grouping and aggregation

When events are independent, deduplicated, uniform in unit, and combinable:

~~~java
Map<String, Long> amountBySku = events.parallelStream()
    .collect(Collectors.groupingBy(
        Event::key,
        Collectors.reducing(
            0L, Event::argument, Math::addExact
        )
    ));
~~~

This **illustrates commutative addition** for an `Event` with `key()` and `amount()`. It **does not apply** directly to the `SET/ADD` events in the full example below: `SET` overwrites state and cannot be summed like independent amounts.

`Collectors.groupingBy(...)` structures pipeline outputs; optimizing with parallel streams requires checking combiner cost and collector guarantees. `groupingByConcurrent` carries different concurrency/ordering semantics and is not a blanket replacement.

### 8.4. Can partials merge before shuffling?

Yes, for compatible operations on non-overlapping data:

~~~text
P0: PEN 100 + PEN 20 = PEN 120
P1: PEN  50          = PEN  50
Fan-in: PEN 170
~~~

Yet if P1 holds **the same event** already in P0, addition still double-counts. And if P0 holds `SET(100)` while P1 holds `ADD(20)` for **the same entity**, summing numbers produces nonsense without operation ordering.

## 9. Practice Problem and Reference Dataset

Pick a finite batch of **14 deliveries** across three independent keys `A`, `B`, `C`. The source guarantees `sequence` is a **contiguous per-key version**; deliveries may interleave and arrive out of version order.

### 9.1. Logical commands

| Key | Version | Command | State after command |
| --- | ---: | --- | ---: |
| A | 1 | `SET(100)` | 100 |
| A | 2 | `ADD(20)` | 120 |
| A | 3 | `SET(80)` | 80 |
| A | 4 | `ADD(10)` | **90** |
| B | 1 | `SET(50)` | 50 |
| B | 2 | `ADD(30)` | 80 |
| B | 3 | `ADD(-5)` | **75** |
| C | 1 | `SET(200)` | 200 |
| C | 2 | `ADD(50)` | 250 |
| C | 3 | `SET(190)` | 190 |
| C | 4 | `ADD(10)` | **200** |

Sum of **current states** at the end across all three keys:

\[
A=90,\quad B=75,\quad C=200,\quad
TOTAL=365
\]

**This is NOT the sum of every command's `argument`.** `SET` resets state, so commands must fold in version order before summing final states.

### 9.2. Arrival order and non-contributing deliveries

| Delivery | Key/version | Command | Final classification |
| --- | --- | --- | --- |
| D-01 | A v2 | ADD(20) | APPLIED after per-key sort |
| D-02 | B v1 | SET(50) | APPLIED |
| D-03 | C v1 | SET(200) | APPLIED |
| D-04 | A v1 | SET(100) | APPLIED |
| D-05 | B v2 | ADD(30) | APPLIED |
| D-06 | C v3 | SET(190) | APPLIED |
| D-07 | A v3 | SET(80) | APPLIED |
| D-08 | C v2 | ADD(50) | APPLIED |
| D-09 | A v4 | ADD(10) | APPLIED |
| D-10 | B v3 | ADD(-5) | APPLIED |
| D-11 | C v4 | ADD(10) | APPLIED |
| D-12 | A v2 | ADD(20) | DUPLICATE |
| D-13 | C v1 | SET(200) | DUPLICATE |
| D-14 | Z v1 | SET(99) | INVALID: unknown key |

In a successful run:

\[
14_{\mathrm{input}}=
11_{\mathrm{applied}}+
2_{\mathrm{duplicate}}+
1_{\mathrm{invalid}}
\]

### 9.3. Cases that must be rejected

Two extra datasets verify fail-closed behavior:

~~~text
CONFLICT:
  A v1 SET(100)
  A v1 SET(101)     → SEQUENCE_CONFLICT

GAP:
  A v1 SET(100)
  A v3 ADD(5)       → VERSION_GAP
~~~

Never accept partial results from a branch with conflicts or missing versions to publish `SUCCEEDED` just because another worker returned a valid `long`.

## 10. Java 17: Sequential Oracle and Parallel Workers Sharing One Contract

This example demonstrates **per-key parallelism**:

- `prepare` normalizes keys and separates out-of-contract records.
- Each per-key list is made structurally immutable before task handoff.
- `foldKey` stably sorts by version, skips matching-payload replays, rejects conflicts/gaps, and applies `SET`/`ADD` in sequence order.
- `computeSequential` invokes `foldKey` key-by-key sequentially.
- `computeParallel` submits **one `Callable` per key** to an `ExecutorService`; tasks **never share** a mutable totals map.
- `Future.get()` awaits tasks before the coordinator builds an immutable `Summary`.
- Reconciliation asserts both paths yield **identical per-key state, counts, and total**.
- Tests shuffle inputs against the oracle and verify conflicts/gaps fail closed.

**Limitations:** Demo builds no durable sink or checkpoint; it does not prove end-to-end exactly-once. It verifies equivalence on a finite in-RAM batch with contracted keys and versions.

### 10.1. Complete source code

Save as **VerifyBeforeParallelDemo.java** and run on Java 17 or newer:

~~~java
import java.util.*;
import java.util.concurrent.*;

public class VerifyBeforeParallelDemo {
    enum Operation { SET, ADD }

    record Event(
        String deliveryId, String key, long sequence,
        Operation operation, long argument
    ) {}

    // Delivery ID is NOT part of the business signature.
    record Command(Operation operation, long argument) {}

    record Prepared(
        Map<String, List<Event>> byKey, long invalid
    ) {}

    record KeyResult(
        String key, long lastSequence, long value,
        long applied, long duplicates
    ) {}

    record Summary(
        long input, long applied, long duplicates,
        long invalid, Map<String, KeyResult> keys,
        long totalValue
    ) {
        Summary {
            keys = Collections.unmodifiableMap(
                new TreeMap<>(keys));
        }
    }

    static Event e(
        String id, String key, long sequence,
        Operation op, long argument
    ) {
        return new Event(id, key, sequence, op, argument);
    }

    static Event normalized(Event raw) {
        if (raw == null) return null;
        String id = raw.deliveryId() == null
            ? null : raw.deliveryId().trim();
        String key = raw.key() == null
            ? null : raw.key().trim().toUpperCase(Locale.ROOT);
        return new Event(
            id, key, raw.sequence(),
            raw.operation(), raw.argument());
    }

    static boolean valid(Event item) {
        if (item == null
            || item.deliveryId() == null
            || item.deliveryId().isBlank()
            || item.key() == null
            || !Set.of("A", "B", "C").contains(item.key())
            || item.sequence() <= 0L
            || item.operation() == null) {
            return false;
        }
        return item.operation() != Operation.SET
            || item.argument() >= 0L;
    }

    static Prepared prepare(List<Event> input) {
        Map<String, List<Event>> groups = new TreeMap<>();
        long invalid = 0L;
        for (Event raw : input) {
            Event item = normalized(raw);
            if (!valid(item)) {
                invalid = Math.addExact(invalid, 1L);
                continue;
            }
            groups.computeIfAbsent(
                item.key(), ignored -> new ArrayList<>())
                .add(item);
        }

        // Freeze each list before dispatching to workers.
        groups.replaceAll((key, items) -> List.copyOf(items));
        return new Prepared(
            Collections.unmodifiableMap(groups), invalid);
    }

    static KeyResult foldKey(
        String key, List<Event> events
    ) {
        List<Event> ordered = new ArrayList<>(events);
        // List.sort is stable: same-sequence events preserve
        // encounter order, used when comparing replay/conflict.
        ordered.sort(
            Comparator.comparingLong(Event::sequence));

        Map<Long, Command> seen = new HashMap<>();
        long lastSequence = 0L;
        long current = 0L;
        long applied = 0L;
        long duplicates = 0L;

        for (Event event : ordered) {
            Command command = new Command(
                event.operation(), event.argument());
            Command previous = seen.get(event.sequence());

            if (previous != null) {
                if (!previous.equals(command)) {
                    throw new IllegalStateException(
                        "SEQUENCE_CONFLICT");
                }
                duplicates = Math.addExact(duplicates, 1L);
                continue;
            }

            if (lastSequence == Long.MAX_VALUE
                || event.sequence() != lastSequence + 1L) {
                throw new IllegalStateException("VERSION_GAP");
            }
            if (lastSequence == 0L
                && command.operation() != Operation.SET) {
                throw new IllegalStateException(
                    "FIRST_COMMAND_MUST_SET");
            }

            long next = command.operation() == Operation.SET
                ? command.argument()
                : Math.addExact(current, command.argument());
            if (next < 0L) {
                throw new IllegalStateException(
                    "NEGATIVE_STATE");
            }
            current = next;
            lastSequence = event.sequence();
            seen.put(event.sequence(), command);
            applied = Math.addExact(applied, 1L);
        }
        return new KeyResult(
            key, lastSequence, current,
            applied, duplicates);
    }

    static Summary summarize(
        long input, long invalid,
        Map<String, KeyResult> results
    ) {
        long applied = 0L;
        long duplicates = 0L;
        long total = 0L;

        for (KeyResult result : results.values()) {
            applied = Math.addExact(
                applied, result.applied());
            duplicates = Math.addExact(
                duplicates, result.duplicates());
            total = Math.addExact(total, result.value());
        }
        long classified = Math.addExact(
            Math.addExact(applied, duplicates), invalid);
        if (classified != input) {
            throw new IllegalStateException(
                "INPUT_RECONCILIATION_FAILED");
        }
        long streamTotal = results.values().stream()
            .mapToLong(KeyResult::value)
            .reduce(0L, Math::addExact);
        if (streamTotal != total) {
            throw new IllegalStateException(
                "STREAM_TOTAL_MISMATCH");
        }
        return new Summary(
            input, applied, duplicates, invalid,
            results, total);
    }

    static Summary computeSequential(List<Event> input) {
        Prepared prepared = prepare(input);
        Map<String, KeyResult> results = new TreeMap<>();
        for (Map.Entry<String, List<Event>> group
                : prepared.byKey().entrySet()) {
            results.put(
                group.getKey(),
                foldKey(group.getKey(), group.getValue()));
        }
        return summarize(input.size(), prepared.invalid(), results);
    }

    static Summary computeParallel(
        List<Event> input, int workers
    ) throws InterruptedException, ExecutionException {
        if (workers <= 0) {
            throw new IllegalArgumentException("INVALID_WORKERS");
        }
        Prepared prepared = prepare(input);
        ExecutorService pool =
            Executors.newFixedThreadPool(workers);
        try {
            List<Future<KeyResult>> futures = new ArrayList<>();
            for (Map.Entry<String, List<Event>> group
                    : prepared.byKey().entrySet()) {
                String key = group.getKey();
                List<Event> immutableEvents = group.getValue();
                futures.add(pool.submit(
                    () -> foldKey(key, immutableEvents)));
            }

            Map<String, KeyResult> results = new TreeMap<>();
            for (Future<KeyResult> future : futures) {
                // Future.get() waits for task completion and publishes
                // the result under Future's synchronization contract.
                KeyResult result = future.get();
                if (results.put(result.key(), result) != null) {
                    throw new IllegalStateException(
                        "DUPLICATE_KEY_RESULT");
                }
            }
            return summarize(
                input.size(), prepared.invalid(), results);
        } finally {
            pool.shutdownNow();
        }
    }

    static void expectRejected(
        List<Event> input, String expectedCode
    ) {
        boolean rejectedAsExpected = false;
        try {
            computeSequential(input);
        } catch (IllegalStateException ex) {
            rejectedAsExpected =
                expectedCode.equals(ex.getMessage());
        }
        if (!rejectedAsExpected) {
            throw new IllegalStateException(
                "REJECTION_TEST_FAILED");
        }
    }

    public static void main(String[] args)
            throws InterruptedException, ExecutionException {
        List<Event> input = List.of(
            e("D-01", "A", 2, Operation.ADD, 20),
            e("D-02", "B", 1, Operation.SET, 50),
            e("D-03", "C", 1, Operation.SET, 200),
            e("D-04", "A", 1, Operation.SET, 100),
            e("D-05", "B", 2, Operation.ADD, 30),
            e("D-06", "C", 3, Operation.SET, 190),
            e("D-07", "A", 3, Operation.SET, 80),
            e("D-08", "C", 2, Operation.ADD, 50),
            e("D-09", "A", 4, Operation.ADD, 10),
            e("D-10", "B", 3, Operation.ADD, -5),
            e("D-11", "C", 4, Operation.ADD, 10),
            e("D-12", "A", 2, Operation.ADD, 20),
            e("D-13", "C", 1, Operation.SET, 200),
            e("D-14", "Z", 1, Operation.SET, 99)
        );

        Summary oracle = computeSequential(input);
        if (oracle.input() != 14L
            || oracle.applied() != 11L
            || oracle.duplicates() != 2L
            || oracle.invalid() != 1L
            || oracle.keys().size() != 3
            || !new KeyResult("A", 4, 90, 4, 1)
                .equals(oracle.keys().get("A"))
            || !new KeyResult("B", 3, 75, 3, 0)
                .equals(oracle.keys().get("B"))
            || !new KeyResult("C", 4, 200, 4, 1)
                .equals(oracle.keys().get("C"))
            || oracle.totalValue() != 365L) {
            throw new IllegalStateException(
                "ORACLE_REFERENCE_FAILED");
        }

        System.out.printf(Locale.ROOT,
            "input=%d applied=%d duplicate=%d invalid=%d%n",
            oracle.input(), oracle.applied(),
            oracle.duplicates(), oracle.invalid());
        oracle.keys().forEach((key, state) ->
            System.out.printf(Locale.ROOT,
                "%s lastSequence=%d value=%d"
                    + " applied=%d duplicate=%d%n",
                key, state.lastSequence(), state.value(),
                state.applied(), state.duplicates()));
        System.out.println("total=" + oracle.totalValue());

        for (int workers : new int[] {1, 2, 3}) {
            Summary candidate = computeParallel(input, workers);
            if (!oracle.equals(candidate)) {
                throw new IllegalStateException(
                    "PARALLEL_DIFFERENTIAL_FAILED");
            }
            System.out.printf(Locale.ROOT,
                "workers=%d equalOracle=true%n", workers);
        }

        List<Event> shuffled = new ArrayList<>(input);
        Collections.shuffle(shuffled, new Random(42));
        if (!oracle.equals(computeSequential(shuffled))) {
            throw new IllegalStateException(
                "SHUFFLED_INPUT_DIFFERENTIAL_FAILED");
        }
        System.out.println("shuffledEqualOracle=true");

        expectRejected(
            List.of(
                e("X1", "A", 1, Operation.SET, 100),
                e("X2", "A", 1, Operation.SET, 101)),
            "SEQUENCE_CONFLICT");
        System.out.println("conflictRejected=true");

        expectRejected(
            List.of(
                e("Y1", "A", 1, Operation.SET, 100),
                e("Y2", "A", 3, Operation.ADD, 5)),
            "VERSION_GAP");
        System.out.println("gapRejected=true");

        System.out.println("reconciliation=PASS");
    }
}
~~~

Run on JDK 17 or higher:

~~~bash
javac VerifyBeforeParallelDemo.java
java VerifyBeforeParallelDemo
~~~

Expected output:

~~~text
input=14 applied=11 duplicate=2 invalid=1
A lastSequence=4 value=90 applied=4 duplicate=1
B lastSequence=3 value=75 applied=3 duplicate=0
C lastSequence=4 value=200 applied=4 duplicate=1
total=365
workers=1 equalOracle=true
workers=2 equalOracle=true
workers=3 equalOracle=true
shuffledEqualOracle=true
conflictRejected=true
gapRejected=true
reconciliation=PASS
~~~

### 10.2. How to interpret the results?

| Check | Proven within demo scope | Not proven |
| --- | --- | --- |
| `ORACLE_REFERENCE_FAILED` not thrown | Hand-calculated answers for three keys match | Source input completeness |
| `input=14` and classification | Every delivery enters one branch | Durable quarantine persistence |
| `workers=1,2,3 equalOracle` | Worker counts agree on sample data | All thread schedules or all inputs are bug-free |
| `shuffledEqualOracle` | Output stays unchanged when shuffling valid version arrivals | Infinite-stream sorting feasibility |
| `conflictRejected` | Differing payload at same sequence never silently overwrites | Upstream source dispute resolution |
| `gapRejected` | Missing versions are never skipped | Source recovery of lost slices |
| `reconciliation=PASS` | Final total = A+B+C and counters match | Sink/offset/state atomicity across crashes |

**`equalOracle=true` reflects a code assertion, not a benchmark figure.** We print no runtimes and make no claim that `workers=3` beats `workers=1`.

### 10.3. Why partition by key instead of scattering individual events?

An entity's `SET` and `ADD` commands are order-dependent. Assigning one task per key gives `foldKey` all versions to sort and compute sequentially in local state.

If each event ran on a separate thread updating `ConcurrentHashMap<key,value>` upon completion, **even with atomic map operations, `SET` could execute before/after `ADD` out of sequence order**. Map thread safety does not fix business correctness.

### 10.4. Why must code wait on `Future.get()`?

The coordinator must never construct the final summary from three `KeyResult`s when only two tasks finished. `Future.get()` ensures:

- Waiting for task completion before reading `KeyResult`.
- Surfacing task exceptions via `ExecutionException` instead of silently dropping errors.
- Memory visibility / happens-before guarantees for the result under the `Future` contract.
- Fan-in only once all required results are collected.

In production, `get()` alone without **timeouts, retry budgets, cancellation, task manifests, and source coverage** is still insufficient. If a task stalls, the job needs wait/timeout/alerting policies rather than blocking forever.

### 10.5. Example limitations

1. `prepare` drops key `Z` and merely **counts invalid**. Production requires reason codes, lineage, and durable quarantine policies rather than silent loss.
2. Demo sorts all events per key because it is a **finite batch**; streaming requires keyed state, bounded gap buffers, and checkpoints.
3. **Contiguous** entity versions are an assumption; never apply `last+1` directly to broker offsets or log LSNs.
4. Keys A/B/C are independent; transfers like A→B require transactions/barriers, not just separate owners for A and B.
5. `Summary` copies results into a fresh `TreeMap` wrapped in `Collections.unmodifiableMap`; `KeyResult` holds only immutable fields. The demo does not simulate shared mutable payloads.
6. Errors in `foldKey` fail the task; other tasks might finish, yet **nothing publishes** if any required result fails.
7. `shutdownNow()` in `finally` is simulated executor cleanup, not a production cancellation/compensation protocol.
8. Both execution paths deliberately **reuse `foldKey`**. This proves scheduling consistency on the sample, though a shared bug in `foldKey` would slip past the diff; hand-verified assertions in `main`, independent unit tests, and source reconciliation cover part of that gap.
9. Missing **source offsets, checkpoints, transactions, sink idempotency, and backpressure**—all essential in distributed setups.

## 11. Designing Multi-Layered Testing

Never start with a huge stress test and check only one grand-total line. Build layers:

| Layer | Goal | Example |
| --- | --- | --- |
| **Unit** | Single function/operation accuracy | `SET`, `ADD`, overflow, negative state |
| **Contract** | Validation/dedup/ordering rules | Same `(key,seq)` duplicate vs. conflict |
| **Differential** | Parallel matches sequential oracle | 1/2/3/8 workers on identical input |
| **Property-based** | Invariants hold across generated inputs | Final total = sum of per-key state |
| **Metamorphic** | Expected input transforms leave outcomes unchanged | Shuffling interleavings across independent keys |
| **Concurrency stress** | Expose race/scheduling bugs | Thread-start barriers, repeated varied seeds |
| **Fault injection** | Accuracy across retries/crashes | Crash before/after sink commit/checkpoint |
| **Integration** | Accuracy with real brokers/state stores/sinks | Rebalances, network lag, schema/versions |
| **End-to-end reconciliation** | Final output matches source at cutoff | Manifest coverage + verification queries |

### 11.1. Unit tests for non-commutative operations

Starting from 0:

~~~text
SET(100), ADD(20)  → 120
ADD(20), SET(100)  → 100
~~~

A test suite using only `ADD(1)` can **completely miss ordering bugs** because addition commutes. Deliberately test **non-commutative** operations.

### 11.2. Version and validation boundary tests

- `sequence=0`, negative, or missing → invalid.
- Blank key or outside namespace → invalid.
- Version 1 is `ADD` → reject per contract.
- `SET(-1)` → invalid.
- `ADD` causing negative state → reject.
- `ADD` causing overflow → reject, never wrap around.
- `A v1,A v3` → gap.
- Identical `A v2` re-delivered → duplicate.
- `A v2` same version, different payload → conflict.
- `A v1` arriving **after** `A v3` in a batch → sorting by version still yields right final state given complete history.

### 11.3. Classification invariants

If every delivery enters exactly one branch:

\[
N_{\mathrm{input}}=
N_{\mathrm{applied}}+
N_{\mathrm{duplicate}}+
N_{\mathrm{invalid}}+
N_{\mathrm{conflict}}+
N_{\mathrm{pending}}
\]

At **completed** state for the example dataset, conflict and pending equal 0:

\[
14=11+2+1+0+0
\]

If an event stays `PENDING` due to a gap, never mark the job completed merely because workers exited. If conflicts occur, fail closed rather than publishing an "approximate" value.

### 11.4. State invariants

For each key \(k\):

\[
state_k=
\operatorname{fold}_{sequence}(
\text{valid } SET/ADD\text{ events of }k)
\]

And:

\[
Total=\sum_{k\in keys}state_k
\]

Verify both equations **at the exact same input snapshot/manifest**, never comparing a worker `Total` against an unversioned grand sum.

## 12. Property-Based and Metamorphic Testing

### 12.1. Input transformations that must preserve output

When keys are independent with clear per-key version orders:

1. **Permuting events across keys:** final per-key state stays unchanged.
2. **Adding an exact replay of an event:** `duplicate` count increases while final state stays unchanged.
3. **Scaling workers from 1 to P:** final state and classifications stay unchanged.
4. **Varying batch splits while preserving key partitioning:** final state stays unchanged.
5. **Reordering version arrivals for the same key within a complete batch:** sorting by sequence still yields right final state when early emission isn't required.
6. **Adding a new independent key:** existing key states stay unchanged; total shifts by the new key's contribution.

These transformations uncover bugs a single fixed dataset might never trigger.

### 12.2. Transformations that are NOT harmless

- Changing `SET(80)` to `ADD(80)`: alters state semantics.
- Replacing a uniquely guaranteed `eventId` or `version` with an arbitrary generated ID: alters dedup scope.
- Changing a command's version: alters outcome or creates gaps.
- Converting integer VND `amount` to `double`: risks precision loss.
- Changing key partitioning when joins/cross-key dependencies exist: breaks ordering/atomicity.
- Feeding CDC `UPDATE` into an `ADD` stream as new sales: double-counts.
- Dropping late events after a finalized window: alters quality contract rather than being equivalence-preserving.

### 12.3. Reproducible multi-seed generation

Test strategy logic:

~~~text
for seed in 1..N:
    generate keyed event histories with SET/ADD
    create interleavings and duplicate deliveries
    oracle = sequential(history)
    for workerCount in {1,2,3,4,8}:
        candidate = parallel(history, workerCount)
        assert candidate == oracle
    persist seed and minimal failing case on mismatch
~~~

This is **test-strategy pseudocode**, not commands to execute right now. On real data, generators must honor constraints like initial `SET`, non-negative state, and contiguous sequences, while also generating **error cases** verifying fail-closed behavior.

When a test fails, record:

- Random seed.
- Minimal reproducing dataset.
- Worker count, submission order, and synchronization settings.
- Schema/rules version.
- Input snapshot/partition manifest.
- Mismatched keys/sequences and oracle vs. candidate outputs.

Never dump full sensitive payloads to public observability systems.

## 13. Stress Testing and Verifying Java Concurrency

### 13.1. Using barriers to increase race likelihood

Data races are notoriously flaky. Aligning threads at a `CyclicBarrier` before concurrently mutating state deliberately exposes **lost updates** and visibility bugs. Still:

- Broken code can pass many times in a row.
- Thread schedules shift across JDKs, OSes, and machines.
- Adding `println` can shift timing and hide the bug.
- Random sleeps never guarantee a specific interleaving.

Use synchronization primitives for **test orchestration**, never sleep as ordering proof.

### 13.2. When to use `jcstress`?

`jcstress` is an OpenJDK concurrency testing harness probing race and Java Memory Model behavior. It shines when checking **allowed vs. forbidden outcome states** in small litmus tests.

It **does not replace**:

- Reasoning about business-level linearizability/atomicity.
- Integration tests with real brokers and sinks.
- End-to-end data reconciliation.
- Pipeline-wide race detection and code review.

In keeping with lesson scope, this lesson **does not build an external test suite or run external tools**; `jcstress` is noted so learners know how to assemble a verification strategy.

### 13.3. `synchronized`, locks, atomics, and actors/key owners

| Mechanism | Appropriate when | Limitations |
| --- | --- | --- |
| `synchronized` | Guarding a multi-step critical section | Contention and deadlocks if poorly scoped |
| `ReentrantLock` | Needs explicit lock control, timeouts/conditions | Easy to forget unlock; requires `finally` |
| `AtomicLong` | Single numeric variable needing atomic read-modify-write | Does not coordinate multiple variables/sinks |
| `LongAdder` | High-frequency counters tolerating non-strictly-atomic mid-write reads | Never use as transactional counter + state |
| `ConcurrentHashMap.compute/merge` | Per-key map updates per API contract | Does not replace ordering, idempotency, or multi-key transactions |
| **Key owner/actor** | Serial per-key state updates, parallel across keys | Hot keys, migration, recovery, and cross-key transactions |
| **Partition-local collector** | Associative/commutative aggregates, per-worker state | Requires valid combiner and non-overlapping inputs |

**No synchronization primitive proves an entire business invariant on its own.** Before choosing one, define the state boundary, operation order, and atomic observation scope.

## 14. Collectors, `reduce`, and Constrained `parallelStream()`

### 14.1. Conditions for reduction

A valid parallel `reduce(identity, accumulator, combiner)` must obey API contracts: identity element, associativity, and compatibility between accumulator and combiner.

Valid integer sum within safe bounds:

~~~java
long total = values.parallelStream()
    .mapToLong(Long::longValue)
    .reduce(0L, Math::addExact);
~~~

Avoid incompatible side-effecting patterns:

~~~java
// Wrong if sharing mutable ArrayList across workers
// and mutating outside collector contracts.
List<Long> shared = new ArrayList<>();
values.parallelStream().forEach(shared::add);
~~~

To collect all items, use proper collectors or clear ownership. If you only need count/sum, you usually do not need to keep the whole `List`.

### 14.2. Stateful operations and encounter order

| Operation | Considerations when parallel |
| --- | --- |
| Pure `map`, `filter` | Safe across threads; avoid side effects |
| `forEach` | **Does not guarantee encounter order** in parallel streams |
| `forEachOrdered` | Respects encounter order on ordered streams; may reduce parallelism |
| `distinct` | Stateful dedup; sync/state overhead, relies on `equals/hashCode` |
| `sorted` | Reorganizes many elements; heavy memory/CPU |
| `limit` on ordered streams | Requires coordination to keep exact prefix |
| `groupingBy` | Merges maps/collectors; incurs combiner cost |
| `groupingByConcurrent` | Check concurrency/ordering flags and downstream collector safety |

Never switch `forEach` to `forEachOrdered` and assume external state is suddenly safe; a task might invoke an async sink, leaving side effects **after** callbacks needing separate ordering/acks.

### 14.3. Do not sprinkle `.parallel()` everywhere

`parallelStream()` typically uses the shared `ForkJoinPool` common pool per runtime rules, impacting scheduling and co-located workloads. For blocking I/O, bounded resources, or controlled timeouts/retries, a dedicated executor is usually better.

Specifically:

- Never nest tasks that spawn unbounded subtasks.
- Never split so finely that scheduling dwarfs work.
- Never use `Thread.sleep` to force ordering.
- Measure GC/allocation and network after raising concurrency.
- Never skip `Future.get`/task joins and publish partial aggregates anyway.

## 15. Batch, Streaming, and Distributed: Same Invariants, Different Execution

| Requirement | In-JVM batch | Continuous streaming | Distributed processing |
| --- | --- | --- | --- |
| Source scope | Input snapshot/file/range | Offsets/LSNs and event-time windows | Multiple partitions/sources |
| Work split | Chunks or hash keys | Keyed operators, partitions | Shard/worker ownership |
| Ordering | Can sort before folding | Sequences, gap buffers, watermarks | Routing/epochs/fencing |
| Dedup | In-batch Set/Map | Durable state with replay horizon | Cross-partition/sink scope |
| Aggregation | Local partials + combiner | Incremental keyed/window state | Shuffle/fan-in + checkpoints |
| Completion | Manifest + all tasks + publish | By window/checkpoint; infinite stream | Barriers and commit protocol |
| Retries | Re-run task/job | Replay from checkpoint | Attempt failover, speculation |
| Backpressure | Chunk sizes and staging quotas | Bounded queues/state budgets | Broker lag, hot keys, network |
| Oracle | Single-thread on sample/snapshot | Replay sample from canonical source | Compare source at consistent cut |

### 15.1. Batch: split by row or by key?

For independent normalization/parsing, chunk splitting works cleanly. For a per-`orderId` state machine:

- Route all operations for an order to one owner, or
- Group/sort by sequence prior to applying, or
- Use a state backend supporting required ordering/transactions.

**Never equate** "we have 8 CPU cores" with "we can split an order's `UPDATE/DELETE` stream into 8 pieces and merge them by adding numbers."

### 15.2. Streaming: late arrivals and window revisions

In event-time windows, workers may emit partials at different times. Watermarks are not source offsets and do not provide global total ordering.

If a valid older event arrives after an on-time emission but before `FINAL`:

- Window state must update and emit a **revision**.
- Sinks must know whether outputs are **snapshots/upserts** or **deltas**.
- Replaying the same event must never double-count.
- Checkpoints must preserve state/windows/versions/offsets together.

Per-key state accuracy is necessary, yet **insufficient** for a global window result unless watermarks/epochs align properly.

### 15.3. Distributed: ordering loss after rebalance

Suppose key `A` moves from worker W1 to W2:

~~~text
W1 processes A v5
W2 starts A v6
W1 still has a retry for A v4 arriving late
~~~

If W1 can still write to the sink, it can overwrite newer state with stale data. Your design needs:

- State transfer including current value, version, dedup, and pending items.
- Epochs/leases/fencing blocking stale owners from committing.
- Aligned checkpoints/offsets.
- Sinks rejecting older versions via idempotent upserts.
- Post-rebalance reconciliation against source snapshots/manifests.

**Keyed routing only holds value if preserved across the entire worker lifecycle, not just at cluster startup.**

## 16. Retries, Checkpoints, Transactions, and Exactly-Once

### 16.1. A common crash scenario

~~~mermaid
sequenceDiagram
    participant SRC as Source
    participant W as Worker
    participant S as Sink
    SRC->>W: Event A v2
    W->>W: Apply A=120
    W->>S: Upsert A=120 v2
    S-->>W: Commit succeeded
    Note over W: Crash before checkpoint/ack
    SRC->>W: Replay Event A v2
    Note over W: Without idempotency, sink may apply effect a second time
~~~

Even with `AtomicLong` in RAM, crashes wipe memory state. Post-retry accuracy requires designing **the link between state, source progress, and sink effects**.

### 16.2. End-to-end correctness checklist

1. From what position does the source allow re-reading after a crash?
2. At which boundary is state checkpointed alongside versions/offsets?
3. Are any pending/gapped events acked prematurely?
4. Does the sink write **snapshots/upserts** or deltas/appends?
5. If the sink committed before an ACK was lost, can retries check `(key,version)`?
6. Could an old attempt overwrite a new owner's results?
7. Must a source transaction touching multiple keys appear atomically downstream?
8. What backfill policy applies once source log retention expires?

**Exactly-once is a scoped guarantee**, never an automatic byproduct of Java Streams, thread-safe maps, or single-component checkpoints.

### 16.3. Snapshot vs. delta

For state `A=120`:

~~~text
SNAPSHOT(key=A,version=2,value=120)
~~~

repeating a versioned upsert leaves results **unchanged** if the sink rejects content conflicts and older versions.

Conversely:

~~~text
DELTA(key=A,event=v2,add=20)
~~~

appending/adding twice on replay pushes state from 120 to 140. Delta sinks require idempotency tokens, dedup, or transactions.

**Never judge parallelization purely by in-worker `Map` correctness while ignoring sinks and failure semantics.**

## 17. Scaling Parallelism Incrementally with Controlled Measurement

A safe rollout plan:

1. **Lock baseline:** rules/schema versions, input snapshot, outputs, and edge-case tests.
2. **Parallelize stateless steps first:** pure decoding, parsing, and normalization.
3. **Add key partitioning:** move state mutations to key owners preserving per-key order.
4. **Build proper fan-in:** merge each logical task once using barriers/manifests.
5. **Inject faults/retries:** fail workers, coordinators, sinks, and checkpoints.
6. **Reconcile across seeds, worker counts, and key distributions.**
7. **Benchmark after correctness gate:** throughput, p95/p99 latency, lag, CPU, GC, allocation, and coordination overhead.
8. **Ramp load gradually:** monitor canary/shadow runs and keep rollback paths ready.

### 17.1. When does adding workers fail to increase throughput?

| Cause | Symptom | What to inspect |
| --- | --- | --- |
| Hot key | One worker busy, others idle | Key skew, ownership, stateful ordering |
| Lock contention | Threads wait heavily; CPU doesn't scale effectively | Critical section scope |
| Memory bandwidth | CPU busy yet events/s flat | Object layout, allocation, cache misses |
| GC pressure | p99 latency degrades | Allocation rate, live set, heap size |
| I/O bottleneck | Workers wait on DB/sink | Source throughput, pools, rate limits |
| Shuffle/network | Fan-in lag climbs | Transmitted bytes, projections, partial aggregates |
| Tiny tasks | Scheduling dominates runtime | Chunk size, granularity |
| Large checkpoints | Throughput oscillates | State size, timers, checkpoint overhead |

Never optimize by deleting validation, idempotency, or shrinking state retention **against contract** just to make benchmarks look good.

### 17.2. Correctness gate before performance

A pipeline qualifies for scaling workers only when:

~~~text
sameInputSnapshot = true
sameRulesVersion  = true
allMandatoryTasksFinished = true
inputClassificationReconciled = true
perKeyStateMatchesOracle = true
aggregatesMatchOracle = true
sinkCommitVerified = true
replayAndRetrySafe = true
~~~

This is an **illustrative checklist**, not a Java API. Failing any gate holds status at `BLOCKED/FAILED/INCOMPLETE` rather than relaxing assertions after adding workers.

## 18. Common Mistakes and Misconceptions

| Misconception | Reality |
| --- | --- |
| "`parallelStream()` makes business logic right." | It only changes execution; correctness depends on functions, collectors, state, and side effects. |
| "Zero exceptions means thread-safe." | Data races can silently drop updates. |
| "Matching once proves correctness." | Requires varied interleavings, property tests, reviews, and invariant proofs. |
| "`ConcurrentHashMap` is enough." | Guarantees neither version order, multi-key atomicity, nor sink idempotency. |
| "`volatile` makes `counter++` atomic." | No; use atomic primitives or locks matching the invariant. |
| "`synchronizedList` makes multi-step sequences atomic." | Synchronizing individual calls does not make compound operations transactional. |
| "Every `reduce` is parallel-safe." | Combiner must be valid, associative, and free of contract-breaking side effects. |
| "You can average two partition averages." | Merge weighted `(sum,count)` instead. |
| "All `double` sums give identical results." | Floating-point is non-associative across merge trees. |
| "Higher version on one key means later than another key." | Per-key versions compare only within the same key. |
| "Splitting one key across workers speeds up without changing meaning." | `SET`/`ADD` require order; keep owner/sequence. |
| "Per-partition local dedup equals global dedup." | Fails whenever identical IDs span partitions. |
| "No need to wait for all `Future`s to publish final." | Risks publishing incomplete partials. |
| "Sink appending again on retry is harmless." | Causes double counting. |
| "Watermark is a global offset." | Tracks event-time progress per engine rules, not total log order. |
| "Adding workers fixes every bottleneck." | Can remain capped by hot keys, locks, GC, I/O, or network. |
| "Oracle matching candidate proves full source read." | Both can miss the exact same partition; verify source coverage. |
| "Matching grand total means every key is right." | Per-key errors can offset each other. |

## 19. Self-Check

### Questions

1. Distinguish concurrency from parallelism. Can you have concurrency on a single CPU core?
2. Why do you need a data contract before switching a sequential loop to `parallelStream()`?
3. Are `HashMap` and `ArrayList` safe for concurrent multi-thread writes?
4. Why can `counter++` on a `volatile long` still lose updates?
5. What does `ConcurrentHashMap.merge` solve, and what does it **NOT** solve in a pipeline with replays and `SET`/`ADD`?
6. Given 14 deliveries, 11 applied, 2 duplicates, and 1 invalid, what is the classification invariant?
7. Compute A's final value after `SET(100), ADD(20), SET(80), ADD(10)`.
8. Why can A fold on one worker and B on another, yet two `SET/ADD` commands for A must not commit arbitrarily across two workers?
9. If the same `(key,seq)` has two different payloads, may you pick whichever arrived later?
10. If A has versions 1 and 3 while missing 2, what must happen under a contiguous-version contract?
11. Why cannot `average` merge via an unweighted mean of two averages?
12. Does floating-point addition always yield bit-identical results across different parallel reduction trees?
13. Why does one matching grand total fail to prove per-key state accuracy?
14. If a worker writes to the sink successfully and crashes before checkpointing, what bug can appear?
15. What does `Future.get()` guarantee regarding completion and memory visibility?
16. Does matching the oracle on one dataset prove correctness under every thread interleaving?
17. Give one input change that **must preserve** the final result, and one change **not assumed to preserve** it.
18. When a hot key requires sequential updates, can adding workers parallelize that key infinitely? What alternatives exist?
19. Which performance metrics should be measured **after** passing the correctness gate?
20. Why must source snapshots, dedup scope, checkpoints, and sinks all be part of end-to-end verification?

### Suggested Answers

1. Concurrency interleaves overlapping task lifecycles; parallelism runs tasks truly simultaneously. **Yes**, one core can interleave concurrent tasks.
2. Operations often have side effects, ordering, state, and dedup; changing execution schedules breaks results even if local arithmetic looks valid.
3. **No**, when written concurrently without proper synchronization/ownership.
4. Because `++` performs read/add/write; `volatile` does not make read-modify-write atomic.
5. `merge` handles concurrent per-key API updates; it knows nothing about replays, version ordering, state replacement, or sink transactions.
6. **14 = 11 + 2 + 1**; every delivery enters one branch.
7. **90**.
8. A and B are contractually independent; within A, `SET/ADD` are non-commutative and require sequence order.
9. **No**, that is a version conflict; reject and reconcile against the source.
10. Detect `VERSION_GAP`, wait/replay/resync rather than skipping over it.
11. Because sample counts may differ; merge `(sum,count)` before dividing.
12. **No**, floating-point addition rounds and is not strictly associative.
13. Errors across two keys can cancel out; check every `(key,version)` and count.
14. Replays can re-apply sink effects, especially on delta/append sinks; use idempotency/transactions.
15. Waits for completion, surfaces exceptions, and establishes visibility/happens-before upon retrieval.
16. **Not yet.** Requires multi-case property/differential tests, stress tests, fault injection, and invariant reasoning.
17. Permuting interleavings across independent versioned keys preserves final state; changing `SET` to `ADD` does not.
18. Cannot arbitrarily split one key if state order is needed; optimize stateless stages, batch associative pieces, or adjust architecture per contract.
19. Throughput, p95/p99 latency, CPU, GC, allocation, lag, lock contention, queue depth, checkpoints, and network/shuffle.
20. Because in-RAM algorithms can look right while still dropping inputs, double-counting post-retry, or exposing uncommitted outputs.

## Summary

- **Verify first, parallelize second.** Lock contracts, sequential oracles, invariants, and reference data before changing worker counts.
- **Thread safety is not business correctness.** Atomic maps/counters never automatically solve replays, ordering, snapshots, or transactions.
- **Key partitioning** parallelizes independent entities while preserving **the order of non-commutative operations** within each entity.
- **Reducers/combiners must match semantics:** associativity, identity, overflow, rounding, and dedup scope all matter.
- **Differential, property, stress, and fault tests** catch distinct bug classes; no single passing run proves all thread schedules are safe.
- **Batch, streaming, and distributed pipelines** also require checking manifests, watermarks, checkpoints, sink idempotency, retries, and recovery.
- **Benchmark only after passing the correctness gate**, measuring throughput, latency, memory, backpressure, and reconciliation together; never sacrifice data quality for extra workers.

In **DATA_PROCESSING**, correctness of pipelines normalizing, filtering, transforming, joining, grouping, and aggregating is mandatory before any concurrency tuning. A strong design does not merely **run faster**—it proves that **for the same data, rules, and completion scope, results remain invariant under parallelism, retries, and execution schedules**.
