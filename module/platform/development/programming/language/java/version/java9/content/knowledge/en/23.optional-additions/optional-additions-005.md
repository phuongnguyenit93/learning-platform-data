# Flattening a Collection of Optionals in a Java Stream

## Objective

In Java, **Optional<T>** represents a value that may be present or absent. When a collection or `Stream` contains multiple `Optional`s, we often want to discard the empty ones and obtain a `Stream` containing the present values directly.

Since Java 9, **Optional.stream()** provides the standard way to convert an `Optional` into a `Stream` with 0 or 1 element. Combined with **Stream.flatMap()**, we can flatten **Stream<Optional<T>>** into **Stream<T>** without having to write conditional checks for each `Optional`.

This approach remains the current API in Java 17+. Java also provides **OptionalInt.stream()**, **OptionalLong.stream()**, and **OptionalDouble.stream()** to handle the corresponding primitive values.

## 1. Why Flatten Optionals?

An `Optional` has two states:

- **Optional.of(value)**: contains a non-null value.
- **Optional.empty()**: contains no value.

When multiple `Optional`s are placed in a `Stream`, the data type is **Stream<Optional<T>>**. Each element of the `Stream` is still an `Optional` wrapper, not the `T` value directly.

For example, a list might contain found names and non-existent names:

```java
List<Optional<String>> names = List.of(
        Optional.of("Ada"),
        Optional.empty(),
        Optional.of("Linus"));
```

If we want to obtain a `Stream<String>` containing only the names actually present, we need to do two things:

1. Convert each `Optional` into a `Stream`: a present `Optional` creates a single-element `Stream`; an empty `Optional` creates an empty `Stream`.
2. Concatenate those substreams into a single `Stream`.

That is precisely the job of **Optional.stream()** and **Stream.flatMap()**.

## 2. How Does `Optional.stream()` Work?

**Optional.stream()** was added in Java 9. The method returns a sequential `Stream`:

- If the `Optional` contains a value, the `Stream` has exactly one element, which is that value.
- If the `Optional` is empty, the `Stream` has no elements.

Example:

```java
Optional<String> present = Optional.of("Java");
Optional<String> absent = Optional.empty();

System.out.println(present.stream().count());
System.out.println(absent.stream().count());
```

Stdout:

```text
1
0
```

`Optional.stream()` does not generate a default value for the empty case. It represents the empty case using `Stream.empty()`, so subsequent operations can skip it naturally.

You can use `Optional.stream()` standalone to continue processing a possibly absent value with `Stream` operations:

```java
Optional<String> candidate = Optional.of("  Java  ");

List<String> result = candidate.stream()
        .map(String::trim)
        .filter(text -> !text.isEmpty())
        .toList();
```

If the `Optional` is empty, `map` and `filter` receive no elements and the result is an empty list.

## 3. What Is `Stream.flatMap()` Used For?

**map()** transforms each input element into exactly one output element. If the mapping function returns a `Stream`, the result will be a `Stream` containing substreams.

Example:

```java
Stream<Optional<String>> optionals = Stream.of(
        Optional.of("Ada"),
        Optional.empty(),
        Optional.of("Linus"));

Stream<Stream<String>> nested = optionals.map(Optional::stream);
```

The result type is **Stream<Stream<String>>**. We do not yet have a flat `Stream<String>`; the substreams are still elements inside the outer `Stream`.

**flatMap()** solves this. For each element, the mapping function returns a `Stream`; `flatMap` extracts the elements from each substream and concatenates them into a single result `Stream`.

General signature:

```java
<R> Stream<R> flatMap(
        Function<? super T, ? extends Stream<? extends R>> mapper)
```

When used with `Optional`:

```java
List<String> names = Stream.of(
            Optional.of("Ada"),
            Optional.empty(),
            Optional.of("Linus"))
        .flatMap(Optional::stream)
        .toList();
```

Output:

```text
[Ada, Linus]
```

Each `Optional` is mapped to a `Stream` of 0 or 1 element. `flatMap` concatenates all those elements, so `Optional.empty()` contributes 0 elements and produces neither `null` nor a default value.

## 4. Common Idiom: `flatMap(Optional::stream)`

For a data source of type **Stream<Optional<T>>**, the following expression is the standard pattern:

```java
streamOfOptionals
        .flatMap(Optional::stream)
```

The result has type **Stream<T>**.

You can read the expression step by step:

1. The outer `Stream` passes each `Optional` in turn to the mapper.
2. `Optional.stream()` returns a single-element `Stream` or an empty `Stream`.
3. `flatMap` extracts the elements inside the substreams.
4. Present values are concatenated in the encounter order of the source `Stream` when the source is ordered.
5. Empty `Optional`s contribute no elements.

This is a concise, type-safe way to discard empty `Optional`s when you want to work directly with the inner values.

### Comparing `map` and `flatMap`

| Expression | Result type | Meaning |
|---|---|---|
| **map(Optional::stream)** | **Stream<Stream<T>>** | Creates one substream per `Optional` |
| **flatMap(Optional::stream)** | **Stream<T>** | Flattens the substreams into a single `Stream` |
| **filter(Optional::isPresent)** | **Stream<Optional<T>>** | Keeps the `Optional` wrappers that hold a value |
| **filter(Optional::isPresent).map(Optional::orElseThrow)** | **Stream<T>** | Filters and then extracts the value from the remaining `Optional`s |

The `filter` combined with `map` approach also works, but **flatMap(Optional::stream)** directly expresses turning 0/1 values into a stream of elements without splitting out a separate state-checking step.

## 5. Practical Example: Looking Up Data That May Not Exist

A lookup method often returns `Optional<T>` to represent that data may or may not be found. When you need to look up multiple IDs and keep only the emails that actually exist, you can combine a method reference with `flatMap(Optional::stream)`.

The following complete example is compatible with Java 9 or later. The `findEmail` method is declared directly inside the `EmailLookupDemo` class, so the method reference uses the concrete class name with no placeholder needed:

```java
import java.util.Arrays;
import java.util.List;
import java.util.Optional;

public class EmailLookupDemo {
    private static Optional<String> findEmail(String userId) {
        switch (userId) {
            case "u1":
                return Optional.of("ada@example.com");
            case "u2":
                return Optional.empty();
            case "u3":
                return Optional.of("linus@example.com");
            default:
                return Optional.empty();
        }
    }

    public static void main(String[] args) {
        List<String> userIds = Arrays.asList("u1", "u2", "u3", "unknown");

        List<String> emails = userIds.stream()
                .map(EmailLookupDemo::findEmail)
                .flatMap(Optional::stream)
                .toList();

        System.out.println(emails);
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac --release 17 EmailLookupDemo.java
java EmailLookupDemo
```

Stdout output:

```text
[ada@example.com, linus@example.com]
```

The result contains only the emails of `u1` and `u3`. `u2` and `unknown` return `Optional.empty()`, so each empty element contributes 0 elements to the `Stream` after flattening.

This approach is useful when looking up caches or repositories, parsing potentially invalid data, converting strings that may fail, or extracting optional attributes from collection elements. If the lookup method resides in another class, use a method reference to the actual class or a lambda matching the method signature.

## 6. Flattening Optionals for Primitive Types

Java has three specialized `Optional` types for primitive numeric types:

| Optional type | Held value | `stream` method |
|---|---|---|
| **OptionalInt** | **int** | Returns an **IntStream** with 0 or 1 element |
| **OptionalLong** | **long** | Returns a **LongStream** with 0 or 1 element |
| **OptionalDouble** | **double** | Returns a **DoubleStream** with 0 or 1 element |

These `stream()` methods were also added in Java 9.

When the source is a `Stream` containing primitive `Optional`s, use the matching specialized `flatMap` method:

- **Stream<OptionalInt>.flatMapToInt(OptionalInt::stream)**
- **Stream<OptionalLong>.flatMapToLong(OptionalLong::stream)**
- **Stream<OptionalDouble>.flatMapToDouble(OptionalDouble::stream)**

Example:

```java
List<OptionalInt> scores = List.of(
        OptionalInt.of(10),
        OptionalInt.empty(),
        OptionalInt.of(30));

int total = scores.stream()
        .flatMapToInt(OptionalInt::stream)
        .sum();

System.out.println(total);
```

Stdout:

```text
40
```

Similarly, with `OptionalLong`:

```java
List<OptionalLong> ids = List.of(
        OptionalLong.of(100L),
        OptionalLong.empty(),
        OptionalLong.of(300L));

long total = ids.stream()
        .flatMapToLong(OptionalLong::stream)
        .sum();
```

With `OptionalDouble`:

```java
List<OptionalDouble> readings = List.of(
        OptionalDouble.of(1.5),
        OptionalDouble.empty(),
        OptionalDouble.of(2.5));

double average = readings.stream()
        .flatMapToDouble(OptionalDouble::stream)
        .average()
        .orElse(0.0);
```

Using `flatMapToInt`, `flatMapToLong`, and `flatMapToDouble` keeps the data as a primitive stream, which is suitable when you need `sum`, `average`, `min`, `max`, or other numeric operations without boxing into `Integer`, `Long`, or `Double`.

## 7. Complete Java Example

The following example demonstrates both object `Optional`s and the three primitive `Optional`s. The code uses `List.of()` and `Stream.toList()`, so it runs on Java 17+.

Create the file **FlattenOptionalsDemo.java**:

```java
import java.util.List;
import java.util.Optional;
import java.util.OptionalDouble;
import java.util.OptionalInt;
import java.util.OptionalLong;
import java.util.stream.Stream;

public class FlattenOptionalsDemo {
    public static void main(String[] args) {
        List<Optional<String>> values = List.of(
                Optional.of("Ada"),
                Optional.empty(),
                Optional.of("Linus"),
                Optional.of("Grace"));

        List<String> present = values.stream()
                .flatMap(Optional::stream)
                .toList();
        System.out.println("present: " + present);

        List<String> normalized = values.stream()
                .map(value -> value.orElse("(missing)"))
                .toList();
        System.out.println("normalized: " + normalized);

        List<OptionalInt> scores = List.of(
                OptionalInt.of(10), OptionalInt.empty(), OptionalInt.of(30));
        int scoreTotal = scores.stream()
                .flatMapToInt(OptionalInt::stream)
                .sum();
        System.out.println("score total: " + scoreTotal);

        List<OptionalLong> ids = List.of(
                OptionalLong.of(100L), OptionalLong.empty(), OptionalLong.of(300L));
        long idTotal = ids.stream()
                .flatMapToLong(OptionalLong::stream)
                .sum();
        System.out.println("id total: " + idTotal);

        List<OptionalDouble> readings = List.of(
                OptionalDouble.of(1.5), OptionalDouble.empty(), OptionalDouble.of(2.5));
        double average = readings.stream()
                .flatMapToDouble(OptionalDouble::stream)
                .average()
                .orElse(0.0);
        System.out.println("reading average: " + average);

        long nonBlankCount = Stream.of("one", " ", "three")
                .map(String::trim)
                .map(text -> text.isEmpty()
                        ? Optional.<String>empty()
                        : Optional.of(text))
                .flatMap(Optional::stream)
                .count();
        System.out.println("nonblank count: " + nonBlankCount);
    }
}
```

Compile and run:

```bash
javac FlattenOptionalsDemo.java
java FlattenOptionalsDemo
```

Exact stdout:

```text
present: [Ada, Linus, Grace]
normalized: [Ada, (missing), Linus, Grace]
score total: 40
id total: 400
reading average: 2.0
nonblank count: 2
```

Explanation:

- **present** contains only the values actually present; `Optional.empty()` is removed in the `flatMap` step.
- **normalized** keeps one element per input by replacing the empty case with the string `"(missing)"`. This is a different way of handling it compared to flattening because the output element count remains equal to the input `Optional` count.
- **score total**, **id total**, and **reading average** use primitive streams to compute results directly.
- **nonBlankCount** demonstrates creating `Optional`s from processed results and then flattening the non-empty values.

## 8. `Optional.flatMap` and `Stream.flatMap` Are Two Different Operations

The two methods share the same name but operate on two different abstractions:

| Method | Input | Mapping function returns | Result |
|---|---|---|---|
| **Optional.flatMap()** | One **Optional<T>** | **Optional<R>** | One `Optional`, without creating nested `Optional`s |
| **Stream.flatMap()** | One **Stream<T>** | **Stream<R>** for each element | One flattened `Stream` |

Example with `Optional.flatMap`:

```java
Optional<String> name = Optional.of("Ada");

Optional<String> normalized = name.flatMap(
        value -> value.isBlank()
                ? Optional.empty()
                : Optional.of(value.trim()));
```

This method transforms one `Optional` into another `Optional`. It does not process a collection of multiple `Optional`s.

Example with `Stream.flatMap`:

```java
Stream<Optional<String>> names = Stream.of(
        Optional.of("Ada"),
        Optional.empty());

Stream<String> flattened = names.flatMap(Optional::stream);
```

This method processes each `Optional` in the `Stream` and concatenates the values into a single `Stream`.

When a task specifies "flattening a collection of Optionals in a Stream", the operation to use is **Stream.flatMap(Optional::stream)**.

## 9. Empty Cases, `null`, and Ordering

### `Optional.empty()`

`Optional.empty()` is converted into an empty `Stream`. When `flatMap` processes an empty `Stream`, it adds no elements to the result.

If all `Optional`s are empty, the `Stream` after flattening is also empty. Terminal operations should account for this case:

- **count()** returns 0.
- **toList()** returns an empty list.
- **findFirst()** returns `Optional.empty()`.
- **average()** on a primitive stream returns `OptionalDouble.empty()`; use `orElse` or `orElseGet` if you want a fallback value.

### Null `Optional` References

A properly constructed `Optional` does not contain `null`; use `Optional.empty()` or `Optional.ofNullable(value)` to represent a possibly null value.

If an `Optional` object itself inside the `Stream` is `null`, **Optional::stream** will throw a `NullPointerException`. For example, `Stream.of(Optional.of("A"), null)` is not a valid `Optional` data source to pass directly to `flatMap(Optional::stream)`.

Normalize data as soon as you create the `Optional`:

```java
String raw = getPossiblyNullValue();
Optional<String> value = Optional.ofNullable(raw);
```

Then place the non-null `Optional` into the collection or `Stream`.

If an input system might necessarily contain `null` `Optional` references, establish a clear null-handling policy. You can handle it separately using a mapper with a null check, though in internal APIs you should maintain the invariant that an `Optional` reference itself is never `null`.

### Element Ordering

For a source `Stream` with an encounter order, `flatMap` preserves the order of elements emitted from each substream according to the source order. An `Optional` holds at most one element, so the remaining values appear in the order of the original `Optional`s.

Do not add `unordered()` if output ordering is a business requirement. With a parallel stream, output order is still preserved when the pipeline requires encounter order and uses an appropriate terminal operation, though parallel execution may change the timing of when mappers run.

## 10. When to Flatten vs. When to Use a Fallback Value

Choose the approach based on the meaning of the data:

- Use **flatMap(Optional::stream)** when you want to ignore absent cases and process a `Stream` consisting solely of present values.
- Use **map(optional -> optional.orElse(defaultValue))** when every input must produce exactly one result and empty cases need a fallback value.
- Use **filter(Optional::isPresent)** when you want to retain the `Optional` wrapper to handle state later; if you then need the value, you can follow `filter` with **Optional::orElseThrow**.
- Use **Optional.map()** when you only have a single `Optional` and want to transform the value inside it.
- Use **Optional.flatMap()** when the transformation of a value already returns an `Optional` and you want to avoid nested `Optional`s.

No single approach is right for every situation. Flattening reduces the number of elements when `Optional`s are empty; replacing with a default preserves the element count and carries a different business meaning.

## 11. Common Mistakes

1. **Using `map` instead of `flatMap`**: the result is `Stream<Stream<T>>`, not `Stream<T>`. Use `flatMap(Optional::stream)`.
2. **Confusing `Optional.stream()` with `Stream.of(optional)`**: `Stream.of(optional)` creates a `Stream` containing the `Optional` itself; it does not extract the inner value.
3. **Calling `get()` without checking**: `Optional.get()` throws `NoSuchElementException` if the `Optional` is empty. Use `stream()` when you want to skip empty cases, or use `orElse`/`orElseThrow` when you want to handle them explicitly.
4. **Confusing `Optional.flatMap` with `Stream.flatMap`**: one operates on a single `Optional`, while the other flattens substreams.
5. **Assuming a `null` `Optional` reference is equivalent to `Optional.empty()`**: `null` is an invalid reference; calling `stream()` on it causes `NullPointerException`.
6. **Using `flatMap` when one result is required for every input**: flattening drops empty elements. If you need to preserve positions or input count, map the `Optional` to an appropriate fallback value.
7. **Unnecessary boxing of numeric data**: for `OptionalInt`, `OptionalLong`, and `OptionalDouble`, use `flatMapToInt`, `flatMapToLong`, and `flatMapToDouble` to stay in primitive streams.
8. **Reusing an already consumed `Stream`**: a `Stream` is a single-use pipeline. After a terminal operation, create a new `Stream` from the source if you need to process it again.

## Conclusion

To flatten a `Stream` containing multiple `Optional`s, convert each `Optional` into a 0- or 1-element `Stream` with **Optional.stream()**, then use **Stream.flatMap(Optional::stream)**. The result is a `Stream` containing only present values, without the surrounding `Optional` wrapper and without needing manual checks on each element.

For primitive types, use **OptionalInt.stream()**, **OptionalLong.stream()**, and **OptionalDouble.stream()** together with **flatMapToInt**, **flatMapToLong**, and **flatMapToDouble**. Choose flattening when you want to skip absent values; choose a default value when business logic requires keeping one result per input.
