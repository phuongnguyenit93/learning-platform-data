# OptionalInt, OptionalLong, and OptionalDouble in Java

## 1. Objectives and Context

`OptionalInt`, `OptionalLong`, and `OptionalDouble` are three classes in `java.util` representing **a primitive value that may be present or absent**. They were introduced in Java 8 and remain current APIs in modern Java versions. Each object represents **at most one value**, not a list or a Stream.

- `OptionalInt` holds an `int` or holds nothing.
- `OptionalLong` holds a `long` or holds nothing.
- `OptionalDouble` holds a `double` or holds nothing.

They commonly appear as results from `IntStream`, `LongStream`, and `DoubleStream` when an operation **may have no answer**: `min()`, `max()`, `average()`, `findFirst()`, `findAny()`, and `reduce(operator)` (without an identity).

**Key idea:** "No result found" **is different** from a result equal to `0`, `0L`, or `0.0`. These three classes express that distinction through two explicit states: *present* and *empty*.

Example:

```java
OptionalInt minimum = IntStream.of(4, 9, 2).min(); // OptionalInt[2]
OptionalInt missing = IntStream.empty().min();     // OptionalInt.empty
OptionalInt zero = OptionalInt.of(0);              // Value 0 IS present
```

This is an **illustrative code snippet**, requiring `import java.util.*;` and `import java.util.stream.*;` in a Java program.

### What Should You Be Able to Do After Studying This?

1. Choose the right `OptionalInt`, `OptionalLong`, or `OptionalDouble` based on the numeric type and Stream result.
2. Distinguish `empty()` from `of(0)`; handle empty sources without arbitrarily turning "no data" into 0.
3. Use `isPresent`, `isEmpty`, `ifPresent`, `ifPresentOrElse`, `orElse`, `orElseGet`, and `orElseThrow` in the right situations.
4. Know which primitive Optional APIs **do not correspond** to `Optional<T>`.
5. Use `stream()` when integrating with primitive streams, converting to an object stream, or widening to another numeric type.
6. Handle `double` specifics such as `NaN` and the sign of zero, as well as overflow and arithmetic precision errors.
7. Write tests covering present values, empty sources, and error branches.

The runnable examples are written for **Java 17+**. Core primitive Optional features have existed since Java 8; some utilities were added in Java 9–11 and remain in use today.

## 2. Which Class to Choose and Where Results Come From?

| Data type to represent | Optional type | Retrieve value when present | Streams that commonly produce it |
| --- | --- | --- | --- |
| `int` | `OptionalInt` | `getAsInt()` | `IntStream.min/max/findFirst/findAny/reduce(operator)` |
| `long` | `OptionalLong` | `getAsLong()` | `LongStream.min/max/findFirst/findAny/reduce(operator)` |
| `double` | `OptionalDouble` | `getAsDouble()` | `DoubleStream.min/max/average/findFirst/findAny/reduce(operator)` |
| Average from `IntStream` | `OptionalDouble` | `getAsDouble()` | `IntStream.average()` |
| Average from `LongStream` | `OptionalDouble` | `getAsDouble()` | `LongStream.average()` |

Both `IntStream.average()` and `LongStream.average()` return **`OptionalDouble`**, not `OptionalInt` or `OptionalLong`, because the average of integers can have a fractional part.

Example:

```java
OptionalDouble mean = IntStream.of(2, 3).average();
// Has value 2.5, so OptionalDouble is needed.

OptionalLong maxId = LongStream.of(3_000_000_000L, 5L).max();
// Has value 3_000_000_000L, exceeding the int range.
```

**Do not choose `OptionalInt` merely because the sample numbers "look small".** Consider the data type and value range. IDs or counts with `long` width should remain `OptionalLong` to preserve precision.

### When Does a Result Not Produce an Optional?

Not every terminal operation on a primitive stream returns an Optional.

| Expression | Return type | Result when empty |
| --- | --- | --- |
| `IntStream.empty().sum()` | `int` | `0` |
| `LongStream.empty().sum()` | `long` | `0L` |
| `DoubleStream.empty().sum()` | `double` | `0.0` |
| `IntStream.empty().count()` | `long` | `0L` |
| `IntStream.empty().average()` | `OptionalDouble` | Empty |
| `IntStream.empty().min()` | `OptionalInt` | Empty |
| `LongStream.empty().max()` | `OptionalLong` | Empty |
| `DoubleStream.empty().findFirst()` | `OptionalDouble` | Empty |
| `IntStream.empty().reduce(10, Integer::sum)` | `int` | `10` |
| `IntStream.empty().reduce(Integer::sum)` | `OptionalInt` | Empty |

The `reduce(identity, operator)` overload has an identity element, so it returns a **primitive directly**, unlike the overload without an identity. Thus you cannot infer "an empty Stream always produces an empty Optional"; it depends on the **terminal operation**.

## 3. Creating Values and Understanding States Properly

Each class provides two basic factories:

```java
OptionalInt age = OptionalInt.of(20);
OptionalInt noAge = OptionalInt.empty();

OptionalLong totalBytes = OptionalLong.of(5_000_000_000L);
OptionalLong noBytes = OptionalLong.empty();

OptionalDouble ratio = OptionalDouble.of(0.0);
OptionalDouble noRatio = OptionalDouble.empty();
```

This is an illustrative snippet with `import java.util.*;`.

**`of(value)` always creates a present state**, even when `value` is `0`, a negative number, `0.0`, `-0.0`, or `Double.NaN`. With primitives, there is no `null`; these three classes also **have no `ofNullable(...)`** because they do not accept nullable objects.

**`empty()` is not zero:**

```java
OptionalInt none = OptionalInt.empty();
OptionalInt actualZero = OptionalInt.of(0);

boolean a = none.isEmpty();        // true
boolean b = actualZero.isPresent(); // true
int n = actualZero.orElse(99);      // 0, not 99
```

Use `OptionalInt.empty()` instead of a sentinel like `-1` if `-1` could be a valid result. When business logic needs to distinguish "no data" from "data equals zero", Optional removes the ambiguity.

### Empty Source Case

```java
OptionalInt max = IntStream.empty().max();
OptionalLong first = LongStream.empty().findFirst();
OptionalDouble mean = DoubleStream.empty().average();

System.out.println(max.isEmpty());   // true
System.out.println(first.isEmpty()); // true
System.out.println(mean.isEmpty());  // true
```

The example uses `isEmpty()`, a method added in Java 11 and still supported today. If a project is constrained strictly to Java 8 compatibility, use `!isPresent()` instead (though this lesson prefers current APIs).

## 4. Reading and Handling Results Without Errors

### 4.1. `isPresent()` and `isEmpty()`

- `isPresent()`: `true` if a primitive is present.
- `isEmpty()`: `true` if no value is present.

`isEmpty` was added after Java 8 and is not deprecated; on Java 17+ it works normally.

### 4.2. `getAsInt()`, `getAsLong()`, `getAsDouble()`

They return the primitive but **throw `NoSuchElementException` if the Optional is empty**:

```java
OptionalInt found = IntStream.of(2, 8).max();
int answer = found.getAsInt(); // 8, as we know this is non-empty

// OptionalInt.empty().getAsInt(); // Throws NoSuchElementException.
```

Do not call `getAsInt()` after a lookup that might fail without defining the empty branch. Choosing one of the following makes the contract clearer:

- `orElse(defaultValue)` when a valid default value exists.
- `orElseGet(supplier)` when computing the fallback must happen **only when empty**.
- `orElseThrow()` or `orElseThrow(exceptionSupplier)` when a missing value is an error.
- `ifPresent(action)` if you only need to perform an action when present.
- `ifPresentOrElse(action, emptyAction)` when both branches are needed.

### 4.3. Fallback Values: `orElse` and `orElseGet`

```java
int score = OptionalInt.empty().orElse(-1);
long bytes = OptionalLong.empty().orElse(0L);
double price = OptionalDouble.empty().orElse(Double.NaN);
```

These expressions are **policy illustrations**, not an assertion that `-1`, `0L`, or `NaN` is the right fallback for every business case. Use a sentinel only when the contract specifies it clearly and no information is lost.

`orElseGet` accepts a primitive supplier:

```java
int value = result.orElseGet(() -> queryDefaultScore());
```

This example assumes `OptionalInt result` and `int queryDefaultScore()` exist. The supplier **is not invoked if a value is present**. The corresponding functional interfaces are `IntSupplier`, `LongSupplier`, and `DoubleSupplier`.

Differences:

| API | Argument | When present | When empty |
| --- | --- | --- | --- |
| `orElse(10)` | Concrete primitive | Returns present value | Returns 10 |
| `orElseGet(() -> calculate())` | Primitive supplier | Does not call supplier | Calls supplier and returns result |
| `orElseThrow()` | No parameters | Returns present value | Throws `NoSuchElementException` |
| `orElseThrow(() -> new ErrorType(...))` | Exception supplier | Returns present value | Creates and throws chosen exception |

Note: the argument expression to `orElse(...)` is evaluated by Java **before calling the method**, even if the Optional already has a value. Thus `result.orElse(expensiveCalculation())` still executes the computation; `orElseGet(...)` is the lazy form when the fallback is costly or has side effects.

### 4.4. Intentionally Throwing Errors With `orElseThrow`

```java
int required = IntStream.of(3, 4)
        .max()
        .orElseThrow(() -> new IllegalStateException("No value present"));
```

The overload taking an exception supplier has existed since Java 8. The **zero-argument** `orElseThrow()` overload was added in Java 10 and is used in Java 17+.

If empty is a normal outcome in a business flow, do not use `orElseThrow` just to avoid writing an empty branch. Conversely, if missing data is an error that must be reported, throwing an exception describing the cause clearly is right.

### 4.5. `ifPresent` and `ifPresentOrElse`

`ifPresent` takes a primitive consumer and returns void:

```java
OptionalLong.of(100L).ifPresent(value -> System.out.println(value));
```

`ifPresentOrElse` adds an action for the empty case:

```java
OptionalDouble.empty().ifPresentOrElse(
        value -> System.out.println("Average: " + value),
        () -> System.out.println("No data"));
```

`ifPresentOrElse` was introduced in Java 9. Distinguish **obtaining a primitive to continue computing** (usually `orElse`/`orElseThrow`) from **performing a side effect** such as logging or updating UI (using `ifPresent`).

## 5. Differences Between Primitive Optionals and `Optional<T>`

`Optional<Integer>` is an Optional object holding an `Integer` reference. `OptionalInt` holds a primitive `int` at the API level, avoiding the `Integer` wrapper for the contained value, though `OptionalInt` itself is still an object. The same applies to `OptionalLong`/`OptionalDouble`.

| Need | `Optional<T>` | Primitive Optional |
| --- | --- | --- |
| Value type | Any reference type `T` | Only `int` / `long` / `double` |
| Create empty | `Optional.empty()` | `OptionalInt.empty()`, etc. |
| Present | `Optional.of(value)` | `OptionalInt.of(int)`, etc. |
| Read | `get()` / `orElse...` | `getAsInt` / `getAsLong` / `getAsDouble` |
| `ifPresent` | `Consumer<? super T>` | `IntConsumer` / `LongConsumer` / `DoubleConsumer` |
| `orElseGet` | `Supplier<T>` | `IntSupplier` / `LongSupplier` / `DoubleSupplier` |
| Transform value | `map`, `flatMap` | **No** direct `map`/`flatMap` on primitive Optionals |
| Conditional filter | `filter` | **No** direct `filter` |
| Convert to stream | `stream(): Stream<T>` | `stream(): IntStream/LongStream/DoubleStream` |

**There is no `OptionalInt.map(...)`, `OptionalLong.flatMap(...)`, or `OptionalDouble.filter(...)` in the standard API.** If you want to transform a primitive value while preserving the empty state, use `stream()` with an appropriate terminal operation, or `isPresent` and `OptionalX.of(...)` in business code.

Example transforming while preserving the optional type:

```java
OptionalInt source = OptionalInt.of(7);
OptionalInt doubled = source.stream().map(x -> x * 2).findFirst();
// OptionalInt[14]

OptionalInt empty = OptionalInt.empty();
OptionalInt stillEmpty = empty.stream().map(x -> x * 2).findFirst();
// OptionalInt.empty()
```

The snippet above uses `OptionalInt.stream()` from Java 9; there is no direct `source.map(...)` equivalent.

**When to choose `Optional<T>`?** When the result is an object (such as `User`, `String`, `BigDecimal`) or when you need `Optional<T>`'s richer composition/transformation methods. Choose a primitive Optional when the result is a single primitive number and aligns with primitive streams.

## 6. `stream()`: Bridging Primitive Optionals and Streams

Since Java 9, all three classes have `stream()`:

| Optional | When present | When empty |
| --- | --- | --- |
| `OptionalInt.stream()` | An `IntStream` with 1 `int` element | `IntStream.empty()` |
| `OptionalLong.stream()` | A `LongStream` with 1 `long` element | `LongStream.empty()` |
| `OptionalDouble.stream()` | A `DoubleStream` with 1 `double` element | `DoubleStream.empty()` |

Key point: `stream()` does not return the value itself; it returns a **Stream with 0 or 1 element**. This is useful when concatenating, mapping, or combining with another pipeline without manually writing `if` branches.

Example:

```java
IntStream merged = IntStream.concat(
        OptionalInt.of(3).stream(),
        OptionalInt.empty().stream());
int[] numbers = merged.toArray(); // [3]
```

With a list of `OptionalInt`s (requiring an object stream to hold them), use `flatMapToInt`:

```java
List<OptionalInt> sources = List.of(
        OptionalInt.of(2),
        OptionalInt.empty(),
        OptionalInt.of(5)
);

int[] values = sources.stream()
        .flatMapToInt(OptionalInt::stream)
        .toArray(); // [2, 5]
```

`flatMapToInt` runs on **`Stream<OptionalInt>`**, not on a single `OptionalInt`.

### 6.1. Converting to `Optional<Integer>` When an API Needs an Object Optional

You can convert via `stream()`:

```java
Optional<Integer> boxed = OptionalInt.of(7)
        .stream()
        .boxed()
        .findFirst(); // Optional[7]

Optional<Integer> emptyBoxed = OptionalInt.empty()
        .stream()
        .boxed()
        .findFirst(); // Optional.empty()
```

`boxed()` belongs to `IntStream`, not `OptionalInt`. It boxes the primitive element into `Integer`. When you only need to keep the primitive type, avoid boxing back unnecessarily.

In the reverse direction, from `Optional<Integer>` to `OptionalInt`:

```java
Optional<Integer> boxed = Optional.of(9);
OptionalInt primitive = boxed.stream()
        .mapToInt(Integer::intValue)
        .findFirst(); // OptionalInt[9]
```

This syntax uses `Optional.stream` (Java 9+). A more explicit alternative is checking state and calling `OptionalInt.of(...)` if you prefer not to build a pipeline.

### 6.2. Widening to Another Numeric Type

If you have an `OptionalInt` and want an `OptionalLong`:

```java
OptionalLong widened = OptionalInt.of(Integer.MAX_VALUE)
        .stream()
        .asLongStream()
        .findFirst();
```

This is a lossless `int` → `long` conversion. However, `long` → `double` can lose precision for large integers, and numeric conversions do not automatically preserve business semantics if you change the meaning of a field.

### 6.3. Do Not Reuse a Stream

`OptionalInt.stream()` creates **a new stream on every call**. `OptionalInt` itself is a value object representing state and can be read multiple times, whereas each returned stream must be consumed only once:

```java
OptionalInt value = OptionalInt.of(12);
long count = value.stream().count();     // 1
int sum = value.stream().sum();          // 12: new stream
```

Do not write `IntStream s = value.stream(); s.sum(); s.count();` because `s` is already consumed by the first terminal operation.

## 7. Special Cases of `OptionalDouble`

### 7.1. Empty Differs From `0.0`, `-0.0`, and `NaN`

`OptionalDouble.empty()` holds no value. However, `OptionalDouble.of(0.0d)`, `OptionalDouble.of(-0.0d)`, `OptionalDouble.of(Double.NaN)`, and `OptionalDouble.of(Double.POSITIVE_INFINITY)` are all **present**.

This is especially important when handling real measurement calculations:

- "No measurements" is `OptionalDouble.empty()` in APIs like `average()` on an empty source.
- "A measurement equal to 0" is `OptionalDouble.of(0.0)`.
- "A result of NaN" does not automatically mean no result: it is the `double` value produced by the computation.
- `NaN` or infinite values require a dedicated data-quality policy if the application disallows them.

### 7.2. Comparison and Testing Rules

When both are present, `OptionalDouble.equals` compares according to `Double.compare`, **not** simply primitive `==`:

```java
boolean sameNan = OptionalDouble.of(Double.NaN)
        .equals(OptionalDouble.of(Double.NaN)); // true

boolean sameSignedZero = OptionalDouble.of(-0.0d)
        .equals(OptionalDouble.of(+0.0d)); // false
```

Reason: `Double.compare` treats canonical NaN values as equal for this comparison, while distinguishing `-0.0` from `+0.0`. Therefore, when comparing `OptionalDouble` values in unit tests, distinguish exact `equals` comparison from comparing within a business-appropriate numeric tolerance.

**What `OptionalDouble` does not solve:** IEEE 754 rounding errors. Summing or averaging `double` values still exhibits floating-point behavior. Do not use `OptionalDouble` to replace `BigDecimal` when exact currency or decimal arithmetic is needed.

### 7.3. Averages and Empty Sources

`IntStream.average()` returns `OptionalDouble`:

```java
OptionalDouble avg = IntStream.of(2, 3).average();
System.out.println(avg.orElseThrow()); // 2.5
```

With an empty source:

```java
OptionalDouble none = IntStream.empty().average();
System.out.println(none.isEmpty()); // true
```

If the application displays "N/A" when data is missing, keep `OptionalDouble` up to the presentation layer rather than replacing it prematurely with `0.0`:

```java
String display = avg.isPresent()
        ? Double.toString(avg.getAsDouble())
        : "N/A";
```

This is an illustrative snippet assuming `avg` exists. Do not treat `0.0` as an empty sentinel if an actual average of 0 is valid.

## 8. Complete Runnable Program (Java 17+)

Create the file **`PrimitiveOptionalDemo.java`**:

```java
import java.util.*;
import java.util.stream.*;

public class PrimitiveOptionalDemo {
    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        OptionalInt minimum = IntStream.of(8, 3, 5).min();
        OptionalLong maximum = LongStream.of(7_000_000_000L, 10L).max();
        OptionalDouble average = IntStream.of(2, 3).average();

        check(minimum.orElseThrow() == 3, "minimum");
        check(maximum.orElseThrow() == 7_000_000_000L, "maximum");
        check(average.orElseThrow() == 2.5, "average");

        System.out.println("intMin=" + minimum.orElseThrow());
        System.out.println("longMax=" + maximum.orElseThrow());
        System.out.println("intAverage=" + average.orElseThrow());

        // Empty does not mean a value equal to zero.
        OptionalInt missing = IntStream.empty().max();
        OptionalInt zero = OptionalInt.of(0);
        check(missing.isEmpty() && zero.isPresent(), "empty is not zero");
        System.out.println("missingEmpty=" + missing.isEmpty());
        System.out.println("zeroPresent=" + zero.isPresent());
        System.out.println("fallback=" + missing.orElse(-1));

        // orElseGet runs the supplier only when no value is present.
        int[] fallbackCalls = {0};
        int present = OptionalInt.of(9).orElseGet(() -> {
            fallbackCalls[0]++;
            return 100;
        });
        int absent = missing.orElseGet(() -> {
            fallbackCalls[0]++;
            return 100;
        });
        check(present == 9 && absent == 100 && fallbackCalls[0] == 1,
                "lazy fallback");
        System.out.println("lazyFallback=" + present + "/" + absent
                + ", calls=" + fallbackCalls[0]);

        // ifPresent/ifPresentOrElse with primitive consumers.
        int[] observed = {0};
        OptionalLong.of(12L).ifPresent(value -> observed[0] += value);
        OptionalLong.empty().ifPresentOrElse(
                value -> observed[0] += value,
                () -> observed[0] += 1);
        check(observed[0] == 13, "ifPresentOrElse");
        System.out.println("observed=" + observed[0]);

        // stream() has 0 or 1 element; boxed() operates on IntStream.
        List<Integer> values = IntStream.concat(
                OptionalInt.of(3).stream(),
                OptionalInt.empty().stream()).boxed().toList();
        check(values.equals(List.of(3)), "stream flatten");
        System.out.println("flattened=" + values);

        Optional<Integer> boxed =
                OptionalInt.of(7).stream().boxed().findFirst();
        System.out.println("boxed=" + boxed);
        System.out.println("emptyLongCount=" +
                OptionalLong.empty().stream().count());
        System.out.println("doubleStreamCount=" +
                OptionalDouble.of(2.5).stream().count());

        // OptionalDouble.equals follows Double's comparison semantics.
        System.out.println("nanEqual=" + OptionalDouble.of(Double.NaN)
                .equals(OptionalDouble.of(Double.NaN)));
        System.out.println("signedZeroEqual=" + OptionalDouble.of(-0.0d)
                .equals(OptionalDouble.of(+0.0d)));

        System.out.println("ALL CHECKS PASSED");
    }
}
```

Run with JDK 17 or newer:

```bash
javac PrimitiveOptionalDemo.java
java PrimitiveOptionalDemo
```

**Exact stdout:**

```text
intMin=3
longMax=7000000000
intAverage=2.5
missingEmpty=true
zeroPresent=true
fallback=-1
lazyFallback=9/100, calls=1
observed=13
flattened=[3]
boxed=Optional[7]
emptyLongCount=0
doubleStreamCount=1
nanEqual=true
signedZeroEqual=false
ALL CHECKS PASSED
```

### Output Explanation

- `minimum` is `OptionalInt[3]`, `maximum` is `OptionalLong[7000000000]`; `long` preserves numbers exceeding the `int` range.
- The average of integers 2 and 3 is 2.5, so it returns `OptionalDouble`.
- `missingEmpty=true` and `zeroPresent=true` show that an empty result does not equate to 0.
- `fallback=-1` is simply the default chosen in this example; real business logic must decide whether `-1` is valid.
- `orElseGet` on `OptionalInt.of(9)` does not call the supplier; on the empty source it calls it once, so `calls=1`.
- `observed=13`: `ifPresent` adds 12 when present, and `ifPresentOrElse` on the empty `OptionalLong` runs the `Runnable` branch adding 1.
- `flattened=[3]`: `OptionalInt.of(3).stream()` has one element, `OptionalInt.empty().stream()` has zero elements. `boxed` yields `Optional<Integer>` via the stream when an object API is needed.
- `emptyLongCount=0` and `doubleStreamCount=1` confirm the stream sizes of absent/present Optionals.
- `nanEqual=true`, `signedZeroEqual=false` come from `OptionalDouble`'s `equals` contract.
- The program uses `check(...)` to verify conditions without requiring the JVM `-ea` flag needed by the `assert` keyword.

## 9. Business Examples: Choosing Primitive Optionals for the Right Purpose

### 9.1. Finding the Minimum Age From Records

```java
record Person(String name, int age) {}

OptionalInt youngestAge = people.stream()
        .mapToInt(Person::age)
        .min();

youngestAge.ifPresentOrElse(
        age -> System.out.println("Youngest age=" + age),
        () -> System.out.println("No records"));
```

This is an illustrative snippet requiring `List<Person> people` and Stream/API imports; record definitions require Java 16+. If the list is empty, `min()` returns `OptionalInt.empty()`. **Do not** use `orElse(0)` because age 0 can be the real age of an infant.

### 9.2. Finding the Maximum Size

```java
List<Long> sizes = List.of(10_000L, 6_000_000_000L);

OptionalLong biggest = sizes.stream()
        .mapToLong(Long::longValue)
        .max();

long requiredSize = biggest.orElseThrow(
        () -> new IllegalStateException("No files"));
```

`long` fits values larger than `Integer.MAX_VALUE`. Missing data is treated as an error per the illustrative policy. If an empty list is normal, keep `OptionalLong` or choose a meaningful fallback instead of throwing an exception.

### 9.3. Average of Measurements

```java
double[] readings = {1.5, 2.0, 2.5};

OptionalDouble average = Arrays.stream(readings).average();
String display = average.isPresent()
        ? String.format(Locale.ROOT, "%.2f", average.getAsDouble())
        : "N/A";
```

When measurements average to exactly 0.0, the output is `"0.00"`. When there are **no** measurements, the output is `"N/A"`. That is why `OptionalDouble` is used instead of always returning a `double`.

### 9.4. Preserving Optional When Filtering Lookup Results

For example, a list of sources where each source may or may not find a count:

```java
List<OptionalInt> candidates = List.of(
        OptionalInt.empty(),
        OptionalInt.of(0),
        OptionalInt.of(7)
);

int[] presentValues = candidates.stream()
        .flatMapToInt(OptionalInt::stream)
        .toArray(); // [0, 7]
```

Turning `OptionalInt.empty()` into 0 **before** merging sources would corrupt the count of valid entries. Using `stream()` preserves the distinction: empty contributes 0 elements, while `of(0)` contributes one element with value 0.

## 10. Common Mistakes

### 10.1. Calling `getAsX()` When It May Be Empty

**Wrong:**

```java
int first = IntStream.empty().findFirst().getAsInt();
// Throws NoSuchElementException.
```

This is an anti-pattern snippet intentionally provoking an exception. **Fix:** handle empty with `orElse`, `orElseGet`, `orElseThrow` with a clear message, or keep `OptionalInt` so the caller can decide.

### 10.2. Using 0 as a Sentinel for "No Data"

**Semantically wrong** if 0 is valid:

```java
int min = IntStream.empty().min().orElse(0);
```

Looking at `min` afterward, the code cannot distinguish an empty set from a set containing 0. If 0 is genuinely the default in the specification, `orElse(0)` is valid; the key is being **intentional**, not defaulting to it out of convenience.

### 10.3. Confusing `average()` With the Source's Optional Type

`IntStream.average()` and `LongStream.average()` return `OptionalDouble`. They cannot be assigned directly to `OptionalInt`/`OptionalLong`:

```java
OptionalDouble average = IntStream.of(1, 2).average();
// 1.5
```

### 10.4. Using `Optional<T>` APIs on Primitive Optionals

`OptionalInt` **does not have** `map`, `filter`, `flatMap`, or `get()`. To transform an `int` to another `int`, you can use `optionalInt.stream().map(...).findFirst()`; to convert to an object, use `stream().mapToObj(...).findFirst()` or appropriate conditional code.

### 10.5. Thinking Primitive Optionals "Allocate No Objects"

They avoid boxing for the contained number, yet `OptionalInt`/`OptionalLong`/`OptionalDouble` **are still objects themselves**. Do not claim they are always faster than `Optional<Integer>` in every context; measure with a benchmark if optimization is a goal.

### 10.6. Using `==` to Compare Optionals

Optionals are **value-based classes**; do not use `==` to infer they represent the same value, and do not use identity hash codes or `synchronized` on Optionals. Use `equals` to compare presence/absence and values. Do not rely on `empty()` currently appearing to share a singleton.

### 10.7. Ignoring `NaN`, `Infinity`, and `double` Precision Errors

`OptionalDouble.of(Double.NaN)` is a *present* value. If the application treats `NaN` as invalid data, an explicit policy is needed. Adding `double` values can also introduce rounding error; Optional does not turn floating-point math into exact decimals.

### 10.8. Inferring "Elements Exist" From `sum() == 0`

`IntStream.empty().sum() == 0`, but `IntStream.of(-2, 2).sum() == 0` is also true. If you need to know whether a set has elements, use `count()` or an Optional-returning terminal operation per business logic; do not use a zero sum to infer emptiness. Never consume the same Stream twice.

### 10.9. Calling `findAny()` and Expecting the "First Element"

On an ordered stream, `findFirst()` targets the first element in encounter order. `findAny()` may choose any element and especially can differ under parallel execution. Both return the same primitive Optional type; their contents **are not guaranteed to match**.

### 10.10. Returning Primitive Optionals Everywhere

Optional is primarily suitable as a **return type** when a result may be absent. Do not wrap every field/parameter in Optional; for DTOs, JSON, databases, or frameworks, evaluate serialization/mapping support and compatibility. Choose appropriate representations at system boundaries, keeping Optional in business APIs where it provides clear meaning.

## 11. Designing Tests for Empty and Present Cases

| Case | What the test should assert | Bug it helps catch |
| --- | --- | --- |
| `OptionalInt.of(0)` | `isPresent() == true` and value is 0 | Confusing 0 with empty |
| `OptionalInt.empty()` | `isEmpty() == true`, valid fallback | Unsafe `getAsInt` access |
| `OptionalLong.of(6_000_000_000L)` | Preserves full long, no truncation | Narrowing cast to int |
| `IntStream.of(2,3).average()` | `OptionalDouble` containing 2.5 | Expecting int type |
| `IntStream.empty().average()` | `OptionalDouble.empty()` | Ignoring empty source |
| `orElseGet` on present | Supplier is not called | Unwanted fallback side effects |
| `orElseGet` on empty | Supplier is called and returns right primitive | Skipped fallback logic |
| `OptionalInt.stream()` when empty/present | Respectively 0/1 element | Losing distinction between 0 and empty |
| `OptionalDouble.of(Double.NaN)` | Present; explicit NaN check policy | Confusing NaN with empty |
| `findFirst` vs `findAny` | Expect order only when API guarantees it | Flaky parallel tests |

**Do not test only the success path:** an empty source is a valid outcome of `min`, `max`, `findFirst`, `findAny`, `average`, and `reduce(operator)`. Unit tests should cover all three primitive types, the no-result case, and fallback/exception branches.

### When to Use Exceptions?

If a business API strictly requires data, a test can verify:

```java
try {
    OptionalInt.empty().orElseThrow(
            () -> new IllegalArgumentException("Missing data"));
    throw new AssertionError("Expected exception to be thrown");
} catch (IllegalArgumentException expected) {
    // Error branch verified.
}
```

This is an **illustrative test snippet**, not regular production logic. With JUnit Jupiter, `assertThrows(...)` can write this more concisely when the test framework dependency is present.

### When to Use Default Values?

Use `orElse` if business rules specify e.g. "when no result is found, display -1". However, do not apply a fallback to overwrite empty state in lower layers if upper layers still need to distinguish missing data. "Not available" should be resolved at the proper business boundary.

## 12. Practice Questions and Answers

**Question 1.** Do `OptionalInt.empty().orElse(0)` and `OptionalInt.of(0).orElse(10)` produce the same result?

Yes, both return 0 **in this specific example**, yet their original states differ: one is empty, one is present. To distinguish them, check the Optional before applying the fallback.

**Question 2.** What type does `IntStream.of(1,2).average()` return?

`OptionalDouble`, containing the value `1.5`.

**Question 3.** What does `OptionalLong.empty().stream().count()` return?

`0L`, because an empty Optional's stream has no elements.

**Question 4.** How do you double an `OptionalInt` value if present while keeping empty unchanged?

```java
OptionalInt result = source.stream()
        .map(x -> x * 2)
        .findFirst();
```

This is a snippet in a context with `OptionalInt source`. For data that could overflow `int`, replace `x * 2` with `Math.multiplyExact(x, 2)` or a wider type if required.

**Question 5.** When is `orElseGet` genuinely more useful than `orElse`?

When the fallback requires expensive computation, reading state, or side effects: `orElseGet` calls the supplier only when empty. For a constant like `0`, `orElse(0)` is simpler and usually more appropriate.

**Question 6.** Is `OptionalDouble.of(Double.NaN).isPresent()` `true` or `false`?

`true`. `NaN` is a `double` value, distinct from the empty state.

**Question 7.** Is `OptionalInt.of(8).getAsInt()` safe? What about `OptionalInt.empty().getAsInt()`?

The first returns 8. The second throws `NoSuchElementException`; choose an API expressing the empty policy unless presence is guaranteed.

**Question 8.** Is `OptionalInt` a subtype of `Optional<Integer>`?

**No.** They are independent classes and cannot be cast directly. Use an explicit conversion via `stream().boxed().findFirst()` when an API requires `Optional<Integer>`.

## 13. Application Checklist

- [ ] Choose `OptionalInt`, `OptionalLong`, or `OptionalDouble` based on the **actual result type**, not just the source name.
- [ ] Know which terminal operations return Optional and which return a primitive directly.
- [ ] Distinguish absent from 0, -1, NaN, or other sentinel values.
- [ ] Avoid `getAsInt/getAsLong/getAsDouble` unless presence is known for certain.
- [ ] Define clearly whether to return a fallback, perform an action, or throw an error when empty.
- [ ] Use `orElseGet` when a lazy fallback is needed; do not write `orElse(expensiveCall())` expecting it to be lazy.
- [ ] Remember primitive Optionals lack direct `map/filter/flatMap`; use `stream()` or explicit code when needed.
- [ ] When converting to `Optional<T>`, understand boxing and intermediate Stream types.
- [ ] For `double`, handle NaN/infinity/signed zero and rounding per business rules.
- [ ] Test empty sources, a value equal to 0, large values, fallbacks, conversions, and error branches.
- [ ] Do not rely on object identity or synchronize on Optionals; prefer `equals` for comparison.

## Official References (Current APIs)

- [Oracle Java SE 25 — OptionalInt](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/OptionalInt.html)
- [Oracle Java SE 25 — OptionalLong](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/OptionalLong.html)
- [Oracle Java SE 25 — OptionalDouble](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/OptionalDouble.html)
- [Oracle Java SE 25 — Optional<T>](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Optional.html)
- [Oracle Java SE 25 — IntStream](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/IntStream.html)
- [Oracle Java SE 25 — LongStream](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/LongStream.html)
- [Oracle Java SE 25 — DoubleStream](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/DoubleStream.html)
