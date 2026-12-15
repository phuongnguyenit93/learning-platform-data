# mapMultiToDouble and DoubleConsumer for Floating-Point Results

`Stream.mapMultiToDouble` is a specialized variant of `mapMulti` when output values have the primitive `double` type. The mapper receives the source element along with a `DoubleConsumer`; each call to `accept(double)` emits a value into the resulting `DoubleStream`. A single source element can emit zero, one, or many floating-point values.

This method is useful when you need to extract a few numeric quantities from each object, iterate over a group of measurements, emit normalized values, or select metrics that satisfy conditions. Because the result is a `DoubleStream`, the pipeline can continue with specialized arithmetic operations without boxing each value into `Double`.

## 1. What Is mapMultiToDouble?

`mapMultiToDouble` is a method on `Stream<T>`, added in Java 16. The method takes a mapper of type `BiConsumer` and returns a `DoubleStream`.

General signature:

```java
DoubleStream mapMultiToDouble(
    BiConsumer<? super T, ? super DoubleConsumer> mapper
)
```

Components:

- `T` is the element type of the source Stream.
- The mapper receives the source element of type `T` as its first parameter.
- The second parameter is a `DoubleConsumer`, used to emit `double` values.
- Each call to `accept(double)` produces one element in the resulting `DoubleStream`.
- The mapper does not return `double` directly; it emits each value through the Consumer.

Skeleton example:

```java
import java.util.stream.DoubleStream;
import java.util.stream.Stream;

Stream<String> source = Stream.of("sensor-A", "sensor-B");

DoubleStream result = source.mapMultiToDouble((sensor, emit) -> {
    emit.accept(21.5);
    emit.accept(22.75);
});
```

Each source element emits two `double` values. If the mapper does not call `emit.accept`, the current source element contributes no values to the result.

## 2. DoubleConsumer and the accept(double) Method

`DoubleConsumer` is a functional interface in `java.util.function`, representing an action that accepts a primitive `double` value.

```java
@FunctionalInterface
public interface DoubleConsumer {
    void accept(double value);
}
```

In the mapper of `mapMultiToDouble`, the second parameter has type `DoubleConsumer`. We usually name it `emit`, `output`, or `consumer`:

```java
import java.util.List;

List<String> measurements = List.of("morning", "afternoon");

double[] values = measurements.stream()
    .mapMultiToDouble((period, emit) -> {
        emit.accept(period.length() * 1.5);
    })
    .toArray();
```

The expression `period.length() * 1.5` has type `double` and is passed directly into `DoubleConsumer.accept`. There is no need to create a `Double` object to emit the value.

You can call `accept` multiple times within the same mapper execution:

```java
import java.util.List;

List<String> measurements = List.of("morning", "afternoon");

double[] values = measurements.stream()
    .mapMultiToDouble((period, emit) -> {
        emit.accept(period.length());
        emit.accept(period.length() / 2.0);
    })
    .toArray();
```

Each source element emits two floating-point numbers. The results are collected into a `double[]` array.

## 3. Emitting Zero, One, or Many double Values

The number of `accept` calls determines how many output elements each source element contributes:

| How the mapper handles it | Number of output elements |
|---|---:|
| Do not call `emit.accept` | 0 |
| Call `emit.accept` once | 1 |
| Call `emit.accept` multiple times | Multiple |

For example, each measurement can provide temperature and humidity. We emit only values that are valid under business rules:

```java
import java.util.List;

record ClimateSample(String station, double temperature, double humidity) {}

List<ClimateSample> samples = List.of(
    new ClimateSample("HCM-01", 31.5, 72.0),
    new ClimateSample("HCM-02", 34.0, -1.0),
    new ClimateSample("HCM-03", 28.5, 81.0)
);

double[] validReadings = samples.stream()
    .mapMultiToDouble((sample, emit) -> {
        if (Double.isFinite(sample.temperature())) {
            emit.accept(sample.temperature());
        }

        if (Double.isFinite(sample.humidity())
                && sample.humidity() >= 0.0
                && sample.humidity() <= 100.0) {
            emit.accept(sample.humidity());
        }
    })
    .toArray();
```

Result:

```text
[31.5, 72.0, 34.0, 28.5, 81.0]
```

Sample `HCM-02` does not emit humidity because the value is outside the valid range. The remaining samples emit both quantities. This example illustrates how one source element can emit one or more values depending on conditions.

If you only need to keep or discard an already existing floating-point value, `filter` usually expresses intent more clearly. `mapMultiToDouble` fits when one source element can produce multiple floating-point numbers or needs to traverse child data to emit them.

## 4. Example: Emitting Multiple Metrics from One Object

A device reading can have multiple quantities that need to enter the same statistical calculation. The mapper can check each field and emit valid values:

```java
import java.util.List;

record DeviceReading(
    String deviceId,
    double voltage,
    double current,
    double temperature
) {}

List<DeviceReading> readings = List.of(
    new DeviceReading("D-01", 12.4, 1.8, 35.0),
    new DeviceReading("D-02", 0.0, 2.1, 82.5),
    new DeviceReading("D-03", 11.9, 0.0, 29.5)
);

double[] metrics = readings.stream()
    .mapMultiToDouble((reading, emit) -> {
        if (reading.voltage() > 0.0) {
            emit.accept(reading.voltage());
        }

        if (reading.current() > 0.0) {
            emit.accept(reading.current());
        }

        if (reading.temperature() > 0.0) {
            emit.accept(reading.temperature());
        }
    })
    .toArray();
```

Each device can emit up to three values. Fields that do not satisfy the condition are skipped; the order of values in the result follows the order of `emit.accept` calls in the mapper and the order of source elements when the Stream has an encounter order.

Note that the example combining quantities with different units into one `DoubleStream` is solely to illustrate the multi-value emission mechanism. In real business logic, you should not compute a combined average across volts, amperes, and degrees Celsius because they do not share the same meaning or unit. Separate pipelines by quantity type when meaningful statistics are required.

## 5. Flattening Lists of double Values

An object can contain a list of `Double` measurements. We can flatten the nested lists into a single `DoubleStream`:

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

If the source data is already a `DoubleStream` per group, `flatMapToDouble` may express it more naturally. `mapMultiToDouble` fits when iterating over a child collection with a loop or when there are clear emission conditions.

## 6. DoubleStream Operations

`mapMultiToDouble` returns a `DoubleStream`, so specialized operations for `double` can be used directly:

| Operation | Purpose |
|---|---|
| `sum()` | Computes the sum and returns `double` |
| `average()` | Computes the average and returns `OptionalDouble` |
| `min()` / `max()` | Finds minimum/maximum value and returns `OptionalDouble` |
| `count()` | Counts elements |
| `summaryStatistics()` | Collects count, sum, min, max, and average |
| `toArray()` | Collects results into `double[]` |
| `boxed()` | Converts to `Stream<Double>` when downstream APIs require objects |

Example summing and gathering statistics on temperature readings:

```java
import java.util.DoubleSummaryStatistics;
import java.util.List;

record TemperatureSample(String station, double temperature) {}

List<TemperatureSample> temperatures = List.of(
    new TemperatureSample("A", 24.5),
    new TemperatureSample("B", 28.0),
    new TemperatureSample("C", 26.5)
);

DoubleSummaryStatistics statistics = temperatures.stream()
    .mapMultiToDouble((sample, emit) -> {
        if (Double.isFinite(sample.temperature())) {
            emit.accept(sample.temperature());
        }
    })
    .summaryStatistics();
```

With the data above:

- `count`: 3.
- `sum`: 79.0.
- `min`: 24.5.
- `max`: 28.0.
- `average`: approximately 26.33.

If the Stream is empty, `sum()` returns `0.0`, while `average()`, `min()`, and `max()` return `OptionalDouble.empty()`. Handle the no-data case if business logic needs to distinguish "no measurements" from a zero average.

## 7. Paying Attention to double Floating-Point Characteristics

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
- Do not assume that changing the addition order of floating-point numbers still yields the exact same bit-for-bit result.
- When exact decimal precision is needed, such as currency, use `BigDecimal` with appropriate scale and rounding rules.

For example, creating `BigDecimal` from decimal strings to preserve exact input values:

```java
import java.math.BigDecimal;

BigDecimal total = new BigDecimal("0.10")
    .add(new BigDecimal("0.20"));
```

The result is `0.30`. Avoid constructing `BigDecimal` from a `double` calculation that already has rounding error if the goal is to keep exact original decimal numbers.

Example checking whether two values are approximately equal:

```java
double actual = 0.1 + 0.2;
double expected = 0.3;
double tolerance = 1e-9;

boolean closeEnough = Math.abs(actual - expected) < tolerance;
```

The `tolerance` threshold must be chosen based on the unit and required precision of the problem; no single value fits every data domain.

## 8. Handling NaN and Infinity

The `double` type can hold special values:

- `Double.NaN`: not-a-number result, for example from certain invalid operations.
- `Double.POSITIVE_INFINITY`: positive infinity.
- `Double.NEGATIVE_INFINITY`: negative infinity.

If business logic accepts only finite values, use `Double.isFinite(value)` before emitting. This method returns `false` for NaN and both infinity values.

```java
import java.util.List;

List<Double> rawValues = List.of(
    12.5,
    Double.NaN,
    Double.POSITIVE_INFINITY,
    -3.75
);

double[] finiteValues = rawValues.stream()
    .mapMultiToDouble((value, emit) -> {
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

If NaN or infinity has business meaning, do not discard them automatically. Clearly define how these values are handled before computing statistics. For instance, NaN might indicate an invalid measurement; infinity might indicate overflow or a special state that needs to be recorded.

## 9. Comparing mapMultiToDouble, mapMulti, and mapToDouble

These methods have different output shapes:

| Method | Mapper emits/returns | Resulting Stream type |
|---|---|---|
| `mapMulti` | `Consumer<R>` accepting object of type `R` | `Stream<R>` |
| `mapMultiToDouble` | `DoubleConsumer` accepting `double` | `DoubleStream` |
| `mapToDouble` | Mapper returns exactly one `double` | `DoubleStream` |

Use `mapToDouble` when each source element always produces exactly one floating-point number:

Continuing with `TemperatureSample` and the `temperatures` list declared in section 6:

```java
double[] values = temperatures.stream()
    .mapToDouble(TemperatureSample::temperature)
    .toArray();
```

Use `mapMultiToDouble` when a source element can emit zero or many floating-point numbers:

```java
double[] validValues = temperatures.stream()
    .mapMultiToDouble((sample, emit) -> {
        if (Double.isFinite(sample.temperature())
                && sample.temperature() >= 0.0) {
            emit.accept(sample.temperature());
        }
    })
    .toArray();
```

If you use `mapMulti` to emit `Double` objects, the output type is `Stream<Double>`:

```java
List<Double> values = temperatures.stream()
    .<Double>mapMulti((sample, emit) -> {
        emit.accept(sample.temperature());
    })
    .toList();
```

When subsequent steps compute sum, average, or arithmetic statistics, `mapMultiToDouble` is usually more suitable because it keeps results in `DoubleStream`. If the target API needs `Double` objects, you can use `mapMulti` or convert from `DoubleStream` with `boxed()`.

## 10. Comparing with flatMapToDouble

`flatMapToDouble` fits when the mapper naturally returns a `DoubleStream` for each source element. With sensor groups, you can write:

```java
import java.util.List;

record SensorGroup(String name, List<Double> readings) {}

List<SensorGroup> groups = List.of(
    new SensorGroup("north", List.of(21.5, 22.0)),
    new SensorGroup("south", List.of(25.25, 24.75))
);

double[] allReadings = groups.stream()
    .flatMapToDouble(group ->
        group.readings().stream()
            .filter(value -> value != null && Double.isFinite(value))
            .mapToDouble(Double::doubleValue)
    )
    .toArray();
```

The same logic can be written with `mapMultiToDouble`:

```java
double[] allReadings = groups.stream()
    .mapMultiToDouble((group, emit) -> {
        for (Double value : group.readings()) {
            if (value != null && Double.isFinite(value)) {
                emit.accept(value);
            }
        }
    })
    .toArray();
```

Choose `flatMapToDouble` when the transformation naturally creates a `DoubleStream` and you want to compose operations on the nested Stream. Choose `mapMultiToDouble` when iterating over child collections with loops or multiple conditional branches expresses the logic more clearly.

`mapMultiToDouble` generally fits small output counts per source element. If an element can emit a very large or unbounded number of values, consider `flatMapToDouble` with a nested Stream. Do not assume one method is always faster than the other; performance depends on data, the mapper, the JDK, and subsequent operations.

## 11. Why Use DoubleConsumer Instead of Consumer<Double>?

`Consumer<Double>` accepts a `Double` wrapper object, while `DoubleConsumer` accepts a primitive `double` value directly.

| Aspect | `Consumer<Double>` | `DoubleConsumer` |
|---|---|---|
| Accepted type | `Double` | `double` |
| Corresponding Stream type | `Stream<Double>` | `DoubleStream` |
| Boxing at output | May occur when converting `double` to `Double` | No boxing needed to call `accept(double)` |
| Specialized arithmetic operations | Requires conversion or unboxing | Built into `DoubleStream` |

Example using `Consumer<Double>`:

```java
import java.util.List;

List<String> labels = List.of("low", "high");

List<Double> scores = labels.stream()
    .<Double>mapMulti((label, emit) -> {
        if ("low".equals(label)) {
            emit.accept(0.25);
        } else {
            emit.accept(0.95);
        }
    })
    .toList();
```

Example using `DoubleConsumer`:

```java
import java.util.List;
import java.util.stream.DoubleStream;

List<String> labels = List.of("low", "high");

DoubleStream scores = labels.stream()
    .mapMultiToDouble((label, emit) -> {
        if ("low".equals(label)) {
            emit.accept(0.25);
        } else {
            emit.accept(0.95);
        }
    });
```

Primitive specialization can reduce boxing and unboxing in the pipeline. However, if the terminal operation requires `List<Double>`, `boxed()` will create wrappers; if the source data is already a `Double` collection, reading elements may also require unboxing. Evaluate the entire pipeline rather than just one isolated operation.

## 12. Converting from DoubleStream to Objects When Needed

If arithmetic operations are complete and the next step requires objects, you can use `mapToObj` or `boxed()`.

Example creating labels for each value:

Continuing with `TemperatureSample` and the `temperatures` list declared in section 6:

```java
import java.util.List;

List<String> labels = temperatures.stream()
    .mapMultiToDouble((sample, emit) -> {
        if (Double.isFinite(sample.temperature())) {
            emit.accept(sample.temperature());
        }
    })
    .mapToObj(value -> "temperature=" + value)
    .toList();
```

If you only need a list of `Double`, use `boxed()`:

```java
List<Double> boxedValues = temperatures.stream()
    .mapMultiToDouble((sample, emit) -> {
        if (Double.isFinite(sample.temperature())) {
            emit.accept(sample.temperature());
        }
    })
    .boxed()
    .toList();
```

Convert to objects only when reference types are needed by the next API or data model. If the pipeline only performs arithmetic calculations, keeping `DoubleStream` avoids unnecessary boxing.

## 13. Related Primitive Variants

The Stream API has three specialized methods following the same pattern:

- `mapMultiToInt` uses `IntConsumer` and returns `IntStream`.
- `mapMultiToLong` uses `LongConsumer` and returns `LongStream`.
- `mapMultiToDouble` uses `DoubleConsumer` and returns `DoubleStream`.

Choose the type based on the nature of the data:

- Use `int` for integers within the 32-bit range.
- Use `long` for integers that may exceed `int` limits.
- Use `double` for floating-point quantities when its binary precision meets requirements.

Do not convert a value to `double` just to use `mapMultiToDouble` if exact preservation of large integers or financial decimals is required. For integers larger than `double`'s exact representation range, or currency requiring exact decimal rules, choose an appropriate data type such as `long` in smallest units or `BigDecimal`.

## 14. Lazy Evaluation and Usage Notes

`mapMultiToDouble` is an intermediate operation. The mapper executes only when a terminal operation consumes the pipeline, such as `sum()`, `average()`, `toArray()`, `count()`, or `summaryStatistics()`.

If the terminal operation can short-circuit, the pipeline may not process all source elements. Do not rely on the mapper to perform side effects that must occur once for every element.

With parallel Streams, mappers for different source elements may run concurrently. Emit results independently per element, and do not update a shared array or mutable collection from the mapper. Call `emit.accept` immediately inside the callback; do not store the `DoubleConsumer` to call after the mapper finishes or from an asynchronous task.

Floating-point additions can be affected by addition order due to floating-point rounding error. When switching a pipeline to parallel, do not assume the sum or average always produces the exact same bit-for-bit result as sequential execution.

## 15. Common Mistakes

**Using Consumer<Double> when DoubleConsumer is expected.** `mapMultiToDouble` requires `DoubleConsumer`. Call `emit.accept(doubleValue)` with a primitive value.

**Thinking the mapper must return double.** The mapper is a `BiConsumer` and returns no result. Every value must be emitted via `emit.accept`.

**Calling accept only once even when multiple values must be emitted.** One source element can call `accept` multiple times. Place the calls inside loops or corresponding branches.

**Using mapMultiToDouble for a simple one-to-one transformation.** If each element always produces exactly one floating-point number, `mapToDouble` is usually more concise.

**Using mapMultiToDouble when the mapper naturally creates a DoubleStream.** If a suitable nested Stream already exists, `flatMapToDouble` may express the intent more clearly.

**Assuming double represents every decimal number exactly.** The `double` type has binary rounding error; use `BigDecimal` when decimal precision is required by business rules.

**Ignoring NaN or infinity without defining rules.** Decide whether special values are valid data, should be discarded, or need separate handling.

**Boxing early and then unboxing again.** Avoid converting to `Stream<Double>` if subsequent steps only need operations on `DoubleStream`.

**Assuming mapMultiToDouble is always faster than flatMapToDouble.** Measure on realistic data and environment when optimization is needed.

## 16. Key Takeaways

- `mapMultiToDouble` takes a mapper of type `BiConsumer<? super T, ? super DoubleConsumer>`.
- `DoubleConsumer.accept(double)` emits a primitive `double` value into the `DoubleStream`.
- Do not call `accept` so a source element produces no results; call it multiple times to emit multiple values.
- Use `mapMultiToDouble` when emitting floating-point numbers with loops or multiple branches is natural and the result count per element is small.
- Use `mapToDouble` for one-to-one transformations; use `flatMapToDouble` when the mapper naturally produces a `DoubleStream`.
- `DoubleStream` supports `sum`, `average`, `min`, `max`, `count`, and `summaryStatistics`.
- `DoubleConsumer` lets you emit `double` without boxing each value into `Double` at the output.
- Check `NaN`, infinity, and floating-point rounding error according to business requirements.
- Use `boxed()` or `mapToObj` when the next step requires objects; use `BigDecimal` when exact decimal numbers are required.

When output data consists of floating-point numbers and each source element can emit zero, one, or many values, `mapMultiToDouble` combined with `DoubleConsumer` creates a clear pipeline that leverages `DoubleStream` operations and reduces unnecessary boxing.
