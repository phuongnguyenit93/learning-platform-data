# Reducing Boxing by Choosing the Right Primitive Variant

In modern Java, the Stream API provides specialized Stream types for the three commonly used primitive numeric types: `int`, `long`, and `double`. When a mapper emits numeric data, choosing the right primitive variant of `mapMulti` keeps results in primitive form within the pipeline, avoiding boxing each value into `Integer`, `Long`, or `Double` at the output boundary.

Two cases need to be distinguished:

- The source is an object Stream, but the results are primitive numbers: use `Stream<T>.mapMultiToInt`, `mapMultiToLong`, or `mapMultiToDouble`.
- The source is already a primitive Stream and the results have the same primitive type: use `IntStream.mapMulti`, `LongStream.mapMulti`, or `DoubleStream.mapMulti`.

Choosing primitive specialization is beneficial when subsequent steps continue computing on primitive numbers. If an API or data model requires objects, converting to wrappers may still be necessary.

## 1. Boxing and Unboxing in a Stream Pipeline

Java has primitive types such as `int`, `long`, and `double` along with their corresponding wrapper types `Integer`, `Long`, and `Double`.

- **Boxing** converts a primitive value into a wrapper object, such as `int` to `Integer`.
- **Unboxing** extracts a primitive value from a wrapper, such as `Integer` to `int`.

An explicit boxing example:

```java
int count = 12;
Integer boxedCount = count;
```

In the Stream API, boxing and unboxing can be inserted automatically when parameter or result types require wrappers:

```java
import java.util.List;

List<Integer> values = List.of(10, 20, 30);

List<Integer> doubled = values.stream()
    .map(value -> value * 2)
    .toList();
```

`Stream<Integer>` holds reference elements of type `Integer`. The expression `value * 2` unboxes `value` to perform the multiplication, then the `int` result is boxed into `Integer` to become an output element of the Stream.

Boxing does not necessarily mean allocating a new object every single time; the JVM may optimize certain cases. Nevertheless, the pipeline's data type remains a reference type, and the program must obey the `Stream<Integer>` contract.

## 2. Primitive Streams Keep Numeric Types Primitive

Java provides three main primitive Streams:

| Primitive Stream | Element type | Corresponding wrapper |
|---|---|---|
| `IntStream` | `int` | `Integer` |
| `LongStream` | `long` | `Long` |
| `DoubleStream` | `double` | `Double` |

These types have specialized arithmetic operations such as `sum()`, `average()`, `min()`, `max()`, and `summaryStatistics()`. While the pipeline stays on a primitive Stream, each element does not need to carry a wrapper type at the Stream interface.

Example:

```java
import java.util.stream.IntStream;

int total = IntStream.of(10, 20, 30)
    .map(value -> value * 2)
    .sum();
```

Both source and result are `IntStream`. Multiplication and addition work directly with `int`; there is no need to create a `Stream<Integer>` just to compute the sum.

Primitive specialization is not a guarantee that the entire pipeline has zero allocations. It defines the element type and primitive functional interfaces at the API level; internal allocation and optimization depend on the implementation and the JVM.

## 3. Why Generic mapMulti Can Cause Boxing

`Stream<T>.mapMulti` returns `Stream<R>` and accepts a `Consumer<R>` to emit results. When `R` is a numeric wrapper, emitted primitive values may have to be boxed to match `Consumer<Integer>`, `Consumer<Long>`, or `Consumer<Double>`.

Example producing `Stream<Integer>`:

```java
import java.util.List;

List<String> codes = List.of("A12", "B305", "X9");

List<Integer> digits = codes.stream()
    .<Integer>mapMulti((code, emit) -> {
        for (int index = 0; index < code.length(); index++) {
            char ch = code.charAt(index);

            if (Character.isDigit(ch)) {
                emit.accept(Character.digit(ch, 10));
            }
        }
    })
    .toList();
```

`Character.digit` returns `int`, but `emit` has type `Consumer<Integer>`. Java converts the primitive value into `Integer` to call `accept(Integer)`. The result is `Stream<Integer>`, and the collected list contains wrappers.

If the next step only needs to compute over the digits, creating wrapper values is unnecessary for that goal.

## 4. Use mapMultiToInt When the Source Is Objects and the Result Is int

`Stream<T>.mapMultiToInt` accepts a source element of type `T` and an `IntConsumer` to emit `int` values. The result is an `IntStream`.

General signature:

```java
IntStream mapMultiToInt(
    BiConsumer<? super T, ? super IntConsumer> mapper
)
```

We can rewrite the digit-extraction example:

```java
import java.util.List;

List<String> codes = List.of("A12", "B305", "X9");

int[] digits = codes.stream()
    .mapMultiToInt((code, emit) -> {
        for (int index = 0; index < code.length(); index++) {
            char ch = code.charAt(index);

            if (Character.isDigit(ch)) {
                emit.accept(Character.digit(ch, 10));
            }
        }
    })
    .toArray();
```

Result:

```text
[1, 2, 3, 0, 5, 9]
```

`emit` has type `IntConsumer`, so `Character.digit` passes the `int` value directly to `accept(int)`. The result is an `IntStream` and is collected into `int[]`.

The source remains `Stream<String>` because the codes are objects. Primitive specialization applies at the output: the digits are emitted as `int` without converting each digit into `Integer` in the resulting Stream's element type.

## 5. Comparing Generic mapMulti and mapMultiToInt

Both styles can emit the same data, yet their output types differ:

```java
import java.util.List;

List<String> codes = List.of("A12", "B305", "X9");

// Stream<Integer>: emit receives Consumer<Integer>
List<Integer> boxedDigits = codes.stream()
    .<Integer>mapMulti((code, emit) -> {
        for (int i = 0; i < code.length(); i++) {
            char ch = code.charAt(i);
            if (Character.isDigit(ch)) {
                emit.accept(Character.digit(ch, 10));
            }
        }
    })
    .toList();

// IntStream: emit receives IntConsumer
int digitSum = codes.stream()
    .mapMultiToInt((code, emit) -> {
        for (int i = 0; i < code.length(); i++) {
            char ch = code.charAt(i);
            if (Character.isDigit(ch)) {
                emit.accept(Character.digit(ch, 10));
            }
        }
    })
    .sum();
```

| Criterion | `mapMulti` with `R = Integer` | `mapMultiToInt` |
|---|---|---|
| Result type | `Stream<Integer>` | `IntStream` |
| Mapper Consumer | `Consumer<Integer>` | `IntConsumer` |
| Emitted value | `Integer` wrapper | Primitive `int` |
| Collecting to an array | Requires conversion or suitable collector | `toArray()` returns `int[]` |
| Summing | Typically unboxes via mapper or collector | Built-in `sum()` |
| Use when | Downstream APIs require `Integer` objects | Subsequent steps process primitive numbers |

If the result needs to be a list of wrappers, `mapMulti` may be the natural choice. If the results are summed, analyzed statistically, filtered, or stored in a primitive array, `mapMultiToInt` is usually more suitable.

## 6. Choose mapMultiToLong for long Data

When results are long integers, use `mapMultiToLong`. The mapper receives a `LongConsumer`, and the resulting Stream is a `LongStream`.

```java
LongStream mapMultiToLong(
    BiConsumer<? super T, ? super LongConsumer> mapper
)
```

For example, each transaction can emit its amount and fee in cents. Use `long` to represent whole amounts in the smallest currency unit:

```java
import java.util.List;

record Transfer(String reference, long amountCents, long feeCents) {}

List<Transfer> transfers = List.of(
    new Transfer("TX-01", 125_000_000L, 2_500L),
    new Transfer("TX-02", 80_000_000L, 1_500L)
);

long totalCents = transfers.stream()
    .mapMultiToLong((transfer, emit) -> {
        emit.accept(transfer.amountCents());
        emit.accept(transfer.feeCents());
    })
    .sum();
```

Each transaction emits two `long` values. `LongConsumer.accept(long)` receives primitive values, and `LongStream.sum()` adds them without creating a `Long` for each output value.

The example uses cents to avoid `double` decimal rounding errors. In financial systems, clearly specify the currency unit, rounding rules, and value domain; if calculations could exceed the `long` range, a larger numeric type like `BigInteger` or an appropriate decimal model like `BigDecimal` is needed.

## 7. Choose mapMultiToDouble for double Data

When results are floating-point numbers, use `mapMultiToDouble`. The mapper receives a `DoubleConsumer` and returns a `DoubleStream`.

```java
DoubleStream mapMultiToDouble(
    BiConsumer<? super T, ? super DoubleConsumer> mapper
)
```

For example, a device has two redundant sensors measuring the same temperature quantity. We emit finite values to compute the average:

```java
import java.util.List;

record TemperaturePair(String deviceId, double primary, double backup) {}

List<TemperaturePair> devices = List.of(
    new TemperaturePair("D-01", 24.5, 24.7),
    new TemperaturePair("D-02", 28.0, Double.NaN),
    new TemperaturePair("D-03", 26.5, 26.4)
);

double average = devices.stream()
    .mapMultiToDouble((device, emit) -> {
        if (Double.isFinite(device.primary())) {
            emit.accept(device.primary());
        }

        if (Double.isFinite(device.backup())) {
            emit.accept(device.backup());
        }
    })
    .average()
    .orElse(0.0);
```

Values are emitted as `double` through `DoubleConsumer`. `DoubleStream.average()` returns `OptionalDouble` because the Stream could be empty; the example uses `orElse(0.0)` to illustrate choosing a fallback value. In business logic, clearly decide whether having no measurements should be treated as a zero average or reported as a missing-data state.

`double` suits many measurements and scientific calculations, but it does not represent every decimal number exactly. For currency or exact decimal rules, use `BigDecimal`; primitive specialization does not alter the representational behavior of the numeric type.

## 8. When the Source Is Already a Primitive Stream, Use Same-Type mapMulti

If the source data is already an `IntStream`, `LongStream`, or `DoubleStream`, there is no need to convert back to `Stream<Integer>`, `Stream<Long>`, or `Stream<Double>` just to use a mapper.

| Source type | Method | Specialized mapper | Result type |
|---|---|---|---|
| `IntStream` | `IntStream.mapMulti` | `IntMapMultiConsumer` and `IntConsumer` | `IntStream` |
| `LongStream` | `LongStream.mapMulti` | `LongMapMultiConsumer` and `LongConsumer` | `LongStream` |
| `DoubleStream` | `DoubleStream.mapMulti` | `DoubleMapMultiConsumer` and `DoubleConsumer` | `DoubleStream` |

Example with `IntStream`:

```java
import java.util.stream.IntStream;

int total = IntStream.of(1, 2, 3)
    .mapMulti((value, emit) -> {
        emit.accept(value);
        emit.accept(value * 10);
    })
    .sum();
```

Each source number emits itself and ten times its value. The entire pipeline remains an `IntStream`.

Example with `LongStream`:

```java
import java.util.stream.LongStream;

long total = LongStream.of(1_000_000_000L, 2_000_000_000L)
    .mapMulti((value, emit) -> {
        emit.accept(value);
        emit.accept(value / 2L);
    })
    .sum();
```

Example with `DoubleStream`:

```java
import java.util.stream.DoubleStream;

double total = DoubleStream.of(1.5, 2.5)
    .mapMulti((value, emit) -> {
        emit.accept(value);
        emit.accept(value / 2.0);
    })
    .sum();
```

All examples emit primitives of the same type directly. No intermediate wrappers are required in the Stream's element contract.

## 9. Variant Selection Table by Source Type and Output Type

Choose a method based on the source element type and the desired output type:

| Source type | Object result | int result | long result | double result |
|---|---|---|---|---|
| `Stream<T>` | `mapMulti` | `mapMultiToInt` | `mapMultiToLong` | `mapMultiToDouble` |
| `IntStream` | `mapToObj` (then `Stream.mapMulti` can be used) | `mapMulti` | `asLongStream().mapMulti` | `asDoubleStream().mapMulti` |
| `LongStream` | `mapToObj` (then `Stream.mapMulti` can be used) | `mapToInt(...).mapMulti` | `mapMulti` | `asDoubleStream().mapMulti` |
| `DoubleStream` | `mapToObj` (then `Stream.mapMulti` can be used) | `mapToInt(...).mapMulti` | `mapToLong(...).mapMulti` | `mapMulti` |

The methods `mapMultiToInt`, `mapMultiToLong`, and `mapMultiToDouble` belong to `Stream<T>`. Primitive Streams have a `mapMulti` method for same-type primitive input and output. When you need to change primitive types, use the corresponding conversion operation such as `mapToLong`, `asLongStream`, or `mapToDouble` before continuing the pipeline.

Example converting `IntStream` to `LongStream` and then emitting multiple `long` values:

```java
import java.util.stream.IntStream;

long total = IntStream.of(2, 3)
    .asLongStream()
    .mapMulti((value, emit) -> {
        emit.accept(value);
        emit.accept(value * 10L);
    })
    .sum();
```

There is no `IntStream.mapMultiToLong` method. Convert the Stream type first, then use `LongStream.mapMulti`.

## 10. Boxing Can Still Occur at the Input

Primitive output does not mean the entire pipeline is boxing-free. If the source is `Stream<Integer>`, source elements are still `Integer` objects. When the mapper performs arithmetic operations or passes elements to `IntConsumer`, Java may unbox the wrapper into `int`.

Example:

```java
import java.util.List;

List<Integer> values = List.of(10, 20, 30);

int total = values.stream()
    .mapMultiToInt((value, emit) -> {
        emit.accept(value);
        emit.accept(value * 2);
    })
    .sum();
```

Here:

- The source is `Stream<Integer>`, so elements read from the source are wrappers.
- The calculation `value * 2` unboxes `value` to `int`.
- `IntConsumer.accept(int)` receives a primitive value.
- The result is `IntStream`, and `sum()` returns `int`.

If the initial data is a wrapper collection and the pipeline performs many numeric operations, you can convert to a primitive Stream early:

```java
import java.util.List;

List<Integer> values = List.of(10, 20, 30);

int total = values.stream()
    .mapToInt(Integer::intValue)
    .mapMulti((value, emit) -> {
        emit.accept(value);
        emit.accept(value * 2);
    })
    .sum();
```

After `mapToInt(Integer::intValue)`, the pipeline is an `IntStream`. Subsequent operations continue working with `int`. Converting from a wrapper collection to primitive still reads and unboxes each element once; the benefit is avoiding carrying wrappers through subsequent numeric steps.

## 11. Handling null Before Unboxing

A wrapper can be `null`, whereas a primitive has no null value. If the source is `Stream<Integer>` or a collection containing nullable `Integer` values, check for null before unboxing.

```java
import java.util.Arrays;
import java.util.List;

List<Integer> values = Arrays.asList(10, null, 30);

int[] validValues = values.stream()
    .mapMultiToInt((value, emit) -> {
        if (value != null) {
            emit.accept(value);
        }
    })
    .toArray();
```

The null-check branch ensures a null reference is not unboxed. If you omit the check and call `emit.accept(value)` with `value == null`, Java will throw a `NullPointerException` during unboxing.

If the data domain does not allow nulls, validate at the input boundary. Primitive Streams are appropriate once data has been converted into valid primitive values.

## 12. When Should You Convert Back to Wrappers?

A primitive Stream is not always the right final result. If an API expects `List<Integer>`, `List<Long>`, or `List<Double>`, you need to convert primitives back to wrappers using `boxed()` or create objects using `mapToObj`.

Example collecting into `List<Integer>`:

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

Example creating String labels without boxing to a wrapper first:

```java
import java.util.List;
import java.util.stream.IntStream;

List<String> labels = IntStream.of(10, 20, 30)
    .mapMulti((number, emit) -> {
        emit.accept(number);
        emit.accept(number + 1);
    })
    .mapToObj(number -> "value=" + number)
    .toList();
```

`mapToObj` converts each `int` directly into a String. This avoids an intermediate `Integer` step when the final goal is a String object.

If the API contract requires returning `List<Integer>`, boxing is a necessary part of the conversion. Do not avoid wrappers at all costs and make the code harder to understand.

## 13. Not Every Primitive Type Has Its Own Primitive Stream

The Java Stream API has primitive specializations for `int`, `long`, and `double`. There are no corresponding specialized Stream types for `byte`, `short`, `char`, or `boolean`.

If data consists of `byte` or `short` and needs Stream processing, it typically must be widened to `IntStream`. For `boolean` data or other object types, use an appropriate `Stream<T>`.

Do not cast data to `int`, `long`, or `double` just to avoid boxing if the conversion loses meaning or precision. Choose the data representation according to the domain first, then pick the corresponding Stream operation.

## 14. Primitive Specialization Does Not Guarantee Faster Execution in Every Case

Using `IntStream`, `LongStream`, or `DoubleStream` can reduce boxing at element-type boundaries and allow direct use of primitive operations. However, you cannot conclude a pipeline is always faster merely by changing `mapMulti` to a primitive variant.

Performance also depends on:

- Whether the data source is already primitive or wrapper-based.
- How many elements are emitted per mapper invocation.
- The cost of logic inside the mapper.
- Downstream operations and the terminal result type.
- The JDK, JVM, actual data, and JIT optimizations.

If each element emits very many results, consider whether `mapMulti` is still the right expression or whether `flatMapToInt`, `flatMapToLong`, or `flatMapToDouble` with a nested primitive Stream is clearer. Do not rely on a downstream `limit()` assuming a data-emitting loop inside the mapper stops immediately mid-callback.

When optimizing performance, measure a representative pipeline with realistic data and deployment environment. Primitive specialization is a clear data-type choice; it is neither an absolute performance guarantee nor a zero-allocation guarantee.

## 15. Checklist for Choosing the Right Variant

Before writing the mapper, determine:

1. **What is the source?** `Stream<T>` or `IntStream`, `LongStream`, `DoubleStream`?
2. **What type does the result need?** Object, `int`, `long`, or `double`?
3. **Do you need to emit multiple elements?** If only one result, `map` or `mapToInt`, `mapToLong`, `mapToDouble` is usually clearer.
4. **What does the downstream pipeline do?** If arithmetic operations are needed, keep a primitive Stream; if an API needs objects, convert at the appropriate boundary.
5. **Can a wrapper source be null?** Check before unboxing.
6. **Is there a primitive type conversion?** Use the conversion operation before calling `mapMulti` on the primitive Stream.
7. **Is the fan-out large?** If each element can produce very many values, consider a nested Stream and `flatMap`.
8. **Is performance actually an issue?** Measure a representative workload instead of inferring from API names alone.

## 16. Common Mistakes

**Using generic `mapMulti` to emit Integer in an arithmetic pipeline.** If the result should be `int`, `mapMultiToInt` keeps the output in `IntStream` and uses `IntConsumer`.

**Thinking primitive output eliminates boxing at the input.** With `Stream<Integer>`, source elements are still wrappers and may need unboxing. Primitive specialization only guarantees that the method's output type is a primitive Stream.

**Calling `boxed()` too early.** Converting a primitive Stream into `Stream<Integer>`, `Stream<Long>`, or `Stream<Double>` brings wrappers back into the pipeline. Box only when the next step requires objects.

**Forcing a primitive Stream when the API requires objects.** If `List<Integer>` is needed, using `boxed()` is reasonable. The goal is choosing the right type at each stage, not eliminating wrappers in every situation.

**Ignoring nulls in wrapper sources.** Unboxing a null reference throws `NullPointerException`. Check for null or validate data before converting to primitives.

**Confusing type-conversion methods.** `Stream<T>.mapMultiToInt` takes an object source; `IntStream.mapMulti` takes an `int` source. Choose based on the Stream type you have.

**Assuming primitive specialization guarantees zero allocation or is always faster.** The API specifies data types and functional interfaces; actual performance depends on implementation, JVM, and workload.

**Using double for values requiring decimal precision.** Primitive specialization does not fix IEEE 754 rounding errors. For currency or exact decimals, choose `BigDecimal` or an integer representation in smallest units when appropriate.

## 17. Key Takeaways

- `Stream<T>.mapMulti` emits objects through `Consumer<R>`; if `R` is a numeric wrapper, primitive values may have to be boxed.
- `mapMultiToInt`, `mapMultiToLong`, and `mapMultiToDouble` emit primitives through `IntConsumer`, `LongConsumer`, and `DoubleConsumer`.
- `IntStream.mapMulti`, `LongStream.mapMulti`, and `DoubleStream.mapMulti` take primitive sources and emit results of the same type.
- Primitive Streams support specialized operations such as `sum()`, `average()`, `min()`, `max()`, and `summaryStatistics()`.
- Wrapper sources may still require unboxing; check for null before converting wrappers to primitives.
- Use `boxed()` or `mapToObj` when the next step requires objects.
- Primitive specialization reduces boxing at appropriate boundaries but does not guarantee zero allocation or faster execution across the whole pipeline.
- Choose the variant based on source type, result type, and downstream operations.

When output data is numeric and subsequent steps continue arithmetic computation, choosing the right primitive variant of `mapMulti` makes data types explicit in the pipeline, limits unnecessary boxing, and leverages specialized operations of `IntStream`, `LongStream`, or `DoubleStream`.
