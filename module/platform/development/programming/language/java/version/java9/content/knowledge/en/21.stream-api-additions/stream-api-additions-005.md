# `Stream.iterate()` with a Termination Condition

`Stream.iterate()` creates a stream by starting from a seed value and repeatedly applying a function to produce the next element. Since Java 9, an overload that accepts an additional `hasNext` predicate lets you express the stopping condition directly in the call. The stream terminates when the predicate returns `false`, so there is no need to write a manual loop or rely on `limit()` when the stopping point depends on the current value.

This overload remains supported in modern Java versions. It suits sequences with a clear progression such as sequence numbers, dates, versions, or states generated sequentially until a condition is met.

## 1. Signature of the Conditional Overload

```java
static <T> Stream<T> iterate(
        T seed,
        Predicate<? super T> hasNext,
        UnaryOperator<T> next
);
```

Each of the three parameters has a distinct role:

- `seed`: the starting element of the stream.
- `hasNext`: predicate checking whether the current element should be included in the stream.
- `next`: function taking the current element and producing the next element.

The stream starts by testing `hasNext` on `seed`. If the predicate returns `true`, the current element is emitted; then `next` computes the next candidate and the predicate is checked again. When the predicate returns `false`, the current element is not emitted and the stream ends.

Thus, the condition in `hasNext` is checked *before* the corresponding element is placed into the stream. This is an important point to avoid off-by-one boundary errors.

## 2. Basic Example: Generating Numbers from 1 to 5

```java
List<Integer> values = Stream.iterate(
        1,
        number -> number <= 5,
        number -> number + 1
).toList();

System.out.println(values);
```

Output:

```text
[1, 2, 3, 4, 5]
```

Progression:

| Checked value | `number <= 5` | Result |
| ---: | --- | --- |
| 1 | `true` | Emit 1, produce next 2 |
| 2 | `true` | Emit 2, produce next 3 |
| 3 | `true` | Emit 3, produce next 4 |
| 4 | `true` | Emit 4, produce next 5 |
| 5 | `true` | Emit 5, produce next 6 |
| 6 | `false` | Stop, do not emit 6 |

The value `5` still appears because the predicate checks `<= 5`. If you want to stop before `5`, use `< 5`; the stream will then emit `1, 2, 3, 4`.

## 3. Condition False Immediately at the Seed

The predicate is also checked for the seed. If the seed fails the condition, the stream contains no elements and the `next` function does not need to generate a subsequent element:

```java
List<Integer> empty = Stream.iterate(
        6,
        number -> number <= 5,
        number -> number + 1
).toList();

System.out.println(empty);
```

Output:

```text
[]
```

Do not assume that `iterate` always emits the seed before checking the condition. With the predicate overload, the seed must also pass `hasNext` before being emitted.

## 4. Complete Runnable Example

The following program demonstrates a conditional sequence, the initially empty case, and combining with `map()` to transform elements:

```java
import java.util.List;
import java.util.stream.Stream;

public class IterateWithPredicate {
    public static void main(String[] args) {
        List<Integer> values = Stream.iterate(
                1,
                number -> number <= 5,
                number -> number + 1
        ).toList();
        System.out.println("Values: " + values);

        List<Integer> empty = Stream.iterate(
                6,
                number -> number <= 5,
                number -> number + 1
        ).toList();
        System.out.println("Empty: " + empty);

        List<Integer> squares = Stream.iterate(
                1,
                number -> number <= 4,
                number -> number + 1
        ).map(number -> number * number).toList();
        System.out.println("Squares: " + squares);
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac --release 17 IterateWithPredicate.java
java IterateWithPredicate
```

Stdout output:

```text
Values: [1, 2, 3, 4, 5]
Empty: []
Squares: [1, 4, 9, 16]
```

`Stream.toList()` is used in the example to collect the results into an unmodifiable list. If a mutable result is required, you can use `collect(Collectors.toCollection(ArrayList::new))`.

## 5. Comparison with the Unconditional Overload

The two-parameter overload has existed since Java 8:

```java
Stream.iterate(seed, next)
```

This overload continues producing subsequent elements infinitely according to `next`, unless traversal is bounded by a terminal operation or an intermediate operation like `limit()`.

Example generating the exact first five numbers:

```java
List<Integer> values = Stream.iterate(1, number -> number + 1)
        .limit(5)
        .toList();
```

When the number of elements needed is known upfront, `limit(count)` directly expresses the desired count. When the stopping point depends on the value being generated, the Java 9 predicate overload is usually clearer:

```java
Stream.iterate(1, number -> number <= 5, number -> number + 1)
```

There is no need to add `limit()` merely to repeat the same stopping condition. You can combine `limit()` if the business logic genuinely has both bounds, such as stopping when a value is reached or when a maximum number of elements has been taken.

## 6. Comparison with `takeWhile()` and `filter()`

`takeWhile()` has also existed since Java 9, but it applies to an existing stream. On an ordered stream, it keeps contiguous elements from the start while the predicate remains true and stops at the first non-matching element:

```java
List<Integer> values = Stream.of(1, 2, 3, 6, 4, 5)
        .takeWhile(number -> number <= 5)
        .toList();
```

The result is `[1, 2, 3]`. Upon encountering `6`, `takeWhile()` stops and does not inspect `4` and `5` afterward.

`filter()` has different semantics: it drops individual elements that fail the predicate but continues inspecting remaining elements. With the same source above:

```java
List<Integer> values = Stream.of(1, 2, 3, 6, 4, 5)
        .filter(number -> number <= 5)
        .toList();
```

The result is `[1, 2, 3, 4, 5]`, because `filter()` still checks elements after `6`.

You can choose based on intent:

- `iterate(seed, hasNext, next)`: generate a new sequence from a seed and stop by a predicate on the current value.
- `takeWhile(predicate)`: take the contiguous beginning of an existing stream until the predicate becomes false.
- `filter(predicate)`: filter individual elements across the whole stream; a failing element does not terminate the stream.

## 7. Using with Dates or Regular States

Predicates are not limited to numbers. For example, generating dates from a start date through an end date:

```java
LocalDate start = LocalDate.of(2026, 11, 1);
LocalDate end = LocalDate.of(2026, 11, 5);

List<LocalDate> days = Stream.iterate(
        start,
        day -> !day.isAfter(end),
        day -> day.plusDays(1)
).toList();
```

The condition `!day.isAfter(end)` includes the end date. Using `day.isBefore(end)` would exclude the end date. When working with dates and times, clearly determine inclusive versus exclusive bounds to avoid off-by-one day errors.

With numeric sequences, ensure that the `next` calculation progresses toward the stopping condition. For example, incrementing a bounded integer must account for arithmetic overflow; if the value overflows and the predicate becomes `true` again, the stream could run longer than expected or fail to terminate. Choose numeric types and bounds appropriate for the data domain.

## 8. Lazy Evaluation and Execution Limits

Streams are lazy: elements are not necessarily generated immediately when `Stream.iterate()` is called. Processing begins when a terminal operation such as `toList()`, `forEach()`, `count()`, or `findFirst()` runs.

A short-circuiting terminal operation like `findFirst()` can stop traversal early once a result is found. In that case, the predicate need not be invoked all the way to the final element that triggers natural termination. Therefore, do not rely on the exact invocation count of `hasNext` or `next` to perform business side effects.

Keep `hasNext` and `next` stateless and non-interfering: do not modify the stream source or update shared mutable variables from inside these lambdas. Each invocation should depend solely on the current argument and return a result according to a clear rule. Writing them this way makes the pipeline easy to test and avoids dependence on execution order.

The predicate overload creates a sequential and ordered stream. You can alter the stream's execution mode using the corresponding operations, but the element generation chain depends sequentially on the preceding element; switching to parallel will not automatically make generation faster.

## 9. Common Mistakes

- **Using the wrong comparison operator:** `<= end` includes the final value; `< end` excludes it.
- **Assuming the seed is always emitted:** the seed only appears if `hasNext.test(seed)` returns `true`.
- **Confusing the predicate with filter:** this overload's predicate is a termination condition; the first element that fails it terminates the stream completely.
- **Writing a `next` function that does not progress toward the stopping condition:** if the value does not change or moves in the wrong direction, the stream may never terminate.
- **Ignoring integer overflow:** incrementing on `int` or `long` can overflow and cause the stopping condition to no longer behave as intended.
- **Relying on side effects in the predicate or next:** terminal operations may short-circuit early; do not use lambda invocation counts for business logic.
- **Using the two-parameter overload and forgetting a bound:** `iterate(seed, next)` by itself describes an unbounded sequence; it needs a stopping condition such as `limit()` or a short-circuiting operation during traversal.

`Stream.iterate(seed, hasNext, next)` makes it straightforward to express a sequence whose stopping point is tied directly to the value being generated. Remember that the predicate is tested before emitting each element, keep the next-element function moving toward the termination condition, and choose among `limit`, `takeWhile`, or `filter` according to the exact semantics your problem requires.
