# Testing Empty Data, Arithmetic Boundaries, and Result Types in Java 11

**Parent Topic:** Data Utilities  
**Goal:** Design tests covering missing/empty data, values near numeric type boundaries, and the result types promised by API contracts. The examples use Java 11 and APIs that remain relevant on modern JDKs.

A method passing on "normal" inputs is not enough to be trustworthy. Hard-to-spot bugs frequently appear at boundary regions: a `null` string differs from an empty string, `int` addition overflows silently, integer division discards fractional parts, or a method returns `OptionalDouble.empty()` when no data exists. What must be tested is the **data and behavior contract**, including both valid outcomes and expected failures.

## 1. Learning Outcomes

1. Distinguish `null`, empty strings, whitespace-only strings, empty collections, and `Optional.empty()`; define how each case is handled.
2. Write test cases for **minimum, maximum, near-boundary, and out-of-bounds** values of `int`/`long`; recognize overflow, casting, and integer division.
3. Use `Math.addExact`, `Math.multiplyExact`, `Math.toIntExact`, `BigInteger`, and `BigDecimal` for their intended purposes.
4. Distinguish return types `int`, `long`, `double`, `BigDecimal`, `Optional<T>`, and `OptionalDouble`; verify both the type and the meaning of the value.
5. Check NaN/Infinity, floating-point precision, and `BigDecimal` comparison rules.
6. Build and run a dependency-free test suite with `javac --release 11`; understand how to translate the same test matrix into a project's automated test suite.

## 2. Testing Mindset: Inputs, Contracts, and Result Types

For each method, define four parts upfront:

| Component | Question to Answer | Example |
|---|---|---|
| Input domain | Is `null` valid? Does whitespace have meaning? Are there magnitude limits? | `parseLabel(null)` is a caller bug; `parseLabel("   ")` means no label |
| Success values | Which values are considered valid? Is normalization needed? | `parseLabel(" An ")` produces `Optional.of("An")` |
| No result | How is absence represented? | `Optional.empty()` or `OptionalDouble.empty()`, never `null` |
| Invalid input/arguments | Which exception is thrown, or is a typed error returned? | `Math.toIntExact` throws `ArithmeticException` when outside `int` range |

Before writing tests, clearly separate **"no result is valid"** from **"input violates the contract"**. These two cases do not necessarily share the same behavior. For example, a whitespace-only string might mean "no label"; whereas calling an API with a `null` argument against its contract may require `NullPointerException` or a dedicated validation error.

Do not write tests assuming "all kinds of emptiness are the same"; the policy must stem from the API and business requirements.

## 3. Accurately Distinguishing Forms of Empty Data

### 3.1 `null`, `isEmpty()`, and `isBlank()` Strings

| Input | `s == null` | `s.isEmpty()` | `s.isBlank()` | Interpretation |
|---|---|---|---|---|
| `null` | `true` | Throws `NullPointerException` if called | Throws `NullPointerException` if called | No `String` object |
| `""` | `false` | `true` | `true` | Zero-length string |
| `"   "` | `false` | `false` | `true` | Has characters, all whitespace |
| `"\t\n"` | `false` | `false` | `true` | Tab and LF are whitespace |
| `" An "` | `false` | `false` | `false` | Has content |
| `"A\nB"` | `false` | `false` | `false` | Multiline string with content |

`String.isBlank()` was introduced in Java 11 and uses `Character.isWhitespace`. This is a specific Unicode rule; it does not mean every character that visually looks like space. `String.strip()` also relies on this whitespace rule and appeared in Java 11. If data must follow custom business Unicode/character-space normalization, test the actual characters the system receives.

**Order note:** `s.isBlank()` is unsafe when `s == null`. If the API accepts null, check it first. If null is an error, use `Objects.requireNonNull(s, "s")` to make the contract explicit.

Example API distinguishing null (error) from a blank label (no result):

```java
static Optional<String> parseLabel(String raw) {
    Objects.requireNonNull(raw, "raw");
    String normalized = raw.strip();
    return normalized.isBlank()
            ? Optional.empty()
            : Optional.of(normalized);
}
```

This is a **method snippet** to be placed inside a class with `java.util.Objects` and `java.util.Optional` imported; the complete standalone runnable program is in section 8.

Under this policy, `parseLabel(null)` throws `NullPointerException`; `parseLabel("")` and `parseLabel("  ")` return `Optional.empty()`; `parseLabel(" An ")` returns `Optional.of("An")`. Another API might use `Optional.ofNullable(raw)` to treat null as absent, but that is a **different contract decision** requiring different test cases.

### 3.2 Empty Collections, Streams, and Optionals

- `List.of()` creates a list with zero elements (`isEmpty() == true`). An **empty** list differs from a `null` list reference.
- `List.of(null)` throws `NullPointerException`: the `of` collection factories disallow `null` elements. Do not use this to represent "a list with one empty item".
- `Stream.empty()` is a stream with zero elements. `findFirst()` returns `Optional.empty()`; `count()` returns `0L` of type `long`.
- `Optional.empty()` is **a valid Optional object** representing the absence of a value. Never return `null` from a method returning `Optional<T>`; `Optional.of(null)` throws `NullPointerException`.
- `Optional.isEmpty()` (since Java 11) returns `true` when no value is present, the opposite of `isPresent()`. It cannot be called on a `null` Optional variable itself.
- `IntStream.empty().average()` returns `OptionalDouble.empty()`. Only call `getAsDouble()`/`orElseThrow()` after establishing the policy for the empty case.

**Example of result-type semantics:**

```java
List<Integer> values = List.of();
OptionalDouble average = values.stream()
        .mapToInt(Integer::intValue)
        .average();
System.out.println(average.isEmpty()); // true
```

This is a **snippet inside a method** with `List` and `OptionalDouble` imported; the full example is in section 8.

### 3.3 Empty States Must Be Tested in Context

For string-accepting methods, test at minimum `null`, `""`, whitespace-only strings, normal strings, and strings with leading/trailing whitespace. For list-accepting methods, test `null`, an empty list, a single-element list, a multi-element list, and `null` elements if the API permits lists containing null.

For `Optional` return values, test both the **present branch** and the **empty branch**. Do not merely assert `isPresent()` and forget to verify the inner value, or test only the happy path and let `NoSuchElementException` surprise you when empty.

When creating a costly default value, distinguish `optional.orElse(expensiveFallback())` (the fallback expression is evaluated before the call) from `optional.orElseGet(() -> expensiveFallback())` (the supplier runs only when the Optional is empty).

## 4. Integer Boundaries: Testing Near the Edge and Overflow

In Java 11, `int` is a 32-bit signed integer and `long` is a 64-bit signed integer. Their fixed ranges are:

| Type | Minimum Value | Maximum Value |
|---|---:|---:|
| `int` | -2,147,483,648 (`Integer.MIN_VALUE`) | 2,147,483,647 (`Integer.MAX_VALUE`) |
| `long` | -9,223,372,036,854,775,808 (`Long.MIN_VALUE`) | 9,223,372,036,854,775,807 (`Long.MAX_VALUE`) |

Primitive integers in Java **do not throw exceptions when addition, subtraction, or multiplication overflows**. Results wrap according to Java's defined signed integer semantics, potentially producing negative or unexpected values. Therefore, tests should include **values right at the valid boundary** and **one unit past the boundary**, rather than just 0 or small numbers.

### 4.1 Testing Exact Arithmetic

`Math.addExact(a, b)`, `Math.subtractExact(a, b)`, `Math.multiplyExact(a, b)`, and `Math.toIntExact(longValue)` throw `ArithmeticException` if the result falls outside the corresponding range. These methods remain widely used on modern JDKs because they clearly state **overflow is not tolerated**.

```java
int valid = Math.addExact(Integer.MAX_VALUE - 1, 1);
int invalid = Math.addExact(Integer.MAX_VALUE, 1);
// The second statement throws ArithmeticException.
```

The valid case should assert the result equals `Integer.MAX_VALUE`. The out-of-bounds case should assert the **exact exception type**; do not test merely that "some error occurred".

**Suggested boundary cases:**

| Operation | Input | Expected |
|---|---|---|
| `Math.addExact` | `Integer.MAX_VALUE - 1` and `1` | `Integer.MAX_VALUE` |
| `Math.addExact` | `Integer.MAX_VALUE` and `1` | `ArithmeticException` |
| `Math.subtractExact` | `Integer.MIN_VALUE` and `1` | `ArithmeticException` |
| `Math.multiplyExact` | `Integer.MAX_VALUE` and `2` | `ArithmeticException` |
| `Math.toIntExact` | `(long) Integer.MAX_VALUE` | `Integer.MAX_VALUE` |
| `Math.toIntExact` | `(long) Integer.MAX_VALUE + 1` | `ArithmeticException` |
| `Integer.parseInt` | `"2147483647"` | `Integer.MAX_VALUE` |
| `Integer.parseInt` | `"2147483648"` | `NumberFormatException` |

Error policies vary by function: `Math.toIntExact` throws `ArithmeticException`, whereas `Integer.parseInt` on an out-of-`int`-range string throws `NumberFormatException`. If the system wraps these in custom functions, test the actual contract of that wrapper layer.

### 4.2 Widening Types **Before** Computing

```java
long wrong = Integer.MAX_VALUE + 1;
long right = (long) Integer.MAX_VALUE + 1;
```

The expression assigned to `wrong` is evaluated as `int` first, overflowing to `-2147483648` before widening to `long`. The `right` expression casts the first operand to `long` before adding, yielding `2147483648L`.

This is why, when a function must return a sum or count that can exceed `int`, changing the **receiving variable's type** is not enough: you must check the types inside the **arithmetic expression** itself. If `long` is also insufficient, use `BigInteger` instead of expecting primitives to widen indefinitely.

### 4.3 Most Negative Value and Absolute Value

`Math.abs(Integer.MIN_VALUE)` **returns `Integer.MIN_VALUE`**, remaining negative, because the positive magnitude `2147483648` cannot be represented as an `int`. Never write tests assuming "`Math.abs` is always non-negative".

If an application domain truly requires the magnitude of every `int`, widen to `long` **first**:

```java
long magnitude = Math.abs((long) Integer.MIN_VALUE);
// magnitude == 2147483648L
```

There is no signed primitive type wider than `long` to hold the magnitude of every `long`; `BigInteger.valueOf(Long.MIN_VALUE).abs()` is an appropriate choice when that magnitude is needed.

## 5. Integer Division, Floating-Point Results, and Special Values

### 5.1 Division and Rounding

- `7 / 2` has two `int` operands, yielding `int` `3` because the fraction is truncated.
- `7 / 2.0` has a `double` operand, yielding `double` `3.5`.
- `-7 / 2` yields `-3` in Java integer division: truncation toward 0.
- `Math.floorDiv(-7, 2)` yields `-4`: rounding down toward negative infinity.
- `7 / 0` (integer division by 0) throws `ArithmeticException`; `double` division by 0 can produce Infinity or NaN.

Define business rounding rules explicitly. When computing page counts, bucketing, fees, or indices, **never substitute** `double` division or `Math.floorDiv` for integer division without verifying the intended meaning.

### 5.2 NaN, Infinity, and Binary Precision

`double` and `float` are binary floating-point numbers and cannot represent every decimal fraction exactly. Tests should avoid assuming floating-point calculations are always bit-exact. When asserting approximate values, choose tolerances based on data scale and requirements rather than using an arbitrary epsilon for everything.

```java
boolean nan = Double.isNaN(0.0 / 0.0);       // true
boolean infinite = Double.isInfinite(1.0 / 0.0); // true
boolean finite = Double.isFinite(2.5);       // true
```

`Double.NaN == Double.NaN` evaluates to `false`. To test for NaN, use `Double.isNaN`; to confirm a finite number, use `Double.isFinite`. Both checks return `boolean`.

### 5.3 `BigDecimal` and `BigInteger` When the Numeric Domain Demands Them

For monetary data or decimal arithmetic requiring contractual precision, use `BigDecimal` initialized from decimal strings or an appropriate conversion:

```java
BigDecimal sum = new BigDecimal("0.1")
        .add(new BigDecimal("0.2"));
boolean exact = sum.compareTo(new BigDecimal("0.3")) == 0;
```

`exact` is `true`. Avoid constructing business decimals with `new BigDecimal(0.1)` because the literal `0.1` is already an approximate `double`. When calling `BigDecimal.divide` on non-terminating decimal expansions, specify an appropriate scale/`RoundingMode` unless `ArithmeticException` is desired.

**Comparing `BigDecimal`:**

- `new BigDecimal("1.0").equals(new BigDecimal("1.00"))` returns `false` because `equals` considers both value and scale.
- `new BigDecimal("1.0").compareTo(new BigDecimal("1.00")) == 0` returns `true` because it compares numeric magnitude.
- When testing **numeric value** regardless of scale, `compareTo` can be used; when the contract includes decimal places, verify `scale()`/representation as required.

`BigInteger` handles integers beyond `long`; `BigDecimal` handles decimal numbers requiring managed precision/scale. Both are immutable objects; operations return new objects without mutating existing ones. Tests should assert the **return type** and corresponding values rather than just printing results for visual inspection.

## 6. Return Types Are Part of the API Contract

The type a method declares dictates how callers process the result. Several real-world Java 11 examples:

| Declaration / API | Result Type | Special Cases to Test |
|---|---|---|
| `String.isBlank()` | `boolean` | `""`, whitespace, non-blank strings, `null` at call site |
| `String.lines()` | `Stream<String>` | Empty string yields empty stream; collect into list |
| `Collection.isEmpty()` | `boolean` | Empty collection and null object |
| `Stream.count()` | `long` | Empty stream returns `0L` |
| `IntStream.sum()` | `int` | Summed data can overflow `int` |
| `IntStream.average()` | `OptionalDouble` | Empty stream returns `OptionalDouble.empty()` |
| `Stream.findFirst()` | `Optional<T>` | No elements returns `Optional.empty()` |
| `Math.addExact(int,int)` | `int` or throws `ArithmeticException` | At/beyond `Integer.MAX_VALUE` |
| `Math.toIntExact(long)` | `int` or throws `ArithmeticException` | Data outside `int` range |
| `BigDecimal.add(BigDecimal)` | `BigDecimal` | Scale/decimal result |
| `Integer.parseInt(String)` | `int` or throws `NumberFormatException` | Malformed strings, out-of-range values |

**Three easily confused types:**

1. `Optional<String>` means "may or may not have a string".
2. `OptionalDouble` is specialized for primitive `double`; extract values via `orElse(...)`, `orElseThrow()`, or inspect state. Do not treat `OptionalDouble.empty()` as `0.0`.
3. `double` can hold NaN/Infinity; "having a `double` value" **is not equivalent to** "having a valid finite business number".

Do not substitute `null`, `""`, `0`, and `Optional.empty()` for one another. For instance, an actual average of `0.0` is a **valid** result, completely different from having no elements to average.

### Difference Between Compile-Time Type and Runtime Value

Java is statically typed. Since Java 10, `var` infers local variable types; it does not make types dynamic:

```java
var average = List.of(2, 4).stream()
        .mapToInt(Integer::intValue)
        .average();
// Inferred type is OptionalDouble, not double.
```

When designing APIs, keep naming, return types, and error policies consistent. Do not return `Object` just to dodge deciding among "has value / no value / error", as callers would be forced to inspect and cast at runtime.

## 7. Building a Test Matrix Using Equivalence Classes and Boundary Values

Select test cases from **behavioral groups** and **edges of the value domain**. An initial matrix might look like:

| Target | Valid Case | Boundary / Empty Case | Error or Different-Type Case |
|---|---|---|---|
| Label normalization | `"  An  "` → `"An"` | `""`, `" \t\n"` → `Optional.empty()` | `null` → `NullPointerException` per contract |
| `IntStream` average | `[2, 4]` → `OptionalDouble` with `3.0` | `[]` → `OptionalDouble.empty()` | List containing null → error if disallowed |
| Exact `int` addition | `MAX_VALUE - 1 + 1` → `MAX_VALUE` | `0 + 0`, `MIN_VALUE + 0` | `MAX_VALUE + 1` → `ArithmeticException` |
| `long` → `int` cast | `MAX_VALUE` preserved | `MIN_VALUE` preserved | `MAX_VALUE + 1L` → `ArithmeticException` |
| Parse `int` | `"0"`, `"-1"`, `"2147483647"` | `"-2147483648"` | `"2147483648"` → `NumberFormatException` |
| Integer division | `7 / 2 == 3` | `-7 / 2 == -3` | Integer division by `0` → `ArithmeticException` |
| Special floats | `2.5` finite | `0.0 / 0.0` is NaN | `1.0 / 0.0` is Infinity |
| `BigDecimal` | `0.1 + 0.2 == 0.3` per `compareTo` | `1.0` and `1.00` numerically equal | `equals` distinguishes scale |

For boundaries, test **just below**, **right at**, and **just above** the threshold whenever the type can represent them. When an out-of-bounds input cannot be represented in the parameter's type, construct it in a wider type to test the conversion or parser, such as `(long) Integer.MAX_VALUE + 1` or `"2147483648"`.

For `Optional` results, verify both presence and the meaning of the value. For exceptions, verify the **exact exception type** and ensure the failing condition is truly the one under test. Never use `catch (Exception ignored)` to make every failure pass.

## 8. Runnable Java 11 Program: 20 Boundary Test Cases

The example below requires no Maven, Gradle, or external test library. `check` throws `AssertionError` if a condition fails; `checkThrows` requires a specific exception type. This ensures the example **always checks at runtime**: Java's `assert` statement is disabled by default unless `-ea` is passed, so do not rely on it for demo verification.

Save as **`DataBoundaryTests.java`**:

```java
import java.math.BigDecimal;
import java.util.List;
import java.util.Objects;
import java.util.Optional;
import java.util.OptionalDouble;

public class DataBoundaryTests {
    private static int checks = 0;

    static Optional<String> parseLabel(String raw) {
        Objects.requireNonNull(raw, "raw");
        String normalized = raw.strip();
        return normalized.isBlank()
                ? Optional.empty()
                : Optional.of(normalized);
    }

    static OptionalDouble average(List<Integer> values) {
        Objects.requireNonNull(values, "values");
        return values.stream().mapToInt(Integer::intValue).average();
    }

    static void check(boolean condition, String message) {
        checks++;
        if (!condition) throw new AssertionError(message);
    }

    static void checkThrows(Class<? extends Throwable> type,
                            Runnable operation) {
        checks++;
        try {
            operation.run();
        } catch (Throwable actual) {
            if (type.isInstance(actual)) return;
            throw new AssertionError("Unexpected exception: " + actual, actual);
        }
        throw new AssertionError("Expected " + type.getSimpleName());
    }

    public static void main(String[] args) {
        check(parseLabel("").isEmpty(), "empty input");
        check(parseLabel(" \t\n").isEmpty(), "whitespace input");
        check(parseLabel("  An  ").orElseThrow().equals("An"), "valid text");
        checkThrows(NullPointerException.class, () -> parseLabel(null));

        check(average(List.of()).isEmpty(), "empty collection");
        check(Double.compare(average(List.of(2, 4)).orElseThrow(), 3.0) == 0,
                "average result");

        check(Math.addExact(Integer.MAX_VALUE - 1, 1) == Integer.MAX_VALUE,
                "upper boundary");
        checkThrows(ArithmeticException.class,
                () -> Math.addExact(Integer.MAX_VALUE, 1));
        checkThrows(ArithmeticException.class,
                () -> Math.toIntExact((long) Integer.MAX_VALUE + 1));
        check(((long) Integer.MAX_VALUE + 1L) == 2147483648L,
                "widen before adding");

        check(new BigDecimal("0.1").add(new BigDecimal("0.2"))
                .compareTo(new BigDecimal("0.3")) == 0, "decimal addition");
        check(Double.isNaN(0.0 / 0.0), "NaN");
        check(Double.isInfinite(1.0 / 0.0), "infinity");

        check(7 / 2 == 3, "integer division");
        check(7 / 2.0 == 3.5, "floating division");
        check(Math.floorDiv(-7, 2) == -4, "negative floor");
        check(!new BigDecimal("1.0").equals(new BigDecimal("1.00")),
                "decimal scale in equals");
        check(new BigDecimal("1.0").compareTo(new BigDecimal("1.00")) == 0,
                "decimal numeric comparison");
        check(Math.abs(Integer.MIN_VALUE) == Integer.MIN_VALUE,
                "abs minimum limitation");
        checkThrows(NumberFormatException.class,
                () -> Integer.parseInt("2147483648"));

        System.out.println("Checks passed: " + checks + " checks");
    }
}
```

Compile with JDK 11 or a newer JDK supporting target 11:

```bash
javac --release 11 -encoding UTF-8 DataBoundaryTests.java
java DataBoundaryTests
```

**Exact verified output:**

```text
Checks passed: 20 checks
```

If any condition fails, the program halts with `AssertionError`; thus the output line above appears only after passing all 20 checks.

### Explanation of the Test Suite Design

- **First 4 cases:** confirm `""`/whitespace and `null` are two different behavioral groups; valid data after `strip()` produces a present `Optional<String>`.
- **Next 2 cases:** the average of an empty list is `OptionalDouble.empty()`; for `[2, 4]` the result is `3.0` of type `double` inside `OptionalDouble`.
- **4 integer cases:** check exact arithmetic at `Integer.MAX_VALUE`, overflow of `addExact`, converting a `long` beyond `int` range, and widening before adding.
- **3 decimal/float cases:** check exact `BigDecimal` addition, NaN, and Infinity.
- **Remaining 7 cases:** check integer/floating-point division, `Math.floorDiv` on negative numbers, the `equals`/`compareTo` difference for decimals, the `Math.abs` edge case at the minimum integer, and out-of-range parse failure.

**Limitation of this example:** The suite uses a tiny `check` helper for readability and standalone execution. In a real codebase, use the project's test framework for per-test reporting, setup/teardown, parameterized tests, and CI integration. What matters is the **test case matrix and result contract**; the framework is just the runner and reporter.

## 9. Applying to Automated Testing in Real Projects

### 9.1 Structure of a Useful Test Case

Follow **Arrange – Act – Assert**:

1. **Arrange:** construct inputs, including empty and boundary cases; avoid relying on nondeterministic environment data.
2. **Act:** invoke the exact API through the public surface under test.
3. **Assert:** verify result type, value, presence/absence state, or exception type; check side effects if any.

In JUnit Jupiter, the corresponding assertions are `assertEquals`, `assertTrue`/`assertFalse`, and `assertThrows`; parameterized tests can turn an entire boundary matrix into test inputs. Example **illustrative snippet in a test class with JUnit Jupiter on the test classpath**:

```java
@Test
void additionBeyondMaxThrows() {
    assertThrows(ArithmeticException.class,
            () -> Math.addExact(Integer.MAX_VALUE, 1));
}
```

This snippet requires imports for `org.junit.jupiter.api.Test` and `org.junit.jupiter.api.Assertions.assertThrows`, along with a project-compatible JUnit dependency. It is not a standalone JDK-only program. The standalone example in section 8 already verified the corresponding behavior without JUnit.

### 9.2 Adding Cases That Happy-Path Tests Often Miss

- **Missing data:** `null`, `Optional.empty()`, empty collections, empty strings, and whitespace must be tested separately per contract.
- **Values right at boundaries:** `MIN`, `MAX`, `0`, `-1`, `1`, the transition from `int` to `long`, and domain-specific thresholds.
- **Out-of-bounds and conversions:** overflow, out-of-range parsing, rounding, truncation, narrowing from `long` to `int`.
- **Structured outputs:** zero differs from no average; empty list differs from null; `Optional<T>` must hold the proper element type.
- **Floating-point numbers:** NaN, ±Infinity, `-0.0` when meaningful, comparison tolerances, `BigDecimal` scale/rounding.
- **System characteristics:** test on the actual target runtime and with the project's real libraries; never assume that compiling on a newer JDK means every dependency behaves identically on JDK 11.

When arithmetic parameters must satisfy an invariant, test quality can be raised using controlled combinations: for exact addition, if `Math.addExact(a,b)` does not throw, the result must equal `BigInteger.valueOf(a).add(BigInteger.valueOf(b))` once confirmed within `int` range. This is a **property-based testing approach**; choose an appropriate data range and framework when adopting it in a large project.

### 9.3 Purposeful Exception Testing

A test accepting "any exception passes" can mask an unintended `NullPointerException` thrown before the code even reaches the overflow condition. `assertThrows(ArithmeticException.class, ...)` or a helper checking the specific error class distinguishes error sources. Assert exception messages only if the message is part of the public contract; otherwise prefer error type/behavior since messages can vary across versions and contexts.

Make test failures diagnostic: include the tested input, expected outcome, actual value, and business rule. Avoid tests dependent on random iteration order of unordered collections, wall-clock time, default locale, or encoding differences unless those factors are part of the requirements.

## 10. Common Mistakes and Fixes

| Mistake | Impact | Fix |
|---|---|---|
| Treating `null`, `""`, and `"   "` as the same | Hides contract bugs and leaves test gaps | Separate each group; use `isEmpty`/`isBlank` per their meaning |
| Calling `isBlank()` directly on `null` | Unexpected `NullPointerException` | Choose a null policy and check/`requireNonNull` explicitly |
| Returning `null` from an `Optional<T>` method | Callers cannot trust the return type | Return `Optional.empty()` when no value is present |
| Calling `Optional.get()` without checking empty | `NoSuchElementException` | Use `orElseThrow` intentionally, `orElse`, `orElseGet`, or handle empty |
| Assigning `int` addition to `long` thinking it avoids overflow | Overflow happens before assignment | Cast an operand first or use overflow-checking math |
| Testing only 0 and 1 | Misses boundary bugs | Test `MIN/MAX`, near-boundary, and out-of-bounds |
| Using `Math.abs` assuming non-negative output | `Integer.MIN_VALUE` stays negative | Widen first or use wider-range arithmetic |
| Assuming `7 / 2` equals `3.5` | Integer division truncates decimals | Choose the right types and rounding rules |
| Using `double` for exact monetary comparisons | Introduces binary rounding error | Use `BigDecimal` from appropriate decimal inputs |
| Comparing `BigDecimal` with `equals` when only numeric value matters | Different scales return `false` | Use `compareTo == 0` if contract does not require matching scale |
| Treating NaN as a finite number | Bad validation and abnormal downstream results | Use `Double.isNaN`/`Double.isFinite` |
| Treating `OptionalDouble.empty()` as 0 | Confuses missing data with an actual 0 average | Check `isEmpty()`/`isPresent()` |
| Using default `assert` to run demo tests | Assertions are disabled without `-ea` | Use a test framework or explicitly throw `AssertionError` |
| Testing only the happy path | Fails to catch broken error contracts | Test exact exceptions and missing/out-of-bounds results |

## 11. Self-Practice Exercises with Answers

**Exercise 1 — Empty data.** Predict `"".isEmpty()`, `" ".isEmpty()`, and `" ".isBlank()`.  
**Answer:** `true`, `false`, and `true` respectively. With `null`, neither `isEmpty` nor `isBlank` can be called directly.

**Exercise 2 — Absence vs. 0.** An API computes the average of a list of numbers and returns `OptionalDouble`. How do results differ for `[]` and `[0, 0]`?  
**Answer:** `[]` → `OptionalDouble.empty()`; `[0, 0]` → `OptionalDouble` containing `0.0`.

**Exercise 3 — Overflow and receiving type.** What is the value of `long x = Integer.MAX_VALUE + 1;`?  
**Answer:** `-2147483648L`, because the two-`int` addition overflows before widening to `long`. Write `(long) Integer.MAX_VALUE + 1` to get `2147483648L`.

**Exercise 4 — Exact exception type.** Do `Math.toIntExact((long) Integer.MAX_VALUE + 1)` and `Integer.parseInt("2147483648")` throw the same error?  
**Answer:** No. The first throws `ArithmeticException`; the second throws `NumberFormatException`.

**Exercise 5 — Decimal comparison.** Why is `new BigDecimal("1.0").equals(new BigDecimal("1.00"))` `false` while `compareTo(...)` is `0`?  
**Answer:** `equals` compares both value and scale; `compareTo` compares numeric ordering regardless of scale when values are equal.

**Exercise 6 — Limits of exact math.** When does `Math.addExact` still fail to satisfy an addition requirement?  
**Answer:** If a business-valid result exceeds `int` or `long` range, `addExact` throws; you must choose a wider type (such as `BigInteger`) and adjust the return type/contract.

**Exercise 7 — Fault-detecting tests.** Why is a test that merely calls `process(input)` and verifies "no exception thrown" insufficient?  
**Answer:** The method might return the wrong type, lose data, silently overflow, or return an incorrect absent result. You must assert expected values and result states, and add failure cases.

## 12. Official Java API Reference

- [Java SE 11 — String](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/String.html): `isBlank`, `strip`, `isEmpty`.
- [Java SE 11 — Optional](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/Optional.html) and [OptionalDouble](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/OptionalDouble.html): potentially absent results.
- [Java SE 11 — Math](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/Math.html): `addExact`, `multiplyExact`, `floorDiv`, `toIntExact`.
- [Java SE 11 — Integer](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/Integer.html) and [Double](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/Double.html): bounds and special floating-point values.
- [Java SE 11 — BigInteger](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/math/BigInteger.html) and [BigDecimal](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/math/BigDecimal.html): large integers, precision, and scale.
- [Java SE 11 — IntStream](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/stream/IntStream.html): `sum`, `average`, and result types.

**Long-term principle:** Write down the input/output contract before writing tests. Pick empty cases, boundary cases, out-of-bounds cases, and different-type cases to verify what the API **promises**, not merely what the program happens to do on favorable data.
