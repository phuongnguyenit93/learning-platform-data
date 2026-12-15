# Java 26 fourth preview; Java 27 continues fifth preview

Primitive patterns extend Java's pattern matching to work directly with primitive types such as `int`, `long`, `double`, and `boolean`. This feature allows testing whether a value can be converted exactly to a primitive type, declaring pattern variables of primitive types, and using those patterns in `instanceof`, `switch`, and record pattern components.

The feature remains in preview status in Java 26 and Java 27. Java 26 introduces the fourth preview via JEP 530; Java 27 continues in a fifth preview via JEP 532. According to the Java SE 27 Language Specification, the fifth preview makes no normative semantic changes compared to the previous proposal. Therefore, you can learn and experiment with it on JDK 27, but you should not yet use this feature as a stable language contract for production applications.

## Learning objectives

After this lesson, you can:

- Explain primitive type patterns and distinguish them from type patterns for reference types.
- Use `instanceof` to test whether a primitive conversion is exact.
- Use primitive patterns in `switch` and record patterns.
- Understand why a pattern only matches when the conversion loses no information and throws no exception.
- Recognize the changes to exactness and dominance in Java 26, along with the fifth preview status in Java 27.
- Compile and run examples using the appropriate JDK with `--enable-preview`, and evaluate upgrade risks.

## 1. Preview history and current status

Primitive patterns have evolved across multiple JDK releases:

| Java SE | JEP | Status |
|---|---|---|
| 23 | JEP 455 | First preview |
| 24 | JEP 488 | Second preview |
| 25 | JEP 507 | Third preview |
| 26 | JEP 530 | Fourth preview; refined exactness and tightened dominance checks in `switch` |
| 27 | JEP 532 | Fifth preview; no normative semantic changes compared to the previous preview |

At the present time, JDK 27 has reached general availability, yet primitive patterns remain a preview feature. JDK 27 is a non-LTS feature release; Java 25 is currently the LTS release. The number of previews indicates that the specification is still being refined, not that the syntax is already stable for every application to depend on long-term.

Pattern matching features for reference types were already standardized in earlier Java versions. This lesson uses only primitive patterns and their related extensions; do not confuse them with regular type patterns that have already become permanent features.

## 2. What problem do primitive patterns solve?

Before primitive patterns, type patterns typically tested whether a reference belonged to an expected reference type:

```java
Object value = "Java";

if (value instanceof String text) {
    System.out.println(text.toUpperCase());
}
```

Primitive patterns extend that style to primitive types:

```java
Object value = Integer.valueOf(42);

if (value instanceof int number) {
    System.out.println(number + 1);
}
```

If the value inside `value` can be converted exactly to `int`, the pattern matches and the variable `number` is initialized with the `int` value. With `Integer.valueOf(42)`, the conversion includes unboxing from `Integer` to `int` and loses no data.

Primitive patterns also support testing for safe narrowing conversions:

```java
static void printByteIfExact(int value) {
    if (value instanceof byte small) {
        System.out.println("Byte value: " + small);
    } else {
        System.out.println("Cannot convert to byte while preserving value");
    }
}
```

With `value = 10`, the pattern `byte small` matches. With `value = 1000`, the pattern does not match because converting `1000` to `byte` would lose information. The test does not return a truncated value that the program might accidentally misuse.

## 3. Exact testing conversion: matching only when information is preserved

The core rule of primitive patterns is that the conversion used to test the pattern must be *exact*: the result must not lose information and must not throw an exception. If a conversion consists of multiple steps, every step must be exact for the entire test to succeed.

Common scenarios:

| Source type | Target pattern | Match condition |
|---|---|---|
| `int` | `long` | Always matches because widening conversion preserves the value |
| `int` | `byte` | Matches only if the value is within the `byte` range |
| `double` | `int` | Matches only if the conversion loses no fractional part, sign, range, or other information |
| `Integer` | `int` | Matches if the reference is not `null` and unboxing succeeds |
| `Object` containing `Integer` | `int` | Matches if the reference type check, unboxing, and conversion all succeed and are exact |

For example, testing whether a `double` can be represented exactly as an `int`:

```java
static boolean isExactInt(double value) {
    return value instanceof int number;
}
```

`12.0` can match because converting to `int` still yields `12`. `12.5`, `Double.NaN`, and infinity do not match because converting them to `int` does not preserve the value. Similarly, converting `long` to `double` can lose precision for some large values; not every widening conversion can be assumed to be exact.

The specification defines exactness based on comparing values in an intermediate type chosen according to the source and target type pair. For `int` to `byte`, for instance, the check must detect both loss of sign and loss of magnitude. Do not replace the language rules with a cast and then assume that casting back to the original type always detects data loss.

`null` is not a primitive value. When the source expression is a `null` reference, a primitive type pattern does not match. This also avoids unboxing `null` and causing a `NullPointerException` during pattern testing.

## 4. Using primitive patterns with `instanceof`

`instanceof` can be used in two forms:

- Type comparison: tests whether a value can be converted exactly to the named type, without declaring a pattern variable.
- Pattern matching: tests and simultaneously declares a pattern variable for use if the test succeeds.

Example:

```java
static void inspect(Object value) {
    if (value instanceof int) {
        System.out.println("Can be converted exactly to int");
    }

    if (value instanceof int number) {
        System.out.println("int value: " + number);
    }
}
```

The two expressions above do not mean that every object is an instance of an `int` class. Primitive types are not classes. They check the testing conversion from the static type of the expression to `int`, including any necessary reference conversion or unboxing steps and runtime exactness checks.

Example of validating input data from an API returning `Object`:

```java
static int parseCount(Object raw) {
    if (raw instanceof int count && count >= 0) {
        return count;
    }
    throw new IllegalArgumentException("Count must be a non-negative integer");
}
```

This snippet accepts values that can be converted exactly to `int`, such as a valid `Integer`. It rejects `null`, strings, numeric values that cannot be converted exactly, or incompatible types. In real-world applications, clearly define the input types allowed by the API so that error messages align with the API contract.

## 5. Using primitive patterns in `switch`

`switch` is extended to work with primitive types and patterns that have appropriate conversions. The following example classifies a `double` value by its ability to convert exactly to other numeric types:

```java
static String classify(double value) {
    return switch (value) {
        case int number -> "Exact int value: " + number;
        case long number -> "Exact long value: " + number;
        case double number -> "double value: " + number;
    };
}
```

Illustrative examples:

| Input | Matching branch | Reason |
|---:|---|---|
| `12.0` | `case int` | Converts to `int` without data loss |
| `3000000000.0` | `case long` | Outside `int` range, but converts to `long` exactly |
| `12.5` | `case double` | Cannot convert to `int` or `long` while preserving the fractional part |
| `Double.NaN` | `case double` | Conversion to an integral type is inexact |

`case double number` is placed last because it matches every `double` value and is therefore an unconditional pattern for a `double` selector. If placed before a narrower pattern, the subsequent branches would be unreachable and the compiler would report a dominance error.

A `switch` expression must be exhaustive. In the example above, the `double` branch covers the remaining values. With a wrapper or reference type selector, pay attention to `null`: `null` is not in the value domain of a primitive type pattern. If the input can be null, handle it explicitly with `case null` or check before switching; do not rely on a primitive pattern to handle null.

## 6. Primitive patterns in record patterns

Primitive patterns can appear as components of a record pattern. This is useful when a record stores generic or wrapper data, while the processing logic needs a primitive type:

```java
record Reading(Object rawValue) {}

static void printReading(Object input) {
    if (input instanceof Reading(int value)) {
        System.out.println("Reading: " + value);
    } else {
        System.out.println("No exact int reading");
    }
}
```

With `new Reading(Integer.valueOf(25))`, the record pattern can match and the variable `value` receives `25`. If the component is a string, a number that does not convert exactly, or `null`, the pattern does not match. Reading the component is performed through the record's accessor; if the accessor completes abruptly, matching may terminate with a `MatchException` according to record pattern rules.

This technique is not a substitute for clear data type design. If a record always represents an integer, declaring the component as `int` or `Integer` is usually clearer than `Object`. Primitive patterns are useful when handling dynamically typed data or when branching based on exact convertibility.

## 7. Notable changes in Java 26 fourth preview

Java 26 continues the feature via JEP 530 and adjusts two important areas compared to the previous preview.

### Exactness and unconditionally exact conversions

The specification distinguishes:

- **Exact testing conversion:** a specific value converts without losing information and without throwing an exception.
- **Type-based unconditionally exact conversion:** it can be determined from the source and target types that every applicable value converts exactly.
- **Value-based unconditionally exact conversion:** it can be determined that a specific constant expression converts exactly, even though the conversion in general is not always exact for all values of the source type.

This distinction helps the compiler determine which patterns always match, which switches are exhaustive, and which branches are dominated. It also prevents the compiler from drawing incorrect conclusions when a widening conversion can lose precision, such as `int` to `float` or `long` to `double`.

### Stricter dominance checks in `switch`

A case is dominated if every value it can match has already been handled by a preceding branch. Java 26 expands this check based on conversions determined to be unconditionally exact, including certain constant expressions.

Example:

```java
static String describe(Integer value) {
    return switch (value) {
        case Integer number -> "Integer: " + number;
        case 42 -> "Forty two"; // Compile-time error: dominated
    };
}
```

The pattern `Integer number` already matches every non-null `Integer` value, so the constant branch `42` can never be selected. Place specific branches before general ones and do not declare cases that the compiler determines are unreachable.

Another example of an unconditional pattern:

```java
static String describe(int value) {
    return switch (value) {
        case byte small -> "byte range: " + small;
        case short medium -> "short range: " + medium;
        case int number -> "int: " + number;
    };
}
```

Narrower patterns are tested first; `case int` is an unconditional pattern for an `int` selector, so it is placed last to cover all remaining values. Changing the case order can cause the compiler to report a dominance error because a preceding branch covers a subsequent one.

## 8. Java 27 fifth preview: what changed?

Java 27 continues primitive patterns via JEP 532. The Java SE 27 Language Specification records the fifth preview and explicitly states that there are no normative changes to the proposed language. The specification documentation is updated to align with the Java 27 JLS and corresponding API/spec links.

This means the examples and principles of exactness, pattern matching, switch exhaustiveness, and dominance in this lesson remain an appropriate basis for experimenting on JDK 27. However, the status is still preview. Do not interpret JDK 27 reaching GA as meaning primitive patterns have also become a permanent feature; the JDK lifecycle and the status of individual JEPs are separate matters.

## 9. Compiling and running with preview on the matching JDK

A preview feature can only be compiled using the JDK of the exact release that previews that feature. Use JDK 26 for the fourth preview or JDK 27 for the fifth preview:

**JDK 26 — JEP 530:**

```bash
javac --release 26 --enable-preview -Xlint:preview PrimitivePatternsDemo.java
java --enable-preview PrimitivePatternsDemo
```

**JDK 27 — JEP 532:**

```bash
javac --release 27 --enable-preview -Xlint:preview PrimitivePatternsDemo.java
java --enable-preview PrimitivePatternsDemo
```

Check `java --version` and `javac --version` before running. The compiler and runtime must be on the same preview version. For example, do not use JDK 27 to enable Java 26 preview simply by setting `--release 26`; `--enable-preview` only enables preview features of the current JDK release.

If using Maven or Gradle, configure `--enable-preview` for both the compilation tasks and the JVM running tests/applications. Add the flags only to the source sets or modules that actually use the feature. Do not enable preview repository-wide if other modules do not need it.

## 10. When should you use it?

Primitive patterns are useful when you need to validate dynamic numeric data, decode values from objects/wrappers, branch based on lossless convertibility, or process records with generic components. They can reduce manual wrapper checks, casts, and exception handling.

However, because this is still a preview feature:

- Do not publish production library APIs that depend on preview syntax.
- Do not persist class files compiled with preview to deploy on a runtime of a different release.
- Do not enable preview in production merely to use experimental syntax.
- Keep critical data conversion logic covered by tests for boundary values, overflow, floating-point values, `NaN`, infinity, and `null`.
- When the feature is finalized in a future JDK, read the JEP and release notes of that specific release before removing preview flags or changing the source level.

If an application needs to run in production today, continue using APIs and pattern matching already standardized in the target JDK; validate numeric data with range comparisons and explicit conversions when needed. Migrate to primitive patterns only after the feature becomes final in a release supported by the application.

## 11. Practice exercise

Write a program that validates data received from a source returning `Object`. The program needs to accept integers, reject invalid data, and classify `double` values by the numeric type that can represent them exactly.

**Requirements:**

1. Write `parseCount(Object raw)` using `instanceof int count` to accept values that convert exactly to a non-negative `int`.
2. Write a method that checks whether an `int` converts exactly to `byte`.
3. Write a `switch` expression taking a `double`, testing `int`, then `long`, and then using `double` as the final catch-all branch.
4. Create a record `Reading(Object rawValue)` and use the record pattern `Reading(int value)` to read the data.
5. Run the examples on JDK 26 and JDK 27 with the appropriate preview flags for each JDK.
6. Test cases with `null`, `Integer`, strings, numbers outside the `byte` range, decimal numbers, `NaN`, and infinity.
7. Explain why the feature is not yet considered a stable API/language feature for production.

**Expected outcomes:**

- Valid `Integer` values can be unboxed to match the `int` pattern.
- `int` only matches `byte` when the conversion loses no data.
- Integral `double` values can match `int` or `long` if represented exactly; fractional numbers do not match integral branches.
- The final `double` branch makes the `switch` expression exhaustive.
- `null` does not match primitive patterns; invalid data is handled explicitly.
- Both JDK 26 fourth preview and JDK 27 fifth preview require `--enable-preview` on their respective JDK versions.

## References

- [JEP 530: Primitive Types in Patterns, instanceof, and switch (Fourth Preview)](https://openjdk.org/jeps/530): fourth preview proposal in JDK 26.
- [Java SE 26 — Primitive Types in Patterns, instanceof, and switch (Fourth Preview)](https://docs.oracle.com/javase/specs/jls/se26/preview/specs/primitive-types-in-patterns-instanceof-switch-jls.html): Java 26 rules for conversions, exactness, pattern matching, switch, and dominance.
- [Java Language Changes by Release — Java SE 26](https://docs.oracle.com/en/java/javase/26/language/java-language-changes-release.html): preview history and refinements of JEP 530.
- [JEP 532: Primitive Types in Patterns, instanceof, and switch (Fifth Preview)](https://openjdk.org/jeps/532): fifth preview proposal in JDK 27.
- [Java SE 27 — Primitive Types in Patterns, instanceof, and switch (Fifth Preview)](https://docs.oracle.com/en/java/javase/27/docs/specs/primitive-types-in-patterns-instanceof-switch-jls.html): Java 27 preview specification confirming no normative semantic changes.
- [Java Language Changes by Release — Java SE 27](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html): status of JEP 532 in Java 27.
- [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27all-relnotes.html): JDK 27 release information and updates.
