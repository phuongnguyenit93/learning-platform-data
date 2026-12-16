# Building a Custom Collector and Proving the Merge Is Correct

When processing data with the **Java Stream API**, simple calculations such as counting, summing, or grouping are already available in `Collectors`. Yet some requirements are specialized: computing **sum, count, min, and max in a single pass**, counting frequencies under custom rules, or producing an immutable summary report without retaining all input records. In such cases, we can build a **custom Collector**.

Writing a collector that works on a sequential `stream()` is not enough. Java can split the source into multiple parts, create multiple accumulators, process them independently, and call **combiner** to merge them in various ways. If the combiner violates algebraic laws, a collector that seems to work normally can lose data, miscount, or return wrong answers when using `parallelStream()`.

This lesson belongs to the **Collector** chapter of the **FUNCTIONAL_PROGRAMMING** module. We connect the Java API to functional thinking: **higher-order functions, immutable data at boundaries, associative merges, identity elements, reasoning about side effects, and trade-offs of parallelization**. The goal is not only writing `Collector.of(...)`, but knowing **why the merge is correct**.

> **Environment:** Examples use Java 17 or later. `Collector` and `Collector.of` have existed since Java 8; `record` used in examples is from Java 16. Small examples may reuse type names and are meant to be understood independently as needed.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish `Collector<T,A,R>` from `Stream.collect(...)`, understanding the roles of element type `T`, accumulation state `A`, and final result `R`.
2. Build collectors from **supplier, accumulator, combiner, finisher** and declare **characteristics** accurately.
3. Write a statistical collector whose mutable state **lives strictly inside the collection**, returning an immutable result.
4. Prove **identity**, **associativity**, **compatibility** with the accumulator, and finisher stability using a mathematical abstraction model.
5. Detect broken combiners: dropping the right branch, adding phantom elements, merging unweighted averages, or relying on unguaranteed ordering.
6. Distinguish `UNORDERED`, `CONCURRENT`, and `IDENTITY_FINISH`, especially never equating *parallel* with *thread-safe*.
7. Write tests splitting the source into two/three segments, comparing sequential vs. parallel results, and understanding the limits of property-based testing.
8. Choose between a custom collector, `Collectors.groupingBy`, `reducing`, `teeing`, or a loop based on real needs.

## 2. What Problem Does a Collector Solve?

A Stream typically has three stages:

~~~text
Source -> Intermediate (filter/map/flatMap) -> Terminal (collect)
~~~

`collect` is a **terminal operation** folding elements that flowed through the pipeline into a result:

~~~java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

record Product(String category, String sku, long price) {}

List<Product> products = List.of(
    new Product("book", "B-1", 20_000),
    new Product("pen", "P-1", 5_000),
    new Product("book", "B-2", 30_000)
);

Map<String, Long> counts = products.stream()
    .collect(Collectors.groupingBy(
        Product::category,
        Collectors.counting()
    ));

System.out.println(counts); // {book=2, pen=1}, key order not guaranteed.
~~~

`Collectors.groupingBy` and `Collectors.counting` already describe how to create buckets, accumulate, and return results. If the requirement is simply counting by group, **do not reinvent a new collector**. However, when combining multiple statistics in one pass or optimizing a specialized structure, understanding how collectors are built is valuable.

### A Collector Is Not a List

`Collector` is **a specification of the collection process**, not a pre-filled data container:

~~~java
Collector<String, ?, List<String>> specification =
    Collectors.toList();

List<String> result = List.of("An", "Bình")
    .stream()
    .collect(specification);
~~~

`specification` can serve as a description for **different `collect` runs**, provided the collector is designed properly. Each execution must get fresh accumulators created by `supplier`; never hold a global mutable container and treat it as the shared result across collections.

## 3. The `Collector<T, A, R>` Signature

In Java:

~~~java
import java.util.stream.Collector;

// Reading at the type level:
Collector<T, A, R>
~~~

The three type parameters mean:

| Parameter | Role | Statistics example |
|---|---|---|
| `T` | Element type from the Stream | `Long` |
| `A` | Internal accumulation container type | `StatsBox`, may be mutable |
| `R` | Final public result type | Immutable `Stats` record |

`A=R` is not required. In many solid designs, `A` is a **mutable builder** optimized for updates, while `R` is an **immutable snapshot** convenient for reasoning.

### Four Functions and Characteristics Set

A collector has:

1. **Supplier:** `() -> A` — creates an initial accumulation container.
2. **Accumulator:** `(A,T) -> void` — updates a container with one element.
3. **Combiner:** `(A,A) -> A` — merges two containers holding processed data partitions.
4. **Finisher:** `A -> R` — transforms accumulation state into the final result.
5. **Characteristics:** provides semantic metadata so the Stream runtime can choose an execution strategy.

~~~mermaid
flowchart TD
    S["Stream<T>"] --> P{"Split into parts for processing"}
    P --> A1["supplier() -> A₁"]
    P --> A2["supplier() -> A₂"]
    A1 --> C1["accumulator(A₁, T) many times"]
    A2 --> C2["accumulator(A₂, T) many times"]
    C1 --> M["combiner(A₁, A₂) -> A"]
    C2 --> M
    M --> F["finisher(A) -> R"]
    F --> R["Result R"]
~~~

The diagram depicts **one possible execution**, not a promise that the runtime always creates exactly two accumulators. On sequential streams, the combiner often need not be called. On parallel streams, container count and merge-tree shape can vary.

## 4. `Collector.of`: How to Assemble a Collector

`Collector.of` overloads accept the four functions as method references or lambdas:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collector;

static Collector<String, ?, List<String>> copyToList() {
    return Collector.of(
        ArrayList::new,      // Supplier<List<String>>
        List::add,           // BiConsumer<List<String>, String>
        (left, right) -> {   // BinaryOperator<List<String>>
            left.addAll(right);
            return left;
        }
    );
}

List<String> result = List.of("A", "B", "C")
    .parallelStream()
    .collect(copyToList());
~~~

This example is only to show structure; in real applications, `Collectors.toList()`, `Collectors.toCollection(ArrayList::new)`, or `Stream.toList()` are usually clearer.

The overload with only supplier, accumulator, and combiner **uses the accumulated container as the final result**: `A=R` with the `IDENTITY_FINISH` characteristic. When `A` differs from `R`, supply a finisher:

~~~java
import java.util.List;

static Collector<String, ?, List<String>> unmodifiableCopy() {
    return Collector.of(
        ArrayList::new,
        List::add,
        (left, right) -> {
            left.addAll(right);
            return left;
        },
        List::copyOf
    );
}
~~~

`List.copyOf` in the finisher builds an unmodifiable list. Because `A` is `ArrayList` while the published result is a protected `List`, **`IDENTITY_FINISH` must not be declared**.

## 5. Law Model: Do Not Start from Java Code

Let \(X\) and \(Y\) be two finite sequences of elements. Let:

- \(e = \operatorname{supplier}()\): empty container.
- \(\operatorname{fold}(X)\): a fresh container receiving elements of \(X\) sequentially via the accumulator.
- \(a\otimes b\): the **semantically observed** result of the combiner on two partial results.
- \(\alpha(a)\): the summary content/semantics represented by container \(a\).

We want **splitting the source and merging** to match **processing the whole source**, under the defined equivalence relation:

\[
\alpha(\operatorname{fold}(X\mathbin{+\!\!+}Y))
=
\alpha(\operatorname{combine}(\operatorname{fold}(X),\operatorname{fold}(Y))).
\]

Here \(+\!\!+\) denotes **sequence concatenation**, not numeric addition; containers are created **independently** when checking laws. The overall goal is that for every valid partitioning of a source, the final result has the same semantics.

To achieve stability, we need:

1. **Identity:** the empty container is the neutral element under merging.
2. **Associativity:** parenthesizing the merge tree differently does not change semantics.
3. **Compatibility:** single-element accumulator and partial-result combiner must describe the same computation.
4. **Finisher:** interprets the final state into the right result without depending on an unguaranteed scheduling order.

Laws are understood in terms of **result equivalence**, not Java reference equality `a == b`. A combiner may **mutate the left container** and return it; that remains valid if result semantics are preserved.

## 6. Broken Example: Why Sequential Passes While Parallel Fails?

Consider a counting collector:

~~~java
import java.util.stream.Collector;

static Collector<String, long[], Long> wrongCount() {
    return Collector.of(
        () -> new long[1],
        (box, item) -> box[0]++,
        (left, right) -> left, // WRONG: completely drops right branch.
        box -> box[0]
    );
}
~~~

On a sequential stream, the initial container receives every element, so it can appear to give the right answer:

~~~java
long sequential = java.util.stream.Stream.of("A", "B", "C")
    .collect(wrongCount()); // Likely 3.
~~~

Yet if the source is split:

~~~text
Left branch processes ["A", "B"] -> count = 2
Right branch processes ["C"]     -> count = 1
Combiner returns left branch     -> count = 2  (wrong: must be 3)
~~~

Never rely on one run of `parallelStream()` happening to pass or fail: splitting depends on runtime and source size. The bug **can be proven directly** from the combiner discarding the right branch.

### Correct Combiner for the Counting Example

~~~java
static Collector<String, long[], Long> correctCount() {
    return Collector.of(
        () -> new long[1],
        (box, item) -> box[0]++,
        (left, right) -> {
            left[0] += right[0];
            return left;
        },
        box -> box[0]
    );
}
~~~

Merging relies on **adding counts**. As long as total element count stays within the countable range without contract-breaking overflow, addition has **identity 0** and **associativity**. Still, if you only need to count, `Stream.count()` is far simpler.

## 7. Complete Example: Single-Pass Statistics

We want to collect a sequence of `long` integers into:

- Element count.
- **Exact** sum using `BigInteger` so adding many signed `long` values never overflows.
- Minimum and maximum values.
- Final result as a `record`, never exposing the mutable container.

For an empty stream, `count = 0`, `sum = 0`; min/max do not exist, so use `OptionalLong.empty()`.

### Full Code

~~~java
import java.math.BigInteger;
import java.util.List;
import java.util.Objects;
import java.util.OptionalLong;
import java.util.stream.Collector;

public class StatisticsCollectors {
    public record Stats(
        long count,
        BigInteger sum,
        OptionalLong min,
        OptionalLong max
    ) {}

    private static final class StatsBox {
        private long count = 0L;
        private BigInteger sum = BigInteger.ZERO;
        private Long min = null;
        private Long max = null;

        private void add(Long boxed) {
            long value = Objects.requireNonNull(boxed, "value");
            count = Math.addExact(count, 1L);
            sum = sum.add(BigInteger.valueOf(value));
            min = min == null ? value : Math.min(min, value);
            max = max == null ? value : Math.max(max, value);
        }

        private StatsBox merge(StatsBox right) {
            count = Math.addExact(count, right.count);
            sum = sum.add(right.sum);

            if (right.min != null) {
                min = min == null
                    ? right.min
                    : Math.min(min, right.min);
            }
            if (right.max != null) {
                max = max == null
                    ? right.max
                    : Math.max(max, right.max);
            }
            return this;
        }

        private Stats finish() {
            return new Stats(
                count,
                sum,
                min == null
                    ? OptionalLong.empty()
                    : OptionalLong.of(min),
                max == null
                    ? OptionalLong.empty()
                    : OptionalLong.of(max)
            );
        }
    }

    public static Collector<Long, ?, Stats> statsCollector() {
        return Collector.of(
            StatsBox::new,
            StatsBox::add,
            StatsBox::merge,
            StatsBox::finish,
            Collector.Characteristics.UNORDERED
        );
    }

    public static void main(String[] args) {
        List<Long> values = List.of(7L, -2L, 9L, 7L);

        Stats serial = values.stream().collect(statsCollector());
        Stats parallel = values.parallelStream()
            .collect(statsCollector());

        System.out.println(serial.equals(parallel)); // true
        System.out.println(serial.count());           // 4
        System.out.println(serial.sum());             // 21
        System.out.println(serial.min().orElseThrow()); // -2
        System.out.println(serial.max().orElseThrow()); // 9
    }
}
~~~

Note the design choices:

1. `StatsBox` is **mutable yet private**, used strictly during accumulation. This is **encapsulated** mutation, which does not turn the whole pipeline into an external side-effecting operation.
2. `Stats` is a record holding `long`, `BigInteger`, and `OptionalLong` — values that cannot be mutated through this API.
3. `StatsBox::new` creates a **fresh container whenever the runtime needs an accumulation partition**.
4. `StatsBox::add` takes each element and updates the accumulator.
5. `StatsBox::merge` merges two containers, retaining all aggregated content from both.
6. `StatsBox::finish` publishes an immutable snapshot without keeping a reference to `StatsBox`.
7. `UNORDERED` is valid here because count, sum, min, and max **do not depend on value order**.
8. **Do not** declare `CONCURRENT` because `StatsBox` is not guarded for multiple threads calling `add` concurrently on **the same instance**.
9. **Do not** declare `IDENTITY_FINISH` because `A=StatsBox` and `R=Stats` are two distinct types.

`Math.addExact` on `count` fails if the count exceeds `Long.MAX_VALUE`. The proofs below assume a finite source whose element count stays within that bound. Since counts are non-negative, every intermediate sum of disjoint partitions also stays within the total element count. Total value uses `BigInteger`, avoiding grouping-dependent overflow errors.

## 8. Defining Container Semantics Before Proving Laws

For a finite sequence \(X=[x_1,\ldots,x_n]\), define:

\[
\sigma(X)=\left(
n,\ \sum_{i=1}^{n}x_i,\
\min(X),\ \max(X)
\right).
\]

For the empty sequence:

\[
\sigma([])=(0,0,\bot,\bot),
\]

where \(\bot\) means "no min/max value yet". In Java, \(\bot\) inside `StatsBox` is local `null`; in the public result it is `OptionalLong.empty()`.

Define merging two summaries:

\[
(n_1,s_1,m_1,M_1)\ \otimes\
(n_2,s_2,m_2,M_2)
=
(n_1+n_2,\ s_1+s_2,\
\min^*(m_1,m_2),\ \max^*(M_1,M_2)).
\]

Where:

- \(\min^*(\bot,x)=x\), \(\min^*(x,\bot)=x\); if both hold numbers, take min.
- \(\max^*\) works symmetrically taking max.
- If both sides are \(\bot\), the corresponding result remains \(\bot\).

This is a **summary merge**, not concatenating the original lists. What matters is the meaning of the 4-tuple, not which Java object stores them.

## 9. Proving the Identity Law

Let the identity element be:

\[
e=(0,0,\bot,\bot).
\]

For any summary \(a=(n,s,m,M)\):

\[
e\otimes a
=(0+n,\ 0+s,\ \min^*(\bot,m),\ \max^*(\bot,M))
=a.
\]

Similarly:

\[
a\otimes e=a.
\]

In code:

~~~java
StatsBox empty = new StatsBox();
StatsBox values = new StatsBox();
values.add(7L);
values.add(-2L);

Stats combined = empty.merge(values).finish();
// combined has count=2, sum=5, min=-2, max=7.
~~~

In this law check, `empty` is mutated to become the merged container, which **does not violate** the identity law: content after merging matches `values`. It does not require `empty == values` or equal object identity.

**Testing discipline:** create fresh containers for every test branch. Because `merge` mutates its receiver, reusing an already-merged `StatsBox` in another trial can corrupt the test itself.

## 10. Proving the Associativity Law

We need to prove:

\[
(a\otimes b)\otimes c
=a\otimes(b\otimes c)
\]

in terms of **statistical value** for any three valid states.

Checking each component:

1. **Count:** \((n_a+n_b)+n_c=n_a+(n_b+n_c)\) within non-overflowing count domain.
2. **Sum:** `BigInteger` addition is exact and associative.
3. **Min:** \(\min(\min(a,b),c)=\min(a,\min(b,c))\), including when some segments are empty thanks to \(\bot\).
4. **Max:** analogous associativity of `max`.

Thus the 4-tuple is associative component-wise. The Java runtime can pick any merge tree and still obtain **the exact same final statistics**.

~~~text
Grouping 1: (A ⊗ B) ⊗ C

        A        B        C
         \      /
          A ⊗ B
             \        /
              (A ⊗ B) ⊗ C

Grouping 2: A ⊗ (B ⊗ C)

        A        B        C
                  \      /
                   B ⊗ C
             \         /
              A ⊗ (B ⊗ C)
~~~

The diagram shows logical grouping only; in a mutable implementation, each branch must have **its own container** before merging. If all three variables pointed to one container, the test would no longer be an independent three-way merge.

## 11. Proving Compatibility with the Accumulator

Identity and associativity allow merging summaries, yet one more question remains: **is the accumulator actually producing those exact summaries?**

For a single element \(x\), define the singleton summary:

\[
\sigma([x])=(1,x,x,x).
\]

`StatsBox.add(x)` updates:

- `count` increments by 1.
- `sum` adds `x`.
- `min` takes the minimum of old value and `x`.
- `max` takes the maximum of old value and `x`.

Therefore:

\[
\alpha(\operatorname{accumulate}(a,x))
=\alpha(a)\otimes\sigma([x]).
\]

Starting from `supplier()` representing \(e\), repeating for \(x_1,x_2,\ldots,x_n\) gives:

\[
\alpha(\operatorname{fold}(X))
=\sigma(X).
\]

From the definition of \(\otimes\):

\[
\sigma(X\mathbin{+\!\!+}Y)
=\sigma(X)\otimes\sigma(Y).
\]

Thus:

\[
\operatorname{finish}(\operatorname{fold}(X\mathbin{+\!\!+}Y))
\equiv
\operatorname{finish}(
\operatorname{combine}(
\operatorname{fold}(X),\operatorname{fold}(Y))).
\]

That is why **splitting the source to process independently and merging back** matches the final result. This is the exact argument needed when building a collector for parallel Streams.

## 12. Equivalence Does Not Mean Comparing Two Objects with ==

With mutable collectors, two separately created containers almost certainly have **different object identities**. Results of different merge paths can also allocate distinct objects.

~~~java
Stats fromSingle = List.of(1L, 2L, 3L)
    .stream()
    .collect(statsCollector());

Stats fromParallel = List.of(1L, 2L, 3L)
    .parallelStream()
    .collect(statsCollector());

System.out.println(fromSingle == fromParallel);     // false, two separate records.
System.out.println(fromSingle.equals(fromParallel)); // true.
~~~

`Stats` is a record with value-based components, so `equals` expresses appropriate content equivalence here. For a `Map` result, compare contents via `Map.equals`; for lists, check **content and order** if ordering is part of the contract. If a container holds arrays, default array `equals` does not deep-compare elements.

Collector laws require an **observable equivalence relation** appropriate to result `R`, not "same memory address".

## 13. Counterexample: Average of Averages

Suppose each branch stores a local average:

~~~text
Branch A: [1, 3] -> average = 2
Branch B: [10]   -> average = 10
~~~

Merging by averaging the two averages:

\[
\frac{2+10}{2}=6.
\]

Yet the true average of all three values is:

\[
\frac{1+3+10}{3}=\frac{14}{3}\approx4.67.
\]

**Mistake:** storing only `average` without **weight (`count`)**, then using `(a+b)/2` as combiner. When partitions have different sizes, the merge is wrong; furthermore, averaging two numbers is not associative itself.

### Correct Design: Retain Enough Information to Merge

Each container must store:

\[
(sum,\ count).
\]

Combiner:

\[
(s_1,n_1)\otimes(s_2,n_2)
=(s_1+s_2,n_1+n_2).
\]

Only in the finisher do we compute:

\[
average=\frac{sum}{count}\quad (count>0).
\]

If the source carries monetary amounts in minor units, use `BigInteger` for the sum and `BigDecimal` with explicit rounding rules for division. **Do not round averages per partition before merging**: necessary information has already been lost.

This is a core principle when designing `A`: **accumulation state must hold enough information to merge any two partitions**.

## 14. Counterexample: Combiner Adding a Phantom Element

~~~java
// Logically WRONG:
(left, right) -> {
    left.count += right.count + 1;
    return left;
}
~~~

If both containers are empty, merging returns count `1` instead of `0`:

\[
e\otimes e\neq e.
\]

It immediately violates the identity law. The more partitions are split, the more spurious increments accumulate.

A similar bug happens if `supplier` returns a counter initialized to `1` to "represent the first element", when the source may be empty and parallel partitions can be created arbitrarily. **Supplier must represent the empty state**, while the accumulator counts each actual element.

## 15. Second Collector Example: Frequency Table

Given `Stream<String>`, we want `Map<String,BigInteger>` counting occurrences of each word. A frequency map is a natural example of **per-key** associativity.

~~~java
import java.math.BigInteger;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.stream.Collector;

public class WordFrequencyCollector {
    static Collector<String, ?, Map<String, BigInteger>> frequency() {
        return Collector.of(
            () -> new HashMap<String, BigInteger>(),
            (counts, word) -> counts.merge(
                Objects.requireNonNull(word, "word"),
                BigInteger.ONE,
                BigInteger::add
            ),
            (left, right) -> {
                right.forEach((word, count) ->
                    left.merge(word, count, BigInteger::add)
                );
                return left;
            },
            counts -> Map.copyOf(counts),
            Collector.Characteristics.UNORDERED
        );
    }

    public static void main(String[] args) {
        List<String> words =
            List.of("java", "fp", "java", "stream", "fp", "java");

        Map<String, BigInteger> counts =
            words.parallelStream().collect(frequency());

        System.out.println(counts.get("java")); // 3
        System.out.println(counts.get("fp"));   // 2
        System.out.println(counts.get("stream")); // 1
    }
}
~~~

**Key points in the example:**

- `supplier` creates a fresh `HashMap`, never holding a shared map.
- `accumulator` increments a word's frequency; `null` words are explicitly rejected.
- `combiner` iterates over all key–count pairs on the right and adds them into the left map.
- `finisher` returns `Map.copyOf` so the internal mutable map never leaks.
- Results do not require key iteration order, so `UNORDERED` is declared.
- `CONCURRENT` is not declared because `HashMap` is unsafe when multiple threads update one instance simultaneously.

### Quick Proof

Let \(f_X(k)\) be the frequency of word \(k\) in sequence \(X\), defaulting to `0` if absent. The combiner performs:

\[
(f_X\otimes f_Y)(k)=f_X(k)+f_Y(k).
\]

Because `BigInteger` addition has identity 0 and associativity:

\[
((f_A\otimes f_B)\otimes f_C)(k)
=f_A(k)+f_B(k)+f_C(k)
=(f_A\otimes(f_B\otimes f_C))(k).
\]

This holds for **every key**, hence for the entire map. The accumulator adds `1` for the exact word processed, so merging partitions matches counting the whole source.

This is a **commutative merge** per key, so word order does not affect the final frequency map. Since `String` and `BigInteger` are immutable values, `Map.copyOf` also creates a snapshot unmodifiable through the Map API.

**Note:** for standard frequency counting, `Collectors.groupingBy(Function.identity(), Collectors.counting())` is easier to maintain. A custom collector makes sense when a different counter type, specialized result format, or justified optimization is needed.

## 16. Order-Dependent Collector: String Joining

Not every merge operation is commutative. String concatenation is **associative**, yet **not commutative**:

\[
("a"\mathbin{+\!\!+}"b")\mathbin{+\!\!+}"c"
="a"\mathbin{+\!\!+}("b"\mathbin{+\!\!+}"c"),
\]

whereas:

\[
"a"\mathbin{+\!\!+}"b"\neq"b"\mathbin{+\!\!+}"a".
\]

A collector joining tokens in encounter order:

~~~java
import java.util.List;
import java.util.StringJoiner;
import java.util.stream.Collector;

Collector<String, StringJoiner, String> joined = Collector.of(
    () -> new StringJoiner("|"),
    StringJoiner::add,
    StringJoiner::merge,
    StringJoiner::toString
);

String value = List.of("A", "B", "C")
    .parallelStream()
    .collect(joined);

System.out.println(value); // A|B|C
~~~

`StringJoiner.merge` preserves delimiters properly when merging two segments. We can view state as a **token sequence**, with `StringJoiner` as an efficient accumulation representation. Concatenating token sequences is associative with the empty sequence as identity.

However, **do not** declare `UNORDERED` because `"A|B|C"` differs from `"C|B|A"`. On a Stream with encounter order and a collector not marked unordered, the framework preserves ordered collection semantics, regardless of split points or merge-tree shapes.

`StringJoiner` is also not safe for multiple threads calling `add` concurrently on the same instance, so **do not** declare `CONCURRENT`.

### Do Not Use Arbitrary Joining Logic as a Combiner

~~~java
// WRONG if representing an ordered token sequence:
(left, right) -> {
    left.add(right.toString()); // Can corrupt delimiter behavior.
    return left;
}
~~~

With `StringJoiner`, use `merge` per its contract. If writing your own structure with separator/prefix/suffix, **prove** that merging preserves exact formatting across empty, single-element, and multi-element cases.

## 17. Three Collector Characteristics Must Be Declared Accurately

`Collector.Characteristics` are not decorative labels. They are **commitments to the runtime** about permitted execution strategies:

| Characteristic | Meaning | When is it valid? |
|---|---|---|
| `IDENTITY_FINISH` | Finisher can be skipped because `A` is already a contract-compatible `R` | Collector returns the accumulation container directly |
| `UNORDERED` | Collector result does not depend on encounter order | Count, sum, min/max, key frequencies |
| `CONCURRENT` | Multiple threads may safely call accumulator concurrently on the same container | Container/accumulator has proper synchronization or concurrency |

**No characteristic makes a collector right by wishful thinking.** A wrong declaration lets the engine choose an execution strategy your implementation cannot uphold.

### IDENTITY_FINISH

~~~java
Collector<String, ?, List<String>> mutableList =
    Collector.of(
        java.util.ArrayList::new,
        List::add,
        (left, right) -> {
            left.addAll(right);
            return left;
        }
    );
~~~

The three-function overload above uses an identity finisher. The result is the mutable list container. If you want the finisher to convert `ArrayList` via `List.copyOf`, **do not** declare `IDENTITY_FINISH`; the runtime could skip the finisher and return the unprotected accumulator.

### UNORDERED

It states the collector **does not promise to preserve encounter order in the result**. Arithmetic statistics or key frequencies may declare it, whereas an ordered token-joining collector must not. `UNORDERED` also **does not** mean the result is sorted.

### CONCURRENT

It means **accumulator on the same accumulation result may be called concurrently** without breaking correctness. That is a stronger commitment than collecting a parallel Stream using **separate** containers.

`HashMap`, `ArrayList`, `StatsBox`, and `StringJoiner` in the examples above **do not** provide that capability by default. Thus using `parallelStream()` does not require a collector to be `CONCURRENT`; Java can create multiple separate containers and merge via the combiner.

## 18. CONCURRENT Does Not Mean Automatically Fast

Suppose we want word frequencies from massive data. One idea is using `ConcurrentHashMap` and `LongAdder` in the accumulator.

This **can** support concurrent updates to one container, yet still requires checking:

1. **Supplier** actually constructs valid initial state.
2. **Accumulator** is safe when multiple threads hit the same key or different keys.
3. **Combiner** remains valid if the runtime chooses to merge distinct containers.
4. **Finisher** reads state only after all accumulator calls have completed.
5. Whether the result can be **unordered**; if so, `UNORDERED` can be declared.
6. Whether contention overhead on hot keys and concurrent allocations are worthwhile.

For standard tasks, check `Collectors.toConcurrentMap` or `groupingByConcurrent` before writing custom concurrency machinery.

**Trap:** slapping `CONCURRENT` onto a collector using `HashMap` does not make `HashMap` thread-safe. It merely tells the runtime that you **already guaranteed** thread safety — when in fact you have not.

## 19. Implementation Constraints Often Forgotten

### Supplier Must Create Independent Containers

~~~java
// WRONG: every supplier invocation can share the exact same list.
List<String> shared = new java.util.ArrayList<>();

Collector<String, ?, List<String>> broken = Collector.of(
    () -> shared,
    List::add,
    (left, right) -> {
        left.addAll(right);
        return left;
    }
);
~~~

During parallel execution, `left` and `right` can both reference `shared`. `addAll` then ceases to merge **two independent partitions**. Even consecutive sequential collects accumulate onto stale state.

### Never Mutate the Stream Source During Collect

~~~java
List<String> source = new java.util.ArrayList<>(
    List.of("A", "B", "C")
);

// DO NOT DO THIS:
// source.stream().collect(Collector.of(
//     ArrayList::new,
//     (box, item) -> { source.add(item); box.add(item); },
//     ...
// ));
~~~

Callbacks must be **non-interfering** for sources without an appropriate concurrent contract. Source mutation can cause errors, dropped elements, or undefined behavior per API.

### Never Use an Accumulator After Handing It Off

The Collector framework may retain or discard either container after the combiner runs. Implementations must not rely on a handed-off container continuing to be mutated externally; if external mutable objects are shared, control ownership carefully.

### Do Not Return the Internal Container When an Immutable Result Is Wanted

`StatsBox::finish` builds a record from immutable values. `Map.copyOf` builds an unmodifiable Map, yet **only shallowly**: if values are mutable objects, the map can still observe mutations to those values. Deep immutability depends on each data type.

## 20. Do Not Mix Side Effects into the Combiner

Some implementations try to log, emit events, or update a database inside the combiner:

~~~java
// Anti-pattern:
(left, right) -> {
    auditService.record("merged");
    left.addAll(right);
    return left;
}
~~~

The number of combiner calls **is not fixed**: a sequential stream may make zero calls, while a parallel stream may make many under an unspecified schedule. Recording business events inside the combiner causes side effects to vary with how the runtime partitions the source.

**Better policy:** the collector only computes **data results**; after `collect` finishes and the result is validated, the orchestration layer performs effects under its own contract. If technical tracing is needed, never treat combiner log counts as a business property.

Collector correctness encompasses all **observable behavior** the application cares about, not only equality of `R`. A collector returning the right `Stats` yet sending different email counts depending on parallel branch counts is broken if emails are mandatory business effects.

## 21. Testing Merges Across Every Cut Point

Mathematical proof provides a general argument. Testing catches implementations that **diverge from the proof** — for example, forgetting to update `max` in the combiner.

Suppose we place the checks below **inside `StatisticsCollectors`**, to access private `StatsBox`:

~~~java
private static StatsBox fold(List<Long> values) {
    StatsBox box = new StatsBox();
    for (Long value : values) {
        box.add(value);
    }
    return box;
}

private static void verifyAllSplits(List<Long> values) {
    Stats expected = fold(values).finish();

    for (int cut = 0; cut <= values.size(); cut++) {
        StatsBox left = fold(values.subList(0, cut));
        StatsBox right = fold(values.subList(cut, values.size()));

        Stats actual = left.merge(right).finish();
        assert expected.equals(actual)
            : "Split at " + cut + " changed the result";
    }
}

private static void testSplits() {
    verifyAllSplits(List.of());
    verifyAllSplits(List.of(5L));
    verifyAllSplits(List.of(3L, -7L, 3L, 20L));
    verifyAllSplits(List.of(Long.MAX_VALUE, Long.MIN_VALUE));
}
~~~

Java's `assert` runs only when assertions are enabled (e.g., `java -ea StatisticsCollectors`). In real projects, use JUnit so tests do not depend on JVM flags.

**Key point:** every check uses two **fresh `StatsBox`es**, never reusing already-merged objects. Testing both `cut=0` and `cut=length` directly tests the identity element on both sides.

## 22. Testing Associativity with Three Segments

We can test all ways of splitting a sample source into three contiguous segments \(A,B,C\), comparing:

\[
(A\otimes B)\otimes C
\quad\text{vs.}\quad
A\otimes(B\otimes C).
\]

~~~java
private static void verifyThreeParts(List<Long> values) {
    for (int i = 0; i <= values.size(); i++) {
        for (int j = i; j <= values.size(); j++) {
            List<Long> first = values.subList(0, i);
            List<Long> second = values.subList(i, j);
            List<Long> third = values.subList(j, values.size());

            Stats leftGrouped =
                fold(first).merge(fold(second))
                    .merge(fold(third)).finish();

            Stats rightGrouped =
                fold(first).merge(
                    fold(second).merge(fold(third))
                ).finish();

            assert leftGrouped.equals(rightGrouped);
            assert leftGrouped.equals(fold(values).finish());
        }
    }
}
~~~

**Why call `fold(...)` again in the right-grouped branch?** `StatsBox.merge` mutates the receiving container. Reusing the same `a,b,c` objects across both groupings would let the first trial's mutation corrupt the second trial, yielding false conclusions.

Testing three segments is helpful, yet only verifies the sampled lists inspected. General assurance requires combining tests with **algebraic reasoning** from sections 8–11.

## 23. Testing Sequential, Parallel Streams, and Permutations

When computation is **order-independent**, test input permutations as well:

~~~java
import java.math.BigInteger;
import java.util.List;

static void verifyStats() {
    List<Long> values = List.of(7L, -2L, 9L, 7L);

    Stats serial = values.stream().collect(statsCollector());
    Stats parallel = values.parallelStream()
        .collect(statsCollector());
    Stats permuted = List.of(9L, 7L, -2L, 7L)
        .parallelStream()
        .collect(statsCollector());

    assert serial.equals(parallel);
    assert serial.equals(permuted);
    assert serial.count() == 4L;
    assert serial.sum().equals(BigInteger.valueOf(21L));
    assert serial.min().orElseThrow() == -2L;
    assert serial.max().orElseThrow() == 9L;
}
~~~

Because the statistical collector is **commutative**, permutations do not change the result. **Do not apply permutation invariance as a mandatory rule for ordered string-joining collectors**: `"A|B"` and `"B|A"` are supposed to differ because encounter order is part of the contract.

For an empty source:

~~~java
Stats empty = java.util.stream.Stream.<Long>empty()
    .collect(statsCollector());

assert empty.count() == 0L;
assert empty.sum().equals(BigInteger.ZERO);
assert empty.min().isEmpty();
assert empty.max().isEmpty();
~~~

Cover negative, positive, duplicate values, `Long.MIN_VALUE`/`Long.MAX_VALUE`, and multi-partition cases. Checking `serial.equals(parallel)` is useful yet **does not replace proof**; a single run might fail to hit a buggy merge tree.

## 24. What Laws Should Property-Based Testing Express?

With a test-data generator framework, you can state these properties:

| Property | Input | Condition to assert |
|---|---|---|
| Left identity | A sequence `X` | `merge(fold([]), fold(X)) ≈ fold(X)` |
| Right identity | A sequence `X` | `merge(fold(X), fold([])) ≈ fold(X)` |
| Compatibility | Two sequences `X,Y` | `merge(fold(X), fold(Y)) ≈ fold(X++Y)` |
| Associativity | Three sequences `A,B,C` | Both merge groupings yield equal results |
| Empty | Empty sequence | Count=0, sum=0, min/max empty |
| Parallel consistency | Finite sequence | Sequential and parallel results are equivalent |
| Permutation invariance | Arbitrary sequence | Only for collectors declared unordered |
| No mutation leak | Result `R` | Caller cannot mutate internal state via result |

The symbol `≈` here means **equivalence in meaningful result**, not necessarily object `==`.

### Limits of Testing

A finite test suite cannot prove a law for all inputs. At massive scale, you can still hit **counting limits**, memory exhaustion, concurrency issues, or data-source failures. Those constraints must be stated in the contract.

For critical custom collectors, **combine both methods**: prove correctness via operational structure and test the implementation across many partitionings.

## 25. Floating-Point Associativity Is Not Guaranteed

In real arithmetic, addition is associative. Yet `double` in Java uses finite-precision floating point with rounding at each step:

~~~java
double a = 1e16;
double b = -1e16;
double c = 1.0;

double left = (a + b) + c;  // 1.0
double right = a + (b + c); // 0.0 in ordinary double arithmetic.
~~~

Hence when merging `double` sums, changing grouping can alter low-order digits or create significant discrepancies in sensitive cancellation cases. **Do not claim bit-exact associativity** just because the paper formula uses real addition.

Options:

- Accept error within a **defined tolerance** for floating-point statistics when business rules allow.
- Use higher-precision summation algorithms or specialized merge designs.
- For money in integral minor units, prefer overflow-checked `long`, `BigInteger`, or `BigDecimal` with explicit precision/rounding rules.

Even with `BigDecimal`, rounding at **every accumulator/combiner step** can destroy associativity. Avoid rounding before the entire aggregation finishes when grouping consistency is required.

## 26. Errors and Resource Lifecycles

A collector can throw exceptions in supplier, accumulator, combiner, or finisher. Java Streams **do not automatically roll back** side effects that occurred prior to the error.

~~~java
// Conceptual example: an invalid accumulator
// can throw IllegalArgumentException mid-collection.
~~~

If mutation was strictly confined to internal containers, the faulty container is discarded with no external business state needing rollback. If the accumulator wrote to a database or mutated a shared map outside the collector, a mid-flight failure can leave inconsistent state.

### I/O-Backed Streams Must Have an Owner

~~~java
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

static Map<String, BigInteger> countWords(Path path)
    throws java.io.IOException {
    try (Stream<String> lines = Files.lines(path)) {
        return lines
            .flatMap(line -> java.util.Arrays.stream(
                line.trim().split("\\s+")
            ))
            .filter(word -> !word.isEmpty())
            .collect(WordFrequencyCollector.frequency());
    }
}
~~~

The code above uses `try-with-resources` to close the file after `collect`, even on error. The `collect` terminal operation **does not replace** closing the I/O source. To run this snippet, `WordFrequencyCollector.frequency()` comes from section 15's example class; adjust visibility appropriately when integrating real code.

**Note:** this lesson focuses on Collector; resource allocation–use–release designs have their own contracts and cannot be solved solely by a correct merge function.

## 27. When Should You NOT Write a Custom Collector?

Custom collectors enable optimization and specialized statistics, yet bring:

- Five components that must maintain a consistent contract.
- Identity/associativity/compatibility laws to verify.
- Internal mutable state and thread-safety boundaries to manage.
- Higher maintenance, comprehension, and testing cost than standard collectors.

Before writing one, check:

~~~java
import java.util.List;
import java.util.Map;
import java.util.function.Function;
import java.util.stream.Collectors;

List<String> words = List.of("java", "fp", "java");

// A standard need: frequency counting.
Map<String, Long> countByWord = words.stream()
    .collect(Collectors.groupingBy(
        Function.identity(),
        Collectors.counting()
    ));

// Two independent statistics (Java 12+):
record CountAndMax(long count, int maxLength) {}

CountAndMax summary = words.stream()
    .collect(Collectors.teeing(
        Collectors.counting(),
        Collectors.mapping(
            String::length,
            Collectors.maxBy(Integer::compareTo)
        ),
        (count, max) -> new CountAndMax(
            count,
            max.orElse(0)
        )
    ));
~~~

`Collectors.teeing` combines two downstream collectors and handles several multi-metric problems without manually writing combiners. For a single-pass aggregation with a specific type like `Stats` in section 7, a custom collector can provide cleaner control over **accumulation state, merging, and result representation**.

### Correctness First, Measurement Second

A custom collector with excessive mutable structures or synchronization can be **slower** than standard collectors. Never choose `CONCURRENT` or write a custom collector purely out of "parallel optimization" instincts. Use a reliable benchmark like JMH when performance is a real requirement, and verify identical results across input sizes and shapes.

## 28. A Verifiable Collector Design Process

**Step 1: Define the result.** Write down `R` and the **result equivalence** required. For instance, `Stats` has count, sum, min, max; `Map<String,BigInteger>` cares only about frequencies, not key order.

**Step 2: Choose an informative state.** Define `A` so two containers can merge **without re-reading source inputs**. Never keep only average if the combiner needs weights.

**Step 3: Define the identity element.** Supplier must construct the summary state for an empty source.

**Step 4: Define the merge operation.** Write down the formula or law first, then implement the combiner matching it.

**Step 5: Prove the laws.** Check two-sided identity, associativity, and compatibility between sequential processing and segment concatenation.

**Step 6: Write the accumulator.** Each element contributes the right summary delta for the merge.

**Step 7: Write the finisher.** Return type `R`, exposing no unintended mutable container; enable `IDENTITY_FINISH` only when genuinely valid.

**Step 8: Choose characteristics.** Prove order independence before marking `UNORDERED`, and prove thread safety of accumulator on **the same instance** before marking `CONCURRENT`.

**Step 9: Test by partitioning.** Try empty, single element, all split points, three-part groupings, sequential vs. parallel, boundary values, and invalid inputs.

**Step 10: Compare with standard Collectors.** Keep the custom implementation only if business clarity, API design, or benchmarked performance outweighs the added complexity.

## 29. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| "If the collector runs fine sequentially, merging must be right" | Sequential runs may never invoke combiner; laws must hold for all splits |
| "Combiner just needs to return left" | Must include **both** left and right results per the merge law |
| "Supplier can return the same list to save allocations" | Must create independent containers; sharing breaks partitioning and causes races |
| "Mutable variables inside accumulator always violate FP" | Internal mutation with clear ownership can be encapsulated |
| "ParallelStream requires a CONCURRENT collector" | No; it can use separate containers and combine |
| "Marking CONCURRENT automatically makes HashMap thread-safe" | The characteristic only promises safety, never creating synchronization |
| "UNORDERED means sorted" | It means encounter order is not required to be preserved |
| "IDENTITY_FINISH means the finisher looks simple" | Valid only when result is contract-compatible with the accumulation container itself |
| "Merging two averages by (a+b)/2" | Wrong when branches differ in size; keep sum and count |
| "Double addition is always strictly associative" | Rounding means changing grouping can change results |
| "Finisher can send events because it runs once" | Never hide business effects inside a collector; errors or execution modes obscure timing |
| "Map.copyOf makes all data deeply immutable" | Snapshot Map does not deep-copy mutable value objects |
| "Property tests prove every case" | They test finite samples; general algebraic reasoning is still required |

## 30. Practice Exercises

**Exercise 1 — Classifying components.** In `Collector.of(supplier, accumulator, combiner, finisher)`, what does each function take and return for `Collector<Long,StatsBox,Stats>`? Why does `StatsBox` differ from `Stats`?

**Exercise 2 — Identity.** A counting collector has a `supplier` returning counter `1`. On an empty stream, what goes wrong? Fix it to the proper identity element.

**Exercise 3 — Broken combiner.** Is `(left,right) -> left` valid for a summing collector? Give an input split that exposes the bug.

**Exercise 4 — Two-sided identity.** Prove `min^*(none,x)=x` and `min^*(x,none)=x` so `min` works when a source may be empty.

**Exercise 5 — Associativity.** Write the merge operation for `(count,sum,min,max)` and explain how each component is associative.

**Exercise 6 — Compatibility.** For `[4,-1,7]`, split after the first element and compute each partition's statistics separately. Merge them and compare against statistics over the whole sequence.

**Exercise 7 — Average.** One branch has `[1,3]`, another has `[10]`. Why is merging averages as `(2+10)/2` wrong? Propose an accumulator holding sufficient information.

**Exercise 8 — Frequency map.** Define the combiner for two `Map<String,BigInteger>` instances. Why is it associative key-by-key?

**Exercise 9 — Ordered list/string.** Can a collector joining tokens `"A|B|C"` be marked `UNORDERED`? Why can merging still execute in parallel?

**Exercise 10 — CONCURRENT.** A collector uses `ArrayList` as its container. May it be marked `CONCURRENT` just because it is called only from `parallelStream()`? Distinguish the two parallel models.

**Exercise 11 — IDENTITY_FINISH.** An accumulator is `ArrayList<T>`, and the finisher uses `List.copyOf`. What bug can marking `IDENTITY_FINISH` cause?

**Exercise 12 — Shared supplier.** Two `collect` invocations reuse the same `List` returned via a supplier closure. State at least two risks.

**Exercise 13 — Testing split cuts.** Write code looping `cut=0..n`, comparing `finish(merge(fold(X),fold(Y)))` with `finish(fold(X++Y))`. Why must fresh containers be created on every iteration?

**Exercise 14 — Three segments.** Given `A,B,C`, state how to verify `(A⊗B)⊗C≈A⊗(B⊗C)` and name one implementation bug this test catches.

**Exercise 15 — Floating point.** Why can `double` give different results across groupings? Suggest how to handle exact financial totals.

**Exercise 16 — Side-effect boundaries.** Why should email/database calls never go in the combiner? Where should those tasks live?

**Exercise 17 — Comparing choices.** When is `Collectors.groupingBy(..., counting())` better than a custom frequency collector? When is custom justified?

**Exercise 18 — Advanced design.** Need per-currency statistics, each with `sum`, `count`, and `min`. Sketch `A` and the merge operation. May amounts in different currencies be summed directly together?

### Suggested Answers

1. Supplier `() -> StatsBox`; accumulator `(StatsBox,Long) -> void`; combiner `(StatsBox,StatsBox) -> StatsBox`; finisher `StatsBox -> Stats`. `StatsBox` has encapsulated mutation; `Stats` is an immutable result.
2. An empty stream could return count `1` instead of `0`; supplier must provide count `0`.
3. Wrong because it drops the right branch. Example `[1,2]` on left and `[3]` on right: left sum `3`, right sum `3`; returning left yields `3` instead of `6`.
4. "No min" contributes no candidate, so the min of the combined set equals the min of the other set, in both directions.
5. `(c1+c2, s1+s2, min*(m1,m2), max*(M1,M2))`. Non-overflowing integer addition and min/max are associative, so the 4-tuple is associative.
6. `[4]` → `(1,4,4,4)`; `[-1,7]` → `(2,6,-1,7)`; merged → `(3,10,-1,7)`, matching full-sequence processing.
7. Result `6` differs from `14/3`. Keep pair `(sum,count)` and divide only in the finisher.
8. `right.forEach((k,v) -> left.merge(k,v,BigInteger::add))`. For each key, adds frequencies with identity 0 and associativity.
9. No, because token order alters the resulting string. It can still split into ordered segments and have the combiner concatenate in segment order, without `CONCURRENT`.
10. No. Parallel can use **separate** `ArrayList`s and merge them; `CONCURRENT` requires the accumulator to be safe if multiple threads update **the same** list.
11. The runtime may skip the finisher and return the mutable `ArrayList`, violating the `List.copyOf` contract. Do not mark `IDENTITY_FINISH`.
12. Consecutive collects pollute each other's data; in parallel, branches race on writes and can merge a list with itself.
13. Loop over all cuts, fold each half with a fresh supplier, compare final results. Old containers are mutated by the combiner; reusing them produces bogus results.
14. Create three independent containers for **each grouping**; compare final results. Catches bugs like combiner mis-adding count, forgetting to update min/max, or inserting delimiters wrongly.
15. Rounding at each addition makes `double` addition non-bit-associative. Use `BigInteger` for minor units or `BigDecimal` with a designed precision/rounding policy.
16. Combiner call count depends on how runtime splits/merges; it may be 0 or many times. Collector should return data, while the outer orchestration layer performs email/database calls per contract.
17. For ordinary key counting, the standard collector is shorter and more reliable. Custom fits when needing larger counters, multi-dimensional stats, or verified benchmarked optimization.
18. Use `Map<Currency,StatsBox>`, accumulator adds an amount to the matching currency bucket, combiner merges matching-currency buckets using the statistical merge. **Never** sum different currencies as the same unit; currency conversion requires rates, timestamps, and conversion policies.

## 31. Checklist for Verifying a Custom Collector

1. **T, A, R:** Are input elements, internal state, and final result clearly defined?
2. **Sufficient state:** Does `A` hold enough summary data to merge two parts without re-reading the source?
3. **Supplier:** Does every call produce a fresh container accurately representing an empty source?
4. **Accumulator:** Does each element contribute once according to the operation's semantics?
5. **Combiner:** Does it preserve **both sides** without losing or duplicating data?
6. **Identity:** Are `merge(empty,a)` and `merge(a,empty)` equivalent to `a`?
7. **Associativity:** Does changing merge grouping preserve meaning?
8. **Compatibility:** Is `merge(fold(X),fold(Y))` equivalent to `fold(X++Y)`?
9. **Finisher:** Does it return the proper `R` without leaking mutable containers unintentionally?
10. **UNORDERED:** If declared, is the result genuinely independent of encounter order?
11. **CONCURRENT:** If declared, is the accumulator safe when multiple threads modify one container?
12. **IDENTITY_FINISH:** If declared, can the finisher be skipped and still satisfy the result contract?
13. **Arithmetic:** Any overflow, rounding, non-associative merge, or empty-source edge cases?
14. **Side effects:** Any I/O or external mutation inside accumulator/combiner/finisher?
15. **Testing:** Tested split points, three-way groupings, sequential vs. parallel, empty, single element, boundaries, and permutations where applicable?
16. **Simplicity:** Can a standard collector or `teeing` express it clearly enough without maintaining custom code?
17. **Performance:** Do source data, bucket count, allocations, contention, and benchmarks support the choice?

**Conclusion:** A valid custom `Collector<T,A,R>` is more than four callbacks that compile. It must express a **merge operation with an identity element, associativity, and compatibility with element-by-element accumulation**. When you can explain state `A` as a summary, prove that merging summaries equals processing concatenated data, and verify it across source splits, you have a solid basis for using the collector with `parallelStream()` regardless of the runtime's merge tree. **Local mutation inside a collector can be a safe implementation detail**, while the public result can remain immutable data. Choosing accurate characteristics and preferring standard collectors whenever sufficient is how to apply functional programming effectively to a highly optimizable Java API.
