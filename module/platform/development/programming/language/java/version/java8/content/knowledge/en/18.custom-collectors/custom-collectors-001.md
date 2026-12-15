# Collector<T, A, R>: the three types for input, accumulation, and result in Java Stream

## 1. What is Collector? Why does it have three type parameters?

`java.util.stream.Collector<T, A, R>` describes **a mutable reduction strategy**: receiving elements from a Stream, accumulating them into one or more intermediate containers, combining the containers when needed, and then producing the final result. This interface has existed since Java 8 and remains a current part of the Stream API.

The three generic parameters **do not necessarily have the same type**:

| Parameter | Name | Meaning | Order aggregation example |
| --- | --- | --- | --- |
| `T` | **Input element type** | The type of **each element** that the Stream feeds into the collector | `Sale` |
| `A` | **Mutable accumulation type** | The type of the **intermediate container** used to gather/merge data | `StatsAccumulator` |
| `R` | **Final result type** | The type of the **return value** from `stream.collect(collector)` | `Summary` |

Concrete example:

```java
Collector<Sale, StatsAccumulator, Summary> collector = summaryCollector();
Summary result = sales.stream().collect(collector);
```

This is an excerpt from the complete example below, where `Sale`, `StatsAccumulator`, `Summary`, `summaryCollector()`, and `sales` are already defined.

**Proper distinction:** `T` is a sales record, `A` is a counter/total amount that **can be mutated during processing**, and `R` is the **finalized** summary. Do not treat `A` as a "second element type" or assume by default that `A == R`.

Visualizing the pipeline:

```text
Stream<Sale>                         T = Sale
    │ each Sale
    ▼
supplier(): StatsAccumulator         A = StatsAccumulator (new, empty)
    │
accumulator(A, T)                    updates count and totalCents
    │
    ├── when parallel, there may be multiple independent A instances
    │      A1 + A2 -> combiner(A1, A2) -> A
    ▼
finisher(A): Summary                 R = Summary (final output)
    │
    ▼
stream.collect(collector) -> Summary
```

For an empty source, the collector still produces a result from the empty accumulation state according to its contract; for example, `Summary[count=0, totalCents=0]`. When running in parallel, the number of supplier/combiner calls depends on how the Stream splits the work; do not write logic that relies on a specific invocation count.

## 2. The five methods of `Collector<T, A, R>`

A Collector has **four data-processing functions** and one set of characteristics:

| Method | Return type | Role |
| --- | --- | --- |
| `supplier()` | `Supplier<A>` | Creates a new accumulation container, typically empty |
| `accumulator()` | `BiConsumer<A, T>` | Adds one element of type `T` into container `A` |
| `combiner()` | `BinaryOperator<A>` | Merges two `A` containers and returns one `A` |
| `finisher()` | `Function<A, R>` | Converts the accumulated state `A` into the result `R` |
| `characteristics()` | `Set<Collector.Characteristics>` | Declares guarantees regarding ordering, concurrency, and finisher |

Below is an **abbreviated interface declaration for reading signatures**, not a standalone Java file to be redefined yourself:

```java
interface Collector<T, A, R> {
    Supplier<A> supplier();
    BiConsumer<A, T> accumulator();
    BinaryOperator<A> combiner();
    Function<A, R> finisher();
    Set<Collector.Characteristics> characteristics();
}
```

Concrete example for `Collector<Sale, StatsAccumulator, Summary>`:

- `supplier()`: `StatsAccumulator::new` — each time it is called, it must create **a new instance**. Avoid returning the same object held in a `static` variable.
- `accumulator()`: `StatsAccumulator::add` — accepts (`StatsAccumulator`, `Sale`) and updates the count and total amount.
- `combiner()`: `StatsAccumulator::merge` — accepts (`StatsAccumulator`, `StatsAccumulator`) and returns the merged `StatsAccumulator`.
- `finisher()`: `StatsAccumulator::finish` — accepts `StatsAccumulator` and creates a new `Summary`.
- `characteristics()`: in this example, it will not declare `CONCURRENT`, `UNORDERED`, or `IDENTITY_FINISH`; in particular, `A` and `R` have different types, so the finisher is not an identity function.

### Differences between accumulator and combiner

`accumulator()` has type **`BiConsumer<A,T>`**, so it is typically a `void` operation: adding **one input element T** into the existing state. `combiner()` has type **`BinaryOperator<A>`**, so it returns state `A`: merging **two intermediate results of the same type A**.

Do not write a `combiner` that simply repeats the accumulator when the two operands are not of the same nature. In the `Sale` example, the combiner does not accept a `Sale`; it accepts two `StatsAccumulator` aggregators.

A custom reducer can use the same `A` and `R`, but when an immutable DTO output, report, or structure protected against modification is needed, using `A != R` is a clear design choice.

## 3. How to create a modern custom Collector using `Collector.of`

You usually do not need to write a full class that `implements Collector<T,A,R>`. The factory `Collector.of(...)` (since Java 8) lets you assemble the components.

When **A differs from R**, use the overload with a finisher:

```java
Collector<Sale, StatsAccumulator, Summary> collector = Collector.of(
        StatsAccumulator::new,      // Supplier<A>
        StatsAccumulator::add,      // BiConsumer<A, T>
        StatsAccumulator::merge,    // BinaryOperator<A>
        StatsAccumulator::finish    // Function<A, R>
);
```

This is an excerpt from the program in section 5. The method references work because their signatures match the roles:

```java
StatsAccumulator()                             // creates a new A
void add(Sale sale)                            // updates A with T
StatsAccumulator merge(StatsAccumulator other) // combines A with A
Summary finish()                               // converts A into R
```

The snippet above is a **method signature description** belonging to the `StatsAccumulator` class, not a complete Java declaration that can be compiled on its own.

The shorter overload is for **A = R** with no final type-conversion step:

```java
Collector<String, List<String>, List<String>> mutableListCollector =
        Collector.of(
                ArrayList::new,
                List::add,
                (left, right) -> {
                    left.addAll(right);
                    return left;
                },
                Collector.Characteristics.IDENTITY_FINISH
        );
```

This illustrative snippet requires importing `java.util.*` and `java.util.stream.*`; it creates a collector that returns the accumulated mutable list itself, so it can have `IDENTITY_FINISH`. Do not attach `IDENTITY_FINISH` to a collector that needs to convert `A` into an `R` of a truly different type.

**When is a custom collector unnecessary?** If you only need counting, summing, collecting into a list, simple grouping, string joining, or standard statistics, prefer standard collectors such as `counting()`, `summingLong()`, `toList()`, `groupingBy()`, `joining()`, and `summarizingLong()`. Write your own only when you need specific aggregation, distribution, or result behavior that built-in approaches do not express clearly.

## 4. Example design: Sale → StatsAccumulator → Summary

We need to aggregate sales:

- Each `Sale(region, cents)` is **T**. `cents` has type `long` to store monetary amounts in the smallest unit, avoiding `double` rounding errors in a financial example.
- `StatsAccumulator` is **A**: holds `count` and `totalCents`; it can be mutable because it is only used internally during `collect`.
- `Summary(count, totalCents)` is **R**: a Java `record` containing only two `long` fields, producing a result snapshot with no setters.
- `supplier` creates a new `StatsAccumulator` with both fields at `0`; `accumulator` increments count/adds cents; `combiner` adds two states; `finisher` creates the immutable record.

In the program below, `Math.addExact` is used to **detect overflow** via `ArithmeticException` instead of silently producing a wrong result when the sum exceeds the `long` range. For data that does not overflow, integer addition is associative and has an identity element `0`, making it suitable for parallel execution. In a real system, clearly specify how overflow, negative values/refunds, and currency units are handled.

Using `record` and `Stream.toList()` requires Java 16+, so the complete program targets **Java 17 and later**. `Collector.of`, `Stream.collect`, and `Collector<T,A,R>` themselves have existed since Java 8 and are still used.

## 5. Complete Java 17+ program testing sequential, parallel, and empty streams

Create a file named **`CustomCollectorDemo.java`**:

```java
import java.util.*;
import java.util.stream.*;

public class CustomCollectorDemo {
    record Sale(String region, long cents) {}
    record Summary(long count, long totalCents) {}

    static final class StatsAccumulator {
        private long count;
        private long totalCents;

        void add(Sale sale) {
            count = Math.addExact(count, 1);
            totalCents = Math.addExact(totalCents, sale.cents());
        }

        StatsAccumulator merge(StatsAccumulator other) {
            count = Math.addExact(count, other.count);
            totalCents = Math.addExact(totalCents, other.totalCents);
            return this;
        }

        Summary finish() {
            return new Summary(count, totalCents);
        }
    }

    static Collector<Sale, StatsAccumulator, Summary> summaryCollector() {
        return Collector.of(
                StatsAccumulator::new,
                StatsAccumulator::add,
                StatsAccumulator::merge,
                StatsAccumulator::finish);
    }

    static void require(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        Collector<Sale, StatsAccumulator, Summary> collector =
                summaryCollector();

        List<Sale> sales = List.of(
                new Sale("A", 1200),
                new Sale("B", 2500),
                new Sale("A", 800));

        Summary expected = new Summary(3, 4500);
        Summary sequential = sales.stream().collect(collector);
        Summary parallel = sales.parallelStream().collect(collector);
        Summary empty = Stream.<Sale>empty().collect(collector);

        require(expected.equals(sequential), "Sequential result");
        require(expected.equals(parallel), "Parallel result");
        require(new Summary(0, 0).equals(empty), "Empty result");

        System.out.println("sequential=" + sequential);
        System.out.println("parallel=" + parallel);
        System.out.println("empty=" + empty);

        Map<String, Summary> grouped = sales.stream().collect(
                Collectors.groupingBy(Sale::region, TreeMap::new, collector));
        require(grouped.get("A").equals(new Summary(2, 2000)), "Group A");
        require(grouped.get("B").equals(new Summary(1, 2500)), "Group B");
        System.out.println("grouped=" + grouped);

        // Large source to further test combining partial results.
        List<Sale> large = IntStream.range(0, 10_000)
                .mapToObj(i -> new Sale("A", (i % 5) + 1))
                .toList();
        Summary largeExpected = new Summary(10_000, 30_000);

        require(largeExpected.equals(large.stream().collect(collector)),
                "Large sequential");
        for (int i = 0; i < 10; i++) {
            require(largeExpected.equals(large.parallelStream().collect(collector)),
                    "Large parallel " + i);
        }
        System.out.println("largeSequentialAndParallel=PASS");

        System.out.println("identityFinish=" + collector.characteristics()
                .contains(Collector.Characteristics.IDENTITY_FINISH));
        System.out.println("ALL TESTS PASSED");
    }
}
```

Compile and run:

```bash
javac CustomCollectorDemo.java
java CustomCollectorDemo
```

Expected output:

```text
sequential=Summary[count=3, totalCents=4500]
parallel=Summary[count=3, totalCents=4500]
empty=Summary[count=0, totalCents=0]
grouped={A=Summary[count=2, totalCents=2000], B=Summary[count=1, totalCents=2500]}
largeSequentialAndParallel=PASS
identityFinish=false
ALL TESTS PASSED
```

Explanation of key observations:

1. `T = Sale`: each record is passed to `StatsAccumulator.add(Sale)`.
2. `A = StatsAccumulator`: holds mutable intermediate data. Sequential and parallel pipelines may create **multiple instances** via `supplier`, but use them independently and merge them with `merge`.
3. `R = Summary`: at the end, `finish` creates the final record. `record` provides component-based `equals`, `hashCode`, and `toString`, which is convenient for testing; the example does not expose the `A` object.
4. `sequential` and `parallel` both equal `Summary(3, 4500)` because the total amount is 1200 + 2500 + 800 = 4500 and there are 3 elements.
5. `empty` produces count and total equal to 0; it does **not** return `null` or `Optional.empty()` because this collector's finisher defines the `Summary` result type itself.
6. `grouped` demonstrates that a custom collector can serve as the downstream of `Collectors.groupingBy`. `TreeMap::new` guarantees key ordering by natural comparison; A has two records totaling 2000, and B has one record totaling 2500.
7. `largeSequentialAndParallel=PASS`: 10,000 elements with repeating unit amounts `1,2,3,4,5`, totaling `30,000`. The test repeats 10 parallel runs to increase the chance of catching bugs, though it **does not prove** that all concurrency bugs have been eliminated.
8. `identityFinish=false` because `StatsAccumulator` and `Summary` are different and there is a final transformation step.

**Criteria for a proper test suite:** Compare both sequential and parallel results against an independently computed `expected` value, not merely against each other, since both could be wrong in the same way. A single passing run does not confirm performance or the number of threads used.

## 6. Relationship between T, A, R and generic type inference

### 6.1. Signature of `Stream.collect(Collector)`

In `Stream<T>`, the terminal operation has the signature:

```java
<R, A> R collect(Collector<? super T, A, R> collector)
```

Therefore, with `Stream<Sale>` and `Collector<Sale, StatsAccumulator, Summary>`, the compiler infers the result type as `Summary`. `? super T` in the parameter allows the collector to handle type `T` or an appropriate supertype; that is an input compatibility requirement and does not change the meaning of the collector's three type parameters.

If a method only needs to **accept a collector and return the result** without interacting directly with the accumulator, you can often **hide A using a wildcard**:

```java
Collector<Sale, ?, Summary> collector = summaryCollector();
Summary result = sales.stream().collect(collector);
```

This is an excerpt (requiring the declarations of `Sale`, `Summary`, `sales`, and `summaryCollector`). The `?` states that the caller does not need to know the actual accumulation type. It **does not mean** `Object` and does not mean the accumulator is null.

### 6.2. When is A = R and when does A differ from R?

| T | A | R | Scenario |
| --- | --- | --- | --- |
| `String` | `List<String>` | `List<String>` | Collecting a list and returning the container itself (possibly mutable) |
| `Sale` | `StatsAccumulator` | `Summary` | Collecting count/sum and producing an immutable result |
| `String` | `StringJoiner` | `String` | Collecting strings in an accumulator and then outputting a String |
| `Person` | `Map<String, List<Person>>` | `Report` | Grouping internally and then producing a dedicated report |

When `A == R`, the finisher can be an identity function if it truly returns the corresponding container itself; having the **same type** does not always mean `IDENTITY_FINISH` may be declared. If the finisher creates a **copy of the same type** to prevent modification, that is still a real transformation and must **not** declare identity finish.

When `A != R`, a type-converting finisher is required. Do not force-cast `StatsAccumulator` to `Summary` to bypass the conversion step: that is type-incorrect and can cause a `ClassCastException`.

### 6.3. Avoid raw types and wrong generic parameter order

**Wrong:**

```java
Collector raw = summaryCollector(); // raw type: loses generic type checking
```

In a compilable program, declaring a raw `Collector` produces unchecked warnings upon use and hides type incompatibility bugs. Keep `Collector<Sale, StatsAccumulator, Summary>` when building the collector, or `Collector<Sale, ?, Summary>` when only using it.

**Semantically wrong:** `Collector<Summary, Sale, StatsAccumulator>` cannot replace `Collector<Sale, StatsAccumulator, Summary>`. The generics are read in the order **T → A → R**, not "input → output → accumulator".

## 7. Important contract when using a Collector in parallel

`parallelStream()` is allowed to split the input into multiple parts, invoke the supplier for multiple containers, accumulate into each container, and then merge them using the combiner. For the result to remain equivalent to sequential execution, the Collector design must obey these laws:

### 7.1. Supplier creates a new state with an empty identity

`StatsAccumulator::new` returns a **new** instance with count=0 and total=0. The empty state must be neutral when combined:

```text
combine(partial, freshEmpty) ≡ partial
combine(freshEmpty, partial) ≡ partial    // in the numeric addition example
```

The `≡` symbol denotes **result equivalence** (via the finisher), not necessarily being the exact same object by `==`. If the supplier always returns the same `static` container, multiple tasks can share state and produce wrong results; that violates the design of a non-concurrent collector in this example.

### 7.2. Combiner must preserve the result regardless of grouping

For three partial results A, B, C:

```text
combine(combine(A, B), C) ≡ combine(A, combine(B, C))
```

This is **associativity**, allowing reduction across different merge trees while keeping the result equivalent. In the example, the combiner adds count and totalCents field by field, so it satisfies this law for data within the non-overflowing range.

The combiner **does not have to be commutative**: an ordered string-joining collector may need to preserve encounter order, for example `"A" + "B"` differs from `"B" + "A"`. If order matters, the combiner must preserve concatenation in the logical order of the data and must not attach the `UNORDERED` characteristic.

### 7.3. Accumulator must be compatible with combining

Adding an element directly to a partial accumulator must produce a final result equivalent to adding that element to an empty accumulator and then combining the two partials. If the combiner adds only count and **forgets totalCents**, the collector may appear to work sequentially (rarely invoking the combiner) yet fail in parallel.

In the example:

```java
StatsAccumulator merge(StatsAccumulator other) {
    count = Math.addExact(count, other.count);
    totalCents = Math.addExact(totalCents, other.totalCents);
    return this;
}
```

This is a method inside the `StatsAccumulator` class, not a separate Java file. It returns `this` after merging both fields completely; the Stream must not continue using the old merged-in accumulators in a way that alters the result.

### 7.4. Non-concurrent collectors can still run correctly in parallel

**A Collector without `CONCURRENT` can still be used with `parallelStream()`.** The Stream framework manages the intermediate containers so that each container is processed separately during the accumulation phase and then merged afterward. Therefore, `StatsAccumulator` can use mutable `long` fields without needing `AtomicLong`/locks **as long as the same instance is not shared across threads**.

Do not confuse **parallel collection** with **concurrent accumulation on the same container**. Do not attach `CONCURRENT` just to make things faster; this characteristic requires that the same container safely handle multiple concurrent accumulator calls.

### 7.5. Do not cause side effects on the source data

A custom collector must respect the **non-interfering** requirement: do not modify the source collection while the Stream is traversing it. Avoid relying on global mutable variables, logging as part of correctness conditions, or assuming the accumulator is always called a fixed number of times. Perform business side effects after the final result has been produced if needed.

## 8. The three `Collector.Characteristics` flags

| Characteristic | Meaning | When valid |
| --- | --- | --- |
| `IDENTITY_FINISH` | The finisher is an identity function and may be skipped; casting from `A` to `R` must be valid | Only when the accumulator itself is the result, with no actual transformation needed |
| `UNORDERED` | The collector does not promise to preserve encounter order | When input order does not affect result semantics |
| `CONCURRENT` | The accumulator may be called concurrently on the **same container** | Only when the container and accumulator genuinely support concurrent updates |

The collector in `CustomCollectorDemo` requires none of these characteristics. Because A differs from R, it does **not** have `IDENTITY_FINISH`. Because the container is not designed for concurrent updates on the same instance, it does **not** have `CONCURRENT`. It is not necessary to declare `UNORDERED` in order to support parallel processing.

Characteristics are a **technical contract**, not arbitrary optimization labels. Declaring them inaccurately can lead to bugs that only surface during parallel execution, or cause the finisher to be skipped when it ought to run.

## 9. Distinguishing easily confused APIs

### `Collector.of(...)` and `Stream.collect(...)`

`Collector.of(...)` creates a **reusable object describing a collection strategy**. `stream.collect(collector)` is the **terminal operation** that applies that strategy to a specific Stream.

In addition, `Stream.collect` has an overload that does not take a Collector:

```java
<R> R collect(
        Supplier<R> supplier,
        BiConsumer<R, ? super T> accumulator,
        BiConsumer<R, R> combiner)
```

This is an abbreviated signature in the context of `Stream<T>`. This overload **has no separate finisher** and its combiner argument is a `BiConsumer<R,R>` (a mutating update returning `void`), unlike `Collector.combiner()`, which returns a `BinaryOperator<A>`. Do not swap these two kinds of combiners between APIs.

As a JDK example, collecting into a mutable container can be written as:

```java
List<String> names = Stream.of("An", "Binh", "Chi")
        .collect(ArrayList::new, ArrayList::add, ArrayList::addAll);
```

This example is self-contained with `java.util.*` and `java.util.stream.*` imported, though when you only need a List result, `toList()`/`Collectors.toList()` is usually more readable.

### `collect` and `reduce`

`reduce` is suited for associative operations on **values**, typically avoiding mutation of a mutable accumulator. `collect` is designed for **mutable reduction**, in which container `A` is updated within the pipeline and can be finalized into `R`.

Do not write `reduce(new ArrayList<>(), (list, item) -> { list.add(item); return list; }, ...)` as a substitute for a collector when running in parallel: a mutable identity may be shared and break reduction laws. Use `collect` with a supplier that creates a **new** container.

### `Collector.of(...)` and `Collectors.collectingAndThen(...)`

`Collector.of` builds all four steps from scratch. `Collectors.collectingAndThen(existingCollector, finisher)` **wraps an existing collector** and appends a final finishing step. For example, if you only want an unmodifiable list:

```java
List<String> names = Stream.of("An", "Binh").collect(
        Collectors.collectingAndThen(
                Collectors.toList(),
                List::copyOf));
```

Here, the required downstream collector already exists, so there is no need to define `StatsAccumulator`. On Java 17+, `Stream.toList()` or `Collectors.toUnmodifiableList()` are also clear choices for obtaining an unmodifiable list, depending on the `null`-handling policy and input data.

## 10. Proper testing by T/A/R types and edge cases

To test a custom collector, build a test suite based on **independently computed expected values**:

| Test | What it verifies | Common bugs caught |
| --- | --- | --- |
| Empty source | `Stream.<Sale>empty().collect(collector) == Summary(0,0)` | Incorrect empty handling in supplier or finisher |
| Single `Sale` | Count=1, total equals the amount | Accumulator drops an element |
| Three small `Sale`s | Count=3, total=4500 | Accumulator sums incorrectly |
| Many `Sale`s, `parallelStream()` | Result matches oracle of 10,000 elements / total 30,000 | Combiner misses a field, supplier shares state |
| Grouping by region | A=(2,2000), B=(1,2500) | Incompatible T/A/R when used as downstream |
| `record` result type R | Does not expose mutable accumulator; results compared via `equals` | Finisher accidentally returns A or an external object |
| Intentional overflow | Must have a clear handling policy; e.g., `Math.addExact` throws | Wrong monetary total due to silent overflow |
| Multiple repeated runs | Correct results independent of previous runs | Collector retains state across collections |

A minimal unit test can use `require(...)` directly in the program with no external dependencies beyond the JDK. For projects with JUnit Jupiter, write `assertEquals(new Summary(...), stream.collect(collector))` and use `assertThrows` for overflow cases, while keeping an **independent oracle** so that two execution paths returning the same wrong result do not falsely make the test "pass".

**Do not test:** exact thread counts, the call order of accumulator/combiner, fixed execution durations, that supplier is called once, or object identity by `==`. These are not properties guaranteed by the Collector contract across all executions.

## 11. Common mistakes with `Collector<T,A,R>`

**1. Supplier always returns the same instance.** For example, `() -> sharedAccumulator` is wrong for this design because multiple collections or parallel branches can share state. Use a constructor or factory that creates a new instance, such as `StatsAccumulator::new`.

**2. Confusing T with A.** `accumulator` must accept (`A`, `T`); `combiner` must accept (`A`, `A`). With distinct types, the compiler can catch the error; do not use raw types to mask warnings.

**3. Combiner takes only one branch or forgets a field.** A program that only tests `stream()` may not trigger the combiner the way you expect. Always test `parallelStream()` with a sufficiently large source and multiple partitionings, and compare against an independent result.

**4. Finisher returns the internal mutable container.** If the caller can modify the accumulator after completion, it can break result stability. Design `R` as an immutable DTO/record or perform a defensive copy when needed; a record only provides shallow protection if its components themselves are mutable objects.

**5. Attaching `IDENTITY_FINISH` when A differs from R.** The framework is allowed to skip the finisher, leading to wrong results or type errors. Declare this characteristic only when the contract is truly satisfied.

**6. Attaching `CONCURRENT` to an ordinary mutable collector.** `ArrayList`, `HashMap`, or an object holding `long` fields do not automatically become thread-safe. You do not need to attach `CONCURRENT` to use a collector in `parallelStream()`.

**7. Relying on order without guaranteeing it.** If the result is an ordered list, the combiner must merge according to encounter order; do not declare `UNORDERED`. If you are only counting or summing, order matters less, though associativity is still required.

**8. Failing to define empty-source behavior.** Ask "How does `A` start?" and "What `R` does `finisher` return when there are no elements?". For `Summary` in this lesson, the empty result is `Summary(0,0)`. If the business logic requires "no result", change the design of `R` or explicitly add status information.

**9. Misunderstanding generic variance.** `Collector<Sale,StatsAccumulator,Summary>` does not automatically convert to `Collector<Sale,Object,Summary>` because Java generics are invariant in the accumulation type. Use `Collector<Sale,?,Summary>` when the goal is to hide A.

**10. Using floating-point numbers for money without defining error bounds.** `double` has rounding errors and can be affected by the order of combination; the example chooses `long` cents. Real production code also needs currency type, bounds, refunds, and business rules.

## 12. Practice exercises and answers

1. For `Collector<String, StringJoiner, String>`, identify T, A, and R. **Answer:** T is the input `String`, A is the accumulating `StringJoiner`, and R is the resulting `String`.
2. In `Collector<Sale, StatsAccumulator, Summary>`, which method receives `Sale`? **`accumulator()`**; which method receives two `StatsAccumulator` instances? **`combiner()`**; which method creates `Summary`? **`finisher()`**.
3. If the Stream is empty, what does `finisher` receive? **An empty accumulation state consistent with the supplier/combiner**, and the example returns `Summary(0,0)`. Do not infer that the supplier is called only once in every execution strategy.
4. Can `parallelStream().collect(collector)` be used if the collector does not have `CONCURRENT`? **Yes**, as long as the collector laws are satisfied; the framework manages separate accumulation containers and combines them.
5. When should `Collector<Sale, ?, Summary>` be used? **When the caller only needs the collector and the Summary result**, without needing to know the exact state type A.
6. May `IDENTITY_FINISH` be declared when `A=StatsAccumulator` and `R=Summary`? **No**; the finisher performs type conversion and creates a new result.
7. If `Sale("A", 700)` is added to the source in the example, what should the overall result be? **`Summary[count=4, totalCents=5200]`**; group A alone becomes `Summary[count=3, totalCents=2700]`.

## 13. Custom collector design checklist

- [ ] Clearly identified **T (element)**, **A (intermediate container)**, and **R (output)**.
- [ ] `supplier` creates a new container each time; the empty state is the proper identity for merging.
- [ ] `accumulator(A,T)` incorporates T into A completely, without modifying the source or holding shared mutable state.
- [ ] `combiner(A,A)` merges all fields completely and satisfies identity/associativity with respect to result semantics.
- [ ] `finisher(A)` returns R of the right type, with clear policies for mutability/immutability, empty inputs, and errors.
- [ ] `IDENTITY_FINISH`, `CONCURRENT`, and `UNORDERED` are declared only when genuinely valid.
- [ ] Tested empty, single-element, multi-element, grouped, and parallel cases against an independent oracle.
- [ ] Verified overflow, null, and abnormal data handling per the business contract.
- [ ] Verified that no standard collector solves the problem more simply.

## Official documentation references (current APIs)

- [Oracle Java SE 26 — Collector<T,A,R>, supplier/accumulator/combiner/finisher functions, and Collector.of](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collector.html)
- [Oracle Java SE 25 — Collector.Characteristics](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Collector.Characteristics.html)
- [Oracle Java SE 26 — package java.util.stream: Reduction, Parallelism, Associativity, and Extensibility](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/package-summary.html)
- [Oracle Java SE 25 — Stream.collect and its different overloads](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html)
