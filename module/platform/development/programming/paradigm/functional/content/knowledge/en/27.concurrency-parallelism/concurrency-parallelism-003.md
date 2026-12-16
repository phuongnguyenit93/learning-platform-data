# Associative Combination and Data Partitioning Conditions

**Splitting a job into parts and running them in parallel** sounds simple: process each part on a thread, then merge the results. Yet the **merge** step is not automatically right. If the outcome changes under different parenthesizations, if an element gets counted twice, or if two tasks mutate the same accumulator, the parallel result can be wrong even when sequential code passes on sample data.

Functional Programming offers a strong way to reason about this: express processing with **side-effect-free functions**, summarize each part into a **value**, and use a combiner with **associativity** and an **identity** element to join those values. When the combiner obeys the laws and data partitioning preserves semantics, the program can change grouping without altering the result.

This lesson belongs to the **Concurrency and Parallelism** chapter of the **FUNCTIONAL_PROGRAMMING** module. We will connect pure functions, immutable data, fold/reduce, higher-order functions, and algebraic laws to the Java Stream API, `parallelStream`, `Collector`, and `Spliterator`. The focus is **associative combination and the conditions for proper data partitioning**, rather than assuming calling `parallel()` automatically makes any algorithm safe, accurate, or faster.

Examples favor **Java 8**; newer APIs are noted explicitly. Code labeled "counterexample" is included to analyze errors and **should not be put into production systems**.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **concurrency** and **parallelism**, and explain why the merge step is part of the parallel problem.
2. State **associativity**, **identity element**, **commutativity**, and the compatibility condition between accumulator and combiner.
3. Identify requirements when partitioning a source: **complete coverage, no duplicates, no losses, no contract-breaking concurrent mutation, boundary handling, and order preservation when needed**.
4. Design valid `reduce` and `collect` operations on sequential and parallel Streams.
5. Fix invalid combinations such as **chained subtraction, averaging averages**, shared mutable accumulators, and per-partition rounding.
6. Analyze edge cases: floating-point numbers, integer overflow, non-commutative combiners, stateful operations, and mutable data sources.
7. Know when to process in parallel, when to keep sequential execution, or when to use multi-stage algorithms.
8. Build tests for algebraic laws, split boundaries, and result consistency.

## 1. Why Does Parallel Correctness Differ From "Running Multiple Threads"?

**Concurrency** concerns multiple tasks having overlapping lifetimes or being coordinated to make progress together. **Parallelism** concerns parts of work genuinely executing simultaneously on multiple processing units. A concurrent program does not necessarily run in parallel at a single instant; conversely, a parallel program usually needs coordination across tasks.

When processing a dataset, we typically want:

```text
                   INPUT DATA
                 [a,b,c,d,e,f]
                       |
                   Partition
                   /       \
              [a,b,c]     [d,e,f]
                 |           |
              process     process
                 |           |
                R1          R2
                   \       /
                 combine(R1,R2)
                       |
                     RESULT
```

There are **two** classes of conditions:

- **Data conditions:** each data unit belongs to the right part to process; parts do not accidentally omit, duplicate, or use unexpectedly mutating state.
- **Computation conditions:** partial results can be **combined independently of how data is split and parenthesized** within defined bounds.

If the first condition fails, even an associative addition will undercount or double-count. If the second condition fails, splitting the data properly can still produce a result different from sequential execution.

### 1.1. Java Streams Can Handle the Split/Combine Work

```java
import java.util.Arrays;
import java.util.List;

List<Integer> numbers = Arrays.asList(2, 3, 5, 7);

int sequential = numbers.stream()
        .reduce(0, Integer::sum);

int parallel = numbers.parallelStream()
        .reduce(0, Integer::sum);

System.out.println(sequential); // 17
System.out.println(parallel);   // 17
```

With `int` addition under Java's contract and identity 0, the combination is associative under **32-bit modular integer semantics**. Java can combine partial sums in multiple ways and still obtain the same result within that domain.

**Warning:** this is not a promise that `int` sums remain business-correct when exceeding numeric limits, nor does it prove parallel runs faster. We will separate those issues later.

## 2. The Most Important Law: Associativity

A binary operation `⊕` is **associative** when:

\[
\forall a,b,c\in M:\quad
(a\oplus b)\oplus c=a\oplus(b\oplus c).
\]

In short: **regrouping does not change the result**.

Example with addition:

```text
((2 + 3) + 5) + 7 = 17
 (2 + 3) + (5 + 7) = 17
 2 + (3 + (5 + 7)) = 17
```

Then computing across two, four, or more parts can be viewed as **different parenthesizations**.

### 2.1. Associativity Is Not Commutativity

Commutativity is:

\[
a\oplus b=b\oplus a.
\]

These two properties are independent requirements:

| Operation | Associative? | Commutative? | Notes |
|---|---|---|---|
| Mathematical integer addition | Yes | Yes | Identity 0 |
| Mathematical integer multiplication | Yes | Yes | Identity 1 |
| String concatenation | Yes | **No** | `"A"+"B"` differs from `"B"+"A"` |
| Ordered list concatenation | Yes | **No** | Identity is empty list |
| Taking `max` on an ordered domain | Yes | Yes | Requires defined domain, identity value |
| Subtraction | **No** | No | Regrouping changes result |
| Arithmetic mean of two numbers weighted 1/2 | **No** in general | Yes | Not a general combiner for unequally sized groups |

**Parallel reduction does not require the combiner to be commutative**. When a Stream has *encounter order*, an associative combiner like string concatenation can still produce the right logical order. However, if the source is **unordered** or a collector declares **UNORDERED**, do not use an order-sensitive combiner and expect to preserve "the first value encountered."

### 2.2. Subtraction Is the Fundamental Counterexample

```java
int left  = (10 - 4) - 2; // 4
int right = 10 - (4 - 2); // 8

System.out.println(left == right); // false
```

Code like:

```java
// Counterexample: do not use subtraction as a reducer
// when results must be independent of split/merge structure.
int wrong = java.util.stream.Stream.of(10, 4, 2)
        .parallel()
        .reduce(0, (a, b) -> a - b);
```

has no right to rely on the output of a given run. `0` is also **not a left identity** for subtraction because `0-a` generally differs from `a`.

If you genuinely need "take 10, subtract 4, then subtract 2," that computation has **mandatory order**. Either process it sequentially or reframe the problem into a genuinely associative operation, such as negating the subtracted terms and summing, if numeric range and overflow policy permit.

## 3. Identity Element and Monoids

The identity element `e` of operation `⊕` must be neutral on **both sides**:

\[
e\oplus a=a,\qquad a\oplus e=a.
\]

Examples:

| Combiner | Valid Identity | Result With No Elements |
|---|---|---|
| Addition | `0` | `0` |
| Multiplication | `1` | `1` |
| String concatenation | `""` | Empty string |
| List concatenation | Empty list | Empty list |
| Boolean AND | `true` | `true` |
| Boolean OR | `false` | `false` |

A **monoid** is a set of values together with a **closed**, **associative** combiner and an **identity** element. Monoids provide a model close to `reduce(identity, combiner)`.

### 3.1. Identity Must Be Neutral, Not a Fixed Fee

```java
int bad = java.util.stream.Stream.of(2, 3, 5)
        .parallel()
        .reduce(10, Integer::sum);
```

If the intent is "sum plus a fee of 10," `10` is not an identity for addition. Each partition of a parallel reduction may start with 10, causing the fee to be added multiple times.

Better:

```java
int sum = java.util.stream.Stream.of(2, 3, 5)
        .parallel()
        .reduce(0, Integer::sum);

int totalWithFee = 10 + sum; // 20
```

The fee is a **rule applied once after aggregation**, not an identity.

### 3.2. Not Every Problem Has a Natural Identity

For `max` on a potentially empty Stream with negative integers, `0` is a wrong identity:

```java
int wrongMax = java.util.stream.Stream.of(-5, -2)
        .reduce(0, Integer::max);

System.out.println(wrongMax); // 0, not in the input.
```

Solution:

```java
java.util.OptionalInt max =
        java.util.stream.IntStream.of(-5, -2).max();

System.out.println(max.getAsInt()); // -2
```

`OptionalInt` distinguishes "no elements" from "maximum equals a special sentinel." `Integer.MIN_VALUE` could serve as a mathematical identity on `int` for `max`, yet on an empty source it can easily be mistaken for actual data.

## 4. Conditions for Partitioning Data Correctly

View the source as a sequence:

\[
D=[d_1,d_2,\ldots,d_n].
\]

We split it into `P_1,P_2,\ldots,P_k`. Whether a split is **correct** depends on the data contract; when each element must be processed exactly once, basic requirements include:

1. **Completeness:** the union of partitions covers all elements/work units belonging to the source.
2. **No double-counting:** the same work unit is not processed twice unintentionally.
3. **No extraneous elements:** each partition contains only data belonging to the defined input.
4. **Source consistency:** reading/splitting does not run over data being mutated concurrently against contract.
5. **Proper boundary handling:** algorithms depending on neighbors, windows, or cumulative state may need extra data.
6. **Order preservation when needed:** if the combiner is non-commutative and results are ordered, partitions must be merged per appropriate encounter-order logic.

For aggregating a set of independent values, the first four conditions and a valid combiner are usually foundational. For problems with **inter-element relationships**, boundaries and ordering must also be analyzed.

### 4.1. Wrong Due to Omitting a Part

```text
Source:      [2, 3, 5, 7]
Part 1:      [2, 3]
Part 2:      [7]        <-- forgot 5

Group sum:   5 + 7 = 12, not 17.
```

Addition is completely associative, yet the data split **missed an item**, yielding a wrong result.

### 4.2. Wrong Due to Duplicate Processing

```text
Source:      [2, 3, 5, 7]
Part 1:      [2, 3, 5]
Part 2:      [5, 7]      <-- counted 5 twice

Group sum:  10 + 12 = 22, not 17.
```

Some algorithms intentionally use an **overlap region** (*halo/overlap*) to read boundary-adjacent elements. In those cases, distinguish **extra read data** from **output units written/counted**. Do not fold repeatedly read values directly into a shared total.

### 4.3. Valid Splitting May Still Need Ordering

For data `["A","B","C","D"]`:

```text
P1 = ["A","B"]
P2 = ["C","D"]

fold(P1) ++ fold(P2) = "ABCD"
fold(P2) ++ fold(P1) = "CDAB"
```

No element was lost or duplicated, yet because concatenation is **not commutative**, merge order is part of the contract. If the goal is order-independent, use an order-insensitive combiner or sort explicitly before/after aggregation.

## 5. Formula for a Split-and-Combine Computation

Let `F(D)` be the result of processing the entire source and `⊕` be the combiner for partial results. We want:

\[
F(P_1\mathbin{+\!\!+}P_2)
=F(P_1)\oplus F(P_2),
\]

where `++` denotes **concatenating data in proper logical order**. With multiple partitions:

\[
F(D)=F(P_1)\oplus F(P_2)\oplus\cdots\oplus F(P_k).
\]

This property corresponds closely to a **homomorphism**: processing the whole equals processing each part and combining. It requires:

- `F` produces a **sufficiently informative summary** from each part.
- `⊕` is compatible with summary construction.
- `⊕` is associative so grouping can vary.
- Data is partitioned properly and merged in the appropriate order.

### 5.1. The Summary Need Not Be the Final Result

To compute an **average**, each part should not return only a single average. A proper summary contains **sum** and **count**; divide to get the average **only after merging everything**.

Similarly, for variance, top-k, or boundary-dependent results, the summary may contain multiple components rather than a single number. **Choosing the right intermediate representation** is often more important than choosing a parallel API.

## 6. How Does Java Stream Split Work?

A Java Stream describes a processing pipeline over a data source. Calling `parallel()` or using `parallelStream()` lets the library **potentially** split work and merge results using parallel tasks. However:

- `parallel()` **does not promise** a fixed thread count.
- Not every pipeline actually executes concurrently across multiple cores in every situation.
- Execution schedule, split boundaries, and callback invocation counts are **not a contract for building business side effects**.
- A Stream may preserve or lose encounter order depending on the source and intermediate operations used.

```java
import java.util.List;
import java.util.Arrays;

List<Integer> values = Arrays.asList(2, 3, 5, 7);

int result = values.parallelStream()
        .map(x -> x * 2)
        .reduce(0, Integer::sum);

System.out.println(result); // 34
```

In this example, `map` is pure, the combiner is associative, and the identity is right, so Java is free to choose among many groupings. The result does not depend on which thread processed which element.

### 6.1. `Spliterator` Represents a Splittable Source

Stream sources use a **`Spliterator`** to traverse and support splitting work. A `Spliterator` provides:

- `tryAdvance`: processes the next element if present.
- `forEachRemaining`: traverses remaining elements.
- `trySplit`: attempts to split off a chunk of work to process separately; **may return `null`** if unable to split.
- `estimateSize` and **characteristics** describing source properties.

Notable characteristics:

| `Spliterator` characteristic | General Meaning |
|---|---|
| `ORDERED` | Source has a defined encounter order |
| `SIZED` | Exact size is known under contract conditions |
| `SUBSIZED` | Spliterators produced after splitting also have proper SIZED property |
| `IMMUTABLE` | Source structure is not mutated during traversal per characteristic contract |
| `CONCURRENT` | Source supports concurrent modification alongside traversal per its contract |
| `DISTINCT` | Elements are distinct per source contract |
| `SORTED` | Elements are sorted per corresponding comparator/natural order |

`CONCURRENT` **does not mean** readers see a fixed snapshot; visibility of concurrent additions/removals depends on the specific collection/spliterator contract. `IMMUTABLE` likewise must not be overgeneralized to "every element object is deeply immutable."

### 6.2. A Manual Split Example Just to Understand the Mechanism

```java
import java.util.Arrays;
import java.util.Spliterator;

Spliterator<Integer> remainder =
        Arrays.asList(2, 3, 5, 7).spliterator();

Spliterator<Integer> prefix = remainder.trySplit();

// prefix may be non-null; the split depends on implementation.
// For an ORDERED spliterator, the split-off part is a prefix
// in encounter order of the remaining elements.
```

Do not assume `trySplit()` always splits a list cleanly in half. A spliterator may decline to split or split in uneven sizes depending on the source's strategy.

## 7. Two Forms of `reduce` With the Same Element Type

`Stream<T>` provides:

```java
Optional<T> reduce(BinaryOperator<T> accumulator);

T reduce(T identity, BinaryOperator<T> accumulator);
```

In the identity-less form, the result is `Optional<T>` because the source may be empty. In the form with identity, the result is `T`, and an empty source yields the identity itself.

### 7.1. Form Without Identity

```java
import java.util.Optional;
import java.util.stream.Stream;

Optional<Integer> largest = Stream.of(5, 2, 9)
        .parallel()
        .reduce(Integer::max);

Optional<Integer> none = Stream.<Integer>empty()
        .reduce(Integer::max);

System.out.println(largest); // Optional[9]
System.out.println(none);    // Optional.empty
```

`reduce(BinaryOperator)` still requires the accumulator to be **associative** and free of contract-breaking side effects. Returning `null` from a mapper is not a valid way to represent optional reduction outcomes.

### 7.2. Form With Identity

```java
int product = Stream.of(2, 3, 5)
        .parallel()
        .reduce(1, (a, b) -> a * b);

System.out.println(product); // 30
```

`1` is a two-sided identity for multiplication. Passing `0` wipes out every branch; `0` is not the multiplicative identity.

### 7.3. Do Not Use Non-Associative Operations to "Force" Sequential Semantics

```java
// Can produce unexpected results if switched to parallel:
int result = Stream.of(20, 3, 2)
        .reduce(0, (a, b) -> a - b);
```

Do not build APIs relying on "currently it only calls sequential stream()" when the signature implicitly expects a **splittable/combinable reduction**. If an ordered fold is genuinely needed, document the **sequential requirement** explicitly and do not advertise it as a grouping-independent reduction.

## 8. Three-Argument `reduce`: Accumulator Must Be Compatible With Combiner

General form:

```java
<U> U reduce(
    U identity,
    BiFunction<U, ? super T, U> accumulator,
    BinaryOperator<U> combiner
);
```

When element type `T` differs from result type `U`, we need:

- **Identity** of type `U` neutral for `combiner`.
- **Accumulator** roughly of type `(U,T) → U`, folding one element into a summary.
- **Combiner** of type `(U,U) → U`, merging two summaries.
- Accumulator and combiner **compatible** by law.

The key compatibility law:

\[
\operatorname{combine}\bigl(u,\operatorname{accumulate}(e,t)\bigr)
=\operatorname{accumulate}(u,t).
\]

That means: **folding an element into the current summary** must equal **creating a single-element summary and combining it with the current result**.

### 8.1. String Length Sum Example

```java
import java.util.Arrays;
import java.util.List;

List<String> names = Arrays.asList("Lan", "An", "Binh");

long length = names.parallelStream()
        .reduce(
                0L,
                (sum, name) -> sum + name.length(),
                Long::sum
        );

System.out.println(length); // 9
```

Here:

\[
\begin{aligned}
e &= 0,\\
a(u,t) &= u+\operatorname{length}(t),\\
c(u,v) &= u+v.
\end{aligned}
\]

Therefore:

\[
c(u,a(0,t))
=u+(0+\operatorname{length}(t))
=a(u,t).
\]

Over a data domain that does not invalidate the length-sum contract, accumulator and combiner are compatible.

### 8.2. Broken Combiners Often Surface Only in Parallel

```java
long wrong = names.parallelStream()
        .reduce(
                0L,
                (sum, name) -> sum + name.length(),
                (left, right) -> left // Wrong: drops right side.
        );
```

When a Stream runs sequentially, the combiner may not participate as expected in a given execution; results can occasionally look "right." When parallel execution merges partial sums, this combiner loses data.

We can **detect this by law**, without waiting for a lucky parallel run to expose it:

\[
c(u,a(0,t))=u
\ne u+\operatorname{length}(t).
\]

## 9. Complete Example: Combining Immutable Statistics in Java 8

An instructive example is computing **sum and count** in a single reduction. We use `BigInteger` for the sum to avoid integer overflow in the total, and `long` for the count within practical limits (checking overflow when adding counts).

Put the entire code below into `ParallelStatisticsDemo.java`. It is a standalone example compiling on **Java 8 and above**.

```java
import java.math.BigDecimal;
import java.math.BigInteger;
import java.math.MathContext;
import java.util.Arrays;
import java.util.List;

public final class ParallelStatisticsDemo {
    private ParallelStatisticsDemo() {}

    static final class Stats {
        private final BigInteger sum;
        private final long count;

        Stats(BigInteger sum, long count) {
            if (sum == null || count < 0L) {
                throw new IllegalArgumentException("Invalid stats");
            }
            this.sum = sum;
            this.count = count;
        }

        static Stats empty() {
            return new Stats(BigInteger.ZERO, 0L);
        }

        Stats add(Integer value) {
            return new Stats(
                    sum.add(BigInteger.valueOf(value.longValue())),
                    Math.addExact(count, 1L)
            );
        }

        Stats combine(Stats other) {
            return new Stats(
                    sum.add(other.sum),
                    Math.addExact(count, other.count)
            );
        }

        BigDecimal average() {
            if (count == 0L) {
                throw new IllegalStateException("Empty dataset");
            }
            return new BigDecimal(sum).divide(
                    BigDecimal.valueOf(count),
                    MathContext.DECIMAL64
            );
        }

        BigInteger sum() { return sum; }
        long count() { return count; }
    }

    static Stats summarize(List<Integer> data, boolean parallel) {
        java.util.stream.Stream<Integer> stream = data.stream();
        if (parallel) {
            stream = stream.parallel();
        }

        return stream.reduce(
                Stats.empty(),
                (stats, item) -> stats.add(item),
                Stats::combine
        );
    }

    public static void main(String[] args) {
        List<Integer> data = Arrays.asList(10, 20, 30, 40);

        Stats sequential = summarize(data, false);
        Stats parallel = summarize(data, true);

        System.out.println(sequential.sum());   // 100
        System.out.println(sequential.count()); // 4
        System.out.println(sequential.average()); // 25

        if (!sequential.sum().equals(parallel.sum())
                || sequential.count() != parallel.count()) {
            throw new AssertionError("Parallel result differs");
        }

        Stats empty = summarize(
                java.util.Collections.<Integer>emptyList(),
                true
        );
        System.out.println(empty.count()); // 0
    }
}
```

### 9.1. Why Is This a Suitable Reduction?

- `Stats` uses `final` fields and immutable/value types.
- `add` creates a **new** `Stats` without mutating the input `Stats`.
- `combine` merges two summaries and returns a **new value**.
- `Stats.empty()` is neutral for `combine` over valid stats.
- `sum` and `count` are added component-wise, so the combiner is **associative** when count does not overflow.
- Every partition can be processed independently starting from `Stats.empty()` and merged afterward.

### 9.2. Domain Constraints Still Exist

`Math.addExact` on `count` can throw `ArithmeticException` if exceeding `long` range. In practical scenarios, element count is assumed small enough that valid groupings never overflow `count`. For an exact monoid over an unbounded domain, `BigInteger` can be used for `count` as well.

The average uses `MathContext.DECIMAL64`, so the result **is rounded at the final step**. The `sum + count` summary preserves exact information within the chosen domain.

## 10. Classic Counterexample: Average of Averages

Suppose data is:

```text
D = [10, 20, 100]
```

True average:

\[
\frac{10+20+100}{3}
=43.333\ldots
\]

If split into two groups:

```text
P1 = [10, 20] -> average = 15
P2 = [100]    -> average = 100
```

and we take the **unweighted average of the two averages**:

\[
\frac{15+100}{2}=57.5,
\]

that is wrong because group one has **two elements**, whereas group two has only **one element**.

### 10.1. Fixing With a Weighted Summary

Each part returns a pair:

\[
\mathrm{Summary}=(\mathrm{sum},\mathrm{count}).
\]

Combiner:

\[
(s_1,n_1)\oplus(s_2,n_2)
=(s_1+s_2,n_1+n_2).
\]

Then:

```text
P1 -> (30, 2)
P2 -> (100, 1)
---------------- combine
      (130, 3)
---------------- finish
      130 / 3 = 43.333...
```

Crucially, **do not round averages per partition and combine them**; doing so loses information needed for the global average.

### 10.2. Java Has Dedicated APIs

```java
java.util.OptionalDouble average =
        java.util.stream.IntStream.of(10, 20, 100)
                .parallel()
                .average();
```

`IntStream.average()` and summary collectors help avoid manually writing common aggregations. However, if business logic requires **special arithmetic precision or rounding rules**, check the API's contract and consider a summary like `Stats` finalized once at the end.

## 11. Floating-Point Reduction: Real Algebra Does Not Equal IEEE 754

In mathematical real arithmetic, addition is associative. However, Java's `double` uses floating-point with rounding, so **grouping order can change the result**:

```java
double a = 1e16;
double b = -1e16;
double c = 1.0;

double left  = (a + b) + c; // 1.0
double right = a + (b + c); // 0.0

System.out.println(left == right); // false
```

A parallel Stream summing `double` values can combine numbers in a different order than sequential execution. Therefore, **do not promise bit-for-bit equality** when reductions rely on ordinary floating-point addition.

### 11.1. Choose an Explicit Error Policy

Depending on the problem:

- Accept **bounded tolerance** and compare results using suitable numerical criteria.
- Use **compensated summation** to reduce rounding error; do not assume all combinations of compensated accumulators are strictly associative.
- Use **BigDecimal** or integer minor currency units for money and specify **rounding rules**.
- Use **BigInteger** when exact unbounded integer sums are required.
- Keep sequential reduction order when **reproducibility** under a fixed order outweighs parallel gains.

### 11.2. `BigDecimal` Also Requires Attention to Rounding Timing

`BigDecimal.add` without a `MathContext` adds decimal values accurately per their representation. However, if a combiner **rounds after every addition**, different parenthesizations can produce different results.

Hence, separate two phases:

1. **Accumulate using a sufficiently exact representation**.
2. **Round at the finishing step** per business policy.

### 11.3. `int` Addition: Associative Yet Potentially Business-Wrong

```java
int wrapped = java.util.stream.IntStream
        .of(Integer.MAX_VALUE, 1)
        .parallel()
        .sum();

System.out.println(wrapped); // -2147483648
```

Java `int` addition wraps on overflow; it remains associative modulo \(2^{32}\), yet `-2147483648` **is not the mathematical sum** a report user expects. Associativity **does not replace** choosing proper numeric types and handling overflow.

## 12. Non-Commutative Yet Still Parallelizable Combiners

String concatenation is an example:

```java
import java.util.Arrays;
import java.util.List;

List<String> parts = Arrays.asList("A", "B", "C", "D");

String joined = parts.parallelStream()
        .reduce("", String::concat);

System.out.println(joined); // ABCD
```

String concatenation is associative on string values, though not commutative. With an **ordered stream from a List**, `reduce` can merge groups while preserving logical encounter order.

**Do not equate**:

1. **Encounter order**: the logical order of elements per source/pipeline.
2. **Execution order**: the actual order callbacks run.
3. **Result order**: the order a lawful combiner must produce.

Callbacks processing `"C"` can execute before `"A"`, and the reduced result is still `"ABCD"`.

### 12.1. When There Is No Encounter Order

`HashSet` makes no encounter-order promise like `List`. If concatenating an unordered set, the resulting string **must not be treated as having a deterministic business order**.

If order matters:

- Use an ordered source or sort explicitly with a comparator.
- Preserve order when merging summaries.
- Do not casually insert `unordered()` into the pipeline.

### 12.2. Performance of String Concatenation via `reduce`

`String` is immutable; `String::concat` in a long reduction can allocate many intermediate strings. `Collectors.joining()` usually expresses intent better and manages concatenation more efficiently:

```java
String joined = parts.parallelStream()
        .collect(java.util.stream.Collectors.joining());
```

An **algebraically valid** operation is not necessarily **resource-efficient**.

## 13. `collect`: When Partial Results Are Mutable Containers

`reduce` focuses on **value combination**. If building a `List`, `Map`, or other mutable structure, `collect` has a better-suited contract.

Example:

```java
List<String> words = Arrays.asList("A", "B", "C");

List<String> copy = words.parallelStream()
        .collect(java.util.stream.Collectors.toList());
```

A Collector has three foundational roles:

- **Supplier**: creates a **new** accumulation container.
- **Accumulator**: adds one element to a task's container.
- **Combiner**: merges two partial containers.

### 13.1. `collect` Pattern With `ArrayList`

```java
List<String> collected = words.parallelStream()
        .collect(
                java.util.ArrayList::new,
                java.util.List::add,
                java.util.List::addAll
        );
```

A collector can create multiple independent lists and merge results. Java manages partial container lifecycles per the reduction contract. Here, each partition appends to its own list; `addAll` merges partitions in the proper sequence.

### 13.2. Counterexample: Using a Shared Container in `reduce`

```java
List<String> identity = new java.util.ArrayList<>();

// COUNTEREXAMPLE: do not use for parallel collection.
List<String> wrong = words.parallelStream()
        .reduce(
                identity,
                (list, item) -> {
                    list.add(item);
                    return list;
                },
                (left, right) -> {
                    left.addAll(right);
                    return left;
                }
        );
```

In the three-argument `reduce`, `identity` is **one single object** passed as the identity value, not a supplier creating a new list per partition. Mutating in place inside accumulator/combiner violates the value-reduction contract and risks races, duplicate merging, or lost data.

Swapping `ArrayList` for `Collections.synchronizedList(...)` does not fix this reduction: issues remain around **aliasing, identity, merging, and repeated mutation**, not just whether each `add` is locked.

### 13.3. `Collectors.toList()` Does Not Promise Immutability

`Collectors.toList()` does not specify an immutable/unmodifiable list or a particular List implementation. If a read-only snapshot is needed in Java 8:

```java
List<String> result = java.util.Collections.unmodifiableList(
        new java.util.ArrayList<>(collected)
);
```

In Java 10+, `List.copyOf(collected)` can be used if elements contain no `null` and match the contract. **Shallow container immutability does not freeze mutable element objects**.

## 14. Associativity of a `Collector` Is Not Automatic

Custom collectors also require **equivalence laws** when splitting and merging. A valid collector must make the observable result of:

```text
collect entire dataset
```

equivalent to:

```text
collect part A
collect part B
combine(A, B)
finish(combined result)
```

according to the characteristics declared by the collector. For ordered collectors, combination must preserve encounter-order semantics; for `UNORDERED` collectors, results must not depend on source order.

### 14.1. Supplier Must Not Return the Same Shared Mutable Instance

```java
java.util.ArrayList<String> shared =
        new java.util.ArrayList<>();

// COUNTEREXAMPLE:
// words.parallelStream().collect(
//     () -> shared,
//     java.util.List::add,
//     java.util.List::addAll
// );
```

A collector's supplier may be called multiple times. If every call returns the **same list**, partitions are no longer independent containers; races or merging a list into itself can corrupt results.

### 14.2. Combiner Must Return the Union of Parts

```java
// COUNTEREXAMPLE: drops right side.
java.util.function.BinaryOperator<List<String>> wrongCombine =
        (left, right) -> left;
```

If `left` is part A's result and `right` is part B's result, discarding `right` violates **data completeness**. Sequentially, the bug may remain hidden if no two-part merge actually happens.

## 15. Grouping by Key: Order-Dependent Conditions

Many parallel tasks build a `Map` from records. On duplicate keys, the **merge function** acts as the combiner for values sharing a key.

```java
import java.util.Arrays;
import java.util.Map;
import java.util.stream.Collectors;

final class Line {
    final String sku;
    final int quantity;

    Line(String sku, int quantity) {
        this.sku = sku;
        this.quantity = quantity;
    }
}

List<Line> lines = Arrays.asList(
        new Line("A", 2),
        new Line("B", 5),
        new Line("A", 3)
);

Map<String, Integer> stock = lines.parallelStream()
        .collect(Collectors.toMap(
                line -> line.sku,
                line -> line.quantity,
                Integer::sum
        ));

System.out.println(stock.get("A")); // 5
```

`Integer::sum` is associative and commutative under modular `int` arithmetic, so merging is order-insensitive. If actual totals can overflow, pick another numeric domain or contract.

### 15.1. Keeping Earlier/Later Records Requires Defining "Earlier/Later"

```java
Map<String, Line> keepFirst = lines.stream()
        .collect(Collectors.toMap(
                line -> line.sku,
                java.util.function.Function.identity(),
                (first, ignored) -> first
        ));
```

Selecting the earlier item is **associative yet not commutative**. On an ordered stream, encounter order gives meaning to "first" for a contract-compliant merge. However, with an unordered source or a concurrent/unordered collector, do not rely on this policy to pick "the record appearing first."

If business logic wants "the record with the latest update timestamp," compare timestamps and define a stable tie-breaker instead of letting whichever thread finishes first decide.

### 15.2. `toConcurrentMap` Trades Off Order

`Collectors.toConcurrentMap` is a **concurrent, unordered** collector. It can let multiple workers accumulate into a concurrent structure per contract. However, `ConcurrentMap` does not guarantee insertion or iteration order matching the source, and multi-step business operations may still need separate synchronization or transactions.

```java
java.util.concurrent.ConcurrentMap<String, Integer> concurrent =
        lines.parallelStream()
                .collect(Collectors.toConcurrentMap(
                        line -> line.sku,
                        line -> line.quantity,
                        Integer::sum
                ));
```

A concurrent collector cannot "rescue" a non-associative or order-dependent merge function.

## 16. Algorithms With Inter-Part Dependencies: More Than Just `map` and `reduce`

Not every task can be split into independent chunks **without auxiliary information**.

### 16.1. Prefix Sum: Results Depend on Earlier Parts

Given:

```text
Input:      [2, 3, 5, 7]
Prefix sum: [2, 5, 10, 17]
```

The value at index 3 needs the sum of earlier elements. If split:

```text
P1 = [2, 3] -> prefix [2, 5]
P2 = [5, 7] -> prefix [5, 12]   <-- not yet globally right
```

We need the **sum of P1** to offset P2's results:

```text
sum(P1) = 5
prefix(P2) + 5 = [10, 17]
```

This **scan/prefix computation** pattern generally requires multiple stages: compute partial sums, compute prefix of partial sums, then adjust each group. `reduce` yields only one aggregated value, not every prefix directly.

Java includes `Arrays.parallelPrefix` since **Java 8** for suitable arrays and operations:

```java
int[] values = { 2, 3, 5, 7 };
java.util.Arrays.parallelPrefix(values, Integer::sum);

System.out.println(java.util.Arrays.toString(values));
// [2, 5, 10, 17]
```

By contract, the operation for `parallelPrefix` must be properly associative so splitting/combining makes sense.

### 16.2. Sliding Windows: Boundary Elements Are Needed

To compute 3-element window sums:

```text
Input: [1, 2, 3, 4, 5, 6]
Sum3: [6, 9, 12, 15]
```

If split into `[1,2,3]` and `[4,5,6]`, neither group has enough data for windows `[2,3,4]` and `[3,4,5]`. You must:

- Read extra **overlap/halo** elements at boundaries, or
- Produce a **boundary summary** holding appropriate prefix/suffix values and stitch groups together.

When using overlap, **assign clear ownership of output production** so a window is never emitted twice. Correct partitioning is not just splitting element counts; it is **preserving the relationships the algorithm needs**.

### 16.3. Global Deduplication

Each group can deduplicate **internally**, yet an element appearing in both groups still duplicates in the final result. If the goal is a set of unique values, `Set` results can be merged by set union:

\[
A\cup B
\]

which is associative, commutative, and has the empty set as identity. However, Set results do not preserve element order by default, and element `equals`/`hashCode` contracts must be sound.

### 16.4. Ranking, Sorting, and Top-k

Global top-k selection can follow "each group keeps top-k, then merge keeping top-k" **provided** the comparator has proper ordering/tie-breaking, each group retains enough candidates, and `k` is handled cleanly. A simple local `map` alone cannot establish global rank.

For large datasets, you can:

1. Compute a local top-k summary per partition.
2. Merge summaries with a well-defined associative rule.
3. Emit results in deterministic order.

Do not confuse **worker completion order** with **data ranking**.

## 17. Safety Boundary: Sources Mutated Concurrently

An `ArrayList` being written by another thread while a Stream traverses it **does not become safe** just by calling `parallelStream()`.

```java
java.util.List<String> source =
        new java.util.ArrayList<>();

// Thread A: traverses source.parallelStream()
// Thread B: concurrently adds/removes in source
```

This violates the source/spliterator contract, yielding missing/unpredictable results or throwing `ConcurrentModificationException` in some cases. That exception is only **best-effort** detection, not a reliable thread-safety check.

### 17.1. Capture a Stable Source Before Processing

If elements are immutable `String` values and the source is controlled so no concurrent writes occur **during the copy**, Java 8 can do:

```java
java.util.List<String> snapshot =
        java.util.Collections.unmodifiableList(
                new java.util.ArrayList<>(source)
        );

int totalLength = snapshot.parallelStream()
        .mapToInt(String::length)
        .sum();
```

A structural copy is created **before** running the pipeline. Yet copying **does not solve** races if the source is mutated concurrently during the copy itself, nor does it **deeply freeze** mutable elements.

### 17.2. Concurrent Sources Have Their Own Contracts

A concurrent collection allows concurrent access without locking every operation. However:

- Not every iterator/spliterator provides a **point-in-time logical snapshot**.
- Visibility of elements added/removed during traversal depends on its structure and contract.
- To ensure results represent a **deterministic data version**, you still need snapshot boundaries, versioning, or transactions.

**A concurrency-safe collection does not equal a globally consistent snapshot.**

## 18. External State and Side Effects in Callbacks

A combiner can be associative on paper yet still unstable if callbacks depend on mutable state outside the Stream.

### 18.1. Counterexample: Appending to a Shared List

```java
java.util.List<Integer> audit =
        new java.util.ArrayList<>();

int sum = java.util.stream.IntStream.range(0, 1000)
        .parallel()
        .map(value -> {
            audit.add(value); // Unsafe under multi-threaded writes.
            return value;
        })
        .sum();
```

Replacing `ArrayList` with a concurrent collection avoids some `add` races, yet **does not turn the callback into a pure function** and does not turn invocation counts or write order into a business guarantee.

### 18.2. `AtomicInteger` Does Not Erase Hidden Dependencies

```java
java.util.concurrent.atomic.AtomicInteger calls =
        new java.util.concurrent.atomic.AtomicInteger();

int sum = java.util.stream.IntStream.range(0, 1000)
        .parallel()
        .map(value -> {
            calls.incrementAndGet();
            return value;
        })
        .sum();
```

`AtomicInteger` makes incrementing atomic, yet the pipeline still has **side effects**. Do not use it as a way to count "mandatory" callback executions across all optimizations, especially if refactoring the pipeline into another Stream expression.

When needing to **count elements**, use `count()` or an appropriate collector rather than counting indirectly via side effects:

```java
long count = java.util.stream.IntStream.range(0, 1000)
        .parallel()
        .count();

System.out.println(count); // 1000
```

### 18.3. Do Not Read Time or Hidden Randomness to Decide Results

```java
// Counterexample: an impure step.
java.util.function.IntUnaryOperator unstable = value ->
        value + (int) (System.nanoTime() & 1L);
```

If time or a seed is required, **pass them as explicit inputs** or per-partition/task configuration. For randomness in parallel computations, design a per-element/partition seeding rule if reproducible results are needed, rather than depending on thread scheduling.

## 19. Errors, Cancellation, and Side Effects Already Executed Elsewhere

A critical point when combining **parallelism** with **I/O**: if one task throws an exception, that does not prove other tasks **never performed side effects**.

Counterexample:

```java
orders.parallelStream()
        .forEach(order -> {
            remotePaymentGateway.charge(order);
        });
```

This illustrates a **hazard**, omitting `orders`/`remotePaymentGateway` definitions since they belong to a real app. If one charge call fails, other calls may already have sent requests. Terminating with an exception **does not create a global rollback** for tasks already executed.

### 19.1. Distinguish Three Problems

1. **Pure parallel computation:** combines in-memory values; safe to rerun given stable inputs and matching contracts.
2. **Idempotent side effects:** safe to retry under an idempotency key or designed protocol.
3. **Irreversible side effects:** payments, emails, external updates… require orchestration, durable state, and dedicated retry/cancellation handling.

`parallelStream` provides no **distributed transactions**, no built-in retry policy, and no guarantee that other tasks stop immediately upon failure. If business requirements depend on these properties, design an appropriate orchestration layer (e.g., structured task orchestration, work queues, transaction/outbox, or idempotency protocols).

### 19.2. A More Testable Design

Instead of calling gateways inside `map` or `reduce`, you can:

1. **Compute pure decisions** from captured data.
2. **Validate** results and global conditions.
3. **Execute I/O** at a boundary with explicit retry and recording policies.

This does not ban parallel I/O, yet cleanly separates **computation correctness** from **side-effecting protocol correctness**.

## 20. When Does Parallel Processing Actually Pay Off?

An algebraically valid algorithm can still **run slower** if split into too many parts or if combining is expensive.

A simple mental model:

\[
T_{\mathrm{parallel}}
\approx T_{\mathrm{partition}}
+ T_{\mathrm{work}}
+ T_{\mathrm{combine}}
+ T_{\mathrm{coordination}}.
\]

If work per partition is tiny, splitting, merging, and coordination costs can outweigh multi-core gains.

### 20.1. Factors to Evaluate

| Factor | Question |
|---|---|
| Source size | Are there enough elements to split into useful chunks? |
| Computation weight | Does each element require substantial CPU or just a single addition? |
| Splittability | Does `Spliterator` split efficiently and balance load? |
| Independence | Must elements synchronize or access shared resources? |
| Combiner | Is merging results cheaper than the split work? |
| Memory | Are large intermediate summaries/containers allocated? |
| Ordering | Does the pipeline require encounter order or many stateful operations? |
| Environment | Does the application share CPU with many other tasks? |

### 20.2. Not All Streams Split Fast

An `ArrayList` with known size usually splits ranges favorably compared to a source that must walk element by element to find split points. Stateful operations like `sorted`, `distinct`, `limit`, or `skip` can alter pipeline cost, especially on ordered parallel streams.

Do not infer speed solely from **core count**. A lightweight `sum` on small data can run slower in parallel due to task overhead.

### 20.3. Benchmarks Must Target the Right Thing

For a real problem:

- Test **correctness** before benchmarking.
- Measure on data of representative size and distribution.
- Separate costs of source setup, splitting, processing, and merging.
- Watch allocation, GC, contention, and impact on other tasks.
- Benchmark on a warmed-up JVM with proper methodology (such as JMH) when reliable numbers are needed.

**Do not optimize by breaking associativity or shifting a pure core to shared mutable state** just to shorten code or see busier CPUs.

## 21. Testing Laws and Partition Boundaries

We need to test **two kinds of correctness**: combination laws and partition completeness/independence.

### 21.1. Testing Identity and Associativity

```java
java.util.function.BinaryOperator<Integer> plus =
        Integer::sum;

int identity = 0;

for (int a : new int[] { -3, 0, 5 }) {
    if (plus.apply(identity, a) != a
            || plus.apply(a, identity) != a) {
        throw new AssertionError("Wrong identity");
    }
}

for (int a : new int[] { -3, 0, 5 }) {
    for (int b : new int[] { 1, 4 }) {
        for (int c : new int[] { -2, 7 }) {
            int left = plus.apply(plus.apply(a, b), c);
            int right = plus.apply(a, plus.apply(b, c));

            if (left != right) {
                throw new AssertionError("Wrong associativity");
            }
        }
    }
}
```

Finite examples catch bugs on tested inputs only; establishing a general property still requires **reasoning about the data domain and operations**.

### 21.2. Testing Compatibility for Three-Argument Reduction

```java
java.util.function.BiFunction<Long, String, Long> addLength =
        (sum, text) -> sum + text.length();

java.util.function.BinaryOperator<Long> combine =
        Long::sum;

for (long current : new long[] { 0L, 3L, 10L }) {
    for (String text : new String[] { "", "a", "hello" }) {
        long lhs = combine.apply(
                current, addLength.apply(0L, text)
        );
        long rhs = addLength.apply(current, text);

        if (lhs != rhs) {
            throw new AssertionError("Compatibility law failed");
        }
    }
}
```

### 21.3. Testing Multiple Split Points

Example summing with `BigInteger` to avoid overflow:

```java
import java.math.BigInteger;
import java.util.Arrays;
import java.util.List;

List<Long> values = Arrays.asList(2L, 3L, 5L, 7L);

BigInteger expected = values.stream()
        .map(BigInteger::valueOf)
        .reduce(BigInteger.ZERO, BigInteger::add);

for (int cut = 0; cut <= values.size(); cut++) {
    List<Long> leftPart = values.subList(0, cut);
    List<Long> rightPart = values.subList(cut, values.size());

    BigInteger left = leftPart.stream()
            .map(BigInteger::valueOf)
            .reduce(BigInteger.ZERO, BigInteger::add);

    BigInteger right = rightPart.stream()
            .map(BigInteger::valueOf)
            .reduce(BigInteger.ZERO, BigInteger::add);

    if (!expected.equals(left.add(right))) {
        throw new AssertionError("Wrong split at " + cut);
    }
}
```

We test **every cut point** of a small list, including empty prefix/suffix parts. `subList` here is a **view**, not a snapshot, which is fine here because `values` is **not mutated during the test**. In systems with concurrent writes, capture or synchronize the source per contract.

### 21.4. Comparing Sequential and Parallel Is Not Enough to Prove Laws

```java
int seq = values.stream()
        .mapToInt(Long::intValue)
        .sum();

int par = values.parallelStream()
        .mapToInt(Long::intValue)
        .sum();

if (seq != par) {
    throw new AssertionError("Inconsistent");
}
```

Matching results on one run do not prove a custom combiner is always right. Verify **associativity, identity, compatibility**, and all conditions on partitioning, ordering, data sources, and side effects.

### 21.5. Testing Commonly Overlooked Cases

- **Empty** sources, **single-element** sources, odd lengths.
- Cut points at start, end, and middle.
- Data with **duplicate keys**, max/min values, negative values.
- Ordered outputs when sources may be unordered.
- Elements at **window**, prefix, or cross-partition boundaries.
- Sources mutated during reads: require snapshot/sync mechanisms rather than hoping no exception is thrown.
- **Double** results evaluated under tolerance policies; do not default to bit-exact equality.
- Callbacks throwing errors or performing I/O: test already-executed side effects and retry/cancellation policies.

## 22. Design Checklist Before Calling `parallel()`

1. **Define output.** Do you need one aggregated value, a Map, an ordered list, or prefix/window outputs?
2. **Choose split unit.** Independent elements or ranges with boundary dependencies?
3. **Check coverage.** No lost or duplicated output units; define overlap handling.
4. **Ensure snapshot.** Can the source mutate during traversal? Who owns the data and sync mechanism?
5. **Design a sufficient summary.** E.g., `(sum,count)` for average; do not round prematurely.
6. **Define combiner.** Is it associative? Does it have a valid identity on the domain?
7. **Check compatibility.** For three-arg reduce, does accumulator combine cleanly with partial results?
8. **Check ordering.** If non-commutative, is encounter order preserved? If unordered, must the algorithm change?
9. **Isolate side effects.** Avoid I/O or external state mutation inside accumulators when invocation count matters.
10. **Pick the API.** `reduce` for values; `collect` for containers; `parallelPrefix` for scans; multi-stage algorithms for global dependencies.
11. **Test laws and edge cases.** Test multiple cuts and sequential vs. parallel; check errors/overflow.
12. **Benchmark.** Enable parallel only where gains outweigh coordination, splitting, and combining overhead.

### 22.1. Quick Diagnostic Table

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Result changes when parallel | Non-associative combiner, wrong identity/combiner | Test laws and groupings |
| Total larger than expected | Elements processed twice; overlap not excluded | Check partition coverage and ownership |
| Total smaller than expected | Dropped partition; combiner discards one side | Test every cut point, check combiner |
| List duplicated/scrambled | Shared mutable accumulator, order confusion | Use proper collector and verify encounter order |
| Wrong average | Unweighted average of group averages | Combine `sum+count`, then divide once |
| `double` result differs by digits | Different rounding grouping | Define tolerance or specialized summation |
| Inconsistent reads | Mutable source modified during traversal | Explicit snapshot/sync contract |
| Parallel runs slower | Excessive splitting/merging, small data, contention | Benchmark and tune granularity |

## 23. Self-Check Exercises

**Question 1.** Distinguish concurrency and parallelism. Why is running an algorithm on multiple threads insufficient to guarantee a correct result?

**Question 2.** State associativity and identity element. How do addition and subtraction differ when passed to `reduce`?

**Question 3.** `[2,3,5,7]` is split into `[2,3,5]` and `[5,7]`. Where does summation go wrong even though addition is associative?

**Question 4.** Explain why commutativity is not required for ordered stream reductions. Give an example of an associative yet non-commutative operation.

**Question 5.** For `Stream<String>`, write the identity, accumulator, and combiner for a three-argument `reduce` computing total length as `long`.

**Question 6.** Write the compatibility law between `accumulator` and `combiner` for `reduce(identity,accumulator,combiner)`.

**Question 7.** A combiner returns `left` and discards `right`. Why might sequential execution hide the bug while parallel execution fails?

**Question 8.** Compute the average of `[10,20,100]` by splitting into `[10,20]` and `[100]`. Why is the average of the two averages wrong? State an appropriate summary.

**Question 9.** Why can `double` addition yield different results when regrouped? Give a three-number counterexample.

**Question 10.** An `ArrayList` is used as `reduce`'s identity and the accumulator calls `add`. Why is this wrong? Which API should build lists in parallel streams?

**Question 11.** Must `Spliterator.trySplit()` return half the data source? What do `ORDERED` and `CONCURRENT` signify?

**Question 12.** Why do prefix sums or sliding windows require different boundary handling than independent summation?

**Question 13.** If the source is an unordered `HashSet` and the reducer concatenates strings, should you promise a specific string order? What if order matters greatly?

**Question 14.** Does adding an `AtomicInteger` callback counter turn a `map` pipeline into a pure function? Why?

**Question 15.** Why does `List.copyOf(source)` not solve everything if another thread mutates `source` at the exact moment of copying?

**Question 16.** Why does an exception in one task of `parallelStream().forEach(order -> charge(order))` not mean all tasks were rolled back?

**Question 17.** When should `parallelStream` be avoided even when the combiner obeys all laws? Name at least three performance factors.

**Question 18.** Design a test plan for a custom reducer: beyond comparing a single sequential and parallel run, what else must be checked?

<details>
<summary>Suggested Answers</summary>

1. Concurrency is tasks progressing in overlapping intervals/coordinated together; parallelism is simultaneous execution on multiple processing units. Correctness also needs complete non-overlapping data splits and lawful combination.
2. Associativity: `(a⊕b)⊕c=a⊕(b⊕c)`; identity `e⊕a=a⊕e=a`. Addition with 0 works; subtraction is non-associative and 0 is not a left identity.
3. Element `5` is counted twice. A lawful combiner cannot compensate for an invalid partition.
4. String concatenation is associative yet non-commutative; an ordered stream preserves logical encounter order when merging partial results.
5. `identity=0L`, `accumulator=(sum,text)->sum+text.length()`, `combiner=Long::sum`, within numeric limits preserving business sum validity.
6. `combine(u,accumulate(identity,t)) == accumulate(u,t)`; folding one element directly must match creating a single-element partition and merging it.
7. Sequentially, the combiner may not be invoked in a way that exposes the bug; with multiple partitions, right-side results are dropped.
8. Groups differ in size. Merge `(sum,count)`: `(30,2)+(100,1)=(130,3)`, then divide `130/3`.
9. IEEE 754 rounding makes floating-point addition inexact under regrouping; e.g., `1e16`, `-1e16`, `1.0` yield 1 and 0 under the two groupings.
10. `reduce` expects combining values with an immutable-style identity rather than mutating one shared mutable object; use `collect` with a supplier creating fresh containers.
11. No. `trySplit()` may return null or split per source strategy; `ORDERED` indicates encounter order, `CONCURRENT` indicates support for concurrent modification per source contract without promising snapshots.
12. Prefix sums need earlier partition totals; windows need boundary-adjacent elements. Use multi-stage scans or overlap with clear output ownership.
13. No. Choose an ordered source or sort explicitly, and use a combiner preserving logical order.
14. No. Atomic ensures counter atomicity yet remains a side effect and schedule-dependent.
15. If the source mutates while copying, the copy does not guarantee a consistent snapshot. Synchronization, versioning, or a source snapshot API is needed.
16. Other tasks may have already charged. Parallel Streams provide no distributed transactions or rollback; dedicated idempotency/I/O orchestration is required.
17. E.g., small data, per-element work too cheap, poorly splittable source, expensive combiner, memory contention, or heavy ordering constraints.
18. Test two-sided identity, associativity, compatibility, empty source, all cut points on small samples, overflow, ordering, concurrent/mutable data, and error/side-effect policies.

</details>

## Key Takeaways

- **Associative combination** permits regrouping; a **valid identity** handles empty partitions and initializes multiple partial results.
- **Proper data partitioning** requires completeness, no duplicate output units, contract-stable sources, and proper boundary or order handling when the algorithm demands it.
- **Commutativity is not required for ordered reductions**; however, when sources/collectors are unordered, order-sensitive combiners lack deterministic meaning.
- Three-argument `reduce` requires **compatible accumulator and combiner**; `collect` fits building mutable containers via independent suppliers.
- **Algebraically valid does not mean valid for machine types**: `double` rounds depending on grouping and `int` can overflow business totals.
- **Do not use shared mutable state, I/O, or concurrently mutated sources** inside callbacks merely because a pipeline uses `parallel()`.
- **Pick the right summary and algorithm**: averages need `(sum,count)`; prefix/window/top-k need boundary data or multiple stages.
- **Test laws first, benchmark second**. Parallelism only helps when real gains exceed splitting, coordination, and merging overhead.
