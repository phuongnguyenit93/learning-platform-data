# Designing a Collector with supplier, accumulator, combiner, and finisher

> **Chapter:** Collector  
> **Module:** DATA_PROCESSING  
> **Objective:** Design a `Collector<T,A,R>` complying with the Java Stream API contract: allocate containers via `supplier`, fold elements via `accumulator`, merge branch states via `combiner`, and produce outputs via `finisher`. Learners master associativity, identity elements, mutable/immutable boundaries, `Collector.Characteristics`, and verification across sequential, parallel, and distributed data processing.

A pipeline receives payment events, aggregates totals by day and product, and rejects duplicated redeliveries. When data is small, a `for` loop and a `HashMap` may suffice. Switching to `parallelStream()`, that same logic breaks if multiple threads mutate one shared `HashMap` or if branches compute partial results and the **combiner drops data**. Designing a custom Collector clearly separates all four responsibilities; however, **the API does not design business rules, replay protection, or source commits for you**.

This lesson builds an illustrative Java 17 Collector over 12 source messages, 9 logical events, 3 replays, 7 accepted payments, and a total of **275.00 USD**. Data is split across multiple branches and merged while preserving **the exact same result**. From this example, we distinguish collecting over a finite Stream from batch processing, event streams, windows, backpressure, and distributed systems.

## 1. A Collector Is an Accumulation Protocol, Not Just `toList()`

In the Java Stream API, a `Collector<T,A,R>` defines how to turn elements of type `T` into a result of type `R` via an intermediate accumulation state of type `A`.

- **T — input element:** each normalized event, record, or row.
- **A — mutable accumulation type:** temporary container holding elements and merging partial results.
- **R — result type:** final output consumed by callers; may differ from `A`.

Built-in collectors like `Collectors.toList()`, `groupingBy()`, `counting()`, `mapping()`, `partitioningBy()`, `summarizingInt()`, and `teeing()` encapsulate parts of this protocol. When no built-in collector captures every requirement, `Collector.of(...)` lets you define one directly.

### Four Core Functions

| Component | Functional Type | Responsibility | Design Question |
| --- | --- | --- | --- |
| **supplier** | `Supplier<A>` | Create a fresh accumulation container | Does a branch start in a valid empty identity state? |
| **accumulator** | `BiConsumer<A,T>` | Fold one element into branch state | Where do invalid records, replays, and conflicts go? |
| **combiner** | `BinaryOperator<A>` | Merge two accumulation states of the same type | Does it conserve sums/keys independently of splits? |
| **finisher** | `Function<A,R>` | Convert complete state into final output | Is output immutable, complete with metadata, and leak-free? |

Constructed via:

~~~java
Collector<T, A, R> collector = Collector.of(
    supplier,
    accumulator,
    combiner,
    finisher
);
~~~

When the output type is the container `A` itself, a three-argument overload with *identity finish* exists. Avoid choosing the three-argument overload merely for brevity if you actually need validation, final calculations, or freezing state into `R`.

### How Does a Collector Execute?

~~~mermaid
flowchart TD
    S["Finite Stream<T>"] --> P["Split into logical branches"]
    P --> A["supplier -> A1"]
    P --> B["supplier -> A2"]
    P --> C["supplier -> A3"]
    A --> AA["accumulator(A1, T)"]
    B --> BB["accumulator(A2, T)"]
    C --> CC["accumulator(A3, T)"]
    AA --> M["combiner(A1, A2) -> A12"]
    BB --> M
    M --> N["combiner(A12, A3) -> A123"]
    CC --> N
    N --> F["finisher(A123) -> R"]
~~~

This is a conceptual model. The JVM **does not promise** three branches or invoking `combiner` once on every stream. A sequential stream may use one container; a parallel stream may allocate many containers and combiner calls. Your code must produce the right answer **regardless of split layout and merge order** within the Collector guarantees.

## 2. When to Write a Custom Collector Instead of Using Built-In Ones?

Start simple. If you only need a grand total:

~~~java
BigDecimal total = payments.stream()
    .map(Payment::amount)
    .reduce(BigDecimal.ZERO, BigDecimal::add);
~~~

If you only need per-key counts:

~~~java
Map<String, Long> counts = payments.stream()
    .collect(Collectors.groupingBy(
        Payment::productId,
        Collectors.counting()
    ));
~~~

If each input is a distinct event and you need sums per product:

~~~java
Map<String, BigDecimal> sums = payments.stream()
    .collect(Collectors.toMap(
        Payment::productId,
        Payment::amount,
        BigDecimal::add
    ));
~~~

These three examples **do not deduplicate by `eventId`**. Two payments for the same `productId` must be added when they are independent events, whereas a replay of the same `eventId` must not be added twice.

A custom Collector helps when multiple requirements belong inside one contract, such as:

1. Counting the exact raw source messages present in the snapshot.
2. Tracking logical event identity and absorbing identical-payload replays.
3. Rejecting identical identities with conflicting payloads.
4. Filtering `PAID` and `USD` per pinned rules.
5. Aggregating `sum` and `count` per day/product group.
6. Returning an immutable report with audit counts and deterministic key order.
7. Merging partial states across branches identically to sequential execution.

**Never write a custom Collector purely as a premature "performance optimization."** A flawed custom collector can bloat memory, complicate testing, and slow execution. Prefer built-in collectors whenever they express the business rules clearly.

### Difference Between `collect(Collector)` and `reduce(...)`

`reduce` performs value-folding via identity/accumulator/combiner and must avoid mutating a shared identity. `collect` supports **mutable reduction**, letting accumulators mutate each branch's own container `A` while combiners merge containers.

Anti-pattern:

~~~java
List<String> bad = stream.reduce(
    new ArrayList<String>(),
    (list, item) -> {
        list.add(item);   // MUTATES identity inside reduce
        return list;
    },
    (a, b) -> {
        a.addAll(b);
        return a;
    }
);
~~~

This violates `reduce` rules on mutable identities and breaks badly in parallel reductions. For lists, use `collect(Collectors.toList())` or `Collector.of(ArrayList::new, List::add, ...)` with a valid combiner.

## 3. Supplier: Create an Empty, Independent, Properly Typed Container

`supplier` is the state factory:

~~~java
Supplier<Map<String, BigDecimal>> supplier =
    HashMap::new;
~~~

Key contract rules:

- Every invocation must return an **independent container** unless the Collector explicitly implements a concurrent shared-state protocol.
- A fresh container must represent the **identity element** of merging: zero records, zero accumulated money, zero spurious conflicts.
- Never store a Map/List in a static field and return it from `supplier`.
- Never point state at an external mutable cache that multiple branches can mutate concurrently.
- Never open hard-to-close resources (sockets, DB transactions) inside `supplier` without explicit close/rollback lifecycles.

### Broken Supplier: Returning the Same Map

~~~java
Map<String, Long> shared = new HashMap<>();

Supplier<Map<String, Long>> wrong = () -> shared;

// Partial branches can receive the EXACT SAME Map.
// The combiner may then merge the Map with itself.
~~~

For standard collectors, the Stream framework expects independent containers. If `supplier` returns one shared instance, partials collide, race under parallelism, and corrupt combiners.

### Correct Supplier with Purpose-Built State

~~~java
static final class State {
    long rawCount;
    final Map<String, BigDecimal> amounts = new HashMap<>();
}

Supplier<State> correct = State::new;
~~~

Even with a custom mutable class, know **what the Map key represents**. If the key is `productId`, adding each payment aggregates without deduplicating `eventId`. If the key is `eventId`, validate canonical payloads on collisions.

### How Many Times Can `supplier` Be Called?

Never assert "`supplier` runs exactly once." A typical sequential run may invoke it once; `parallelStream()` may invoke it many times. Never generate business operation IDs by incrementing a counter inside `supplier` or treat invocation count as source partition or task count.

## 4. Accumulator: Fold One Element into Branch State

`accumulator` has signature:

~~~java
BiConsumer<State, Payment> accumulator =
    (state, event) -> state.accept(event);
~~~

Its job is to **fold one input element into the accumulated state** per identity, validation, and aggregation contracts.

### Invalid Data vs. Duplicate Data

| Input Condition | Appropriate Handling | Avoid |
| --- | --- | --- |
| Event missing `eventId` | Invalid/quarantine or fail | Inserting into Map under a shared null key |
| Different `eventId`s, same product | Two independent contributions | Keeping only one because `productId` matched |
| Same `eventId`, same canonical payload | Replay; single logical event | Adding money a second time |
| Same `eventId`, differing payload | Conflict or versioned correction | Silent first/last-wins |
| Schema-valid `status=PENDING` | Filter/route per contract | Flagging as a technical error |
| `PAID` record outside USD branch | Filter/route | Summing USD and EUR together |
| Null/malformed amount | Validation error | Silently ignoring via broad catch |
| Late `eventTime` | Apply window/lateness policy | Automatically labeling as poison record |

In this lesson's demo code, inputs are **normalized** before `collect`. The accumulator counts raw source messages and merges records by **logical event key**. The finisher handles filtering and summing over the unique event IDs.

### Accumulator Must Not Perform External Side Effects

~~~java
// Anti-pattern:
accumulator = (state, event) -> {
    paymentApi.charge(event);  // Not idempotent
    state.count++;
};
~~~

If the pipeline restarts from source or splits differently, unguarded charging duplicates effects. Instead, the Collector computes a **data result**; sink writes belong in a separate stage with idempotency keys, transactions/outbox, or proper commit protocols.

### Accumulator Is Not the Place to Commit Source Offsets

An accumulator returning cleanly only means the element entered an in-memory container **for this run**. Crashing before sink/checkpoint loses that state. Never ACK a broker or mark a file chunk `COMMITTED` inside the callback without durable persistence.

## 5. Combiner: The Most Error-Prone Component Under Parallelism

`combiner` accepts two states `A` and returns an `A` representing the exact **union** of contributions from both states.

Example when state holds a `product → sum` Map:

~~~java
BinaryOperator<Map<String, BigDecimal>> combine =
    (left, right) -> {
        right.forEach((key, amount) ->
            left.merge(key, amount, BigDecimal::add));
        return left;
    };
~~~

Crucially, **merge all of `right` into `left` and return `left`**, rather than simply returning `left` and discarding `right`.

### Common Broken Combiners

~~~java
// Wrong: drops all data from right.
(left, right) -> left

// Wrong: sums global total while ignoring row/key counts
// when business reports also require counts.
(left, right) -> {
    left.total = left.total.add(right.total);
    return left;
}

// Wrong: appends replay lists without deduping
// when two partials saw the same logical eventId.
(left, right) -> {
    left.events.addAll(right.events);
    return left;
}
~~~

Never test a combiner only on fixtures whose keys never overlap across splits. **Cross-partition duplicates** are often the single most critical edge case to test.

### Why Can a Combiner Mutate `left`?

In a non-`CONCURRENT` Collector, the framework manages intermediate containers and merges partials sequentially per container contract, so mutate-`left`-and-return-`left` is standard. However, that **never permits** returning shared state from `supplier` or sharing `left` externally where consumers mutate it outside the pipeline.

If state holds nested mutable objects such as `Map<Key,List<Event>>`, define ownership during merges and avoid aliasing where two partial states point to the same `List`. Calling `List.addAll` on an aliased list corrupts state.

### Merge Associativity

For valid states A, B, and C, merging must yield equivalent results:

\[
(A\oplus B)\oplus C \equiv A\oplus(B\oplus C).
\]

When `accumulator` and `combiner` implement mismatched arithmetic semantics, sequential and parallel runs diverge silently without throwing exceptions.

- Exact `BigDecimal` addition (no intermediate rounding): right for single-currency money sums.
- Counts with `Math.addExact`: detects overflow instead of silent wraparound.
- Highest `sourceVersion`: valid when matching versions have identical payloads.
- First-arrival-wins: depends on partial scheduling, unsuitable for distributed data.
- Selecting maximum price: **not** equivalent to latest version, because prices can decrease.

## 6. Finisher: Converting Internal State into a Contracted Output

`finisher` has signature:

~~~java
Function<State, Report> finisher = State::finish;
~~~

A finisher can:

- Compute derived final metrics from accumulated state.
- Verify raw, unique, replay, accepted, and filtered counts.
- Group by business key after deduplication.
- Sort keys deterministically for reconciliation and serialization.
- Return immutable Maps/reports so downstream cannot alter finalized data.
- Attach pinned metadata such as `inputSnapshotId`, `ruleVersion`, and `currency`.

A finisher **must not** do anything whose correctness breaks if the framework picks a different merge tree. It runs after the global state of a `collect` call is assembled; never assume it runs per element.

### Do Not Return Mutable Maps Directly If an Immutable Snapshot Is Needed

~~~java
// Avoid in pipelines needing immutable outputs:
Function<State, Map<String, BigDecimal>> leaky =
    state -> state.amounts;

// Better: return an unmodifiable copy
// (also ensure values themselves are immutable).
Function<State, Map<String, BigDecimal>> frozen =
    state -> Map.copyOf(state.amounts);
~~~

`Map.copyOf` does not guarantee iteration order; if key order is needed for export, use `Collections.unmodifiableSortedMap(new TreeMap<>(...))`. An immutable Map protects **mappings**, yet mutable value objects inside remain mutable. `BigDecimal` is immutable, making it safe here.

### `IDENTITY_FINISH` Is Valid Only When the Finisher Is Truly Identity

Never mark a Collector `IDENTITY_FINISH` when `A` is a mutable `State` and `R` is an immutable `Report`. The engine may skip calling the finisher, causing type errors or wrong outputs. When using four-argument `Collector.of(supplier, accumulator, combiner, finisher)`, **do not** add `IDENTITY_FINISH` unless the finisher truly performs no conversion.

## 7. Collector Contract: Identity, Associativity, and Equivalence

A Collector must be designed so splitting and combining never alter business meaning.

### 7.1. Supplier Identity

Given an accumulated container `A` and a fresh container `E = supplier.get()`:

\[
\operatorname{combine}(A,E)\equiv A,
\]

and `E` holds no fake "processed" data. For a counter, `E` has count `0`; for a Map, `E` is empty; for a `BigDecimal` sum, `E` has sum `0.00` (when that unit is used).

### 7.2. Associativity and Source Splitting

Input `[E01,E02,E03,E04]` can be partitioned and merged as:

~~~text
Partitioning 1:  [E01,E02,E03,E04]
Partitioning 2:  [E01,E02] + [E03,E04]
Partitioning 3:  [E01] + [E02] + [E03,E04]
~~~

After accumulating within each branch and combining, the finisher must yield the exact same business summary, unique event IDs, and totals. If the Collector declares `UNORDERED`, order must not affect results; if it does not, the framework preserves encounter-order constraints.

### 7.3. Result Equivalence

Two containers can hold `HashMap`s with different iteration orders while producing **identical business keys and values**. Never compare `HashMap.toString()` to assert correctness. Compare:

- Sets of logical `eventId`s and canonical payloads.
- Counts of raw deliveries, replays, and conflicts.
- Group key sets and each group's `(sum,count)`.
- Grand totals, currencies, source snapshots, and `ruleVersion`.
- Immutability / non-leakage of mutable accumulators.

### 7.4. Combiner Must Never Depend on Runtime Scheduling

Suspicious patterns:

~~~java
// Never implement "whichever worker finishes last wins."
(left, right) -> System.nanoTime() % 2 == 0
    ? left : right

// Never sum double and promise bitwise-identical results
// across all merge trees, as floating-point addition is not strictly associative.
(left, right) -> left + right
~~~

Floating-point `double` addition varies with merge trees due to rounding. For money, use `BigDecimal` with explicit scale/rules or integer minor units with overflow checks. Keep API calls, clocks, and randomness out of combiners.

## 8. Fixture: Payment Events with Replays Spanning Multiple Branches

To verify `supplier`, `accumulator`, `combiner`, and `finisher`, use **one immutable snapshot** for `2026-11-28 UTC`, tenant `SHOP`. Each normalized event carries `eventId`, `productId`, `status`, `currency`, and `amount`.

Business identity is `(tenant,eventId)`. Two rows sharing identity with **identical canonical payloads** are replays; same identity with differing payloads is a conflict, never two independent payments.

### 8.1. Source of 12 Messages

| Raw row | eventId | Product | Status | Currency | Amount | Interpretation |
| ---: | --- | --- | --- | --- | ---: | --- |
| 1 | E01 | A | PAID | USD | 100.00 | Unique, accepted |
| 2 | E02 | A | PAID | USD | 40.00 | Unique, accepted |
| 3 | E03 | B | PAID | USD | 50.00 | Unique, accepted |
| 4 | E04 | B | PENDING | USD | 90.00 | Unique, excluded (not PAID) |
| 5 | E05 | B | PAID | USD | 30.00 | Unique, accepted |
| 6 | E06 | C | PAID | USD | 20.00 | Unique, accepted |
| 7 | E07 | A | PAID | EUR | 60.00 | Unique, excluded (not USD) |
| 8 | E08 | C | PAID | USD | 10.00 | Unique, accepted |
| 9 | E09 | B | PAID | USD | 25.00 | Unique, accepted |
| 10 | E03 | B | PAID | USD | 50.00 | Replay E03 |
| 11 | E01 | A | PAID | USD | 100.00 | Replay E01 |
| 12 | E05 | B | PAID | USD | 30.00 | Replay E05 |

Product `B` has three valid payments: **E03, E05, and E09**. Sharing `productId` is not a duplicate-key error; all three must be summed **after deduplicating by `eventId`**.

### 8.2. Expected Results

| Metric | Value |
| --- | ---: |
| Raw source messages | 12 |
| Unique logical events | 9 |
| Exact replays | 3 |
| Accepted unique events (`PAID`, `USD`) | 7 |
| Filtered unique events (`PENDING`/`EUR`) | 2 |
| Output groups | 3 |
| Accepted total (`USD`) | 275.00 |

| (Day, productId, currency) | Accepted count | Sum USD |
| --- | ---: | ---: |
| (2026-11-28, A, USD) | 2 | 140.00 |
| (2026-11-28, B, USD) | 3 | 105.00 |
| (2026-11-28, C, USD) | 2 | 30.00 |
| **Total** | **7** | **275.00** |

Invariants:

\[
N_{\mathrm{raw}}=N_{\mathrm{unique}}+N_{\mathrm{replay}}=9+3=12,
\]

\[
N_{\mathrm{unique}}=N_{\mathrm{accepted}}+N_{\mathrm{filtered}}=7+2=9,
\]

\[
140.00+105.00+30.00=275.00\ \mathrm{USD}.
\]

**Do not add EUR into USD.** Do not recount `E01/E03/E05` on redelivery; and do not classify `E04` (`PENDING`) as a data error.

### 8.3. Why Retain All Unique Events Inside the Accumulator?

This example prioritizes **correctness and auditability**. State keeps a Map `EventKey -> Event`; the combiner merges by identity; only the finisher groups and sums. Thus replays landing in **different partial states** still produce only one contribution.

The trade-off is roughly \(O(U)\) memory, where `U` is unique event IDs. For huge datasets, use external dedup/inboxes/keyed state or an upstream-deduplicated source before running a lighter Collector. **Never sum partial totals and merge unique ID sets separately at the end**: two branches that already summed `E03` cannot undo the double count without contribution tracking or retractions.

## 9. Java 17: Implementing the Four-Part Collector

This self-contained code demonstrates all four functions. Save as `FourPartCollectorDemo.java`; runs on Java 17 with no external libraries. It tracks raw counts, unique `eventId`s, replays, filtered events, and accepted events, producing identical results across any branch split.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.LocalDate;
import java.util.*;
import java.util.stream.Collector;

public class FourPartCollectorDemo {
    enum Status { PAID, PENDING }

    record EventKey(String tenant, String eventId) {}

    record Event(
        EventKey key, LocalDate day, String product,
        Status status, String currency, BigDecimal amount
    ) {}

    record GroupKey(
        LocalDate day, String product, String currency
    ) implements Comparable<GroupKey> {
        public int compareTo(GroupKey other) {
            int d = day.compareTo(other.day);
            if (d != 0) return d;
            int p = product.compareTo(other.product);
            return p != 0
                ? p : currency.compareTo(other.currency);
        }
    }

    record Stats(BigDecimal sum, long count) {
        Stats plus(Stats right) {
            return new Stats(
                sum.add(right.sum),
                Math.addExact(count, right.count)
            );
        }
    }

    record Report(
        long raw, long unique, long replay,
        long accepted, long filtered,
        SortedMap<GroupKey, Stats> groups,
        BigDecimal total
    ) {
        Report {
            groups = Collections.unmodifiableSortedMap(
                new TreeMap<>(groups)
            );
        }
    }

    static final class State {
        long raw;
        final Map<EventKey, Event> events = new HashMap<>();

        void insert(Event e) {
            Event previous = events.putIfAbsent(
                e.key(), e
            );
            if (previous != null && !previous.equals(e)) {
                throw new IllegalStateException(
                    "CONFLICT_EVENT_ID: " + e.key()
                );
            }
        }

        // ACCUMULATOR
        void add(Event e) {
            Objects.requireNonNull(e);
            raw = Math.addExact(raw, 1L);
            insert(e);
        }

        // COMBINER: return merged left State.
        State combine(State right) {
            if (this == right) {
                throw new IllegalArgumentException(
                    "Shared State"
                );
            }
            raw = Math.addExact(raw, right.raw);
            right.events.values().forEach(this::insert);
            return this;
        }

        // FINISHER: aggregate after global dedup.
        Report finish() {
            SortedMap<GroupKey, Stats> groups =
                new TreeMap<>();
            long accepted = 0L;

            for (Event e : events.values()) {
                if (e.status() != Status.PAID
                        || !e.currency().equals("USD")) {
                    continue;
                }
                accepted = Math.addExact(accepted, 1L);
                groups.merge(
                    new GroupKey(
                        e.day(), e.product(), e.currency()
                    ),
                    new Stats(e.amount(), 1L),
                    Stats::plus
                );
            }

            BigDecimal total = groups.values().stream()
                .map(Stats::sum)
                .reduce(
                    new BigDecimal("0.00"),
                    BigDecimal::add
                );

            long unique = events.size();
            return new Report(
                raw, unique,
                Math.subtractExact(raw, unique),
                accepted,
                Math.subtractExact(unique, accepted),
                groups, total
            );
        }
    }

    static Collector<Event, State, Report> collector() {
        return Collector.of(
            State::new,       // SUPPLIER
            State::add,       // ACCUMULATOR
            State::combine,   // COMBINER
            State::finish     // FINISHER
        );
    }

    static Event e(
            String id, String product, Status status,
            String currency, String amount) {
        BigDecimal money = new BigDecimal(amount)
            .setScale(2, RoundingMode.UNNECESSARY);
        if (money.signum() <= 0) {
            throw new IllegalArgumentException(
                "Non-positive amount"
            );
        }

        return new Event(
            new EventKey(
                "SHOP", id.trim().toUpperCase(Locale.ROOT)
            ),
            LocalDate.parse("2026-11-28"),
            product.trim().toUpperCase(Locale.ROOT),
            status,
            currency.trim().toUpperCase(Locale.ROOT),
            money
        );
    }

    static List<Event> fixture() {
        return List.of(
            e("E01", "A", Status.PAID, "USD", "100.00"),
            e("E02", "A", Status.PAID, "USD", "40.00"),
            e("E03", "B", Status.PAID, "USD", "50.00"),
            e("E04", "B", Status.PENDING, "USD", "90.00"),
            e("E05", "B", Status.PAID, "USD", "30.00"),
            e("E06", "C", Status.PAID, "USD", "20.00"),
            e("E07", "A", Status.PAID, "EUR", "60.00"),
            e("E08", "C", Status.PAID, "USD", "10.00"),
            e("E09", "B", Status.PAID, "USD", "25.00"),
            e("E03", "B", Status.PAID, "USD", "50.00"),
            e("E01", "A", Status.PAID, "USD", "100.00"),
            e("E05", "B", Status.PAID, "USD", "30.00")
        );
    }

    static GroupKey key(String product) {
        return new GroupKey(
            LocalDate.parse("2026-11-28"),
            product, "USD"
        );
    }

    static void verify(Report r) {
        if (r.raw() != 12 || r.unique() != 9
                || r.replay() != 3 || r.accepted() != 7
                || r.filtered() != 2
                || r.groups().size() != 3
                || !new Stats(
                    new BigDecimal("140.00"), 2
                ).equals(r.groups().get(key("A")))
                || !new Stats(
                    new BigDecimal("105.00"), 3
                ).equals(r.groups().get(key("B")))
                || !new Stats(
                    new BigDecimal("30.00"), 2
                ).equals(r.groups().get(key("C")))
                || r.total().compareTo(
                    new BigDecimal("275.00")
                ) != 0) {
            throw new AssertionError(
                "Reconciliation failed"
            );
        }
    }

    static Report onShards(
            List<Event> input, int shards) {
        List<State> partials = new ArrayList<>();
        for (int i = 0; i < shards; i++) {
            partials.add(new State());
        }
        for (int i = 0; i < input.size(); i++) {
            partials.get(i % shards).add(input.get(i));
        }

        State merged = new State();
        for (State partial : partials) {
            merged.combine(partial);
        }
        return merged.finish();
    }

    public static void main(String[] args) {
        List<Event> source = fixture();

        Report sequential = source.stream()
            .collect(collector());
        Report parallel = source.parallelStream()
            .collect(collector());

        verify(sequential);
        verify(parallel);
        if (!sequential.equals(parallel)) {
            throw new AssertionError("Parallel differs");
        }

        List<Event> shuffled = new ArrayList<>(source);
        Collections.shuffle(shuffled, new Random(2026));

        for (int n : List.of(1, 2, 3, 4, 5)) {
            if (!sequential.equals(onShards(source, n))
                    || !sequential.equals(
                        onShards(shuffled, n)
                    )) {
                throw new AssertionError(
                    "Partition-dependent result"
                );
            }
        }

        // Same eventId, different amount: reject.
        List<Event> invalid = new ArrayList<>(source);
        invalid.add(
            e("E03", "B", Status.PAID, "USD", "51.00")
        );
        boolean accumulatorConflict = false;
        try {
            invalid.stream().collect(collector());
        } catch (IllegalStateException expected) {
            accumulatorConflict = true;
        }

        // Cross-shard conflict must be rejected too.
        State left = new State();
        State right = new State();
        left.add(
            e("E03", "B", Status.PAID, "USD", "50.00")
        );
        right.add(
            e("E03", "B", Status.PAID, "USD", "51.00")
        );
        boolean combinerConflict = false;
        try {
            left.combine(right);
        } catch (IllegalStateException expected) {
            combinerConflict = true;
        }

        boolean immutableReport = false;
        try {
            sequential.groups().clear();
        } catch (UnsupportedOperationException expected) {
            immutableReport = true;
        }
        if (!accumulatorConflict
                || !combinerConflict || !immutableReport) {
            throw new AssertionError("Guard failed");
        }

        System.out.println(
            "raw=" + sequential.raw()
            + " unique=" + sequential.unique()
            + " replays=" + sequential.replay()
        );
        System.out.println(
            "accepted=" + sequential.accepted()
            + " filtered=" + sequential.filtered()
        );
        sequential.groups().forEach((g, s) ->
            System.out.println(
                g.day() + "/" + g.product()
                + "/" + g.currency()
                + " sum=" + s.sum()
                + " count=" + s.count()
            )
        );
        System.out.println(
            "grandTotal=" + sequential.total()
        );
        System.out.println(
            "parallelEqualsSequential="
            + sequential.equals(parallel)
        );
        System.out.println("testedShards=1,2,3,4,5");
        System.out.println(
            "accumulatorConflictRejected="
            + accumulatorConflict
        );
        System.out.println(
            "combinerConflictRejected="
            + combinerConflict
        );
        System.out.println(
            "immutableReport=" + immutableReport
        );
    }
}
~~~

### 9.1. Expected Output

~~~text
raw=12 unique=9 replays=3
accepted=7 filtered=2
2026-11-28/A/USD sum=140.00 count=2
2026-11-28/B/USD sum=105.00 count=3
2026-11-28/C/USD sum=30.00 count=2
grandTotal=275.00
parallelEqualsSequential=true
testedShards=1,2,3,4,5
accumulatorConflictRejected=true
combinerConflictRejected=true
immutableReport=true
~~~

### 9.2. Why Not Sum Replays Across Individual Branches?

If an `eventId` appears in both branch A and branch B, each local state sees it as locally unique. Only after `combiner` do we know it is a cross-branch replay.

Hence:

\[
\mathrm{replays}=\mathrm{raw}-|\mathrm{globalUniqueEvents}|.
\]

Never sum local `replayCount`s assuming that captures cross-shard replays. In the demo, the finisher groups and sums money **only after merging all unique keys**. Summing partial sums early would let both branches add `50.00` for `E03`, producing wrong totals unless strong contribution tracking/retractions exist.

### 9.3. Why Is the Result Order-Independent?

`HashMap.values()` does not guarantee iteration order, yet inputs are already normalized to scale 2, `BigDecimal` addition performs no intermediate rounding, and `TreeMap` enforces deterministic key ordering. If you need to export event details in chronological order, build an explicit ordered list/comparator rather than relying on `HashMap` iteration order.

### 9.4. Limitations of This Example

This collector runs over a **finite collection inside one JVM**. It does not provide broker ACKs, state checkpoints, time windowing, external sink transactions, fencing, DLQs, or crash durability. The `eventId` Map memory grows with unique events; production needs a state store/inbox/external dedup or bounded scopes.

## 10. Common Design Mistakes Across the Four Functions

A broken Collector can still pass sequentially on three elements. Flaws typically surface only under load, different split trees, or duplicate deliveries.

| Component | Anti-Pattern | Consequence |
| --- | --- | --- |
| Supplier | Returning a mutable singleton `State` | Branches share state, races, double merges |
| Supplier | Initializing `count=1` or `total=100` | Non-empty identity; every split adds phantom data |
| Accumulator | Calling payment APIs or DB writes | Unprotected side effects on reruns/replays |
| Accumulator | Using `productId` to deduplicate payments | Drops independent events on the same product |
| Accumulator | Swallowing exceptions and dropping records | Silent data loss with no quarantine/decision |
| Combiner | Returning `left` without merging `right` | Drops records from other branches |
| Combiner | Merging `sum` while forgetting `count` | Monetary sum may match while counts fail |
| Combiner | Summing partial sums when replays span branches | Double-counts contributions |
| Combiner | Picking later record by worker completion order | Non-deterministic result |
| Finisher | Returning uncopied shared mutable Map | Consumers can mutate report |
| Finisher | Writing to sink and marking ACK | Lacks transactions/recovery protocol |
| Characteristics | Marking `HashMap` as `CONCURRENT` | Data races / corrupted state |
| Characteristics | Marking `IDENTITY_FINISH` when `R` differs from `A` | Skips transformation/freezing |
| Characteristics | Marking `UNORDERED` when source order matters | Output violates requirements |

### 10.1. Combiner Must Preserve All Meaningful Metadata

If state tracks `sum`, `count`, `min`, `max`, and `conflicts`, the combiner must merge **every meaningful component**. Extracting a `sum`-only report while discarding `count` or provenance is no longer equivalent to feeding all source events through the accumulator.

Define a single `State.mergeFrom()` method and reuse it in partial tests rather than maintaining two subtly diverging merge implementations.

### 10.2. Never Use Combiner Call Counts as Partition Counts

How often `combiner` runs depends on the framework's reduction strategy, element counts, parallelism, and splitting. One run can invoke it fewer or more times than threads. For Kafka partition metrics, shard counts, or dataset coverage, read **source metadata**, not an incremented counter inside `combiner`.

### 10.3. Finisher Must Never "Fix" Errors by Dropping Records

If two records share `EventKey` with differing amounts, the finisher must never silently pick one. That is an **identity conflict requiring explicit policy**—such as throwing `IllegalStateException` to block inconsistent reports.

In production, an exception may be replaced by a conflict side-output, provided state/finisher records source identity and reason, and the contract explicitly allows partial valid reports to succeed.

## 11. Collector.Characteristics: Promises to the Stream Framework

Beyond the four functions, a Collector exposes `Characteristics`. These are not independent "go faster" flags: each flag is **a semantic guarantee**.

| Characteristic | Meaning | When Safe to Declare |
| --- | --- | --- |
| `IDENTITY_FINISH` | Finisher is identity in type and value per contract | Result is container `A` itself, needing no conversion to `R` |
| `UNORDERED` | Collector need not preserve encounter order for equivalent results | Map/group reports where order carries no business meaning |
| `CONCURRENT` | Accumulator supports concurrent calls across threads on one container | State, nested values, and invariants are properly synchronized |

### 11.1. Why Does the Example Declare No Flags?

~~~java
return Collector.of(
    State::new,
    State::add,
    State::combine,
    State::finish
);
~~~

This is a **conservative** choice emphasizing the four components. `State` uses mutable `HashMap`, unsafe for concurrent mutation on one instance, so `CONCURRENT` must not be declared.

`A` is `State` and `R` is immutable `Report`, so `IDENTITY_FINISH` must not be declared. Business output is actually order-independent thanks to strict `eventId` dedup and `TreeMap`/grouped `BigDecimal`; you could consider `UNORDERED` **after proving all outputs are order-independent**, though the example leaves it off.

### 11.2. CONCURRENT Is More Than Just Using ConcurrentHashMap

~~~java
class BadState {
    final ConcurrentHashMap<String, Long> counts =
        new ConcurrentHashMap<>();
    long rawCount; // Still races on concurrent ++
}
~~~

Swapping `HashMap` for `ConcurrentHashMap` does not make every field in `State` thread-safe. If `rawCount++`, an inner `ArrayList`, or multi-field invariants lack synchronization, `CONCURRENT` is still broken.

Before declaring `CONCURRENT`, verify:

- Every shared mutable field updates safely.
- Multi-field updates uphold atomicity/invariants.
- Insert-if-absent dedup logic prevents two threads from both triggering effects.
- Finisher reads the container **only after** accumulation completes per contract.
- `UNORDERED` and source ordering align with concurrent accumulation.
- Entity-ordered operations will not break under concurrent unordered accumulation.

Non-`CONCURRENT` collectors can **still run in parallel**: the framework creates independent containers per branch and merges via `combiner`. That distinction is crucial.

### 11.3. IDENTITY_FINISH and the Three-Argument Overload

Example where accumulator is the final result:

~~~java
Collector<String, Set<String>, Set<String>> uniqueNames =
    Collector.of(
        HashSet::new,
        Set::add,
        (left, right) -> {
            left.addAll(right);
            return left;
        }
    );
~~~

This overload carries **identity finish**: the accumulated `Set` is returned directly. However, that Set is mutable per the supplier. When APIs require immutable Sets or sorted reports, use an explicit finisher and **omit** `IDENTITY_FINISH`.

### 11.4. UNORDERED Does Not Deduplicate

`UNORDERED` means encounter order does not affect the **Collector's result**. It does not make `eventId` unique, sort by `eventTime`, or make `BigDecimal.add` idempotent.

If you want "the first five transactions by offset," source order is part of the contract; a collector keeping an ordered list **must never** declare `UNORDERED`.

## 12. Using Built-In Collectors and Compositions When Appropriate

Not every task needs `Collector.of`. Many pipelines separate **normalize → validate → dedup → filter → aggregate** and use built-in collectors.

### 12.1. groupingBy + Downstream reducing

Once inputs **are guaranteed unique by `eventId`**:

~~~java
Map<String, BigDecimal> byProduct =
    deduplicatedPayments.stream()
        .filter(p -> p.status() == Status.PAID)
        .filter(p -> p.currency().equals("USD"))
        .collect(Collectors.groupingBy(
            Payment::product,
            Collectors.mapping(
                Payment::amount,
                Collectors.reducing(
                    new BigDecimal("0.00"),
                    BigDecimal::add
                )
            )
        ));
~~~

This standalone pattern assumes a `Payment` model normalized in its own pipeline (not the class inside `FourPartCollectorDemo`). It is valid only after deduplication or when the source guarantees one logical event occurrence.

### 12.2. CollectingAndThen for Immutable Outputs

~~~java
Collector<String, ?, Set<String>> immutableSet =
    Collectors.collectingAndThen(
        Collectors.toSet(),
        Set::copyOf
    );
~~~

`collectingAndThen` attaches a finisher to an existing collector. When you only need to freeze a mutable result into an immutable one, it is simpler than implementing all four functions manually.

### 12.3. Filtering, mapping, flatMapping, and teeing

Composable downstream collectors include:

- `mapping`: extract/transform fields prior to inner accumulation.
- `filtering`: filter elements within a group before the downstream collector; differs completely from pre-grouping stream `filter` on empty-group retention.
- `flatMapping`: expand each element into zero or more child elements before collecting.
- `teeing`: feed two collectors and merge their two results.
- `summarizingLong`, `counting`, `reducing`: standard aggregations.

Still, `teeing` two summaries does not fix cross-shard replays if both summaries counted the same logical event twice prior to dedup.

### 12.4. When Is a Custom Collector Worth It?

When outputs bind **multiple invariants to one identity state** (raw/unique/replay/conflict, grouped totals, immutable report), a `Collector.of` with clear `State` and unit tests can be far easier to audit than deeply nested collector chains.

Conversely, never write a custom collector merely to replace `Collectors.counting()` when built-in tools already fit.

## 13. Associativity, BigDecimal, and Avoiding Average-of-Averages

The combiner must implement a stable merge over state.

### 13.1. Sum and Count

Given two states:

\[
S_1=(\mathrm{sum}_1,\mathrm{count}_1),\quad
S_2=(\mathrm{sum}_2,\mathrm{count}_2),
\]

merging yields:

\[
S_1\oplus S_2=
(\mathrm{sum}_1+\mathrm{sum}_2,\mathrm{count}_1+\mathrm{count}_2).
\]

This has identity `(0,0)`, is associative on non-overflowing domains, and avoids intermediate rounding. With `BigDecimal` money under pinned currency/scale, results are far more trustworthy than `double` sums.

### 13.2. Never Merge Averages by Averaging Averages

Branch A has values `10, 20` (`average=15, count=2`). Branch B has `90` (`average=90, count=1`).

Averaging 15 and 90 yields `52.5`, while the true average of all three values is:

\[
(10+20+90)/3=40.
\]

A proper Collector stores `(sum,count)` inside `A` and divides once in `finisher` per rounding rules. Never round per-shard averages and unweighted-average them.

### 13.3. Addition Is Not Idempotent

For payment `E03=50`:

\[
50+50=100\neq50.
\]

Thus summing money still **fails** when events replay. Dedup by `EventKey` is a separate responsibility from `sum`; associativity/commutativity of addition does not grant idempotency.

### 13.4. Integers, Overflow, and Empty Values

`count += other.count` can overflow `long` on huge datasets. `Math.addExact` fails explicitly instead of wrapping negatively. Likewise, specify behavior for nulls, invalid amounts, negative contributions, returns/refunds, and distinct currencies.

A `Refund` with a negative amount **may be valid in another problem**, whereas this lesson's demo accepts only positive values to keep the fixture simple. Never enforce positive-only rules blindly across all payment systems.

### 13.5. Determinism Under Parallelism

A parallel collector traverses elements in unspecified order. If an accumulator stores a mutable list and the finisher picks "whichever came first," results shift with merge trees. When selecting latest state, rely on authoritative versions and explicit tie-breakers rather than callback arrival timing.

## 14. Collector Concurrency Does Not Equal Pipeline Exactly-Once

A non-`CONCURRENT` Collector runs fine with `parallelStream()` because containers are partitioned. Still, all execution happens inside one JVM over **in-memory source data**.

~~~text
Parallel Stream:
  List snapshot -> partial states -> combiner -> Report

Distributed processing:
  Source + offsets -> partitions + ownership
  -> keyed state + checkpoints -> external sinks
  -> publication/ack with recovery protocol
~~~

Correct outputs across restarts additionally require:

- Stable source position for every message.
- Stable logical `eventId` or operation key.
- Durable/incremental dedup state, not solely an in-RAM Map.
- Checkpoints aligned with input progress and output writes.
- Idempotent sinks/upserts/outboxes or properly scoped transactions.
- Retries/quarantine for errors with reasons and recovery.
- Epoch/lease/fencing when an old worker loses ownership.
- Output snapshots/revisions, validation, and atomic publication for official reports.

**A Collector computing right results on one snapshot does not prove end-to-end exactly-once.** After a crash and source redelivery, a consumer lacking an inbox/idempotent sink can still emit two business effects even though each Collector run produced an accurate internal report.

## 15. Batch: Separating Read, Collect, Validate, and Publish

A batch pipeline may read CSV chunks, normalize, and collect:

~~~mermaid
flowchart TD
    I["Immutable file snapshot + checksum"] --> P["Parse + validate rows"]
    P --> D["Canonical events + identity"]
    D --> A["Chunk-local Collector states"]
    A --> C["Combiner across chunks"]
    C --> F["Finisher -> immutable Report"]
    F --> V["Check raw/unique/filtered/group totals"]
    V --> G{"Quality gate pass?"}
    G -- "Yes" --> O["Publish versioned output"]
    G -- "No" --> Q["Keep staging / quarantine / fail"]
~~~

Conditions to specify:

1. **Snapshot lock:** files are completely written with stable names, checksums, and row counts.
2. **Parse before accumulate:** schema errors never vanish silently mid-stream.
3. **Replay protocol:** re-running a chunk never appends duplicate logical outputs.
4. **Dedup scope:** an `eventId` can appear in two chunks, so combiners must handle cross-chunk duplicates.
5. **Computation memory:** keeping a Map of all unique IDs can exceed RAM on huge files.
6. **Validation:** reconcile counts, replays, and per-group keys—not merely `grandTotal`.
7. **Publication:** never publish a partial report labeled `FULL` while a required chunk remains unsafe/unfinished.

### 15.1. What If Chunk C1 Fails While C2 Finishes?

~~~text
C0: committed, state valid
C1: failed before durable decision
C2: committed, state valid
C3: pending
~~~

Never treat `maxProcessedChunk=C2` as a safe frontier skipping `C1`. You can reuse durably persisted partials sharing snapshot, `algorithmVersion`, and checksum, yet must wait for all required chunks before global merging/publishing per contract.

### 15.2. Streaming a Large File Is Not Solved by `parallelStream` Alone

`parallelStream()` speeds up in-RAM CPU work, yet provides neither external sorting, disk spill, backpressure, nor checkpoints. Across millions of `EventKey`s, the Map inside the Collector consumes \(O(U)\) RAM. When budgets are exceeded, use chunking, external keyed state, databases, or distributed engines.

### 15.3. Separating Data Errors from Engine Errors

If the same `EventKey` carries two differing payloads, the strict demo throws a conflict; production batches may route to a conflict side-output for investigation. If a database or queue becomes unavailable, that is a transient dependency failure—never dump all valid records into a data-invalid quarantine. Define in the contract which errors allow partial reports.

## 16. Streaming: Keyed State, Windows, and Updating Results

The Java Stream API normally collects a **finite** stream. An unbounded event stream must never call `collect` retaining every `EventKey` forever while waiting for a return value.

A streaming engine maintains state by:

- **Business key:** tenant, `productId`, `eventId`, or `orderId`.
- **Window key:** event-time window, timezone, key, and allowed lateness.
- **Version/revision:** handling corrections, retractions, or source updates.
- **Source progress:** per-partition offsets for checkpoint/restore.
- **Replay/dedup horizon:** how long event identities must remain retained to block double-effects.

### 16.1. How Do Micro-Batches Use Collectors?

Each finite micro-batch can collect into a `Report` and update a materialized view **by revision**. Yet if `E03` arrives in batch 1 and replays in batch 2, batch 2's Collector **does not know** `E03` was already applied. You need durable cross-batch dedup state or an idempotent sink.

~~~text
Micro-batch 1: E01, E02, E03 -> partial Report
Micro-batch 2: E03 replay, E05 -> partial Report

Summing both Report totals directly -> E03 counted twice.
~~~

Never sum already-finalized Reports as independent contributions when event sets can overlap.

### 16.2. Out-of-Order Event Times

A payment with `eventTime=09:03` can arrive after `09:07`. If window `[09:00,09:05)` already emitted provisional `60.00`, the engine may need to update it to `110.00` or emit a correction within allowed lateness.

A Collector over a `List` does not create watermarks. For accurate contracted windows, implement late-event handling, timer/state cleanup, and output revisions. Never treat the max `eventTime` of the current batch as proof that no older events can arrive.

### 16.3. State TTL and the Replay Trap

If dedup state expires too early after a window closes, replaying `E03` looks like a brand-new payment. Retention TTLs for window state, dedup identities, quarantine records, and output revisions need not be identical; set them according to replay horizons and correction SLAs.

### 16.4. Backpressure and Publication Latency

A collector retaining too many `EventKey`s increases heap/GC pressure, slowing downstream and backing up upstream queues. Enforce bounded ingestion, partitioning, policy-driven state eviction, pressure metrics, and persisted state fallbacks. Backpressure protects resources; it **never replaces dedup rules or combiners**.

## 17. Distributed Processing: Collectors Do Not Replace Checkpoint and Publication Protocols

When a `DATA_PROCESSING` pipeline spans nodes, each worker accumulates local state much like an accumulator. A coordinator or downstream stage applies combiner-like rules to merge partials. However, a Java Collector **knows nothing about networks, leases, transactions, source offsets, or durable checkpoints**.

~~~mermaid
flowchart TD
    I["Snapshot / source partitions"] --> W1["Worker A: partial state"]
    I --> W2["Worker B: partial state"]
    I --> W3["Worker C: partial state"]
    W1 --> S1["Durable partial + logical taskKey"]
    W2 --> S2["Durable partial + logical taskKey"]
    W3 --> S3["Durable partial + logical taskKey"]
    S1 --> G["Validate & combine partials"]
    S2 --> G
    S3 --> G
    G --> F["Finisher -> immutable Report"]
    F --> P["Publish after completeness barrier"]
~~~

### 17.1. Preventing Partial Duplication on Task Retry

Logical task `T` runs attempt `A1`, loses its ACK, and runs `A2`. If both emit `sum=100` and the coordinator adds them to `200`, the result is wrong—even though the combiner performed valid addition on **the two objects it received**.

Use stable identities:

~~~text
datasetScope      = daily-revenue/2026-11-28/USD
inputSnapshotId   = S42
algorithmVersion  = revenue-v3
logicalTaskKey    = partition-0-range-100-199
attempts          = A1, A2
acceptedPartial   = exactly one valid result per logical taskKey
~~~

Even after picking one partial per task, verify that logical tasks **have no overlapping `eventId`s** or run global dedup equivalent to `State.mergeFrom`.

### 17.2. Shuffling by Identity and Hot Keys

Shuffling all records sharing `EventKey` to one keyed owner allows deduplicating at the owner before aggregating by `productId`. When changing hashing/partition counts or merging multiple sources, carefully migrate/restore state so one `eventId` never lands in two independent states.

Hot keys cause queue backlogs, memory bloat, and giant checkpoints; mitigate via business-key splitting, partial aggregation with valid merge laws, bounded queues, and backpressure. Never drop duplicate checks to boost throughput.

### 17.3. Rebalance, Epochs, and Fencing

~~~mermaid
sequenceDiagram
    participant C as Coordinator
    participant A as Worker A epoch7
    participant B as Worker B epoch8
    participant S as State/output store
    A->>C: Lease expired
    C->>B: Assign logical task epoch8
    B->>S: Put partial with taskKey/revision
    S-->>B: Durable confirmation
    A->>S: Late write epoch7
    S-->>A: Reject stale epoch or idempotent duplicate
    B->>C: Task completed
~~~

Both A and B can compute valid Reports; only **fencing at the target store** stops a stale worker from overwriting a newer revision. `synchronized` inside one JVM never replaces atomic conditional writes/transactions at a distributed sink.

### 17.4. Source Progress Is Its Own State

~~~text
Partition P0:
  offset 100 -> COMMITTED, durable
  offset 101 -> COMMITTED, durable
  offset 102 -> RETRY_DEFERRED, no durable handoff
  offset 103 -> COMMITTED, durable

safeNextOffset(P0) = 102
~~~

Having invoked the accumulator on offset 103 does not permit ACKing past offset 102. If offset 102 moves safely to a durable retry queue under a sound protocol, source progress can advance—yet offset 102's business status remains pending, not `SUCCESS`.

### 17.5. Publishing Multi-Shard Reports

Publish a report only once all required shards produce valid outputs, input/reference/algorithm versions align, counts/sums reconcile, and manifests are complete. Stage candidate revisions first, then flip the active pointer via transaction/CAS after quality gates PASS.

Never mark an incomplete partial report as `FULL` while a shard failed. On reruns, never append `grandTotal=275.00` as new revenue; it is **a recomputed result for the same scope**, not a new payment event.

## 18. Reconciliation, Monitoring, and Component-Level Testing

A custom Collector can pass sequential `stream()` tests while failing `parallelStream()`, because combiners may never run on sequential paths. Test **all four functions and associativity** explicitly.

### 18.1. Fixture Invariants

\[
N_{\mathrm{raw}}=12,\quad N_{\mathrm{unique}}=9,\quad
N_{\mathrm{replay}}=3,\quad 12=9+3.
\]

\[
N_{\mathrm{accepted}}=7,\quad
N_{\mathrm{filtered}}=2,\quad 9=7+2.
\]

\[
\mathrm{count}_A+\mathrm{count}_B+\mathrm{count}_C
=2+3+2=7.
\]

\[
T_A+T_B+T_C=140.00+105.00+30.00=275.00\ \mathrm{USD}.
\]

Never check only `grandTotal`: group B high by 10 and group A low by 10 still produces the exact same grand total.

### 18.2. Meaningful Metrics

| Metric | Meaning | Pitfall to Avoid |
| --- | --- | --- |
| `raw_source_messages_total` | Received source records | Does not equal unique events |
| `unique_event_keys_total` | Distinct `EventKey`s in scope | Requires canonicalization |
| `exact_replays_total` | Duplicates with matching payloads | Counted across full scope, not locally |
| `same_event_conflicts_total` | Same `EventKey`, differing payload | Never resolve with last-write-wins |
| `accepted_events_total` | Unique `PAID`/`USD` events | Excludes replays |
| `filtered_events_total{reason}` | `PENDING`/`EUR` per policy | Keep `reason` label low-cardinality |
| `report_group_count` | Number of group keys | Does not indicate input event count |
| `report_group_sum/count` | Per-product/day/currency metrics | Pin scale and units |
| `collector_state_bytes` | Map/resource footprint | Detects memory pressure |
| `collector_combiner_calls` | Performance diagnostic | Does not equal source partition count |
| `collector_supplier_calls` | Split diagnostic | Not task attempt count |
| `merge_conflicts_total` | Mismatches caught during merges | Requires audit/provenance |
| `checkpoint_failures_total` | State/progress commit failures | Never ACK early |
| `output_revision_committed_total` | Completed publications | Never multiply business amounts |

Never place unbounded `eventId`s or raw payloads into metric labels. Store conflict details with source identity, payload hash, and `ruleVersion` in properly access-controlled audit logs.

### 18.3. Technical Test Matrix

| Case | Input or Execution | Expected Result |
| --- | --- | --- |
| Empty stream | Zero events | Zero report, zero groups |
| Single event | `E01` | One unique, one accepted |
| Two payments on same product | `E01, E02` | Both summed under `A` |
| Same-branch replay | `E03` twice | One unique, one replay |
| Cross-branch replay | `E03` in A and B | One contribution after combine |
| Conflict in accumulator | `E03` amounts 50 and 51 | Rejected |
| Conflict in combiner | Two partials for `E03` differing amounts | Rejected |
| Same ID, different status | `E03` `PAID`/`PENDING` | Conflict |
| Same ID, different currency | `E03` `USD`/`EUR` | Conflict |
| Same ID, different product | `E03` `B`/`C` | Conflict |
| Canonical amount `50.0/50.00` | Scaled to 2 before collect | Equal payloads after normalization |
| Amount `50.005` | `setScale(2, UNNECESSARY)` | Invalid, never rounded silently |
| Unique `PENDING` | `E04` | Filtered, not treated as poison |
| Unique `EUR` | `E07` | Filtered, never summed into USD |
| Shared singleton supplier | Two branches share `A` | Test catches independence violation |
| Combiner drops `right` | Two states with distinct events | Conservation check fails |
| Combiner forgets `rawCount` | Two partials | Wrong replay count |
| Finisher before global dedup | `E03` in two branches | Double count detected |
| Finisher returns mutable Map | Mutate post-collect | Blocked by immutable report |
| Wrong `IDENTITY_FINISH` | `A` is `State`, `R` is `Report` | Flag omitted |
| Wrong `CONCURRENT` | Unprotected `HashMap`/raw counter | Flag omitted |
| Parallel ordered stream | Same fixture | Matches sequential `Report` |
| Varying shard counts | `1, 2, 3, 4, 5` | Matches baseline |
| Shuffled input | Fixed seed | Same mappings/counts |
| Empty shard | Fresh supplier merged | Adds no phantom records |
| Identity merge left/right | Merge empty `State` | Equivalent state |
| `TreeMap` output | `A/B/C` | Deterministic key order |
| Rerun same snapshot | 12 messages | No new logical events added |
| Retry same `taskKey` | Two attempts | One accepted partial |
| Lost sink ACK | Effect already committed | Idempotent retry |
| Deferred offset mid-range | `Offset102` pending | Frontier stops at `102` |
| Stale worker post-rebalance | Old epoch | Sink rejects |
| Late event in window | Earlier `EventTime` | Correction/lateness policy |
| Missing required shard | Partial report | Never published as `FULL` |

### 18.4. Property-Based Testing for Combiners

Build three partial states `A, B, C` from a snapshot-pinned input:

\[
(A\oplus B)\oplus C \equiv A\oplus(B\oplus C).
\]

With empty state `E`:

\[
A\oplus E\equiv A.
\]

Vary partition splits, event replays, and input ordering; compare `Report`s by group keys, amounts, counts, and metadata. On inputs with identical `EventKey` and differing payloads, every merge tree must **raise a conflict** rather than picking one winner based on execution schedule.

When using randomized tests, log the seed, `snapshotId`, and `algorithmVersion` to reproduce failures.

### 18.5. Fault Injection

Inject failures sequentially:

1. After `supplier` before the first `accumulator`.
2. Mid-way through accumulating records.
3. After partials finish, before `combine`.
4. When `combiner` encounters a duplicate conflict.
5. After `combine`, before `finisher`.
6. After `finisher`, before sink write.
7. After sink `COMMIT`, before source `ACK`.
8. During consumer rebalance or worker lease loss.
9. When one shard is not durable while later shards finished.
10. After publication pointer `COMMIT`, before notifications/cache refresh.

**PASS** means final data remains accurate for the scope with zero duplicated business effects and safe source progress. Re-running the Collector accurately is necessary yet **insufficient** to prove end-to-end recovery.

## 19. Hands-On Practice: From Simple Collectors to Multi-Branch Pipelines

### Exercise 1 — Counting Records with Four Functions

Build `Collector<T,CountState,Long>` where `State` holds `count`, `supplier` starts at 0, `accumulator` increments by 1, `combiner` sums counts, and `finisher` returns `Long`.

**Pass criteria:** empty stream yields 0; with 1,000 records, sequential and parallel both yield 1,000; no singleton state.

### Exercise 2 — Exact Monetary Sum

Create a Collector summing `BigDecimal` over verified single-currency, uniform-scale records, merging partial sums and returning an immutable summary.

**Pass criteria:** `[10.00,20.00,30.00]` returns `60.00`; never mixes EUR with USD and never uses floating-point.

### Exercise 3 — Intentionally Breaking the Combiner

Write a combiner returning `left` without merging `right`. Run sequentially, in parallel, and invoke the combiner directly on two distinct populated states.

**Pass criteria:** demonstrate why sequential tests can miss the bug while partial merge tests catch dropped contributions.

### Exercise 4 — Running the Java 17 Program

Run `FourPartCollectorDemo` on the 12-message fixture.

**Pass criteria:** `raw=12, unique=9, replay=3, accepted=7, filtered=2, total=275.00 USD`, and A/B/C match expected sums/counts.

### Exercise 5 — Splitting a Replay Across Two Partials

Use `onShards(source,2)` and reorder input so `E03` and its replay land in separate branches.

**Pass criteria:** `E03`'s `50.00` counts once, global replay count is right, and `Report` is unchanged.

### Exercise 6 — Same EventKey with Differing Payloads

Add `E03` with `amount=51.00`; then test `E03` with `status=PENDING` or `product=C`. Verify conflicts are caught in both accumulator and combiner.

**Pass criteria:** no first/last-wins, no silent ignoring to emit a seemingly valid total.

### Exercise 7 — Proving Identity and Associativity

Create three states `A, B, C`, merge in two tree orders, and merge with an empty `State`.

**Pass criteria:** `Report` matches sequential run on event IDs, groups, counts, and amounts, independent of merge tree.

### Exercise 8 — Defending Against Mutable Outputs

Attempt `report.groups().clear()`, then construct a variant keeping a reference to a mutable Map and mutating it post-collect.

**Pass criteria:** distinguish an immutable snapshot from returning a direct backing reference; understand shallow copies and nested mutable objects.

### Exercise 9 — Spotting Unsafe Characteristics

Examine a Collector using `HashMap`, a plain counter, and a mutable `List`. Evaluate whether `CONCURRENT` is legal; add a finisher converting `State` to `Report`.

**Pass criteria:** never misdeclare `CONCURRENT`/`IDENTITY_FINISH`; understand `parallelStream()` does not require `CONCURRENT`.

### Exercise 10 — Comparing Custom Collectors vs. Built-In Collectors

Assume upstream already durably deduplicated by `eventId`. Replace the custom Collector with `groupingBy`, `mapping`, `reducing`, and `collectingAndThen`.

**Pass criteria:** sums/counts match the fixture with clean code, without assuming `groupingBy` deduplicates events itself.

### Exercise 11 — Averaging via Sum and Count

Split `[10,20,90]` into `[10,20]` and `[90]`; build a Collector storing `(sum,count)` whose finisher computes mean with explicit rounding.

**Pass criteria:** mean is `40`, not `52.5` from averaging averages.

### Exercise 12 — Cross-Micro-Batch Replays

Micro-batch 1 has `E01,E03`; micro-batch 2 has `E03` replay and `E05`. Run the Collector per batch and design external state preventing double counting.

**Pass criteria:** explain why two separate Reports cannot be summed blindly, and why external state must track `EventKey` across batches.

### Exercise 13 — Failure States and Recovery

Simulate a sink committing `E01` while losing its ACK, causing source redelivery of `E01`. Design an inbox/idempotent sink or outbox to stop duplicate business effects.

**Pass criteria:** distinguish Collector computation from source ACKs while keeping the source frontier safe.

### Exercise 14 — Distributed Execution and Logical Task Keys

Three workers compute per-shard partials; one task emits two outputs due to retry. Design a coordinator picking one valid partial per `logicalTaskKey`, then validating, merging, and publishing.

**Pass criteria:** two attempts are never counted as two contributions; snapshot/version/manifest and completeness barriers are enforced.

### Exercise 15 — Scaling Up

Generate 100,000 messages with a fixed seed, inject duplicates and cross-shard conflicts, and measure memory, GC, and throughput. Propose external dedup state/partitioning strategies when `Map<EventKey,Event>` outgrows RAM.

**Pass criteria:** enforce resource limits, backpressure, and reproducibility without sacrificing business correctness for RAM savings.

## 20. Design Checklist for supplier, accumulator, combiner, and finisher

- [ ] Clearly defined `T` (input), `A` (state), and `R` (result), noting which is mutable.
- [ ] Defined input grain, business identity, output grain, and data scope.
- [ ] Considered built-in `Collectors` before writing `Collector.of`.
- [ ] `supplier` allocates an independent empty container on every invocation.
- [ ] `supplier` never returns a shared mutable singleton `State`.
- [ ] `supplier` never initializes phantom money or records breaking the identity element.
- [ ] `accumulator` updates state accurately per input semantics.
- [ ] Distinguished source deliveries/replays from logical `eventId`s.
- [ ] Avoided deduplicating independent payments by `productId`.
- [ ] Raised conflicts or applied version policy when identical `EventKey`s carry differing canonical payloads.
- [ ] Routed invalid inputs with reasons/quarantine instead of silently dropping in broad catch blocks.
- [ ] Avoided executing external payment effects or committing offsets inside `accumulator`.
- [ ] `combiner` preserves both `left` and `right`: event identities, sums, counts, and metadata.
- [ ] `combiner` handles duplicates appearing across **two** partial states.
- [ ] Avoided summing local replay counts while ignoring cross-shard duplicates.
- [ ] Preserved a valid empty identity container for merges.
- [ ] Verified associative merging across valid inputs.
- [ ] Avoided relying on arrival order or worker completion order for authoritative state.
- [ ] Avoided treating `HashMap` iteration order as business event order.
- [ ] When `SUM` merges values, deduplicated upfront or implemented contribution tracking/retractions.
- [ ] Used `BigDecimal` or integer minor units with consistent currency, scale, and rounding.
- [ ] Computed averages from `(sum,count)` rather than averaging averages.
- [ ] Bounded counts and considered `Math.addExact` to catch overflow.
- [ ] `finisher` validates invariants and ensures complete group keys.
- [ ] `finisher` returns immutable copies when downstream expects output snapshots.
- [ ] Avoided exposing nested mutable `Map`/`List`s in the report.
- [ ] Never declared `IDENTITY_FINISH` when `finisher` converts `A` to a different `R`.
- [ ] Never declared `CONCURRENT` with any unsafe shared mutable state.
- [ ] Understood that non-`CONCURRENT` Collectors still run safely with `parallelStream`.
- [ ] Declared `UNORDERED` only when results are truly independent of encounter order.
- [ ] Never used `supplier`/`combiner` invocation counts as source partition or business counts.
- [ ] Tested sequential, parallel, and manual combiner merges.
- [ ] Tested empty inputs, singletons, all-filtered sets, replays, and conflicts.
- [ ] Reordered inputs, varied shard counts/merge trees, and verified identical results.
- [ ] Reconciled `raw = unique + replays` and `unique = accepted + filtered`.
- [ ] Reconciled per-group sums/counts rather than only `grandTotal`.
- [ ] For batch, pinned snapshots, checksums, `ruleVersion`, and chunk identities.
- [ ] Blocked publishing `FULL` reports while any required chunk remains incomplete.
- [ ] For streaming, maintained keyed dedup state across micro-batches and late-event policies.
- [ ] Matched dedup identity retention to the replay horizon.
- [ ] For distributed tasks, separated `logicalTaskKey` from `attemptId`.
- [ ] Designed checkpoints, safe source progress, and idempotent/transactional sinks.
- [ ] Enforced leases/epochs/fencing so stale workers cannot late-publish.
- [ ] Implemented bounded queues, backpressure, state-byte monitoring, and hot-key controls.
- [ ] Fault-injected sink commits, source ACKs, checkpoints, and publications.
- [ ] Stored manifests/lineage for output revisions, scopes, and algorithm versions.
- [ ] On reruns, ensured recomputed `Report`s are never treated as new business events.

**Core takeaway:** A correct `Collector<T,A,R>` does more than simply run `stream().collect(...)`. It requires a **`supplier` allocating independent state, an `accumulator` folding elements per contract, a `combiner` merging states with a valid algebra, and a `finisher` returning a complete, verifiable result**. Java Collections and the Stream API provide computation building blocks for batch and parallel workloads; when scaling to streaming or distributed systems, add **durable dedup state, checkpoints, fencing, backpressure, and output publication protocols** so data is never lost or double-counted across replays and failures.
