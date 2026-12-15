# Testing Sequential, Parallel, and Empty-Source Reductions in Java Stream

## 1. Objectives and Scope

**Reduction** combines the elements of a `Stream` into a single result value, such as a sum, maximum value, or summary. This lesson focuses on **testing correctness** of `reduce` in three situations: a non-empty source running sequentially; the same source running in parallel; and an empty source. This knowledge comes from the Java 8 Stream API and remains in use in modern Java versions.

After this lesson, you should be able to:

1. Distinguish the results of the three `reduce` overloads for non-empty and empty sources.
2. Write tests with an **independent expected result** instead of merely comparing two computations that could both be wrong.
3. Verify the `identity`, `associativity`, and `accumulator–combiner compatibility` laws before expecting a parallel reduction to produce the right result.
4. Understand why unit tests should not assert thread count, accumulator invocation order, execution speed, or a specific execution schedule.
5. Recognize unsafe reductions such as repeated subtraction or shared mutable accumulation objects.

Complete examples use **Java 17+** for easy compilation and testing. The `Stream.reduce` overloads have existed since Java 8; `List.of`, `Stream.toList`, and `Optional.isEmpty` were added in later Java versions, yet remain current APIs.

## 2. Three `reduce` Overloads and Results to Test

For `Stream<T>`:

| Overload | Meaning | Empty source | Example |
| --- | --- | --- | --- |
| `T reduce(T identity, BinaryOperator<T> accumulator)` | Combines elements starting from the identity element | Returns `identity` directly | `numbers.stream().reduce(0, Integer::sum)` |
| `Optional<T> reduce(BinaryOperator<T> accumulator)` | Combines without providing an identity element | Returns `Optional.empty()` | `numbers.stream().reduce(Integer::max)` |
| `<U> U reduce(U identity, BiFunction<U, ? super T, U> accumulator, BinaryOperator<U> combiner)` | Allows element type `T` to differ from result type `U` and merges intermediate results | Returns `identity` directly | `words.stream().reduce(0, (n,s) -> n+s.length(), Integer::sum)` |

`identity` must be an appropriate **identity element**, not merely an arbitrary "default value." For addition, `0` is the identity: `0 + x = x`. For multiplication, `1` is the identity: `1 * x = x`. For string concatenation, `""` is the identity: `"" + s = s`.

For **primitive streams**, `IntStream.reduce(int, IntBinaryOperator)` returns `int` and `IntStream.reduce(IntBinaryOperator)` returns `OptionalInt`; likewise for `LongStream`/`DoubleStream`. Therefore, tests should compare against the matching type rather than forcing every overload into `Optional<T>`.

Minimal test table for **integer addition**:

| Data | `reduce(0, Integer::sum)` | `reduce(Integer::sum)` | Expectation |
| --- | --- | --- | --- |
| `[]` | `0` | `Optional.empty()` | No elements, no optional sum |
| `[42]` | `42` | `Optional[42]` | Single element |
| `[2, 3, 5]` | `10` | `Optional[10]` | Multiple elements |
| `[1, …, 10_000]` | `50_005_000` | `Optional[50_005_000]` | Large source, likely partitioned into chunks |

For an ordered source and a valid operation, the resulting sum value must be identical when using `stream()` and `parallelStream()`. That does not mean the two execution modes use the same number of accumulator/combiner calls or achieve the same speed.

## 3. Why Is a Reduction Correct When Run in Parallel?

Sequentially, summing `[2, 3, 5]` can be pictured as `((0 + 2) + 3) + 5 = 10`. In parallel, a Stream may partition the source, reduce within each partition, and combine results, such as `(2 + 3) + 5 = 10`. Only certain combining operations preserve the result when grouping changes.

**Laws to check:**

1. **Identity:** `combine(identity, u) == u` (and for addition-like operations usually also `combine(u, identity) == u`). The two-argument overload requires `identity` to be an identity element of `accumulator`.
2. **Associativity:** `combine(combine(a, b), c) == combine(a, combine(b, c))`. This is the ability to change grouping without changing the result, **not** commutativity (reordering elements).
3. **Compatibility of the three-argument overload:** `combine(u, accumulate(identity, t)) == accumulate(u, t)` for every valid accumulated value `u` and element `t`.
4. **Stateless, non-interfering:** accumulator and combiner must not depend on mutable state that other tasks may modify; must not modify the source collection while the pipeline runs. Combining should return a new value or immutable result rather than mutating a shared container.

With total string length:

```java
java.util.function.BiFunction<Integer, String, Integer> accumulate =
        (total, word) -> total + word.length();
java.util.function.BinaryOperator<Integer> combine = Integer::sum;
int identity = 0;
```

This is an **illustrative snippet** in a context with those variables, not a standalone program. With `u = 7` and `t = "Java"`, both sides of compatibility equal `11`: `7 + (0 + 4) == 7 + 4`.

Do not use subtraction to write a general reduction that can run in parallel:

```text
(10 - 3) - 2 = 5
10 - (3 - 2) = 9
```

Subtraction is **not associative**. In particular, `Stream.of(10, 3, 2).reduce((a, b) -> a - b)` can yield different results depending on grouping, so sequential and parallel results must not be expected to match. If you write `reduce(0, (a, b) -> a - b)`, `0` also violates the identity role because `0 - b != b`. Do not rely on an incidental wrong value observed from `parallelStream()` as a fixed test expectation.

## 4. Complete Self-Testing Program (Java 17+)

Create **`ReductionChecks.java`** with the code below. The program uses `checkEquals`/`checkTrue` helper methods to fail immediately with `AssertionError` if a result is wrong, **independent of the `-ea` flag** (unlike Java's `assert` keyword).

```java
import java.util.*;
import java.util.function.*;
import java.util.stream.*;

public class ReductionChecks {
    private static void checkEquals(Object expected, Object actual, String name) {
        if (!Objects.equals(expected, actual)) {
            throw new AssertionError(name + ": expected " + expected
                    + ", got " + actual);
        }
    }

    private static void checkTrue(boolean condition, String name) {
        if (!condition) {
            throw new AssertionError(name);
        }
    }

    public static void main(String[] args) {
        // Check both sequential and parallel results against an independent expected value.
        List<Integer> numbers = IntStream.rangeClosed(1, 10_000).boxed().toList();
        long expected = 50_005_000L;

        checkEquals(expected,
                numbers.stream().mapToLong(Integer::longValue).reduce(0L, Long::sum),
                "sequential sum");
        for (int round = 0; round < 10; round++) {
            checkEquals(expected,
                    numbers.parallelStream()
                            .mapToLong(Integer::longValue).reduce(0L, Long::sum),
                    "parallel sum at round " + round);
        }
        System.out.println("PASS sequential and parallel sums");

        // Empty source: identity overload differs from Optional-returning overload.
        List<Integer> empty = List.of();
        checkEquals(0, empty.stream().reduce(0, Integer::sum),
                "empty two-arg sequential");
        checkEquals(0, empty.parallelStream().reduce(0, Integer::sum),
                "empty two-arg parallel");
        checkTrue(empty.stream().reduce(Integer::sum).isEmpty(),
                "empty one-arg sequential");
        checkTrue(empty.parallelStream().reduce(Integer::sum).isEmpty(),
                "empty one-arg parallel");

        // Single element: Optional result must be present.
        checkEquals(Optional.of(42), List.of(42).stream().reduce(Integer::sum),
                "single-element sequential");
        checkEquals(Optional.of(42), List.of(42).parallelStream().reduce(Integer::sum),
                "single-element parallel");
        System.out.println("PASS empty and single-element sources");

        // Three-argument reduce: elements are String, result is Integer.
        List<String> words = List.of("Java", "Stream", "API");
        BiFunction<Integer, String, Integer> accumulator =
                (total, word) -> total + word.length();
        BinaryOperator<Integer> combiner = Integer::sum;

        checkEquals(13, words.stream().reduce(0, accumulator, combiner),
                "three-arg sequential");
        checkEquals(13, words.parallelStream().reduce(0, accumulator, combiner),
                "three-arg parallel");
        checkEquals(0, List.<String>of().stream().reduce(0, accumulator, combiner),
                "three-arg empty sequential");
        checkEquals(0, List.<String>of().parallelStream().reduce(0, accumulator, combiner),
                "three-arg empty parallel");
        System.out.println("PASS three-argument reduce");

        // Sample checks for the three algebraic laws.
        checkEquals(7, combiner.apply(0, 7), "left identity");
        checkEquals(7, combiner.apply(7, 0), "right identity");
        checkEquals(combiner.apply(combiner.apply(1, 2), 3),
                combiner.apply(1, combiner.apply(2, 3)), "associativity");
        checkEquals(accumulator.apply(7, "Java"),
                combiner.apply(7, accumulator.apply(0, "Java")),
                "accumulator/combiner compatibility");
        System.out.println("PASS identity, associativity, compatibility");

        // When joining strings via a mutable container, collect is the right choice.
        checkEquals("Java,Stream,API",
                words.stream().collect(Collectors.joining(",")),
                "sequential joining");
        checkEquals("Java,Stream,API",
                words.parallelStream().collect(Collectors.joining(",")),
                "parallel joining");
        System.out.println("PASS ordered joining with collect");

        System.out.println("ALL REDUCTION CHECKS PASSED");
    }
}
```

Compile and run in the directory containing the file:

```bash
javac ReductionChecks.java
java ReductionChecks
```

Expected output when all tests pass:

```text
PASS sequential and parallel sums
PASS empty and single-element sources
PASS three-argument reduce
PASS identity, associativity, compatibility
PASS ordered joining with collect
ALL REDUCTION CHECKS PASSED
```

**Reading test results properly:**

- `expected = 50_005_000L` is the mathematical sum of integers from `1` to `10_000`. The test compares both implementations against this expected value, catching bugs even if sequential and parallel both return the same wrong number. `long` is used to avoid confusion from `int` limits if the data range grows later.
- Running 10 parallel rounds is a useful repeated check for catching some intermittent bugs. It **does not prove** the code is definitely free of race conditions or that the environment definitely used multiple threads.
- Each statement creates a **new** Stream from `numbers`, `empty`, or `words`. A Stream that has gone through a terminal operation such as `reduce` cannot be reused.
- Both direct-value overloads must check `0` for an empty source; the no-identity overload must check `Optional.empty()`. Do not call `get()` on an empty Optional.
- The three-law check uses only a few sample values as an illustration; for custom functions, expand test data to increase confidence.
- `Collectors.joining(",")` is chosen to join strings while preserving encounter order of the `List` source; do not use a mutable `StringBuilder` as the identity in `reduce`.

## 5. Writing Unit Tests with JUnit Jupiter

If the project already configures **JUnit Jupiter** (JUnit 6 is the current generation on Java 17+), replace `main`-based checks with `@Test` methods. The following example is a **test file for a project with JUnit dependencies**, and cannot be compiled with just `javac` on a plain JDK classpath.

File **`ReductionJUnitTest.java`** in the project's test sources:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;
import java.util.stream.IntStream;
import org.junit.jupiter.api.Test;

class ReductionJUnitTest {
    @Test
    void sequentialAndParallelHaveTheSameKnownSum() {
        List<Integer> numbers = IntStream.rangeClosed(1, 1_000).boxed().toList();

        long sequential = numbers.stream()
                .mapToLong(Integer::longValue).reduce(0L, Long::sum);
        long parallel = numbers.parallelStream()
                .mapToLong(Integer::longValue).reduce(0L, Long::sum);

        assertEquals(500_500L, sequential);
        assertEquals(500_500L, parallel);
    }

    @Test
    void emptySourcesFollowTheOverloadContract() {
        List<Integer> empty = List.of();

        assertEquals(0, empty.stream().reduce(0, Integer::sum));
        assertEquals(0, empty.parallelStream().reduce(0, Integer::sum));
        assertTrue(empty.stream().reduce(Integer::sum).isEmpty());
        assertTrue(empty.parallelStream().reduce(Integer::sum).isEmpty());

        assertEquals(0, List.<String>of().stream()
                .reduce(0, (sum, s) -> sum + s.length(), Integer::sum));
        assertEquals(0, List.<String>of().parallelStream()
                .reduce(0, (sum, s) -> sum + s.length(), Integer::sum));
    }

    @Test
    void oneElementReturnsPresentOptional() {
        assertEquals(42, List.of(42).stream()
                .reduce(Integer::sum).orElseThrow());
        assertEquals(42, List.of(42).parallelStream()
                .reduce(Integer::sum).orElseThrow());
    }
}
```

Run using the project's test task, such as `mvn test` or `gradle test` when JUnit/JUnit Platform is configured. Do not force tests to run on a specific thread count. `assertEquals` verifies **values**, while `assertTrue` verifies the empty `Optional` contract.

## 6. Designing a Valuable Test Suite

Do not test only a single multi-element source. The matrix below covers critical boundaries:

| Case | What to confirm | Bugs it helps catch |
| --- | --- | --- |
| Empty source `[]` | Identity is returned intact; no-identity returns empty Optional | Confusing `0` with `Optional.empty()` or calling `get()` |
| Single element `[42]` | Result is correct and Optional is present | Wrong seed or termination logic |
| Small multi-element `[2,3,5]` | Result equals `10` in both modes | Broken accumulator/combiner |
| Large source `1..10_000` | Both equal `50_005_000` | Partitioning or combining bugs |
| Input type differs from output type | `reduce(identity, accumulator, combiner)` correct in both modes | Combiner incompatible with accumulator |
| Negatives, zero, or empty strings (if valid) | Behavior matches business rules | Wrong identity, missed edge cases |
| Ordered source and string concatenation | Concatenated result is ordered when API guarantees it | Confusing concurrent execution with encounter order |

**Independent oracle:** For addition, a `for` loop or an independent sum formula serves as a good reference. If you only write `assertEquals(sequentialResult, parallelResult)`, both results could be wrong in the same way. For monetary sums, choose data types and rounding rules suited to the business domain; do not assume `double` addition can always be compared bit-for-bit across two groupings.

**Algebraic laws across diverse inputs:** Try different triples `a,b,c` for associativity, test `identity` on both sides of the combiner, and test pairs `u,t` for compatibility. Property-based testing can generate many input tuples to increase the chance of finding counterexamples, though it does not replace designing the laws properly.

**Controlled repetition:** Test with multi-element sources, run parallel execution multiple times, and compare against an oracle. Each run must build a fresh pipeline. Avoid tests depending on logs, execution order, combiner invocation count, thread names, or completion time; these can vary across JDKs and environments.

## 7. Common Mistakes When Testing Reductions

### 7.1. Non-Associative Operations

`reduce` cannot fix an operation that violates associativity. When `(a - b) - c != a - (b - c)`, changing grouping can change the result. A test that only runs sequentially and passes is insufficient to prove subtraction can be reduced safely in parallel. Choose a combining operation satisfying the required laws, or move the problem to an explicit sequential algorithm if ordered evaluation is mandatory.

### 7.2. Non-Neutral Identity

```java
int wrong = java.util.stream.Stream.of(2, 3, 5)
        .reduce(10, Integer::sum); // 20, because 10 is not the identity for addition
```

This is an **illustrative snippet**. If the requirement is summing elements, the expected result is `10` and the right identity must be `0`. In parallel reduction, `identity` can be used for multiple intermediate results, making a wrong seed even more dangerous.

### 7.3. Wrong or Incompatible Combiner

```java
List<String> words = List.of("Java", "API");
int wrongDesign = words.parallelStream().reduce(
        0,
        (total, s) -> total + s.length(),
        (left, right) -> left - right
);
```

`Integer::sum` is the right combiner for an accumulator summing lengths; a subtracting combiner breaks associativity and compatibility. Do not hardcode an "expected wrong value" in a test: depending on how the source is split, the expression can produce different results. The snippet above illustrates an anti-pattern, not production code.

### 7.4. Using a Mutable Identity in `reduce`

Do not write `reduce(new StringBuilder(), (builder, s) -> builder.append(s), (a, b) -> a.append(b))` for parallel reduction. The `append` calls mutate the input objects; tasks can share the same mutable identity and violate reduction assumptions, leading to wrong or duplicated data. Use `collect(Collectors.joining(","))` for string concatenation or a contract-compliant Collector when building mutable containers.

### 7.5. Floating-Point Addition Is Not Strictly Associative

With `double`, summation order can affect IEEE 754 rounding error. For example, in floating-point arithmetic, `(1e16 + -1e16) + 1` can give `1`, while `1e16 + (-1e16 + 1)` can give `0`. Therefore, do not design tests asserting bitwise equality between parallel and sequential sums for arbitrary `double` sequences. Depending on the application, use an appropriate error tolerance, a higher-accuracy summation algorithm, or `BigDecimal` with clearly defined rounding rules.

### 7.6. Integer Overflow

Adding `int`/`long` has representation limits. If the expected mathematical sum exceeds the type's domain, tests should specify the policy clearly: use a wider type, `BigInteger`, or detect overflow with `Math.addExact` when appropriate. Never treat an overflowed result as the exact mathematical sum.

### 7.7. Unreliable Tests Due to Side Effects or Schedule Dependence

Counting accumulator calls with a shared `int` variable, mutating an `ArrayList` inside a lambda, or logging and asserting invocation order are all fragile test patterns, especially in parallel. Use return values and algebraic invariants as primary criteria. Repeated tests can uncover some races but do not prove thread safety; eliminate shared state by design.

### 7.8. Reusing a Stream

```java
java.util.stream.Stream<Integer> s = java.util.stream.Stream.of(1, 2, 3);
int total = s.reduce(0, Integer::sum);
// s.reduce(0, Integer::sum); // Invalid: the Stream has already terminated.
```

A Stream object can generally be consumed only once. Create a fresh `list.stream()`/`list.parallelStream()` for each assertion, or use a `Supplier<Stream<T>>` returning a new Stream.

## 8. Workflow for Applying to a Project

1. **Define the exact result:** choose an independent oracle, data type, and appropriate rounding/overflow rules.
2. **Choose the `reduce` overload:** if using identity, test identity on an empty source; if no identity, test empty Optional; if input/output types differ, test both accumulator and combiner.
3. **Verify laws before parallelizing:** identity, associativity, compatibility, statelessness, and non-interference.
4. **Run the same dataset in both modes:** create fresh Streams, compare both against expected and against each other when the laws hold.
5. **Test boundaries:** `[]`, single element, multiple elements, zero/negatives/empty strings depending on the data domain.
6. **Handle failures purposefully:** use `collect` for mutable reductions; keep side effects out of `reduce`; do not assert thread counts or speed as functional contracts.
7. **Interpret CI results:** a failing case should report a clear test name and expected/actual values, enough to fix the combining rule or boundary condition.

## Current References

- [Oracle Java SE 25 — Stream.reduce and identity/accumulator/combiner contracts](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html)
- [Oracle Java SE 25 — Stream API: Reduction, Parallelism, Associativity, Non-interference](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/package-summary.html)
- [Oracle Java SE 25 — IntStream and reduce for primitive types](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/IntStream.html)
- [JUnit — official documentation and current JUnit Jupiter](https://junit.org/)