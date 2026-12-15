# `isEmpty()` on `OptionalInt`, `OptionalLong`, and `OptionalDouble` in Java 11

## 1. Lesson Objectives

When computing, looking up, or processing numeric data, a result may **not exist**: finding the maximum in an empty list, looking up a record by ID without finding it, or computing the average of a set with no elements. Returning `0`, `-1`, or `NaN` to represent "no result" is often unsafe because those values can be real data or carry their own meaning.

Java provides three container types for potentially absent primitive values:

- `java.util.OptionalInt`: holds **an `int`** or holds no value.
- `java.util.OptionalLong`: holds **a `long`** or holds no value.
- `java.util.OptionalDouble`: holds **a `double`** or holds no value.

Since **Java 11**, all three include **`boolean isEmpty()`** to ask directly **"is no value present?"**. This method continues to be supported on modern JDKs, making it useful knowledge for current Java projects. The code snippets in this lesson use Java 11-compatible APIs.

After this lesson, you will be able to: distinguish "absent" from "value equal to 0"; use `isEmpty()` properly on all three classes; choose `orElse`, `orElseGet`, `orElseThrow`, or `ifPresentOrElse` as appropriate; read results from primitive streams; and avoid common pitfalls when handling `Optional`.

## 2. Understanding `isEmpty()` Precisely

All three classes have two states:

1. **Present**: the object holds a primitive value of the corresponding type, including `0`, negative numbers, or `Double.NaN`.
2. **Empty**: the object holds no value at all.

`isEmpty()` returns `true` **only when the state is empty**; if a value is present, it returns `false`. It **does not** judge whether the contained number is "valid", "positive", "non-zero", or "not NaN".

| Java Expression | `isEmpty()` | Reason |
| --- | --- | --- |
| `OptionalInt.empty()` | `true` | Contains no `int` |
| `OptionalInt.of(0)` | `false` | The number `0` is still a value |
| `OptionalInt.of(-1)` | `false` | A negative number is still present |
| `OptionalLong.empty()` | `true` | Contains no `long` |
| `OptionalLong.of(0L)` | `false` | The value `0L` is still present |
| `OptionalLong.of(Long.MIN_VALUE)` | `false` | A "minimum value" does not automatically become empty |
| `OptionalDouble.empty()` | `true` | Contains no `double` |
| `OptionalDouble.of(0.0)` | `false` | `0.0` is still present |
| `OptionalDouble.of(Double.NaN)` | `false` | NaN is a `double` value, not the empty state |
| `OptionalDouble.of(Double.POSITIVE_INFINITY)` | `false` | Infinity is still a `double` value |

Create empty values with `OptionalInt.empty()`, `OptionalLong.empty()`, or `OptionalDouble.empty()`. Create present values with `OptionalInt.of(int)`, `OptionalLong.of(long)`, or `OptionalDouble.of(double)`.

Example:

```java
OptionalInt missingCount = OptionalInt.empty();
OptionalInt actualZero = OptionalInt.of(0);

System.out.println(missingCount.isEmpty()); // true
System.out.println(actualZero.isEmpty());    // false
```

This is a **snippet placed inside a method** and requires `import java.util.OptionalInt;`. Distinguishing empty from `0` is crucial: "count not yet available" and "count is exactly 0" are not the same data.

### Relationship with `isPresent()`

All three classes have:

- `isPresent()`: `true` if a value **is** present.
- `isEmpty()`: `true` if **no** value is present.

Therefore, for any non-null object `x`:

```java
x.isEmpty() == !x.isPresent()
```

The line above is an **expression describing the logical relationship**, where `x` has type `OptionalInt`, `OptionalLong`, or `OptionalDouble`. In conditions checking for missing data, `if (value.isEmpty())` expresses intent directly and reads more naturally than negating `isPresent()`.

`isEmpty()` **was added in Java 11** for these types. If source code must be compiled for an older JDK, this method does not exist; this lesson focuses on Java 11 and APIs still used on newer JDKs.

## 3. Three Primitive `Optional` Types: How Are They Alike?

| Aspect | `OptionalInt` | `OptionalLong` | `OptionalDouble` |
| --- | --- | --- | --- |
| Value type | `int` | `long` | `double` |
| Create empty | `OptionalInt.empty()` | `OptionalLong.empty()` | `OptionalDouble.empty()` |
| Create with value | `OptionalInt.of(12)` | `OptionalLong.of(12L)` | `OptionalDouble.of(12.5)` |
| Check absence | `isEmpty()` | `isEmpty()` | `isEmpty()` |
| Check presence | `isPresent()` | `isPresent()` | `isPresent()` |
| Direct value retrieval | `getAsInt()` | `getAsLong()` | `getAsDouble()` |
| With default | `orElse(int)` | `orElse(long)` | `orElse(double)` |
| Compute default lazily | `orElseGet(IntSupplier)` | `orElseGet(LongSupplier)` | `orElseGet(DoubleSupplier)` |
| Throw if absent | `orElseThrow(...)` | `orElseThrow(...)` | `orElseThrow(...)` |
| Convert to primitive stream | `IntStream stream()` | `LongStream stream()` | `DoubleStream stream()` |

These are **separate classes**, not subclasses of `Optional<T>`. For example, `OptionalInt` is not an `Optional<Integer>`; you cannot assign one to the other without converting. The primitive optional classes avoid wrapping each `int`, `long`, or `double` in `Integer`, `Long`, or `Double` when an API only needs a simple numeric result, especially when working with `IntStream`, `LongStream`, and `DoubleStream`.

However, **do not assume primitive optionals are always faster in every system**. Choose based on data type and public API design, and benchmark if performance is a real requirement.

All three are **value-based classes**. Do not use `==` to compare the state of two instances, do not use `synchronized` locks on them, and do not assume `empty()` returns a single global instance. Use `isEmpty()`/`isPresent()` to query state and `equals()` when comparing content per the class semantics.

## 4. Complete Java 11 Program Demonstrating All Three Types

Create the file **`PrimitiveOptionalIsEmptyDemo.java`**:

```java
import java.util.OptionalDouble;
import java.util.OptionalInt;
import java.util.OptionalLong;
import java.util.stream.DoubleStream;
import java.util.stream.IntStream;
import java.util.stream.LongStream;

public class PrimitiveOptionalIsEmptyDemo {

    public static void main(String[] args) {
        OptionalInt missingCount = OptionalInt.empty();
        OptionalInt zeroCount = OptionalInt.of(0);

        OptionalLong missingId = LongStream.empty().max();
        OptionalLong negativeId = OptionalLong.of(-1L);

        OptionalDouble missingAverage = DoubleStream.empty().average();
        OptionalDouble notANumber = OptionalDouble.of(Double.NaN);

        System.out.println("int empty: " + missingCount.isEmpty());
        System.out.println("int zero empty: " + zeroCount.isEmpty());
        System.out.println("long empty: " + missingId.isEmpty());
        System.out.println("long -1 empty: " + negativeId.isEmpty());
        System.out.println("double empty: " + missingAverage.isEmpty());
        System.out.println("double NaN empty: " + notANumber.isEmpty());

        OptionalInt maximum = IntStream.of(3, 7, 4).max();
        System.out.println("max: " + maximum.orElseThrow());

        System.out.println("fallback: " + missingCount.orElse(99));
        System.out.println("zero fallback: " + zeroCount.orElse(99));
        System.out.println("zero stream size: " + zeroCount.stream().count());
    }
}
```

Compile and run with **JDK 11** (or a newer JDK supporting `--release 11`):

```bash
javac --release 11 -encoding UTF-8 PrimitiveOptionalIsEmptyDemo.java
java PrimitiveOptionalIsEmptyDemo
```

Exact output:

```text
int empty: true
int zero empty: false
long empty: true
long -1 empty: false
double empty: true
double NaN empty: false
max: 7
fallback: 99
zero fallback: 0
zero stream size: 1
```

Explanation:

1. `OptionalInt.empty()`, the result of `LongStream.empty().max()`, and `DoubleStream.empty().average()` all have no elements, so `isEmpty()` is `true`.
2. `OptionalInt.of(0)`, `OptionalLong.of(-1L)`, and `OptionalDouble.of(Double.NaN)` are all created via `of(...)`, so `isEmpty()` is `false`. They may hold values invalid for a particular business rule, but they are not considered absent.
3. `IntStream.of(3, 7, 4).max()` produces an `OptionalInt` containing the maximum `7`; `orElseThrow()` retrieves `7` because the value is present.
4. `missingCount.orElse(99)` returns `99` due to missing data; `zeroCount.orElse(99)` still returns `0` because `0` is real data.
5. `zeroCount.stream().count()` is `1`: a present primitive optional converts into a **one**-element stream. Calling `missingCount.stream().count()` would yield `0`.

The program uses only `java.base` and requires no network, database, or external libraries.

## 5. When Should `isEmpty()` Be Used in Business Logic?

### 5.1. Explicitly Returning "No Number Found"

Suppose we need to find the first positive number in an array. Because `0` could also be an element of the array, `0` should not be used to indicate that no positive number was found.

```java
static OptionalInt firstPositive(int[] values) {
    return java.util.Arrays.stream(values)
            .filter(value -> value > 0)
            .findFirst();
}
```

This is an **illustrative method placed inside a class**, requiring `import java.util.OptionalInt`. Invocation:

```java
OptionalInt found = firstPositive(new int[] {-3, 0, -1});
if (found.isEmpty()) {
    System.out.println("Khong tim thay so duong");
} else {
    System.out.println("Gia tri: " + found.orElseThrow());
}
```

Output:

```text
Khong tim thay so duong
```

Absence is represented by the `empty` state rather than being overloaded onto `0` or `-1`. When a value is present, the `else` branch can call `orElseThrow()` to extract it because the preceding condition already confirmed presence.

### 5.2. Statistical Results on an Empty Dataset

Many terminal operations on primitive streams return an optional:

| Operation | Return Type | Empty Source Example |
| --- | --- | --- |
| `IntStream.max()` | `OptionalInt` | `OptionalInt.empty()` |
| `IntStream.min()` | `OptionalInt` | `OptionalInt.empty()` |
| `IntStream.findFirst()` | `OptionalInt` | `OptionalInt.empty()` |
| `LongStream.max()` | `OptionalLong` | `OptionalLong.empty()` |
| `LongStream.findAny()` | `OptionalLong` | `OptionalLong.empty()` |
| `DoubleStream.min()` | `OptionalDouble` | `OptionalDouble.empty()` |
| `IntStream.average()` | `OptionalDouble` | `OptionalDouble.empty()` |
| `LongStream.average()` | `OptionalDouble` | `OptionalDouble.empty()` |
| `DoubleStream.average()` | `OptionalDouble` | `OptionalDouble.empty()` |

Note: `IntStream.average()` returns **`OptionalDouble`**, not `OptionalInt`, because an arithmetic mean can be a floating-point number.

```java
OptionalDouble average = java.util.stream.IntStream.empty().average();

if (average.isEmpty()) {
    System.out.println("Khong the tinh trung binh: khong co phan tu");
}
```

Output:

```text
Khong the tinh trung binh: khong co phan tu
```

**Distinguish from `sum()` and `count()`:** `IntStream.empty().sum()` returns `0`, and `IntStream.empty().count()` returns `0L`, **neither** returning an `Optional`. Choose the API for the purpose: the sum of an empty set has an identity element of `0`; the maximum or average of an empty set does not have a defined value in the same way.

### 5.3. Do Not Use `isEmpty()` to Validate Numeric Validity

For example, `OptionalDouble.of(Double.NaN).isEmpty()` is `false`. If business rules forbid NaN or infinity, you must **validate the value after confirming it is present**:

```java
OptionalDouble rate = OptionalDouble.of(Double.NaN);

if (rate.isEmpty()) {
    System.out.println("Rate missing");
} else {
    double value = rate.orElseThrow();
    if (!Double.isFinite(value)) {
        System.out.println("Rate invalid");
    } else {
        System.out.println("Rate valid");
    }
}
```

Output:

```text
Rate invalid
```

`Double.isFinite` returns `false` for NaN and infinities; this API is also available on Java 11. If only NaN is forbidden while infinity is permitted, apply a different policy; do not assume every `double` value must be finite.

## 6. After `isEmpty()`, How Do You Handle It?

### 6.1. `orElse(...)`: Return a Fallback Value

`orElse` takes a primitive value of the same type:

```java
int count = OptionalInt.empty().orElse(0);
long timeoutMillis = OptionalLong.empty().orElse(5000L);
double ratio = OptionalDouble.empty().orElse(1.0);
```

This is a **snippet** requiring imports for the three classes. Use a default value **only when business rules explicitly specify one**; if `0` could lose the distinction of "data not yet available", display a "no data" status or propagate the `Optional` instead of silently assigning a default.

### 6.2. `orElseGet(...)`: Compute the Fallback Only When Absent

`orElseGet` accepts a primitive supplier: `IntSupplier`, `LongSupplier`, or `DoubleSupplier`. The supplier is called when the optional is empty; if a value is already present, the fallback computation does not run.

```java
OptionalInt existing = OptionalInt.of(12);
int result = existing.orElseGet(() -> {
    System.out.println("Tinh gia tri du phong");
    return 99;
});
System.out.println(result);
```

Output:

```text
12
```

There is no `"Tinh gia tri du phong"` line because `existing` holds a value. With `OptionalInt.empty().orElseGet(...)`, the supplier executes. This lazy mechanism is useful when the fallback must query, compute, or fetch from another source, though the supplier should stay simple with controlled side effects.

### 6.3. `orElseThrow(...)`: Absence Is an Error

There are two useful variants:

- `orElseThrow()`: returns the value if present, or throws `NoSuchElementException` if empty.
- `orElseThrow(() -> new IllegalStateException(...))`: returns the value if present, or throws the exception you specify if empty.

```java
OptionalLong orderId = OptionalLong.empty();

try {
    long id = orderId.orElseThrow(
            () -> new IllegalStateException("Missing order id"));
    System.out.println(id);
} catch (IllegalStateException ex) {
    System.out.println(ex.getMessage());
}
```

Output:

```text
Missing order id
```

This is a snippet requiring `import java.util.OptionalLong`. In real code, pick an exception type or return type matching the API contract; do not arbitrarily turn a normal "not found" scenario into a system error.

### 6.4. `ifPresentOrElse(...)`: Execute One of Two Branches

When the goal is an **action** rather than a return value, `ifPresentOrElse` is often clearer:

```java
OptionalDouble temperature = OptionalDouble.empty();

temperature.ifPresentOrElse(
        value -> System.out.println("Temperature: " + value),
        () -> System.out.println("No reading"));
```

Output:

```text
No reading
```

`ifPresentOrElse` has been available since Java 9 and works on Java 11. `ifPresent` only runs an action when a value is present and has no empty branch. There is no need to add an `isEmpty()` check before `ifPresentOrElse` when it already expresses both cases completely.

### 6.5. `stream()`: Integrating into Primitive Streams

`stream()` on `OptionalInt`, `OptionalLong`, and `OptionalDouble` returns `IntStream`, `LongStream`, and `DoubleStream` respectively; each stream contains **0 or 1 element**. This API was added in Java 9 and remains useful on modern JDKs.

```java
long count = java.util.stream.Stream.of(
        OptionalInt.of(5),
        OptionalInt.empty(),
        OptionalInt.of(0))
        .flatMapToInt(OptionalInt::stream)
        .count();
System.out.println(count);
```

Output:

```text
2
```

Both `5` and `0` are valid elements; only the empty optional is skipped. This is useful when merging multiple optional results into a primitive stream; for a single value, calling `ifPresent`, `orElse`, or `isEmpty` is usually easier to read.

## 7. API Design: When Should a Method Return a Primitive Optional?

**Appropriate:** a method returns exactly **one numeric result that may not exist**; for example, looking up a numeric ID in a data source, finding the last measurement, finding a min/max, or computing statistics over a potentially empty set.

```java
static OptionalLong lastEventId(long[] ids) {
    return java.util.Arrays.stream(ids).max();
}
```

This is an illustrative method placed in a class, requiring `import java.util.OptionalLong`. If `ids` is an empty array, the result is `OptionalLong.empty()`; if it contains IDs, the result is an `OptionalLong` holding the maximum value. The name `lastEventId` is only accurate if the contract specifies that the largest ID means the most recent event; otherwise, name it `maxEventId`. When business logic requires "the last event in sequence order", locate it by order rather than calling `max()`.

**Not appropriate if:** you need to distinguish multiple failure reasons (timeout, rejected, invalid data, not found), carry detailed error info, or represent a collection of results. An `OptionalInt.empty()` only says **no value**, carrying no error code or message. In those cases, use an appropriate exception or a dedicated domain result type.

**Do not arbitrarily use as parameters or fields in persistence models:** Optionals are designed primarily for return types. If you consider using `OptionalInt` as a field in an entity, DTO, or serializable object, check ORM/JSON mapper support and the data contract; many systems model missing data using nullable types or dedicated boundary models. For method parameters, it is usually simpler to take a required `int` and express absence via an overload or a clearly typed parameter.

**Never pass `null` in place of an Optional:** a variable of type `OptionalInt`, `OptionalLong`, or `OptionalDouble` should always refer to an actual instance; use `empty()` to represent no number. Calling `isEmpty()` on a `null` reference throws `NullPointerException`.

## 8. `OptionalInt` vs. `Optional<Integer>`

Both have `isEmpty()` in Java 11, but their types are not equivalent:

| Topic | Primitive Optional | Generic Optional |
| --- | --- | --- |
| Example | `OptionalInt` | `Optional<Integer>` |
| Data | Primitive `int` | Boxed `Integer` |
| Empty value | `OptionalInt.empty()` | `Optional.empty()` |
| Retrieve value | `orElseThrow()` returning `int` | `orElseThrow()` returning `Integer` |
| Fallback supplier | `IntSupplier` | `Supplier<Integer>` |
| Stream | `IntStream` | `Stream<Integer>` |
| Transformations like `map/filter/flatMap` | **Not available** directly like `Optional<T>` | Available per `Optional<T>` API |

If the goal is simply to hold or not hold an `int` value, `OptionalInt` usually expresses that clearly and avoids boxing the value. If you need a chain of object transformations or integration with APIs expecting generic `Optional<T>`, choose the appropriate type and consider explicit conversion.

For example, an `OptionalInt value` variable does not have a `value.map(...)` method corresponding to `Optional<Integer>.map(...)`. You can use `value.stream().map(...).findFirst()` when appropriate for the transformation, or write a normal conditional. Do not infer that every method of `Optional<T>` exists on the three primitive optional types.

## 9. Common Mistakes to Avoid

| Mistake | Consequence | Correct Approach |
| --- | --- | --- |
| Treating `OptionalInt.of(0)` as empty | Confuses "real 0" with "no data" | `isEmpty()` checks container state |
| Treating `Double.NaN` as empty | Incorrectly filters invalid numeric data | Check `Double.isNaN` or `Double.isFinite` separately |
| Calling `getAsInt()` on an empty optional | `NoSuchElementException` | Use `orElse`/`orElseThrow` or check state first |
| Defaulting every missing case to `0` | Can skew statistics and business decisions | Define an explicit policy for missing values |
| Comparing `OptionalLong.empty() == another` | Relies on unguaranteed object identity | Use `isEmpty()` or `equals` |
| Using `null` as an Optional | Calling `isEmpty()` causes `NullPointerException` | Return `empty()` |
| Assuming `OptionalInt` supports `map` like `Optional<T>` | Code fails to compile | Use an appropriate stream or explicit operations |
| Assuming `IntStream.average()` returns `OptionalInt` | Wrong data type | `average()` returns `OptionalDouble` |
| Using primitive optional to convey detailed error info | Cannot tell why data is missing | Use an appropriate result type or exception |
| Using `isEmpty()` when required to compile for Java 8 | Method does not exist in target source/API | Use Java 11+ or a solution matching the runtime requirement |
| Calling `orElseThrow()` with no empty-handling plan | Unexpected exception | Design an empty branch or an explicit throw contract |
| Optimizing solely based on the word "primitive" | Unsubstantiated API choice | Benchmark on real workloads if performance optimization is needed |

### Do Not Overuse Direct Value Extraction

`getAsInt()`, `getAsLong()`, and `getAsDouble()` return the value when present, but throw `NoSuchElementException` when empty. In code that needs to fail when absent, `orElseThrow()` expresses intent more clearly; in code that has already checked `isEmpty()`, both retrieve the value per contract, though you should avoid making a habit of calling `getAs...()` without knowing the state.

### Do Not Confuse `isEmpty()` with Other APIs

`String.isEmpty()` asks whether a string has length 0; `Collection.isEmpty()` asks whether a collection has 0 elements; `OptionalInt.isEmpty()` asks **whether the container lacks a numeric value**. Methods share the same name but apply to **different data types**. The string `"0"` has a character and is not empty; `OptionalInt.of(0)` holds a value and is also not empty, for a different reason.

## 10. Checklist for Handling Potentially Absent Numbers

When designing a method that returns an optional number, answer:

1. Can the "no number" state genuinely occur, or is `0` a meaningful business default?
2. If there is no number, should the caller know it is absent (`isEmpty()`), receive a fallback number (`orElse`), or handle an error (`orElseThrow`)?
3. Is the right type `int`, `long`, or `double`? Averages usually require `double`.
4. If a number is present, are additional checks needed such as `value >= 0`, `Double.isFinite(value)`, or range constraints?
5. Are you preserving the distinction between **absent value**, **invalid value**, and **query failure**?
6. Have you tested empty sources, `0`, negative values, `NaN`, and normal valid values?
7. Have you avoided returning `null` for the Optional itself and avoided identity comparisons on Optionals?

## 11. Self-Check Exercises

Predict the output of the following expressions when run on Java 11:

1. `OptionalInt.of(0).isEmpty()`
2. `OptionalLong.empty().isEmpty()`
3. `OptionalDouble.of(Double.NaN).isEmpty()`
4. `java.util.stream.IntStream.empty().average().isEmpty()`
5. `java.util.stream.IntStream.of(0).max().orElse(-1)`
6. `OptionalInt.empty().stream().count()`
7. `OptionalInt.of(-1).stream().count()`
8. `OptionalDouble.empty().orElse(0.0)`

**Answers:** (1) `false` — 0 is present; (2) `true` — empty; (3) `false` — NaN is still present; (4) `true` — cannot compute average of an empty set; (5) `0` — max has value 0; (6) `0` — empty stream; (7) `1` — -1 is a present element; (8) `0.0` — takes the fallback value.

## 12. Key Takeaways and Ongoing References

- **`isEmpty()`** on `OptionalInt`, `OptionalLong`, and `OptionalDouble` returns `true` when no value is present; the method was added in **Java 11**.
- **`0`, negative numbers, `NaN`, and infinity are still present values** when created with `of(...)`.
- Choose `orElse` when the fallback value is fixed, `orElseGet` when the fallback should be computed on demand, `orElseThrow` when missing data is an error, and `ifPresentOrElse` when executing one of two actions.
- Primitive streams can produce `OptionalInt`, `OptionalLong`, or `OptionalDouble` depending on the operation; **`average()` returns `OptionalDouble`**.
- `Optional` does not replace validation, does not carry error details, should not be `null`, and should not be compared by identity.
- All three primitive optional types and `isEmpty()` continue to be used on modern JDKs; check your project's actual JDK target when compiling.

Official API documentation:

- [`OptionalInt`, Java SE 11](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/OptionalInt.html).
- [`OptionalLong`, Java SE 11](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/OptionalLong.html).
- [`OptionalDouble`, Java SE 11](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/OptionalDouble.html).
- [`Optional<T>`, Java SE 11](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/Optional.html).
- [`OptionalInt`, Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/OptionalInt.html) for comparing APIs on newer JDKs.
