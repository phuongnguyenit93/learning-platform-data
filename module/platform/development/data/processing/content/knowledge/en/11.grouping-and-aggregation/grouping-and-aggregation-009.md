# Role of Associativity and the Identity Element

> **Chapter:** Grouping and Aggregation  
> **Module:** DATA_PROCESSING  
> **Objective:** Understand *associativity* and the *identity element*, apply them to design correct merge operations when changing batch splits, grouping, running Java Stream API in parallel, or distributing work; identify aggregations that cannot be merged directly, along with verification, recovery, and result correction in batch/streaming.

A payments table may be aggregated on one machine, split into 10 batches, or distributed across hundreds of workers. We expect **total amount by product** to stay unchanged regardless of how work is partitioned. This guarantee does not magically arise from `GROUP BY` syntax or `reduce`: it rests on the **mathematical properties of the merge operation** and the input data contract.

For example, the sum of 10, 20, and 100 is 130 regardless of parenthesization:

\[
(10+20)+100 = 10+(20+100) = 130.
\]

However, if you compute group averages and then average the averages, the result can be wrong:

- Group A has 10 and 20, average 15.
- Group B has 100, average 100.
- Average of the two group results is (15 + 100) / 2 = **57.5**.
- True average of the three observations is (10 + 20 + 100) / 3 = **43.333…**.

This is why a DATA_PROCESSING designer must choose **mergeable intermediate state** rather than thinking solely about output formulas. Java Collections and the Stream API provide `map`, `filter`, `groupingBy`, `reducing`, and `collect`; a sound merge operation lets those primitives behave consistently when changing grouping layouts, parallelizing, or recovering state.

## 1. Definitions: Merge Operation, Associativity, and Identity Element

Suppose values belong to a set \(S\), and the binary merge operation is:

\[
\oplus: S\times S \rightarrow S.
\]

**Closure:** Merging two valid values in \(S\) yields a value that also belongs to \(S\). For example, merging two `(count, sum)` statistical states produces another `(count, sum)` state.

**Associativity:**

\[
(a\oplus b)\oplus c = a\oplus(b\oplus c),\quad\forall a,b,c\in S.
\]

We can regroup parentheses without altering the result. This is the foundation of multi-stage merging and merging per-partition results.

**Identity element:** a value \(e \in S\) such that:

\[
e\oplus a=a \quad\text{and}\quad a\oplus e=a,\quad\forall a\in S.
\]

The identity element is the natural result of **an empty input set** in many aggregations and the proper initial seed for `reduce`.

When a merge operation is closed, associative, and has a two-sided identity element, the structure \((S,\oplus,e)\) is called a **monoid**. The name matters less than knowing how to verify these properties on real data models.

### Do Not Confuse Associativity with Commutativity

**Commutativity** means:

\[
a\oplus b=b\oplus a.
\]

It differs from associativity:

- Mathematical integer addition within non-overflow bounds: both associative and commutative; identity is 0.
- String concatenation: associative with empty string as identity, **not commutative**. Joining “A” then “B” differs from “B” then “A”.
- Subtraction: not associative; (10 − 3) − 2 = 5 whereas 10 − (3 − 2) = 9.
- Division: not associative over standard domains; also has division-by-zero issues.

**Associativity lets you regroup operands while keeping their order. Commutativity lets you reorder the operands.** In a distributed pipeline, both must be examined separately because partitioning or shuffling can change the order observed by downstream stages.

## 2. Reference Table of Common Merge Operations

| Merge operation | Identity element | Associative? | Commutative? | Pipeline notes |
| --- | --- | --- | --- | --- |
| Mathematical integer addition | 0 | Yes | Yes | Java `long`/`int` can overflow; enforce range bounds |
| Numeric multiplication | 1 | Yes in exact arithmetic | Yes | Overflow, precision, zero |
| `BigDecimal` addition without `MathContext` | `BigDecimal.ZERO` by numeric value | Yes by decimal value | Yes | Scale/representation may need normalization in tests |
| `double` addition | 0 ideally | **Not strictly exact** | Do not rely on bit-level commutativity everywhere | Rounding depends on order; watch `NaN` and `±0` |
| `min` or `max` | Domain-appropriate identity, or `Optional.empty` | Yes for valid domain and definition | Yes | Never pick 0 arbitrarily as identity for `min`/`max` |
| String or list concatenation | Empty string/list | Yes for content and concat order | No | Must preserve encounter order when meaningful |
| Set union | Empty set | Yes | Yes | Exact distinct sets can use large memory |
| Set intersection | Universal set under consideration | Yes | Yes | Identity depends on universe; easy to mis-specify |
| Logical OR | `false` | Yes | Yes | Merging “has any error” flags |
| Logical AND | `true` | Yes | Yes | Merging “all valid” flags |
| Merging `(sum, count)` | `(0, 0)` | Yes under valid arithmetic | Yes | Compute average at end; never merge averages directly |
| Merging Maps by key with associative value merge | Empty Map | Yes if value merge is associative | Depends on value merge | Agree on missing-key handling |
| Selecting “first record” | Model-dependent empty representation | Yes if left-biased choice with empty | No | Distributed arrival order may be non-deterministic |
| Averaging two averages | No suitable identity for arbitrary weighted averages | No for general statistics | Insufficient | Carry `sum` and `count` |
| `p95` of two `p95` values | Cannot be merged this way | No for raw `p95` metric | No | Use distributions, histograms, or mergeable sketches |

**A subtle detail:** The identity element must belong to the **exact same state type** processed by the merge operation. If state is a pair `(sum, count)`, a bare `0` is not a well-typed identity; you must use `(0, 0)`.

## 3. Business Example: Grouping Payments by Product

Suppose a pipeline receives eight rows with `eventId`, `productId`, `amount`, and `status`. Two output requirements are:

1. Total `PAID` amount per product.
2. Count and average `PAID` amount per product.

| Row | eventId | productId | amount (USD) | status | Handling |
| ---: | --- | --- | ---: | --- | --- |
| 1 | E01 | SP-A | 120.00 | PAID | Accept |
| 2 | E02 | SP-B | 40.00 | PAID | Accept |
| 3 | E03 | SP-A | 30.00 | PAID | Accept |
| 4 | E04 | SP-A | 999.00 | PENDING | Business filter |
| 5 | E05 | SP-B | 60.00 | PAID | Accept |
| 6 | E06 | SP-A | 50.00 | PAID | Accept |
| 7 | E07 | SP-C | 20.00 | PAID | Accept |
| 8 | E02 | SP-B | 40.00 | PAID | Replay of row 2 |

Under the example contract, `eventId` uniquely identifies a logical event across the entire input. Exact replays are dropped before computation. Same `eventId` with different payload is a conflict and must not silently pick one copy.

From the 8 input rows we obtain:

- **7 unique logical events**.
- **1 replay**.
- **1 `PENDING` event** outside the metric.
- **6 unique valid `PAID` payments**.

Expected results:

| Product | PAID count | Sum (USD) | Average (USD) rounded to 2 decimals |
| --- | ---: | ---: | ---: |
| SP-A | 3 | 200.00 | 66.67 |
| SP-B | 2 | 100.00 | 50.00 |
| SP-C | 1 | 20.00 | 20.00 |
| **Total** | **6** | **320.00** | 53.33 (across all 6 payments) |

**Do not average** 66.67, 50.00, and 20.00 to obtain the overall average. Each group has a different element count. Divide the global sum 320.00 by the global count 6, and only then round.

## 4. Why Does Associativity Enable Chunking and Distribution?

Let \(\oplus\) denote the merge operation over normalized rows. When \(\oplus\) is associative, you can:

1. Merge all records on a single worker.
2. Split into small batches, merge each batch, and merge batch results.
3. Partition data, aggregate locally first, and shuffle only compact results.
4. Merge results along a multi-level tree to reduce network traffic.

~~~mermaid
flowchart TB
    A["6 unique valid PAID payments"] --> B["Partition 1"]
    A --> C["Partition 2"]
    B --> D["Partial stats: sum + count by product"]
    C --> E["Partial stats: sum + count by product"]
    D --> F["Merge by product"]
    E --> F
    F --> G["Final: sum, count, average"]
~~~

Example splitting payments in processing order:

| Partition | Payments | State per product |
| --- | --- | --- |
| 1 | SP-A 120; SP-B 40; SP-A 30 | SP-A = (sum 150, count 2); SP-B = (40, 1) |
| 2 | SP-B 60; SP-A 50; SP-C 20 | SP-A = (50, 1); SP-B = (60, 1); SP-C = (20, 1) |

After merging:

\[
(150,2)\oplus(50,1)=(200,3)\quad\text{for SP-A}.
\]

\[
(40,1)\oplus(60,1)=(100,2)\quad\text{for SP-B}.
\]

SP-C appears in only one partition: `(0,0)` acts as the identity element when merged with `(20,1)`. Thus a partition **with no data for a key** can still participate in merging if an absent key is treated as the identity state rather than an arbitrary zero observation.

Repartitioning into 2, 4, or 20 partitions must not alter the output **when the merge operation is sound, logical input data is identical, and arithmetic constraints hold**.

### Keyed Map-Reduce

On filtered and deduplicated data, visualize it as:

~~~text
map:
  PaymentEvent -> (productId, Stats(amount, 1))

combine locally:
  (productId, Stats) + (productId, Stats)
      -> (productId, Stats(sum1+sum2, count1+count2))

reduce globally:
  combine partial Stats for the same productId

finalize:
  average = sum / count, if count > 0
~~~

The map step converts **one source row** into a local statistical state, and combine runs repeatedly. **Finalize** executes only when emitting user-facing metrics. Separating these three phases prevents premature ratio calculations or rounding.

## 5. Building a Mergeable Statistical State

To compute an average, instead of storing a single average number, store the pair:

\[
S=(\mathrm{sum},\mathrm{count}).
\]

Merge operation:

\[
(s_1,n_1)\oplus(s_2,n_2)
=(s_1+s_2,n_1+n_2).
\]

Identity element:

\[
e=(0,0).
\]

Finalize function:

\[
\mathrm{average}(S)=
\begin{cases}
s/n & \text{when }n>0,\\
\text{undefined} & \text{when }n=0.
\end{cases}
\]

This definition lets every partition hold its own `(sum, count)` state, merge in any valid associative tree, and divide only at the end. **The average of an empty group is not 0** unless the business explicitly defines a custom transformation; prefer returning `Optional.empty` or a semantically clear `null`.

Example table:

| Partial state | sum | count | Average if emitted prematurely |
| --- | ---: | ---: | ---: |
| A | 10 | 1 | 10 |
| B | 20 | 1 | 20 |
| C | 100 | 1 | 100 |
| Merge A+B | 30 | 2 | 15 |
| Merge (A+B)+C | 130 | 3 | 43.333… |

Averaging `(15 + 100) / 2 = 57.5` at the final step is wrong because **15 represents two observations** while 100 represents one. The `(sum, count)` pair carries the weight required for proper merging.

### When Multiple Statistics Are Needed Together

State can be extended to:

~~~text
Stats:
    sum
    count
    min
    max
    failedCount
~~~

Each field has its own merge rule and identity. However, **do not** initialize `min = 0` and `max = 0` when inputs can be positive or negative; use `Optional` to represent no observations yet. Distinguish a **zero value** (an actual observation of 0) from an **empty state** (zero observations).

## 6. Java 17: Correct Merging with Immutable State

The following example runs on Java 17 or newer. It:

- Validates inputs (`eventId`, product, status, amount).
- Removes replays by `eventId` and checks for conflicts on duplicate IDs.
- Filters `PAID` before aggregating.
- Uses `Collectors.groupingBy` and `Collectors.reducing` to construct immutable `Stats`.
- Compares sequential and `parallelStream` results.
- Computes averages via division at output time with an explicit rounding policy.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.*;
import java.util.function.Function;
import java.util.stream.Collectors;

public class AssociativeAggregationDemo {
    enum Status { PAID, PENDING }

    record Payment(
        String eventId,
        String productId,
        BigDecimal amount,
        Status status
    ) {
        Payment {
            Objects.requireNonNull(eventId);
            Objects.requireNonNull(productId);
            Objects.requireNonNull(amount);
            Objects.requireNonNull(status);
            if (eventId.isBlank() || productId.isBlank()
                    || amount.signum() < 0) {
                throw new IllegalArgumentException("Invalid payment");
            }
        }
    }

    record Stats(long count, BigDecimal sum) {
        Stats {
            Objects.requireNonNull(sum);
            if (count < 0) {
                throw new IllegalArgumentException("Negative count");
            }
        }

        static Stats zero() {
            return new Stats(0L, BigDecimal.ZERO);
        }

        static Stats one(BigDecimal amount) {
            Objects.requireNonNull(amount);
            return new Stats(1L, amount);
        }

        Stats merge(Stats other) {
            return new Stats(
                Math.addExact(count, other.count),
                sum.add(other.sum)
            );
        }

        Optional<BigDecimal> average() {
            if (count == 0) {
                return Optional.empty();
            }
            return Optional.of(
                sum.divide(
                    BigDecimal.valueOf(count),
                    2,
                    RoundingMode.HALF_UP
                )
            );
        }
    }

    static Payment payment(
            String eventId, String productId,
            String amount, Status status) {
        return new Payment(
            eventId, productId, new BigDecimal(amount), status
        );
    }

    static Map<String, Stats> aggregate(
            List<Payment> accepted, boolean parallel) {
        var stream = parallel
            ? accepted.parallelStream()
            : accepted.stream();

        return stream.collect(Collectors.groupingBy(
            Payment::productId,
            TreeMap::new,
            Collectors.reducing(
                Stats.zero(),
                p -> Stats.one(p.amount()),
                Stats::merge
            )
        ));
    }

    public static void main(String[] args) {
        List<Payment> raw = List.of(
            payment("E01", "SP-A", "120.00", Status.PAID),
            payment("E02", "SP-B", "40.00", Status.PAID),
            payment("E03", "SP-A", "30.00", Status.PAID),
            payment("E04", "SP-A", "999.00", Status.PENDING),
            payment("E05", "SP-B", "60.00", Status.PAID),
            payment("E06", "SP-A", "50.00", Status.PAID),
            payment("E07", "SP-C", "20.00", Status.PAID),
            payment("E02", "SP-B", "40.00", Status.PAID)
        );

        // Dedup: same eventId and identical payload => replay;
        // same eventId and different payload => conflict.
        Map<String, Payment> distinctEvents = raw.stream()
            .collect(Collectors.toMap(
                Payment::eventId,
                Function.identity(),
                (first, replay) -> {
                    if (!first.equals(replay)) {
                        throw new IllegalStateException(
                            "Conflicting eventId: " + first.eventId()
                        );
                    }
                    return first;
                },
                LinkedHashMap::new
            ));

        List<Payment> paid = distinctEvents.values().stream()
            .filter(p -> p.status() == Status.PAID)
            .toList();

        Map<String, Stats> sequential = aggregate(paid, false);
        Map<String, Stats> parallel = aggregate(paid, true);

        // Merge operations use exact arithmetic within the data domain.
        if (!sequential.equals(parallel)) {
            throw new IllegalStateException(
                "Parallel aggregation mismatch"
            );
        }

        System.out.println("raw=" + raw.size());
        System.out.println("uniqueEvents=" + distinctEvents.size());
        System.out.println("paid=" + paid.size());

        sequential.forEach((product, stats) ->
            System.out.println(
                product + ": count=" + stats.count()
                    + ", sum=" + stats.sum()
                    + ", average=" + stats.average().orElseThrow()
            )
        );

        Stats grand = sequential.values().stream()
            .reduce(Stats.zero(), Stats::merge);

        System.out.println(
            "grand: count=" + grand.count()
                + ", sum=" + grand.sum()
                + ", average=" + grand.average().orElseThrow()
        );

        // An empty input still has a well-defined overall aggregate result.
        Stats empty = List.<Stats>of().stream()
            .reduce(Stats.zero(), Stats::merge);
        System.out.println("empty=" + empty
            + ", averagePresent=" + empty.average().isPresent());
    }
}
~~~

Expected primary output:

~~~text
raw=8
uniqueEvents=7
paid=6
SP-A: count=3, sum=200.00, average=66.67
SP-B: count=2, sum=100.00, average=50.00
SP-C: count=1, sum=20.00, average=20.00
grand: count=6, sum=320.00, average=53.33
empty=Stats[count=0, sum=0], averagePresent=false
~~~

### Takeaways from the Program

1. **`Stats.zero()` is the identity element:** `merge(Stats.zero(), s)` and `merge(s, Stats.zero())` produce the exact same state value as `s`.
2. **`Stats.merge` is associative:** With `BigDecimal` addition not applying rounding `MathContext` at intermediate steps and `long` counts without overflow, any parenthesization of three `Stats` produces equivalent values.
3. **No division inside merge:** Division for average occurs only after all states are merged.
4. **Immutable `record`s:** No shared objects are mutated across `parallelStream` branches, preventing shared-state bugs.
5. **`Math.addExact`:** If counts exceed `long`, it throws rather than silently overflowing; for massive volumes, switch types or bound counting scopes.
6. **Separate dedup from grouping:** Replaying E02 does not create two `PAID` payments; grouping by `productId` does not replace `eventId` deduplication.
7. **`TreeMap`:** Output prints products in stable order, though this does not replace merge properties or business ordering semantics.
8. **Never assume parallel is faster:** Task splitting, creating partial maps, and merging add overhead; benchmark on actual data sizes and configurations.

**Note on `BigDecimal` representation:** Decimal addition that is exact in numeric value can produce different `scale` representations when sources use different scales. This example uses amounts with two decimal places for consistent output. For scale-sensitive contracts, normalize scale at ingress and compare numeric values/representations per published rules.

## 7. Role of Identity in the Three Forms of `reduce`

### 7.1. Single-Argument `reduce`: No Identity Supplied

A Stream can reduce with a binary operator and return an `Optional`:

~~~java
Optional<BigDecimal> maybeSum =
    amounts.stream().reduce(BigDecimal::add);
~~~

If the source is empty, the result is **`Optional.empty`**. This is useful when you do not want to silently treat “no measurements” as “sum of measurements equals 0”.

### 7.2. `reduce` with Identity: Always Returns a Result

~~~java
BigDecimal sum = amounts.stream().reduce(
    BigDecimal.ZERO,
    BigDecimal::add
);
~~~

On an empty source, the result is `0`. This fits the mathematical **empty sum**. Yet if the metric is “minimum temperature” and an app picks `0` as the identity, an empty result can be misleading or wrong.

**An identity element is not merely a convenient default value.** It must satisfy both identity equations for every valid element.

### 7.3. Three-Argument `reduce`: Accumulator and Combiner Must Agree

Java Stream also provides a reduction taking an identity of type `U`, an accumulator folding `T` into `U`, and a combiner merging two `U` states.

Example summing `PAID` amounts with `(sum, count)` state:

~~~java
Stats all = paid.parallelStream().reduce(
    Stats.zero(),
    (stats, payment) -> stats.merge(Stats.one(payment.amount())),
    Stats::merge
);
~~~

Here:

- **identity** is `Stats.zero()`.
- **accumulator** maps a payment to `Stats.one` and merges it.
- **combiner** merges two `Stats`, and must be associative and consistent with how the accumulator builds state.

If an invalid identity is supplied or accumulator and combiner disagree semantically, results can diverge when switching from sequential to parallel streams. Crucially, the combiner must validly merge states produced by the accumulator; you cannot construct partial state one way and merge it another.

### Anti-Pattern: Passing a Non-Identity Seed Repeated Across Partitions

Suppose you want a sum and accidentally pass `10` as the identity:

~~~java
int wrong = values.parallelStream().reduce(
    10,
    Integer::sum
);
~~~

Identity `10` is **not neutral** under addition. When `parallelStream` spawns multiple partial reductions, seed `10` can be added **multiple times**, yielding different and wrong answers. Even sequentially, the result is wrong by 10. Use `0`:

~~~java
int correct = values.parallelStream().reduce(
    0,
    Integer::sum
);
~~~

An identity element must satisfy the mathematical identity laws, not act as an offset to “seed prior period sales”. To include prior sales, represent them as **an independent state** merged exactly once per contract.

## 8. When to Use `reduce` vs. `collect`?

**`reduce`** suits operations producing **immutable** states or operands safely combined associatively. **`collect`** suits **accumulating mutable state** such as `ArrayList`, `Map`, or a mutable multi-field counter.

Do not use `reduce` with a shared `ArrayList` while mutating the identity object via `add`, especially in `parallelStream`:

~~~java
// DO NOT DO THIS: mutates a List used as identity,
// violating parallel reduction contracts.
List<String> unsafe = values.parallelStream().reduce(
    new ArrayList<>(),
    (list, x) -> {
        list.add(x);
        return list;
    },
    (left, right) -> {
        left.addAll(right);
        return left;
    }
);
~~~

The snippet above is an **anti-pattern**—never ship it to production. A mutable identity can be shared across tasks, and the combiner may attempt to merge an object with itself; parallel execution is unsafe.

For lists, use an appropriate `Collector`:

~~~java
List<String> safe = values.parallelStream()
    .collect(Collectors.toList());
~~~

Or if an unmodifiable `List` is desired:

~~~java
List<String> snapshot = values.stream().toList();
~~~

For high-performance mutable statistical state, use **`Collector.of`** so each branch gets its own accumulator container, a clean merge method, and a finisher producing an immutable value:

~~~java
static final class MutableStats {
    long count;
    BigDecimal sum = BigDecimal.ZERO;

    void add(Payment p) {
        count = Math.addExact(count, 1L);
        sum = sum.add(p.amount());
    }

    MutableStats merge(MutableStats other) {
        count = Math.addExact(count, other.count);
        sum = sum.add(other.sum);
        return this;
    }

    Stats finish() {
        return new Stats(count, sum);
    }
}

// Placed in the same class as Payment and Stats from the earlier example.
Stats result = paid.parallelStream().collect(
    Collector.of(
        MutableStats::new,
        MutableStats::add,
        MutableStats::merge,
        MutableStats::finish
    )
);
~~~

To compile this snippet inside the example, add `import java.util.stream.Collector;`. `Collector` allocates a separate container from `supplier` for each accumulation branch; it does not share one global `MutableStats` instance. The combiner on mutable containers must merge cleanly without losing records.

**When adapting code into a parallel collector**, never blindly add `CONCURRENT` or `UNORDERED` characteristics if the accumulator/semantics do not genuinely satisfy them. A collector producing right sequential output does not guarantee thread-safety when multiple threads mutate one container concurrently.

## 9. Associativity Does Not Make Every Operation Distributed-Safe

### 9.1. String Concatenation: Associative but Not Commutative

Joining “A”, “B”, “C” in sequence:

~~~text
("A" + "B") + "C" = "ABC"
"A" + ("B" + "C") = "ABC"
"B" + "A" + "C" = "BAC"
~~~

Regrouping parentheses is safe; reordering operands is not. If the business needs processing steps in chronological order, retain a deterministic sort key (`sequence`/`eventTime` with tie-breaker) instead of merging lists in worker completion order.

### 9.2. Subtraction and Division: Not Associative

~~~text
(10 - 3) - 2 = 5
10 - (3 - 2) = 9
~~~

A reduction using subtraction can change results whenever the engine regroups partitions differently. If the business truly needs “initial value − sum of subsequent values”, model the state and operation explicitly rather than treating subtraction as a freely associative reduce.

For instance, **profit = revenue − cost** can be implemented with `(revenueSum, costSum)` state, merging each component via addition and subtracting at finalization. There is no need to chain non-associative subtractions.

### 9.3. Averages, Ratios, and Percentages

Averages, success rates, and average unit prices are **derived metrics** from suitable sums/counts. For example, success rate:

\[
\mathrm{successRate}=
\frac{\mathrm{successCount}}{\mathrm{totalCount}}.
\]

Combining an 80% rate from 10 requests and a 95% rate from 1,000 requests via simple arithmetic mean is wrong. Merge `successCount` and `totalCount`, then divide.

### 9.4. Distinct Element Counts

If two partitions contain the same `customerId`, **summing per-partition distinct counts** double-counts customers. You can store ID sets and merge by set union:

\[
A\cup B\cup C.
\]

Set union is associative with the empty set as identity. However, keeping exact `HashSet`s at very high cardinality consumes substantial RAM/state. Mergeable sketches like HyperLogLog provide **approximate distinct counts**; sketches must share compatible hash configs/algorithms and carry statistical error—never use them as an authoritative per-transaction filter.

### 9.5. `p95`, Median, Top-K

- **Median or `p95`:** The median of two medians is not the global median. Keep exact data or use histograms/sketches with proper merge mechanics; document error bounds.
- **Top-K:** A merge algorithm must define weights, tie-breaking rules, and candidate sets. Simply grabbing each partition's top-K and merging in arrival order may fail for certain objectives/configs; verify the algorithm before assuming associativity.
- **First/last:** Typically requires `eventTime`/`sequence` ordering or a reliable total order. “Arrived first at worker” does not define a stable distributed result.

**Principle:** If you only have the final metric value without **mergeable state containing enough information**, never assume direct merging works.

## 10. Computer Arithmetic Can Break Associativity Expectations

### 10.1. `double` Is Not Bit-for-Bit Associative

In real arithmetic, addition is associative. In IEEE 754 floating point, rounding after each addition can make results depend on grouping order.

Illustration with `double`:

~~~java
double a = 1e16;
double b = -1e16;
double c = 1.0;

double left = (a + b) + c;   // 1.0
double right = a + (b + c);  // 0.0
~~~

On the right branch, `b + c` rounds back to `-1e16` because `1.0` is too small relative to `b`'s magnitude at `double` precision. Consequently, parallel reduction engines can differ in trailing digits when merge trees vary.

Options:

- For money, use `BigDecimal` or **integers in the smallest unit** per contract (with overflow checks).
- For physical measurements using `double`, set error tolerances and consider compensated summation like Kahan/Neumaier where appropriate; **do not assume** every compensated summation shares identical parallel merge properties with plain addition.
- Test boundary values, large magnitude gaps, `NaN`, `infinity`, `+0`, and `-0` if the input domain allows them.
- Never compare floating-point outputs with bit-for-bit `equals` when specs specify tolerances; yet never use tolerance to hide algorithmic bugs.

### 10.2. Integer Overflow

In Java, `long` addition can wrap around if unchecked. Modular wrap-around arithmetic retains certain algebraic properties at the bit level, yet **is no longer a valid business integer sum**.

Use `Math.addExact` when overflow cannot be tolerated, or `BigInteger` for counts when volume genuinely exceeds `long`. Associativity helps only when values stay within valid domains and arithmetic policies match.

### 10.3. `BigDecimal` and Rounding

`BigDecimal.add` without `MathContext` performs exact decimal value addition within resource limits. However, divisions, multiplications with `MathContext`, and `setScale` at **intermediate steps** can yield results sensitive to grouping order.

For example:

- One partition rounds its sum to whole dollars before merging.
- Another partition keeps cents and rounds only after summing.
- Merged results can differ.

Maintain published internal precision/scale and round at contracted output boundaries. If monetary inputs mix currencies, do not sum directly even with exact `BigDecimal`: **the business unit is still wrong**.

## 11. Identity Element and Empty Data in `GROUP BY`

A group with no records differs from a group whose records sum to 0.

| Metric | Empty set | Suggested representation |
| --- | --- | --- |
| Total sum | `0` by empty-sum definition | `0`, optionally paired with `count=0` |
| Count | `0` | `0` |
| Average | Undefined | Contracted `Optional.empty`/`null` |
| Min | Undefined if no values | `Optional.empty` |
| Max | Undefined if no values | `Optional.empty` |
| Distinct set | Empty set | `Set.empty` |
| Any errors? (OR) | `false` | `false` |
| All valid? (AND) | `true` by vacuous truth | `true`, though check reporting meaning |

An important SQL detail:

~~~sql
SELECT
    product_id,
    COUNT(*) AS row_count,
    COUNT(amount) AS amount_count,
    SUM(amount) AS amount_sum,
    AVG(amount) AS amount_avg
FROM payments_clean
WHERE status = 'PAID'
GROUP BY product_id;
~~~

In standard SQL, **`COUNT(*)`** counts all rows in the group, **`COUNT(amount)`** counts rows with non-`NULL` `amount`, while **`SUM(amount)`** and **`AVG(amount)`** ignore `NULL` per SQL aggregate semantics. When no records match, **`GROUP BY` does not emit an “empty” product row** unless joined against a dimension catalog table. Also, `SUM` over no non-null values returns `NULL` in SQL, rather than `0` like Java `reduce(identity, ...)`. To publish `0`, specify `COALESCE` rules and distinguish true zero from missing data.

For dashboards requiring every product even with zero transactions, drive keys from the product catalog and `LEFT JOIN` metrics onto it, with explicit rules for `0` vs. undefined. Never blindly turn every `NULL` into `0`.

## 12. Streaming: Time Windows and State Also Require Sound Merge Operations

In continuous streams, results are usually aggregated by **key + window**. For example, `PAID` total for `SP-A` in event-time window `[09:00, 09:05)`:

~~~text
Key: (productId=SP-A, window=[09:00,09:05))
State: Stats(sum, count)
Update: state := state.merge(Stats.one(amount))
~~~

**Event time** determines which window an event belongs to. **Processing time** is when the worker processes it, not necessarily matching event time. **Watermarks** signal event-time progress to trigger or close windows per policy; they do not guarantee the source has delivered every event.

### Late Events

Suppose a provisional result `SP-A = 200.00` was emitted for a window. Later, a `PAID` event of `10.00` belonging to that same window arrives late:

- If accepted within allowed lateness, the new state becomes `Stats(sum=210.00, count=4)` assuming prior `count=3`.
- The sink may receive a **full-window state upsert** with a new revision, or an incremental `10.00` delta applied exactly once.
- If the window is closed and immutable, route the event to a side output/correction path per policy. Never drop silently without counts/reasons.

Merging remains associative, yet final output correctness still depends on **data completeness**, closing policies, deduplication, and sink idempotency.

### Edits and Retracting Prior Effects

Associativity of addition does not automatically solve **updates/retractions**. If a payment of `120.00` is corrected to `110.00`:

\[
\Delta \mathrm{sum}=110-120=-10.
\]

If `count` was 1 and this amends the same payment, `count` does **not** increment. You must retain prior payment details to retract its effect or rebuild the group from the canonical log.

For **`sum`/`count`**, business-meaningful adjustments can be applied. For **`min`/`max`** or distinct sets, you cannot simply subtract a number to undo an item; you may need to retain multisets/detailed state or recompute.

Streaming must therefore distinguish **append-only events** from **changelog/update events** before choosing partial states and algorithms.

### State TTL and Replay

A 5-minute window does not necessarily imply a 5-minute deduplication TTL. If sources can replay after many hours, `eventId` dedup state must outlive replays or sinks must enforce idempotency independently. If window state expires while late corrections can still arrive, provide a backfill/rebuild flow instead of silently adding into a fresh history-less state.

## 13. Distributed Processing, Backpressure, and Aggregation Optimization

### 13.1. Local Combine Reduces Shuffle

If a worker reads 1 million rows across 100 products, it can locally aggregate into at most 100 `Stats` states to send across the network (assuming no extra window/key dimensions). That is a major payoff of associative merging with identity.

~~~mermaid
flowchart LR
    A["Source data: multiple partitions"] --> B["Validate + dedup"]
    B --> C["Partial aggregate by product/window"]
    C --> D["Shuffle compact state"]
    D --> E["Global merge"]
    E --> F["Finalize + publish"]
~~~

However, if merge logic is non-associative, local combines alter results. If non-commutative, shuffles can scramble order and require sequence preservation.

### 13.2. Hot Keys and Skewed Distributions

If 90% of transactions hit a single `productId`, that product's partition becomes a **hot key**. Two-stage local aggregation followed by global merging reduces load. Still, measure key counts, state sizes, shuffle bytes, and recovery behavior; never assume an optimization helps every distribution.

### 13.3. Backpressure

When sources emit faster than downstream consumes, buffers and state grow. Backpressure throttles ingestion at the cost of increased latency. Measure:

- Events received/sec vs. events aggregated/sec.
- End-to-end latency from source → window → publish.
- State size by product/window.
- Open window count, late events, and watermark lag.
- Shuffle volume, merge duration, and sink health.
- Checkpoint/restore times, retries, and compaction frequency.

These metrics separate **operational bottlenecks** from **mathematical bugs**. Even a mathematically sound merge can miss latency SLOs if state or shuffles grow too large.

## 14. Sound Merging on Bad Source Data Still Produces Wrong Results

Associativity guarantees consistency only for **merging the set of values fed into it**. It does not guarantee the input set itself is right.

Common failure modes:

| Issue | Impact | Mitigation |
| --- | --- | --- |
| Replayed same `eventId` | Sum and count inflate | Deduplicate or enforce idempotent effects |
| Missing events | Sum/count lower than actual | Monitor completeness, reconcile against source |
| Late events | Emitted window missing numbers | Allowed lateness / corrections |
| Source sends USD and VND in one `amount` column | Sum is meaningless | Group by currency or convert per contract |
| Unnormalized `productId` | Splits `SP-A` and `" SP-A "` into two groups | Normalize keys before grouping |
| One-to-many multi-table JOIN | Rows multiply, totals inflate | Check join cardinality and pre-aggregate |
| Wrong numeric type or overflow | Wrong results / crashes | `BigDecimal`, `Math.addExact`, range checks |
| Non-associative merge chosen | Results vary across partitions | Design alternative mergeable state |
| Non-identity seed | Partial aggregates add seed multiple times | Test identity and empty inputs |
| Sink appends on retry | Window ends up with multiple wrong rows | Upsert by window key/revision or transactional sink |

**Specifically:** if data has not been deduplicated, an associative `sum` dutifully adds replayed records as brand-new observations. The merge is mathematically valid yet violates the business contract.

## 15. Property-Based Verification, Not Just a Few Examples

A test suite should verify **algebraic laws** and **business invariants**.

### 15.1. Identity Tests

For various test states \(s\):

\[
merge(e,s)=s;\qquad merge(s,e)=s.
\]

Test empty state, single-element state, zero sums, negative sums if permitted by contract, large counts, and differing decimal scales.

### 15.2. Associativity Tests

For various triples of valid states:

\[
merge(merge(a,b),c)=merge(a,merge(b,c)).
\]

With `BigDecimal`, compare **numeric values** per scale/precision contract. With `double`, test within documented tolerance if approximation is accepted; never assert bit-for-bit equality.

### 15.3. Partitioning Tests

Split the deduplicated `PAID` set in different ways:

~~~text
partitioning 1: [all 6 events]

partitioning 2:
  [E01,E02,E03] + [E05,E06,E07]

partitioning 3:
  [E01] + [E02,E05] + [E03,E06,E07]

partitioning 4:
  [E01,E02,E03,E05,E06,E07] + []
~~~

Aggregate each slice and merge: all must yield **sum=320.00, count=6** and match per-product fixture totals. The empty slice verifies identity behavior when a partition has no data.

### 15.4. Verifying Average After Merge

Input `[10, 20, 100]` must produce state `(130,3)` and average `130/3` after rounding. Deliberately write a negative test demonstrating how averaging partial averages 15 and 100 gives the wrong 57.5.

### 15.5. Business Contract Tests

| Test | Expected result |
| --- | --- |
| Empty input | `Stats.zero`, average undefined |
| Single `PAID` event | Count 1, sum equals amount |
| Two events, different products | Two independent groups |
| Replay of E02 | Does not increment count/sum |
| `PENDING` event | Excluded from `PAID` statistics |
| Duplicate `eventId` with different payload | Raise conflict, do not pick arbitrarily |
| SP-A with three payments | Sum 200.00, count 3, avg 66.67 |
| Grand total | Sum 320.00, count 6, avg 53.33 |
| Differing partition splits | Identical final state after merge |
| Reversed input order | Sum/count unchanged in chosen arithmetic domain |
| Product ID with extra whitespace | Same group after contract normalization |
| Mixed currencies | Not summed directly |
| `long` count near limit | Does not silently overflow |
| `double` with extreme magnitudes | Order sensitivity explained |
| Window receives late event | Updated provisional/final per policy |
| Worker crash after sink write | Does not double logical effect |
| Repartition across workers | Merged state matches single-worker run |

### 15.6. Count and Sum Reconciliation

On the fixture:

\[
N_{\mathrm{raw}} = N_{\mathrm{unique}} + N_{\mathrm{replay}} = 7 + 1 = 8.
\]

\[
N_{\mathrm{unique}} = N_{\mathrm{PAID}} + N_{\mathrm{PENDING}} = 6 + 1 = 7.
\]

\[
\mathrm{sum}_{all}=\sum_{product}\mathrm{sum}_{product}
=200+100+20=320.
\]

\[
\mathrm{count}_{all}=\sum_{product}\mathrm{count}_{product}=3+2+1=6.
\]

Never sum rounded **averages** to derive system-wide average. With multiple currencies, reconcile per currency or under explicit conversion rules.

## 16. Recovery: Identity and Merging Are Distinct Commitments from Idempotency

A worker can properly aggregate a partition and crash right after writing state to the sink but before committing offsets. Upon recovery, that same partition may rerun.

If the sink simply runs `currentSum = currentSum + partialSum` without an idempotency key, totals get double-added. Ensure:

1. Every published partial state carries a proper **key/version**, such as `(productId, windowId, partialPartition, epoch)`.
2. Checkpoint state and read progress recover consistently.
3. Sinks use transactional writes, idempotent upserts, or snapshot replacement so replays do not duplicate effects.
4. When a partial aggregate is amended, emit a revision/retraction or recompute rather than adding it as a new group.
5. Results are reproducible from the same logical event set, `ruleVersion`, and cutoff for auditing.

**Associativity** allows confirmed states to merge along any valid tree. **Write-path idempotency** and **data completeness** ensure those states reflect business reality. Neither guarantee replaces the other.

## 17. Progressive Practice Exercises

### Exercise 1 — Identifying Monoids

For sum, multiplication, string concatenation, Set union, min, max, subtraction, and average, identify:

- Valid value type/domain.
- Whether an identity element exists.
- Whether associativity and commutativity hold.
- Edge cases: empty input, overflow, `NaN`, ordering.

**Pass criteria:** Do not pick 0 as identity for every operation, and do not equate associativity with commutativity.

### Exercise 2 — Explaining the Average-of-Averages Bug

Split `[10,20,100]` into `[10,20]` and `[100]`. Compute average directly from partial averages and explain why it is wrong. Construct `Stats(sum, count)`, merge, and then divide.

**Pass criteria:** Final result is 130/3, not 57.5.

### Exercise 3 — Java Stream API Practice

Implement or extend the Java example in Section 6. Add product `SP-D` with zero transactions and a valid `amount = 0` payment per contract. Design how the API represents empty state differently from a zero-valued observation.

**Pass criteria:** Sum, count, and average are accurate; never substitute 0 for an empty average without contract authorization.

### Exercise 4 — Writing a Custom `Collector`

Replace the immutable collector with a mutable collector featuring a dedicated supplier, accumulator, and combiner as in Section 8. Compare sequential and parallel streams across multiple input permutations.

**Pass criteria:** Accumulators are never shared across workers; merged results match within the valid arithmetic domain.

### Exercise 5 — Designing Non-Directly-Mergeable Metrics

Pick distinct customers, `p95` latency, or top-k products. Explain why you cannot add distinct counts or average partition `p95`s. Propose exact sets, histograms, or suitable mergeable sketches.

**Pass criteria:** Specify intermediate state, merge operator, units, error bounds if approximate, and validation against ground truth.

### Exercise 6 — Streaming, Late Events, and Corrections

Build a 5-minute event-time window, emit a provisional aggregate, then process a late payment and an event amending a prior transaction. Design `Stats` by `productId + windowId`, retraction, revisioning, and sink upserts.

**Pass criteria:** Final output matches batch recomputation from the same log and cutoff policy; no double-counting on replay.

### Exercise 7 — Distribution and Recovery

Split data across multiple partitions, run local combines and global merges; inject worker failures before and after sink writes; measure backpressure and latency.

**Pass criteria:** Logical counts, per-product amounts, and closed states match single-worker runs; metrics separate processing attempts from committed results.

## 18. Pre-Production Checklist for Aggregations

- [ ] Clearly define grouping keys and published metrics.
- [ ] Normalize keys, statuses, units, and currencies prior to grouping/aggregation.
- [ ] Deduplicate replayed deliveries prior to addition if required by contract.
- [ ] Define **intermediate state** types, not only final output types.
- [ ] Ensure state merge has closure, associativity, and the right identity element.
- [ ] Distinguish associativity from commutativity and observation order.
- [ ] Verify Stream API accumulator, combiner, and identity compatibility.
- [ ] For mutable state, use a proper `Collector` and never share containers unsafely.
- [ ] Finalize averages/ratios from `sum`/`count`; never merge ratios directly.
- [ ] Define explicit empty/merge semantics for `min`/`max`, distinct, and percentiles.
- [ ] Control precision, rounding, overflow, and computer arithmetic edge cases.
- [ ] Test empty inputs and empty partitions.
- [ ] Test associativity, identity, and partition invariance on representative data.
- [ ] Ensure batch jobs track snapshots, `ruleVersion`, and idempotent reruns.
- [ ] Ensure streaming defines windows, event time, watermarks, allowed lateness, TTL, and correction policies.
- [ ] Ensure distributed jobs partition properly, mitigate hot keys, and handle backpressure.
- [ ] Coordinate state, checkpoints/offsets, and sinks to prevent retry double-counting.
- [ ] Reconcile results from logical source to published tables.

**Key takeaway:** Associativity enables **merging partitions without changing mathematical values**, the identity element enables **initializing and merging empty sets**, while commutativity governs **whether ordering may vary**. In DATA_PROCESSING, this trio guides how you write `reduce`, `collect`, `groupingBy`, local combines, and distributed pipelines. Choose the right mergeable state—such as `(sum, count)` instead of average—and combine it with data contracts, deduplication, windows, checkpoints, and idempotent sinks so outputs are accurate, verifiable, and safely recoverable.
