# IntStream.mapMulti and IntMapMultiConsumer

`IntStream.mapMulti` is a Stream method specialized for the primitive `int` type. For each source integer, the mapper can emit zero, one, or many integers into the resulting Stream through an `IntConsumer`. This method fits when you need to expand a single number into multiple numbers, iterate over a group of integer values, or emit results using loops and conditions.

An important distinction is that `IntStream.mapMulti` takes `int` inputs and also produces `int` outputs. If the source is an object Stream and you want to emit integers, use `Stream<T>.mapMultiToInt`. Both methods produce an `IntStream`, but their source types and mappers differ.

## 1. What Is IntStream.mapMulti?

`IntStream.mapMulti` was added in Java 16. It is an intermediate operation that replaces each source `int` element with zero, one, or many output `int` elements.

Method signature:

```java
IntStream mapMulti(IntMapMultiConsumer mapper)
```

`IntMapMultiConsumer` is a functional interface in the `java.util.stream` package. Its abstract method has the form:

```java
void accept(int value, IntConsumer downstream)
```

Where:

- `value` is the current integer from the source Stream.
- `downstream` is an `IntConsumer` used to emit the resulting integers.
- Each call to `downstream.accept(result)` emits one `int` element.
- The mapper returns no value; it sends results via the Consumer.

You can read this signature as a rule: accept an integer and use the Consumer to emit the corresponding integers.

## 2. Roles of IntMapMultiConsumer and IntConsumer

The two interfaces are related but perform two different roles:

| Component | Package | Role |
|---|---|---|
| `IntMapMultiConsumer` | `java.util.stream` | Mapper receiving a source `int` and a result-emitting Consumer |
| `IntConsumer` | `java.util.function` | Receives one output `int` value via `accept(int)` |

A corresponding lambda has the form:

```java
(value, downstream) -> {
    downstream.accept(value);
}
```

The first parameter is the source data. The second parameter is the result-emitting channel. The name `downstream` is just a variable name; you can name it `emit`, `output`, or `consumer` if it makes the code easier to read.

Because both input and output are `int`, there is no generic type parameter `R` like in `Stream<T>.mapMulti`. Therefore, no type witness such as `.<Integer>mapMulti` is needed when calling `IntStream.mapMulti`.

## 3. Emitting Zero, One, or Many Integers

The number of `accept` calls determines how many output elements a source element contributes:

| How the mapper handles it | Result |
|---|---|
| Do not call `downstream.accept` | Emit no elements |
| Call `downstream.accept` once | Emit one element |
| Call `downstream.accept` multiple times | Emit multiple elements |

For example, emitting only even numbers:

```java
import java.util.stream.IntStream;

int[] evenNumbers = IntStream.of(1, 2, 3, 4, 5, 6)
    .mapMulti((number, emit) -> {
        if (number % 2 == 0) {
            emit.accept(number);
        }
    })
    .toArray();
```

Result:

```text
[2, 4, 6]
```

Odd numbers do not call `emit.accept`, so they do not appear in the resulting Stream. This example is equivalent to filtering even numbers with `filter`; it illustrates the zero-or-one emission mechanism of `mapMulti`.

If the sole goal is filtering, `filter` usually expresses intent more clearly:

```java
import java.util.stream.IntStream;

int[] evenNumbers = IntStream.of(1, 2, 3, 4, 5, 6)
    .filter(number -> number % 2 == 0)
    .toArray();
```

## 4. A Single Source Integer Emitting Multiple Integers

`IntStream.mapMulti` is useful when each source value needs to be expanded into a group of integers. For example, each positive number `n` emits the sequence from 1 to `n`:

```java
import java.util.stream.IntStream;

int[] expanded = IntStream.of(3, 2, 4)
    .mapMulti((count, emit) -> {
        for (int value = 1; value <= count; value++) {
            emit.accept(value);
            if (value == count) {
                break;
            }
        }
    })
    .toArray();
```

Result:

```text
[1, 2, 3, 1, 2, 1, 2, 3, 4]
```

Source number `3` emits three numbers, `2` emits two numbers, and `4` emits four numbers. The loop calls the Consumer in ascending order, so each result group keeps that order.

This is a natural one-to-many processing pattern: the mapper uses a short loop to emit values instead of creating a nested Stream for each source number.

## 5. Emitting Results Based on Multiple Conditions

An integer can produce different results depending on conditions. For example, for each number, emit itself if it is positive and also emit its square if it is greater than one:

```java
import java.util.stream.IntStream;

int[] results = IntStream.of(-2, 0, 2, 3)
    .mapMulti((number, emit) -> {
        if (number > 0) {
            emit.accept(number);
        }

        if (number > 1) {
            emit.accept(number * number);
        }
    })
    .toArray();
```

Result:

```text
[2, 4, 3, 9]
```

The branches are checked independently. For `2`, the mapper emits `2` then `4`; for `3`, the mapper emits `3` then `9`. Negative numbers and zero produce no results.

The output order within each group follows the order of `emit.accept` calls. If you swap the two emission statements, the corresponding output order changes as well.

## 6. Example: Emitting Divisors of Each Source Number

Another practical application is expanding each number into a list of its divisors:

```java
import java.util.stream.IntStream;

int[] divisors = IntStream.of(6, 10, 7)
    .mapMulti((number, emit) -> {
        for (int candidate = 1; candidate <= number; candidate++) {
            if (number % candidate == 0) {
                emit.accept(candidate);
            }
            if (candidate == number) {
                break;
            }
        }
    })
    .toArray();
```

Result:

```text
[1, 2, 3, 6, 1, 2, 5, 10, 1, 7]
```

Each source number emits its divisors in ascending order. Number `6` emits four values, `10` emits four values, and prime number `7` emits two values, `1` and `7`.

This example uses a simple loop to make the multi-element emission mechanism easy to see. If source numbers could be very large, testing every number from `1` to `number` can take a long time; choose an algorithm suited to the application's data bounds.

## 7. Comparing IntStream.mapMulti with map, filter, and flatMap

These operations have different output shapes:

| Operation | Result from one source element | Purpose |
|---|---|---|
| `map` | Exactly one `int` | Convert one number into another |
| `filter` | Zero or one `int` | Keep or discard the current number |
| `flatMap` | Zero, one, or many `int` | Convert into a nested `IntStream` and flatten |
| `mapMulti` | Zero, one, or many `int` | Emit numbers directly via `IntConsumer` |

Use `map` when each number always produces exactly one number:

```java
import java.util.stream.IntStream;

int[] doubled = IntStream.of(1, 2, 3)
    .map(number -> number * 2)
    .toArray();
```

Use `filter` when only keeping numbers that satisfy a condition:

```java
import java.util.stream.IntStream;

int[] positives = IntStream.of(-2, 0, 3, 5)
    .filter(number -> number > 0)
    .toArray();
```

Use `flatMap` when the transformation naturally returns a nested `IntStream`:

```java
import java.util.stream.IntStream;

int[] expanded = IntStream.of(2, 3)
    .flatMap(number -> IntStream.rangeClosed(1, number))
    .toArray();
```

The same result can be written with `mapMulti`:

```java
import java.util.stream.IntStream;

int[] expanded = IntStream.of(2, 3)
    .mapMulti((number, emit) -> {
        for (int value = 1; value <= number; value++) {
            emit.accept(value);
        }
    })
    .toArray();
```

Choose `flatMap` when a nested Stream is the natural representation and you want to compose Stream operations on each group. Choose `mapMulti` when loops or conditional branches describe the emission logic more directly and readably.

Do not assume `mapMulti` is always faster than `flatMap`. Performance also depends on output count, mapper logic, the JDK, and subsequent operations. Choose the clear expression; optimize based on representative measurements only when there is a specific performance requirement.

## 8. Distinguishing IntStream.mapMulti and Stream.mapMultiToInt

Both methods can produce an `IntStream`, but they are used when source data types differ:

| Method | Source type | Mapper receives | Result type |
|---|---|---|---|
| `IntStream.mapMulti` | `IntStream` | `int` and `IntConsumer` | `IntStream` |
| `Stream<T>.mapMultiToInt` | `Stream<T>` | `T` and `IntConsumer` | `IntStream` |

Example using `IntStream.mapMulti` when the source already consists of integers:

```java
import java.util.stream.IntStream;

int[] digits = IntStream.of(12, 305)
    .mapMulti((number, emit) -> {
        for (int digit = number; digit > 0; digit /= 10) {
            emit.accept(digit % 10);
        }
    })
    .toArray();
```

Example using `Stream<T>.mapMultiToInt` when the source consists of objects:

```java
import java.util.List;

record OrderLine(String sku, int quantity) {}

List<OrderLine> lines = List.of(
    new OrderLine("BOOK-01", 2),
    new OrderLine("PEN-02", 3)
);

int[] quantities = lines.stream()
    .mapMultiToInt((line, emit) -> {
        for (int i = 0; i < line.quantity(); i++) {
            emit.accept(1);
        }
    })
    .toArray();
```

In the first example, source elements are already `int`, so `IntStream.mapMulti` is used. In the second example, source elements are `OrderLine`, so `Stream<OrderLine>.mapMultiToInt` is used to emit integers. Both produce an `IntStream` and can continue with `sum()`, `toArray()`, or other integer operations.

Note that the digit-extraction example above emits digits in right-to-left order because it uses repeated division. If left-to-right order is needed, iterate over the string representation or store the digits and emit them in the desired order.

## 9. IntStream and Primitive Specialization

`IntStream` works directly with the primitive `int` type. In `IntStream.mapMulti`, the output Consumer is `IntConsumer`, so calls to `accept(int)` do not need to box each value into `Integer`.

Comparison:

| Processing style | Consumer | Stream type |
|---|---|---|
| `Stream<Integer>.mapMulti` | `Consumer<Integer>` | `Stream<Integer>` |
| `IntStream.mapMulti` | `IntConsumer` | `IntStream` |

Example using a wrapper Stream:

```java
import java.util.List;

List<Integer> values = List.of(1, 2, 3);

List<Integer> expanded = values.stream()
    .<Integer>mapMulti((number, emit) -> {
        emit.accept(number);
        emit.accept(number * 2);
    })
    .toList();
```

Example using a primitive stream:

```java
import java.util.stream.IntStream;

int[] expanded = IntStream.of(1, 2, 3)
    .mapMulti((number, emit) -> {
        emit.accept(number);
        emit.accept(number * 2);
    })
    .toArray();
```

Primitive specialization can avoid boxing while emitting and processing output values. However, if data starts from `List<Integer>`, creating an `IntStream` may require unboxing; if the final result requires `List<Integer>`, `boxed()` will create wrappers. Consider the entire pipeline rather than just a single operation.

## 10. Operations Available After mapMulti

Because `IntStream.mapMulti` returns an `IntStream`, you can continue with integer operations:

| Operation | Purpose |
|---|---|
| `sum()` | Computes sum and returns `int` |
| `average()` | Computes average and returns `OptionalDouble` |
| `min()` / `max()` | Finds minimum/maximum value and returns `OptionalInt` |
| `count()` | Counts elements |
| `summaryStatistics()` | Collects count, sum, min, max, and average |
| `toArray()` | Collects results into `int[]` |
| `boxed()` | Converts to `Stream<Integer>` when downstream APIs require objects |

Example summing the divisors of multiple numbers:

```java
import java.util.stream.IntStream;

int divisorSum = IntStream.of(6, 10, 7)
    .mapMulti((number, emit) -> {
        for (int candidate = 1; candidate <= number; candidate++) {
            if (number % candidate == 0) {
                emit.accept(candidate);
            }
        }
    })
    .sum();
```

With the input above, the sum of emitted divisors is `12 + 18 + 8 = 38`. There is no need to convert values into `Integer` just to compute the sum.

Note that `IntStream.sum()` performs addition on `int`. If the sum could exceed `Integer.MAX_VALUE` or fall below `Integer.MIN_VALUE`, the result can overflow. When a larger range is needed, convert to `long` using `asLongStream()` before summing, or use `mapMultiToLong` if results should be `long` from the start.

## 11. Converting to Other Types When Needed

If you need to convert emitted integers into objects, you can use `mapToObj` or `boxed()`:

```java
import java.util.List;
import java.util.stream.IntStream;

List<String> labels = IntStream.of(2, 4, 6)
    .mapMulti((number, emit) -> {
        emit.accept(number);
        emit.accept(number * 10);
    })
    .mapToObj(number -> "value=" + number)
    .toList();
```

If `Stream<Integer>` is needed, use `boxed()`:

```java
import java.util.List;
import java.util.stream.IntStream;

List<Integer> values = IntStream.of(1, 2, 3)
    .mapMulti((number, emit) -> {
        emit.accept(number);
        emit.accept(number * 2);
    })
    .boxed()
    .toList();
```

Convert to objects only when the next API or data model requires a reference type. If subsequent steps are still arithmetic calculations, keeping `IntStream` is usually more suitable.

## 12. Emission Order and Parallel Streams

Within a single mapper execution, `emit.accept` calls run in program order. For a Stream with encounter order, results are emitted in the order of source elements and the order of Consumer calls within each mapper.

Example:

```java
import java.util.stream.IntStream;

int[] values = IntStream.of(1, 2)
    .mapMulti((number, emit) -> {
        emit.accept(number);
        emit.accept(number + 10);
    })
    .toArray();
```

The result is `[1, 11, 2, 12]`.

When using a parallel Stream, mappers for different source elements may run concurrently. If the source has an encounter order, order-preserving operations like `toArray()` still collect results in encounter order. However, do not rely on when mappers start or finish to perform side effects in business order.

Avoid updating a shared array or mutable collection inside the mapper. Emit numbers via `IntConsumer` and let the pipeline or terminal operation gather the results.

## 13. Lazy Evaluation and Consumer Usage Scope

`mapMulti` is an intermediate operation. The mapper executes only when a terminal operation begins consuming data, such as `sum()`, `count()`, `toArray()`, or `summaryStatistics()`.

A terminal operation may short-circuit, such as `findFirst()` or `anyMatch(...)`. In that case, the pipeline may not need to process every source element. Do not use the mapper to perform side effects that must occur exactly once for all elements.

The Consumer is passed into the mapper to emit results during the current invocation. Call `accept` immediately inside the callback; do not store the `IntConsumer` to call after the mapper finishes or pass it to an asynchronous task.

If a loop inside the mapper generates very many numbers or is unbounded, `mapMulti` may not be appropriate. In that case, a nested `IntStream` via `flatMap` may model that data source better. Do not assume a downstream `limit()` will always stop a data-emitting loop running inside the mapper.

## 14. Common Mistakes

**Confusing IntMapMultiConsumer with IntConsumer.** `IntMapMultiConsumer` is the mapper taking two parameters; `IntConsumer` is the Consumer receiving each output number.

**Thinking the mapper must return an int.** The mapper is a callback returning no value. Call `downstream.accept(value)` to emit numbers.

**Using a type witness like on a generic Stream.** `IntStream.mapMulti` has no type parameter `R`, so do not write `.<Integer>mapMulti`. Both input and output types are `int`.

**Using mapMulti when only filtering is needed.** If you only keep or discard the current number, `filter` is usually shorter and easier to read.

**Using mapMulti when each element produces exactly one number.** If each input always produces one output, `map` usually expresses it more clearly.

**Keeping the Consumer to call after the callback.** Emit results immediately during the mapper execution and do not use the Consumer as an asynchronous callback.

**Assuming mapMulti is always faster than flatMap.** Choose based on suitable expression and benchmark when there is a specific performance requirement.

**Ignoring integer overflow.** Multiplications, squaring, and `sum()` on `int` can still overflow. Use `long` or a larger numeric type if the data domain requires it.

## 15. Key Takeaways

- `IntStream.mapMulti` accepts `IntMapMultiConsumer` and returns `IntStream`.
- `IntMapMultiConsumer.accept(int, IntConsumer)` receives the source number along with the Consumer that emits output numbers.
- Each call to `IntConsumer.accept(int)` produces one element; do not call it to emit zero elements; call it multiple times to emit multiple numbers.
- Use `IntStream.mapMulti` when the source is already `int` and the expansion logic uses loops or conditional branches.
- Use `Stream<T>.mapMultiToInt` when the source consists of objects but the output is one or more integers.
- Use `map` for one-to-one relationships, `filter` for filtering, and `flatMap` when the mapper naturally creates a nested `IntStream`.
- `IntStream` keeps primitive values and supports specialized arithmetic operations.
- Pay attention to integer overflow, lazy evaluation, encounter order, and thread safety in parallel execution.

When both input and output are integers, `IntStream.mapMulti` together with `IntMapMultiConsumer` provides a way to emit zero, one, or many values directly within a primitive Stream pipeline, keeping data-expansion logic clear without creating a nested Stream for every element.
