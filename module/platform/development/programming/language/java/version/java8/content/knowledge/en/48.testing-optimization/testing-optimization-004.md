# Testing Collectors for Identity and Associativity Laws in Java Streams

## 1. Why do custom Collectors need law-based testing?

Java Streams aggregate data using `Stream.collect(Collector)`. For built-in collectors like `Collectors.toList()` or `Collectors.groupingBy()`, the contract is already implemented by the JDK. When writing a custom `Collector<T, A, R>`, you must ensure that accumulating and combining partial results remains correct whether the stream runs sequentially or splits for parallel execution.

The two most important algebraic laws are:

- **Identity constraint:** combining an accumulated state with an empty accumulator created by the supplier must produce a result equivalent to the original state.
- **Associativity constraint:** splitting the input into parts, accumulating separately, and combining under different parenthesizations must produce a result equivalent to sequential accumulation.

These are correctness requirements for a custom collector. The Stream runtime is free to split data into multiple parts and invoke the combiner in a tree structure. A collector is only correct if every valid partitioning preserves the semantics of the result.

For example, a summing collector must combine partition sums into the sum of the entire input. A string-joining collector must preserve encounter order if the result is ordered. A counting or min/max collector must properly handle empty partitions as well.

This article builds a law-testing workflow for custom collectors: checking state through the finisher, testing multiple split points and parenthesizations, verifying characteristics, and comparing sequential against parallel streams.

## 2. Structure of a Collector

A collector consists of five components:

| Component | Type | Responsibility |
| --- | --- | --- |
| Supplier | `Supplier<A>` | Creates a new empty accumulator |
| Accumulator | `BiConsumer<A, T>` | Adds an element `T` into accumulator `A` |
| Combiner | `BinaryOperator<A>` | Combines two accumulators into one |
| Finisher | `Function<A, R>` | Transforms accumulator `A` into result `R` |
| Characteristics | `Set<Collector.Characteristics>` | Declares properties regarding concurrency, ordering, and finishing |

General signature:

```java
public interface Collector<T, A, R> {
    Supplier<A> supplier();
    BiConsumer<A, T> accumulator();
    BinaryOperator<A> combiner();
    Function<A, R> finisher();
    Set<Characteristics> characteristics();
}
```

`T` is the stream element type, `A` is the intermediate state type, and `R` is the final result type. They may be the same, though it is not required.

Statistics collector example:

- `T = Integer`: each input element is an integer.
- `A = Stats`: mutable state holding `count`, `sum`, `min`, `max`.
- `R = StatsResult`: immutable result returned after finishing.

Separating `A` and `R` lets the collector use an efficient mutable structure while aggregating data yet still return an immutable result to callers.

## 3. Identity law (identity constraint)

### 3.1. Statement of the law

Given an accumulator `a` that already holds data, call the supplier to create an empty state `e`. When combining `a` with `e`, the result must be equivalent to `a`:

```java
A a = ...;
A empty = supplier.get();
A combined = combiner.apply(a, empty);
```

Condition:

```text
equivalent(combiner.apply(a, supplier.get()), a)
```

This is **right identity** of the combiner per the `Collector` contract. For collectors whose merge operation is designed as a monoid, you should also check left identity:

```java
equivalent(combiner.apply(supplier.get(), a), a)
```

The `Collector` contract explicitly specifies combining with an empty accumulator on the right. Checking both sides is a stronger check for collectors with a two-sided identity.

### 3.2. Statistics accumulator example

```java
final class Stats {
    long count;
    long sum;
    int min = Integer.MAX_VALUE;
    int max = Integer.MIN_VALUE;
}
```

An empty accumulator has `count = 0`, `sum = 0`. When combined with an empty accumulator, the fields of the populated accumulator must remain unchanged. When the left accumulator is empty and the right holds data, the result must be equivalent to the right side.

A buggy combiner might reset min/max to default values or add an invalid initial value. Identity tests catch this bug even when a few non-empty stream runs happen to pass.

### 3.3. Supplier must create a fresh container

For a mutable accumulator, each call to `supplier` must produce an independent container:

```java
A first = supplier.get();
A second = supplier.get();

if (first == second) {
    throw new AssertionError("supplier reused a mutable container");
}
```

If the supplier returns the same shared object, partitions can overwrite each other's data. Never use a mutable static singleton as the empty accumulator.

### 3.4. Capture the result before the combiner mutates

Many combiners are allowed to mutate the left-hand accumulator and return it. Therefore, when testing identity, capture the expected result **before calling the combiner**:

```java
R expected = finisher.apply(a);
A combined = combiner.apply(a, supplier.get());
R actual = finisher.apply(combined);

assertEquivalent(expected, actual);
```

If you keep a reference to `a` and compare after the combiner mutates it, you may accidentally compare the same object against itself and miss bugs.

## 4. Associativity law (associativity constraint)

### 4.1. Statement of the law

Suppose the input is split into three contiguous segments `P1`, `P2`, `P3`. Accumulating each segment produces `a`, `b`, `c`. Both parenthesizations must yield equivalent results:

```text
left  = combine(combine(a, b), c)
right = combine(a, combine(b, c))
```

Both must be equivalent to sequentially accumulating the entire input:

```text
sequential = accumulate(P1 + P2 + P3)
```

Associativity allows the runtime to choose different merge tree structures. If a combiner is only valid under one specific merge order, parallel reduction can return wrong results.

### 4.2. Why is one parallelStream run not enough?

A single call to `input.parallelStream().collect(customCollector)` exercises only whichever partitioning and combining the runtime happens to pick during that execution. It does not guarantee every split point, every parenthesization, or empty partitions were tested.

A combiner bug might happen not to trigger with the current test's input size, thread count, or data split. Therefore, test the laws directly with controlled partitions, and still run parallel stream tests afterwards.

### 4.3. Testing three partitions and both parenthesizations

For each pair of split points `0 <= i <= j <= n`:

- `P1 = input[0, i)`.
- `P2 = input[i, j)`.
- `P3 = input[j, n)`.

Compute three independent accumulators and test both:

```java
combine(combine(a, b), c)
combine(a, combine(b, c))
```

This loop covers empty partitions at the beginning, middle, or end. For an input of `n` elements, the number of contiguous three-part splits across two cut points is `(n + 1)(n + 2) / 2`.

### 4.4. Combiners may mutate the left side

Common pattern:

```java
static Stats combine(Stats left, Stats right) {
    left.count += right.count;
    left.sum += right.sum;
    left.min = Math.min(left.min, right.min);
    left.max = Math.max(left.max, right.max);
    return left;
}
```

Mutating the left side is acceptable. However, you must not depend on an accumulator always being on the left or being combined once in a fixed order. Create fresh accumulators for each test branch; do not reuse state already consumed in another combine operation.

## 5. Defining "equivalence" for collector results

The laws do not require internal accumulators to share object identity or memory layout. What must be preserved is **result semantics**.

For a collector with a finisher, the usual comparison is:

```java
R expected = finisher.apply(sequentialAccumulator);
R actual = finisher.apply(combinedAccumulator);

assertEquivalent(expected, actual);
```

If `R` implements domain-appropriate `equals`, `assertEquals` can be used. If results are floating-point numbers, addition order can introduce rounding differences; an appropriate comparator/tolerance or arithmetic rule is needed.

Examples:

- Count/sum/min/max statistics: compare field by field.
- Unordered set: compare using set equality.
- Ordered list: compare exact elements and order.
- Monetary totals: use an appropriate arithmetic type like `BigDecimal` with defined scale/rounding rules.
- Floating-point sums: define a tolerance or numerically stable summation algorithm.

Do not use `toString()` indiscriminately for every collector; equivalence must reflect the business contract.

## 6. Three Characteristics of a Collector

`Collector.Characteristics` has three values:

| Characteristic | Meaning | Declare only when |
| --- | --- | --- |
| `CONCURRENT` | Accumulator may be called concurrently on the same result container | Accumulator is genuinely thread-safe |
| `UNORDERED` | Collection operation does not commit to preserving encounter order | Result does not depend on input order |
| `IDENTITY_FINISH` | Finisher is identity; `A` can be cast to `R` | `A` and `R` are compatible, no transformation needed |

### 6.1. CONCURRENT does not mean "parallel-capable"

A collector without `CONCURRENT` can still be used with parallel streams. The runtime typically creates separate accumulators per partition and merges them via the combiner.

`CONCURRENT` means the accumulator may be called from multiple threads on **the exact same container**. If the mutable state is an `ArrayList` or an unsynchronized object, do not declare this characteristic arbitrarily.

For a concurrent collector, test race conditions and thread safety separately. Single-threaded identity/associativity tests do not prove an accumulator is safe under concurrent mutation.

### 6.2. UNORDERED is valid only when results do not depend on encounter order

Collectors computing `count`, `sum`, `min`, `max` typically do not depend on order, so they can be marked `UNORDERED` provided the operations and numeric types genuinely preserve that semantics.

Collectors appending elements to a list or building a string in input order generally **must not** be marked `UNORDERED`. Combining can be associative without being commutative:

```text
("ab" + "c") == ("a" + "bc")  // true
"ab" + "c" != "c" + "ab"      // true
```

Associativity does not require the combine operation to be commutative. Do not add `UNORDERED` just because a current parallel test happens to produce matching results.

### 6.3. IDENTITY_FINISH is only for a genuine identity finisher

If accumulator `A` is itself the result `R` and the finisher merely returns that object unchanged, `IDENTITY_FINISH` may be declared. If the finisher creates a new DTO, immutable result, string, or different aggregate type, do not declare it.

When `IDENTITY_FINISH` is present, the runtime is permitted to skip the finisher and perform an unchecked cast from `A` to `R`. Misdeclaring it can cause type errors or return intermediate state instead of the expected result.

## 7. Ordered collectors vs. unordered collectors

A collector that preserves encounter order must keep ordering when the combiner merges two partitions: the left partition must precede the right partition if the stream has encounter order.

Example list-collecting collector:

```java
List<String> left = new ArrayList<>(Arrays.asList("A", "B"));
List<String> right = new ArrayList<>(Arrays.asList("C", "D"));
left.addAll(right);
```

The result `A, B, C, D` is correct when `left` is the input segment preceding `right`. Reversing the combine operands changes the result.

Do not swap the two operands and require identical results if the collector is ordered. Associativity does not allow swapping operand order.

If a collector is marked `UNORDERED`, try input permutations and verify equivalent results. If it is not marked `UNORDERED`, do not ignore order during comparison.

**Distinguish three concepts:**

- **Associative:** changing grouping parentheses when combining does not change the result.
- **Commutative:** swapping two operands does not change the result.
- **Unordered collector:** result makes no promise to preserve encounter order.

Associativity does not imply commutativity. An ordered collector can be completely associative without being unordered.

## 8. Testing the finisher

The finisher converts accumulator `A` into result `R`. It is also part of the contract and must be tested.

### 8.1. Finisher should not depend on invocation count

Normally, the finisher is invoked after accumulation completes. Do not write a finisher with side effects, database writes, or business counter increments. A collector should produce the result cleanly from intermediate state.

### 8.2. Finisher can produce an immutable snapshot

```java
StatsResult finish(Stats stats) {
    return new StatsResult(stats.count, stats.sum, stats.min, stats.max);
}
```

This separates the mutable accumulator from the public result. Tests should verify the result does not change if the accumulator is subsequently mutated after finishing, when the result API is expected to be immutable.

### 8.3. Do not declare IDENTITY_FINISH for a type-converting finisher

If `Stats` is converted to `StatsResult`, the finisher is not identity. The collector's characteristics must omit `IDENTITY_FINISH`. This is an easy misconfiguration to overlook because sequential tests may still pass before the runtime optimizes the reduction.

## 9. Designing the statistics collector used in testing

The example creates a collector accepting `Integer` and returning `StatsResult`:

- `supplier` creates an empty `Stats`.
- `accumulator` increments `count`, adds to `sum`, updates `min`/`max`.
- `combiner` merges `count`, `sum`, `min`/`max` into the left state.
- `finisher` builds an immutable result.
- `UNORDERED` is declared because statistics do not depend on order.
- `CONCURRENT` is not declared because mutable `Stats` is not thread-safe.
- `IDENTITY_FINISH` is not declared because `Stats` is converted to `StatsResult`.

To avoid silent overflow in the example, `count` and `sum` use `Math.addExact`. For larger input ranges, overflow fails clearly rather than wrapping silently.

## 10. Complete Java 8 program testing identity and associativity

Create **`CollectorLawDemo.java`**. The program uses only the JDK, needing no database or external test library.

```java
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.function.BiConsumer;
import java.util.function.BinaryOperator;
import java.util.function.Function;
import java.util.function.Supplier;
import java.util.stream.Collector;

public class CollectorLawDemo {
    static final class Stats {
        long count;
        long sum;
        int min = Integer.MAX_VALUE;
        int max = Integer.MIN_VALUE;

        void add(Integer value) {
            if (value == null) {
                throw new NullPointerException("value");
            }
            count = Math.addExact(count, 1L);
            sum = Math.addExact(sum, value.longValue());
            min = Math.min(min, value);
            max = Math.max(max, value);
        }

        static Stats combine(Stats left, Stats right) {
            boolean leftWasEmpty = left.count == 0L;

            left.count = Math.addExact(left.count, right.count);
            left.sum = Math.addExact(left.sum, right.sum);

            if (right.count != 0L) {
                if (leftWasEmpty) {
                    left.min = right.min;
                    left.max = right.max;
                } else {
                    left.min = Math.min(left.min, right.min);
                    left.max = Math.max(left.max, right.max);
                }
            }
            return left;
        }
    }

    static final class StatsResult {
        final long count;
        final long sum;
        final int min;
        final int max;

        StatsResult(Stats stats) {
            this.count = stats.count;
            this.sum = stats.sum;
            this.min = stats.count == 0L ? 0 : stats.min;
            this.max = stats.count == 0L ? 0 : stats.max;
        }

        double average() {
            return count == 0L ? 0.0 : (double) sum / count;
        }

        @Override
        public boolean equals(Object other) {
            if (!(other instanceof StatsResult)) {
                return false;
            }
            StatsResult that = (StatsResult) other;
            return count == that.count
                && sum == that.sum
                && min == that.min
                && max == that.max;
        }

        @Override
        public int hashCode() {
            int result = (int) (count ^ (count >>> 32));
            result = 31 * result + (int) (sum ^ (sum >>> 32));
            result = 31 * result + min;
            result = 31 * result + max;
            return result;
        }

        @Override
        public String toString() {
            return "count=" + count
                + ", sum=" + sum
                + ", min=" + min
                + ", max=" + max
                + ", average=" + average();
        }
    }

    static final Supplier<Stats> SUPPLIER = Stats::new;
    static final BiConsumer<Stats, Integer> ACCUMULATOR = Stats::add;
    static final BinaryOperator<Stats> COMBINER = Stats::combine;
    static final Function<Stats, StatsResult> FINISHER = StatsResult::new;

    static final Collector<Integer, Stats, StatsResult> COLLECTOR =
        Collector.of(
            SUPPLIER,
            ACCUMULATOR,
            COMBINER,
            FINISHER,
            Collector.Characteristics.UNORDERED
        );

    static Stats accumulate(List<Integer> values) {
        Stats state = SUPPLIER.get();
        for (Integer value : values) {
            ACCUMULATOR.accept(state, value);
        }
        return state;
    }

    static StatsResult finish(Stats state) {
        return FINISHER.apply(state);
    }

    static void assertEquivalent(
            StatsResult expected, StatsResult actual, String label) {
        if (!expected.equals(actual)) {
            throw new AssertionError(
                label + ": expected " + expected + " but got " + actual);
        }
    }

    static int[] verifyLaws(List<List<Integer>> cases) {
        int identityChecks = 0;
        int associativityPartitions = 0;

        for (List<Integer> values : cases) {
            StatsResult baseline = finish(accumulate(values));

            for (int i = 0; i <= values.size(); i++) {
                List<Integer> prefix = values.subList(0, i);

                Stats rightState = accumulate(prefix);
                StatsResult rightExpected = finish(rightState);
                Stats rightCombined = COMBINER.apply(
                    rightState, SUPPLIER.get());
                assertEquivalent(
                    rightExpected, finish(rightCombined), "right identity");
                identityChecks++;

                Stats leftState = accumulate(prefix);
                StatsResult leftExpected = finish(leftState);
                Stats leftCombined = COMBINER.apply(
                    SUPPLIER.get(), leftState);
                assertEquivalent(
                    leftExpected, finish(leftCombined), "left identity");
                identityChecks++;
            }

            for (int i = 0; i <= values.size(); i++) {
                for (int j = i; j <= values.size(); j++) {
                    List<Integer> first = values.subList(0, i);
                    List<Integer> second = values.subList(i, j);
                    List<Integer> third = values.subList(j, values.size());

                    Stats leftGrouped = COMBINER.apply(
                        COMBINER.apply(
                            accumulate(first), accumulate(second)),
                        accumulate(third));

                    Stats rightGrouped = COMBINER.apply(
                        accumulate(first),
                        COMBINER.apply(
                            accumulate(second), accumulate(third)));

                    assertEquivalent(
                        baseline, finish(leftGrouped), "left association");
                    assertEquivalent(
                        baseline, finish(rightGrouped), "right association");

                    associativityPartitions++;
                }
            }
        }

        return new int[] {identityChecks, associativityPartitions};
    }

    public static void main(String[] args) {
        List<Integer> values = Arrays.asList(
            -4, 10, 10, 0, 3, -9,
            Integer.MIN_VALUE, Integer.MAX_VALUE);

        List<List<Integer>> cases = Arrays.asList(
            Collections.<Integer>emptyList(),
            Collections.singletonList(42),
            values
        );

        Stats first = SUPPLIER.get();
        Stats second = SUPPLIER.get();
        if (first == second) {
            throw new AssertionError("supplier reused a mutable container");
        }

        int[] checks = verifyLaws(cases);

        if (!COLLECTOR.characteristics().contains(
                Collector.Characteristics.UNORDERED)) {
            throw new AssertionError("UNORDERED characteristic missing");
        }
        if (COLLECTOR.characteristics().contains(
                Collector.Characteristics.CONCURRENT)) {
            throw new AssertionError("mutable Stats is not concurrent");
        }
        if (COLLECTOR.characteristics().contains(
                Collector.Characteristics.IDENTITY_FINISH)) {
            throw new AssertionError("finisher is not identity");
        }

        StatsResult sequential = values.stream().collect(COLLECTOR);
        StatsResult parallel = values.parallelStream().collect(COLLECTOR);
        assertEquivalent(
            sequential, parallel, "sequential vs parallel");

        List<Integer> reversed = Arrays.asList(
            Integer.MAX_VALUE, Integer.MIN_VALUE,
            -9, 3, 0, 10, 10, -4);
        StatsResult reversedResult = reversed.stream().collect(COLLECTOR);
        assertEquivalent(
            sequential, reversedResult, "unordered permutation");

        System.out.println("fresh supplier containers: PASS");
        System.out.println("identity checks: " + checks[0]);
        System.out.println(
            "associativity partitions checked: " + checks[1]);
        System.out.println("sequential result: " + sequential);
        System.out.println("parallel result: " + parallel);
        System.out.println(
            "collector characteristics: " + COLLECTOR.characteristics());
        System.out.println("unordered permutation: PASS");
        System.out.println("law checks: PASS");
    }
}
```

Compile and run with a newer JDK supporting `--release`:

```bash
javac --release 8 -encoding UTF-8 CollectorLawDemo.java
java CollectorLawDemo
```

If running directly on JDK 8, omit the `--release 8` flag:

```bash
javac -encoding UTF-8 CollectorLawDemo.java
java CollectorLawDemo
```

**Exact stdout:**

```text
fresh supplier containers: PASS
identity checks: 24
associativity partitions checked: 49
sequential result: count=8, sum=9, min=-2147483648, max=2147483647, average=1.125
parallel result: count=8, sum=9, min=-2147483648, max=2147483647, average=1.125
collector characteristics: [UNORDERED]
unordered permutation: PASS
law checks: PASS
```

## 11. Reading the test output

### 11.1. Why are there 24 identity checks?

The program tests three input sets:

- Empty list: 1 prefix.
- Single-element list: 2 prefixes.
- Eight-element list: 9 prefixes.

Each prefix checks right identity and left identity. Total checks:

```text
2 × (1 + 2 + 9) = 24
```

Right identity is the law explicitly stated by the `Collector` contract; left identity is added to verify the sample collector's merge has a two-sided identity.

### 11.2. Why are there 49 associativity partitions?

For each list of `n` elements, the program tests every pair of split points `0 <= i <= j <= n`. The number of partition triples is `(n + 1)(n + 2) / 2`:

- Empty list: 1 partition.
- Single-element list: 3 partitions.
- Eight-element list: 45 partitions.

The total is `1 + 3 + 45 = 49`. Each partition is checked under both left-associated and right-associated groupings, then compared against the sequential baseline.

### 11.3. Why use boundary min/max values?

The input includes `Integer.MIN_VALUE` and `Integer.MAX_VALUE`. This tests that the collector does not initialize min/max with assumed sentinel values outside the integer range. The sum is held in a `long`, so the sum of this input set remains exact.

### 11.4. Why do sequential and parallel yield the same result?

`Stats` is an order-independent aggregate, and the combiner obeys identity/associativity on this dataset. The parallel stream can split containers, accumulate separately, and combine without changing the result.

This test is useful evidence, though it does not replace direct law tests and testing across a broader data range.

## 12. Testing empty partitions and boundary inputs

Empty partitions often arise when a branch of the reduction tree has zero elements. Therefore, identity tests should always include:

- Empty input.
- Empty prefix.
- Empty middle partition.
- Empty suffix.
- Single element.
- Multiple elements with duplicate values.
- Data-type boundary values.

Example splits:

```text
[] | [1, 2, 3]
[1] | [] | [2, 3]
[1, 2] | [3] | []
[] | [] | []
```

A combiner may work properly when both sides contain data yet fail when one side is empty. These tests expose such bugs intentionally.

For grouping collectors, test partitions with no keys, keys appearing in only one partition, and keys appearing in both partitions. For counting collectors, test count 0 and large counts. For map-building collectors, test key collisions and merge functions.

## 13. Testing ordered collectors

If a collector must preserve encounter order, test partitions in order:

```java
List<String> first = Arrays.asList("A", "B");
List<String> second = Arrays.asList("C", "D");

List<String> combined = new ArrayList<>(first);
combined.addAll(second);
```

The result `A, B, C, D` is valid when `first` is the input segment preceding `second`. Reversing the merge order changes the result.

Do not swap the two operands and require identical results for an ordered collector. Associativity does not allow swapping operand order.

If a collector is marked `UNORDERED`, test input permutations and verify equivalent results. If it is not marked `UNORDERED`, do not ignore order when comparing.

## 14. Testing floating-point and non-exact operations

`double` addition in Java is not bit-exact associative due to floating-point rounding:

```java
double a = 1.0e16;
double b = -1.0e16;
double c = 1.0;

double left = (a + b) + c;
double right = a + (b + c);

System.out.println(left);
System.out.println(right);
```

Two parenthesizations can produce different results. Therefore, a `double`-summing collector can yield a parallel result differing from sequential in the last bits, even though each addition obeys IEEE 754.

When testing floating-point collectors:

- Choose equivalence within a business-acceptable tolerance.
- Define handling for `NaN`, infinity, and signed zero.
- If exact deterministic results are required, consider decimal types or compensated summation algorithms.
- Do not use exact equality as a universal check if the contract permits error bounds.
- Do not mark `UNORDERED` if reordering shifts results beyond tolerance.

For currency, never use `double` to test exact monetary addition laws. Choose `BigDecimal` with explicit scale and rounding rules.

## 15. Testing CONCURRENT collectors

A collector with `CONCURRENT` permits the accumulator to be called concurrently on the same container. This is a stronger contract than an ordinary mutable collector.

Before declaring it:

- Ensure the accumulator is thread-safe using an appropriate mechanism.
- Check all mutable fields, nested collections, and counters.
- Decide whether `UNORDERED` is also needed.
- Verify how the stream runtime can use concurrent reduction.
- Test multiple threads accumulating into a shared container simultaneously.
- Check memory visibility and atomicity of update operations.

You cannot conclude concurrent safety merely because calling `parallelStream()` throws no exception. The runtime may create separate containers and use the combiner instead of sharing one container across threads.

If a collector uses `LongAdder` or a concurrent map, check results after all workers finish and verify no updates are lost. Do not declare `CONCURRENT` for an ordinary mutable `ArrayList` or `HashMap` just for speed.

## 16. Testing IDENTITY_FINISH

When `IDENTITY_FINISH` is declared, the finisher is treated as identity. Example collector returning the accumulator itself:

```java
Collector<String, List<String>, List<String>> collector =
    Collector.of(
        ArrayList::new,
        List::add,
        (left, right) -> {
            left.addAll(right);
            return left;
        },
        Collector.Characteristics.IDENTITY_FINISH);
```

With this collector, `A` and `R` are both `List<String>`. There is no conversion step to a different result type.

If you want to return an immutable copy:

```java
list -> Collections.unmodifiableList(new ArrayList<>(list))
```

then the finisher is no longer identity; `IDENTITY_FINISH` must not be declared. Test that the result is genuinely immutable if promised by the API, and test that the internal accumulator is not unintentionally exposed.

## 17. Property-based testing for custom Collectors

Testing every split of a few fixtures is a good start. For complex collectors, generate many inputs to uncover combinations missed by hand-written tests.

A property test can generate:

- Lists of random lengths, including empty.
- Negative/positive values, duplicates, and boundaries.
- Random split points, or all split points for short lists.
- Random combine trees over accumulators.
- Permutations if the collector declares unordered.

Pseudocode:

```java
for (List<T> input : generatedInputs) {
    R sequential = input.stream().collect(collector);

    for (Partition<T> partition : partitions(input)) {
        A left = accumulate(partition.left());
        A right = accumulate(partition.right());

        R combined = finish(collector.combiner().apply(left, right));
        assertEquivalent(sequential, combined);
    }
}
```

This is pseudocode; `Partition`, `accumulate`, `finish`, and `assertEquivalent` must be defined for the specific collector. You can integrate with whichever current property-testing framework the project already uses; do not pull test dependencies into production code just to run law tests.

Use a fixed seed when reproducing failures in CI. When an input violates a law, preserve that input as an explicit regression test.

## 18. Integrating tests with JUnit

Law checks can be split into separate test methods:

```java
@Test
public void supplierCreatesIndependentContainers() {
    Stats first = collector.supplier().get();
    Stats second = collector.supplier().get();

    assertNotSame(first, second);
}

@Test
public void combinerHasRightIdentity() {
    Stats state = accumulate(Arrays.asList(1, 2, 3));
    StatsResult expected = finish(state);

    Stats combined = collector.combiner().apply(
        state, collector.supplier().get());

    assertEquals(expected, finish(combined));
}

@Test
public void sequentialAndParallelResultsAreEquivalent() {
    StatsResult sequential = values.stream().collect(collector);
    StatsResult parallel = values.parallelStream().collect(collector);

    assertEquals(sequential, parallel);
}
```

This is a JUnit snippet; import the assertion/test APIs and declare the corresponding fixtures/helpers. Have dedicated tests for associativity across multiple partitions, not just a single parallel test.

Organizing tests by contract ensures that when a law fails, the failure message clearly identifies supplier, identity, associativity, ordering, finisher, or concurrency as the culprit.

## 19. Common mistakes when writing combiners

1. **Combiner fails on empty accumulators.** Identity tests catch this when one side has no data.
2. **Supplier returns the same mutable instance.** Partitions overwrite each other's state.
3. **Combiner only works when always left-associated.** Test parenthesizations and operand ordering per contract.
4. **Confusing associative with commutative.** Ordered collectors can be associative without being commutative.
5. **Marking UNORDERED too eagerly.** Results may change under input permutations.
6. **Marking CONCURRENT for non-thread-safe containers.** Can lose updates or race.
7. **Marking IDENTITY_FINISH when the finisher transforms types.** The runtime may skip the conversion step.
8. **Comparing accumulators after the combiner mutates them.** Capture expected results before combining.
9. **Reusing a consumed accumulator across multiple test branches.** Create fresh state per parenthesization.
10. **Testing only a single non-empty input.** Misses empty/singleton/empty-partition cases.
11. **Running parallelStream only once.** Does not cover all partitionings.
12. **Using an equals method unsuitable for the domain.** Choose an equivalence relation matching the result.
13. **Using exact equality for floating-point.** Choose tolerance or an appropriate arithmetic strategy.
14. **Ignoring overflow.** Check numeric limits and overflow policy.
15. **Finisher with side effects.** Results can depend on call count or timing.
16. **Accumulator holding uncontrolled external references.** Another partition or caller could mutate state mid-collection.
17. **Combiner mutating both inputs while the caller reuses them.** Define ownership and do not reuse combined accumulators.
18. **Assuming parallel streams always use concurrent reduction.** The runtime also depends on characteristics and ordered/unordered streams.
19. **Not testing permutations for unordered collectors.** The characteristic may have been misdeclared.
20. **Testing only small datasets without duplicates or extreme values.** Add boundary and property-generated inputs.

## 20. Checklist for reviewing a custom Collector

1. Understand the domain meaning of the final result `R`.
2. Define accumulator `A` and the invariants of an empty state.
3. Verify `supplier` always creates a fresh, independent container.
4. Verify `accumulator` adds an element without breaking invariants.
5. Verify `combiner` handles empty-left and empty-right.
6. Verify identity and associativity through the finisher/equivalence.
7. Verify encounter order or unordered semantics.
8. Declare characteristics only when backed by evidence.
9. Check the finisher and potential exposure of mutable state.
10. Run sequential, parallel, empty, singleton, partitioned, and permutation tests.
11. Test concurrency separately if `CONCURRENT` is present.
12. Check overflow, floating-point, null policy, and domain edge cases.
13. Keep regression tests for every law violation ever discovered.

## 21. Review questions and answers

**1. What components does a Collector have?**  
Supplier, accumulator, combiner, finisher, and characteristics.

**2. What does the identity law require?**  
`combiner.apply(a, supplier.get())` must be equivalent to the original accumulator `a`.

**3. Why call supplier to create a fresh empty state?**  
To avoid sharing mutable accumulators across test checks or partitions.

**4. What does the associativity law require?**  
Different parenthesizations when combining accumulated parts must yield equivalent results.

**5. Does associativity imply commutativity?**  
No. String concatenation is associative but not commutative.

**6. Why compare through the finisher?**  
Because internal accumulators may differ in object identity/state while still representing the same business result.

**7. Is CONCURRENT required for parallel streams to work?**  
No. Ordinary collectors can run in parallel using separate containers and the combiner.

**8. When should UNORDERED be marked?**  
When the result does not promise encounter order and genuinely does not depend on input order.

**9. When should IDENTITY_FINISH be marked?**  
When the finisher is identity and the accumulator type can serve directly as the result type.

**10. Why is a single parallel test insufficient?**  
The runtime may pick only one partitioning; multiple splits and parenthesizations must be checked.

**11. Can the combiner mutate the left accumulator?**  
Yes, that is a common pattern; tests must capture expected values before mutation and avoid reusing consumed state.

**12. Is it necessary to test empty partitions?**  
Yes. The identity law is especially critical when a partition has zero elements.

**13. For an ordered collector, can two operands be swapped?**  
Not by default. Associativity does not permit swapping operand order.

**14. Why can a double sum differ when run in parallel?**  
Floating-point addition is not strictly associative due to rounding.

**15. Should Double.equals be used to compare all double additions?**  
No. Choose a tolerance or arithmetic approach matching precision requirements.

**16. How do you verify an independent supplier?**  
Call `supplier` twice and confirm the two mutable containers are not the same object.

**17. Should a combiner be tested with empty, singleton, and multi-element inputs?**  
Yes. These cases expose identity and partition-boundary bugs.

**18. Does UNORDERED mean the combiner must be commutative?**  
The collector must not depend on encounter order; the merge design must fit those semantics. Do not infer characteristics from the name alone.

**19. Do law tests replace parallel integration tests?**  
No. Keep both direct law tests and sequential/parallel stream checks.

**20. What is the easiest-to-diagnose way to organize law tests?**  
Separate tests for supplier, identity, associativity, finisher, characteristics, ordering, and concurrency into distinct groups.

## 22. Official API documentation

- [Collector — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Collector.html): contract, identity constraint, associativity constraint, characteristics, and `Collector.of`.
- [Collector — Java 8](https://docs.oracle.com/javase/8/docs/api/java.base/java/util/stream/Collector.html): API and collector contract available since Java 8.
- [Stream.collect — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html#collect(java.util.stream.Collector)): how streams perform mutable reduction.
- [Collectors — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Collectors.html): standard collectors and reduction examples.
- [Java Language Specification — Evaluation Order](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html): expression evaluation and method invocation order.
- [Java Tutorials — Reduction](https://docs.oracle.com/javase/tutorial/collections/streams/reduction.html): reduction concepts and how to use `collect`.

The APIs used in the sample program are from Java 8. No deprecated APIs or internal JDK collector implementations are needed to write and test custom collectors.

**Final principle:** test collectors with identity and associativity laws directly over independent partitions, compare post-finisher results by domain equivalence, and then cross-check sequential against parallel streams. Only declare `CONCURRENT`, `UNORDERED`, and `IDENTITY_FINISH` when the implementation genuinely fulfills each contract.
