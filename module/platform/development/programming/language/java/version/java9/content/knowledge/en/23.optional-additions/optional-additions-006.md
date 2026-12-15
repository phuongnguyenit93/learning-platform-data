# `stream()` and `ifPresentOrElse()` on `OptionalInt`, `OptionalLong`, and `OptionalDouble`

Since Java 9, the three `Optional` types for primitive values—**OptionalInt**, **OptionalLong**, and **OptionalDouble**—include two useful methods: **stream()** and **ifPresentOrElse()**. One brings an optional value into a primitive `Stream` for use in pipelines; the other handles the present and empty cases separately.

These two APIs help keep code clear when working with integers, long integers, and floating-point numbers while preserving specialized primitive types to avoid unnecessary boxing.

## 1. The Three Primitive `Optional` Types

Java provides three specialized `Optional` types:

| Type | Held value | Corresponding stream type | Corresponding consumer |
|---|---|---|---|
| `OptionalInt` | `int` | `IntStream` | `IntConsumer` |
| `OptionalLong` | `long` | `LongStream` | `LongConsumer` |
| `OptionalDouble` | `double` | `DoubleStream` | `DoubleConsumer` |

Each type can be in one of two states:

- **Present:** currently holds a primitive value.
- **Empty:** holds no value.

The two states can be created using factory methods:

~~~java
OptionalInt present = OptionalInt.of(10);
OptionalInt empty = OptionalInt.empty();

OptionalLong longValue = OptionalLong.of(9_000_000_000L);
OptionalDouble decimalValue = OptionalDouble.of(3.14);
~~~

These types are designed to represent a result that may not exist without resorting to `null` for primitive values. `OptionalInt` is not `Optional<Integer>`; similarly, `OptionalLong` and `OptionalDouble` are not `Optional<Long>` and `Optional<Double>`.

## 2. `stream()`: Converting `Optional` to a Primitive `Stream`

The `stream()` method was added to `OptionalInt`, `OptionalLong`, and `OptionalDouble` in Java 9. Each method returns the corresponding primitive `Stream`:

~~~java
IntStream intStream = OptionalInt.of(7).stream();
LongStream longStream = OptionalLong.of(12L).stream();
DoubleStream doubleStream = OptionalDouble.of(2.5).stream();
~~~

Conversion rules:

- If the `Optional` holds a value, `stream()` returns a `Stream` containing exactly one element.
- If the `Optional` is empty, `stream()` returns an empty `Stream` with no elements.

Example:

~~~java
OptionalInt.of(7).stream().forEach(System.out::println);
OptionalInt.empty().stream().forEach(System.out::println);
~~~

Only the first line prints output:

~~~text
7
~~~

The second line prints nothing because the created `IntStream` has no elements.

The three return types can directly use primitive `Stream` operations:

- `IntStream` supports operations such as `sum()`, `average()`, `min()`, `max()`, `summaryStatistics()`, `map()`, and `filter()`.
- `LongStream` provides the corresponding operations for `long`.
- `DoubleStream` provides the corresponding operations for `double`.

As a result, values stay in primitive form rather than having to be boxed into `Integer`, `Long`, or `Double` to use a regular `Stream`.

## 3. Combining `stream()` with Pipelines

An important benefit of `stream()` is bringing a primitive `Optional` into a data-processing pipeline.

For example, convert an `OptionalInt` into an `IntStream` and compute the doubled value:

~~~java
int doubled = OptionalInt.of(21)
        .stream()
        .map(value -> value * 2)
        .sum();

System.out.println(doubled);
~~~

Output:

~~~text
42
~~~

If `OptionalInt` is empty, the `IntStream` has no elements, so `sum()` returns the additive identity `0`.

### Flattening Multiple Primitive `Optional`s

When a collection contains multiple `OptionalInt`, `OptionalLong`, or `OptionalDouble` instances, you can use `flatMapToInt`, `flatMapToLong`, or `flatMapToDouble` with the `stream()` method reference to skip empty elements and obtain a single primitive `Stream`.

~~~java
List<OptionalInt> optionalNumbers = List.of(
        OptionalInt.of(2),
        OptionalInt.empty(),
        OptionalInt.of(5)
);

int total = optionalNumbers.stream()
        .flatMapToInt(OptionalInt::stream)
        .sum();

System.out.println(total);
~~~

Output:

~~~text
7
~~~

The empty element produces no elements in the resulting `IntStream`. The two values `2` and `5` are kept, so the total is `7`.

The same approach works for `long` and `double`:

~~~java
List<OptionalLong> optionalIds = List.of(
        OptionalLong.of(10L),
        OptionalLong.empty(),
        OptionalLong.of(20L)
);

long idTotal = optionalIds.stream()
        .flatMapToLong(OptionalLong::stream)
        .sum();

List<OptionalDouble> optionalScores = List.of(
        OptionalDouble.of(1.5),
        OptionalDouble.empty(),
        OptionalDouble.of(2.5)
);

double scoreTotal = optionalScores.stream()
        .flatMapToDouble(OptionalDouble::stream)
        .sum();
~~~

The `flatMapTo*` operations are suitable when you want to discard empty states and continue processing present values inside a pipeline.

## 4. `ifPresentOrElse()`: Handling Both States Separately

The `ifPresentOrElse()` method was also added in Java 9. It accepts two actions:

1. The first action runs if the `Optional` currently holds a value.
2. The second action runs if the `Optional` is empty.

Signatures for the three types:

~~~java
void ifPresentOrElse(IntConsumer action, Runnable emptyAction)
void ifPresentOrElse(LongConsumer action, Runnable emptyAction)
void ifPresentOrElse(DoubleConsumer action, Runnable emptyAction)
~~~

Example with `OptionalInt`:

~~~java
OptionalInt score = OptionalInt.of(85);
OptionalInt missingScore = OptionalInt.empty();

score.ifPresentOrElse(
        value -> System.out.println("Score: " + value),
        () -> System.out.println("No score")
);

missingScore.ifPresentOrElse(
        value -> System.out.println("Score: " + value),
        () -> System.out.println("No score")
);
~~~

Output:

~~~text
Score: 85
No score
~~~

For `OptionalLong` and `OptionalDouble`, the usage is identical except the lambda in the present branch receives a `long` or `double`, respectively:

~~~java
OptionalLong accountId = OptionalLong.of(9_000_000_000L);

accountId.ifPresentOrElse(
        id -> System.out.println("Account: " + id),
        () -> System.out.println("No account")
);

OptionalDouble temperature = OptionalDouble.empty();

temperature.ifPresentOrElse(
        value -> System.out.println("Temperature: " + value),
        () -> System.out.println("No temperature")
);
~~~

Output:

~~~text
Account: 9000000000
No temperature
~~~

The present branch receives the primitive through `IntConsumer`, `LongConsumer`, or `DoubleConsumer`. The empty branch uses `Runnable` because it takes no arguments.

`ifPresentOrElse()` returns `void` and executes the chosen action immediately during the method call. Each call runs only one of the two branches. This is a clean way to handle situations where an action is needed for both the presence and absence of data.

## 5. Comparing `stream()` and `ifPresentOrElse()`

Both methods handle the present/empty state, but they serve different purposes:

| Criterion | `stream()` | `ifPresentOrElse()` |
|---|---|---|
| Purpose | Converts `Optional` into a primitive `Stream` | Executes one of two actions |
| When present | `Stream` with one element | Runs `action` with the primitive value |
| When empty | Returns an empty `Stream` | Runs `emptyAction` |
| Return type | `IntStream`, `LongStream`, or `DoubleStream` | `void` |
| Usage | Combines with `map`, `filter`, `sum`, `flatMapTo*`, and other `Stream` operations | Directly handles the present or absent data case |
| Execution timing | Creates a `Stream`; intermediate operations are lazy until a terminal operation | Runs the matching branch immediately when called |

Example of the timing difference:

~~~java
IntStream pipeline = OptionalInt.of(5)
        .stream()
        .map(value -> value * 2);

// No terminal operation yet, so the pipeline has not traversed elements.
int result = pipeline.sum();

OptionalInt.of(5).ifPresentOrElse(
        value -> System.out.println("Present: " + value),
        () -> System.out.println("Empty")
);
~~~

In this example, the `stream()` pipeline performs the `map` operation only when `sum()` requests traversal. In contrast, `ifPresentOrElse()` runs its action immediately when called.

You can choose based on your need:

- Use `stream()` when you want to combine an optional value with transformations, filtering, aggregation, or an existing pipeline.
- Use `ifPresentOrElse()` when you need two clear handling branches and do not need to create a `Stream`.

## 6. Complete Example for All Three Types

Save the program as **PrimitiveOptionalStreamDemo.java**. The example uses APIs available since Java 9 and compiles on Java 9 or later.

~~~java
import java.util.List;
import java.util.OptionalDouble;
import java.util.OptionalInt;
import java.util.OptionalLong;

public class PrimitiveOptionalStreamDemo {
    public static void main(String[] args) {
        OptionalInt presentInt = OptionalInt.of(42);
        OptionalInt emptyInt = OptionalInt.empty();
        OptionalLong presentLong = OptionalLong.of(9_000_000_000L);
        OptionalLong emptyLong = OptionalLong.empty();
        OptionalDouble presentDouble = OptionalDouble.of(3.5);
        OptionalDouble emptyDouble = OptionalDouble.empty();

        presentInt.ifPresentOrElse(
                value -> System.out.println("int present: " + value),
                () -> System.out.println("int empty"));
        emptyInt.ifPresentOrElse(
                value -> System.out.println("unexpected int: " + value),
                () -> System.out.println("int empty"));

        presentLong.ifPresentOrElse(
                value -> System.out.println("long present: " + value),
                () -> System.out.println("long empty"));
        emptyLong.ifPresentOrElse(
                value -> System.out.println("unexpected long: " + value),
                () -> System.out.println("long empty"));

        presentDouble.ifPresentOrElse(
                value -> System.out.println("double present: " + value),
                () -> System.out.println("double empty"));
        emptyDouble.ifPresentOrElse(
                value -> System.out.println("unexpected double: " + value),
                () -> System.out.println("double empty"));

        int intSum = List.of(
                OptionalInt.of(2),
                OptionalInt.empty(),
                OptionalInt.of(5))
                .stream()
                .flatMapToInt(OptionalInt::stream)
                .sum();

        long longSum = List.of(
                OptionalLong.of(4_000_000_000L),
                OptionalLong.empty(),
                OptionalLong.of(6_000_000_000L))
                .stream()
                .flatMapToLong(OptionalLong::stream)
                .sum();

        double doubleSum = List.of(
                OptionalDouble.of(1.25),
                OptionalDouble.empty(),
                OptionalDouble.of(2.75))
                .stream()
                .flatMapToDouble(OptionalDouble::stream)
                .sum();

        long emptyStreamCount = OptionalDouble.empty().stream().count();

        System.out.println("int sum: " + intSum);
        System.out.println("long sum: " + longSum);
        System.out.println("double sum: " + doubleSum);
        System.out.println("empty double stream count: " + emptyStreamCount);
    }
}
~~~

Compile and run:

~~~bash
javac --release 9 PrimitiveOptionalStreamDemo.java
java PrimitiveOptionalStreamDemo
~~~

Stdout output:

~~~text
int present: 42
int empty
long present: 9000000000
long empty
double present: 3.5
double empty
int sum: 7
long sum: 10000000000
double sum: 4.0
empty double stream count: 0
~~~

The example illustrates:

- All three `Optional` types handle both present and empty branches with `ifPresentOrElse()`.
- The method references `OptionalInt::stream`, `OptionalLong::stream`, and `OptionalDouble::stream` convert each element into a primitive `Stream`.
- `flatMapToInt`, `flatMapToLong`, and `flatMapToDouble` flatten the substreams; empty `Optional`s contribute 0 elements.
- `count()` on an empty `Stream` returns `0`.

## 7. Usage Notes

- **Choose the right primitive type:** use `OptionalInt` for `int`, `OptionalLong` for `long`, and `OptionalDouble` for `double` to preserve the exact data type.
- **Avoid calling `getAsInt()`, `getAsLong()`, or `getAsDouble()` without confirming presence:** these methods throw `NoSuchElementException` if the `Optional` is empty. Use `ifPresentOrElse()` or `stream()` depending on your goal.
- **Do not confuse primitive `Stream`s with wrapper `Stream`s:** `OptionalInt.stream()` returns `IntStream`, not `Stream<Integer>`. The same applies to `LongStream` and `DoubleStream`.
- **Keep lazy evaluation in mind:** `stream()` creates a `Stream` source, but intermediate operations run only when a terminal operation is invoked.
- **Do not reuse an already consumed `Stream`:** if you need to process it again, create a new `Stream` from the `Optional`.
- **Keep actions simple and clear:** `action` and `emptyAction` should directly represent the two data cases to avoid hard-to-follow logic.

## 8. Common Mistakes

| Mistake | Cause | How to fix |
|---|---|---|
| Using `Stream<Integer>` to receive the result of `OptionalInt.stream()` | Wrong return type | Use `IntStream` |
| Thinking `stream()` returns one element even when `Optional` is empty | Confusing empty with a default value | An empty `Stream` has 0 elements; it does not auto-generate `0` |
| Handling only `action` and neglecting `empty` | Ignoring the absent-data case | Use `ifPresentOrElse()` when a dedicated action is needed for the empty state |
| Calling `getAsInt`/`getAsLong`/`getAsDouble` without checking | May throw `NoSuchElementException` | Handle the state first or switch to `stream()`/`ifPresentOrElse()` |
| Expecting `ifPresentOrElse()` to return a value | Confusing an action method with a transformation | The method returns `void`; use `stream()` if you need to transform and aggregate data |
| Forgetting a terminal operation after creating a `Stream` | Pipeline has not executed | Call `sum()`, `count()`, `forEach()`, or another appropriate terminal operation |

## 9. Key Takeaways

- `stream()` and `ifPresentOrElse()` were added to `OptionalInt`, `OptionalLong`, and `OptionalDouble` in Java 9.
- `stream()` returns an `IntStream`, `LongStream`, or `DoubleStream` with 0 or 1 element.
- `ifPresentOrElse()` runs `action` when present and `emptyAction` when the `Optional` is empty.
- Use `flatMapToInt`, `flatMapToLong`, or `flatMapToDouble` to combine multiple primitive `Optional`s in a single pipeline.
- `Stream` supports lazy evaluation; `ifPresentOrElse()` executes the selected branch immediately when called.
- These two APIs remain useful in current Java for handling potentially absent primitive data without raw types or unnecessary boxing.
