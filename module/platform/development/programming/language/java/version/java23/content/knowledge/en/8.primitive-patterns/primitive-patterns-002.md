# Primitive Patterns: Java 27 preview history and stable alternatives

Primitive patterns were originally designed to extend pattern matching to primitive types such as `int`, `long`, `float`, `double`, and `boolean`. In the preview, they made it possible to check whether a type conversion preserves information, capture the converted value in a pattern variable, use primitive types inside record patterns, and expand `switch` selector types.

The feature was first previewed in Java 23 (JEP 455), continued through Java 24, 25, and 26, and entered its fifth preview in Java 27 under JEP 532. **JDK 27/JEP 532 is the final preview that was released.** In Java 27, it remains a preview feature, not stable syntax.

**Latest status (29/11/2026):** on 09/11/2026, the Java language specification stewards announced that development of Primitive Types in Patterns, `instanceof`, and `switch` is stopping. **Draft JEP 8393282 for a sixth preview has been withdrawn. Primitive Patterns is scheduled to be removed from JDK 28, even when `--enable-preview` is enabled.** The announcement states that the design of exact numeric conversions needs to be considered alongside Project Valhalla's direction for numerics and user-defined numeric types. Therefore, the preview syntaxes in this guide are only for historical reference or maintaining existing code pinned to JDK 27; do not use them in new code or systems that need to run on JDK 28 or later. The announcement also mentioned a separate direction named Constant Patterns, which is a different design and requires waiting for an official specification/release before use. <https://www.mail-archive.com/amber-spec-experts@openjdk.org/msg00923.html>

**Current recommendation:** for new code, use stable Java mechanisms: range checks before narrowing numeric types, `Math.*Exact` for integer arithmetic that needs overflow detection, `Double.isFinite`/`Float.isFinite` to exclude `NaN` and infinities, `if`/`else` for numeric range classification, and record patterns with `var` when you only need to read components in their original types. The primitive patterns examples below are kept specifically for reading or maintaining JDK 27 code.

## 1. Reproducing historical preview code on JDK 27

Use this section only when you need to reproduce or maintain legacy code compiled for JDK 27. This is not a recommended configuration for new projects. Use both `javac` and `java` from the same JDK 27; verify versions before practicing:

```bash
java -version
javac -version
```

For a source file `PrimitivePatternsLab.java`, compile as follows:

```bash
javac --enable-preview --release 27 -d out PrimitivePatternsLab.java
```

Running the program also requires enabling preview:

```bash
java --enable-preview -cp out PrimitivePatternsLab
```

The two options have different meanings:

- `--release 27` instructs the compiler to apply the language level and APIs of Java 27.
- `--enable-preview` permits using the preview features of the selected release itself.

Enabling preview at compile time alone is not enough; the runtime also needs `--enable-preview`. These two commands apply only to JDK 27. According to the Java language team's announcement, JDK 28 will remove this feature completely, so adding `--enable-preview` to a JDK 28 run command will not restore the syntax. Code using a preview feature from an older release is not guaranteed to compile or run on a newer release. If using Maven, Gradle, or an IDE to reproduce the exercise on JDK 27, the corresponding configuration must pass the preview option to both the compiler and the application or test runner process.

## 2. Historical syntax: checking conversions with `instanceof`

In regular Java, numeric casting can lose data without throwing an exception. For example, casting a large `int` to `byte` keeps only the portion of the value representable in `byte`; the result can differ greatly from the original value.

```java
int amount = 2345323;
byte narrowed = (byte) amount;

System.out.println(narrowed); // 107
```

Primitive patterns made it possible to check beforehand whether a conversion is safe. The pattern matches only when the conversion loses no information:

```java
static void printAsByte(int value) {
    if (value instanceof byte small) {
        System.out.println("Byte value: " + small);
    } else {
        System.out.println("Cannot convert exactly to byte: " + value);
    }
}

// printAsByte(42);  -> Byte value: 42
// printAsByte(200); -> Cannot convert exactly to byte: 200
```

`value instanceof byte small` both checks the `int` to `byte` conversion and creates the pattern variable `small` with the converted value if the check succeeds. When the value lies outside the `byte` range (`-128` to `127`), the pattern does not match; the program does not receive a truncated value.

If you only need a true/false result without a new variable, you can use the type comparison form:

```java
if (value instanceof byte) {
    System.out.println((byte) value);
}
```

This form only checks safety; it does not perform the conversion automatically and does not create a pattern variable. When you need the converted result, the form with a pattern variable is usually clearer.

Safety does not mean two types share the same value range. It depends on the specific conversion and the value being checked:

```java
static void inspectNumber(float value) {
    if (value instanceof double precise) {
        System.out.println("Converted exactly to double: " + precise);
    }

    if (value instanceof int whole) {
        System.out.println("Exact integer value: " + whole);
    } else {
        System.out.println("Converting to int will lose information: " + value);
    }
}
```

Converting `float` to `double` always preserves the exact binary value of the `float`. Converting `float` to `int` is safe only when the value can be represented exactly as an `int`, such as having no fractional part and fitting within the `int` range. `2.5f` does not match `int`, because a regular cast would drop the fractional part.

## 3. Historical syntax: primitive patterns in record patterns

Record patterns have been a stable feature since Java 21. The extension allowing primitive component types to appear directly inside a record pattern remained in preview in Java 27.

```java
record Cup(double volume) { }

static void inspectCup(Cup cup) {
    if (cup instanceof Cup(float volume)) {
        System.out.println("Volume represented exactly as float: " + volume);
    } else {
        System.out.println("Cannot convert volume to float while preserving value");
    }

    if (cup instanceof Cup(int whole)) {
        System.out.println("Whole volume: " + whole);
    }
}

// inspectCup(new Cup(34.567f));
// Can match Cup(float volume), because the float value is stored exactly in double.
//
// inspectCup(new Cup(34.567d));
// Does not match Cup(float volume) if converting back to float changes the value.
```

The pattern `Cup(float volume)` checks whether the record's `double` component can be converted to `float` without losing information. For `Cup(int whole)`, the conversion also requires the value to have no fractional part and lie within the `int` range. If the condition is not met, the entire record pattern fails to match.

Primitive patterns could also be nested across multiple levels of record patterns. Each primitive component is checked under the same safe-conversion rules; the outer record pattern matches only when all corresponding subpatterns match.

## 4. Historical syntax: primitive types as `switch` selectors

Before this extension, `switch` selectors supported `char`, `byte`, `short`, `int`, enums, `String`, and their corresponding wrapper types according to Java rules. In the Java 27 preview, the selector could also be `long`, `float`, `double`, `boolean`, and their corresponding boxed types (`Long`, `Float`, `Double`, `Boolean`).

Example classifying a `long` capacity using guarded patterns:

```java
static String classifySize(long bytes) {
    return switch (bytes) {
        case long value when value < 0L -> "Invalid data";
        case long value when value < 1_000_000L -> "Small";
        case long value when value < 1_000_000_000L -> "Medium";
        case long value -> "Large";
    };
}
```

The pattern `long value` binds the selector value to the variable `value`. The `when` clause adds a condition to each branch. The final pattern has no guard, so it matches all remaining `long` values and makes the switch expression exhaustive.

`float` or `double` could be used as a selector to classify measurements, scores, or performance thresholds:

```java
static String classifyScore(float score) {
    return switch (score) {
        case float value when value < 0.0f -> "Negative score";
        case float value when value <= 5.0f -> "Within valid range";
        case float value -> "Above limit or Not-a-Number (NaN)";
    };
}
```

A `boolean` selector was also supported:

```java
static String accessMessage(boolean authenticated) {
    return switch (authenticated) {
        case true -> "Access granted";
        case false -> "Access denied";
    };
}
```

With a `long`, `float`, `double`, or `boolean` selector, `case` constant labels must have the same type as the selector or its corresponding boxed type. For example, when the selector is `float`, use `0.0f`; the label `0` has type `int` and is incompatible. Two floating-point constants with the same representation also cannot appear as separate labels because they create duplicate labels.

## 5. Historical syntax: using `when` and controlling branch order

`when` is a guard: the branch matches only if the value matches the pattern and the boolean expression after `when` evaluates to `true`. The pattern variable can be used directly inside the guard:

```java
static String describeTemperature(double celsius) {
    return switch (celsius) {
        case double t when t < 0.0d -> "Below freezing";
        case double t when t < 25.0d -> "Cool";
        case double t when t < 35.0d -> "Warm";
        case double t -> "Hot or special value";
    };
}
```

Branches are evaluated in order of appearance. The compiler reports an error if a branch can never be selected because an earlier branch already covers all of its values; this is a dominance error. An unguarded pattern typically covers all values that can be safely converted to its type, so general patterns should be placed after specific branches.

For example, if the selector is `float`, `case double d` is a pattern that covers all `float` values because converting from `float` to `double` is always exact. Placing this pattern before another branch may cause the compiler to report the subsequent branch as unreachable due to being dominated by the earlier pattern.

For switches on floating-point numbers, pay particular attention to:

- Use type-correct suffixes for constants: `1L`, `1.0f`, `1.0d`.
- Do not declare two float/double labels with the same binary representation.
- Add a branch covering remaining values, including `NaN` if business logic needs to classify it separately.
- Place narrow or guarded branches before general patterns.

## 6. Sample program for maintaining JDK 27 code

Create a file named `PrimitivePatternsLab.java` with the following contents. The example combines numeric conversion checks, record patterns, a primitive switch selector, and `when` guards:

```java
public class PrimitivePatternsLab {
    record Cup(double volume) { }

    static void printAsByte(int value) {
        if (value instanceof byte small) {
            System.out.println(value + " -> byte " + small);
        } else {
            System.out.println(value + " does not convert exactly to byte");
        }
    }

    static String classifyScore(float score) {
        return switch (score) {
            case float value when value < 0.0f -> "Negative score";
            case float value when value <= 5.0f -> "Within valid range";
            case float value -> "Out of range or NaN";
        };
    }

    static void inspectCup(Cup cup) {
        if (cup instanceof Cup(float volume)) {
            System.out.println("float: " + volume);
        } else {
            System.out.println("Cannot convert exactly to float");
        }
    }

    public static void main(String[] args) {
        printAsByte(42);
        printAsByte(200);

        System.out.println(classifyScore(4.5f));
        System.out.println(classifyScore(Float.NaN));

        inspectCup(new Cup(34.567f));
        inspectCup(new Cup(34.567d));
    }
}
```

Compile and run with JDK 27:

```bash
javac --enable-preview --release 27 -d out PrimitivePatternsLab.java
java --enable-preview -cp out PrimitivePatternsLab
```

Sample output:

```text
42 -> byte 42
200 does not convert exactly to byte
Within valid range
Out of range or NaN
float: 34.567
Cannot convert exactly to float
```

The output of the `Cup` example shows the difference between the two input values. `34.567f` is widened to `double` when passed to the constructor; the `double` value stores the exact original binary value of the `float`, so it can be converted back to `float`. The literal `34.567d` is a different `double` value and generally cannot be converted to `float` while preserving its value.

## 7. Recommended stable writing style for new code

Because primitive patterns are scheduled to be removed from JDK 28, application code should explicitly express conversion conditions using stable APIs and language constructs. This is the section to apply to new code and requires no `--enable-preview`.

### Range checking before narrowing integer types

For `int` to `byte`, check the range before casting:

```java
import java.util.Optional;

static Optional<Byte> toByteExact(int value) {
    if (value < Byte.MIN_VALUE || value > Byte.MAX_VALUE) {
        return Optional.empty();
    }
    return Optional.of((byte) value);
}
```

For `long` to `int`, you can use `Math.toIntExact`, a stable API that throws `ArithmeticException` if the value exceeds the `int` range:

```java
static int toIntExact(long value) {
    return Math.toIntExact(value);
}
```

### Checking conversions from floating-point numbers

If business rules require a `double` to convert to `int` without losing a fractional part or overflowing the range, check finiteness, value range, and integrality before casting:

```java
import java.util.OptionalInt;

static OptionalInt toIntExact(double value) {
    if (!Double.isFinite(value)
            || value < Integer.MIN_VALUE
            || value > Integer.MAX_VALUE
            || value != Math.rint(value)) {
        return OptionalInt.empty();
    }
    return OptionalInt.of((int) value);
}
```

`Math.rint` returns the closest integer value as a `double`; comparing against the original value ensures no fractional part is dropped. When working with currency or decimal numbers that require exactness per business rules, consider `BigDecimal` and methods like `intValueExact()` instead of `float` or `double`.

### Using `if` to classify `long`, `float`, `double`, or `boolean`

JDK 28 will no longer support the preview's primitive selector extensions. For range-based conditions, `if`/`else` is stable and readable:

```java
static String classifyScore(double score) {
    if (Double.isNaN(score)) {
        return "Not a number";
    }
    if (score < 0.0d) {
        return "Negative score";
    }
    if (score <= 5.0d) {
        return "Within valid range";
    }
    return "Above limit";
}
```

For a finite set of values, you can map data to an `enum` with explicit conditions and then use a stable `switch` on the enum. For `boolean`, use `if` or the conditional operator `?:` if you only need to pick one of two values.

### Keeping pattern matching stable at reference-type boundaries

Pattern matching for reference types and record patterns are stable. If you need to read a primitive record component without converting it to another type, use `var` to obtain the exact declared type:

```java
record Cup(double volume) { }

static void printCup(Cup cup) {
    if (cup instanceof Cup(var volume)) {
        // volume has type double, matching the record component type.
        System.out.println("Volume: " + volume);
    }
}
```

If checking a wrapper object, use a stable reference type pattern:

```java
static void printInteger(Object value) {
    if (value instanceof Integer number) {
        System.out.println(number);
    }
}
```

`Cup(var volume)` does not check whether `double` can be converted to `float`; it simply extracts the component in its original `double` type. If conversion is needed, call a separate range/precision check helper.

### Following Constant Patterns

The Primitive Patterns withdrawal announcement noted that the language team intends to introduce a separate feature called Constant Patterns. The design is described as bringing part of the work to `switch`, including supporting more primitive types in `switch` and allowing constants to appear nested inside record patterns. This is not Primitive Patterns under a different name: it is not synonymous with pattern variables that check exact numeric conversions. As of this article's update, treat Constant Patterns only as an announced design direction; wait for an official JEP and release documentation before adopting it in code.

## 8. Optional exercises for understanding legacy JDK 27 code

1. Write a method that takes an `int` and uses an `instanceof` pattern to check whether the value can be converted exactly to `short`. Print the pattern variable if successful.
2. Create a record `SensorReading(double value)` and check whether the component can be converted exactly to `float` or `int` using a record pattern.
3. Write a switch expression taking `long durationMillis` that classifies negative duration, under one second, under one minute, and one minute or more. Use `when` for value ranges.
4. Write a switch expression taking `boolean` to return two different messages. Then explain when this style is more readable than the conditional operator `?:`.
5. Try replacing the final `case float value` with a general pattern placed at the start of the switch, observe the dominance error, and explain why the subsequent branches cannot be selected.

## 9. Status and applicability limits

- Java 27 (JEP 532) is the fifth preview and the final released preview containing Primitive Patterns. Enable this feature only when reproducing or maintaining code specifically targeting JDK 27.
- Draft JEP 8393282 for a sixth preview has been withdrawn. Per the November 9, 2026 announcement, JDK 28 is scheduled to remove Primitive Patterns completely, even with `--enable-preview`. Before upgrading from JDK 27, replace `instanceof` with primitive types, primitive patterns in records, and `long`/`float`/`double`/`boolean` switch selectors with the corresponding stable alternatives.
- Code using a preview feature from one release has no compatibility guarantee with the next release. Do not publish libraries or public APIs that depend on this preview syntax.
- Primitive patterns used to help verify information-preserving numeric conversions, but they do not replace business rules such as quota limits, units of measure, or rounding rules.
- Do not use `float` or `double` for currency or decimal numbers requiring business exactness. Choose an appropriate data type, such as `BigDecimal`, and define explicit rounding rules.

## References

- [JEP 532: Primitive Types in Patterns, instanceof, and switch (Fifth Preview)](https://openjdk.org/jeps/532): goals and preview scope for Java 27.
- [JEP 8393282: Primitive Types in Patterns, instanceof, and switch (Sixth Preview, withdrawn)](https://openjdk.org/jeps/8393282): withdrawn draft JEP for the sixth preview.
- [Java SE 27 Language Guide — Primitive Types in Patterns, instanceof, and switch](https://docs.oracle.com/en/java/javase/27/language/primitive-types-patterns-instanceof-switch.html): overview of primitive pattern contexts.
- [Java SE 27 Language Guide — Safe Casting with instanceof and switch](https://docs.oracle.com/en/java/javase/27/language/safe-casting-instanceof-switch.html): safe conversions, exactness, and `instanceof` usage.
- [Java SE 27 Language Guide — Record Patterns](https://docs.oracle.com/en/java/javase/27/language/record-patterns.html): record patterns and patterns for primitive components.
- [Java SE 27 Language Guide — Switch Expressions and Statements](https://docs.oracle.com/en/java/javase/27/language/switch-expressions-statements.html): primitive selectors, `case` labels, and exhaustiveness conditions.
- [Java SE 27 Language Guide — Preview Features](https://docs.oracle.com/en/java/javase/27/language/preview-language-vm-features.html): how to enable preview for compiler and runtime.
- [Java Language Specification, Java SE 27 — Primitive Types in Patterns (Fifth Preview)](https://docs.oracle.com/javase/specs/jls/se27/preview/specs/primitive-types-in-patterns-instanceof-switch-jls.html): preview language specification for Java 27.
- [Withdrawing the Primitive Patterns preview feature — Amber spec-experts, 09/11/2026](https://www.mail-archive.com/amber-spec-experts@openjdk.org/msg00923.html): announcement stopping development, withdrawing the sixth preview, and removing from JDK 28.
- [Withdrawing the Primitive Patterns Preview Feature — Inside Java, 11/11/2026](https://inside.java/2026/11/11/withdraw-primitive-patterns-preview/): public announcement regarding the decision to withdraw the feature.
