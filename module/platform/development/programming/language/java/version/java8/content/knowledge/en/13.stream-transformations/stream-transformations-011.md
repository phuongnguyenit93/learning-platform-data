# Testing Laziness and Actual Elements Traversed in Java Streams

> **Scope:** The Stream API was introduced in Java 8 and remains in use in modern Java. Examples use only common, current Stream APIs; code runs on JDK 17+ (verified on OpenJDK 24). The focus is **how to verify when processing occurs and how many times each transformation is actually called**, rather than inferring it from the number of output elements.

## 1. Distinguishing Four Easily Confused Quantities

A pipeline has the form `source → intermediate operations → terminal operation`, for example:

```java
int first = IntStream.rangeClosed(1, 10)
        .filter(n -> n % 3 == 0)
        .map(n -> n * 10)
        .findFirst()
        .orElse(-1); // 30
```

The following counts **are not synonymous**:

1. **Number of source elements examined:** how many input values must be pulled to determine the result.
2. **Number of `filter` predicate invocations:** how many times each value reaching `filter` is tested.
3. **Number of `map` mapper invocations:** only values passing `filter` reach `map`; intermediate operations may also be optimized away if they do not affect the result.
4. **Number of output elements:** at most one for `findFirst`, even though many input elements may have to be checked.

In the example above with an **ordered sequential stream**, values 1 and 2 fail `filter`, value 3 passes, is transformed to 30, and then `findFirst` stops. Therefore there are **3 `filter` checks, 1 `map` call, and 1 result**. You cannot treat the result count as the number of traversed elements.

## 2. How Does Lazy Evaluation Work?

- `filter`, `map`, `flatMap`, `distinct`, `sorted`, and `limit` create *intermediate* steps. Declaring them **does not** cause the pipeline to read data or invoke lambdas to process elements yet.
- `findFirst`, `anyMatch`, `collect`, `toArray`, `forEach`, and `count` are *terminal* operations; when they are called, the pipeline can begin processing to produce a result.
- With stateless steps like `filter` and `map`, a sequential stream typically processes **element-by-element across steps**: pull one element, filter, transform, pass to the terminal; it does not have to filter the entire source first before mapping everything.
- **Short-circuiting** is the ability to stop once enough information is available. `findFirst`, `findAny`, `anyMatch`, `allMatch`, and `noneMatch` are terminals that can stop early; `limit(n)` is an intermediate step that can cap the stream.
- After consumption by a terminal operation, **do not reuse the same Stream object**. If you want to run a new test, create a fresh stream from the source.

Note: "lazy" **does not mean** every pipeline always traverses fewer elements. If there is no opportunity to stop early, if results from every element are required, or if a stateful step needs a lot of data, the number of processed elements can still equal the entire source.

## 3. Java Lab: Measuring Right Before and After the Terminal

Save the following complete block into **`StreamLazinessLab.java`**:

```java
import java.util.Arrays;
import java.util.OptionalInt;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.IntStream;

public class StreamLazinessLab {
    public static void main(String[] args) {
        AtomicInteger inspected = new AtomicInteger();
        AtomicInteger mapped = new AtomicInteger();

        // Declare pipeline: lambdas are not called yet.
        IntStream pipeline = IntStream.rangeClosed(1, 10)
                .filter(n -> {
                    inspected.incrementAndGet();
                    return n % 3 == 0;
                })
                .map(n -> {
                    mapped.incrementAndGet();
                    return n * 10;
                });

        System.out.println("Before: inspected=" + inspected.get()
                + ", mapped=" + mapped.get());

        // Terminal: stops at the first number divisible by 3.
        OptionalInt first = pipeline.findFirst();
        System.out.println("First=" + first.orElse(-1)
                + ", inspected=" + inspected.get()
                + ", mapped=" + mapped.get());

        // filter then limit: needs to find TWO numbers divisible by 3.
        AtomicInteger afterFilter = new AtomicInteger();
        int[] firstTwo = IntStream.rangeClosed(1, 10)
                .filter(n -> {
                    afterFilter.incrementAndGet();
                    return n % 3 == 0;
                })
                .limit(2)
                .toArray();
        System.out.println("Filter then limit=" + Arrays.toString(firstTwo)
                + ", tested=" + afterFilter.get());

        // limit then filter: only examines the first TWO source elements.
        AtomicInteger afterLimit = new AtomicInteger();
        int[] none = IntStream.rangeClosed(1, 10)
                .limit(2)
                .filter(n -> {
                    afterLimit.incrementAndGet();
                    return n % 3 == 0;
                })
                .toArray();
        System.out.println("Limit then filter=" + Arrays.toString(none)
                + ", tested=" + afterLimit.get());

        // sorted must receive the entire finite source before knowing
        // the smallest element; map after sorted only receives needed elements.
        AtomicInteger beforeSort = new AtomicInteger();
        AtomicInteger afterSort = new AtomicInteger();
        int smallest = IntStream.of(5, 1, 4, 2, 3)
                .map(n -> {
                    beforeSort.incrementAndGet();
                    return n;
                })
                .sorted()
                .map(n -> {
                    afterSort.incrementAndGet();
                    return n;
                })
                .findFirst()
                .orElse(-1);
        System.out.println("Sorted first=" + smallest
                + ", upstream=" + beforeSort.get()
                + ", downstream=" + afterSort.get());

        // count can deduce size without calling peek.
        AtomicInteger peekCalls = new AtomicInteger();
        long count = Arrays.asList("a", "b", "c").stream()
                .peek(s -> peekCalls.incrementAndGet())
                .count();
        System.out.println("Count=" + count + ", peek=" + peekCalls.get());

        // Deterministic checks for the sequential pipelines above.
        if (first.orElse(-1) != 30
                || inspected.get() != 3 || mapped.get() != 1
                || !Arrays.equals(firstTwo, new int[] {3, 6})
                || afterFilter.get() != 6
                || none.length != 0 || afterLimit.get() != 2
                || smallest != 1
                || beforeSort.get() != 5 || afterSort.get() != 1
                || count != 3) {
            throw new AssertionError("Unexpected pipeline behavior");
        }
        System.out.println("Checks passed.");
    }
}
```

Compile and run on JDK 17+:

```bash
javac StreamLazinessLab.java
java StreamLazinessLab
```

**Actual stdout on OpenJDK 24:**

```text
Before: inspected=0, mapped=0
First=30, inspected=3, mapped=1
Filter then limit=[3, 6], tested=6
Limit then filter=[], tested=2
Sorted first=1, upstream=5, downstream=1
Count=3, peek=0
Checks passed.
```

The line `peek=0` is an example of a **valid optimization**, not a guarantee across all JDK releases; never write a unit test requiring `peek` to run exactly 0 or 3 times in this `count()` pipeline. The remaining checks are tied to the deterministic results and sequential processing order defined in the example.

## 4. Reading the Trace: Which Elements Exactly Pass Through the Pipeline?

For `rangeClosed(1, 10).filter(n -> n % 3 == 0).map(n -> n * 10).findFirst()`:

| Source element | `filter` called? | Passes condition? | `map` called? | What happens |
| --- | --- | --- | --- | --- |
| 1 | Yes | No | No | Continue |
| 2 | Yes | No | No | Continue |
| 3 | Yes | Yes | Yes, becomes 30 | `findFirst` receives 30, stops |
| 4…10 | No | — | No | Not needed yet |

Lesson: counters placed at the **start of the pipeline** and **after `filter`** measure two different things. If a counter is placed inside `filter`, the variable `inspected` measures the number of **predicate calls**, not automatically the final element count. In this simple sequential pipeline, three predicate calls correspond to the three source elements examined.

### Position of `limit` Changes Both Results and Processing Volume

| Sequential pipeline on 1…10 | Result | `filter` calls |
| --- | --- | --- |
| `filter(n % 3 == 0).findFirst()` | 3 | 3 |
| `filter(n % 3 == 0).limit(2).toArray()` | [3, 6] | 6 |
| `limit(2).filter(n % 3 == 0).toArray()` | [] | 2 |
| `filter(n > 100).findFirst()` | empty | 10 |

- `filter → limit(2)` must pass through 1, 2, 3, 4, 5, 6 before obtaining two **valid** values, 3 and 6.
- `limit(2) → filter` only lets 1 and 2 through; both are rejected, so the result is empty.
- When **no matching result exists**, `findFirst` must examine the entire finite source in the example to confirm none is found.

Do not swap the order of steps just to save cost if swapping changes the meaning of the data.

## 5. When "Lazy" Still Has to Read Everything: `sorted` and Stateful Operations

`sorted()` is a **stateful** intermediate step. To be certain the smallest value in `[5, 1, 4, 2, 3]` is 1, it must receive all five elements before emitting sorted results. Therefore:

```text
IntStream.of(5,1,4,2,3)
  -> map (count before sorted: 5)
  -> sorted (needs all input data)
  -> map (count after sorted: 1)
  -> findFirst (returns 1)
```

Putting `limit(1)` or `findFirst()` **after `sorted()` does not turn a full sort into searching for a single first element from the source**. On an infinite source, `sorted().findFirst()` may never finish because there is no endpoint to determine global order.

`distinct()` is also stateful, though the amount of processing depends on the data and the terminal operation. For example, sequential `[1, 1, 2, 2, 3] → distinct() → limit(2)` must inspect the first three source values before emitting two unique values `[1, 2]`. When duplicate data exists, the number of input values examined is usually larger than the result count.

## 6. Early-Stopping Terminals: Measure Stop Conditions, Don't Guess From Names

In the following illustrations, use the **ordered sequential** source `IntStream.rangeClosed(1, 10)` with no stateful steps added:

| Terminal | When can it stop? | Example elements examined |
| --- | --- | --- |
| `findFirst()` after `filter(n -> n == 4)` | First matching element is found | 4 |
| `anyMatch(n -> n >= 5)` | First value returning `true` is seen | 5 |
| `allMatch(n -> n < 5)` | First value returning `false` is seen | 5 |
| `noneMatch(n -> n == 4)` | First value returning `true` is seen | 4 |
| `anyMatch(n -> n > 100)` | No true result exists: must examine all | 10 |
| `forEach(...)` | Not a short-circuiting terminal | Typically all 10 |

`anyMatch`, `allMatch`, and `noneMatch` return `false`, `true`, and `true` respectively on an **empty stream** without calling the predicate. Do not assume a "short" terminal always stops early: it only stops once it has enough evidence to determine the answer.

`findAny()` is allowed to pick any element, especially in a parallel stream. Do not use `findAny()` to write tests requiring "must pick the exact first element"; use `findFirst()` and preserve encounter order when that is a requirement.

## 7. Designing Unit Tests to Verify Laziness and Invocation Counts

A good test must clarify *what is being measured*: before the terminal, the predicate is not called; after a specific terminal, how many times the predicate is called. The example below uses **JUnit Jupiter (JUnit 5)**, runnable when the project already has the JUnit Jupiter dependency/test runner:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.IntStream;
import org.junit.jupiter.api.Test;

class StreamLazinessTest {
    @Test
    void intermediateOperationsAreLazy() {
        AtomicInteger predicateCalls = new AtomicInteger();

        IntStream pipeline = IntStream.rangeClosed(1, 10)
                .filter(n -> {
                    predicateCalls.incrementAndGet();
                    return n % 3 == 0;
                });

        assertEquals(0, predicateCalls.get()); // Pipeline only created
        assertEquals(3, pipeline.findFirst().orElse(-1));
        assertEquals(3, predicateCalls.get()); // Examined 1, 2, 3
    }

    @Test
    void limitAfterFilterNeedsTwoMatchingValues() {
        AtomicInteger predicateCalls = new AtomicInteger();

        int[] actual = IntStream.rangeClosed(1, 10)
                .filter(n -> {
                    predicateCalls.incrementAndGet();
                    return n % 3 == 0;
                })
                .limit(2)
                .toArray();

        org.junit.jupiter.api.Assertions.assertArrayEquals(
                new int[] {3, 6}, actual);
        assertEquals(6, predicateCalls.get());
    }
}
```

Here the counter is only a **measurement probe inside the test**, not business data. In real applications, express computations with `filter`/`map`/`collect`/`reduce` rather than relying on mutating variables outside lambdas.

Testing methodology should include:

1. **Use small, finite, deterministically ordered sources** (`IntStream.rangeClosed`, `List.stream()`).
2. **Create a separate counter for each step to observe**; assert `0` right after declaration and before the terminal.
3. **Choose transparent terminals** such as `findFirst`, `anyMatch`, or `toArray`; determine by hand when enough results exist.
4. **Assert both the output and invocation counts at the relevant step**, distinguishing function call count from result size.
5. **Create a new stream for each test**. Never reuse a stream after a terminal.
6. If switching to parallel, **rewrite expectations about traversal**, rather than carrying over sequential invocation counts unchanged.

## 8. Traps That Cause Inaccurate Measurements

### 8.1. `peek` Is Not a Reliable Source-Element Counter

`peek` is useful for **temporary observation** of a pipeline, but there is no contract guaranteeing the callback will run for every element we *think* the pipeline has. Streams are allowed to elide operations not needed to produce the result. For example:

```java
long size = Arrays.asList("a", "b", "c").stream()
        .peek(System.out::println)
        .count(); // size = 3; may print nothing on modern JDKs
```

When the source has a known size and the pipeline does not change element count, `count()` **can compute the size directly** without traversing elements or executing `peek` (behavior permitted by the Javadoc). This is why you must not treat callback counts of `peek`/`map` as universal truth for source elements read, especially in performance measurements.

### 8.2. Side Effects and Parallel Streams Make Call-Count Expectations Unstable

- `parallel()` can process branches concurrently and do **more work than the theoretical minimum** before short-circuiting stops other branches.
- `AtomicInteger` only ensures thread-safe increments across threads; it **does not guarantee** each callback is called the same number of times as in a sequential stream, nor force a callback to execute if an optimization skips it.
- Do not rely on log order from `peek` or `forEach` in parallel; if output must follow encounter order, consider `forEachOrdered` while checking performance requirements separately.
- Side-effecting behavior inside `filter`/`map` can introduce bugs around thread safety, repeatability, and optimizations. Avoid using external counters inside lambdas as part of operational logic.

### 8.3. Do Not Equate "Producing a Result" With "Traversing Enough Data"

`limit(5)` can produce a finite result from `Stream.generate(...)` if no blocking step precedes it. However, a pipeline with `filter` may need to examine more than five source elements to obtain five valid ones; with `sorted` before `limit`, waiting for the entire source can prevent an infinite stream from terminating.

### 8.4. Scope of Claims When Testing

- **What can be claimed:** the given sequential pipeline returns 30; the predicate was invoked when the terminal needed to evaluate the condition; the two counters in the `findFirst` example are 3 and 1 respectively.
- **What should not be claimed generally:** every pipeline executes every lambda; `count()` always calls `peek`; short-circuiting always touches the exact minimum number of elements on a parallel stream.
- **When you must accurately measure elements read at the source layer:** use a source wrapper or an instrumented `Spliterator` that tracks both `tryAdvance` and `forEachRemaining` (and splitting if running in parallel), then verify on the actual JDK/source configuration. A counter inside `filter` only measures the predicate, not a replacement for source-level instrumentation in every pipeline.

## 9. Self-Check Questions

1. Why do both counters remain 0 if you create `stream.filter(...).map(...)` without calling a terminal?
2. For 1…10, why must `filter(n % 3 == 0).limit(2)` check six values yet return only two?
3. Why might `sorted().findFirst()` still read the entire source even though only one result is needed?
4. If `list.stream().peek(...).count()` prints nothing, is this definitely a Java bug?
5. Why can't you use `filter` call counts in a parallel stream as a strict assertion like in the sequential example?

**Summary answers:** (1) intermediate operations are lazy; (2) it must find two values matching the condition, at positions 3 and 6; (3) global ordering must be known; (4) no, `count` can optimize away traversal; (5) parallel execution, short-circuiting, and optimizations do not guarantee identical callback invocation counts.

## Current Official Documentation

- [Java SE 25 — `Stream` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html): lazy operations, short-circuiting, `count()`, and permission to elide callbacks.
- [Java SE 25 — `java.util.stream` package](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/package-summary.html): pipeline, stateless/stateful, traversal, side effects, and parallelism.
- [Dev.java — Terminal Operations](https://dev.java/learn/api/streams/terminal-operations/): meaning and usage of terminal operations.

The concepts above are Stream API contracts that still apply in modern Java; when specific measurements are needed, fix the JDK version, source type, and sequential/parallel mode of the test itself.
