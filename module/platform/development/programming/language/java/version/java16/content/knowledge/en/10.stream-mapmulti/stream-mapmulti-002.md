# Roles of BiConsumer, Mapper, and the Emitting Consumer

In `Stream.mapMulti`, the mapper receives two arguments: the current source element and a `Consumer` used to emit resulting elements downstream to the rest of the pipeline. The functional type of the mapper is `BiConsumer`, so the mapper takes two inputs and returns no value directly. Each call to `Consumer.accept` emits one more element; calling it zero times means the source element produces no results.

Understanding the roles of these three components helps write `mapMulti` clearly, control the number of results, and avoid confusion with `map` or `flatMap`.

## 1. How the Three Components Work Together

A `mapMulti` call has three components:

- **Source element (`T`)**: the current value that the Stream passes into the mapper.
- **Mapper (`BiConsumer`)**: the processing logic that decides whether to emit any results and which values to emit.
- **Emitting Consumer (`Consumer<R>`)**: the channel through which the mapper sends each value of type `R` downstream.

The processing flow can be visualized as follows:

```text
Source element T
      |
      v
  mapper.accept(T, emit)
      |
      +---- emit.accept(R1) ----> element R1 downstream
      |
      +---- emit.accept(R2) ----> element R2 downstream
      |
      +---- do not call emit ---> no result from T
```

The mapper is invoked for each source element that the pipeline actually processes. During that invocation, the mapper may emit zero, one, or many values. The emitted values continue through downstream operations such as `filter`, `map`, `sorted`, or the terminal operation.

## 2. Why Is the Mapper of Type BiConsumer?

`BiConsumer<T, U>` is a functional interface in `java.util.function`. It accepts two arguments and performs an action without returning a result:

```java
@FunctionalInterface
public interface BiConsumer<T, U> {
    void accept(T t, U u);
}
```

With `mapMulti`, the two arguments are the source element and the emitting Consumer, respectively. Therefore, the mapper can be written as a lambda:

```java
(source, emit) -> {
    // read source
    // call emit.accept(...) when a result needs to be emitted
}
```

The name `emit` is simply a variable name chosen by the author. You can use `output`, `downstream`, or another clearer name. What matters is that the second parameter is a Consumer that accepts the element type of the new Stream.

The mapper returns neither `R` nor a `Stream<R>`. Output values are sent through the Consumer. This is the core difference between `mapMulti` and `map` or `flatMap`.

## 3. Role of the Source Element

The first parameter of the mapper is an element of type `T` taken from the source Stream. The mapper reads this data to decide which results to emit.

For example, each system event has a service name, a severity level, and a resolved status. We will use the following data type in the subsequent examples:

```java
record SystemEvent(
    String service,
    String severity,
    boolean resolved
) {}
```

Inside the mapper, `event` is the current source element. We can read its properties, check conditions, and build corresponding message strings.

There is no need to iterate over the source Stream yourself inside the mapper. The pipeline is responsible for delivering each element to the callback; the mapper only processes the element passed into the current invocation.

## 4. Role of the Emitting Consumer

`Consumer<R>` is a functional interface that accepts a single value of type `R` through the method:

```java
@FunctionalInterface
public interface Consumer<T> {
    void accept(T t);
}
```

In `mapMulti`, this Consumer acts as the result-emitting channel. Each time `accept` is called, the mapper sends one element downstream.

Minimal example:

```java
List<Integer> numbers = List.of(1, 2, 3);

List<Integer> duplicated = numbers.stream()
    .<Integer>mapMulti((number, emit) -> {
        emit.accept(number);
        emit.accept(number * 2);
    })
    .toList();
```

Result:

```text
[1, 2, 2, 4, 3, 6]
```

Each source number emits two values: itself and its doubled value. The two calls to `accept` produce two output elements in the exact order they were called.

The Consumer is not a result list for the mapper to manage on its own. The mapper simply sends each value; the Stream continues passing those values through the remaining operations of the pipeline.

## 5. The Mapper Decides the Count and Content of Results

The number of `accept` calls determines how many output elements a source element contributes:

| How the mapper handles it | Number of results from the source element |
|---|---:|
| Do not call `emit.accept(...)` | 0 |
| Call `emit.accept(...)` once | 1 |
| Call `emit.accept(...)` multiple times | Multiple |

Using the `SystemEvent` type declared above, a resolved event produces no messages; a WARNING event produces one message; a CRITICAL event produces two messages:

```java
import java.util.List;

List<SystemEvent> events = List.of(
    new SystemEvent("payment", "WARNING", false),
    new SystemEvent("search", "CRITICAL", false),
    new SystemEvent("catalog", "INFO", true)
);

List<String> messages = events.stream()
    .<String>mapMulti((event, emit) -> {
        if (event.resolved()) {
            return;
        }

        emit.accept(event.service() + ": " + event.severity());

        if ("CRITICAL".equals(event.severity())) {
            emit.accept("Notify on-call for " + event.service());
        }
    })
    .toList();
```

Result:

```text
[
  payment: WARNING,
  search: CRITICAL,
  Notify on-call for search
]
```

The `return` statement inside the lambda only ends the current mapper invocation. It does not terminate the entire Stream. Because the `catalog` event is already resolved, the mapper emits no results for that element and the pipeline continues with the remaining source elements.

## 6. Declaring the Mapper as a BiConsumer Variable

You do not have to write all the logic inline inside the `mapMulti` call. You can extract the mapper into a variable of type `BiConsumer` to give it a name, reuse it, or test it separately:

```java
import java.util.function.BiConsumer;
import java.util.function.Consumer;

BiConsumer<SystemEvent, Consumer<String>> toMessages =
    (event, emit) -> {
        if (event.resolved()) {
            return;
        }

        emit.accept(event.service() + ": " + event.severity());

        if ("CRITICAL".equals(event.severity())) {
            emit.accept("Notify on-call for " + event.service());
        }
    };

List<String> messages = events.stream()
    .<String>mapMulti(toMessages)
    .toList();
```

Here:

- `SystemEvent` is the source element type.
- `Consumer<String>` is the Consumer accepting output strings.
- `toMessages` is the mapper implementing the transformation rule.
- `mapMulti(toMessages)` applies that mapper to the Stream.

Extracting it like this is useful when the emission rule is long or needs a domain-specific name. For short, one-off logic, an inline lambda is usually easier to read.

## 7. Understanding the Generic Signature of mapMulti

The general signature of the method on `Stream<T>` is:

```java
<R> Stream<R> mapMulti(
    BiConsumer<? super T, ? super Consumer<R>> mapper
)
```

Each part can be read as follows:

- `T`: the element type of the current Stream.
- `R`: the element type of the resulting Stream.
- `BiConsumer`: the mapper takes two arguments and returns no value.
- `? super T`: the mapper can accept type `T` or a supertype of `T`.
- `? super Consumer<R>`: the second parameter of the mapper can accept `Consumer<R>` or a suitable supertype of it.
- `Stream<R>`: the Stream type returned after the intermediate operation.

The `? super` wildcards allow passing mappers that accept more general types. In typical usage, you do not need to declare wildcards in the lambda yourself; the compiler infers parameter types from the source Stream and the result type.

When the output type is hard to infer, you can specify `R` explicitly on the call:

```java
Stream<String> labels = events.stream()
    .<String>mapMulti((event, emit) -> {
        emit.accept(event.service());
    });
```

Writing `.<String>mapMulti` is a type witness: it explicitly specifies that the element type of the resulting Stream is `String`.

## 8. The Emitting Consumer and Downstream Operations

Values sent through the Consumer become inputs to subsequent operations in the pipeline. For example:

```java
List<String> criticalServices = events.stream()
    .<String>mapMulti((event, emit) -> {
        if ("CRITICAL".equals(event.severity())) {
            emit.accept(event.service());
        }
    })
    .map(String::toUpperCase)
    .toList();
```

In this pipeline:

1. The mapper inspects each event.
2. The Consumer emits only the service name of CRITICAL events.
3. `map(String::toUpperCase)` receives each emitted service name and converts it to uppercase.
4. `toList()` consumes the pipeline and produces the result list.

The mapper is only responsible for emitting the appropriate values. Subsequent processing operations can still be written as separate Stream steps to keep the pipeline readable.

## 9. Consumer Variants for Primitive Types

Besides `mapMulti`, the Stream API has three specialized methods for primitive types. They use the corresponding Consumer to emit values without boxing them into objects:

| Method | Consumer accepting values | Resulting Stream |
|---|---|---|
| `mapMultiToInt` | `IntConsumer` | `IntStream` |
| `mapMultiToLong` | `LongConsumer` | `LongStream` |
| `mapMultiToDouble` | `DoubleConsumer` | `DoubleStream` |

Example using `mapMultiToInt` to emit the digits in string codes:

```java
import java.util.List;

List<String> codes = List.of("A12", "B305");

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

Each valid digit is sent through `IntConsumer.accept(int)`. `sum()` computes the sum directly on the `IntStream`.

The specialized Consumers play the same role as `Consumer<R>`: accepting each output value. The difference is that they accept the corresponding primitive type, fitting subsequent arithmetic operations.

## 10. Usage Scope and Safety of the Consumer

The Consumer is passed into the mapper to emit results during the current mapper invocation. Call `accept` immediately inside the callback and do not keep a reference to call after the callback has finished. The Consumer is the mechanism connecting the mapper to the pipeline, not an arbitrary event emitter with an independent lifecycle.

With parallel Streams, mappers for different source elements may run concurrently. Therefore:

- Do not store the Consumer in a variable shared across mapper invocations.
- Do not call the Consumer from an asynchronous task running after the callback.
- Avoid updating shared mutable collections or state inside the mapper.
- If the mapper needs auxiliary data, prefer immutable data or state local to the invocation.

Each mapper invocation should process the element passed to it and emit the corresponding results. This keeps the pipeline working properly when running sequentially or in parallel.

## 11. Lazy Evaluation and When the Mapper Is Called

`mapMulti` is an intermediate operation. Calling `mapMulti` only sets up a step in the pipeline; the mapper is executed when a terminal operation begins consuming data.

Example:

```java
import java.util.List;
import java.util.stream.Stream;

Stream<String> labels = events.stream()
    .<String>mapMulti((event, emit) -> {
        System.out.println("Processing " + event.service());
        emit.accept(event.service());
    });

// No "Processing ..." line has been printed here yet.

List<String> result = labels.toList();
// The mapper executes when toList() consumes the Stream.
```

If the terminal operation can short-circuit, such as `findFirst()` or `anyMatch(...)`, the pipeline may not need to process every source element. Therefore, do not rely on the mapper to perform a side effect that must occur exactly once for every element.

## 12. Common Misconceptions

**Thinking the mapper must return a value.** The mapper of `mapMulti` is a `BiConsumer`, so it returns no result. Call the Consumer to emit each value.

**Confusing the Consumer with the source element.** The first parameter holds the input data of type `T`; the second parameter receives the output data of type `R`. The two parameters have different roles and data types.

**Calling accept only once thinking a Consumer can receive only one value.** A Consumer can receive multiple `accept` calls within the same mapper execution. Each call produces an additional output element.

**Assuming not calling accept is an error.** Not calling the Consumer is the valid way for a source element to produce zero output elements.

**Collecting results into a shared list yourself.** Emitting results is already handled by the Consumer. Collecting into an external collection both duplicates the pipeline's responsibility and easily causes bugs when the Stream runs in parallel.

**Keeping the Consumer to call later.** Use the Consumer within the mapper invocation itself. Do not treat it as a callback that can be stored and used at another time.

## 13. Things to Remember When Reading and Writing mapMulti

When you encounter a `mapMulti` call, clearly identify three things:

1. What type is the source element and what data does the mapper read from it?
2. What result type does the Consumer accept?
3. Which branches call `accept`, and how many elements does each branch emit?

The mapper is where transformation rules are decided. `BiConsumer` describes the callback taking the source element along with the emitting Consumer. The Consumer sends each output value downstream through the pipeline. Keeping these three roles distinct allows you to read, write, and maintain one-to-many transformations with `mapMulti` accurately.
