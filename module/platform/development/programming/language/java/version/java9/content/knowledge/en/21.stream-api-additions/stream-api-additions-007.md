# Creating Potentially Empty Streams with Stream.ofNullable

`Stream.ofNullable(value)` is a method added in Java 9 to turn a possibly `null` value into a safe Stream: if the value is non-null, the result is a sequential stream containing that single element; if the value is null, the result is an empty stream. This allows code to feed an optional value into a Stream pipeline without manually writing an `if (value == null)` branch.

This method is especially useful when input data may be missing, when concatenating a single value onto an existing pipeline, or when turning a nullable container into a stream of elements. Be sure to distinguish clearly between a null container and a container that holds null elements.

## 1. Syntax and Contract of ofNullable

API signature:

~~~java
static <T> Stream<T> ofNullable(T t)
~~~

Usage:

~~~java
Stream<String> present = Stream.ofNullable("Java");
Stream<String> absent = Stream.ofNullable((String) null);
~~~

Result:

- `present` contains one element, the string `"Java"`.
- `absent` is an empty Stream containing no elements.
- Both are sequential Streams and can continue to be combined with operations such as `map`, `filter`, `flatMap`, or `forEach`.

This can be understood as equivalent to the logic:

~~~java
value == null ? Stream.empty() : Stream.of(value)
~~~

That is only a behavioral explanation. When writing code, using `Stream.ofNullable(value)` directly expresses intent more clearly.

If passing a null literal directly, provide a target type or cast so the code stays readable and avoids type-inference issues in complex expressions:

~~~java
Stream<String> empty = Stream.ofNullable(null);
Stream<String> alsoEmpty = Stream.ofNullable((String) null);
~~~

## 2. Distinguishing ofNullable, of, and empty

These three ways of creating a Stream behave differently when the input is null:

| Creation method | Input | Result |
|---|---|---|
| `Stream.ofNullable(value)` | Non-null | Stream with exactly one element |
| `Stream.ofNullable(value)` | null | Empty stream |
| `Stream.of(value)` | Non-null | Stream with exactly one element |
| `Stream.of((String) null)` | Explicitly cast null | Stream with one null element |
| `Stream.empty()` | No input needed | Empty stream |

The key distinction is that `Stream.ofNullable(null)` represents "no element", whereas `Stream.of((String) null)` represents "one element whose value is null".

These two states are not identical. In many pipelines, a null element can cause failures in downstream operations. For example, `findFirst()` throws `NullPointerException` if the selected element is null, because its result is represented by Optional and Optional cannot hold null.

~~~java
long emptyCount = Stream.ofNullable((String) null).count(); // 0
long nullCount = Stream.of((String) null).count();          // 1
~~~

If the business meaning of null is "no data", use `ofNullable`. If null is a value that must be preserved and handled explicitly, use a data model that represents that state clearly instead of accidentally turning null into an empty stream.

## 3. Feeding a Nullable Value into a Pipeline

Suppose a method returns a username that may be null. You can turn the result into a Stream and process it with the same pipeline:

~~~java
String findDisplayName() {
    return "An";
}

Stream.ofNullable(findDisplayName())
    .map(String::trim)
    .filter(name -> !name.isEmpty())
    .map(String::toUpperCase)
    .forEach(System.out::println);
~~~

If the method returns null, an empty Stream is created. Intermediate operations receive no elements and the terminal action is not invoked for that element.

This style fits well when downstream processing is already structured as a pipeline. If you only need a simple conditional branch or a default value, a conditional statement or `Optional` may be easier to read. There is no need to force every null check into a Stream.

### Combining Multiple Nullable Sources

Multiple optional values can be joined into a single stream:

~~~java
Stream<String> names = Stream.concat(
    Stream.ofNullable(primaryName),
    Stream.ofNullable(backupName)
);
~~~

If either value is null, its corresponding source contributes zero elements. If both are non-null, the result has two elements in order: primary followed by backup.

`Stream.ofNullable` can be used multiple times in `Stream.concat`, or combined with `flatMap` when the data source is already a Stream.

## 4. Handling Nullable Containers

A nullable collection differs from a non-null collection that contains null elements. To convert a nullable collection into a stream of elements:

~~~java
Collection<String> maybeNames = loadNames();

Stream<String> names = Stream.ofNullable(maybeNames)
    .flatMap(Collection::stream);
~~~

If `maybeNames` is null, `Stream.ofNullable` creates an empty stream; `Collection::stream` is not called. If the collection exists, its elements enter the pipeline.

Similarly for arrays:

~~~java
String[] maybeTags = loadTags();

Stream<String> tags = Stream.ofNullable(maybeTags)
    .flatMap(Arrays::stream);
~~~

Note carefully: `Stream.ofNullable(maybeTags)` on its own creates a Stream with one element—the entire array—when the array is non-null. It does not automatically split the array into individual elements. `flatMap(Arrays::stream)` is what turns the array's elements into elements of the resulting stream.

If you need to distinguish a non-existent container from an empty container, handle that state at the business-logic layer. Once both are converted to a Stream, both can produce an empty stream and information about the cause is no longer preserved in the result.

## 5. Removing Null Elements Inside a Stream

`Stream.ofNullable(collection)` only handles the case where the collection itself is null. It does not automatically remove null elements inside the collection.

Example:

~~~java
List<String> names = Arrays.asList("An", null, "Binh");

Stream<String> allElements = names.stream();
~~~

The stream above still has a null element in the middle. To skip null elements, you can use either approach:

~~~java
Stream<String> withoutNulls = names.stream()
    .filter(Objects::nonNull);
~~~

Or:

~~~java
Stream<String> withoutNulls = names.stream()
    .flatMap(Stream::ofNullable);
~~~

Both approaches keep non-null elements in encounter order. Using `flatMap(Stream::ofNullable)` directly expresses converting each nullable value into zero or one element in the output stream.

Do not confuse this operation with handling a nullable collection. If both the collection and its elements may be null, you can combine both steps:

~~~java
Stream<String> safeNames = Stream.ofNullable(maybeNames)
    .flatMap(Collection::stream)
    .flatMap(Stream::ofNullable);
~~~

## 6. Combining with Optional.stream()

Java 9 also added `Optional.stream()`. This method converts an Optional into a Stream:

- Present Optional: Stream containing one element.
- Empty Optional: empty Stream.

~~~java
Optional<String> selectedName = findName();

Stream<String> nameStream = selectedName.stream();
~~~

For a direct nullable value, `Stream.ofNullable(value)` is usually more concise. For data already modeled as an Optional, using `optional.stream()` matches the existing data type.

A useful case is flattening a list of Optionals:

~~~java
List<Optional<String>> results = List.of(
    Optional.of("Java"),
    Optional.empty(),
    Optional.of("Stream")
);

List<String> values = results.stream()
    .flatMap(Optional::stream)
    .toList();
~~~

The result is the list `[Java, Stream]`. Empty Optionals contribute zero elements.

Distinguish `map` and `flatMap`:

- `map(Optional::stream)` produces a Stream of Streams, i.e. a nested structure.
- `flatMap(Optional::stream)` flattens the contents of the inner Streams into a single stream.

## 7. Laziness and Stream Lifecycle

`Stream.ofNullable(value)` creates the Stream object immediately when the method is called. Intermediate operations like `map`, `filter`, and `flatMap` execute lazily; they only process elements when a terminal operation like `count`, `collect`, `toList`, or `forEach` runs.

Example:

~~~java
Stream.ofNullable("Java")
    .map(value -> {
        System.out.println("map: " + value);
        return value.toUpperCase();
    });

System.out.println("pipeline created");
~~~

The snippet above only prints `pipeline created`. There is no `map: Java` line because no terminal operation has consumed the Stream.

When `forEach(System.out::println)` is added, the pipeline executes. Each Stream should only be consumed once; after a terminal operation, do not reuse that Stream in another pipeline.

In addition, the expression passed to `ofNullable` is still evaluated before the method is invoked. If computing that value throws an exception, `ofNullable` does not catch or convert that exception into an empty Stream:

~~~java
Stream.ofNullable(loadValue()); // loadValue() can still throw an exception
~~~

`ofNullable` only handles a null value it receives; it does not handle exceptions from producing the argument or from downstream operations.

## 8. Runnable Java Example

The following example demonstrates nullable values, the difference between an empty Stream and a null element, nullable containers, null elements inside a collection, and Optional.stream().

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.Optional;
import java.util.stream.Stream;

public class StreamOfNullableExamples {
    public static void main(String[] args) {
        singleValues();
        nullableContainer();
        nullElements();
        optionalValues();
    }

    private static void singleValues() {
        System.out.println("-- nullable value --");
        Stream.ofNullable("Java").forEach(System.out::println);
        System.out.println("null count="
            + Stream.ofNullable((String) null).count());
        System.out.println("explicit null element count="
            + Stream.of((String) null).count());
    }

    private static void nullableContainer() {
        System.out.println("-- nullable array --");
        String[] words = {"Java", "Stream"};
        String[] missing = null;

        Stream.ofNullable(words)
            .flatMap(Arrays::stream)
            .forEach(System.out::println);

        System.out.println("missing array count="
            + Stream.ofNullable(missing)
                .flatMap(Arrays::stream)
                .count());
    }

    private static void nullElements() {
        System.out.println("-- null elements --");
        List<String> words = Arrays.asList("A", null, "B");

        words.stream()
            .flatMap(Stream::ofNullable)
            .forEach(System.out::println);
    }

    private static void optionalValues() {
        System.out.println("-- optional stream --");
        Optional<String> present = Optional.of("Java");
        Optional<String> empty = Optional.empty();

        Stream.concat(present.stream(), empty.stream())
            .forEach(System.out::println);
    }
}
~~~

Save in `StreamOfNullableExamples.java`, then compile and run with Java 17 or later:

~~~shell
javac --release 17 -Xlint:all StreamOfNullableExamples.java
java StreamOfNullableExamples
~~~

Exact stdout output:

~~~text
-- nullable value --
Java
null count=0
explicit null element count=1
-- nullable array --
Java
Stream
missing array count=0
-- null elements --
A
B
-- optional stream --
Java
~~~

Analysis:

1. `Stream.ofNullable("Java")` creates a one-element stream, so Java is printed.
2. `Stream.ofNullable((String) null)` creates an empty stream, so count is 0.
3. `Stream.of((String) null)` creates a stream with one null element, so count is 1. Do not call `findFirst()` on this stream if you want to avoid NullPointerException.
4. The non-null `words` array is split into two elements via `flatMap(Arrays::stream)`. The null `missing` array contributes zero elements.
5. `flatMap(Stream::ofNullable)` removes the null element in the middle of the collection and retains A, B.
6. A present Optional yields one element; an empty Optional yields an empty stream.

## 9. Common Mistakes

- **Using `Stream.of(value)` for a potentially null value:** can produce a stream containing null. Use `Stream.ofNullable(value)` when null means no element.
- **Thinking `ofNullable(array)` splits the array automatically:** false. It creates a one-element stream containing the array itself; use `flatMap(Arrays::stream)` to obtain the elements inside.
- **Thinking handling a nullable collection also removes null elements inside it:** false. You must filter or add another `flatMap(Stream::ofNullable)` step.
- **Using `map` when intending to concatenate inner Streams:** creates a nested Stream structure. Use `flatMap` to flatten.
- **Assuming ofNullable catches any NullPointerException:** false. It only handles a null argument; exceptions from argument evaluation or the pipeline still propagate.
- **Reusing a Stream after a terminal operation:** the Stream has already been consumed; create a new Stream from the source if you need to process it again.
- **Treating an empty stream and a stream with one null element as identical:** false. Element count, terminal operation behavior, and data semantics differ.

## 10. When Should You Use Stream.ofNullable?

Use `Stream.ofNullable` when a single value may be null and the next processing step naturally fits a Stream pipeline. Use `Stream.ofNullable(container).flatMap(...)` when the collection or array itself may be null. Use `flatMap(Stream::ofNullable)` when you want to remove null elements from an existing stream.

If you need to represent the presence or absence of a value in an API, `Optional<T>` may describe that intent better. If you need to return multiple elements, a collection or Stream is more suitable. Choose data types according to business semantics, then use `ofNullable` at the boundary where a nullable value needs to enter a pipeline.

## 11. Official References

- [Stream — Java SE 25 API, ofNullable(T)](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html#ofNullable(T)): contract and behavior of `Stream.ofNullable`.
- [Optional — Java SE 25 API, stream()](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Optional.html#stream()): converting an Optional into an empty or single-element Stream.
- [Stream — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html): intermediate operations, terminal operations, laziness, and Stream lifecycle.
- [Dev.java — Stream API](https://dev.java/learn/api/streams/): current guide on pipelines, intermediate operations, and terminal operations.
