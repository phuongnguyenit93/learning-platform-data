# Using a Type Witness to Resolve Result Type Inference

`Stream.mapMulti` is a generic method with an output type `R`. Its mapper takes a source element and a `Consumer<R>` to emit results. Because the mapper does not return `R` directly, there are cases where the compiler lacks sufficiently clear information to infer the intended result type.

Java allows explicitly specifying the type argument of a generic method call using a *type witness*. With `mapMulti`, the syntax is:

```java
source.<String>mapMulti((element, emit) -> {
    emit.accept("...");
});
```

The type witness `<String>` tells the compiler that the resulting Stream has element type `String`. This is compile-time information; it does not convert data at runtime and is not a type cast.

## 1. Why Might mapMulti Need a Type Witness?

The general signature of `mapMulti` on `Stream<T>` is:

```java
<R> Stream<R> mapMulti(
    BiConsumer<? super T, ? super Consumer<R>> mapper
)
```

Where:

- `T` is the element type of the source Stream.
- `R` is the element type of the resulting Stream.
- The mapper has type `BiConsumer`, receiving the source element and the emitting Consumer.
- The Consumer accepts each value of type `R` via the `accept` method.

With `map`, the mapper returns a value. The type of the return expression usually provides direct information for the compiler to infer the output type. With `mapMulti`, the mapper returns `void`; values are sent through the Consumer. Therefore, type inference information can be less clear, especially when there are multiple branches, branches that emit no results, or when the result type needs to be determined from context.

A type witness explicitly specifies `R` right at the method call, so that the type of the Consumer parameter in the lambda is clearly determined.

## 2. Type Witness Syntax in a mapMulti Call

The type witness is placed after the dot and before the method name:

```java
import java.util.stream.Stream;

Stream<Integer> stream = Stream.of(1, 2, 3);

Stream<String> labels = stream.<String>mapMulti((element, emit) -> {
    emit.accept(element.toString());
});
```

You can read the call above as follows:

- `stream` is the source Stream.
- `<String>` specifies the type argument `R` of the generic method.
- `mapMulti(...)` takes a mapper whose Consumer emits values of type `String`.

When chaining calls, the type witness still sits right before `mapMulti`:

```java
import java.util.List;

List<Integer> values = List.of(1, 2, 3);

List<String> labels = values.stream()
    .<String>mapMulti((value, emit) -> {
        emit.accept("value=" + value);
    })
    .toList();
```

The valid syntax is `.<String>mapMulti(...)`. Do not write `mapMulti<String>(...)`, because Java places type arguments for generic method calls before the method name in this case.

## 3. Example: Explicitly Specifying the Result Type as String

Suppose each measurement can produce a string alert. We want to turn a Stream of measurements into a `Stream<String>`:

```java
import java.util.List;

record Reading(String sensorId, double temperature) {}

List<Reading> readings = List.of(
    new Reading("S-01", 25.0),
    new Reading("S-02", 82.5),
    new Reading("S-03", 91.0)
);

var alerts = readings.stream()
    .<String>mapMulti((reading, emit) -> {
        if (reading.temperature() >= 80.0) {
            emit.accept(
                reading.sensorId() + ": high temperature"
            );
        }
    })
    .toList();
```

The type of `alerts` is `List<String>`, because the type witness specifies `R` as `String`. Measurements below the threshold do not call `emit.accept`, so they contribute no output elements.

Here, `var` only infers the variable type from the type of the expression on the right-hand side. It does not specify the result type for the `mapMulti` call. The type witness supplied that information before the list's type was determined.

## 4. When Should You Specify the Type Explicitly?

Not every `mapMulti` call requires a type witness. If the result type is clearly inferred from the emitted values and the usage context, you can omit the type specification.

However, consider a type witness in the following situations:

- The lambda has multiple branches, especially when not all branches emit values sufficient for the compiler to infer type `R`.
- Emitted values belong to different subtypes and need a common supertype or interface as the element type of the resulting Stream.
- The expression type is stored using `var`, so there is no target type on the left-hand side to assist inference.
- The call sits inside a generic expression or a chain of operations where the result type is not obvious when reading the code.
- The compiler reports a type inference error or infers a broader type than desired.

A type witness makes the type contract explicit right where results are produced. It also helps readers understand what kind of data the new Stream contains without tracing every branch in the mapper.

## 5. Branches That Emit Nothing Still Have an Output Type

A mapper may not call the Consumer in some cases. That does not mean the resulting Stream has no element type. Type `R` must still be determined for the entire Stream.

For example, emitting field names only when validation fails:

```java
import java.util.List;

record ValidationResult(String field, boolean valid) {}

List<ValidationResult> results = List.of(
    new ValidationResult("email", true),
    new ValidationResult("phone", false),
    new ValidationResult("address", true)
);

List<String> invalidFields = results.stream()
    .<String>mapMulti((result, emit) -> {
        if (!result.valid()) {
            emit.accept(result.field());
        }
    })
    .toList();
```

The resulting Stream always has element type `String`, even though some source elements emit no values. The type witness specifies the type for the entire Stream, not just for the branch that calls `accept`.

This is useful when the mapper has multiple conditional branches. The author can specify the result type once, rather than relying on the compiler to infer it from each individual `accept` call.

## 6. Choosing a Common Type When Emitting Different Subtypes

A Consumer can receive values belonging to subtypes of the result type `R`. When you want the resulting Stream to have a common type, explicitly specify the common type using a type witness.

For example, both `String` and `StringBuilder` implement `CharSequence`:

```java
import java.util.List;
import java.util.stream.Stream;

List<Integer> numbers = List.of(10, 20);

Stream<CharSequence> descriptions = numbers.stream()
    .<CharSequence>mapMulti((number, emit) -> {
        emit.accept("number=" + number);
        emit.accept(
            new StringBuilder("value length=" + number.toString().length())
        );
    });
```

The resulting Stream has type `Stream<CharSequence>`. The Consumer can accept both `String` and `StringBuilder` objects because both are assignable to `CharSequence`.

If you do not specify the common type, the compiler may infer a type different from what the downstream API expects. Choosing a result type that matches the pipeline's contract helps subsequent operations use the data consistently.

## 7. Type Witness and Expression Target Typing

Java has a target typing mechanism: the type to which an expression is assigned or passed can participate in generic type inference. For example:

Continuing with the `Reading` type and `readings` variable declared in the previous example:

```java
import java.util.stream.Stream;

Stream<String> labels = readings.stream()
    .mapMulti((reading, emit) -> {
        if (reading.temperature() >= 80.0) {
            emit.accept(reading.sensorId());
        }
    });
```

In a context with a clear target type like above, the compiler can use the expected `Stream<String>` type to infer the result type. However, the degree of inference also depends on the expression structure and type constraints inside the lambda.

When you want code that is explicit, stable, and less dependent on inference context, you can write:

```java
Stream<String> labels = readings.stream()
    .<String>mapMulti((reading, emit) -> {
        if (reading.temperature() >= 80.0) {
            emit.accept(reading.sensorId());
        }
    });
```

Both styles can be appropriate. A type witness is a proactive choice to state the result type clearly at the method call; it does not replace Java's target typing mechanism.

## 8. Declaring the Mapper as a Variable with Concrete Types

Another way to provide type information is to declare the mapper as a variable of type `BiConsumer<T, Consumer<R>>`. Then the types of the source element and output Consumer are already fixed in the variable declaration:

```java
import java.util.List;
import java.util.function.BiConsumer;
import java.util.function.Consumer;

record Reading(String sensorId, double temperature) {}

List<Reading> readings = List.of(
    new Reading("S-01", 25.0),
    new Reading("S-02", 82.5)
);

BiConsumer<Reading, Consumer<String>> toAlerts =
    (reading, emit) -> {
        if (reading.temperature() >= 80.0) {
            emit.accept(reading.sensorId() + ": high temperature");
        }
    };

List<String> alerts = readings.stream()
    .mapMulti(toAlerts)
    .toList();
```

Here, `Consumer<String>` in the mapper variable's type already establishes the result type as `String`. Therefore, the call `mapMulti(toAlerts)` does not need an additional type witness.

This approach works well when the mapper has long logic, needs a name, or is reused across multiple pipelines. For short one-off lambdas, a direct type witness is usually more concise.

## 9. A Type Witness Is Not a Cast

Type witnesses and casts serve different purposes:

| Syntax | Role |
|---|---|
| `.<String>mapMulti(...)` | Specifies the type argument `R` of the generic method |
| `(String) value` | Casts an expression; a reference cast may be checked at runtime |
| `Stream<String> result = ...` | Declares the target type that the expression must satisfy |

Type witness example:

```java
import java.util.List;
import java.util.stream.Stream;

List<Integer> numbers = List.of(1, 2, 3);

Stream<String> labels = numbers.stream()
    .<String>mapMulti((number, emit) -> {
        emit.accept("N-" + number);
    });
```

The type witness gives the `emit` parameter the type `Consumer<String>`. Thus, calls to `emit.accept` must pass values compatible with `String`.

Do not try to work around inference errors by casting the entire Stream or using raw types. That can mask type errors and bypass generic type-safety checks. Determine the desired output type and specify it directly at the generic method call.

A type witness also does not convert an object into the specified type. If you emit a value incompatible with `R`, the program still will not compile. To convert data, perform the conversion explicitly before calling `accept`.

## 10. mapMulti Variants for Primitive Types

`mapMultiToInt`, `mapMultiToLong`, and `mapMultiToDouble` have fixed resulting Stream types. They use `IntConsumer`, `LongConsumer`, or `DoubleConsumer`, so there is no output type parameter `R` to specify with a type witness as in `mapMulti`.

Example:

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

`mapMultiToInt` returns an `IntStream`, so you do not write `.<Integer>mapMultiToInt`. The Consumer in the lambda is an `IntConsumer` and accepts `int` values.

Distinguish `mapMulti` returning `Stream<R>` from the specialized variants returning primitive Streams. Only the generic method with output type `R` needs consideration of a type witness for the result type.

## 11. Common Mistakes When Using Type Witnesses

**Placing the type witness after the method name.** Valid Java syntax is `stream.<String>mapMulti(...)`, not `stream.mapMulti<String>(...)`.

**Choosing an R type incompatible with emitted values.** If you specify `<String>`, every value passed to the Consumer must be compatible with `String`. If you need to emit multiple subtypes, choose an appropriate supertype or interface.

**Thinking every mapMulti call requires a type witness.** The compiler can infer the result type from the lambda and context. Specify it explicitly when you need clarity or to resolve an inference error.

**Using a cast instead of a type witness.** A cast acts on an expression; a type witness specifies a generic method's type argument. The two mechanisms do not replace each other.

**Assuming var specifies the result type.** `var` takes its type from the expression on the right-hand side. If you want the Stream to have a specific element type, use a type witness or an appropriate target-type context.

**Confusing a type witness with data conversion.** A type witness specifies a type at compile time. Convert values yourself before emitting if the source data type differs from the desired output type.

## 12. Key Takeaways

- `mapMulti` has a generic result type `R`, emitted through `Consumer<R>`.
- The mapper returns `void`, so result type inference is sometimes less obvious than with `map`.
- Write `.<String>mapMulti(...)` to explicitly specify the output element type.
- A type witness is especially useful when type `R` is unclear from the emission branches, when a common type is needed for multiple subtypes, or when there is no clear target-type context.
- You can declare the mapper as `BiConsumer<T, Consumer<R>>` to fix the type via a variable.
- A type witness is compile-time type information, not a cast or data conversion.
- The `mapMultiToInt`, `mapMultiToLong`, and `mapMultiToDouble` variants already have fixed output types and do not need a type witness for `R`.

Once you understand the placement and purpose of a type witness, you can control the resulting Stream type right at the `mapMulti` call, making pipelines clearer and easier to maintain.
