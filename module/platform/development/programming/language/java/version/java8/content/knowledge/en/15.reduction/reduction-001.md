# Reduction in Java Streams: Aggregation Operations and the Associativity Requirement

## Learning Objectives

After this lesson, you can:

1. Explain how reduction transforms multiple Stream elements into a single result such as a sum, product, maximum value, or summary statistics.
2. Distinguish `identity`, `accumulator`, and `combiner` across the overloads of `Stream.reduce(...)`.
3. Prove why the combining operation must be **associative** so that a reduction can be split and computed in parallel correctly.
4. Recognize mistakes when using subtraction, a wrong identity, shared state, rounding operations, or mutable structures.
5. Choose `reduce`, `collect`, or specialized terminal operations suited to real-world requirements.

This lesson focuses on the Stream API introduced in Java 8, which **remains the current API in modern Java versions**. Standalone examples use Java 17 or later; they do not rely on deprecated APIs.

## 1. What Is Reduction?

Reduction (also known as *fold*) is the process of combining elements into an aggregated result:

- A list of numbers → sum, product, min, max.
- A list of strings → a concatenated string.
- A list of objects → an immutable summary, such as a count and total value.

For example, with the numbers [2, 3, 5] and addition:

~~~text
         2    3    5
         \    |    /
          accumulate
              |
             10
~~~

A loop can maintain a total variable and update it sequentially. `Stream.reduce` expresses the aggregation operation at a higher level and allows the library to execute it in various ways, including splitting it into chunks and then combining the results. The correctness of that splitting and combining depends on the underlying algebraic rules.

Reduction operations are terminal operations: they trigger the Stream pipeline and produce a result. Once a Stream has been consumed, it must not be reused to run another terminal operation; create a new Stream from the source when needed.

## 2. Associativity: The Core Condition

A binary operation `op` is **associative** if for all `a`, `b`, `c` in the valid value domain:

~~~text
op(op(a, b), c) = op(a, op(b, c))

Short form: (a op b) op c = a op (b op c)
~~~

This condition states that **you may change the parenthesization**, meaning how operations are grouped, while keeping the same result. It does not permit arbitrarily reordering elements.

Example with integer addition (under Java integer semantics):

~~~text
(2 + 3) + 5 = 10
2 + (3 + 5) = 10
~~~

Conversely, subtraction is not associative:

~~~text
(10 - 5) - 2 = 3
10 - (5 - 2) = 7
~~~

When a reduction runs in parallel, the system can split `[a, b, c, d]` into groups and then aggregate:

~~~text
Sequential:  (((a op b) op c) op d)
Split in half: (a op b) op (c op d)
~~~

If `op` is associative, the two groupings are mathematically equivalent. If not, the result may depend on how the Stream is partitioned and combined. Do not treat the result of a single test run of `parallelStream()` as a guarantee for other runs.

### Associative vs. Commutative

- **Associative:** `(a op b) op c = a op (b op c)`, changing only the grouping.
- **Commutative:** `a op b = b op a`, swapping the positions of the two operands.

String concatenation is associative because `("A" + "B") + "C"` equals `"A" + ("B" + "C")`, but it is not commutative: `"AB"` differs from `"BA"`. Therefore, **commutativity is not required to use `reduce`**. However, if the result is order-sensitive, the Stream source and encounter order must be considered: a Stream from a `List` has a deterministic order, whereas a source such as a `HashSet` does not guarantee a fixed iteration order.

It is also necessary to separate **mathematical associativity** from **precision in computer representation**: `double` addition may fail to be associative due to rounding; see section 8.

## 3. Three Components: identity, accumulator, combiner

| Component | Role | Sum example |
|---|---|---|
| **identity** | Neutral value; initializes a partial result and represents the result when the Stream is empty in overloads with identity | `0` |
| **accumulator** | Combines an existing result with a new element | `(sum, x) → sum + x` |
| **combiner** | Combines two partial results, especially during parallel processing | `(left, right) → left + right` |

### Identity Must Be Truly Neutral

For a binary operation `op`, a value `e` is an identity when combining `e` with a value does not change that value (on the side required by the contract). Familiar examples:

| Aggregation operation | Correct identity | Reason |
|---|---|---|
| Integer addition | `0` | `0 + x = x` |
| Integer multiplication | `1` | `1 × x = x` |
| String concatenation | Empty string `""` | `"" + s = s` |
| Boolean OR | `false` | `false OR b = b` |
| Boolean AND | `true` | `true AND b = b` |

**Identity is not an "arbitrary starting value."** If you want to add a constant after computing the sum, aggregate using `identity = 0` and then add the constant to the final result.

Incorrect example: `numbers.parallelStream().reduce(10, Integer::sum)`. In a parallel reduction, `10` can be used as the initial value of **multiple** partial results, so this addition does not reliably express "sum of elements + 10." With `[1, 2, 3]`, a sequential stream returns `16`; how many times `10` is added in a parallel stream depends on how it is partitioned. Correct approach:

~~~java
int sumPlusTen = numbers.parallelStream()
        .reduce(0, Integer::sum) + 10;
~~~

This is an illustrative code snippet, with the variable `numbers` already declared as `List<Integer>`.

### Additional Rules

The accumulation and combination functions must be:

- Associative as required by the overload.
- **Stateless:** not dependent on external counters or mutable results that change between calls.
- **Non-interfering:** not modifying the Stream's data source while the pipeline runs.
- Producing meaningful results independent of the partitioning strategy; the required operations must be compatible with one another.

Functions with side effects easily cause race conditions, inconsistent results, and hard-to-reproduce bugs. Use pure functions, especially when `parallelStream()` is involved.

## 4. Three Overloads of Stream.reduce

### 4.1. reduce(BinaryOperator<T>) — without identity

~~~java
Optional<T> reduce(BinaryOperator<T> accumulator)
~~~

The library takes the first element as the initial accumulated value. An empty Stream returns `Optional.empty()`; a non-empty Stream returns an `Optional` containing the result. The accumulator must be associative.

~~~java
Optional<Integer> maximum = numbers.stream()
        .reduce(Integer::max);
~~~

This form is useful when **there is no natural neutral value suited to the data domain**, such as finding a maximum without wanting to choose a dummy value as the maximum of an empty Stream. Use `orElse`, `orElseThrow`, or handle the `Optional` explicitly; do not call `get()` without checking whether a value is present.

The reduction function must not return `null` to represent "not found": this overload can throw `NullPointerException` if the reduction result is `null`.

### 4.2. reduce(T identity, BinaryOperator<T>) — same input/output type

~~~java
T reduce(T identity, BinaryOperator<T> accumulator)
~~~

`identity` must be neutral with respect to `accumulator`; `accumulator` must be associative, stateless, and non-interfering.

~~~java
int total = numbers.stream().reduce(0, Integer::sum);
int product = numbers.stream().reduce(1, (a, b) -> a * b);
~~~

This form returns `T` directly, even when the Stream is empty (in which case the result is `identity`). Do not use an incorrect identity merely to avoid handling the empty case.

### 4.3. reduce(U identity, BiFunction<U,T,U>, BinaryOperator<U>)

General signature (with wildcards omitted for readability in the heading):

~~~java
<U> U reduce(
    U identity,
    BiFunction<U, ? super T, U> accumulator,
    BinaryOperator<U> combiner
)
~~~

The element type `T` can differ from the result type `U`. The `accumulator` adds a `T` element into an intermediate `U` result; the `combiner` merges two `U` results.

For every intermediate result `u` and element `t`, the conditions that must hold are:

~~~text
combine(identity, u) = u
combine(combine(a, b), c) = combine(a, combine(b, c))
combine(u, accumulate(identity, t)) = accumulate(u, t)
~~~

The third condition is called **compatibility between the combiner and the accumulator**. It guarantees that "accumulating element `t` directly into `u`" is equivalent to "computing the contribution of `t` and then combining it into `u`." Checking only that the combiner is associative while omitting the compatibility condition can still yield wrong results.

Example of summing string lengths:

~~~java
List<String> names = List.of("An", "Binh", "Chi");

int totalLength = names.parallelStream().reduce(
        0,
        (length, name) -> length + name.length(),
        Integer::sum
);
~~~

Here `T = String` and `U = Integer`. The identity is `0`; the accumulator converts a string into its character count contribution; the combiner adds two intermediate totals. With `u = 5` and `t = "An"`:

~~~text
combine(5, accumulate(0, "An")) = 5 + 2 = 7
accumulate(5, "An")             = 5 + 2 = 7
~~~

In cases where you only need to transform the type and then sum, the approach below is usually clearer and more specialized:

~~~java
int totalLength = names.parallelStream()
        .mapToInt(String::length)
        .sum();
~~~

The three-parameter overload is not always necessary; prefer more readable APIs when expressiveness and performance fit.

## 5. Practice Program: Correct Aggregations

Save as `ReductionBasics.java` and run with JDK 17 or later:

~~~java
import java.util.List;
import java.util.Optional;
import java.util.stream.Stream;

public class ReductionBasics {
    public static void main(String[] args) {
        List<Integer> values = List.of(2, 3, 5);
        List<String> names = List.of("An", "Binh", "Chi");

        int sequentialSum = values.stream()
                .reduce(0, Integer::sum);

        int parallelSum = values.parallelStream()
                .reduce(0, Integer::sum);

        int product = values.stream()
                .reduce(1, (a, b) -> a * b);

        Optional<Integer> maximum = values.stream()
                .reduce(Integer::max);

        Optional<Integer> emptyMaximum = Stream.<Integer>empty()
                .reduce(Integer::max);

        int totalLength = names.parallelStream().reduce(
                0,
                (length, name) -> length + name.length(),
                Integer::sum
        );

        System.out.println("sequentialSum=" + sequentialSum);
        System.out.println("parallelSum=" + parallelSum);
        System.out.println("product=" + product);
        System.out.println("maximum=" + maximum.orElseThrow());
        System.out.println("emptyMaximum=" +
                (emptyMaximum.isEmpty() ? "none" : emptyMaximum.get()));
        System.out.println("totalLength=" + totalLength);
    }
}
~~~

~~~text
javac ReductionBasics.java
java ReductionBasics

sequentialSum=10
parallelSum=10
product=30
maximum=5
emptyMaximum=none
totalLength=9
~~~

The sum and product use appropriate identities. `Integer::sum` and integer multiplication are associative under Java's `int` arithmetic. If the goal is an **exact mathematical sum beyond the `int` range**, use an appropriate data type (such as `BigInteger`) instead of silently accepting overflow.

## 6. Designing a Reduction for Custom Aggregated Results

Sometimes you need both count and sum simultaneously to compute an average. **The average of two groups must not automatically be computed as the arithmetic mean of the two averages**, because the number of elements in each group may differ.

For example, consider two groups `{10}` and `{20, 30, 40}`: the group averages are `10` and `30` respectively; the true average of all four numbers is `25`, not `(10 + 30) / 2 = 20`.

Instead, maintain an **immutable** aggregated state consisting of `(count, sum)`. Merge two groups by adding their `count` and `sum` respectively. This operation is associative and has identity `(0, 0)`.

File `StatsReduction.java`, runnable on Java 17 or later:

~~~java
import java.util.stream.Stream;

public class StatsReduction {
    record Stats(long count, long sum) {
        Stats add(int value) {
            return new Stats(count + 1, sum + value);
        }

        Stats combine(Stats other) {
            return new Stats(count + other.count, sum + other.sum);
        }
    }

    public static void main(String[] args) {
        Stats result = Stream.of(4, 6, 8)
                .parallel()
                .reduce(
                        new Stats(0, 0),
                        Stats::add,
                        Stats::combine
                );

        System.out.println("count=" + result.count()
                + ", sum=" + result.sum());
        System.out.println("average="
                + (double) result.sum() / result.count());
    }
}
~~~

~~~text
javac StatsReduction.java
java StatsReduction

count=3, sum=18
average=6.0
~~~

**Explanation:**

1. **`Stats(0, 0)`** is the identity: combining it with any valid `Stats` keeps `count` and `sum` unchanged.
2. **`add(int value)`** creates a new `Stats`, incrementing `count` and adding the value to `sum`; it does not mutate the old object.
3. **`combine(Stats other)`** merges two intermediate results using addition on both components.
4. Compatibility: `combine(u, add(identity, t))` produces the exact same result as `add(u, t)`.
5. Splitting the Stream into arbitrary groups and then calling `combine` still yields the same `(count, sum)` pair, provided no overflow occurs. Do not divide when `count = 0`; use `OptionalDouble` or handle the empty state separately.

In practical work, for standard integer statistics, you can use `IntStream.summaryStatistics()` (or `DoubleStream.summaryStatistics()`) instead of rewriting a `Stats` type. The custom-designed pattern above helps you understand the exact contracts that must be satisfied when aggregating custom data.

## 7. When to Use reduce vs. collect?

Both belong to the reduction family, but their mechanisms suit different result types:

| Need | Recommendation | Why |
|---|---|---|
| Sum of integers | `mapToInt(...).sum()` or `IntStream.sum()` | Specialized API, clear intent |
| Min/max without wanting to invent an identity | `min(...)`, `max(...)`, or `reduce(...)` returning `Optional` | Handles empty Streams cleanly |
| Producing an immutable value from multiple elements | `reduce` with pure operators | Intermediate results can be merged safely |
| Gathering into a List/Set/Map | `collect(...)` or `Stream.toList()` when appropriate | Purpose-built mutable reduction mechanism |
| Joining multiple strings | `Collectors.joining(delimiter)` | Avoids unnecessary repeated temporary string creation |
| Counting/summing/multi-field statistics | `summaryStatistics()`, `collectingAndThen()`, `teeing()`, or an appropriate `Collector` | Expresses result structure clearly |

**Dangerous bug:** using a mutable `ArrayList` as the identity and calling `add` directly on it inside the three-parameter `reduce`.

~~~java
// ANTI-PATTERN: do not use in production.
List<String> unsafe = names.parallelStream().reduce(
        new java.util.ArrayList<String>(),
        (list, name) -> {
            list.add(name);
            return list;
        },
        (left, right) -> {
            left.addAll(right);
            return left;
        }
);
~~~

This is an illustrative snippet with `names` already declared as `List<String>`. It violates the neutral identity contract and non-shared-state reduction: the same initial `ArrayList` object may participate in multiple tasks, leading to races, duplicated results, or errors. **Changing `parallelStream()` to `stream()` does not turn this pattern into a contract-compliant reduction design.**

Correct approach:

~~~java
List<String> safe = names.parallelStream()
        .toList();
~~~

Since Java 16, `Stream.toList()` returns an unmodifiable `List`. If you genuinely need a mutable `ArrayList`, use:

~~~java
List<String> mutable = names.parallelStream()
        .collect(java.util.stream.Collectors.toCollection(
                java.util.ArrayList::new));
~~~

`collect` provides fresh containers for partial aggregations, an accumulator to add elements, and a combiner to merge containers; it does not share a mutable identity the way `reduce` does.

## 8. Important Pitfalls Regarding Associativity

### 8.1. Subtraction and Division

These operations are not associative in general. Do not use `(a, b) -> a - b` or `(a, b) -> a / b` as a `reduce` operator while expecting invariant results under parallel processing.

~~~text
(10 - 5) - 2 = 3, but 10 - (5 - 2) = 7
(24 / 6) / 2 = 2, but 24 / (6 / 2) = 8
~~~

If the problem genuinely requires left-to-right subtraction, use an explicit sequential loop or redesign the aggregation into a structure with an associative combine operation; do not rely on an implicit grouping strategy.

### 8.2. Floating-Point Numbers

Because of IEEE 754 rounding after operations, `double` addition can produce different results when parenthesization changes:

~~~java
double a = 1.0e16;
double b = -1.0e16;
double c = 1.0;

System.out.println((a + b) + c); // 1.0
System.out.println(a + (b + c)); // 0.0
~~~

Consequently, bit-for-bit consistency is not guaranteed across all partitioning schemes and evaluation orders of a `double` reduction. For large sums, evaluate error bounds and numerical stability; `DoubleStream.sum()` uses an algorithm that improves accuracy, but **does not promise identical results across every summation order**. For currency or decimal addition requiring exactness, you can use `BigDecimal` initialized from decimal strings with addition that does not apply a rounding `MathContext` at every step. Round once at the end according to business rules.

### 8.3. Wrong Identity or Combiner

Common mistakes:

- Addition with `identity = 1` or `10`, skewing results across partitions.
- Accumulator computes sum while combiner takes max: the two operations are incompatible.
- Combiner discards one branch, e.g., `(left, right) -> left`.
- Combiner has side effects updating a shared `Map`, `List`, or external counter.

Verify not just the final output on a few inputs; explicitly write out the identity, associativity, and compatibility equations.

### 8.4. External State, Mutated Sources, and null

Do not update external mutable variables from a `reduce` lambda, do not modify the source collection while the pipeline is running, and do not depend on the invocation order of the accumulator. Avoid returning `null` from reduction operators; for the overload returning `Optional`, `null` is explicitly an error in Java.

### 8.5. Integer Overflow

Java `int` addition can overflow and produce wraparound results. Even though associativity still holds under modulo $2^{32}$ integer semantics for `int` addition, **that value may be wrong relative to the required business mathematical sum**. Use `long` if the range suffices, `BigInteger` if arbitrary-precision exact integers are needed, and consider `Math.addExact` when you want to detect overflow rather than receiving an unexpected negative or positive result.

### 8.6. Parallel Is Not Automatically Faster

`parallelStream()` incurs partitioning, scheduling, and result-merging overhead. For small datasets, very lightweight work, blocking I/O operations, or expensive combiners, it can be slower than a sequential Stream. Enable it only after having a contract-compliant operation and measuring performance on realistic workloads. Associativity is a condition for **correctness**, not a promise of **speedup**.

## 9. Proactively Checking Associativity

For an operation `op`, compare the two groupings across multiple `(a, b, c)` triples. The following example checks the small range `[-2, 2]` and shows that subtraction fails immediately within the sample set:

File `AssociativityCheck.java`:

~~~java
import java.util.function.IntBinaryOperator;

public class AssociativityCheck {
    static boolean associativeOnSample(IntBinaryOperator op) {
        for (int a = -2; a <= 2; a++) {
            for (int b = -2; b <= 2; b++) {
                for (int c = -2; c <= 2; c++) {
                    int left = op.applyAsInt(
                            op.applyAsInt(a, b), c);
                    int right = op.applyAsInt(
                            a, op.applyAsInt(b, c));
                    if (left != right) {
                        return false;
                    }
                }
            }
        }
        return true;
    }

    public static void main(String[] args) {
        System.out.println("add=" +
                associativeOnSample(Integer::sum));
        System.out.println("subtract=" +
                associativeOnSample((a, b) -> a - b));
    }
}
~~~

~~~text
javac AssociativityCheck.java
java AssociativityCheck

add=true
subtract=false
~~~

**Limitation:** testing on a finite set only helps find counterexamples; it does not prove the property for all elements. For custom aggregations, use algebraic reasoning or property-based tests, test empty Streams, single-element Streams, multi-element Streams, and compare sequential vs. parallel results on meaningful datasets. Also check the identity and compatibility equations for the three-parameter overload.

## 10. Checklist Before Writing a Reduction

1. Should the result be an immutable value or a mutable container? Containers usually belong with `collect`.
2. Is your operator associative within the **data domain and representation type in use**? Can you write a proof or counterexample?
3. Is `identity` truly a neutral value, including during parallel partitioning and for an empty Stream?
4. For the three-parameter `reduce`: is the combiner associative and compatible with the accumulator?
5. Are the lambdas stateless, non-interfering, free of side effects, and not sharing mutable objects?
6. Does element order matter? Does the source have a deterministic encounter order? Are you confusing associative with commutative?
7. Is there a risk of overflow, floating-point error, or rounding changing the result?
8. Is there a clearer specialized terminal operation, such as `sum`, `max`, `summaryStatistics`, `joining`, or `toList`?
9. Have you tested empty, single-element, and multi-element cases, and compared sequential against parallel? Have you benchmarked before using parallel?

## 11. Self-Check Questions

**Question 1.** Why is `reduce(0, Integer::sum)` suitable for summing integers, while `reduce(10, Integer::sum)` is unsuitable for computing "sum + 10"?

*Suggested answer:* `0` is the identity for addition; `10` is not neutral and can be introduced multiple times across branches of a parallel reduction. Add `10` after reducing with identity `0`.

**Question 2.** Is string concatenation associative? Does `reduce` require commutativity?

*Suggested answer:* String concatenation is associative but not commutative. `reduce` does not require commutativity; if the result depends on order, the encounter order from the source must be preserved.

**Question 3.** In `reduce(identity, accumulator, combiner)`, why is checking only that the combiner is associative insufficient?

*Suggested answer:* The accumulator and combiner must also satisfy `combine(u, accumulate(identity, t)) = accumulate(u, t)`; otherwise, merging partial results will differ from direct accumulation.

**Question 4.** To convert a `Stream<String>` into a `List<String>`, should you use `reduce` with an `ArrayList` or `collect`/`toList`?

*Suggested answer:* Use `collect` or `toList`; `reduce` with a shared mutable identity is a flawed design, especially dangerous in parallel.

**Question 5.** Can two `double` results summed under different parenthesizations differ?

*Suggested answer:* Yes, because of floating-point rounding; choose a numerical strategy appropriate for the required business precision.

## Current Reference Documentation

- Oracle Java SE 25 (LTS), Stream API: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html
- Oracle Java SE 25 (LTS), Stream package — Reduction operations & Associativity: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/package-summary.html
- Oracle Java SE 25 (LTS), Collectors API: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Collectors.html

The contracts for associativity, identity, combiner, and reduction presented above remain the foundation for using Streams correctly in modern Java.