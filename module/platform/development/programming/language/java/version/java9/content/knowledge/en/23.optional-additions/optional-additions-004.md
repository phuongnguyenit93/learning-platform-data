# Converting Optional to a Stream with `stream()`

## Objective

Java 9 added the `Optional.stream()` method to convert a value that may or may not be present into a `Stream`. If the `Optional` contains a value, the resulting `Stream` has exactly one element; if the `Optional` is empty, the resulting `Stream` has no elements.

This mechanism is especially useful when a `Stream` pipeline produces multiple `Optional` instances. Instead of checking each `Optional` and manually adding values to a `Collection`, you can use `flatMap(Optional::stream)` to discard empty `Optional` instances and flatten the present values into a regular `Stream`.

## 1. What Is `Optional.stream()`?

For `Optional<T>`, the method:

~~~java
Stream<T> stream()
~~~

returns a sequential `Stream`:

- `Optional` with a value: a `Stream` containing exactly that value.
- Empty `Optional`: an empty `Stream` containing no elements.
- The inner value is neither modified nor copied into a different object.

Example:

~~~java
Optional<String> present = Optional.of("Java 9");
Optional<String> empty = Optional.empty();

System.out.println(present.stream().toList());
System.out.println(empty.stream().toList());
~~~

Output:

~~~text
[Java 9]
[]
~~~

You can think of `Optional` as a structure holding at most one value, while `Stream` can represent zero, one, or many values. `Optional.stream()` bridges a 0..1 structure to a 0..1 `Stream`.

This method has been available since Java 9. The example uses `Stream.toList()`, which requires Java 16 or later; for Java 9 through Java 15, you can use `collect(Collectors.toList())`.

## 2. Why Convert `Optional` to `Stream`?

A common situation is processing an input list in which each element is converted into an `Optional`. The following snippet illustrates the intermediate data type; `parseInteger` is a conversion function returning `Optional<Integer>`:

~~~java
List<String> inputs = List.of("10", "20", "invalid", "30");

Stream<Optional<Integer>> parsed = inputs.stream()
        .map(value -> parseInteger(value));
~~~

After the `map` operation, the data type is `Stream<Optional<Integer>>`, not `Stream<Integer>`. Each element is still an `Optional`, even when that `Optional` is empty.

If you want to continue computing on the valid numbers, you need to convert each `Optional` into a `Stream` and flatten the substreams:

~~~java
List<Integer> numbers = inputs.stream()
        .map(value -> parseInteger(value))
        .flatMap(Optional::stream)
        .toList();
~~~

The result contains only the successfully parsed numbers. Empty `Optional.empty()` instances contribute an empty `Stream`, so they produce no elements in the output.

### Processing Flow

~~~text
List<String>
    |
    v
map(parseInteger)
    |
    v
Stream<Optional<Integer>>
    |
    v
flatMap(Optional::stream)
    |
    v
Stream<Integer>
    |
    v
collect / toList / sum / reduce
~~~

`flatMap(Optional::stream)` is the key part: it converts each `Optional` into a 0..1-element `Stream` and merges the substreams into a single flat `Stream`.

## 3. Distinguishing `map` and `flatMap` When Working with `Optional`

This is the most common mistake when converting `Optional` to `Stream`.

### Using `map(Optional::stream)`

~~~java
Stream<Stream<String>> nested = optionals.stream()
        .map(Optional::stream);
~~~

`map` only transforms each element. Because the passed function returns `Stream<String>`, the result becomes `Stream<Stream<String>>`. The substreams remain nested inside.

### Using `flatMap(Optional::stream)`

~~~java
Stream<String> flattened = optionals.stream()
        .flatMap(Optional::stream);
~~~

`flatMap` extracts elements from each substream and merges them. The result is a flat `Stream<String>`.

| Expression | Result type | Meaning |
|---|---|---|
| `map(Optional::stream)` | `Stream<Stream<T>>` | Creates nested `Stream`s |
| `flatMap(Optional::stream)` | `Stream<T>` | Flattens and discards empty `Optional`s |
| `map(Optional::get)` | `Stream<T>` | Directly retrieves the value; may throw `NoSuchElementException` on an empty `Optional` |

Do not use `map(Optional::get)` as a replacement for `flatMap`. Even a single empty `Optional` can cause the pipeline to fail when a terminal operation consumes that element.

## 4. Example: Filtering and Converting Multiple Values

Suppose the input data consists of numeric strings, but some strings are invalid or contain non-positive numbers. We want to keep only positive integers.

~~~java
private static Optional<Integer> parsePositiveInt(String text) {
    try {
        int value = Integer.parseInt(text);
        return value > 0 ? Optional.of(value) : Optional.empty();
    } catch (NumberFormatException ex) {
        return Optional.empty();
    }
}
~~~

The function above returns a present `Optional` when parsing succeeds and the number is positive; invalid cases return `Optional.empty()`.

Pipeline using this function:

~~~java
List<Integer> values = rawValues.stream()
        .map(OptionalStreamDemo::parsePositiveInt)
        .flatMap(Optional::stream)
        .toList();
~~~

After `flatMap`, subsequent operations work directly with `Integer`. You can continue filtering, sorting, summing, or grouping without manually unwrapping `Optional`s.

## 5. Combining with Other `Stream` Operations

After converting `Optional` to `Stream`, regular `Stream` operations can be used.

### Filtering Values

~~~java
List<String> names = optionals.stream()
        .flatMap(Optional::stream)
        .filter(name -> name.length() >= 4)
        .toList();
~~~

Empty `Optional`s are removed during flattening; `filter` further keeps only names with at least four characters.

### Transforming Values

~~~java
List<String> labels = optionals.stream()
        .flatMap(Optional::stream)
        .map(String::toUpperCase)
        .toList();
~~~

`map` operates on the actual value, not on the `Optional`.

### Computing a Sum

~~~java
int total = optionalNumbers.stream()
        .flatMap(Optional::stream)
        .mapToInt(Integer::intValue)
        .sum();
~~~

Empty `Optional`s contribute no numbers. `mapToInt` converts `Stream<Integer>` to `IntStream` to compute the sum without manually adding each value.

### Combining with `findFirst` and `findAny`

~~~java
Optional<String> firstName = optionals.stream()
        .flatMap(Optional::stream)
        .findFirst();
~~~

`findFirst` returns a new `Optional` because a search result may still not exist. Converting `Optional` to `Stream` does not eliminate the possibility that the final result is empty.

## 6. Primitive `Optional` Types Also Support `stream()`

Java 9 also added the `stream()` method to the three specialized `Optional` types:

| Optional type | Returned Stream type |
|---|---|
| `OptionalInt` | `IntStream` |
| `OptionalLong` | `LongStream` |
| `OptionalDouble` | `DoubleStream` |

Example:

~~~java
OptionalInt maybeInt = OptionalInt.of(42);
OptionalLong maybeLong = OptionalLong.empty();
OptionalDouble maybeDouble = OptionalDouble.of(3.5);

System.out.println(maybeInt.stream().sum());
System.out.println(maybeLong.stream().count());
System.out.println(maybeDouble.stream().average().orElse(0.0));
~~~

Output:

~~~text
42
0
3.5
~~~

These primitive `Stream`s can use specialized operations such as `sum()`, `average()`, `min()`, and `max()` without converting through a wrapper `Stream` first.

If you are processing a `Stream<OptionalInt>`, you can write:

~~~java
IntStream values = optionalInts.stream()
        .flatMapToInt(OptionalInt::stream);
~~~

Similarly, `OptionalLong::stream` is used with `flatMapToLong`, and `OptionalDouble::stream` is used with `flatMapToDouble`.

## 7. `Optional.stream()` and `Stream.ofNullable()`

Java 9 also added `Stream.ofNullable(value)`. The two APIs are related but take different inputs:

- `optional.stream()` converts an `Optional` into a `Stream`.
- `Stream.ofNullable(value)` converts a possibly null reference into an empty `Stream` or a single-element `Stream`.

Example:

~~~java
Optional<String> optional = Optional.of("Java");
String nullable = null;

Stream<String> fromOptional = optional.stream();
Stream<String> fromNullable = Stream.ofNullable(nullable);
~~~

Both can produce an empty `Stream`, but `Optional` should not be confused with `null`. `Optional` expresses presence or absence explicitly; `Stream.ofNullable` is suitable when the data source is a nullable reference.

If the `Optional` variable itself is `null`, calling `optional.stream()` still causes a `NullPointerException`. The standard `Optional` usage contract is not to use `null` to represent an absent `Optional`; use `Optional.empty()` instead.

## 8. Complete Runnable Example

File `OptionalStreamDemo.java`:

~~~java
import java.util.List;
import java.util.Optional;
import java.util.OptionalDouble;
import java.util.stream.Collectors;

public class OptionalStreamDemo {
    private static Optional<Integer> parsePositiveInt(String text) {
        try {
            int value = Integer.parseInt(text);
            return value > 0 ? Optional.of(value) : Optional.empty();
        } catch (NumberFormatException ex) {
            return Optional.empty();
        }
    }

    public static void main(String[] args) {
        List<String> rawValues = List.of("12", "abc", "0", "30", "7");

        List<Integer> parsed = rawValues.stream()
                .map(OptionalStreamDemo::parsePositiveInt)
                .flatMap(Optional::stream)
                .toList();

        int sum = parsed.stream()
                .mapToInt(Integer::intValue)
                .sum();

        List<String> words = List.of("java", " ", "stream");

        List<String> nonBlankWords = words.stream()
                .map(String::trim)
                .map(value -> value.isEmpty()
                        ? Optional.<String>empty()
                        : Optional.of(value))
                .flatMap(Optional::stream)
                .map(String::toUpperCase)
                .collect(Collectors.toList());

        OptionalDouble average = parsed.stream()
                .mapToInt(Integer::intValue)
                .average();

        System.out.println("parsed: " + parsed);
        System.out.println("sum: " + sum);
        System.out.println("non-blank: " + nonBlankWords);
        System.out.println("average: " + average.orElse(0.0));
        System.out.println("empty stream count: "
                + Optional.<String>empty().stream().count());
    }
}
~~~

Compile and run with JDK 17 or later:

~~~bash
javac --release 17 OptionalStreamDemo.java
java OptionalStreamDemo
~~~

Standard output:

~~~text
parsed: [12, 30, 7]
sum: 49
non-blank: [JAVA, STREAM]
average: 16.333333333333332
empty stream count: 0
~~~

The example demonstrates two scenarios:

1. Parsing numeric strings into `Optional<Integer>`, then flattening to keep only valid positive integers.
2. Normalizing strings, representing empty strings with `Optional.empty()`, then flattening and converting the remaining values to uppercase.

`average()` returns an `OptionalDouble` because the `Stream` may have no elements. `orElse(0.0)` supplies a fallback value when there are no numbers to average.

## 9. Common Mistakes

| Mistake | Why it is wrong | How to fix |
|---|---|---|
| Using `map(Optional::stream)` when wanting `Stream<T>` | The result is `Stream<Stream<T>>` | Use `flatMap(Optional::stream)` |
| Using `map(Optional::get)` | An empty `Optional` causes `NoSuchElementException` | Flatten with `flatMap(Optional::stream)` |
| Thinking `Optional.stream()` always produces one element | `Optional.empty()` produces an empty `Stream` | Check the result and handle the zero-element case |
| Calling `stream()` on a `null` `Optional` | A `null` reference causes `NullPointerException` | Do not use `null` as an `Optional`; use `Optional.empty()` |
| Reusing a `Stream` after a terminal operation | The `Stream` has already been consumed | Create a new pipeline or `Stream` |
| Unnecessarily converting primitive `Optional`s to wrapper `Stream`s | May introduce boxing | Use `OptionalInt`/`Long`/`Double` and `flatMapToInt`/`Long`/`Double` when appropriate |
| Using `Stream` for a single `Optional` without needing a pipeline | Creates unnecessary processing structure | Use `ifPresent`, `ifPresentOrElse`, `map`, `orElse`, or `orElseGet` as appropriate |

## 10. When Should You Use `Optional.stream()`?

Use it when:

- You have a `Stream<Optional<T>>` and need to extract the present values into a `Stream<T>`.
- Each input element may produce zero or one result.
- You want to combine `Optional` with `filter`, `map`, `sorted`, `distinct`, `collect`, or other `Stream` operations.
- You want to avoid manually managing a mutable `Collection` and avoid calling `get()` on empty `Optional`s.
- You are working with `OptionalInt`, `OptionalLong`, or `OptionalDouble` and want to use primitive `Stream` operations.

There is no need to convert a single `Optional` into a `Stream` if you only want to perform an action or obtain a fallback value. In that case, `ifPresent`, `ifPresentOrElse`, `orElse`, `orElseGet`, or `map` is usually more direct and readable.

## 11. Summary Checklist

- `Optional.stream()` has been available since Java 9.
- A present `Optional` creates a single-element `Stream`; an empty `Optional` creates an empty `Stream`.
- Use `flatMap(Optional::stream)` to turn `Stream<Optional<T>>` into `Stream<T>`.
- `map(Optional::stream)` creates nested `Stream`s rather than flattening.
- Avoid `Optional.get()` in pipelines when an `Optional` may be empty.
- `OptionalInt`, `OptionalLong`, and `OptionalDouble` also have `stream()` returning the corresponding primitive `Stream`.
- Distinguish `Optional.stream()` from `Stream.ofNullable()`.
- Do not use `null` to represent an empty `Optional`.
- Each `Stream` can only be consumed once.
- Choose the `Optional` API directly if `Stream` operations are not needed.

`Optional.stream()` naturally connects the model of possibly absent values with `Stream`. When combined properly with `flatMap`, pipelines can process multiple optional results without nesting `Optional`s, writing manual emptiness checks, or making unsafe `get()` calls.
