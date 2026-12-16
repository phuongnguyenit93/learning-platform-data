# Determinism When Update Order or Aggregation Changes

An engine processes events for millions of entities, a learning platform updates progress from multiple workers, or an analytics pipeline sums thousands of results in batches. Sequentially, identical inputs typically yield identical outputs. Yet once you **reorder data, batch updates, run workers in parallel, or receive results in worker completion order**, the order in which updates apply can shift.

Sometimes this **breaks business logic**: `SET progress = 40` and `ADD 5` cannot swap arbitrarily. Sometimes outputs **differ by a few bits** because floating-point addition is not strictly associative. And sometimes the program has a **data race**, losing updates or exposing torn state. These distinct issues require distinct diagnoses and fixes.

In **Data Oriented Programming (DOP)**, we begin from the contract of data and transformations: **what ID identifies an entity, who owns mutable state, which operations commute, which order carries domain meaning, and what defines deterministic output**. Only then do we pick SoA, ECS, key grouping, batching, SIMD, and concurrency mechanisms.

This lesson belongs to the **Concurrent Processing** chapter and focuses on **determinism when update order or aggregation changes**. A Java 17 example demonstrates grouping commands per entity, sorting by business sequence, processing entities in parallel, and applying each entity's commands in fixed order.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **output determinism**, **thread safety**, **data-race freedom**, and **bitwise reproducibility**.
2. Give examples of **non-commutative** update commands, **commutative but non-idempotent** operations, and **non-associative** floating-point aggregations.
3. Identify when reordering is valid vs. when per-entity/per-partition ordering must be preserved.
4. Establish deterministic ordering using IDs, sequences/versions, and epoch or batch boundaries.
5. Separate pure per-group processing from authoritative state commit boundaries.
6. Apply **single-writer, partition-by-key, immutable snapshot, and deterministic reduce** patterns to remove scheduler dependence.
7. Write a Java 17 program producing identical results regardless of input shuffling, worker counts, or task completion order.
8. Explain why `ConcurrentHashMap` or `AtomicLong` alone never enforces **ordered business updates**.
9. Define error tolerances and fixed reduction trees for floating-point sums.
10. Build test suites covering input permutations, thread counts, schedules, and contention errors.

## 2. "Determinism" Has Multiple Distinct Levels

At least four properties must be separated:

| Property | Question | Example |
|---|---|---|
| **Race-free / thread-safe** | Are there unsafe shared accesses, lost updates, or torn reads? | Two threads incrementing a counter via `AtomicLong` |
| **Deterministic semantics** | Given the same logical inputs, is the final business outcome identical? | Sequenced commands applied in exact sequence |
| **Reproducible execution** | Given identical inputs/config, do repeated runs produce the same output? | Merging partials in a fixed reduction tree |
| **Bitwise reproducibility** | Are floating-point/output bit patterns bit-for-bit identical? | Matching snapshot checksums under identical arithmetic |

A system can be **race-free yet non-deterministic**. For instance, two workers write `set(40)` and `set(80)` to an atomic integer: each write is safe individually, yet the final value depends on which worker wrote last.

A system can be semantically deterministic while **not bitwise identical**, such as floating-point sums staying within an agreed tolerance.

And a pipeline can look deterministic on **one fixed input ordering**, yet become non-deterministic once inputs arrive from queues or databases lacking ordering guarantees.

### 2.1. Application-Level Definition

We can state:

> Given the same valid command set, authoritative business ordering keys, initial state, and arithmetic contract, varying worker scheduling never changes observable state per ID.

This statement must clarify:

- Does "same input" mean **same set** or **same ordered sequence**?
- Which snapshot/version represents the initial state?
- Are there side effects outside the tracked state?
- Must outputs match exactly or within a tolerance?
- Which scheduling aspects are allowed to vary?

Without pinning these assumptions, "parallel yet deterministic" is too vague to test.

## 3. Three Root Causes of Shifting Results

### 3.1. Unsynchronized Shared Access

Example:

```java
long counter = 0;

// Both threads run:
counter++;
```

`counter++` is read–compute–write; writing it on one line does not make it atomic. Two threads can read the same old value and write the same incremented value, causing a **lost update**. Without valid synchronization in Java, visibility issues and data races also arise.

Fix via `AtomicLong`, locks, or proper ownership/partitioning.

**Yet eliminating races never enforces business ordering.**

### 3.2. Individually Valid Operations That Do Not Commute

Suppose initial progress is `10`:

```text
A: SET progress = 40
B: ADD progress += 5
```

If A then B:

```text
10 -> 40 -> 45
```

If B then A:

```text
10 -> 15 -> 40
```

Both workers can acquire locks properly and still end with **40 or 45** unless A and B are explicitly ordered.

**Locks guarantee mutual exclusion; they never define which event comes first.**

### 3.3. Mathematically Equivalent Operations Differ in Floating Point

With `double`:

```java
double a = 1e16;
double b = -1e16;
double c = 1.0;

System.out.println((a + b) + c); // 1.0
System.out.println(a + (b + c)); // 0.0
```

Changing the addition tree shifts where rounding happens. This is **not a data race**, and not necessarily a semantic bug if the contract allows rounding error.

Classify all three properly: **races**, **business order**, and **arithmetic order**.

## 4. Commutativity, Associativity, and Idempotency

Three algebraic properties guide concurrent update design.

### 4.1. Commutativity

Two transformations `f` and `g` commute if:

\[
f(g(s))=g(f(s))
\]

for all contract-valid states `s`.

For example, two integer counter increments commute **when there is no overflow, extra side effect, or ordering constraint**:

```text
ADD +3 then ADD +5 = ADD +5 then ADD +3
```

Conversely:

```text
SET 40 then ADD 5  !=  ADD 5 then SET 40
```

Note: commutativity is a property of **operations over a state with a specific contract**, not merely SQL/Java keywords.

### 4.2. Associativity

A merge operation `⊕` is associative if:

\[
(a\oplus b)\oplus c=a\oplus(b\oplus c)
\]

Mathematical integer sums in a non-overflowing range are associative. `double` addition is **not bitwise associative**.

When a merge is both associative and commutative, batches can split and merge freely **mathematically**, provided every element is processed once.

### 4.3. Idempotency

A transformation `f` is idempotent if:

\[
f(f(s))=f(s)
\]

`SET flag=true` is idempotent for the flag's value; `ADD +1` is not idempotent.

Idempotency handles **duplicate delivery of the same action**, not **ordering between two distinct actions**.

### 4.4. Operation Analysis Table

| Operation / aggregation | Commutative? | Associative? | Idempotent? | Conditions |
|---|---|---|---|---|
| Mathematical integer addition | Yes | Yes | No | No overflow or side effects |
| `Math.addExact(long,long)` as accumulator | Valid sums match across regroupings | Mathematically associative if intermediates stay valid | No | Regrouping can trigger different intermediate overflows |
| `double` addition | Not guaranteed | Not guaranteed | No | Rounding, NaN/Infinity |
| `max` under total order | Yes | Yes | Yes | Define NaN/ties and ordering |
| Assignment `SET x=v` | Distinct values do not commute | N/A as a binary merge | Yes for same `v` on state | May have other side effects |
| `Set<Id>` union | Yes | Yes | Yes | Set semantics and stable identity |
| Ordered string concatenation | No | Yes | No | Input order carries meaning |

Some algorithms form a **monoid** (associative merge plus identity). Adding commutativity frees partial merge ordering further. Even then, **business invariants** like balance minimums or event sequences can restrict concurrent application.

## 5. "Same Set of Events" Does Not Imply the Right Order

Suppose one entity receives:

```text
E101 (seq=1): SET score = 10
E102 (seq=2): ADD score += 5
E103 (seq=3): SET score = 7
```

Authoritative business order:

```text
seq 1 -> seq 2 -> seq 3
score = 7
```

If a worker receives E103 first, then E101, then E102, and applies by arrival order:

```text
score = 10 -> 15
```

Output violates source semantics even though every event had a unique ID and zero events were dropped or duplicated.

**Distinguish:**

- **Arrival order:** order items reach a worker.
- **Processing order:** order items execute.
- **Commit order:** order changes persist/confirm.
- **Business order:** order required by the domain contract.

Never equate arrival order with business order. Partitioned queues, retries, networks, parallel workers, and backpressure scramble arrival order.

### 5.1. Stable Ordering Keys

A contract can include:

```text
entityId
sequence (assigned by authoritative source)
eventId (unique event identifier)
operation
payload
```

`sequence` per entity expresses domain order. `eventId` supports tracing and deduplication. **Never substitute random UUIDs for meaningful business sequences** just because UUIDs sort lexicographically.

If two events share `(entityId, sequence)` with different payloads, report a **conflict**. Never silently break ties by comparing `eventId` strings unless the source contract explicitly defines that rule.

## 6. Choosing Boundaries: Per-Entity, Per-Partition, or System-Wide?

Not every system needs a **global total order**.

Example:

```text
Entity 101: commands A1 -> A2 -> A3
Entity 202: commands B1 -> B2
```

When two entities never share mutable state affecting each other's output, you can:

- Keep `A1,A2,A3` strictly sequenced for Entity 101.
- Keep `B1,B2` strictly sequenced for Entity 202.
- Process **both entities in parallel**.
- Assemble outputs sorted by entity ID for stable results.

This is **per-key ordering**, far more scalable than funneling all entities through one queue.

### 6.1. When Can Keys Not Be Split Independently?

Transferring 10 points from Entity A to B:

```text
A -= 10
B += 10
```

Processing both as unrelated single-entity updates lets readers see global totals temporarily dip or spike, and crashes can commit only one leg.

You need:

- Multi-entity transactions or atomic mechanisms.
- A shared aggregate owner when appropriate.
- Sagas/compensating logic when distributed eventual consistency is accepted.
- Explicit transfer records with IDs, states, and reconciliation.

**Key partitioning is safe only when invariants stay inside partition boundaries, or cross-partition protocols manage them.**

## 7. Race-Free Is Not Deterministic: Java Memory Model

Updating an `AtomicInteger`:

```java
AtomicInteger value = new AtomicInteger(0);

// Two separate threads:
value.set(40);
value.set(80);
```

Both writes are atomic with defined visibility, yet the final value can be 40 or 80 unless source order is enforced.

With `AtomicInteger.incrementAndGet()`, valid increments accumulate accurately, yet mixing `set` calls still requires explicit business ordering.

### 7.1. What Does `volatile` Guarantee?

A `volatile` field establishes visibility/ordering guarantees under the Java Memory Model. Still:

```java
volatile int total;
total++;
```

does not make read-modify-write atomic. Concurrent threads still lose updates.

**Visibility, atomicity, and business ordering are three separate problems.**

### 7.2. `synchronized` Guards Critical Sections

```java
synchronized (lock) {
    total += delta;
}
```

When all threads share **the same lock** and obey ownership, updates avoid unsafe interleavings. However, which thread acquires the lock first still varies across runs.

For schedule-independent outcomes, operations must commute or enforce **sequence/ordering** at the commit point.

### 7.3. `ConcurrentHashMap` Does Not Enforce Ordered Transformations

`ConcurrentHashMap.compute(key, ...)` synchronizes per-key updates safely. Still, two `SET` operations on the same key depend on execution timing unless ordering rules are enforced.

Storing a **version** alongside payloads and keeping only higher versions implements **last-version-wins**, which works for full-state replacements—not for ordered state machines or side-effecting deltas.

## 8. Three Update-Organization Architectures

### 8.1. Single Writer with Immutable Inputs

One owner receives immutable commands:

```text
Immutable commands
       |
       v
Validate + order
       |
       v
Single writer state
       |
       v
Publish snapshot
```

Pros: clear mutation ownership, easy ordering. Trade-off: one owner bottlenecks under extreme throughput.

### 8.2. Partition by Key

```text
Hash(entityId) -> partition 0 -> writer 0
               -> partition 1 -> writer 1
               -> partition 2 -> writer 2
```

Each partition has its own writer/queue preserving per-key order. Pros: independent keys scale in parallel. Risks: hot keys, rebalancing, crash recovery, out-of-order arrivals, and cross-partition transactions.

### 8.3. Immutable Snapshot + Deterministic Fold

```text
Snapshot version N
       +
Immutable command batch
       |
       v
Group by entityId
Sort by authoritative sequence
Fold each group in isolation
       |
       v
Merge results in deterministic key order
       |
       v
Validate + publish Snapshot N+1
```

Ideal when inputs arrive in batches and groups are independent. For ultra-low per-event latency, per-key event loops/actors avoid waiting for full batches.

## 9. The Map–Group–Sort–Fold–Merge Pattern

Steps:

1. **Map/validate:** turn raw inputs into immutable `Command`s, verifying schemas and IDs.
2. **Dedup:** filter duplicate event IDs per contract to prevent double application.
3. **Group:** group by entity/partition key.
4. **Sort:** sort each group by authoritative business sequence.
5. **Fold:** run commands for **one entity sequentially**, mutating only local state.
6. **Parallelize:** dispatch independent entities across workers.
7. **Merge:** combine results by ID into a deterministically ordered structure.
8. **Validate:** verify invariants prior to publication.
9. **Publish:** persist/swap snapshots under transaction or ownership protocols.

Never assume parallel safety just because map–group uses the Stream API. The real proof is that **read and write sets across groups never conflict**, or conflicts are resolved consistently.

### 9.1. Dependency Table

| Two operations | Can swap order? | Reason |
|---|---|---|
| Independent updates to Entity A and B | Usually yes | No shared state by assumption |
| `ADD +2` and `ADD +3` on non-overflowing integer counter | Yes | Final sum commutes |
| `SET 40` and `ADD 3` on same entity | No | Final state differs |
| `SET version=5` and `SET version=6` | Needs rule | Version or business sequence decides |
| Two inserts into an ordered audit table | Not necessarily | Audit sequence can carry meaning |
| Two `double` additions | Not bitwise guaranteed | Rounding differs |
| Adding members to a set | Yes | Set union commutes and is idempotent |

**Watch out for side effects:** two `ADD`s commute for the final total, yet stop commuting if each addition sends an email or triggers a threshold alert.

## 10. Complete Java 17 Demo: Deterministic Per Entity, Parallel Across Entities

The program models commands:

```text
Command:
  eventId
  entityId
  sequence
  operation = SET or ADD
  value
```

`sequence` defines business order **within each entity** and must be unique within the batch for that entity. Entities share no state during folding. `SET` and `ADD` **do not commute generally**, so sequence order must hold.

Features included:

- `validateAndSort`: validates IDs, duplicate event IDs, and duplicate `(entityId,sequence)`, then sorts.
- `naiveFold`: applies in input order, demonstrating how reversing inputs breaks results.
- `deterministicSequential`: sorts by entity and sequence before folding.
- `deterministicParallel`: processes each entity in tasks, then merges by entity ID.
- `Math.addExact`: catches `long` overflow instead of silently wrapping.
- `main`: reverses and shuffles inputs across multiple seeds, comparing against varied worker counts.

**Assumptions:** inputs form a **complete batch** with explicit sequences and zero cross-entity interactions. The demo avoids DB I/O, streaming sequence gaps, cross-batch exactly-once deduplication, and distributed atomic commits—addressed in later sections.

Save as `DeterministicConcurrentProcessingDemo.java` and run on Java 17:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Random;
import java.util.Set;
import java.util.TreeMap;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public final class DeterministicConcurrentProcessingDemo {
    private DeterministicConcurrentProcessingDemo() {}

    public enum Operation {
        SET,
        ADD
    }

    public record Command(
            long eventId,
            long entityId,
            long sequence,
            Operation operation,
            long value
    ) {
        public Command {
            if (eventId <= 0 || entityId <= 0 || sequence <= 0) {
                throw new IllegalArgumentException(
                        "IDs and sequence must be positive"
                );
            }
            if (operation == null) {
                throw new IllegalArgumentException(
                        "operation must not be null"
                );
            }
        }
    }

    public record EntitySequence(
            long entityId, long sequence
    ) {}

    public record EntityResult(
            long entityId, long value
    ) {}

    private static final Comparator<Command> ORDER =
            Comparator.comparingLong(Command::entityId)
                    .thenComparingLong(Command::sequence);

    public static List<Command> validateAndSort(
            List<Command> input
    ) {
        if (input == null) {
            throw new IllegalArgumentException("input null");
        }

        Set<Long> seenEvents = new HashSet<>();
        Set<EntitySequence> seenSequences = new HashSet<>();
        List<Command> sorted = new ArrayList<>(input.size());

        for (Command command : input) {
            if (command == null) {
                throw new IllegalArgumentException("command null");
            }
            if (!seenEvents.add(command.eventId())) {
                throw new IllegalArgumentException(
                        "Duplicate event ID: " + command.eventId()
                );
            }

            EntitySequence key = new EntitySequence(
                    command.entityId(), command.sequence()
            );
            if (!seenSequences.add(key)) {
                throw new IllegalArgumentException(
                        "Duplicate sequence for entity: " + key
                );
            }
            sorted.add(command);
        }

        sorted.sort(ORDER);
        return List.copyOf(sorted);
    }

    // Wrong illustration: applies in arrival/input order.
    public static Map<Long, Long> naiveFold(
            List<Command> input
    ) {
        Map<Long, Long> state = new TreeMap<>();

        for (Command c : input) {
            long previous = state.getOrDefault(c.entityId(), 0L);
            long next = switch (c.operation()) {
                case SET -> c.value();
                case ADD -> Math.addExact(previous, c.value());
            };
            state.put(c.entityId(), next);
        }
        return Map.copyOf(state);
    }

    private static long foldOneEntity(
            List<Command> sortedCommands
    ) {
        long value = 0L;

        for (Command c : sortedCommands) {
            value = switch (c.operation()) {
                case SET -> c.value();
                case ADD -> Math.addExact(value, c.value());
            };
        }
        return value;
    }

    private static TreeMap<Long, List<Command>> grouped(
            List<Command> sorted
    ) {
        TreeMap<Long, List<Command>> groups = new TreeMap<>();

        for (Command c : sorted) {
            groups.computeIfAbsent(
                    c.entityId(), ignored -> new ArrayList<>()
            ).add(c);
        }
        return groups;
    }

    // Deterministic baseline: sort then fold each entity.
    public static Map<Long, Long> deterministicSequential(
            List<Command> input
    ) {
        List<Command> sorted = validateAndSort(input);
        TreeMap<Long, Long> result = new TreeMap<>();

        for (Map.Entry<Long, List<Command>> entry
                : grouped(sorted).entrySet()) {
            result.put(
                    entry.getKey(),
                    foldOneEntity(entry.getValue())
            );
        }

        return Map.copyOf(result);
    }

    // Entities are independent, so groups run in parallel.
    public static Map<Long, Long> deterministicParallel(
            List<Command> input,
            int workerCount
    ) throws InterruptedException, ExecutionException {
        if (workerCount <= 0) {
            throw new IllegalArgumentException(
                    "workerCount must be positive"
            );
        }

        List<Command> sorted = validateAndSort(input);
        TreeMap<Long, List<Command>> groups = grouped(sorted);

        ExecutorService pool =
                Executors.newFixedThreadPool(workerCount);

        try {
            List<Callable<EntityResult>> tasks = new ArrayList<>();

            for (Map.Entry<Long, List<Command>> entry
                    : groups.entrySet()) {
                long id = entry.getKey();
                List<Command> commands =
                        List.copyOf(entry.getValue());

                tasks.add(() -> new EntityResult(
                        id, foldOneEntity(commands)
                ));
            }

            // invokeAll returns Futures in task list order,
            // not worker completion order.
            List<Future<EntityResult>> futures =
                    pool.invokeAll(tasks);

            TreeMap<Long, Long> result = new TreeMap<>();

            for (Future<EntityResult> future : futures) {
                EntityResult row = future.get();
                result.put(row.entityId(), row.value());
            }
            return Map.copyOf(result);
        } finally {
            pool.shutdownNow();
        }
    }

    public static void main(String[] args)
            throws InterruptedException, ExecutionException {
        List<Command> commands = List.of(
                new Command(11, 1001, 1, Operation.SET, 100),
                new Command(12, 1001, 2, Operation.ADD, 7),
                new Command(13, 1001, 3, Operation.ADD, -2),
                new Command(21, 2002, 1, Operation.SET, 20),
                new Command(22, 2002, 2, Operation.ADD, 5),
                new Command(31, 3003, 1, Operation.SET, 1)
        );

        Map<Long, Long> expected =
                deterministicSequential(commands);

        // Domain-expected results:
        // entity 1001 = 100 + 7 - 2 = 105
        // entity 2002 = 20 + 5 = 25
        // entity 3003 = 1

        if (!expected.equals(
                Map.of(1001L, 105L, 2002L, 25L, 3003L, 1L)
        )) {
            throw new AssertionError("Baseline mismatch");
        }

        List<Command> reversed = new ArrayList<>(commands);
        Collections.reverse(reversed);

        Map<Long, Long> naiveResult = naiveFold(reversed);
        if (naiveResult.equals(expected)) {
            throw new AssertionError(
                    "Naive fold should expose reordering bug"
            );
        }

        for (int seed = 1; seed <= 8; seed++) {
            List<Command> shuffled =
                    new ArrayList<>(commands);
            Collections.shuffle(shuffled, new Random(seed));

            if (!deterministicSequential(shuffled)
                    .equals(expected)) {
                throw new AssertionError("Sort is not deterministic");
            }

            for (int workers : new int[] {1, 2, 4}) {
                Map<Long, Long> result =
                        deterministicParallel(
                                shuffled, workers
                        );

                if (!result.equals(expected)) {
                    throw new AssertionError(
                            "Result varied with scheduler"
                    );
                }
            }
        }

        System.out.println(
                "Expected: " + new TreeMap<>(expected)
        );
        System.out.println(
                "Naive reversed: "
                        + new TreeMap<>(naiveResult)
        );
        System.out.println(
                "All ordered parallel checks passed"
        );
    }
}
```

### 10.1. Why Is This Code Deterministic?

Inputs sort by `entityId` and **source-provided sequence**, never by when workers pull items. Every command for an entity executes sequentially inside **a single `foldOneEntity` call**, so no two workers ever mutate the same entity's state.

Tasks return immutable `EntityResult` records without mutating a shared result map during compute. The caller collects `Future`s and constructs a fresh `TreeMap`. For valid batches, varying `workerCount` or shuffling inputs never alters per-entity command order.

### 10.2. `invokeAll` Alone Does Not Make Applications Deterministic

`invokeAll` returns `Future`s in submitted task order. Yet if tasks mutate a shared variable, results still depend on interleaving. Here **tasks share no mutable state**, so completion order never matters.

When inputs contain multiple updates for **the same entity**, code groups them into a single task. Never scatter commands of one entity across tasks thinking sorting `Future`s afterward fixes mutations that already happened out of order.

### 10.3. Intentional Limitations

- `Math.addExact` throws on `long` overflow; it does not roll back databases or external side effects.
- There is no gap detection for missing sequences in continuous streams; each batch assumes complete valid commands.
- Duplicate `eventId`s are rejected within the batch; retryable systems need **durable deduplication** across batches/restarts for at-least-once delivery without double effects.
- If entities share invariants, per-entity splitting is no longer independent.
- `Map.copyOf` does not preserve iteration order; if ordered output iteration is needed, wrap in `new TreeMap<>(map)` or an ordered representation.
- The demo computes **a new state** in RAM; atomic publication requires transactions, single-owner swaps, or immutable aggregate snapshots.

## 11. Why Sequence Sorting Is Not Enough for Streaming

In complete batches, sorting commands establishes order. In streaming systems:

```text
Arrives first:  (entity=101, seq=7)
Arrives later:  (entity=101, seq=6)
```

If you apply seq 7 immediately and later receive seq 6, sorting a **past batch** cannot undo already-committed effects.

Choose a domain-appropriate policy:

1. **Wait on gaps:** if at seq 5, apply only seq 6 next; buffer seq 7 temporarily.
2. **Reject/reconcile:** if too old or past the reorder window, flag for reconciliation.
3. **Version-based replacement:** keep only the highest version when events are **full-state snapshots** and last-version-wins fits.
4. **Rebuild/replay:** persist an immutable log and rebuild state in canonical order if supported.
5. **CRDTs / commutative ops:** when the domain genuinely permits order-independent updates.

### 11.1. `SET` Differs from `ADD`

`SET x=100` at version 7 is a **value snapshot**, suited to "highest version wins."

`ADD +3` at version 7 is a **delta**—dropping it merely because version 8 arrived loses `+3`. Deltas must apply once per contract or use different state/monotonic-counter representations.

**Never apply last-write-wins mechanically to every command type.**

## 12. Versions and Ordering: A Last-Version-Wins Pattern

A pattern valid for **full-state `SET` snapshots**:

```text
entityId -> (version, value)
```

Rules:

```text
incoming.version > current.version
    -> accept new value

incoming.version < current.version
    -> treat as stale

incoming.version == current.version
    -> verify identical payload or flag conflict
```

When the source guarantees **unique, monotonically increasing versions with zero conflicting payloads at the same version**, retaining the highest version yields arrival-order-independent results.

### 12.1. Per-Key Updates with `ConcurrentHashMap.compute`

A Java 17 sketch:

```java
record VersionedValue(long version, long value) {}

ConcurrentHashMap<Long, VersionedValue> state =
        new ConcurrentHashMap<>();

static void applyVersionedSet(
        ConcurrentHashMap<Long, VersionedValue> state,
        long entityId,
        VersionedValue incoming
) {
    state.compute(entityId, (id, current) -> {
        if (current == null) {
            return incoming;
        }
        if (incoming.version() > current.version()) {
            return incoming;
        }
        return current;
    });
}
```

Include the required import:

```java
import java.util.concurrent.ConcurrentHashMap;
```

Here `compute` guards per-key map entries against lost updates. Yet if two events share **the same version with different values**, this code keeps whichever arrived first—making results schedule-dependent; **duplicate-version conflicts must be validated or arbitrated upfront**.

Furthermore, if you need to detect stale-version conflicts after a newer version replaced it, storing only the latest `(version,value)` lacks evidence: you need a ledger/history or conflict-free source guarantees.

### 12.2. No Single Strategy Fits Every Event Type

- **Status snapshot:** highest version may be the right rule.
- **Counter delta:** each event must be added once; highest-version-wins drops deltas.
- **State machine:** transitions must validate sequentially.
- **Multi-entity transaction:** needs an atomic commit boundary across involved entities.
- **External side effects:** need deduplication and coordinated publish/commit.

Choose the strategy from **data semantics**, not from concurrent API convenience.

## 13. Idempotency and Determinism Under Retries

An event may be resent due to a timeout right after server commit. If the command is `ADD +3`, retrying the exact command adds another 3 even though sequence numbers never changed.

**Idempotency** and **ordering** are independent contracts:

- Ordering: *distinct events* apply in the right sequence.
- Idempotency: replaying *the exact same event* produces no duplicate effect.

Example:

```text
eventId=E1, entity=101, seq=6, delta=+3
```

If E1 commits and the acknowledgment is lost, the retry still carries **eventId E1**. The backend can store E1's receipt alongside the delta inside **the same transaction**, spotting replays and skipping re-application.

If receipts live only in RAM or outside the state transaction, a crash loses proof of processing. Durable guarantees require transactional stores, unique constraints, or equivalent protocols.

### 13.1. Duplicate Sequence vs. Duplicate Event

Possible cases:

```text
E1 (seq=6, delta=+3)
E1 (seq=6, delta=+3)   // retry of same event
E2 (seq=6, delta=+8)   // source conflict
```

Repeated E1 is a benign duplicate delivery. E2 with a different event ID sharing seq 6 **violates the uniqueness contract** or demands source conflict resolution. Never treat E2 as a retry of E1.

## 14. Parallel Integer Aggregation

If every item contributes to an aggregate:

```text
(contributionId, entityId, amount)
```

under the contract that **each contribution counts once**, mathematical integer sums can merge across arbitrary partitions.

However, `long` has finite bounds. Intermediates can overflow even when the final sum fits in range. With `Math.addExact`, regrouping can make one tree throw while another succeeds:

```text
Long.MAX_VALUE + 1 + (-1)
```

Adding left-to-right overflows on the first step. Adding `1 + (-1)` first and then `Long.MAX_VALUE` stays valid.

For **order-independent determinism** on arbitrary signed integer sums, accumulate in a wider type like `BigInteger` during summation and check range before returning:

```java
BigInteger total = BigInteger.ZERO;

for (long value : contributions) {
    total = total.add(BigInteger.valueOf(value));
}

if (total.compareTo(
        BigInteger.valueOf(Long.MAX_VALUE)
) > 0 || total.compareTo(
        BigInteger.valueOf(Long.MIN_VALUE)
) < 0) {
    throw new ArithmeticException("Sum outside long range");
}

long result = total.longValueExact();
```

This trades CPU/memory for exact mathematical summation order independence. For **non-negative** contributions whose final total fits in `long`, simple overflow checks also suffice because partial sums never exceed the final total.

## 15. Floating-Point Addition: Limited Commutativity and Associativity

`double` addition is a major source of divergence in parallel reductions.

```java
double[] values = {1e16, -1e16, 1.0};

double left = (values[0] + values[1]) + values[2];
double right = values[0] + (values[1] + values[2]);

System.out.println(left);  // 1.0
System.out.println(right); // 0.0
```

Zero data race here—both evaluate the same three numbers, yet **rounding points differ**.

### 15.1. Batching Changes the Addition Tree

Given `n` values:

```text
Batch 0 -> partialSum0
Batch 1 -> partialSum1
Batch 2 -> partialSum2
...
```

Merging partials as:

```text
((partial0 + partial1) + partial2)
```

versus:

```text
(partial0 + (partial1 + partial2))
```

can produce different outputs. Changing `batchSize`, worker count, or completion order alters the reduction tree.

### 15.2. What Does `DoubleAdder` or Atomic Addition Solve?

Accumulators like `DoubleAdder` deliver strong multi-threaded throughput, yet internal cell splitting/merging does not enforce a fixed summation order. **Race-free does not mean bitwise-deterministic sum.**

If bitwise reproducibility is required, control the exact reduction algorithm; if approximate answers suffice, set tolerances and error bounds.

### 15.3. FMA and Multiply-Add Order

In a dot product:

```java
sum += a[i] * b[i];
```

an implementation using:

```java
sum = Math.fma(a[i], b[i], sum);
```

can yield slightly different answers because FMA fuses multiply and add with a single rounding step. In Java 17, never assume compilers rewrite formulas arbitrarily without respecting language semantics; trace differences back to the **actual algorithm and APIs used**.

## 16. Deterministic Floating-Point Reduction via Fixed Blocks

One way to obtain repeatable outputs on **the same environment/library/input**:

1. Split input into blocks by **fixed index**, never by which worker grabs tasks first.
2. Compute each block's partial sum in a **strictly defined order**.
3. Store partials in `partials[blockIndex]` rather than adding into a shared accumulator in completion order.
4. Merge `partials` using a fixed reduction tree.
5. Verify outputs across varying thread counts, schedules, and runs.

Pseudocode:

```text
N = number of values
BLOCK_SIZE = 256
blockCount = ceil(N / BLOCK_SIZE)

parallel for blockIndex in [0, blockCount):
    from = blockIndex * BLOCK_SIZE
    to = min(from + BLOCK_SIZE, N)
    partials[blockIndex] = sequentialSum(
        values[from..to]
    )

total = fixedPairwiseReduce(partials)
```

The crucial detail is that **`blockIndex` and merge topology are independent of worker completion order**.

### 16.1. A Fixed-Tree Local Reducer

```java
static double pairwise(
        double[] values, int from, int to
) {
    int length = to - from;

    if (length == 0) return 0.0;
    if (length == 1) return values[from];

    int mid = from + length / 2;
    return pairwise(values, from, mid)
            + pairwise(values, mid, to);
}
```

With fixed `partials`, a fixed tree, and consistent float semantics, results gain strong repeatability. Still, changing `BLOCK_SIZE` changes summation order **inside each block** and can shift outputs.

If **cross-hardware, JVM, GPU, or library-version** bitwise parity is demanded, specify `NaN`, signed zero, FMA, subnormals, and execution-API rules too. Fixed trees are necessary in many designs, yet **insufficient across arbitrary environments**.

### 16.2. Higher-Accuracy Options

Depending on requirements:

- **Pairwise summation** reduces error growth on many sequences.
- **Kahan/Neumaier compensated summation** tracks rounding error compensation.
- **Exact/superaccumulators** or scaled integer/fixed-point arithmetic when suitable.
- **`BigDecimal`** when data requires exact decimal semantics.
- **Grounded tolerances** when approximate floats fit the problem naturally.

None is free: higher precision costs CPU/RAM and can restrict SIMD.

## 17. Deterministic State vs. Deterministic Log Order

Suppose two independent entities A and B run in parallel:

```text
Worker 1 finishes A
Worker 2 finishes B
```

If only final state `Map<ID,Value>` matters, log lines emitted by workers can swap order without altering state.

However, if the log itself is part of the contract:

```text
Event A completed
Event B completed
```

and downstream consumers trigger notifications from log order, observable output varies across runs.

Explicitly identify **which outputs must be deterministic**:

- Final state per entity ID?
- Published record order?
- Audit log order?
- Outbound email/message lists?
- Commit versions?
- Bit-exact floating-point values?

When stable logs are required, collect **immutable result records**, sort by key/sequence, and emit in order instead of logging side effects directly from workers on completion.

## 18. Snapshot/Epoch: Publishing the Output of a Concurrent Phase

A batch engine or pipeline layout:

```text
Snapshot N: read-only state
          |
          v
Workers read snapshot N
          |
          v
Workers produce local deltas/results
          |
          v
Validate + deterministic merge
          |
          v
Snapshot N+1
          |
          v
Atomic publish of one aggregate snapshot
```

Conditions:

1. Workers never mutate Snapshot N while others read it.
2. Each result carries an ID/key for verification and clean merging.
3. Merging obeys conflict/ordering rules.
4. Invariants are validated prior to publication.
5. Readers observe either full version N or N+1 across a synchronized boundary.

In Java, `AtomicReference<Snapshot>` atomically publishes **a reference** to an immutable aggregate. Yet if `Snapshot` wraps primitive arrays that writers keep mutating, it **stops being immutable**. Copy or transfer buffer ownership cleanly.

### 18.1. Double Buffering

A design may maintain:

```text
readBuffer  -> version N
writeBuffer -> target for version N+1
```

Once writers finish, swap ownership of both buffers. Never reuse the old `readBuffer` while readers hold references; enforce epochs, pinning/refcounts, or barriers.

**Swapping two separate array references individually does not atomically publish the aggregate.**

## 19. SoA, ECS, and Cached Slots in Concurrent Processing

An SoA store:

```text
ids[]  xs[]  ys[]  vxs[]  vys[]
```

maintains the invariant:

```text
Row(i) = (ids[i], xs[i], ys[i], vxs[i], vys[i])
```

If one worker sorts or swap-removes while another holds a cached slot index, that slot silently points to a different entity. That is a **data-structure bug**, not floating-point drift.

Rules:

- Never alter layout while workers use raw indices.
- Or read stable immutable snapshots.
- Or hold logical IDs and re-resolve indices after structural boundaries.
- Or use generational handles with validation.
- When changing layout, update **every column and ID-to-index map** under one contract.

### 19.1. Can ECS Archetypes Process in Parallel?

Yes, **if** the system ensures:

- Workers write only non-conflicting columns/chunks.
- System ordering dependencies remain respected.
- Moving an entity across archetypes never leaves peers holding stale pointers/slots.
- Shared resources use explicit aggregation/synchronization contracts.
- Barriers separate simulation updates from queries/rendering.

Never infer independence solely because "two systems touch different component lists." If both mutate a shared aggregate, event queue, or resource, analyze full read/write sets.

### 19.2. False Sharing vs. Data Races

Two threads writing separate variables/columns have **zero data race**, yet sharing a cache line triggers **false sharing**, hurting performance via coherence traffic.

False sharing is a **performance issue**, not generally altering output values. Data races are **correctness/visibility bugs**. Never conflate them when profiling.

## 20. Event Time, Processing Time, and Stream Order

A stream involves:

```text
eventTime:     when the action occurred
arrivalTime:   when the server received it
processTime:   when a worker processed it
sequence:      source-assigned per-key order (if present)
```

All four can differ.

Example:

```text
E1 eventTime=10:00:01, arrive=10:00:04
E2 eventTime=10:00:03, arrive=10:00:03
```

E2 arrives before E1 despite having a later `eventTime`.

If a dashboard only sums `+1` per unique event ID, arrival order may not matter. To compute **final state** across sequential state transitions, you need a reliable business order. Timestamps can collide, suffer clock skew, and cannot replace sequences.

### 20.1. Watermarks and Late Events

In stream processing, a **watermark** or lateness window helps decide when enough data has arrived to emit event-time window outputs.

Watermarks never prove late events will never arrive. Define policies:

- Drop and metric-log late events?
- Recompute and update published windows?
- Emit **corrections/retractions**?
- Persist logs and rebuild?
- Accept non-deterministic live updates when sources stream continuously?

Window aggregations must specify both **window membership** and **reduction tree order** if floating-point outputs require bitwise repeatability.

## 21. Backpressure, Scheduling, and Throughput

Even a deterministic system can bog down. Enforcing per-entity order typically relies on queues or actors, creating bottlenecks on hot entities.

Balancing trade-offs:

| Goal | Strategy | Trade-off |
|---|---|---|
| Correct per-key ordering | Serial executor/actor per key | Hot keys queue up |
| Parallel across keys | Hash partitions + workers | Rebalancing, queue skew |
| Consistent reads | Immutable snapshots/epochs | Copy/publish overhead |
| Deterministic reductions | Fixed partitions + merge tree | Less scheduling flexibility |
| High numeric accuracy | Compensated/exact accumulation | Extra CPU, RAM |
| Peak throughput | Batching, SIMD, chunking | Risk of changing arithmetic/ordering trees |
| Safe retries | Durable logs + dedup | Storage and transaction cost |

An overloaded system (`arrivalRate > serviceRate` sustained) builds unbounded queues without backpressure or added capacity. Enforcing sequences does not prevent memory exhaustion.

### 21.1. Batch Size and Determinism

Changing batch size from 64 to 256:

- Commands per entity can still follow exact sequence **if** batching only groups transport.
- If a batch forms a reduction unit producing partial sums, the arithmetic tree changes.
- If arrival order drives application order, changing batch boundaries alters results.
- If an event spans batches on retry, deduplication is required.

**Separate transport batching from semantic ordering:** batching optimizes calls, never defining domain order ad hoc.

## 22. How to Test Determinism

A single test pass rarely catches non-determinism. Verify across **input permutations, schedules, and worker counts**.

### 22.1. Sequential Reference Test

Build a clear baseline:

```text
Validate input
Sort by (entityId, sequence)
Fold sequentially per entity
Emit results keyed by entityId
```

Compare parallel outputs against baseline **by ID**, never by array slot or completion order.

### 22.2. Property-Based / Permutation Tests

Generate test inputs covering:

- Multiple entity IDs.
- Multiple sequenced `SET` and `ADD` commands per entity.
- Many random input permutations.
- Varied worker counts.
- Hot keys flooded with events.
- Varied batch sizes.
- Duplicate and conflicting events exercising error contracts.

Expected invariant:

```text
deterministicParallel(shuffle(input), workers)
    == deterministicSequential(input)
```

given **identical valid input sets** and zero cross-entity interactions.

### 22.3. Concurrency Stress Tests

Exercise:

- Two workers submitting identical-version updates concurrently.
- Writers mutating layout while readers resolve IDs.
- An artificially stalled worker.
- Tasks throwing exceptions mid-run.
- Interrupted/cancelled workers.
- Full queues and backpressure.
- One key receiving 100x the load of peers.

Never rely solely on adding `Thread.sleep()` to "provoke races"; assert invariants across repeated runs and use race detectors/concurrency analyzers when available.

### 22.4. Floating-Point Accuracy Tests

For `double` reductions, test:

```text
[1e16, 1.0, -1e16, 1.0]
[1e-12, 1e12, -1e12, ...]
Large canceling positive/negative terms
Near-zero values
NaN, Infinity if permitted by contract
```

Compare against an accurate oracle—such as `BigDecimal` initialized from the **stored finite `double` values** to compute exact sums of the binary inputs on small test cases.

Measure:

- Absolute error.
- Relative error when totals are non-zero.
- Domain invariant violations.
- Bitwise reproducibility if required.
- Drift when varying block size, threads, or runtimes.

### 22.5. Tracking Performance Without Sacrificing Correctness

Benchmark table structure:

| Approach | Items/s | Latency P95/P99 | Memory | Determinism | Error/violations |
|---|---|---|---|---|---|
| Sequential sorted | Measure | Measure | Measure | Test | Test |
| Per-key parallel | Measure | Measure | Measure | Test | Test |
| Shared atomic accumulator | Measure | Measure | Measure | Test | Test |
| Fixed-tree reduction | Measure | Measure | Measure | Test | Test |
| Unordered partial merge | Measure | Measure | Measure | Test | Test |

Never claim "faster" without full measurements or while violating output contracts.

## 23. Common Mistakes

**1 — Assuming `synchronized` enforces business order.** Locks prevent dangerous interleavings; they do not sort commands by sequence.

**2 — Calling `AtomicInteger.set` from multiple workers expecting consistent final state.** Last atomic write depends on scheduling.

**3 — Deduplicating without ordering.** Distinct events can still arrive out of sequence.

**4 — Ordering without deduplicating.** Retried `ADD`s still double-count.

**5 — Sorting by non-unique timestamps.** Clock skew and timestamp ties leave order ambiguous.

**6 — Using random UUIDs as business tie-breakers.** Technical uniqueness does not create valid domain ordering.

**7 — Splitting by entity across multi-entity transactions.** Breaks cross-entity totals or leaks partial states.

**8 — Dropping older-version delta commands because a newer version arrived.** Loses valid increments.

**9 — Assuming `ConcurrentHashMap` makes logic deterministic.** Conflict and version rules must still be defined.

**10 — Reducing `double` in thread completion order.** Bitwise outputs drift between runs.

**11 — Assuming `double` addition is strictly associative.** Batch trees and SIMD lanes change rounding.

**12 — Using `Math.addExact` on arbitrary signed sums assuming order independence.** Intermediate overflows depend on summation order.

**13 — Changing SoA layout while workers hold cached slots.** Reads wrong entities—a structural bug, not float error.

**14 — Publishing multiple arrays via separate assignments as one snapshot.** Readers mix versions across arrays.

**15 — Logging side effects directly from workers and calling it deterministic.** Log order varies with completion timing.

**16 — Comparing outputs solely by list index.** Compare by entity ID when storage slots can move.

**17 — Testing with one worker count and one input order.** Misses scheduling, gap, and hot-key bugs.

**18 — Picking one universal epsilon for all metrics.** Tolerances must reflect scale and domain contracts.

**19 — Equating determinism with "identical bits across every CPU/runtime."** Cross-platform parity needs strict arithmetic, version, and representation contracts.

**20 — Tuning throughput before establishing sources of truth and commit boundaries.** Fast systems become unauditable when wrong.

## 24. Practice Exercises

### 24.1. Exercise 1 — Classify the Bug

Initially `progress=10`, with:

```text
A: SET progress = 40
B: ADD progress += 5
```

1. Compute result for A then B.
2. Compute result for B then A.
3. If both run under the same `synchronized` lock, must every run yield the same result?
4. What metadata defines the right order?
5. If B is resent on timeout, what prevents adding it twice?

**Hint:** 45 or 40 depending on order. Locks do not set business sequence; you need sequence numbers and idempotency on retry.

### 24.2. Exercise 2 — Commutative, Associative, Idempotent

Classify:

```text
ADD +3
ADD +5
SET x=9
SET x=12
MAX x with 10
UNION set with {A}
```

Answer:

- Which pairs commute without changing final state?
- Which operations are idempotent under replay?
- Which can encounter overflow or side effects breaking algebraic rules?
- When is "highest version wins" appropriate?

### 24.3. Exercise 3 — Hand-Trace Deterministic Fold

Given commands in arrival order:

```text
(entity=7, seq=3, op=ADD, value=5)
(entity=8, seq=2, op=SET, value=90)
(entity=7, seq=1, op=SET, value=20)
(entity=8, seq=1, op=SET, value=30)
(entity=7, seq=2, op=ADD, value=3)
```

1. What does folding in arrival order yield?
2. What does sorting by `(entityId,seq)` then folding yield?
3. Does running entities 7 and 8 on separate workers preserve the sorted result?
4. If entities 7 and 8 also update one global total, what extra constraint is needed?

**Hint:** correct progression for entity 7 is 20 → 23 → 28; entity 8 is 30 → 90.

### 24.4. Exercise 4 — Extending the Java Program

Starting from `DeterministicConcurrentProcessingDemo`:

1. Generate 1,000 commands across 50 entities.
2. Assign ascending sequences starting at 1 per entity.
3. Generate multiple permutations across seeds.
4. Compare sequential baseline against parallel 1, 2, 4, and 8 workers.
5. Inject a duplicate `(entityId,sequence)` and verify rejection.
6. Inject a command triggering `Math.addExact` overflow and verify the exception.
7. Keep side-effect logging out of workers; emit ID-tagged audit records and sort before output.

### 24.5. Exercise 5 — Last-Version-Wins

Given:

```text
Version 3: status = DRAFT
Version 5: status = PUBLISHED
Version 4: status = REVIEWED
```

Arrivals can occur in any order.

1. If payloads are **full snapshots**, what does last-version-wins keep?
2. If each event is a transition requiring validation, can version 4 be skipped?
3. If two version 5 events have different statuses, how should that be handled?
4. When must full history be stored instead of latest version only?

**Hint:** picking version 5 is valid only when contracts permit snapshot state; never blindly for arbitrary state machines.

### 24.6. Exercise 6 — Floating-Point Reduction

Data:

```text
[1e16, -1e16, 1.0, 1.0]
```

1. Sum sequentially in the order above.
2. Permute to `[1e16, 1.0, -1e16, 1.0]`.
3. Compare results and explain where rounding occurred.
4. Define a fixed reduction tree for four elements.
5. If block size changes, is bitwise output still guaranteed identical?

**Hint:** both share mathematical sum 2, yet some `double` orders lose small adjustments.

### 24.7. Exercise 7 — Order-Independent Integer Sums

Given:

```text
[Long.MAX_VALUE, 1, -1]
```

1. What happens summing sequentially with `Math.addExact`?
2. What happens adding `1 + (-1)` first?
3. What is the mathematical sum?
4. Use `BigInteger` for exact summation then verify `long` bounds.
5. When do non-negative integers or range caps simplify things?

### 24.8. Exercise 8 — ECS and Layout Mutations

An ECS has:

```text
Position store:  IDs [101, 205, 307]
Velocity store:  IDs [307, 205]
```

1. Which slot holds Entity 307 in each store?
2. If the Position store is sorted, does Velocity automatically follow?
3. If Worker A caches Position slot 2 while Worker B swap-removes, what happens?
4. Design snapshot/phase boundaries preventing misreads.
5. When summing impulses in `double`, how does entity order affect totals?

### 24.9. Exercise 9 — Designing a Deterministic Audit Log

10 workers process 100 independent entities. Final state is deterministic, yet logs appear in worker completion order.

1. Is state deterministic?
2. Is the audit log deterministic?
3. How do you collect logs as data and emit ordered by `(entityId,seq,eventId)`?
4. If logs must stream near real-time, how do latency/ordering constraints shift?
5. Is global total order required or only per-entity order?

### 24.10. Exercise 10 — Multi-Entity Pipeline and Transactions

An event transfers 50 points from A to B:

```text
A.balance -= 50
B.balance += 50
```

1. Why can dispatching two statements to two actors break the total-sum invariant?
2. If A updates before B, what can readers observe?
3. Choose between transactions, sagas, or reservations per consistency requirements.
4. How are transfer IDs and idempotency attached?
5. Which boundaries need crash/retry tests?

## 25. Self-Check Questions

1. How do thread-safe and deterministic differ?
2. Can a race-free system yield two different final states?
3. Does `volatile` make `counter++` atomic?
4. Do locks define business ordering between two workers?
5. How do commutativity and associativity differ?
6. Does an idempotent operation enforce ordering by itself?
7. Why can't `SET 40` and `ADD 5` swap order freely?
8. What advantages does per-entity ordering have over global total order?
9. When are per-entity partitions no longer independent?
10. How does an event ID differ from a sequence number?
11. Why isn't arrival order always business order?
12. What should a streaming engine do when seq 7 arrives before seq 6?
13. When is last-version-wins valid?
14. Why does last-version-wins fail for arbitrary deltas?
15. Why doesn't `ConcurrentHashMap.compute` automatically resolve conflicts properly?
16. At what boundary must deduplication receipts commit alongside domain effects?
17. Are integer `ADD`s still order-independent when overflow can occur?
18. Why is `double` addition not bitwise associative?
19. Does `DoubleAdder` guarantee bitwise-identical sums across runs?
20. What does a fixed reduction tree solve, and what limits remain?
21. Why can changing SoA buffer layout invalidate cached indices?
22. When do snapshots/epochs preserve consistency?
23. Can an audit log be non-deterministic even when state is deterministic?
24. How do you test varied schedules without relying solely on `Thread.sleep()`?
25. Which metrics besides throughput should accompany parallel optimization claims?

## 26. Summary

**Determinism when update order or aggregation changes** goes far beyond adding locks or atomic variables. Three distinct concerns exist: **data races**, **business ordering**, and **arithmetic ordering**. Eliminating data races is mandatory for valid concurrent state, yet never suffices when non-commuting commands reorder or floating-point reduction trees shift.

In **Data Oriented Programming**, model commands with **stable IDs and sequences**, confine mutation to owners or partitions with clear contracts, execute each entity's commands in business order, and parallelize genuinely independent work. Publish aggregate snapshots atomically across epochs; preserve SoA/ECS row alignment and never carry cached slots past layout changes.

For aggregations, distinguish integers vs. floats, commutativity, associativity, and idempotency. When reproducibility matters, fix partitions and merge trees or pick exact arithmetic representations; when approximations suffice, specify tolerances grounded in the domain. **Successful concurrency optimization preserves output contracts—never trading correctness merely to keep more workers busy.**
