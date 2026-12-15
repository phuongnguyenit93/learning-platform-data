# Java 10 — `orElseThrow()` on `OptionalInt`, `OptionalLong`, and `OptionalDouble`

## 1. Objective and Scope

In Java, a computation may **produce no result**: finding the maximum of an empty integer stream, finding an ID in an empty sequence, or computing an average with no samples. Java provides three specialized types to represent that without dummy sentinel values or `null`:

- `OptionalInt`: holds or lacks an `int` value.
- `OptionalLong`: holds or lacks a `long` value.
- `OptionalDouble`: holds or lacks a `double` value.

**Java 10 added the no-parameter `orElseThrow()` overload to all three types.** When a value is present, the method returns the primitive itself; when absent, it throws `NoSuchElementException`. That behavior remains in effect on modern JDKs.

This lesson focuses on:

1. Signatures, return types, and exceptions of the three no-parameter `orElseThrow()` methods.
2. Distinguishing `present` from `empty`, even when the actual value is `0`, `0L`, `0.0`, or `Double.NaN`.
3. Safely using results from `IntStream`, `LongStream`, and `DoubleStream`.
4. Comparing with `getAsInt/getAsLong/getAsDouble`, `orElse`, `orElseGet`, and the `orElseThrow(exceptionSupplier)` overload.
5. Choosing the right policy when a result is missing: **it is an error**, **there is a valid fallback**, or **both branches need handling**.
6. Writing runnable Java programs that test both the success branch and the exception-throwing branch.

**Special Note:** all content is restricted to rules and APIs still appropriate in modern Java. APIs from other versions will have their version milestone noted explicitly so they are not confused with original Java 10 features.

## 2. Version Context: What Actually Came from Java 10?

| Component | Introduced | Role |
|---|---|---|
| `OptionalInt`, `OptionalLong`, `OptionalDouble` | Java 8 | Represent potentially absent primitive values |
| `getAsInt()`, `getAsLong()`, `getAsDouble()` | Java 8 | Retrieve the primitive when present, or throw `NoSuchElementException` when absent |
| `orElse(value)`, `orElseGet(supplier)` | Java 8 | Provide a fallback when empty |
| `orElseThrow(exceptionSupplier)` | Java 8 | When empty, throw an exception type supplied by the caller |
| **No-parameter `orElseThrow()`** | **Java 10** | When empty, throw `NoSuchElementException` without needing a supplier |
| `isEmpty()` | Java 11 | Direct way to ask whether an Optional is empty |
| `OptionalInt.stream()` / equivalents for `Long`, `Double` | Java 9 | Turn 0 or 1 value into a primitive stream |

Thus, Java 10 did **not** create the `OptionalInt/Long/Double` classes. Java 10's change was **a value-reading method whose name expresses the exception-throwing policy**: `orElseThrow()`, aligned conceptually with the no-parameter `Optional<T>.orElseThrow()`.

Javadoc for `getAsInt`, `getAsLong`, and `getAsDouble` on modern JDKs still describes them as valid APIs, while noting that **`orElseThrow()` is the preferred choice** when you want to directly express the intent "must have a value, otherwise error." You do not need to claim that the `getAsX` methods were removed or deprecated.

## 3. Exact Signatures and Contract

Three Java 10 methods:

```java
// In java.util.OptionalInt
public int orElseThrow()

// In java.util.OptionalLong
public long orElseThrow()

// In java.util.OptionalDouble
public double orElseThrow()
```

These are **API-describing signatures**, not code to copy into a new class. Each method takes no parameters and has two clear branches:

| Optional Object | Has Value | Empty |
|---|---|---|
| `OptionalInt` | Returns primitive `int` | Throws `NoSuchElementException` |
| `OptionalLong` | Returns primitive `long` | Throws `NoSuchElementException` |
| `OptionalDouble` | Returns primitive `double` | Throws `NoSuchElementException` |

This is `NoSuchElementException` in `java.util`, an **unchecked exception** (subclassing `RuntimeException`). You do not need to declare `throws NoSuchElementException` in the calling method's signature, but you must treat empty as a possibility unless a data invariant guarantees a result exists.

Simple calls:

```java
int count = OptionalInt.of(5).orElseThrow();           // 5
long bytes = OptionalLong.of(1_000L).orElseThrow();    // 1000L
double mean = OptionalDouble.of(2.5).orElseThrow();    // 2.5
```

This snippet goes inside a method and requires importing the primitive Optional classes. Each expression has a concrete primitive type; you do **not** receive an `Integer`, `Long`, or `Double` object from `orElseThrow()` itself.

Intentionally empty examples:

```java
OptionalInt.empty().orElseThrow();     // NoSuchElementException
OptionalLong.empty().orElseThrow();    // NoSuchElementException
OptionalDouble.empty().orElseThrow();  // NoSuchElementException
```

If run sequentially without catching exceptions, the very first call terminates the current execution path with an exception. Do not write three consecutive lines in the same example expecting all three to execute without error handling.

### 3.1. `orElseThrow()` Does Not Search for Another Value

There is no additional lookup or computation inside `orElseThrow()`. It only acts on the **existing state** of the Optional:
- `present` -> returns the contained primitive;
- `empty` -> throws the exception.

Whether the Optional is present or empty is determined by **how it was created** or by **upstream operations**. For example, `IntStream.empty().max()` produces `OptionalInt.empty()`, whereas `IntStream.of(2, 9).max()` yields value 9.

### 3.2. No Automatic Default Primitive

`OptionalInt.empty()` is **not** implicitly converted to `0`, `OptionalLong.empty()` is **not** converted to `0L`, and `OptionalDouble.empty()` is **not** converted to `0.0`.

If 0 is a valid business result, use `OptionalInt.of(0)` or `OptionalDouble.of(0.0)`. If "no data" differs from "result equals 0", `orElseThrow()` preserves that distinction when a result is mandatory.

## 4. Common Sources of Primitive Optionals

Primitive streams in `java.util.stream` often return an Optional when an aggregation **has no valid result over an empty set**:

| Operation | Return Type | On Empty Stream |
|---|---|---|
| `IntStream.max()` / `min()` / `findFirst()` | `OptionalInt` | Empty |
| `LongStream.max()` / `min()` / `findAny()` | `OptionalLong` | Empty |
| `DoubleStream.max()` / `min()` / `average()` | `OptionalDouble` | Empty |
| `IntStream.average()` | `OptionalDouble` | Empty |
| `LongStream.average()` | `OptionalDouble` | Empty |

In particular, the **average** of an `int` or `long` sequence is still `OptionalDouble`: an average need not be an integer. This is a common type error.

Example inside a method:

```java
int maximum = IntStream.of(4, 8, 3)
        .max()
        .orElseThrow(); // 8

long largestId = LongStream.of(10L, 100L, 20L)
        .max()
        .orElseThrow(); // 100

double average = IntStream.of(10, 20, 30)
        .average()
        .orElseThrow(); // 20.0
```

Requires importing `IntStream` and `LongStream`. Each example has at least one element, so none throws an exception.

Conversely:

```java
var result = IntStream.empty().min(); // OptionalInt.empty()
int requiredMin = result.orElseThrow(); // NoSuchElementException
```

This example **intentionally throws an exception** at runtime. It is not a compile-time error; the empty path is formally represented by Optional and the caller decides the policy.

## 5. Complete Example — All Three Types with Present/Empty

Save the file **`PrimitiveOptionalDemo.java`**. This program uses only features appropriate for **Java 10**, though it runs normally on JDK 17+.

```java
import java.util.NoSuchElementException;
import java.util.OptionalDouble;
import java.util.OptionalInt;
import java.util.OptionalLong;
import java.util.stream.IntStream;
import java.util.stream.LongStream;

public class PrimitiveOptionalDemo {
    public static void main(String[] args) {
        OptionalInt count = OptionalInt.of(0);
        OptionalLong bytes = LongStream.of(12L, 45L, 30L).max();
        OptionalDouble mean = IntStream.of(10, 20, 30).average();

        System.out.println("count=" + count.orElseThrow());
        System.out.println("bytes=" + bytes.orElseThrow());
        System.out.println("mean=" + mean.orElseThrow());

        System.out.println("emptyInt=" + !OptionalInt.empty().isPresent());
        System.out.println("emptyLong=" + !OptionalLong.empty().isPresent());
        System.out.println("emptyDouble=" + !OptionalDouble.empty().isPresent());
        System.out.println("doubleZeroPresent="
                + OptionalDouble.of(0.0).isPresent());
        System.out.println("doubleNaNPresent="
                + OptionalDouble.of(Double.NaN).isPresent());

        try {
            OptionalInt.empty().orElseThrow();
        } catch (NoSuchElementException exception) {
            System.out.println("missingInt=NoSuchElementException");
        }

        try {
            OptionalLong.empty().orElseThrow();
        } catch (NoSuchElementException exception) {
            System.out.println("missingLong=NoSuchElementException");
        }

        try {
            OptionalDouble.empty().orElseThrow();
        } catch (NoSuchElementException exception) {
            System.out.println("missingDouble=NoSuchElementException");
        }
    }
}
```

Compile with a JDK supporting target Java 10:

```bash
javac --release 10 PrimitiveOptionalDemo.java
java PrimitiveOptionalDemo
```

Or on a project targeting Java 17:

```bash
javac --release 17 PrimitiveOptionalDemo.java
java PrimitiveOptionalDemo
```

**Exact stdout:**

```text
count=0
bytes=45
mean=20.0
emptyInt=true
emptyLong=true
emptyDouble=true
doubleZeroPresent=true
doubleNaNPresent=true
missingInt=NoSuchElementException
missingLong=NoSuchElementException
missingDouble=NoSuchElementException
```

### 5.1. Interpreting the Output

- `OptionalInt.of(0)` holds a **present value of 0**; `count.orElseThrow()` returns 0 without throwing an exception.
- `LongStream.of(12L,45L,30L).max()` returns `OptionalLong` containing 45; `orElseThrow()` returns `long`.
- `IntStream.of(10,20,30).average()` returns `OptionalDouble` containing 20.0; `orElseThrow()` returns `double`.
- `emptyInt/Long/Double=true` because `!isPresent()` only queries state without trying to extract data. This form is Java 10 compatible.
- `OptionalDouble.of(0.0)` and `OptionalDouble.of(Double.NaN)` are both **present**. The "empty" indicator lies in the Optional's state, not in the numeric value inside.
- All three calls on empty Optionals are caught individually so the program runs to completion and demonstrates the same standard exception type.

**Do not rely on exception messages:** the code catches `NoSuchElementException` by type and never prints `exception.getMessage()`. Message strings are not a guaranteed contract across all JDKs.

### 5.2. Why Use `!isPresent()` Instead of `isEmpty()`?

`isPresent()` has existed since Java 8. `isEmpty()` on Optionals appeared in **Java 11**. On modern JDKs, `optional.isEmpty()` is readable and valid; however, to make the exact same example compile with `--release 10`, `!optional.isPresent()` is the right choice.

The existence of `isEmpty()` in Java 11 does not change the semantics of `orElseThrow()` introduced in Java 10.

## 6. Choosing the Right Policy When Optional Has No Data

An empty Optional **does not automatically mean an error occurred**. That is why multiple APIs coexist. Choose how to handle it based on business meaning:

| Need | `OptionalInt` Example | Result When Empty |
|---|---|---|
| Value must exist | `opt.orElseThrow()` | Throws `NoSuchElementException` |
| Missing value is a domain error | `opt.orElseThrow(() -> new IllegalArgumentException("missing"))` | Throws custom exception |
| Specific fallback is permitted | `opt.orElse(-1)` | Returns `-1` |
| Fallback should be computed only if needed | `opt.orElseGet(() -> loadDefault())` | Calls `IntSupplier` and returns result |
| Perform an action only if present | `opt.ifPresent(value -> use(value))` | Does not call consumer |
| Need to handle both branches | `opt.ifPresentOrElse(value -> use(value), () -> onMissing())` | Runs empty branch |
| Want to continue as a primitive stream | `opt.stream()` | Returns empty stream |

Symbols `opt`, `loadDefault()`, `use(...)`, and `onMissing()` are **illustrative placeholders needing proper definitions**. `ifPresentOrElse` and `stream` on primitive Optionals come from **Java 9**; those methods are not new additions of Java 10.

### 6.1. When to Use No-Parameter `orElseThrow()`?

Use it when:
- The method's contract or invariant requires a result;
- Absence of data is an abnormal case;
- The caller can handle the exception or let it surface clearly;
- `NoSuchElementException` is a sufficiently clear signal of a missing element.

For example, once an algorithm has verified that a collection is non-empty, retrieving a mandatory maximum is reasonable:

```java
static int requiredMaximum(int[] numbers) {
    if (numbers.length == 0) {
        throw new IllegalArgumentException("numbers must not be empty");
    }
    return java.util.Arrays.stream(numbers).max().orElseThrow();
}
```

This is an **illustrative method in a class**. Input validation makes the caller's mistake explicit; `orElseThrow()` expresses the invariant that a max must exist after verification.

### 6.2. When to Use a Fallback?

If "no data" is a normal result, throwing an exception can add unnecessary complexity. For example, counting matches without data might default to 0 **if business rules define it that way**.

```java
int min = IntStream.empty().min().orElse(-1);
```

This is a valid Java snippet. However, `-1` could be a **valid data value** if the set contains negative numbers; in that case a sentinel fallback loses information about not finding anything. Keep `OptionalInt` or pick an explicit domain result type when you need to distinguish them.

A more sensitive example: the average score of an empty dataset **does not necessarily equal 0**. Use `average().orElse(0.0)` only when business rules **deliberately** define that replacement value, not mechanically to avoid an exception.

### 6.3. When to Use an Exception Supplier?

When you want a contextual message or specific error type:

```java
int result = optionalCount.orElseThrow(
        () -> new IllegalStateException("Expected at least one count"));
```

This is a code snippet assuming `optionalCount` has type `OptionalInt`. The overload taking `Supplier<? extends X>` has existed since **Java 8** and remains supported. The supplier is used only to create an exception when the Optional is empty; no new exception is created in the present branch.

Do not confuse **no-parameter** `orElseThrow()` with `orElseThrow(Supplier)`. Both model missing data as an error, but **differ in the exception type** chosen by the caller.

## 7. Comparison with `getAsInt`/`getAsLong`/`getAsDouble`

These method pairs have **equivalent behavior for present/empty**:

| Type | Method from Java 8 | Preferred Intent-Clear Method from Java 10 |
|---|---|---|
| `OptionalInt` | `getAsInt()` | `orElseThrow()` |
| `OptionalLong` | `getAsLong()` | `orElseThrow()` |
| `OptionalDouble` | `getAsDouble()` | `orElseThrow()` |

Example:

```java
var count = OptionalInt.of(8);
int a = count.getAsInt();
int b = count.orElseThrow(); // a == b == 8
```

This is a snippet inside a method, requiring `OptionalInt` imported.

The difference is neither performance nor exception type:
- `getAsInt()` says "get the int value."
- `orElseThrow()` directly expresses "return the value if present, **otherwise throw an error**."

Both throw `NoSuchElementException` when empty. `getAsX` remains valid in modern JDKs; there is no need for a mechanical rewrite if existing code is already clear. However, when writing new code with "missing is an error" intent, `orElseThrow()` usually communicates the contract better.

**Avoid writing patterns like:**

```java
if (optional.isPresent()) {
    return optional.getAsInt();
}
throw new NoSuchElementException();
```

This is a **snippet assuming `optional` is an `OptionalInt` in a method returning `int`**, and can be simplified to `return optional.orElseThrow();` when that matches the requirement. Checking `isPresent()` and then calling `getAsInt()` offers no benefit when the empty branch throws the exact same exception anyway.

Conversely, if the two branches must perform different actions, `ifPresentOrElse` or explicit state checks still have their place.

## 8. Complete Java 10 Example: Fallback, Supplier, and Domain Exception

Save the file **`PrimitivePoliciesDemo.java`**:

```java
import java.util.Arrays;
import java.util.OptionalDouble;
import java.util.OptionalInt;
import java.util.stream.IntStream;
import java.util.stream.Stream;

public class PrimitivePoliciesDemo {
    static int requireMax(int[] numbers) {
        return Arrays.stream(numbers)
                .max()
                .orElseThrow(() -> new IllegalArgumentException("no-numbers"));
    }

    public static void main(String[] args) {
        int[] calls = {0};
        int defaultInt = IntStream.empty().min().orElse(-1);

        double present = OptionalDouble.of(2.5).orElseGet(() -> {
            calls[0]++;
            return -1.0;
        });
        double missing = OptionalDouble.empty().orElseGet(() -> {
            calls[0]++;
            return -1.0;
        });

        System.out.println("max=" + requireMax(new int[]{2, 5, 3}));
        System.out.println("defaultInt=" + defaultInt);
        System.out.println("present=" + present);
        System.out.println("missing=" + missing);
        System.out.println("fallbackCalls=" + calls[0]);
        System.out.println("flattenedSum="
                + Stream.of(OptionalInt.of(7), OptionalInt.empty(),
                             OptionalInt.of(9))
                        .flatMapToInt(OptionalInt::stream)
                        .sum());

        try {
            requireMax(new int[]{});
        } catch (IllegalArgumentException exception) {
            System.out.println("customException=" + exception.getMessage());
        }
    }
}
```

Commands:

```bash
javac --release 10 PrimitivePoliciesDemo.java
java PrimitivePoliciesDemo
```

**Stdout:**

```text
max=5
defaultInt=-1
present=2.5
missing=-1.0
fallbackCalls=1
flattenedSum=16
customException=no-numbers
```

### 8.1. Key Points to Read in the Example

1. `requireMax(...)` selects the policy of **throwing `IllegalArgumentException` with a clear message** when the array is empty. This is the `orElseThrow(Supplier)` overload. If replaced with no-parameter `orElseThrow()`, the empty case would throw `NoSuchElementException`.
2. `IntStream.empty().min().orElse(-1)` uses a specific fallback defined by the example. It does **not** turn an empty Optional into present; it simply extracts a replacement value.
3. `OptionalDouble.of(2.5).orElseGet(...)` does not call the supplier; with `OptionalDouble.empty().orElseGet(...)`, the supplier is called **once**. The counter is therefore 1.
4. `Stream.of(...).flatMapToInt(OptionalInt::stream)` merges the `OptionalInt`s into an `IntStream` containing only `7` and `9`, and `sum()` produces 16. `OptionalInt.stream()` appeared in Java 9, so it works in Java 10.
5. `customException=no-numbers` demonstrates that when data is missing, the application can select an **exception matching the method's contract** rather than the default exception.

This example illustrates differences in policy. In a real service, keep error reporting consistent with neighboring methods rather than arbitrarily switching among `NoSuchElementException`, `IllegalArgumentException`, and fallbacks.

## 9. Special Caveats for the Three Primitive Types

### 9.1. `0` Is Not Empty

`OptionalInt.of(0).orElseThrow()` returns 0.
`OptionalLong.of(0L).orElseThrow()` returns 0L.
`OptionalDouble.of(0.0).orElseThrow()` returns 0.0.

Conversely, `OptionalInt.empty().orElseThrow()` throws `NoSuchElementException`, even if a developer "wants" missing to mean 0.

It is **business-incorrect** to use 0 as a missing-data indicator in a domain where 0 is also a valid value. This is precisely why Optionals exist to distinguish the two states.

### 9.2. `Double.NaN` Is Not Empty

`OptionalDouble.of(Double.NaN)` is **present**. Calling `orElseThrow()` returns `Double.NaN` and **does not throw**. If the domain disallows NaN, check explicitly, for example:

```java
double value = optionalDouble.orElseThrow();
if (Double.isNaN(value)) {
    throw new IllegalArgumentException("NaN is not allowed");
}
```

The snippet requires `optionalDouble` of type `OptionalDouble`. `orElseThrow()` checks **presence**, not whether the number is finite, within an allowed range, or statistically meaningful.

Similarly, `Double.POSITIVE_INFINITY` and `Double.NEGATIVE_INFINITY` are also valid present `double` values. Data validity must be determined separately.

### 9.3. `OptionalInt` and `OptionalLong` Do Not Auto-Convert to Each Other

`OptionalInt` is not a subtype of `OptionalLong`. Extraction methods return the corresponding primitive; if code needs `long`, widening from `int` can happen after extracting the value:

```java
OptionalInt amount = OptionalInt.of(10);
long widened = amount.orElseThrow(); // Widening int -> long
```

However, you cannot assign an `OptionalInt` directly to an `OptionalLong` variable. If a target API requires an optional long, construct an `OptionalLong` using a conversion rule appropriate for both present and empty states, rather than just casting.

### 9.4. Primitive Optionals Do Not Use `null` to Indicate Absence

Do not write:

```java
OptionalInt count = null; // Compiles, but violates usage contract
count.orElseThrow();      // NullPointerException, not NoSuchElementException
```

This is a **warning snippet**, intentionally showing method invocation on a null variable. `OptionalInt.empty()` is the proper value representing absence. Javadoc advises using primitive Optionals primarily as **return types when a computation may have no result**, and Optional variables themselves should never be null.

Do not confuse the two errors:
- **Empty Optional:** `NoSuchElementException` from `orElseThrow()`.
- **Null Optional reference:** `NullPointerException` when attempting to call a method.

### 9.5. Do Not Rely on the Object Identity of Optionals

The three primitive Optional classes are **value-based classes**. Avoid using `==` to assert that two empty Optionals are the same object, and avoid synchronizing on Optional instances. Compare state or value using contracted methods like `isPresent` and `equals` when needed. There is no guarantee that `OptionalInt.empty()` returns the same singleton object on every call.

### 9.6. Primitive Optionals vs. Generic `Optional`

`Optional<Integer>` can represent an `Integer` or absence, whereas `OptionalInt` directly holds an `int` when present. The same holds for `Optional<Long>`/`OptionalLong` and `Optional<Double>`/`OptionalDouble`.

Choose the type based on the actual API and data goals. Primitive Optionals have the advantage of avoiding some boxing/unboxing in computations, though **you should not claim they are always faster** in every circumstance. The three primitive Optional types have specialized method sets; they do not automatically support every generic transformation of `Optional<T>`. When generic APIs or complex compositions are needed, pick the type that expresses the contract most clearly.

## 10. Common Mistakes and Fixes

| Mistake or Misconception | Correct Fact / Fix |
|---|---|
| "`OptionalInt.empty().orElseThrow()` returns 0." | No. It throws `NoSuchElementException`; use `orElse(0)` only when 0 is a valid fallback. |
| "`OptionalDouble.of(0.0)` is empty." | False. It is an Optional with present value 0.0. |
| "`Double.NaN` means not found." | No. `OptionalDouble.of(Double.NaN)` is still present; NaN requires separate validation. |
| "`orElseThrow()` always throws an exception." | Throws only when **empty**. When present, it returns the contained primitive. |
| "`OptionalInt.orElseThrow()` returns `Integer`." | No. The return type is `int`. |
| "`LongStream.average()` returns `OptionalLong`." | No. It returns `OptionalDouble`. |
| "`getAsInt()` was removed from modern Java." | No. `getAsInt()` is still valid; `orElseThrow()` is recommended by the API Note for clarity of intent. |
| "No-arg `orElseThrow()` has existed since Java 8." | No. The **no-parameter** overload is Java 10; the overload taking an exception supplier existed earlier. |
| "`isEmpty()` on `OptionalInt` is available in Java 10." | No. `isEmpty()` is from Java 11; Java 10 uses `!isPresent()` to ask if empty. |
| "You can use `OptionalInt` directly in place of `OptionalLong`." | No. They are two distinct container types; convert deliberately. |
| "`OptionalInt.empty() == OptionalInt.empty()` is always true." | Do not rely on identity of value-based classes. |
| "If an Optional variable is `null`, `orElseThrow()` throws `NoSuchElementException`." | No. Calling a method on null causes `NullPointerException`. |
| "When data exists, `orElseThrow(() -> ...)` still creates the exception." | The exception supplier is invoked only in the empty branch. |
| "`orElse(-1)` is the solution for every empty Optional." | Fallbacks must be permitted by business rules; a sentinel may collide with real data. |

## 11. Proper Testing: Cover Both Present and Empty Branches

A test that only calls `OptionalInt.of(5).orElseThrow()` fails to verify the method's most important rule. Tests should include:

1. **Present**: assert the exact primitive returned, including 0.
2. **Empty**: assert that `NoSuchElementException` is thrown.
3. **Custom exception supplier**: assert the supplier is used only when empty.
4. **Upstream cases**: non-empty stream and empty stream.
5. **Special doubles**: confirm `OptionalDouble.of(0.0)` and `OptionalDouble.of(Double.NaN)` are present if the domain requires it.

### 11.1. Testing in Plain Java

Standalone file **`PrimitiveOptionalContractTest.java`**:

```java
import java.util.NoSuchElementException;
import java.util.OptionalDouble;
import java.util.OptionalInt;
import java.util.OptionalLong;

public class PrimitiveOptionalContractTest {
    static void require(boolean condition) {
        if (!condition) {
            throw new AssertionError("Optional contract failed");
        }
    }

    static void expectMissing(Runnable action) {
        try {
            action.run();
            throw new AssertionError("Expected NoSuchElementException");
        } catch (NoSuchElementException expected) {
            // The empty branch is verified.
        }
    }

    public static void main(String[] args) {
        require(OptionalInt.of(0).orElseThrow() == 0);
        require(OptionalLong.of(0L).orElseThrow() == 0L);
        require(OptionalDouble.of(0.0).orElseThrow() == 0.0);

        expectMissing(() -> OptionalInt.empty().orElseThrow());
        expectMissing(() -> OptionalLong.empty().orElseThrow());
        expectMissing(() -> OptionalDouble.empty().orElseThrow());

        require(Double.isNaN(OptionalDouble.of(Double.NaN).orElseThrow()));
        System.out.println("contract=PASS");
    }
}
```

Commands:

```bash
javac --release 10 PrimitiveOptionalContractTest.java
java PrimitiveOptionalContractTest
```

When all assertions pass, stdout:

```text
contract=PASS
```

`expectMissing` uses a `Runnable` containing the `orElseThrow()` call and catches `NoSuchElementException` specifically. If no exception occurs, the program raises `AssertionError`. This verifies behavior without relying on an exception message string.

With JUnit 5 installed in a project, you can use `assertThrows(NoSuchElementException.class, () -> optional.orElseThrow())`. The plain Java code above needs no dependencies outside the JDK.

### 11.2. Verify the Exact Returned Value

Do not assert only `optional.isPresent()`. If the real computation has maximum/average requirements, compare the returned number with the expected value. For `double` computed from decimal data, account for floating-point precision and an appropriate tolerance rather than blindly checking with `==` on calculations with rounding error. `orElseThrow()` does not alter how floating-point numbers behave.

### 11.3. Do Not Test Default Exception Messages

The `NoSuchElementException` type is part of the contract. Default `message` details should not be a test assertion because they may vary across implementations. If the application needs stable messages for a public API, choose the `exceptionSupplier` overload to create an appropriate exception and test the message **you defined yourself**.

## 12. Sound API Design and Error Handling

### 12.1. Keep `Optional` at Layers Where Missing Data Is Normal

A method can return:

```java
static OptionalLong findLargestId(long[] ids) {
    return java.util.Arrays.stream(ids).max();
}
```

This is an illustrative method requiring `import java.util.OptionalLong`. The caller can:
- Choose `orElseThrow()` if an ID is mandatory;
- Choose `orElse(defaultId)` if a default ID genuinely makes sense;
- Choose `ifPresent(...)` to perform an action only when data exists.

This design leaves **the missing-data decision** to the place with sufficient context. If the method's own contract guarantees finding an ID, returning `long` and calling `orElseThrow()` inside the method is also reasonable.

### 12.2. Do Not Unconditionally Catch and Swallow `NoSuchElementException`

Anti-pattern example:

```java
try {
    return result.orElseThrow();
} catch (NoSuchElementException ignored) {
    return 0;
}
```

This snippet assumes the method returns an `int` and `result` is an `OptionalInt`. If 0 is the right fallback, writing `return result.orElse(0);` directly is easier to read. If a missing result is an error, catching and converting it to 0 loses information and hides the root cause.

### 12.3. Avoid Assigning `null` to a Primitive `Optional`

Forms like:

```java
OptionalDouble average = null;
```

compile but break the meaning of Optional. Use `OptionalDouble.empty()` to represent absence. If the source is a nullable `Double`, conversion needs an explicit null check:

```java
Double raw = readAverage();
OptionalDouble average =
        raw == null ? OptionalDouble.empty() : OptionalDouble.of(raw);
```

This is an illustrative snippet assuming `readAverage()` returns `Double`. Unboxing occurs only after the null check.

### 12.4. Combining `stream()` and Primitive Optionals

If you have a list of `OptionalInt`s and want only the present values, instead of calling `orElseThrow()` on each element and catching exceptions, you can use:

```java
int sum = java.util.stream.Stream.of(
        OptionalInt.of(7),
        OptionalInt.empty(),
        OptionalInt.of(9)
).flatMapToInt(OptionalInt::stream).sum(); // 16
```

`OptionalInt.stream()` returns an `IntStream` with 1 element if present, 0 elements if empty. This is an **ignore-empty-Optionals policy**, valid only when business rules intend to skip missing data. If every item must be present, skipping silently hides errors; in that case `orElseThrow()` per item expresses the requirement properly.

## 13. Quick Code Review Rules

- [ ] Can the Optional be empty given real-world data?
- [ ] If empty, do business rules want an error, a fallback, or separate branch handling?
- [ ] If an error, does `NoSuchElementException` convey enough meaning, or is a contextual domain exception needed?
- [ ] Is the return type right: `int`, `long`, or `double`?
- [ ] Are `IntStream/LongStream` averages mistakenly assumed to be `OptionalInt/OptionalLong`?
- [ ] Is `0` or `Double.NaN` mistakenly treated as empty?
- [ ] Is code relying on `isEmpty()` when the project targets only Java 10?
- [ ] Is `OptionalInt.empty()` used instead of `null` per convention?
- [ ] Is `orElse(-1)` using a sentinel that could also be valid data?
- [ ] Are present, empty, exception type, fallback, and empty-stream branches tested?
- [ ] Are identity-sensitive operations used on value-based Optional classes?
- [ ] When handling both empty streams and mandatory values, are invalid inputs distinguished from no-result errors?

## 14. Self-Check Questions with Answers

**Question 1.** What does `OptionalInt.empty().orElseThrow()` return?

**Answer:** Throws `NoSuchElementException`. Does not return 0.

**Question 2.** Does `OptionalLong.of(0L).orElseThrow()` throw an exception?

**Answer:** No. It returns primitive `long` equal to 0.

**Question 3.** What Optional type does `IntStream.empty().average().orElseThrow()` have before extraction?

**Answer:** `OptionalDouble`. When empty, `orElseThrow()` throws `NoSuchElementException`.

**Question 4.** What type and value does `LongStream.of(1L, 4L).max().orElseThrow()` return?

**Answer:** Primitive `long` with value 4L.

**Question 5.** If an Optional is empty but business rules allow using -1, what should you choose?

**Answer:** `orElse(-1)`, provided -1 is truly a valid fallback and does not collide with real values.

**Question 6.** Need an `IllegalArgumentException` with message "no data" instead of the default exception?

**Answer:** Use `orElseThrow(() -> new IllegalArgumentException("no data"))`.

**Question 7.** Did the no-parameter `orElseThrow()` on `OptionalDouble` appear in Java 8 or 10?

**Answer:** Java 10; the `OptionalDouble` class itself existed since Java 8.

**Question 8.** Is `getAsDouble()` still valid?

**Answer:** Yes. It performs the same extraction or throws when empty; the API Note suggests `orElseThrow()` for clearer intent.

**Question 9.** Does `OptionalDouble.of(Double.NaN).orElseThrow()` throw `NoSuchElementException`?

**Answer:** No. The Optional is present; it returns NaN. Check `Double.isNaN(...)` separately if NaN is invalid.

**Question 10.** Can you write `OptionalInt value = null; value.orElseThrow();` and expect `NoSuchElementException`?

**Answer:** No. That is a null reference, so invoking the method throws `NullPointerException`; represent absence with `OptionalInt.empty()`.

**Question 11.** In Java 10, is `optional.isEmpty()` available yet?

**Answer:** Not yet. `isEmpty()` appeared in Java 11. Use `!optional.isPresent()` when Java 10 compatibility is needed.

**Question 12.** Why might `OptionalInt.stream()` be better than `orElseThrow()` when combining multiple Optionals?

**Answer:** If missing data is normal and you want to **skip** absent values, `stream()` turns empty into a 0-element stream. If every value is required, `orElseThrow()` is the appropriate choice.

## 15. Official Documentation

- [Oracle JDK 10 — OptionalInt](https://docs.oracle.com/javase/10/docs/api/java/util/OptionalInt.html): `orElseThrow()` returns `int` and notes `Since: 10`.
- [Oracle JDK 10 — OptionalLong](https://docs.oracle.com/javase/10/docs/api/java/util/OptionalLong.html): `orElseThrow()` returns `long` and notes `Since: 10`.
- [Oracle JDK 10 — OptionalDouble](https://docs.oracle.com/javase/10/docs/api/java/util/OptionalDouble.html): `orElseThrow()` returns `double` and notes `Since: 10`.
- [Oracle Java SE 21 — OptionalInt](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/OptionalInt.html): continuing contract and API Note on `getAsInt()`.
- [Oracle Java SE 21 — OptionalLong](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/OptionalLong.html): corresponding details for primitive `long`.
- [Oracle Java SE 21 — OptionalDouble](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/OptionalDouble.html): details on empty/present, `orElseThrow()`, NaN, and related operations.
- [Oracle Java SE 21 — IntStream](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/stream/IntStream.html): `max()`/`min()` return `OptionalInt` and `average()` returns `OptionalDouble`.
- [Oracle Java SE 21 — LongStream](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/stream/LongStream.html): `max()`/`min()` return `OptionalLong` and `average()` returns `OptionalDouble`.
- [Oracle Java SE 21 — DoubleStream](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/stream/DoubleStream.html): `average()`, `max()`, and `min()` return `OptionalDouble`.

**Takeaway:** `OptionalInt.orElseThrow()`, `OptionalLong.orElseThrow()`, and `OptionalDouble.orElseThrow()` were all **added in Java 10**. When present, they return the exact `int`/`long`/`double` primitive; when empty, they throw `NoSuchElementException`. Do not confuse "empty" with zero or NaN; choose `orElse`, `orElseGet`, an exception supplier, or `stream()` if business rules require a different missing-data policy.