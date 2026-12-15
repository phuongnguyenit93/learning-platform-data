# mapMultiToInt and IntConsumer for Integer Results

`Stream.mapMultiToInt` is a specialized variant of `mapMulti` when the output data consists of `int` values. The mapper receives the source element along with an `IntConsumer`; each call to `accept(int)` emits an integer value into the resulting `IntStream`. The mapper can emit zero, one, or many integers per source element.

This method is useful when you need to traverse an element to extract multiple integers, such as extracting digits from a code, emitting valid quantities from a record, or turning an object into several numeric metrics. Because the output is an `IntStream`, the pipeline can directly use arithmetic operations without converting each result into an `Integer`.

## 1. What Is mapMultiToInt?

`mapMultiToInt` is a method on `Stream<T>`, added in Java 16. It takes a mapper of type `BiConsumer` and returns an `IntStream`.

Method signature:

```java
IntStream mapMultiToInt(
    BiConsumer<? super T, ? super IntConsumer> mapper
)
```

Its components can be understood as follows:

- `T` is the element type of the source Stream.
- The mapper receives a source element of type `T`.
- The second argument is an `IntConsumer`, used to emit `int` values.
- Each call to `accept(int)` produces one element in the resulting `IntStream`.
- The mapper does not return integers directly; it emits numbers through the Consumer.

General form example:

```java
import java.util.stream.IntStream;
import java.util.stream.Stream;

Stream<String> source = Stream.of("alpha", "beta");

IntStream result = source.mapMultiToInt((element, emit) -> {
    emit.accept(10);
    emit.accept(20);
});
```

Each source element will emit two integers, `10` and `20`. If the mapper does not call `emit.accept`, that source element contributes no numbers to the result.

## 2. IntConsumer and the accept(int) Method

`IntConsumer` is a functional interface in `java.util.function`, dedicated to an action accepting a primitive `int` value.

```java
@FunctionalInterface
public interface IntConsumer {
    void accept(int value);
}
```

In the mapper of `mapMultiToInt`, the second parameter has type `IntConsumer`. We usually name it `emit`, `output`, or `consumer`:

```java
import java.util.List;

List<Integer> numbers = List.of(1, 2);

int[] originalValues = numbers.stream()
    .mapMultiToInt((number, emit) -> {
        emit.accept(number);
    })
    .toArray();
```

In this example, `number` has type `Integer`; Java automatically unboxes it to `int` when passed to `IntConsumer.accept`. You can call `accept` multiple times in the same mapper execution:

```java
import java.util.List;

List<Integer> numbers = List.of(1, 2);

int[] expandedValues = numbers.stream()
    .mapMultiToInt((number, emit) -> {
        emit.accept(number);
        emit.accept(number * 2);
    })
    .toArray();
```

If the source contains `[1, 2]`, the resulting Stream is `[1, 2, 2, 4]`. Each source number emits itself and its doubled value.

## 3. Emitting Zero, One, or Many Integers

The number of `accept` calls determines the number of outputs from each source element:

| How the mapper handles it | Number of output elements |
|---|---:|
| Do not call `emit.accept` | 0 |
| Call `emit.accept` once | 1 |
| Call `emit.accept` multiple times | Multiple |

For example, a line item emits its quantity only if the quantity is positive:

```java
import java.util.List;

record LineItem(String sku, int quantity) {}

List<LineItem> items = List.of(
    new LineItem("BOOK-01", 2),
    new LineItem("PEN-02", 0),
    new LineItem("BAG-03", 4),
    new LineItem("NOTE-04", -1)
);

int[] quantities = items.stream()
    .mapMultiToInt((item, emit) -> {
        if (item.quantity() > 0) {
            emit.accept(item.quantity());
        }
    })
    .toArray();
```

Result:

```text
[2, 4]
```

The two line items with non-positive quantities emit no results. The remaining two emit the integers `2` and `4` in order.

If you only need to keep or discard an already existing integer value, `filter` on `IntStream` (or `filter` before `mapToInt`) may be more appropriate. `mapMultiToInt` is useful when one source element can produce multiple numbers or needs to inspect child data to emit numbers.

## 4. Example: Extracting Digits from Strings

A code string can contain multiple digits. We can iterate over each character and emit the discovered digits into an `IntStream`:

```java
import java.util.List;

List<String> codes = List.of("A12", "B305", "X9");

int[] digits = codes.stream()
    .mapMultiToInt((code, emit) -> {
        for (int index = 0; index < code.length(); index++) {
            char character = code.charAt(index);

            if (Character.isDigit(character)) {
                emit.accept(Character.digit(character, 10));
            }
        }
    })
    .toArray();
```

Result:

```text
[1, 2, 3, 0, 5, 9]
```

Each source code can emit zero or more digits. The loop preserves character order in the string, so digits are emitted in order of appearance.

You can compute the sum directly on `IntStream` without creating an array:

```java
int digitSum = codes.stream()
    .mapMultiToInt((code, emit) -> {
        for (int index = 0; index < code.length(); index++) {
            char character = code.charAt(index);

            if (Character.isDigit(character)) {
                emit.accept(Character.digit(character, 10));
            }
        }
    })
    .sum();
```

With the data above, `digitSum` equals `20`.

## 5. Example: Emitting Multiple Metrics from One Record

A measurement may have multiple integer metrics to include in statistics. You can emit the metrics that meet conditions inside the same mapper:

```java
import java.util.List;

record SensorReading(
    String sensorId,
    int temperature,
    int humidity,
    int batteryLevel
) {}

List<SensorReading> readings = List.of(
    new SensorReading("S-01", 24, 45, 90),
    new SensorReading("S-02", 82, 70, 20),
    new SensorReading("S-03", 31, 88, 75)
);

int[] highValues = readings.stream()
    .mapMultiToInt((reading, emit) -> {
        if (reading.temperature() >= 80) {
            emit.accept(reading.temperature());
        }

        if (reading.humidity() >= 80) {
            emit.accept(reading.humidity());
        }

        if (reading.batteryLevel() < 25) {
            emit.accept(reading.batteryLevel());
        }
    })
    .toArray();
```

Result:

```text
[82, 20, 88]
```

Measurement `S-02` emits temperature and battery level; measurement `S-03` emits humidity. Measurement `S-01` satisfies none of the conditions and produces no output.

The example shows that a mapper can have multiple independent branches. One source element can emit multiple integers in the exact order the branches execute.

## 6. Continuing Processing with IntStream Operations

`mapMultiToInt` returns an `IntStream`, so specialized operations for integers can be used directly:

| Operation | Purpose |
|---|---|
| `sum()` | Computes the sum |
| `average()` | Computes the average, returning `OptionalDouble` |
| `min()` / `max()` | Finds minimum or maximum value, returning `OptionalInt` |
| `count()` | Counts the number of elements |
| `summaryStatistics()` | Collects count, sum, min, max, and average |
| `toArray()` | Collects results into `int[]` |
| `boxed()` | Converts to `Stream<Integer>` when downstream APIs require objects |

Example computing statistics of digits in a list of codes:

```java
import java.util.IntSummaryStatistics;
import java.util.List;

List<String> codes = List.of("A12", "B305", "X9");

IntSummaryStatistics statistics = codes.stream()
    .mapMultiToInt((code, emit) -> {
        for (int index = 0; index < code.length(); index++) {
            char character = code.charAt(index);

            if (Character.isDigit(character)) {
                emit.accept(Character.digit(character, 10));
            }
        }
    })
    .summaryStatistics();
```

With the data above, the statistics contain:

- `count`: 6 digits.
- `sum`: 20.
- `min`: 0.
- `max`: 9.
- `average`: approximately 3.33.

If the Stream emits no elements, `sum()` returns `0`, while `average()`, `min()`, and `max()` return their corresponding empty Optionals. Handle the empty case when business logic needs to distinguish "no data" from a zero result.

`sum()` and additions on `int` can overflow if the total exceeds the range of `int`. If the total or individual values might exceed this limit, use `long` data and consider `mapMultiToLong`.

## 7. Comparing mapMultiToInt, mapMulti, and mapToInt

These methods have different output shapes:

| Method | Mapper emits/returns | Resulting Stream type |
|---|---|---|
| `mapMulti` | `Consumer<R>` accepting object of type `R` | `Stream<R>` |
| `mapMultiToInt` | `IntConsumer` accepting `int` | `IntStream` |
| `mapToInt` | Mapper returns exactly one `int` | `IntStream` |

Use `mapToInt` when each source element produces exactly one integer:

Continuing with `LineItem` and the `items` list declared in section 3:

```java
int[] quantities = items.stream()
    .mapToInt(LineItem::quantity)
    .toArray();
```

Use `mapMultiToInt` when a source element can emit zero or many integers:

```java
int[] positiveQuantities = items.stream()
    .mapMultiToInt((item, emit) -> {
        if (item.quantity() > 0) {
            emit.accept(item.quantity());
        }
    })
    .toArray();
```

If you use `mapMulti` to emit `Integer` objects, the output type is `Stream<Integer>`:

```java
List<Integer> quantities = items.stream()
    .<Integer>mapMulti((item, emit) -> {
        if (item.quantity() > 0) {
            emit.accept(item.quantity());
        }
    })
    .toList();
```

For integer data that needs further calculation, `mapMultiToInt` usually expresses the intent better because it keeps results in a primitive stream.

## 8. Comparing with flatMapToInt

`flatMapToInt` fits when the mapper naturally returns an `IntStream` for each source element. For example, turning each code string into a Stream of digits:

```java
import java.util.List;

List<String> codes = List.of("A12", "B305", "X9");

int[] digits = codes.stream()
    .flatMapToInt(code ->
        code.chars()
            .filter(Character::isDigit)
            .map(character -> Character.digit(character, 10))
    )
    .toArray();
```

The same rule can be written using `mapMultiToInt`:

Continuing with the `codes` list declared in the example above:

```java
int[] digits = codes.stream()
    .mapMultiToInt((code, emit) -> {
        for (int index = 0; index < code.length(); index++) {
            char character = code.charAt(index);

            if (Character.isDigit(character)) {
                emit.accept(Character.digit(character, 10));
            }
        }
    })
    .toArray();
```

Choose `flatMapToInt` when the transformation naturally creates an `IntStream` and you want to compose operations on the nested Stream. Choose `mapMultiToInt` when number-emitting logic is clearly expressed with loops or multiple conditional branches.

`mapMultiToInt` works best when each source element emits a small number of results. If an element can produce very many values, consider `flatMapToInt` with a nested `IntStream` to model that data source.

Do not assume `mapMultiToInt` is always faster than `flatMapToInt`. Performance depends on data, the number of emitted values, mapper logic, the JDK, and subsequent operations. Measure with a realistic workload if performance requires optimization.

## 9. Why Use IntConsumer Instead of Consumer<Integer>?

`Consumer<Integer>` accepts an `Integer` object, whereas `IntConsumer` accepts a primitive `int` value directly.

| Aspect | `Consumer<Integer>` | `IntConsumer` |
|---|---|---|
| Accepted type | `Integer` | `int` |
| Emitted value | Wrapper object | Primitive |
| Potential boxing | Yes, when converting `int` to `Integer` | No boxing needed at the receiving parameter |
| Corresponding Stream | `Stream<Integer>` | `IntStream` |

Example using `Consumer<Integer>`:

```java
import java.util.List;
import java.util.stream.Stream;

List<String> codes = List.of("A12", "B305");

Stream<Integer> boxed = codes.stream()
    .<Integer>mapMulti((code, emit) -> {
        emit.accept(code.length());
    });
```

Example using `IntConsumer`:

```java
import java.util.List;
import java.util.stream.IntStream;

List<String> codes = List.of("A12", "B305");

IntStream primitive = codes.stream()
    .mapMultiToInt((code, emit) -> {
        emit.accept(code.length());
    });
```

In the second version, `code.length()` returns `int` and is passed directly to `IntConsumer`. There is no need to create an `Integer` for each result to pass through the Stream.

Primitive specialization can reduce boxing and unboxing in numeric pipelines. However, if the input data or final API requires objects, conversions may still occur at those boundaries. Choose the Stream type that fits the subsequent processing.

## 10. Converting from IntStream to Objects When Needed

Sometimes you need to compute with primitives first and then convert results into objects for another API. You can use `boxed()` or `mapToObj`:

```java
import java.util.List;

List<String> codes = List.of("A12", "B305");

List<String> labels = codes.stream()
    .mapMultiToInt((code, emit) -> {
        for (int index = 0; index < code.length(); index++) {
            char character = code.charAt(index);

            if (Character.isDigit(character)) {
                emit.accept(Character.digit(character, 10));
            }
        }
    })
    .mapToObj(number -> "digit=" + number)
    .toList();
```

Result:

```text
[digit=1, digit=2, digit=3, digit=0, digit=5]
```

`mapToObj` turns each integer into a String object. If you only need to collect the numbers into a `List<Integer>`, you can use `boxed()` followed by `toList()`. Convert to objects only when the next step actually requires a reference type.

## 11. Related Primitive Variants

The Stream API also has two specialized methods following the same model:

- `mapMultiToLong` emits `long` values via `LongConsumer` and returns `LongStream`.
- `mapMultiToDouble` emits `double` values via `DoubleConsumer` and returns `DoubleStream`.

Choose the method according to the primitive type of the results. For example, identifiers or counts may need `long` when the value range exceeds `int` limits; measurement data may need `double`.

Do not convert data to `int` just to use `mapMultiToInt` if the conversion could lose important data or cause overflow.

## 12. Lazy Evaluation and Usage Notes

`mapMultiToInt` is an intermediate operation. The mapper only runs when a terminal operation consumes the pipeline, such as `sum()`, `toArray()`, `count()`, or `summaryStatistics()`.

If the terminal operation can short-circuit, the pipeline may not process every source element. Do not use the mapper to perform side effects that must occur exactly once for each element.

With parallel Streams, mappers for different source elements may run concurrently. Keep number emission independent per element, and do not update a shared array or mutable collection from the mapper. Call `emit.accept` immediately inside the callback; do not store the `IntConsumer` to call after the mapper finishes or from an asynchronous task.

## 13. Common Mistakes

**Using Consumer<Integer> when IntConsumer is expected.** `mapMultiToInt` requires `IntConsumer`. Call `emit.accept(intValue)` with a primitive value.

**Thinking the mapper must return an int.** The mapper is a `BiConsumer` and returns no result. Every number must be sent via `emit.accept`.

**Calling accept only once even when multiple numbers must be emitted.** One source element can call `accept` multiple times. Place the calls inside loops or corresponding branches.

**Using mapMultiToInt for a simple one-to-one transformation.** If each element always produces exactly one integer, `mapToInt` is usually shorter and easier to understand.

**Using mapMultiToInt when the mapper naturally creates an IntStream.** If you already have a suitable nested Stream, `flatMapToInt` may express the intent more clearly.

**Boxing early and then unboxing again.** Avoid converting to `Stream<Integer>` if the downstream pipeline only needs arithmetic operations on `IntStream`.

**Assuming mapMultiToInt is always faster than flatMapToInt.** Measure on realistic data and environment when optimization is needed.

## 14. Key Takeaways

- `mapMultiToInt` takes a mapper of type `BiConsumer<? super T, ? super IntConsumer>`.
- `IntConsumer.accept(int)` emits an integer into the `IntStream`.
- Do not call `accept` so a source element produces no results; call it multiple times to emit multiple numbers.
- Use `mapMultiToInt` when emitting numbers with loops or multiple branches is natural.
- Use `mapToInt` for one-to-one transformations; use `flatMapToInt` when the mapper naturally produces an `IntStream`.
- `IntStream` supports operations like `sum`, `average`, `min`, `max`, and `summaryStatistics`.
- `IntConsumer` lets you emit `int` without boxing each value into `Integer` at the output.
- `mapMultiToLong` and `mapMultiToDouble` are the corresponding variants for other primitive types.

When results need to be integers and each source element can emit zero, one, or many values, `mapMultiToInt` combined with `IntConsumer` creates a clear pipeline that leverages `IntStream` operations and reduces unnecessary boxing.
