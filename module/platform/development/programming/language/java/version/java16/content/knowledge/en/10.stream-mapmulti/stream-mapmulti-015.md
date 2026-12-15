# DoubleStream.mapMulti and DoubleMapMultiConsumer

`DoubleStream.mapMulti` is a Stream method specialized for the primitive `double` type. For each source value, the mapper can emit zero, one, or many `double` values into the resulting Stream through a `DoubleConsumer`. This method fits when you need to expand a measurement into multiple floating-point quantities, iterate over a group of values, or emit results using loops and conditions.

Distinguish `DoubleStream.mapMulti` from `Stream<T>.mapMultiToDouble`. Both create a `DoubleStream`, but the first takes input that is already `double`; the second takes source elements that are objects of type `T` and emits `double` values.

## 1. What Is DoubleStream.mapMulti?

`DoubleStream.mapMulti` was added in Java 16. It is an intermediate operation that replaces each source `double` element with zero, one, or many output `double` elements.

Method signature:

```java
DoubleStream mapMulti(DoubleMapMultiConsumer mapper)
```

`DoubleMapMultiConsumer` is a functional interface in the `java.util.stream` package. Its abstract method has the form:

```java
void accept(double value, DoubleConsumer downstream)
```

Where:

- `value` is the current `double` value from the source Stream.
- `downstream` is a `DoubleConsumer` used to emit the resulting `double` values.
- Each call to `downstream.accept(result)` produces one element in the resulting `DoubleStream`.
- The mapper returns no value; it emits results via the Consumer.

You can read this signature as a rule: accept a floating-point number and use the Consumer to emit the corresponding floating-point numbers.

## 2. Roles of DoubleMapMultiConsumer and DoubleConsumer

The two interfaces are related but perform two different roles:

| Component | Package | Role |
|---|---|---|
| `DoubleMapMultiConsumer` | `java.util.stream` | Mapper receiving a source `double` and a result-emitting Consumer |
| `DoubleConsumer` | `java.util.function` | Receives one output `double` value via `accept(double)` |

A corresponding lambda has the form:

```java
(value, downstream) -> {
    downstream.accept(value);
}
```

The first parameter is the source data. The second parameter is the result-emitting channel. The name `downstream` is just a variable name; you can name it `emit`, `output`, or `consumer`.

Because both input and output are `double`, `DoubleStream.mapMulti` has no generic type parameter `R` like `Stream<T>.mapMulti`. Therefore, no type witness such as `.<Double>mapMulti` is needed when calling this method.

## 3. Emitting Zero, One, or Many double Values

The number of `accept` calls determines how many output elements a source element contributes:

| How the mapper handles it | Result |
|---|---|
| Do not call `downstream.accept` | Emit no elements |
| Call `downstream.accept` once | Emit one element |
| Call `downstream.accept` multiple times | Emit multiple elements |

For example, emitting only positive values:

```java
import java.util.stream.DoubleStream;

double[] positives = DoubleStream.of(-2.5, 0.0, 1.25, 4.5, -0.75)
    .mapMulti((value, emit) -> {
        if (value > 0.0) {
            emit.accept(value);
        }
    })
    .toArray();
```

Result:

```text
[1.25, 4.5]
```

Negative values and zero do not call `emit.accept`, so they do not appear in the result. This example illustrates emitting zero or one value from each source element.

If the sole goal is keeping positive values, `filter` usually expresses intent more clearly:

```java
import java.util.stream.DoubleStream;

double[] positives = DoubleStream.of(-2.5, 0.0, 1.25, 4.5, -0.75)
    .filter(value -> value > 0.0)
    .toArray();
```

## 4. A Single Source Value Emitting Multiple double Values

`DoubleStream.mapMulti` is useful when each source value needs to be expanded into a group of floating-point numbers. For example, for each positive value, emit the original value and half of it:

```java
import java.util.stream.DoubleStream;

double[] expanded = DoubleStream.of(8.0, 5.0, 2.0)
    .mapMulti((value, emit) -> {
        if (value > 0.0) {
            emit.accept(value);
            emit.accept(value / 2.0);
        }
    })
    .toArray();
```

Result:

```text
[8.0, 4.0, 5.0, 2.5, 2.0, 1.0]
```

Each source value emits two results in the exact order `emit.accept` is called. If the source value is non-positive, the mapper emits no elements.

This is a natural one-to-many processing pattern: the mapper calls the Consumer directly instead of creating a nested `DoubleStream` for each source element.

## 5. Emitting Results Based on Multiple Conditions

A source value can produce different results depending on conditions. For example, for each valid measurement, emit the Celsius value and the corresponding Fahrenheit value:

```java
import java.util.stream.DoubleStream;

double[] converted = DoubleStream.of(0.0, 20.0, 37.0, -300.0)
    .mapMulti((celsius, emit) -> {
        if (celsius >= -273.15) {
            emit.accept(celsius);

            double fahrenheit = celsius * 9.0 / 5.0 + 32.0;
            emit.accept(fahrenheit);
        }
    })
    .toArray();
```

The branch emits results in order: Celsius then Fahrenheit. The value `-300.0` is below absolute zero in the Celsius temperature model, so it produces no results.

In real applications, clearly define units and rounding rules according to business requirements. This example illustrates how a single source element can emit multiple distinct values, not a temperature formatting rule for every system.

## 6. Example: Extracting Multiple Quantities from One Record

A measurement record can contain multiple floating-point quantities. The mapper can check each field and emit valid values:

```java
import java.util.List;

record SensorReading(
    String sensorId,
    double temperature,
    double pressure,
    double humidity
) {}

List<SensorReading> readings = List.of(
    new SensorReading("S-01", 25.5, 1.02, 65.0),
    new SensorReading("S-02", 82.0, 1.15, 72.5),
    new SensorReading("S-03", 28.0, Double.NaN, 88.0)
);

double[] validMeasurements = readings.stream()
    .mapMultiToDouble((reading, emit) -> {
        if (Double.isFinite(reading.temperature())) {
            emit.accept(reading.temperature());
        }

        if (Double.isFinite(reading.pressure())) {
            emit.accept(reading.pressure());
        }

        if (Double.isFinite(reading.humidity())) {
            emit.accept(reading.humidity());
        }
    })
    .toArray();
```

Each sensor can emit up to three values. The `NaN` pressure value for sensor `S-03` is skipped; the remaining finite values are emitted in the order of the fields in the mapper.

This example uses `Stream<SensorReading>.mapMultiToDouble` because the source consists of `SensorReading` objects, while the output consists of primitive `double` values. If the source is already a `DoubleStream`, use `DoubleStream.mapMulti`.

## 7. Flattening Lists of double Values

An object can contain a list of measurements. We can flatten the nested lists into a single `DoubleStream`:

```java
import java.util.List;

record SensorGroup(String name, List<Double> readings) {}

List<SensorGroup> groups = List.of(
    new SensorGroup("north", List.of(21.5, 22.0)),
    new SensorGroup("south", List.of(25.25, 24.75)),
    new SensorGroup("empty", List.of())
);

double[] allReadings = groups.stream()
    .mapMultiToDouble((group, emit) -> {
        for (Double reading : group.readings()) {
            if (reading != null && Double.isFinite(reading)) {
                emit.accept(reading);
            }
        }
    })
    .toArray();
```

Result:

```text
[21.5, 22.0, 25.25, 24.75]
```

The loop iterates over the values in each group and emits finite values. The empty group emits no elements. Because the collection contains `Double`, the example checks for null before calling `emit.accept`; the `Double` value is unboxed to `double` when passed to `DoubleConsumer`.

If each source element is already a nested `DoubleStream`, `flatMap` may express it more naturally. `mapMulti` fits when iterating over a child collection with a loop or when there are clear emission conditions.

## 8. DoubleStream Operations

`DoubleStream.mapMulti` returns a `DoubleStream`, so specialized operations for `double` can be used directly:

| Operation | Purpose |
|---|---|
| `sum()` | Computes sum and returns `double` |
| `average()` | Computes average and returns `OptionalDouble` |
| `min()` / `max()` | Finds minimum/maximum value and returns `OptionalDouble` |
| `count()` | Counts elements |
| `summaryStatistics()` | Collects count, sum, min, max, and average |
| `toArray()` | Collects results into `double[]` |
| `boxed()` | Converts to `Stream<Double>` when downstream APIs require objects |

Example gathering statistics on temperature values:

```java
import java.util.DoubleSummaryStatistics;
import java.util.stream.DoubleStream;

DoubleSummaryStatistics statistics = DoubleStream.of(24.5, 28.0, 26.5)
    .summaryStatistics();
```

With the data above:

- `count`: 3.
- `sum`: 79.0.
- `min`: 24.5.
- `max`: 28.0.
- `average`: approximately 26.33.

If the Stream is empty, `sum()` returns `0.0`, while `average()`, `min()`, and `max()` return `OptionalDouble.empty()`. Handle the no-data case if business logic needs to distinguish "no measurements" from a zero average.

You can use `summaryStatistics()` right after `mapMulti` to gather statistics on the emitted values:

```java
import java.util.DoubleSummaryStatistics;
import java.util.stream.DoubleStream;

DoubleSummaryStatistics statistics = DoubleStream.of(1.5, 2.5, 3.5)
    .mapMulti((value, emit) -> {
        emit.accept(value);
        emit.accept(value * 2.0);
    })
    .summaryStatistics();
```

Each source value emits two numbers, and `DoubleSummaryStatistics` collects the summary metrics in a single pass.

## 9. Characteristics of double and Rounding Error

`double` is a 64-bit floating-point type following the IEEE 754 standard. Many decimal numbers cannot be represented exactly in binary form, so arithmetic can introduce rounding errors.

Example:

```java
double total = 0.1 + 0.2;
System.out.println(total);
```

The output is typically displayed close to:

```text
0.30000000000000004
```

Therefore:

- Do not compare two computed `double` values using `==` if business logic requires checking approximate equality.
- You can compare the absolute difference against a suitable threshold when the problem allows.
- Do not assume changing the addition order of floating-point numbers will always produce the exact same bit-for-bit result.
- For currency or data requiring exact decimal precision, prefer `BigDecimal` and appropriate scale/rounding rules.

Example checking whether two values are approximately equal:

```java
double actual = 0.1 + 0.2;
double expected = 0.3;
double tolerance = 1e-9;

boolean closeEnough = Math.abs(actual - expected) < tolerance;
```

The `tolerance` threshold must be chosen based on the unit and precision of the problem; no single value fits every data domain.

If exact decimal arithmetic is required, keep data as `BigDecimal` from the moment inputs are read:

```java
import java.math.BigDecimal;

BigDecimal total = new BigDecimal("0.10")
    .add(new BigDecimal("0.20"));
```

The result is `0.30`. Avoid constructing `BigDecimal` from a `double` calculation that already has rounding error if the goal is to keep exact original decimal numbers.

## 10. Handling NaN and Infinity

The `double` type can hold special values:

- `Double.NaN`: not-a-number result, for example from an invalid operation.
- `Double.POSITIVE_INFINITY`: positive infinity.
- `Double.NEGATIVE_INFINITY`: negative infinity.

If business logic accepts only finite values, use `Double.isFinite(value)` before emitting. This method returns `false` for NaN and both infinity values.

```java
import java.util.stream.DoubleStream;

double[] finiteValues = DoubleStream.of(
        12.5,
        Double.NaN,
        Double.POSITIVE_INFINITY,
        -3.75
    )
    .mapMulti((value, emit) -> {
        if (Double.isFinite(value)) {
            emit.accept(value);
        }
    })
    .toArray();
```

Result:

```text
[12.5, -3.75]
```

If NaN or infinity has business meaning, do not discard them automatically. Clearly define how these values are handled before computing statistics. NaN might indicate an invalid measurement; infinity might indicate overflow or a special state that needs to be recorded.

## 11. Comparing DoubleStream.mapMulti with map, filter, and flatMap

These operations have different output shapes:

| Operation | Result from one source element | Purpose |
|---|---|---|
| `map` | Exactly one `double` | Convert one number into another |
| `filter` | Zero or one `double` | Keep or discard the current number |
| `flatMap` | Zero, one, or many `double` | Convert into a nested `DoubleStream` and flatten |
| `mapMulti` | Zero, one, or many `double` | Emit numbers directly via `DoubleConsumer` |

Use `map` when each value always produces exactly one value:

```java
import java.util.stream.DoubleStream;

double[] doubled = DoubleStream.of(1.5, 2.0, 3.25)
    .map(value -> value * 2.0)
    .toArray();
```

Use `filter` when only keeping values that satisfy a condition:

```java
import java.util.stream.DoubleStream;

double[] positive = DoubleStream.of(-1.5, 0.0, 2.5, 4.0)
    .filter(value -> value > 0.0)
    .toArray();
```

Use `flatMap` when the transformation naturally returns a nested `DoubleStream`:

```java
import java.util.stream.DoubleStream;

double[] expanded = DoubleStream.of(2.0, 3.0)
    .flatMap(value -> DoubleStream.of(value, value / 2.0))
    .toArray();
```

The same result can be written with `mapMulti`:

```java
import java.util.stream.DoubleStream;

double[] expanded = DoubleStream.of(2.0, 3.0)
    .mapMulti((value, emit) -> {
        emit.accept(value);
        emit.accept(value / 2.0);
    })
    .toArray();
```

Choose `flatMap` when a nested Stream is the natural representation and you want to compose Stream operations on each group. Choose `mapMulti` when loops or conditional branches describe the emission logic more directly and readably.

Do not assume `mapMulti` is always faster than `flatMap`. Performance depends on output count, mapper logic, JDK version, and subsequent operations. Choose the clear expression; optimize based on representative measurements only when there is a specific performance requirement.

## 12. Distinguishing DoubleStream.mapMulti and Stream.mapMultiToDouble

Both methods can produce a `DoubleStream`, but they are used when source data types differ:

| Method | Source type | Mapper receives | Result type |
|---|---|---|---|
| `DoubleStream.mapMulti` | `DoubleStream` | `double` and `DoubleConsumer` | `DoubleStream` |
| `Stream<T>.mapMultiToDouble` | `Stream<T>` | `T` and `DoubleConsumer` | `DoubleStream` |

Example using `DoubleStream.mapMulti` when the source already consists of floating-point numbers:

```java
import java.util.stream.DoubleStream;

double[] expanded = DoubleStream.of(10.0, 20.0)
    .mapMulti((value, emit) -> {
        emit.accept(value);
        emit.accept(value + 0.5);
    })
    .toArray();
```

Example using `Stream<T>.mapMultiToDouble` when the source consists of objects:

```java
import java.util.List;

record Product(String sku, double price, double discountRate) {}

List<Product> products = List.of(
    new Product("A-01", 100.0, 0.10),
    new Product("B-02", 80.0, 0.05)
);

double[] prices = products.stream()
    .mapMultiToDouble((product, emit) -> {
        emit.accept(product.price());
        emit.accept(product.price() * (1.0 - product.discountRate()));
    })
    .toArray();
```

In the first example, source elements are already `double`, so `DoubleStream.mapMulti` is used. In the second example, source elements are `Product`, so `Stream<Product>.mapMultiToDouble` is used to emit `double` values. Both can continue with `sum()`, `average()`, `toArray()`, or other floating-point operations.

## 13. DoubleStream and Primitive Specialization

`DoubleStream` works directly with the primitive `double` type. In `DoubleStream.mapMulti`, the output Consumer is `DoubleConsumer`, so calls to `accept(double)` do not need to box each value into `Double`.

Comparison:

| Processing style | Consumer | Stream type |
|---|---|---|
| `Stream<Double>.mapMulti` | `Consumer<Double>` | `Stream<Double>` |
| `DoubleStream.mapMulti` | `DoubleConsumer` | `DoubleStream` |

Example using a wrapper Stream:

```java
import java.util.List;

List<Double> values = List.of(1.5, 2.5, 3.5);

List<Double> expanded = values.stream()
    .<Double>mapMulti((number, emit) -> {
        emit.accept(number);
        emit.accept(number * 2.0);
    })
    .toList();
```

Example using a primitive stream:

```java
import java.util.stream.DoubleStream;

double[] expanded = DoubleStream.of(1.5, 2.5, 3.5)
    .mapMulti((number, emit) -> {
        emit.accept(number);
        emit.accept(number * 2.0);
    })
    .toArray();
```

Primitive specialization can avoid boxing while emitting and processing output values. However, if data starts from `List<Double>`, creating a `DoubleStream` may require unboxing; if the final result requires `List<Double>`, `boxed()` will create wrappers. Consider the entire pipeline rather than just a single operation.

## 14. Converting from DoubleStream to Objects When Needed

If arithmetic operations are complete and the next step requires objects, you can use `mapToObj` or `boxed()`.

Example creating labels for each value:

```java
import java.util.stream.DoubleStream;

String[] labels = DoubleStream.of(21.5, 24.0)
    .mapMulti((value, emit) -> {
        emit.accept(value);
        emit.accept(value + 0.5);
    })
    .mapToObj(value -> "reading=" + value)
    .toArray(String[]::new);
```

If you only need a list of `Double`, use `boxed()`:

```java
import java.util.List;
import java.util.stream.DoubleStream;

List<Double> boxedValues = DoubleStream.of(1.5, 2.5, 3.5)
    .mapMulti((value, emit) -> {
        emit.accept(value);
        emit.accept(value * 2.0);
    })
    .boxed()
    .toList();
```

Convert to objects only when reference types are needed by the next API or data model. If the pipeline only performs arithmetic calculations, keeping `DoubleStream` avoids unnecessary boxing.

## 15. Emission Order and Parallel Streams

Within a single mapper execution, `emit.accept` calls run in program order. For a Stream with encounter order, results are combined in the order of source elements and the order of Consumer calls within each mapper.

Example:

```java
import java.util.stream.DoubleStream;

double[] values = DoubleStream.of(1.0, 2.0)
    .mapMulti((number, emit) -> {
        emit.accept(number);
        emit.accept(number + 10.0);
    })
    .toArray();
```

The result is `[1.0, 11.0, 2.0, 12.0]`.

When using a parallel Stream, mappers for different source elements may run concurrently. If the source has an encounter order, order-preserving operations like `toArray()` still collect results in encounter order. However, do not rely on when mappers start or finish to perform side effects in business order.

Avoid updating a shared array or mutable collection inside the mapper. Emit numbers via `DoubleConsumer` and let the pipeline or terminal operation gather the results. If the terminal operation is `forEach` on a parallel Stream, the action may be called in arbitrary order; use `forEachOrdered` if the final action needs to run in encounter order.

With floating-point addition, addition order can affect rounding error. When switching a pipeline to parallel, do not assume the sum always has the exact same bit-for-bit result as sequential execution.

## 16. Lazy Evaluation and Consumer Usage Scope

`DoubleStream.mapMulti` is an intermediate operation. The mapper executes only when a terminal operation consumes the pipeline, such as `sum()`, `average()`, `toArray()`, or `summaryStatistics()`.

A terminal operation may short-circuit, such as `findFirst()` or `anyMatch(...)`. However, do not assume a short-circuiting operation will interrupt a multi-value-emitting loop mid-invocation inside the current mapper call. The mapper calls the Consumer synchronously; keep the number of emitted results per element reasonable.

The Consumer is passed into the mapper to emit results during the current invocation. Call `accept` immediately inside the callback; do not store the `DoubleConsumer` to call after the mapper finishes or pass it to an asynchronous task.

If an element can emit a very large or unbounded number of values, a nested `DoubleStream` via `flatMap` usually models that data source better. Do not rely on a downstream `limit()` to guarantee that a loop inside the mapper stops automatically after a fixed number of emissions.

## 17. Common Mistakes

**Confusing DoubleMapMultiConsumer with DoubleConsumer.** `DoubleMapMultiConsumer` is the mapper taking two parameters; `DoubleConsumer` is the Consumer receiving each output `double` value.

**Thinking the mapper must return double.** The mapper is a callback returning no value. Call `downstream.accept(value)` to emit numbers.

**Using a type witness like on a generic Stream.** `DoubleStream.mapMulti` has no type parameter `R`, so do not write `.<Double>mapMulti`. Both input and output types are `double`.

**Using mapMulti when only filtering is needed.** If you only keep or discard the current value, `filter` is usually shorter and easier to read.

**Using mapMulti when each element produces exactly one number.** If each input always produces one output, `map` usually expresses it more clearly.

**Assuming double represents every decimal number exactly.** The `double` type has binary rounding error; use `BigDecimal` when decimal precision is required by business rules.

**Ignoring NaN or infinity without defining rules.** Decide whether special values are valid data, should be discarded, or need separate handling.

**Boxing early and then unboxing again.** Avoid converting to `Stream<Double>` if subsequent steps only need operations on `DoubleStream`.

**Assuming mapMulti is always faster than flatMap.** Choose based on suitable expression and benchmark on realistic data when optimization is needed.

**Keeping the Consumer to call after the callback.** Emit results immediately during the mapper execution and do not use the Consumer as an asynchronous callback.

## 18. Key Takeaways

- `DoubleStream.mapMulti` accepts `DoubleMapMultiConsumer` and returns `DoubleStream`.
- `DoubleMapMultiConsumer.accept(double, DoubleConsumer)` receives the source value along with the Consumer that emits output values.
- Each call to `DoubleConsumer.accept(double)` produces one element; do not call it to emit zero elements; call it multiple times to emit multiple numbers.
- Use `DoubleStream.mapMulti` when the source is already `double` and the expansion logic uses loops or conditional branches.
- Use `Stream<T>.mapMultiToDouble` when the source consists of objects but the output is one or more `double` values.
- Use `map` for one-to-one relationships, `filter` for filtering, and `flatMap` when the mapper naturally creates a nested `DoubleStream`.
- `DoubleStream` keeps primitive values and supports specialized arithmetic operations.
- Pay attention to floating-point rounding error, NaN, infinity, lazy evaluation, encounter order, and thread safety in parallel execution.
- Use `BigDecimal` when exact decimal numbers are required; use `boxed()` or `mapToObj` when the next step requires objects.

When both input and output are floating-point numbers, `DoubleStream.mapMulti` together with `DoubleMapMultiConsumer` provides a way to emit zero, one, or many values directly within a primitive Stream pipeline, keeping data-expansion logic clear without creating a nested Stream for every element.
