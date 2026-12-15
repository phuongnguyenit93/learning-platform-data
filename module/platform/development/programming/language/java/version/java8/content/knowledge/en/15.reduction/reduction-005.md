# Immutable Reduction and Mutable Reduction in Java Stream

## 1. Objectives and Scope

Reduction combines Stream elements to produce a single result, such as a numeric sum, maximum value, concatenated string, list, or summary table. The two main approaches still used in modern Java are:

- **Value-based reduction (commonly called immutable reduction):** uses `reduce(...)`. Each combination logically produces a new aggregated value; the accumulation function does not mutate a shared accumulation object.
- **Mutable reduction:** uses `collect(...)`. The intermediate result is a mutable **container**, such as `ArrayList`, `StringBuilder`, or `Map`. The accumulator inserts data into the container, and the combiner merges intermediate containers when needed.

After this lesson, you can read `reduce`/`collect` overloads accurately, choose the right API, explain `identity`, `accumulator`, `combiner`, and the rules for safe parallel processing. These APIs were introduced in Java 8 and remain present in current JDKs. All complete programs below compile on **Java 8 or later**, including JDK 17/21.

## 2. One Example Showing Both Types of Reduction

Given the number sequence `[2, 3, 4]`.

**Value-based reduction:** computing the sum can be represented as:

```text
identity = 0
0 + 2  → 2
2 + 3  → 5
5 + 4  → 9
Result: 9
```

Each intermediate state represents a numeric value; no shared `sum` variable is needed for threads to increment.

**Reduction using a mutable container:** turning even numbers into a list:

```text
supplier    → creates a new ArrayList: []
accumulator → adds 2: [2]
accumulator → inspects 3 but does not add (if pre-filtered)
accumulator → adds 4: [2, 4]
Result: [2, 4]
```

In real Streams, filter first with `filter` and then `collect`. The difference lies in **how accumulation works**, not necessarily in the mutability of the **final result**: a mutable reduction can have a `finisher` step that yields an immutable result.

Both `reduce` and `collect` are **terminal operations**. They trigger preceding lazy intermediate operations and consume the Stream; never reuse a Stream that has already run a terminal operation.

## 3. Immutable Reduction with `Stream.reduce`

Three general forms still in use:

```java
// 1. No identity passed; Stream may be empty.
Optional<T> reduce(BinaryOperator<T> accumulator);

// 2. With identity of the same type as elements.
T reduce(T identity, BinaryOperator<T> accumulator);

// 3. Aggregated result type U may differ from element type T.
<U> U reduce(
        U identity,
        BiFunction<U, ? super T, U> accumulator,
        BinaryOperator<U> combiner);
```

The declarations above are **illustrative API signatures** (using generics `T` and `U`), not standalone Java programs.

`BinaryOperator<T>` takes two `T` arguments and returns `T`; `BiFunction<U,T,U>` takes an aggregated state `U` and an element `T` and returns an aggregated state `U`. Lambdas in `reduce` should be **stateless**, **non-interfering**, and must not mutate the identity or partial result objects.

### 3.1. Two Basic `reduce` Forms and an Empty Stream

Save as `ReduceBasicDemo.java`:

```java
import java.util.Arrays;
import java.util.List;
import java.util.Optional;
import java.util.stream.Stream;

public class ReduceBasicDemo {
    public static void main(String[] args) {
        List<Integer> values = Arrays.asList(2, 3, 4, 5);

        int sum = values.stream().reduce(0, Integer::sum);
        int product = values.stream().reduce(1, (a, b) -> a * b);
        Optional<Integer> maximum = values.stream().reduce(Integer::max);

        int emptySum = Stream.<Integer>empty().reduce(0, Integer::sum);
        Optional<Integer> emptyMax =
                Stream.<Integer>empty().reduce(Integer::max);

        System.out.println("sum = " + sum);
        System.out.println("product = " + product);
        System.out.println("maximum = " + maximum);
        System.out.println("emptySum = " + emptySum);
        System.out.println("emptyMax = " + emptyMax);
    }
}
```

Run:

```bash
javac ReduceBasicDemo.java
java ReduceBasicDemo
```

Exact stdout:

```text
sum = 14
product = 120
maximum = Optional[5]
emptySum = 0
emptyMax = Optional.empty
```

**Why `Optional`?** Without an identity, an empty Stream has no elements to reduce. The API returns `Optional.empty()` rather than assuming a default value for every kind of operation. Handle `Optional` with `orElse`, `orElseGet`, or other appropriate logic; do not call `get()` without verifying a value is present.

**Identity** is the neutral element of the combining operation: `0` for addition, `1` for multiplication. Do not use `0` for multiplication because it forces every result to `0`. With the identity overload, an empty Stream returns `identity`; with the no-identity overload, an empty Stream returns `Optional.empty()`.

### 3.2. Three-Argument Overload: Element `T`, Result `U`

Example: a Stream contains `String` elements, and we want to compute the total length as an `Integer`. Save `ReduceTypesDemo.java`:

```java
import java.util.Arrays;
import java.util.List;

public class ReduceTypesDemo {
    public static void main(String[] args) {
        List<String> words = Arrays.asList("Java", "Stream", "API");

        int lengthByReduce = words.parallelStream().reduce(
                0,
                (total, word) -> total + word.length(),
                Integer::sum);

        int lengthByPrimitive = words.parallelStream()
                .mapToInt(String::length)
                .sum();

        System.out.println("reduce = " + lengthByReduce);
        System.out.println("mapToInt = " + lengthByPrimitive);
    }
}
```

```bash
javac ReduceTypesDemo.java
java ReduceTypesDemo
```

```text
reduce = 13
mapToInt = 13
```

Here `identity` = `0`, `accumulator` adds the length of a `String` to the `Integer` sum, and `combiner` adds two partial sums. In a parallel stream, Java can split the source into multiple parts to compute partial sums and use `combiner` to merge them. For summing lengths like this, `mapToInt(String::length).sum()` is usually clearer and avoids intermediate boxing; use it when the task is simply summing integers.

## 4. Three Contracts That Must Hold: identity, associativity, compatibility

### 4.1. Associativity: Any Grouping Yields the Same Result

The combining function must be **associative**:

```text
(a ⊕ b) ⊕ c  =  a ⊕ (b ⊕ c)
```

Integer addition (under Java integer semantics, including overflow for the `+` operator) is associative; subtraction is not: `(10 - 5) - 2 = 3`, whereas `10 - (5 - 2) = 7`. When running in parallel, a Stream is free to split and merge parts in different groupings; using a non-associative operation makes results unreliable. With `double` floating-point numbers, computer addition is **not strictly associative** due to rounding, so different grouping orders can produce different errors.

### 4.2. Identity Is the Neutral Element

For an operator `op`, we require `op(identity, x) = x` (while `identity` is also consistent with merging parts). For example, `reduce(0, Integer::sum)` is valid; `reduce(10, Integer::sum)` is not a normal sum, because each parallel branch can apply `identity` separately before merging, adding `10` multiple times. If the business requirement is "sum + 10", compute the reduction with identity `0` and add `10` outside.

Do not confuse identity with an "arbitrary initial value." In parallel reduction, it also serves as the neutral value for sub-results.

### 4.3. Compatibility of the Three-Argument Overload

With `reduce(U identity, accumulator, combiner)`, `combiner` must be able to merge partial results produced by `accumulator`. Under the API contract, for every `u` and element `t`:

```text
combiner(u, accumulator(identity, t)) == accumulator(u, t)
```

The `==` in this line denotes **value equivalence** (checked via `equals` per contract), not requiring the two objects to share the same Java reference. Additionally, `combiner(identity, u)` must be equivalent to `u`; `combiner` must be associative. For example, `(total, word) -> total + word.length()` is fully compatible with `Integer::sum`.

### 4.4. Stateless and Non-Interfering

- Lambdas must not read or write **external mutable state** being updated across multiple invocations.
- Do not modify the source collection while the Stream consumes it, unless a concurrent source API specifies otherwise.
- With `reduce`, do not mutate a partial result and return that same object to imitate `collect`. The proper contract is to produce aggregated values, whereas mutating a container belongs to `collect`.
- Do not rely on execution order, which thread processes each element, or how many times a lambda is invoked in a parallel stream.

These rules keep the reduction semantically identical whether the implementation runs sequentially or in parallel.

## 5. Mutable Reduction with `Stream.collect`

Two commonly used forms:

```java
<R> R collect(
        Supplier<R> supplier,
        BiConsumer<R, ? super T> accumulator,
        BiConsumer<R, R> combiner);

<R, A> R collect(Collector<? super T, A, R> collector);
```

These are **illustrative API signatures**. In the three-function form:

1. **Supplier:** creates a **new** result container when invoked, e.g., `ArrayList::new`. Never return the same shared instance for all branches.
2. **Accumulator:** adds an element into the container, e.g., `list.add(value)`; typically has a side effect **on the `collect` operation's own container**.
3. **Combiner:** merges the data of two intermediate result containers, e.g., `left.addAll(right)`. It must not lose elements or merge with wrong semantics.

Unlike `reduce`, the accumulator of `collect` **is allowed to mutate the container** it receives. This does not permit arbitrarily mutating source data or external shared variables.

### 5.1. Built-In Collectors — Preferred in Applications

Save `CollectorsDemo.java`:

```java
import java.util.Arrays;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.function.Function;
import java.util.stream.Collectors;

public class CollectorsDemo {
    public static void main(String[] args) {
        List<String> words = Arrays.asList("java", "stream", "reduce");

        List<String> upper = words.parallelStream()
                .map(String::toUpperCase)
                .collect(Collectors.toList());

        String joined = words.stream()
                .collect(Collectors.joining(" / "));

        Map<String, Long> counts =
                Arrays.asList("java", "stream", "java").stream()
                        .collect(Collectors.groupingBy(
                                Function.identity(),
                                TreeMap::new,
                                Collectors.counting()));

        System.out.println("upper = " + upper);
        System.out.println("joined = " + joined);
        System.out.println("counts = " + counts);
    }
}
```

```bash
javac CollectorsDemo.java
java CollectorsDemo
```

```text
upper = [JAVA, STREAM, REDUCE]
joined = java / stream / reduce
counts = {java=2, stream=1}
```

- `toList()` gathers elements into a list. With a source that has encounter order and an ordered collector, element order is preserved, even when using `parallelStream()`.
- `joining(" / ")` joins strings more efficiently than repeated `String` concatenation in `reduce` for joining many strings.
- `groupingBy(Function.identity(), TreeMap::new, counting())` groups by the string value itself and counts occurrences. `TreeMap` gives a deterministic key display order, so the example has deterministic stdout.

**Contract note:** `Collectors.toList()` makes no guarantee about the concrete implementation class, mutability, or thread-safety of the returned list. If you definitely need a mutable `ArrayList`, use `Collectors.toCollection(ArrayList::new)`. If you need an unmodifiable list: `Collectors.toUnmodifiableList()` was added in Java 10 (does not accept null elements), while `Stream.toList()` was added in Java 16 and returns an unmodifiable list. These are current APIs, though **not** present in Java 8; the runnable examples here use Java 8 APIs.

### 5.2. Defining Custom Supplier, Accumulator, and Combiner

Save `ManualCollectDemo.java`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Stream;

public class ManualCollectDemo {
    public static void main(String[] args) {
        List<String> letters = Stream.of("A", "B", "C")
                .parallel()
                .collect(
                        ArrayList::new,
                        (list, item) -> list.add(item),
                        (left, right) -> left.addAll(right));

        System.out.println("letters = " + letters);
    }
}
```

```bash
javac ManualCollectDemo.java
java ManualCollectDemo
```

```text
letters = [A, B, C]
```

The example has an **ordered source** `Stream.of("A", "B", "C")`. Even when executed in parallel, a contract-compliant `collect` preserves encounter order for this result. `supplier` may be called multiple times to create separate sub-lists. `accumulator` adds elements into each list. `combiner` merges the sub-lists into the result. `ArrayList` itself is not thread-safe; the example remains safe because collection manages separate partial containers rather than having all threads call `add` on a single shared list.

In applications, if you only need a list, prefer:

```java
List<String> letters = Stream.of("A", "B", "C")
        .parallel()
        .collect(java.util.stream.Collectors.toList());
```

The three-function form is useful when you genuinely need a custom result structure and merging rule.

## 6. Why Should Mutable Reduction Not Use `reduce`?

This is a **wrong pattern to recognize, not to run in applications**:

```java
// WRONG: mutating the same identity/partial result inside reduce.
StringBuilder broken = Stream.of("A", "B", "C")
        .parallel()
        .reduce(
                new StringBuilder(),
                (builder, item) -> builder.append(item),
                (left, right) -> left.append(right));
```

*The code above is an illustrative snippet and requires importing `java.util.stream.Stream` if placed in a program.* It is wrong because `StringBuilder` is a mutable object: reduction branches can share the same identity, the accumulator mutates that object, and the combiner mutates and appends content further. Results can be duplicated, out of order, or suffer data races. Sequential execution may accidentally produce the expected result, yet it still fails the contract for correct parallel execution.

The **correct** approach with a mutable container is `collect`. Save `StringBuilderCollectDemo.java`:

```java
import java.util.stream.Stream;

public class StringBuilderCollectDemo {
    public static void main(String[] args) {
        String joined = Stream.of("A", "B", "C")
                .parallel()
                .collect(
                        StringBuilder::new,
                        (builder, item) -> builder.append(item),
                        (left, right) -> left.append(right))
                .toString();

        System.out.println("joined = " + joined);
    }
}
```

```bash
javac StringBuilderCollectDemo.java
java StringBuilderCollectDemo
```

```text
joined = ABC
```

Each partial result accumulates into its own builder and is merged according to encounter order when needed. For simple string joining, `Stream.of("A", "B", "C").collect(Collectors.joining())` is even more concise.

**Do not solve the problem by switching from `StringBuilder` to `StringBuffer` or `Collections.synchronizedList(...)` inside `reduce`.** Even if the container is synchronized, mutating the identity and combining partial results still violates the reduction model; synchronization can also cause contention and forfeit parallel benefits.

## 7. Custom `Collector` and the Three Type Parameters `T`, `A`, `R`

When built-in collectors cannot express the goal, Java provides:

```java
Collector<T, A, R>
```

- `T`: type of elements in the Stream.
- `A`: type of the mutable **intermediate container**.
- `R`: type of the **final result** after the `finisher` step; may differ from `A`.

A typical collector consists of `supplier`, `accumulator`, `combiner`, `finisher`, and a set of `characteristics`. For example, `Collector.of(...)` uses a mutable `StringJoiner` to produce an immutable `String` final result.

Save `CustomCollectorDemo.java`:

```java
import java.util.StringJoiner;
import java.util.stream.Collector;
import java.util.stream.Stream;

public class CustomCollectorDemo {
    public static void main(String[] args) {
        Collector<String, StringJoiner, String> joiner =
                Collector.of(
                        () -> new StringJoiner(", "),
                        (parts, value) -> parts.add(value),
                        (left, right) -> left.merge(right),
                        StringJoiner::toString);

        String result = Stream.of("An", "Binh", "Chi")
                .parallel()
                .collect(joiner);

        System.out.println(result);
    }
}
```

```bash
javac CustomCollectorDemo.java
java CustomCollectorDemo
```

```text
An, Binh, Chi
```

In the example, `StringJoiner` (type `A`) is updated during accumulation, and finally `toString` produces `String` (type `R`). This clarifies that **mutable reduction refers to how the result is constructed, without requiring the final result to be mutable**. For this task, `Collectors.joining(", ")` remains simpler and easier to maintain than a custom collector.

Three common `Collector.Characteristics`:

| Characteristic | Meaning |
| --- | --- |
| `CONCURRENT` | Allows calling the accumulator concurrently on the same result container when execution conditions permit |
| `UNORDERED` | Collector does not commit to preserving encounter order |
| `IDENTITY_FINISH` | Finisher is the identity function and may be elided |

Do not blindly attach `CONCURRENT` just because the result holds a `ConcurrentHashMap`: the accumulator, combiner, and Collector contract must still be genuinely thread-safe. A **concurrent reduction** is used by Stream when the Stream is parallel, the Collector has `CONCURRENT`, and either the Stream is unordered or the Collector has `UNORDERED`. If data requires exact encounter order, do not discard the ordering constraint for performance.

## 8. Quick Comparison of Writing Styles for the Same Problem

| Criterion | `reduce` (value-based) | `collect` (mutable reduction) |
| --- | --- | --- |
| Typical output | `Integer`, `Long`, `Optional<T>`, new aggregated value | `List`, `Map`, builder, result created by `Collector` |
| Update style | Combining function **returns a result value**, avoids mutating partial results | Accumulator **mutates the container created by supplier** |
| Identity / initialization | Neutral identity for the combining operation | Supplier creates new containers on demand |
| Merging partial results | BinaryOperator returns merged value | Combiner merges container contents (three-function `collect` returns `void`) |
| Parallel | Requires associativity, statelessness, non-interference, and valid identity | Requires valid supplier/accumulator/combiner, independent sub-results, and equivalence when merging |
| Preferred APIs | `reduce`, `sum`, `max`, `min`, `count` | `collect(Collectors.toList())`, `toMap`, `groupingBy`, `joining` |

**Practical selection rules:**

- Summing integers: `mapToInt(...).sum()` is usually clearer than `reduce(0, Integer::sum)`.
- Finding min/max: prefer `min`/`max`, or `reduce(BinaryOperator)` when combining logic is custom, remembering to handle `Optional`.
- Gathering elements into a list: use `collect(Collectors.toList())` or an appropriate collector, not `forEach(list::add)` on a shared list.
- Grouping, counting by key, building a map: use `groupingBy`, `counting`, `toMap`, and built-in collectors.
- Joining strings: use `Collectors.joining`, not repeated `String` concatenation for long strings in `reduce`.
- Combining **immutable** domain objects: `reduce` works well if the combining operation is associative and has a valid identity; when copying a very large dataset at every step is costly, consider performance and potentially use `collect`.

## 9. Parallel Streams: Why Be Cautious?

**Unsafe** example:

```java
// WRONG: shared ArrayList mutated by multiple threads.
List<Integer> shared = new ArrayList<>();
numbers.parallelStream().forEach(shared::add);
```

*This is a faulty snippet (requires declaring `numbers` and imports), not an example to run.* `ArrayList` has no synchronization mechanism for concurrent `add` calls. Results can lose elements or throw errors. The proper approach is:

```java
List<Integer> safe = numbers.parallelStream()
        .collect(java.util.stream.Collectors.toList());
```

Here the library manages gathering and merging intermediate results. If you specifically need a mutable list, use `Collectors.toCollection(ArrayList::new)`.

Even with a valid collector, **parallel is not automatically faster**. The overhead of splitting the Stream, creating containers, merging results, and synchronization (if any) can exceed the gains. With `groupingBy`, merging many Maps can be expensive; `groupingByConcurrent` may be suitable when per-group ordering is unimportant, though ordering contracts and actual performance must be evaluated. Verify correctness first, then benchmark on realistic data and environments.

Note three distinct categories of risk:

1. **Shared mutable state:** writing to variables/objects outside the pipeline causes branches to interfere with each other.
2. **Broken algebra:** non-neutral identity, non-associative combiner, or combiner incompatible with accumulator.
3. **Altered ordering semantics:** using unordered/concurrent collectors when business logic genuinely requires encounter order.

These bugs may stay hidden when testing only a sequential Stream with a few elements.

## 10. Edge Cases: Empty Data, null, Errors, and Resources

**Empty Stream:** `reduce(identity, op)` returns `identity`; `reduce(op)` returns `Optional.empty()`. `collect(toList())` yields an empty list. A custom collector must also behave validly when `supplier` creates a container with no elements accumulated.

**`null` values:** do not assume every collector accepts null. For example, `Collectors.toUnmodifiableList()` from Java 10 disallows null; `Stream.toList()` from Java 16 allows null in the result but returns an unmodifiable list. With `reduce(BinaryOperator)`, returning null can cause the API to throw `NullPointerException`; design combining functions not to produce null when that violates the contract.

**Overflow and precision:** `int` addition can overflow; use `long`, `BigInteger`, or overflow-checked operations depending on the problem. A parallel `double` sum may not be bitwise identical to a sequential sum because summation order changes.

**Exceptions:** if an accumulator/combiner throws an exception, aggregation may abort without returning a partial or complete result. Do not treat `collect` as a transaction or rollback mechanism for external actions (I/O, database). Do not swallow errors to fabricate "successful" metrics.

**Infinite Streams:** standard `reduce` and `collect` must see the entire source; without an appropriate limiting step, computation may never terminate. For example, `Stream.iterate(0, n -> n + 1).limit(100).reduce(0, Integer::sum)` has an explicit bound.

**Resources:** if the Stream source holds resources (such as `Files.lines(...)`), wrap it in `try-with-resources`. A terminal operation does not take over the responsibility of closing Stream resources.

## 11. Practice Exercises with Solutions

**Exercise 1:** Sum `[3, 4, 5, 6]` using `reduce`, then build a list of squares of the even numbers using `collect`. Both must work when switched to `parallelStream()`.

**Exercise 2:** Explain why `reduce(10, Integer::sum)` is not a correct way to "sum and then add 10" when running in parallel.

**Exercise 3:** Given a Stream of strings `["cat", "blue", "sun"]`, compute the total length using the `reduce(identity, accumulator, combiner)` overload. Identify types `T` and `U`.

Complete solution program `ReductionExercise.java`:

```java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;

public class ReductionExercise {
    public static void main(String[] args) {
        List<Integer> numbers = Arrays.asList(3, 4, 5, 6);

        int sum = numbers.parallelStream().reduce(0, Integer::sum);
        List<Integer> squares = numbers.parallelStream()
                .filter(n -> n % 2 == 0)
                .map(n -> n * n)
                .collect(Collectors.toList());

        List<String> words = Arrays.asList("cat", "blue", "sun");
        int totalLength = words.parallelStream().reduce(
                0,
                (total, word) -> total + word.length(),
                Integer::sum);

        System.out.println("sum = " + sum);
        System.out.println("squares = " + squares);
        System.out.println("length = " + totalLength);
        System.out.println("sumPlus10 = " + (sum + 10));
    }
}
```

```bash
javac ReductionExercise.java
java ReductionExercise
```

```text
sum = 18
squares = [16, 36]
length = 10
sumPlus10 = 28
```

Solution to Exercise 2: because `10` is not the identity for addition, multiple partial results can be initialized with an extra `10`. The right way is `reduce(0, Integer::sum) + 10`. Solution to Exercise 3: `T = String` and `U = Integer`; the accumulator adds the length of each `String`, and combiner `Integer::sum` merges partial sums.

## 12. Code Review Checklist

- Is the task computing **a single value** or building **a container**? Have I chosen `reduce` or `collect` appropriately?
- Is the identity truly neutral? Are the accumulator and combiner associative and compatible?
- Am I mutating the identity/partial result in `reduce` or accidentally sharing a container across threads?
- Does the `collect` supplier create a new object on every call?
- Does the collector need to preserve encounter order? Should `CONCURRENT`/`UNORDERED` be used?
- Can a standard collector be used instead of writing a custom combiner?
- Have I handled empty Streams, null data, overflow, errors, and resource closing?
- Does the software genuinely need parallelism, and has it been tested/benchmarked on sufficiently large data?

## 13. Current API Documentation

- Oracle Java SE 26, `Stream.reduce` and `Stream.collect`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html
- Oracle Java SE 26, `java.util.stream` — Reduction operations, Mutable reduction, Associativity, Non-interference: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/package-summary.html
- Oracle Java SE 26, `Collectors`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collectors.html
- Oracle Java SE 26, `Collector.Characteristics`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collector.Characteristics.html

**Remember:** `reduce` expresses **value-based** combination and requires a valid identity and associativity; `collect` permits mutating **intermediate containers** managed by the collection mechanism itself. Both mechanisms remain in active use; the correctness of parallel reduction rests on the contracts of the combining functions, not on execution order or synchronizing a shared variable.