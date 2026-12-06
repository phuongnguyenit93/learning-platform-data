# Aggregating with reduce and Associativity Laws

## 1. Why Can a `reduce` That Runs Correctly Sequentially Fail in Parallel?

In the **DATA_PROCESSING** module, Java Collections and the Stream API are used to normalize, filter, transform, group, join, and aggregate data. In batch workloads, aggregations may run over a finite list; in streaming or distributed processing, results are often computed **partially** and merged afterward. `Stream.reduce` is a foundational operation for understanding all three scenarios.

Consider an example:

~~~java
List<Integer> values = List.of(10, 20, 30);
int sum = values.stream().reduce(0, Integer::sum);
System.out.println(sum); // 60
~~~

Switching to `parallelStream()` still yields 60 **because integer addition within a non-overflowing range** has neutral element `0` and associativity:

\[
(a+b)+c=a+(b+c),\qquad 0+a=a+0=a.
\]

Now change it to subtraction:

~~~java
int result = values.parallelStream()
        .reduce(0, (a, b) -> a - b);
~~~

This is no longer a valid merge for "start from 0 and subtract each element in turn", because:

\[
(10-20)-30=-40,\quad 10-(20-30)=0.
\]

**Subtraction is not associative.** Different partitions and different merge trees can produce different results. Even if sequential execution produces a seemingly plausible answer, using `reduce` as a decomposable aggregation here is already wrong by design.

**Goal of this lesson:** write `reduce` operations that are **algebraically and semantically sound**, especially when encounter order, parallelism, sharding, batch size, retries, time windows, or merge trees change. We distinguish *associativity* from *commutativity*, *identity* elements, accumulators/combiners, *purity*, and numeric limits.

## 2. Model: From a Sequence of Data to One Aggregated Value

`reduce` can be viewed as combining many elements into **a single result** through a combining rule. For total amount, the rule is addition; for order count, incrementing a counter; for maximum, picking the larger value; for `(sum, count)` state, component-wise addition.

~~~mermaid
flowchart TD
    A["Validated and filtered input"] --> B["Split elements into segments"]
    B --> C["Reduce segment P0 -> partial0"]
    B --> D["Reduce segment P1 -> partial1"]
    B --> E["Reduce segment P2 -> partial2"]
    C --> F["Combine partials"]
    D --> F
    E --> F
    F --> G["Verify identity, coverage, sum/count"]
    G --> H["Versioned / committed result"]
~~~

The diagram illustrates the *capability* to decompose, not a claim that the Java Stream API creates exactly three segments or a specific merge tree. Java may split tasks and combine partials differently; in distributed systems, the coordinator/engine may pick another merge order. **The combining rule must hold under every parenthesization allowed by the problem's semantics.**

### 2.1. Core Mathematical Conditions

Given a combining operation `⊕` and neutral value `e`, the essential conditions are:

**Associativity:**

\[
(x\oplus y)\oplus z = x\oplus(y\oplus z).
\]

**Identity element:**

\[
e\oplus x = x,\qquad x\oplus e=x.
\]

A set equipped with an associative operation and an identity element is often called a **monoid**. You do not need the terminology to write Java, but it is a useful model for checking `reduce`.

**Commutativity** is a distinct property:

\[
x\oplus y=y\oplus x.
\]

Commutativity is **not mandatory for every ordered reduction**. For example, string concatenation is associative but non-commutative: `"AB" + "C" = "ABC"`, whereas `"C" + "AB" = "CAB"`. If the source has an encounter order and reduction preserves order, string concatenation has valid semantics; if order is lost or partials are mixed out of order, the result can change.

### 2.2. Aggregating Across Input Type vs. State Type

If the input elements are `Order`s while the result is `Totals(sum, count)`, we need:

\[
accumulate(Totals,Order)\to Totals
\]

and:

\[
combine(Totals,Totals)\to Totals.
\]

They have **different types and roles**. A correct partial-merging rule must align with how the accumulator converts an element into state. This is the core of the three-argument overload of `reduce`.

## 3. Three Forms of `Stream.reduce` in Java 17

Java 17 provides three overloads:

| Form | Conceptual signature | When to use |
| --- | --- | --- |
| No identity | `Optional<T> reduce(BinaryOperator<T> accumulator)` | When no "default" value fits or empty streams must be distinguished |
| With identity, same type | `T reduce(T identity, BinaryOperator<T> accumulator)` | Input and output are both `T`; a valid neutral value exists |
| Different result type | `<U> U reduce(U identity, BiFunction<U,? super T,U> accumulator, BinaryOperator<U> combiner)` | Input `T`, state `U`; requires combining partial states |

In all three forms, the operation must honor the reduction contract: **associative** and **non-interfering** (do not mutate the source data); for parallel execution, every lambda/expression must avoid shared mutable state and not depend on execution order beyond source guarantees.

### 3.1. `reduce(BinaryOperator<T>)`: Result May Be Empty

~~~java
Optional<Long> maximum = List.of(12L, 7L, 25L)
        .stream()
        .reduce(Long::max);

System.out.println(maximum.orElseThrow()); // 25
~~~

If the stream is empty:

~~~java
Optional<Long> emptyMax = Stream.<Long>empty()
        .reduce(Long::max);
System.out.println(emptyMax.isEmpty()); // true
~~~

For maximum, `Optional.empty()` distinguishes **no records** from a genuine maximum of `0` or `Long.MIN_VALUE`. If the business allows empty data, handle `Optional` explicitly rather than silently forcing every empty stream to `0` without a contract.

**Note on null:** A reduction must not return `null` from the accumulator; when a no-identity reduction produces `null`, it can trigger a `NullPointerException` per API contract. Choose meaningful types/value objects instead of `null` as an empty signal.

### 3.2. `reduce(identity, accumulator)`: Same Input and Output Type

~~~java
long total = Stream.of(100L, 200L, 300L)
        .reduce(0L, Math::addExact);

long product = Stream.of(2L, 3L, 4L)
        .reduce(1L, (a, b) -> Math.multiplyExact(a, b));
~~~

`0` is the identity for addition, and `1` is the identity for multiplication. **Never use identity = 1 for sum** or identity = 0 for product if you want standard sums/products.

When the stream is empty, this overload returns **identity**:

~~~java
long emptySum = Stream.<Long>empty()
        .reduce(0L, Long::sum); // 0
~~~

That is valid if `sum(empty) = 0` under your contract. For average, `count = 0` makes the average **undefined**, even though `sum = 0` is a valid identity.

### 3.3. `reduce(identity, accumulator, combiner)`: Different Types

~~~java
record Totals(long sum, long count) {
    Totals plus(Totals other) {
        return new Totals(
                Math.addExact(sum, other.sum),
                Math.addExact(count, other.count));
    }
}

record Order(String id, long amountCents) {}

Totals totals = orders.stream().reduce(
        new Totals(0L, 0L),
        (state, order) -> state.plus(
                new Totals(order.amountCents(), 1L)),
        Totals::plus);
~~~

Here:

- `identity` has type `Totals`.
- `accumulator` takes `Totals` and `Order` and returns a new `Totals`.
- `combiner` takes **two `Totals`** and returns a `Totals`.
- No lambda mutates old state; `Totals` is an immutable record.
- `Math.addExact` detects `long` overflow, though it cannot replace a data contract ensuring identical currency and scale.

**Warning:** With signed integer types, certain parenthesizations over **very large values with cancellation** can trigger intermediate overflow in `Math.addExact` even when the final mathematical sum fits in `long`. If your problem requires guaranteed summation across all merge orders over large ranges, use `BigInteger`/`BigDecimal` or prove intermediate sums cannot exceed bounds.

## 4. Exact Contract of the Three-Argument Overload

This is where many `parallelStream()` bugs originate.

### 4.1. `combiner` Must Be Associative and Have an Identity

If `U` is the accumulator state type, for all valid states `u, v, w`:

\[
(u\oplus v)\oplus w=u\oplus(v\oplus w)
\]

and `identity` is neutral:

\[
identity\oplus u=u,\quad u\oplus identity=u.
\]

For `Totals(sum, count)`, `⊕` adds component-wise. Within non-overflowing ranges, it is associative with neutral element `Totals(0, 0)`.

### 4.2. `combiner` Must Be Compatible with `accumulator`

A critical requirement of the Java API is:

\[
combiner(u, accumulator(identity,t)) = accumulator(u,t)
\]

for all valid `u` and elements `t`.

Meaning: "combining state `u` with the single-element partial of `t`" must equal "accumulating `t` directly into `u`".

Valid example:

~~~java
Totals identity = new Totals(0, 0);
Totals u = new Totals(100, 2);
Order t = new Order("O03", 40);

Totals viaPartial = u.plus(
        identity.plus(new Totals(t.amountCents(), 1)));
Totals viaAccumulate = u.plus(
        new Totals(t.amountCents(), 1));

System.out.println(viaPartial.equals(viaAccumulate)); // true
~~~

Incorrect example where the accumulator sums amounts while the combiner takes `max`:

~~~java
// WRONG: merging partials using max instead of sum.
var bad = orders.parallelStream().reduce(
        new Totals(0, 0),
        (s, o) -> s.plus(new Totals(o.amountCents(), 1)),
        (left, right) ->
                left.sum() >= right.sum() ? left : right);
~~~

`max` may be associative in one sense, yet it is **incompatible** with an additive accumulator. It drops contributions from other partitions. **An associative combiner alone is insufficient; it must combine the state type consistently with what the accumulator produces.**

### 4.3. Identity Must Be a Genuine Neutral Element

Another bug:

~~~java
// WRONG: "identity" already contains an order.
Totals wrongIdentity = new Totals(100, 1);
Totals bad = orders.parallelStream().reduce(
        wrongIdentity,
        (s, o) -> s.plus(new Totals(o.amountCents(), 1)),
        Totals::plus);
~~~

In parallel reduce, each partial task may start from `identity`. If `identity` already carries a contribution, that contribution is added repeatedly depending on task splitting. Even sequentially, the result is inflated by one extra contribution.

### 4.4. Stateless, Non-Interfering, and Pure

A reduction should depend only on **input values** and **state produced by the reduction itself**, never on an external shared mutable `ArrayList`/`HashMap`. Never mutate the source collection while a stream is reading it. Never update a shared `sum` or `counter` across threads inside `map`/`reduce`.

**Do not confuse an immutable accumulator with "any mutable accumulator is wrong".** `collect` uses mutable accumulation **by design**, supplying fresh containers via `supplier` and merging via a valid `combiner`. `reduce` makes no guarantee of supplying a fresh mutable `identity` per task; mutating `identity` in `reduce` easily breaks its contract.

## 5. Associativity Does Not Mean Commutativity

### 5.1. String Concatenation: Associative but Not Commutative

~~~java
String text = Stream.of("A", "B", "C")
        .reduce("", String::concat);

System.out.println(text); // ABC
~~~

String concatenation is **associative** over `String` values:

\[
("A"+"B")+"C"="A"+("B"+"C").
\]

However, `"A" + "B"` differs from `"B" + "A"`. With an **ordered stream** and a reduction respecting encounter-order semantics, order is preserved per contract. If the source is unordered or partials are manually merged in RPC completion order, the order may change; when deterministic output is required, attach a `sequence`/`comparator` and handle ordering explicitly.

### 5.2. Subtraction: Not Associative

~~~java
int sequential = List.of(10, 20, 30).stream()
        .reduce(0, (a, b) -> a - b);
// sequential = -60
~~~

Parallel execution must not be expected to produce `-60`. Nor should `(a - b)` be used as a combiner for partial sums. If the business logic is **summing signed amounts**, convert each record into a signed delta and **add** using a valid associative operation:

~~~java
long signedTotal = deltas.stream()
        .reduce(0L, Math::addExact);
~~~

Here the aggregation operation is addition. Negative signs live inside **the data**, not inside the combiner.

### 5.3. Neutral Values, Valid Associativity, and Real Meaning

`Math.max` is both associative and commutative, yet it still requires a domain to choose an identity. On arbitrary `long` data, `Long.MIN_VALUE` is the identity for max, yet returning `Long.MIN_VALUE` for an empty stream can mislead callers. Use `OptionalLong`/`Optional<T>` when you must distinguish "no value present".

### 5.4. Processing Order and Associativity Are Two Separate Concerns

Concatenation is associative yet **forbids** arbitrary reordering. Exact addition is associative and commutative, so reordering does not change the result. Taking the "latest record by event time" cannot be determined from **arrival order** in distributed processing. It requires a total comparator and tie-breaker:

\[
latest(a,b)=
\begin{cases}
a,& (eventTime,sequence,sourceId)_a \ge (eventTime,sequence,sourceId)_b\\
b,& \text{otherwise}.
\end{cases}
\]

If the comparator forms a **total order** with a deterministic tie-breaker, taking the max by that comparator is associative and usable as a reduction; "last callback to arrive" is not a reliable business ordering.

## 6. Numeric Associativity Pitfalls

### 6.1. `double` Is Not Associative in Machine Arithmetic

~~~java
double a = 1e16;
double b = -1e16;
double c = 1.0;

double left = (a + b) + c;  // 1.0
double right = a + (b + c); // 0.0
~~~

In mathematics, real addition is associative. Under IEEE-754 floating point with post-addition rounding, the result depends on the merge tree. `DoubleStream.sum()` may apply error-compensation techniques, yet it **does not guarantee bitwise reproducibility across changes in order or parallelism** in all cases.

If byte-for-byte identical results are required across retries or scaling, define a **reproducible summation order**, stable algorithms, and tolerances; for money, use integer minor units or `BigDecimal` per contract.

### 6.2. `long` Can Overflow

~~~java
long broken = Long.MAX_VALUE + 1L;
// -9223372036854775808 (wrap-around)
~~~

Java `long` addition wraps silently on overflow; `Math.addExact` **detects** it:

~~~java
long safe = Math.addExact(Long.MAX_VALUE, 1L);
// ArithmeticException
~~~

With two positive numbers whose individual steps fit yet whose sum is too large, **no valid `long` final value exists**. With mixed positive and negative numbers, changing the merge tree can overflow an intermediate branch even if the final mathematical sum fits. Use `BigInteger` when an exact sum over large ranges must be independent of the merge tree.

### 6.3. `BigDecimal` and Scale/Rounding

`BigDecimal.add` loses no precision when no rounding `MathContext` is applied, but:

- `new BigDecimal(double)` preserves the exact binary value of the `double`, not necessarily the decimal literal a developer had in mind.
- `BigDecimal.valueOf(double)` is usually safer when converting an existing `double`, though **monetary inputs should be parsed from decimal strings/numbers per schema**.
- `new BigDecimal("0.10")` represents exact decimal values.
- `BigDecimal.equals` compares `scale` as well; `compareTo` compares numeric value.
- Rounding each partial before merging can differ from rounding once after merging.

~~~java
BigDecimal a = new BigDecimal("0.10");
BigDecimal b = new BigDecimal("0.1");
System.out.println(a.equals(b));           // false
System.out.println(a.compareTo(b) == 0);    // true
System.out.println(a.add(b));               // 0.20
~~~

For money, lock down currency, scale, rounding policy, and when rounding occurs; disparate currencies cannot be added directly without conversion under a pinned reference version.

## 7. When to Use `reduce`, `sum`, or `collect`?

| Case | API to consider | Why |
| --- | --- | --- |
| Simple `int`/`long`/`double` sum | `IntStream.sum/LongStream.sum/DoubleStream.sum` | Specialized primitive API, avoids boxing |
| Sum with overflow guard | `reduce(0L, Math::addExact)` or wider exact state | Checks numeric bounds |
| Max/min that may be empty | `reduce(BinaryOperator)` / `max()` | `Optional`, distinguishes empty data |
| Combining one immutable value type | `reduce(identity, op)` | Concise, clear monoid |
| Reducing records into another state type | `reduce(U, BiFunction, BinaryOperator)` | Maps element to partial state |
| Accumulating into mutable buffer/list/map | `collect(supplier, accumulator, combiner)` | API designed for mutable reduction |
| Grouping by key | `Collectors.groupingBy` or `toMap` with merge function | Avoids manual shared mutable map in stream |
| Group + reduce immutable state | `groupingBy(key, reducing(...))` | Expresses per-group state reduction |
| Count per group | `groupingBy(key, counting())` | Simple when only counts are needed |
| Sum per group | `groupingBy(key, summingLong(...))` | Suitable when domain and overflow policy allow |
| Average | `summarizingLong` or `(sum, count)` state | Avoids average of averages |
| Distinct entities possibly duplicated across partitions | Key/set dedup or suitable distinct sketch | Never add partition distinct counts when sets intersect |
| Stateful stream window/retraction | Keyed state backend + inverse/correction accumulator | List-based Stream reduction does not manage windows |

**Do not force `reduce` onto every problem.** An operation needing mutable aggregation and multi-row outputs usually fits `collect` better. One needing event-time windows, source offsets, timers, lateness, and checkpoints belongs to a streaming/state-backend layer; the Java Stream API here operates only on **an already-materialized collection**.

## 8. `reduce` with a Mutable Identity: A Serious Parallel Bug

Easy to write, yet **breaks the contract**:

~~~java
// WRONG: mutable List used as shared identity.
List<Integer> unsafe = source.parallelStream().reduce(
        new ArrayList<Integer>(),
        (list, item) -> {
            list.add(item);
            return list;
        },
        (left, right) -> {
            left.addAll(right);
            return left;
        });
~~~

**Why is this wrong?**

1. The identity `new ArrayList<>()` is **one mutable object** that may be passed to multiple branches/tasks during reduction; you cannot assume each task receives its own copy.
2. The accumulator mutates `identity`, creating side effects and violating neutrality/statelessness.
3. The combiner calling `addAll` when `left` and `right` reference the same instance can append the list to itself or duplicate items.
4. Threads can mutate `ArrayList` concurrently, causing races, lost elements, runtime errors, or unpredictable results.
5. Sequentially, the code might look "right" in a few tests, yet parallel correctness has zero guarantee.

To collect elements into a list, use:

~~~java
List<Integer> values = source.parallelStream()
        .collect(Collectors.toList());
~~~

or if a mutable `ArrayList` is needed per API:

~~~java
List<Integer> values = source.parallelStream()
        .collect(Collectors.toCollection(ArrayList::new));
~~~

`collect` uses a **supplier** to provide appropriate per-branch containers so the accumulator can mutate a local container and the combiner merges containers; you must still obey collector contracts on concurrency, ordering, and not modifying an external global shared map outside the collector.

If you want immutable `Totals` sums, `reduce` expresses that intent cleanly:

~~~java
Totals totals = orders.parallelStream().reduce(
        new Totals(0, 0),
        (s, order) -> s.plus(new Totals(order.amountCents(), 1)),
        Totals::plus);
~~~

Here `plus` returns a new record without mutating any `Totals` passed to another task.

## 9. Java 17: `reduce` for Total Amount and Order Count, Comparing Sequential/Parallel/Partitions

A realistic **DATA_PROCESSING** example is reporting confirmed order counts and total amounts by `(tenantId, region)`. Suppose the input has already been normalized and resolved to **a single current state per order**, with no remaining duplicates or revisions to reconcile in the input slice. The step here is **filtering `CONFIRMED`, computing `(sum, count)`, and grouping by key**.

### 9.1. Sample Input

The dataset has three logical partitions `P0, P1, P2`, totaling **9 source orders**, of which **8 are CONFIRMED** and **1 is CANCELED**. Every amount is in **cents of a single currency**; `amount = 0` is still a valid order and increments `count`.

| Partition | ID | Tenant | Region | Amount cents | Status |
| --- | --- | --- | --- | ---: | --- |
| P0 | O01 | A | HCM | 1000 | CONFIRMED |
| P0 | O02 | A | HN | 2000 | CONFIRMED |
| P0 | O03 | A | HCM | 500 | CANCELED |
| P1 | O04 | B | HN | 3000 | CONFIRMED |
| P1 | O05 | A | HCM | 0 | CONFIRMED |
| P1 | O06 | B | HN | 4000 | CONFIRMED |
| P2 | O07 | B | HCM | 1500 | CONFIRMED |
| P2 | O08 | A | HN | 1000 | CONFIRMED |
| P2 | O09 | A | HCM | 500 | CONFIRMED |

Expected output:

| GroupKey | Sum cents | Count |
| --- | ---: | ---: |
| (A,HCM) | 1500 | 3 |
| (A,HN) | 3000 | 2 |
| (B,HCM) | 1500 | 1 |
| (B,HN) | 7000 | 2 |
| **Total** | **13000** | **8** |

Per partition, the `(sum, count)` partials are `P0=(3000, 2)`, `P1=(7000, 3)`, `P2=(3000, 3)`. That provides an independent reference check for merging partials.

### 9.2. Self-Contained Code: Save as `ReductionLawsExample.java`

~~~java
import java.util.*;
import java.util.stream.*;

public final class ReductionLawsExample {
    private ReductionLawsExample() {}

    enum Status { CONFIRMED, CANCELED }

    public record Order(
            String id,
            String tenantId,
            String region,
            long amountCents,
            Status status) {
        public Order {
            if (id == null || id.isBlank()
                    || tenantId == null || tenantId.isBlank()
                    || region == null || region.isBlank()
                    || amountCents < 0 || status == null) {
                throw new IllegalArgumentException(
                        "Invalid current-order row");
            }
        }
    }

    public record Partition(
            String id, List<Order> rows) {
        public Partition {
            if (id == null || id.isBlank()) {
                throw new IllegalArgumentException(
                        "Blank partition ID");
            }
            rows = List.copyOf(
                    Objects.requireNonNull(rows, "rows"));
        }
    }

    public record GroupKey(
            String tenantId, String region) {}

    public record Totals(long sumCents, long count) {
        public Totals plus(Totals other) {
            Objects.requireNonNull(other, "other");
            return new Totals(
                    Math.addExact(
                            sumCents, other.sumCents()),
                    Math.addExact(
                            count, other.count()));
        }
    }

    public record PartitionResult(
            String partitionId,
            Totals totals,
            Map<GroupKey, Totals> groups) {
        public PartitionResult {
            groups = Map.copyOf(
                    Objects.requireNonNull(groups, "groups"));
        }
    }

    public record Report(
            Totals totals,
            Map<GroupKey, Totals> groups,
            List<PartitionResult> partitions) {
        public Report {
            groups = Map.copyOf(groups);
            partitions = List.copyOf(partitions);
        }
    }

    private static final Totals ZERO = new Totals(0L, 0L);

    private static Totals contribution(Order order) {
        // Call only after filtering for CONFIRMED.
        if (order.status() != Status.CONFIRMED) {
            throw new IllegalArgumentException(
                    "Filtered order reached contribution");
        }
        return new Totals(order.amountCents(), 1L);
    }

    private static GroupKey key(Order order) {
        return new GroupKey(
                order.tenantId(), order.region());
    }

    // reduce(U, accumulator, combiner):
    // immutable state U=Totals, input T=Order.
    private static Totals threeArgReduce(
            Stream<Order> eligibleStream) {
        return eligibleStream.reduce(
                ZERO,
                (state, order) ->
                        state.plus(contribution(order)),
                Totals::plus);
    }

    // reduce(T, BinaryOperator<T>):
    // map Order -> Totals first, then reduce same type.
    private static Totals twoArgReduce(
            Stream<Order> eligibleStream) {
        return eligibleStream
                .map(ReductionLawsExample::contribution)
                .reduce(ZERO, Totals::plus);
    }

    // Collector with downstream reducing to group by key.
    // Never use a single shared mutable Totals in accumulator.
    private static Map<GroupKey, Totals> group(
            Stream<Order> eligibleStream) {
        return eligibleStream.collect(
                Collectors.groupingBy(
                    ReductionLawsExample::key,
                    Collectors.reducing(
                        ZERO,
                        ReductionLawsExample::contribution,
                        Totals::plus)));
    }

    private static List<Partition> sample() {
        return List.of(
            new Partition("P0", List.of(
                new Order("O01", "A", "HCM", 1000,
                        Status.CONFIRMED),
                new Order("O02", "A", "HN", 2000,
                        Status.CONFIRMED),
                new Order("O03", "A", "HCM", 500,
                        Status.CANCELED))),
            new Partition("P1", List.of(
                new Order("O04", "B", "HN", 3000,
                        Status.CONFIRMED),
                new Order("O05", "A", "HCM", 0,
                        Status.CONFIRMED),
                new Order("O06", "B", "HN", 4000,
                        Status.CONFIRMED))),
            new Partition("P2", List.of(
                new Order("O07", "B", "HCM", 1500,
                        Status.CONFIRMED),
                new Order("O08", "A", "HN", 1000,
                        Status.CONFIRMED),
                new Order("O09", "A", "HCM", 500,
                        Status.CONFIRMED))));
    }

    private static List<Order> eligible(
            List<Order> rows) {
        return rows.stream()
                .filter(r ->
                        r.status() == Status.CONFIRMED)
                .toList();
    }

    private static void check(
            boolean expression, String message) {
        if (!expression) {
            throw new AssertionError(message);
        }
    }

    // Reconcile sum of all groups against partial total.
    private static Totals sumGroups(
            Map<GroupKey, Totals> groups) {
        return groups.values().stream()
                .reduce(ZERO, Totals::plus);
    }

    public static Report mergePartitions(
            List<Partition> partitions,
            Set<String> expectedPartitionIds) {

        Objects.requireNonNull(partitions, "partitions");
        Objects.requireNonNull(
                expectedPartitionIds, "expectedPartitionIds");
        if (expectedPartitionIds.isEmpty()) {
            throw new IllegalArgumentException(
                    "Expected manifest cannot be empty");
        }

        Set<String> actualIds = new HashSet<>();
        for (Partition partition : partitions) {
            if (!actualIds.add(partition.id())) {
                throw new IllegalStateException(
                        "Repeated partition " + partition.id());
            }
        }
        if (!actualIds.equals(expectedPartitionIds)) {
            throw new IllegalStateException(
                    "Missing or unexpected partition");
        }

        List<PartitionResult> partials = new ArrayList<>();
        for (Partition partition : partitions) {
            List<Order> accepted =
                    eligible(partition.rows());

            Totals local =
                    threeArgReduce(accepted.stream());
            Map<GroupKey, Totals> localGroups =
                    group(accepted.stream());

            check(local.equals(sumGroups(localGroups)),
                    "Local sum/count mismatch");

            partials.add(new PartitionResult(
                    partition.id(), local, localGroups));
        }

        Totals mergedTotals = partials.stream()
                .map(PartitionResult::totals)
                .reduce(ZERO, Totals::plus);

        Map<GroupKey, Totals> mergedGroups =
                new HashMap<>();
        for (PartitionResult partial : partials) {
            for (var entry : partial.groups().entrySet()) {
                mergedGroups.merge(
                        entry.getKey(), entry.getValue(),
                        Totals::plus);
            }
        }

        check(mergedTotals.equals(sumGroups(mergedGroups)),
                "Merged group totals mismatch");

        return new Report(
                mergedTotals, mergedGroups, partials);
    }

    public static void main(String[] args) {
        List<Partition> parts = sample();
        List<Order> rows = parts.stream()
                .flatMap(p -> p.rows().stream())
                .toList();
        List<Order> accepted = eligible(rows);

        Totals sequential =
                threeArgReduce(accepted.stream());
        Totals parallel =
                threeArgReduce(accepted.parallelStream());
        Totals sameType =
                twoArgReduce(accepted.stream());
        Totals sameTypeParallel =
                twoArgReduce(accepted.parallelStream());

        // reduce(BinaryOperator) returns Optional on empty input.
        Optional<Totals> maxNotRelevant =
                Stream.<Totals>empty()
                        .reduce(Totals::plus);

        // After filtering, average must be computed from sum/count.
        // Never average per-partition averages.
        double average = (double) sequential.sumCents()
                / sequential.count();

        Map<GroupKey, Totals> globalGroups =
                group(accepted.parallelStream());
        Report fromPartitions = mergePartitions(
                parts, Set.of("P0", "P1", "P2"));

        Map<GroupKey, Totals> expected = Map.of(
                new GroupKey("A", "HCM"),
                    new Totals(1500L, 3L),
                new GroupKey("A", "HN"),
                    new Totals(3000L, 2L),
                new GroupKey("B", "HCM"),
                    new Totals(1500L, 1L),
                new GroupKey("B", "HN"),
                    new Totals(7000L, 2L));

        check(rows.size() == 9 && accepted.size() == 8,
                "Unexpected source/filter counts");
        check(sequential.equals(new Totals(13000L, 8L)),
                "Wrong sequential reduction");
        check(sequential.equals(parallel),
                "Parallel reduction differs");
        check(sequential.equals(sameType)
                        && sequential.equals(sameTypeParallel),
                "Two-arg reduction differs");
        check(globalGroups.equals(expected),
                "Grouped results differ from reference");
        check(fromPartitions.groups().equals(expected)
                        && fromPartitions.totals()
                                .equals(sequential),
                "Partitioned result differs");
        check(maxNotRelevant.isEmpty(),
                "Empty reduce must return Optional.empty");
        check(average == 1625.0,
                "Incorrect weighted average");

        // Verify compatibility law on u and one record.
        Totals u = new Totals(100L, 2L);
        Order t = accepted.get(0);
        Totals viaPartial =
                u.plus(ZERO.plus(contribution(t)));
        Totals viaAccumulator =
                u.plus(contribution(t));
        check(viaPartial.equals(viaAccumulator),
                "Accumulator/combiner incompatibility");

        // Identity law on a concrete state.
        check(ZERO.plus(u).equals(u)
                        && u.plus(ZERO).equals(u),
                "Identity is not neutral");

        // Only one partial is selected per partition.
        Map<String, Totals> expectedPartials = Map.of(
                "P0", new Totals(3000L, 2L),
                "P1", new Totals(7000L, 3L),
                "P2", new Totals(3000L, 3L));
        for (PartitionResult pr : fromPartitions.partitions()) {
            check(pr.totals().equals(
                        expectedPartials.get(pr.partitionId())),
                    "Wrong partition partial");
        }

        System.out.println("RAW_ROWS=" + rows.size());
        System.out.println("ELIGIBLE_ROWS=" + accepted.size());
        System.out.println(
                "TOTAL_SUM_CENTS=" + sequential.sumCents());
        System.out.println(
                "TOTAL_COUNT=" + sequential.count());
        System.out.println(
                "GROUPS=" + globalGroups.size());
        System.out.println(
                "PARALLEL_EQ_SEQUENTIAL="
                        + parallel.equals(sequential));
        System.out.println(
                "PARTITIONS_EQ_SEQUENTIAL="
                        + fromPartitions.totals()
                                .equals(sequential));
        System.out.println(
                "EMPTY_OPTIONAL="
                        + maxNotRelevant.isEmpty());
        System.out.println(
                "AVERAGE=" + average);

        Comparator<GroupKey> order =
                Comparator.comparing(GroupKey::tenantId)
                          .thenComparing(GroupKey::region);
        globalGroups.entrySet().stream()
                .sorted(Map.Entry.comparingByKey(order))
                .forEach(e -> System.out.println(
                        e.getKey() + "=" + e.getValue()));

        System.out.println("CHECKS=PASS");
    }
}
~~~

### 9.3. Expected Output

~~~text
RAW_ROWS=9
ELIGIBLE_ROWS=8
TOTAL_SUM_CENTS=13000
TOTAL_COUNT=8
GROUPS=4
PARALLEL_EQ_SEQUENTIAL=true
PARTITIONS_EQ_SEQUENTIAL=true
EMPTY_OPTIONAL=true
AVERAGE=1625.0
GroupKey[tenantId=A, region=HCM]=Totals[sumCents=1500, count=3]
GroupKey[tenantId=A, region=HN]=Totals[sumCents=3000, count=2]
GroupKey[tenantId=B, region=HCM]=Totals[sumCents=1500, count=1]
GroupKey[tenantId=B, region=HN]=Totals[sumCents=7000, count=2]
CHECKS=PASS
~~~

Groups are printed using the `tenantId` then `region` comparator; the code does not rely on the iteration order of `Map.copyOf` or `HashMap`.

### 9.4. What Was Checked vs. What Was Not?

- `sequential` and `parallel` use the same immutable accumulator/combiner over the same eligible set.
- `twoArgReduce` produces the same result as the three-argument overload after the `map` step.
- `group(...)` uses `groupingBy + reducing` to maintain `(sum, count)` state per group.
- `mergePartitions(...)` selects exactly one `PartitionResult` per ID in the expected manifest and verifies totals.
- Checking `Optional.empty()` reminds us that a no-identity reduction on an empty stream is **not** zero.
- `average` is computed from global `sum/count`, avoiding averaging local averages.
- `Order` is an immutable record holding valid data per the illustrative contract; **this example does not yet handle deduplication/revisions, late events, mixed currencies, or real input snapshots**.
- `Set.of("P0", "P1", "P2")` verifies **partition names** in the sample. A real system needs a manifest with source ranges, checksums, and an authoritative source cut; matching partition names alone does not prove every row was read.
- In-memory `check` calls do not replace durable checkpoints, sink commits, retry fencing, and transactions in a distributed system.

### 9.5. What If You Replace reduce with a Shared Map?

Never write:

~~~java
// WRONG: side effect into a shared HashMap in parallel.
Map<GroupKey, Totals> shared = new HashMap<>();
accepted.parallelStream().forEach(order ->
        shared.merge(
            new GroupKey(order.tenantId(), order.region()),
            new Totals(order.amountCents(), 1),
            Totals::plus));
~~~

`HashMap` is not thread-safe for concurrent `merge` writes; updates can be lost or corrupt the map structure. Replacing `HashMap` with `ConcurrentHashMap` can protect individual concurrent API calls, **yet does not solve source deduplication, checkpointing, ordering, whole-map snapshots, or grain correctness**. For key-based grouping on finite inputs, `groupingBy` is the natural collector; for long-lived stream state, use a state backend/keyed operator.

## 10. `reduce` and `collect` When Multiple Groups or Mutable State Are Needed

### 10.1. `reduce` Produces One Value; `collect` Can Build Multi-Element Structures

A reducer returns `Totals`; a grouping collector returns a `Map<GroupKey, Totals>` with many groups. You can write a functional `reduce` over an immutable map, yet copying the **entire map** per record can be very expensive.

~~~java
// Conceptually valid yet copies the map on every record.
// Do not use at scale merely to avoid a collector.
Map<GroupKey, Totals> reduced = orders.stream()
        .reduce(
            Map.<GroupKey, Totals>of(),
            (oldMap, order) -> {
                Map<GroupKey, Totals> next =
                        new HashMap<>(oldMap);
                next.merge(
                        new GroupKey(
                            order.tenantId(), order.region()),
                        new Totals(order.amountCents(), 1),
                        Totals::plus);
                return Map.copyOf(next);
            },
            (left, right) -> {
                Map<GroupKey, Totals> next =
                        new HashMap<>(left);
                right.forEach((key, value) ->
                        next.merge(key, value, Totals::plus));
                return Map.copyOf(next);
            });
~~~

This snippet **illustrates the cost of functional map reduction**; it omits the `CANCELED` filter and assumes all inputs are eligible. With `N` elements and growing group cardinality, copying the map repeatedly can be far slower than using a collector with per-branch mutable containers.

### 10.2. Three-Argument `collect`: Supplier Differs from Reduce Identity

~~~java
Map<GroupKey, Totals> totals = accepted.parallelStream()
        .collect(
            HashMap::new,
            (map, order) ->
                    map.merge(
                        new GroupKey(
                            order.tenantId(), order.region()),
                        new Totals(order.amountCents(), 1),
                        Totals::plus),
            (left, right) ->
                    right.forEach((key, value) ->
                            left.merge(key, value, Totals::plus)));
~~~

`collect(supplier, accumulator, combiner)` is built for mutable reduction. The supplier creates containers, the accumulator updates a local container, and the combiner merges them. This code holds no reference to a global `HashMap` shared across tasks. In production, you must still follow collector concurrency rules and avoid mutating the source being streamed.

`Collectors.groupingBy` is usually cleaner and gives the right abstraction:

~~~java
Map<GroupKey, Totals> byGroup = accepted.stream()
        .collect(Collectors.groupingBy(
                ReductionLawsExample::key,
                Collectors.reducing(
                    new Totals(0, 0),
                    ReductionLawsExample::contribution,
                    Totals::plus)));
~~~

### 10.3. `groupingByConcurrent` Is Not an Unconditional Optimization

`groupingByConcurrent` is a concurrent/unordered collector. It can help on suitable workloads/sources, but:

- If the downstream accumulator has order-dependent semantics, you must not assume output matches ordered grouping.
- Contention on hot keys can create a bottleneck.
- It does not provide consistent snapshots if external inputs/state mutate outside the pipeline.
- It does not replace source deduplication or partition ownership in distributed streaming.

**Choose the collector after locking down semantics**, then benchmark with representative key distributions rather than switching APIs solely because a name contains `Concurrent`.

## 11. Averages and Rates: Never Reduce Pre-Divided Ratios

Suppose partitions have:

| Partition | Sum | Count | Average |
| --- | ---: | ---: | ---: |
| P0 | 100 | 1 | 100 |
| P1 | 1000 | 10 | 100 |
| P2 | 90 | 3 | 30 |

The average of the three averages is:

\[
\frac{100+100+30}{3}\approx76.67.
\]

Yet the true average across **14 records** is:

\[
\frac{100+1000+90}{1+10+3}
=\frac{1190}{14}=85.
\]

Skew occurs because partitions have **different element counts**.

The proper mergeable state is:

\[
Totals=(sum,count)
\]

with:

\[
(s_1,c_1)\oplus(s_2,c_2)
=(s_1+s_2,c_1+c_2).
\]

After combining, compute:

\[
average=\frac{globalSum}{globalCount}
\]

according to numeric policy; when `globalCount = 0`, the average is **undefined** unless the business specifies a display fallback.

Similarly for:

- **Error rate:** maintain `(errorCount, totalCount)`, never average worker rates.
- **Conversion rate:** maintain `(conversions, eligibleVisits)`, with distinct/unique visit definitions stated explicitly.
- **Weighted average:** maintain `(sum(value·weight), sum(weight))`, guarding units and overflow.
- **Variance/stddev:** requires sufficient mergeable state (e.g., count/mean/M2 with a valid merge algorithm); never add pre-divided variances naively.
- **Median/quantile:** you cannot take the median of medians to obtain the global median; use mergeable data/structures, sometimes approximate with stated error bounds.
- **Top-K:** requires a total comparator/tie-breaker and sufficient per-partial candidate structures; naively concatenating sorted lists is not guaranteed correct.

## 12. Batch and Distributed Processing: Partial Reductions Hold Only Under Complete Coverage

A batch driven by a source manifest may have partitions `P0, P1, P2`. Each worker computes `Totals`, and a reducer merges them.

### 12.1. Partitioning Condition

Let `D` be the eligible dataset and `D_p` be the eligible subset from partition `p`. For simple aggregation via `⊕` to hold, we generally require:

\[
D=\bigcup_{p\in P}D_p,\qquad
D_p\cap D_q=\varnothing\quad\text{when }p\ne q.
\]

In addition, `⊕` must be an associative operator matching business semantics. **Being associative does not automatically prevent duplicate data.** If event `E01` appears in two partitions and is summed in both, the merge remains consistent **algebraically** yet wrong **for the business**.

### 12.2. A Retry Is Not a New Contribution

~~~text
P1 attempt-1 => Totals(7000,3), write succeeded
ACK lost
P1 attempt-2 => Totals(7000,3)
~~~

If the coordinator adds both:

\[
(7000,3)\oplus(7000,3)=(14000,6),
\]

the contribution is double-counted. **`plus` is associative, not idempotent**; `x ⊕ x` differs from `x` except in degenerate cases. Select **one committed partial per `(logicalRun, sourceCut, partitionId, ruleVersion)`**, and never let an attempt ID act as a key creating a new logical partition.

### 12.3. During Rescaling or Repartitioning

If `P1` is split into `P1a`/`P1b`:

- Prove `P1a` and `P1b` **do not overlap and exactly cover `P1`'s input**.
- Never merge the old `P1` alongside both new halves if all three represent the same source data.
- Guard key ownership/revisions if records for the same entity can reach two workers.
- For grouped outputs, merged `(sum, count)` must match the source cut before publication.
- Never cite `parallelStream()` as proof that a distributed engine has checkpoints, shuffles, state stores, or fencing; the Java Stream API provides **in-process parallelism**, not a distributed job coordinator.

### 12.4. When Results Do Not Match

Compare layer by layer:

1. `rawRows` against source manifest, file/range/checksum.
2. `invalid/duplicate/filtered/eligible` per business rules.
3. `eligibleSum/eligibleCount` at each partition.
4. `groupedSum/groupedCount` per partition.
5. Merged partial sums and keys at output.
6. Published sink artifacts actually read by consumers.

Correct sums/counts across the processed partitions **do not prove** that a required partition was not skipped. In `mergePartitions`, checking the set of partition IDs is only the first layer; production pipelines must verify **authoritative source ranges and expected row counts/checksums**.

## 13. Streaming: `Stream.reduce` Is Not a Stateful Streaming Engine

A Java `Stream<T>` represents a sequence of elements traversed and consumed **once** by a terminal operation. It differs from an unbounded Kafka/event stream pipeline with checkpoints, watermarks, windows, and long-lived keyed state.

### 13.1. Micro-Batch Reduction

Suppose micro-batch 1 has `(sum=100, count=2)` and micro-batch 2 has `(sum=50, count=1)`. To update the current aggregate:

\[
State_2 = State_1\oplus Partial_2
=(100,2)\oplus(50,1)=(150,3).
\]

Adding `Totals` works when both batches contain **independent new contributions without replay**. If batch 2 is an **absolute total snapshot** rather than a delta, adding it into old state corrupts the result. Distinguish **partial contribution**, **current state**, and **snapshot** clearly.

### 13.2. Retries or Duplicate Events in a Stream

Under an at-least-once source, the same event can be redelivered. Under simple addition:

\[
State\oplus Contribution(E01)\oplus Contribution(E01)
\]

counts `E01` twice. Using an "associative reducer" cannot fix duplication. You need deduplication by event ID/source offset, idempotent state updates, consistent checkpoints, or appropriate sink protocols.

### 13.3. Updates and Retractions Differ from Appends

Order `O01` is currently `CONFIRMED`, `HCM = 10000`. A later revision updates it to `HCM = 13000`:

\[
\Delta sum=-10000+13000=+3000,\quad \Delta count=0.
\]

If it moves `HCM -> HN`, emit:

\[
HCM: (-oldAmount,-1),\quad
HN: (+newAmount,+1).
\]

Combining signed deltas remains associative over exact numeric domains, yet the operator must know the **prior state** and **authoritative revision**. Summing `amount` over all raw changelog records blindly adds both old and new images of the same order.

### 13.4. Event-Time Windows and Watermarks

For window:

\[
W=[startInclusive,endExclusive),
\]

`Totals` can be stored by `(tenantId, region, windowStart)`. When the watermark/grace policy permits emitting a preliminary/final output, state can be finalized and published. A late event inside the grace period may generate a **correction delta** or upsert a new revision; events past grace are side-output or recomputed per policy.

A **watermark** is a policy-driven event-time progress signal, not proof that source offsets are committed or that an output is permanently final. `reduce` over a `List` has no awareness of late data, timers, or checkpoints.

### 13.5. Reconciling Snapshot Points

If one worker reduces `Totals` up to offset `1200` and another up to offset `900`, reading both partials and calling `reduce` does **not** form a consistent source cut. Align checkpoints/source positions across workers and avoid mixing state from different epochs or result versions.

## 14. `reduce` in Joins, Grouping, Min/Max, and Non-"Simple Sum" Operations

### 14.1. Joins Can Change Grain

If each order joins with three promotions, post-join an order becomes three `(order, promotion)` rows. A `reduce` counting rows after the join yields **pair count**, not unique order count. Lock down metric grain before aggregating:

- `ordersCount` at `OrderKey` grain.
- `joinedPairCount` at `(OrderKey, PromotionKey)` grain.
- Post-join `revenueSum` is valid only if business rules specify allocation/multiplying contributions or pre-aggregation/deduplication is applied properly.

An associative combiner cannot fix **join fanout** duplicating business value.

### 14.2. Min/Max with Tie-Breakers

To find the "latest" order by `eventTime`, records sharing a timestamp must use a deterministic tie-breaker such as `(sourceSequence, eventId)` so every worker picks identically. Use `BinaryOperator.maxBy(comparator)` with a comparator defining a business total order.

If the comparator inspects only `amount` while two equal-amount records differ in payload, merging partials may depend on **which tied object gets chosen**, especially under unstable source order. Pin the comparator and tie policy before using `maxBy` in a distributed reduction.

### 14.3. First/Last by Arrival Order Is Not Authoritative Truth

~~~java
Optional<Order> lastSeen = orders.stream()
        .reduce((oldValue, newValue) -> newValue);
~~~

On a stream with encounter order, this expresses picking the last element in encounter order; on an unordered stream or external partial merges ordered by completion time, **last seen** does not guarantee the latest revision. To select the latest version by source sequence or event time, **compare authoritative keys/sequences**, never arrival order.

### 14.4. Distinct Count

If `P0` has IDs `{A, B}` and `P1` has `{B, C}`, adding `distinctCount(P0) = 2` and `distinctCount(P1) = 2` to get `4` is wrong; the global distinct count is `3`. A valid partial state is either the **ID set** merged via set union (associative, commutative, idempotent) or a mergeable sketch with stated error bounds.

Note: `Set` union is idempotent on duplicate elements, yet that **does not mean** an amount attached to each ID is automatically idempotent without an explicit value-selection/comparison rule.

### 14.5. Top-K

Taking top-K per partition, merging candidates, and selecting global top-K can be valid when the comparator is a total order, `K` is fixed, and no input record is duplicated; however, never **concatenate sorted lists** and trust task completion order as ranking order. Tie-breakers and key deduplication must be sound; for top-K after joins or updates/tombstones, re-evaluate state and retractions carefully.

## 15. Performance: When Does Parallelism Help and When Does It Slow Things Down?

`parallelStream()` splits work across threads, yet pays costs for task splitting, boxing, contention, scheduling, and combining.

### 15.1. Key Factors

| Factor | Impact |
| --- | --- |
| Input size | Small inputs may not amortize parallel overhead |
| Source/spliterator type | `ArrayList` splits cheaply compared to hard-to-split sources or blocking I/O |
| Per-element CPU cost | Only substantial per-element work yields speedups |
| Combiner | Expensive combiners or large state copies reduce gains |
| Group count / hot keys | Grouping/map merges can cause contention or skew |
| Boxing | `Stream<Long>` incurs boxing overhead vs. `LongStream` for pure numeric sums |
| Memory allocation | Allocating immutable `Totals` per record affects GC; measure it |
| CPU availability | Using the common `ForkJoinPool` can contend with other tasks |
| I/O, network, sink | Parallel CPU does not speed up downstream bottlenecks |
| Encounter order | Preserving order adds overhead; relax order only when semantics allow |
| Floating point | Different merge trees can change output bits |

`Stream.reduce` is a semantically clean aggregation abstraction, **not guaranteed faster** than a loop. For simply summing a `long[]` array, `LongStream.of(array).sum()` can be much cheaper than reducing boxed records. For richer grouped state and multi-step logic, streams/collectors improve structure, and **benchmarking on realistic workloads** settles performance.

### 15.2. Avoiding Bad Benchmarks

Never measure a single cold-JVM run to claim parallelism is slower or N times faster. Instead:

1. Generate **representative** inputs including hot/cold key skew, nulls, and defined duplicates.
2. Warm up the JVM and repeat measurements.
3. Separate parse/I/O time from CPU reduction when evaluating reduction speed.
4. Track throughput, p95/p99 latency, allocation rate, GC, and active thread count.
5. Reconcile **identical outputs** by grain/rule/source cut before comparing speed.
6. Benchmark with production-like batch sizes, core counts, and contention.
7. Avoid changing algorithm, data order, types, and concurrency simultaneously and attributing the difference solely to `parallelStream()`.

A fast approach that **double-counts on retry** is not a valid optimization.

## 16. Testing the Algebraic Laws of `reduce`

Before putting a reducer into a distributed pipeline, test its **laws**, not just one small fixture.

### 16.1. Identity Law

With `ZERO = Totals(0, 0)` and any valid state `a`:

~~~java
if (!ZERO.plus(a).equals(a)
        || !a.plus(ZERO).equals(a)) {
    throw new AssertionError("Identity law failed");
}
~~~

Test with `(0, 0)`, `(sum > 0, count > 0)`, and—if signed deltas are valid in that layer—valid negative deltas too. Never pass `new Totals(1, 1)` as an identity.

### 16.2. Associativity Law

~~~java
Totals a = new Totals(100, 1);
Totals b = new Totals(250, 2);
Totals c = new Totals(0, 1);

Totals left = a.plus(b).plus(c);
Totals right = a.plus(b.plus(c));

if (!left.equals(right)) {
    throw new AssertionError("Associativity failed");
}
~~~

This checks one concrete triple; property-based tests should generate many triples within **non-overflowing ranges**. For `double`, do not assert bitwise identity/associativity since machine arithmetic differs from real math; apply an explicit tolerance/reproducibility policy.

### 16.3. Compatibility Law for the Three-Argument Overload

~~~java
Totals u = new Totals(1000, 2);
Order t = new Order(
        "O42", "A", "HCM", 50, Status.CONFIRMED);

Totals left = u.plus(
        ZERO.plus(new Totals(t.amountCents(), 1)));
Totals right = u.plus(
        new Totals(t.amountCents(), 1));

if (!left.equals(right)) {
    throw new AssertionError("Compatibility failed");
}
~~~

If your combiner uses logic other than `Totals.plus`, test that actual combiner rather than an idealized substitute as shown here. The general requirement is:

\[
combiner(u,accumulator(identity,t))
=accumulator(u,t).
\]

### 16.4. Partition Invariance

Take the same eligible set, split it across different partitionings, and compare:

~~~text
reduce(D) == combine(reduce(P0), reduce(P1), reduce(P2))
reduce(D) == combine(reduce(Q0), reduce(Q1))
~~~

When partitions are disjoint and exhaustive, both must agree numerically and semantically. For operations requiring encounter order, tests must preserve **original order** when splitting/merging rather than arbitrarily reordering partitions.

### 16.5. Permutation Invariance Only When Truly Commutative

If `⊕` is also commutative, permuting inputs/merges preserves the result. For ordered concatenation/list building, however, permutation invariance is **not** a valid requirement. Instead of testing all permutations for equality, test preservation of encounter order and authoritative sequence.

### 16.6. Side-Effect and Interference Tests

Catch mutable-state bugs:

- Run multiple parallel executions on identical input and compare outputs.
- Use `List.copyOf` of immutable records as verification input.
- Ensure inputs are never mutated inside `map`/`filter`/`reduce`.
- Check that no `AtomicLong`/global mutable map serves as a hidden "accumulator" without an explicit contract.
- When using a mutable collector, verify `supplier` creates isolated containers that never leak across tasks.
- When using `ConcurrentHashMap`, verify the correctness of **snapshots/commits** beyond per-call thread safety.

**Observing identical outputs across repeated runs alone does not prove race freedom.** Review the design, inspect the code, and run fault/concurrency tests.

## 17. Data, Error, and Boundary Test Matrix

| Scenario | PASS condition |
| --- | --- |
| Empty stream with `reduce(BinaryOperator)` | `Optional.empty` |
| Empty stream with `reduce(0, sum)` | `0` per contract |
| Empty stream with `Totals(0,0)` | `count=0`, average undefined |
| One eligible record with `amount=0` | `count=1`, `sum=0` |
| Eight eligible records in example | `sum=13000`, `count=8` |
| One `CANCELED` record | Excluded from eligible total |
| Groups A/HCM, A/HN, B/HCM, B/HN | Sums/counts match reference table |
| Non-neutral identity | Property test FAIL |
| `max` combiner with additive accumulator | Compatibility FAIL |
| Combiner using subtraction | Associativity FAIL |
| Mutable `ArrayList` identity | Rejected as invalid `reduce` |
| Accumulator mutates input source | Reject interfering design |
| Sequential vs. parallel on exact sum/count | Identical results |
| Repartition 1->3->7 | Sum/count preserved under complete coverage |
| Missing partition `P2` | Fail source manifest coverage check |
| Retry of same partition `P1` | Do not sum both partial attempts |
| 1:N join | Do not confuse joined rows with distinct entities |
| Two orders same `OrderId`, different tenant | Grain distinguishes tenant |
| New revision of same order | Select current / retract old before aggregating |
| `Double` (1e16, -1e16, 1) | Identify order-dependent rounding |
| `Long` overflow | Detect with `Math.addExact` or wider exact type |
| `BigDecimal` different scales | Compare numeric values via `compareTo` when appropriate |
| Average across unequal-count partitions | Use global `sum/count`, not average of averages |
| Null / missing field in source record | Validate per contract before `reduce` |
| Mixed currencies | Do not sum without conversion rule/version |
| `Map.groupingBy` with hot key | Verify both correctness and contention |
| Top-K with ties | Total comparator and tie-breaker |
| Window boundary at exact `endExclusive` | Event belongs to next window |
| Late event after finality | Correction/side output per contract |
| Source offset not checkpointed after sink write | Replay causes zero duplicate side effects |
| Stale worker loses lease | Fencing rejects late commit |
| Total sum right yet groups wrong | Per-group reference catches discrepancy |
| Unordered map output | Sort by comparator before publishing |

## 18. Practice Exercises with Answers

### 18.1. Which Identity Is Correct for Multiplication?

~~~java
int product = List.of(2, 3, 4)
        .stream()
        .reduce(1, (a, b) -> a * b);
~~~

**Answer:** `1`, because `1 × x = x × 1 = x`. Choosing `0` turns every product into `0`.

### 18.2. Why Not Use Subtraction in Distributed Reduction?

**Answer:** `(a - b) - c` differs from `a - (b - c)` in general; changing the merge tree alters the result. To sum signed deltas, encode the sign in the data and use addition.

### 18.3. Why Does `reduce(100, sum)` Not Mean "Sum Starting from Base 100" in Parallel?

**Answer:** During task splitting, identity `100` can enter multiple partials; it is not neutral for addition. To add a base offset of `100` **once**, compute `reduce(0, sum)` and add `100` afterward with an explicit overflow policy.

### 18.4. Is `String::concat` Valid?

**Answer:** It can be valid: `String` concatenation is associative with empty string `""` as identity, though it is **not commutative**. When order matters, preserve an ordered source/encounter order or apply a sequence comparator in distributed pipelines; never merge by RPC completion order.

### 18.5. Why Is the Average of Averages Wrong?

Given `P0 = (sum=100, count=1)` and `P1 = (sum=1000, count=10)`.

**Answer:** The global average is `1100 / 11 = 100`. On those two partitions alone, both local averages happen to be `100`, so averaging local averages accidentally matches; **that does not make the rule valid**. Adding `P2 = (sum=90, count=3)` yields an average of local averages `≈ 76.67`, whereas the true global average is `1190 / 14 = 85`. Always carry `(sum, count)`.

### 18.6. What Happens When the Combiner Uses `Math.max` While the Accumulator Adds?

**Answer:** Partial sums get discarded via `max`; even though `max` is associative, it is incompatible with an additive accumulator. `combiner(u, accumulator(identity, t)) = accumulator(u, t)` fails in general.

### 18.7. Is a Shared `HashMap` in `parallelStream().forEach` Safe?

**Answer:** No. Mutating a shared `HashMap` in parallel introduces data races. Use `groupingBy`/`collect` or an explicit keyed-state mechanism instead of shared mutable side effects.

### 18.8. Does `Math.addExact` Make Summation Invariant Across All Merge Orders?

**Answer:** It detects overflow rather than making `long` unbounded. When large values cancel out, one merge tree can hit intermediate overflow even though the final mathematical sum fits. `BigInteger` or input range bounds may be required.

### 18.9. When Should `Optional<T> reduce(BinaryOperator)` Be Used?

**Answer:** When you need to distinguish empty vs. non-empty inputs, such as finding the maximum on an empty set. Never replace `Optional.empty` with `0` if `0` is a meaningful business value.

### 18.10. Does Associative Addition Deduplicate Replayed Events?

**Answer:** No. `x + x = 2x` under addition; associativity does not imply idempotence. You need deduplication, log/source offsets, transactions, or commit keys to prevent double-counting a logical event.

### 18.11. Partition `P2` Is Missing, Yet the Reducer's Internal Sum/Count Reconciles. Can You Publish?

**Answer:** No. You must verify against the expected source manifest/cut/offset ranges. Algebraic checks prove only that **received** data was aggregated consistently, not that the source was complete.

### 18.12. How Should an Order Update Moving from `HCM` to `HN` Be Handled?

**Answer:** Retract the old contribution from `HCM` and add the new image to `HN` per the authoritative revision; mutate aggregates directly only when you have both before-state and idempotency. Simply adding the updated amount leaves stale money in `HCM`.

## 19. Code Review and `reduce` Design Checklist

- **Grain:** Is each element an event, current entity, joined row, or signed delta?
- **Filter/normalize:** Are nulls, types, currencies, timestamps, and revisions validated before `reduce`?
- **Identity:** Is it neutral on both left and right for all valid partial states?
- **Associativity:** Can operations be re-parenthesized without changing the result under the numeric type and contract?
- **Compatibility:** In the three-argument overload, is the combiner compatible with the accumulator?
- **Mutability:** Does the accumulator ever mutate shared identity, source, or global state?
- **Order:** Does the operation require encounter order, or is it commutative? Is there an authoritative source order?
- **Empty:** Should an empty stream yield `Optional`, a zero state, or a business error?
- **Numerics:** Have `long` overflow, `double` rounding, and `BigDecimal` scale/rounding been addressed?
- **Average/rate:** Are numerator and denominator preserved instead of averaging ratios early?
- **Grouping:** Should `groupingBy`/`collect` be used instead of reducing a mutable map?
- **Parallel:** Have sequential, parallel, and alternative partitionings been tested?
- **Batch:** Are source manifests, partitions, and checksums complete and non-overlapping?
- **Streaming:** Are checkpoints, event-time windows, retractions, and late corrections handled at the state layer?
- **Distributed:** Are single committed partials, owner fencing, and retry idempotency enforced?
- **Output:** Are per-group sums/counts reconciled prior to atomic/versioned publication?
- **Performance:** Have parallel overhead, boxing, allocation, GC, hot keys, and throughput been measured?
- **Tests:** Are there property tests for identity, associativity, compatibility, partition invariance, and edge cases?

## 20. Summary

`reduce` is not simply "loop and add". It expresses a **decomposable and mergeable aggregation** whenever its contracts hold: **a valid identity element, associativity, accumulator/combiner compatibility, and freedom from shared mutable state**. Commutativity is a separate property required only when semantics allow reordering inputs or partials.

In `DATA_PROCESSING`, these rules connect directly to **Java Collections, the Stream API, batch jobs, streaming, and distributed processing**. An immutable `(sum, count)` reducer works across sequential execution, parallel execution, and partition merging, yet is **not sufficient on its own** to solve duplicates, revisions, join fanout, late events, source completeness, checkpoints, and sink commits. Lock down **grain, source cut, versions, numeric types, and state ownership**, verify algebraic laws alongside reference outputs, and then tune parallelism so the pipeline stays **accurate, reproducible, and reconcilable**.
