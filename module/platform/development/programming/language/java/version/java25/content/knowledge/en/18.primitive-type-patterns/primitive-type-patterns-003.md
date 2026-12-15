# Binding Primitive Pattern Variables and Using Values in Conditional Branches

## 1. Why Are Primitive Pattern Variables Needed?

In Java, much data comes from calculations, numeric APIs, libraries, or data structures with primitive types such as `int`, `long`, `float`, and `double`. When you need to check whether a value can convert to a narrower type without data loss, traditional code usually requires manual bounds checking followed by a cast:

```java
int raw = 120;

if (raw >= Byte.MIN_VALUE && raw <= Byte.MAX_VALUE) {
    byte small = (byte) raw;
    process(small);
}
```

If a condition is forgotten or the cast is wrong, a primitive conversion can silently lose most of the value. For example, casting `1000` from `int` to `byte` produces `-24`.

**Primitive type patterns** allow testing convertibility and declaring the variable holding the converted value in one step:

```java
int raw = 120;

if (raw instanceof byte small) {
    process(small);
}
```

The pattern variable `small` is initialized only when the value can convert to `byte` without losing information. Inside the true branch, you directly use a variable already typed as `byte`, without casting again.

This feature belongs to **JEP 507 — Primitive Types in Patterns, instanceof, and switch (Third Preview)** of Java 25. It extends pattern matching to primitive types, enabling safe checks between numeric types, value tests in `instanceof`, record component deconstruction, and patterns in `switch`.

### Learning Outcomes

After this lesson, you will be able to:

1. Understand how a primitive pattern variable is declared and initialized.
2. Distinguish exact conversions from potentially lossy casts.
3. Use pattern variables in `if` branches, `&&` expressions, and early-exit flows.
4. Understand why a pattern variable cannot be used in a branch where the test may have failed.
5. Use primitive patterns with wrappers, record patterns, and guarded `switch` arms.
6. Compile and run Java 25 examples properly in preview mode.
7. Recognize differences between Java 25, Java 26, and newer preview statuses.

> **Feature Status:** Primitive type patterns are not a permanent feature of Java 25. Java 25 provides the third preview; Java 26 documentation lists the fourth preview, and Java 27 documentation currently lists the fifth preview. You can study, test, and evaluate it in a controlled environment; do not treat preview syntax as a compatibility commitment for production.


## 2. What Is a Primitive Type Pattern?

A type pattern consists of a type and a pattern variable. For reference types, the familiar syntax is:

```java
if (value instanceof String text) {
    System.out.println(text.length());
}
```

With a primitive type pattern, the type declared for the pattern variable is a primitive type:

```java
double measurement = 42.0;

if (measurement instanceof int whole) {
    System.out.println(whole);
}
```

Here:

- `measurement` is the expression being tested, with type `double`.
- `int` is the target type of the pattern.
- `whole` is the pattern variable initialized if the conversion from `double` to `int` is exact.
- If the conversion loses fractional digits, overflows the range, or loses sign, the pattern does not match.

Primitive patterns do not allocate wrapper objects just to perform the check. When the test succeeds, the pattern variable holds a primitive value of the declared type.

### 2.1. Two Ways to Use `instanceof`

The Java 25 preview lets you test convertibility without declaring a variable:

```java
int value = 100;

if (value instanceof byte) {
    // Only knows that value can convert to byte exactly.
    byte result = (byte) value;
}
```

If you need to use the converted value, use a pattern variable:

```java
int value = 100;

if (value instanceof byte small) {
    // small already has type byte and holds the converted value.
    sendToLegacyDevice(small);
}
```

The second form is usually clearer because the test and the used value are bound together. Type testing does not mutate the source variable; `value` remains an `int`.

### 2.2. Applicable Primitive Types

Primitive type patterns apply to all primitive types:

| Category | Types |
|---|---|
| Integral | `byte`, `short`, `char`, `int`, `long` |
| Floating-point | `float`, `double` |
| Boolean | `boolean` |

Whether a pattern matches also depends on the testing conversion between the source type and target type. Not every pair of types can convert exactly for all values.

## 3. Core Condition: The Conversion Must Be Exact

Primitive patterns use a **testing conversion**. A value matches the pattern if converting it to the target type loses no information and throws no exception. If the condition is not met, the test returns `false` and the pattern variable is not initialized.

This differs from a regular cast:

```java
int raw = 1000;
byte truncated = (byte) raw;

System.out.println(truncated); // -24
```

The cast above executes, yet the value changed. A primitive pattern rejects an inexact conversion:

```java
int raw = 1000;

if (raw instanceof byte small) {
    // Does not run: 1000 cannot be represented as byte.
    System.out.println(small);
} else {
    System.out.println("Value is outside byte range");
}
```

### 3.1. Exact Conversion Depends on Value

There are type pairs for which only certain values convert exactly.

| Source → Target Type | Example Value | Result |
|---|---|---|
| `int` → `byte` | `100` | Matches; value representable as byte |
| `int` → `byte` | `128` | Does not match; exceeds byte range |
| `int` → `byte` | `-128` | Matches; exact lower bound |
| `int` → `float` | `42` | Matches; value represented exactly |
| `int` → `float` | `16_777_217` | Does not match; loses precision |
| `float` → `double` | Any valid float value | Matches; exact widening conversion |
| `float` → `int` | `100.0f` | Matches; no fractional part and within int range |
| `float` → `int` | `100.25f` | Does not match; loses fractional part |

Example checking byte range:

```java
static void printIfByte(int value) {
    if (value instanceof byte small) {
        System.out.println("byte = " + small);
    } else {
        System.out.println("Cannot convert exactly to byte: " + value);
    }
}
```

Sample calls:

```java
printIfByte(127);  // byte = 127
printIfByte(128);  // Does not match
printIfByte(-128); // byte = -128
printIfByte(-129); // Does not match
```

### 3.2. More Than Just Range Checking

For floating-point numbers, safe checking must also account for precision, sign, and special values:

```java
static void printWholeNumber(double value) {
    if (value instanceof int whole) {
        System.out.println("Exact integer: " + whole);
    } else {
        System.out.println("Cannot be represented exactly as int: " + value);
    }
}
```

Examples:

- `42.0` converts to `int` with value `42`.
- `42.5` does not match because the fractional part is lost.
- Values outside the `int` range do not match.
- `NaN` and infinity cannot convert exactly to an integral type.
- `-0.0` does not match when converting to an integral type because the negative sign of zero would be lost.

Do not replace a primitive pattern with hand-written range comparisons if the goal is to verify that a conversion preserves information. Floating-point types have their own representation rules; merely checking whether a value is less than or greater than a threshold is insufficient.

### 3.3. Distinguishing Always-Exact from Value-Dependent Conversions

Some conversions are known to be always exact, for example:

- `byte` to `int`.
- `int` to `long`.
- `float` to `double`.
- `byte` to `Byte` via boxing.

Other conversions are exact only for a subset of values, such as `int` to `byte` or `int` to `float`. The compiler uses the concept of unconditional exactness when analyzing exhaustiveness and pattern dominance in `switch`. This is critical when multiple case patterns could match the same value.

## 4. Using Pattern Variables in `if` Branches

The simplest pattern declares the variable right in the condition and uses it inside the true branch:

```java
static void handleQuantity(int quantity) {
    if (quantity instanceof short q) {
        // q exists only in the branch where conversion succeeded.
        System.out.println("short quantity: " + q);
        reserveLegacyInventory(q);
    } else {
        System.out.println("Quantity is not within short range");
    }
}
```

When the condition is true, the pattern variable is initialized. When the condition is false, the variable has no valid value and cannot be used in the `else` branch.

### 4.1. Check and Use Directly

Instead of checking and then casting again:

```java
static void writeByteOld(int value) {
    if (value >= Byte.MIN_VALUE && value <= Byte.MAX_VALUE) {
        byte converted = (byte) value;
        outputByte(converted);
    }
}
```

You can write:

```java
static void writeByte(int value) {
    if (value instanceof byte converted) {
        outputByte(converted);
    }
}
```

The variable `converted` is the already-validated conversion result. This reduces the risk of the check condition and the cast drifting out of sync after a code edit.

### 4.2. Pattern Variables Are Scoped to the Matching Branch

The example below is valid:

```java
static void inspect(int value) {
    if (value instanceof byte b) {
        System.out.println(b);
        logByteValue(b);
    }

    // b is not in scope here.
}
```

`b` cannot be accessed after the `if` block because the test might have returned `false`. Similarly, a pattern variable cannot be used in the `else` branch:

```java
if (value instanceof byte b) {
    use(b);
} else {
    // b is not initialized and cannot be used here.
    reportFailure();
}
```

This rule is flow scoping: a pattern variable's scope is determined by the paths along which the compiler knows for certain the test succeeded.


## 5. Using Pattern Variables with `&&`, `||`, and Negation

A pattern variable can be used in the remainder of a condition when control flow guarantees the pattern has matched.

### 5.1. Using `&&` for Additional Checks

`&&` evaluates its right-hand side only when its left-hand side is true. Therefore, if the left-hand side is a primitive pattern, the pattern variable can be used on the right-hand side:

```java
static void acceptPositiveByte(int raw) {
    if (raw instanceof byte b && b > 0) {
        System.out.println("Positive byte: " + b);
        process(b);
    }
}
```

Order matters:

1. The JVM tests `raw instanceof byte b`.
2. If the conversion is exact, variable `b` is initialized.
3. Only then is the condition `b > 0` evaluated.
4. If both conditions hold, the `if` branch executes.

If the pattern does not match, the right-hand side does not run and `b` need not have a value.

### 5.2. Using `!` for Early Exit

Negating a pattern is often useful for rejecting invalid values at the start of a method:

```java
static void sendToDevice(int raw) {
    if (!(raw instanceof byte value)) {
        throw new IllegalArgumentException("Value exceeds byte range");
    }

    // After the if, the compiler knows execution continues here
    // only when the primitive pattern has matched.
    device.write(value);
}
```

This is a concise guard clause. When the negated condition is true, the method exits by throwing an exception. When execution continues past the check, the pattern has definitely matched and `value` can be used.

The same technique works with `return`:

```java
static void processIfExact(int raw) {
    if (!(raw instanceof short value)) {
        return;
    }

    calculate(value);
}
```

### 5.3. Why Can't a Pattern Variable Be Used on the Right-Hand Side of `||`?

`||` evaluates its right-hand side when the left-hand side is false. If the left-hand side is a pattern, that case is precisely when the pattern failed to match, so the pattern variable is uninitialized:

```java
int raw = 100;

// Invalid: b is not definitely initialized on the right-hand side.
if (raw instanceof byte b || b == 0) {
    System.out.println("Matched");
}
```

To test a pattern along with an additional condition, use `&&`:

```java
if (raw instanceof byte b && (b == 0 || b > 10)) {
    System.out.println(b);
}
```

In this expression, `b` is read only after the pattern succeeds. The subexpression `b == 0 || b > 10` can use `||` because both sides are evaluated only after the variable already exists.

### 5.4. Do Not Infer Scope Simply from Parentheses

When a conditional expression is complex, ask: at the point where the pattern variable is read, does every control-flow path reaching it guarantee that the pattern matched?

Safe example:

```java
if (value instanceof byte b && isAllowed(b)) {
    persist(b);
}
```

Unsafe example:

```java
if (value instanceof byte b || isFallbackEnabled()) {
    // Cannot use b here: the true branch may come from the right-hand side.
}
```

If a condition becomes hard to read, split it into guard clauses or smaller `if` blocks so flow scoping is easy to verify.

## 6. Patterns with Wrappers and Null Values

Primitive patterns can also inspect values coming from reference types when an applicable testing conversion exists, such as unboxing from a wrapper to a primitive.

```java
Object raw = Integer.valueOf(42);

if (raw instanceof int number) {
    System.out.println(number + 1);
}
```

Here, the pattern tests whether the object can convert exactly to `int`. If it matches, `number` is a primitive `int`.

### 6.1. Null Wrappers Do Not Match Primitive Patterns

```java
Integer boxed = null;

if (boxed instanceof int value) {
    // Does not run; null cannot unbox to int.
    System.out.println(value);
} else {
    System.out.println("No int value");
}
```

The pattern returns `false` instead of letting unboxing throw a `NullPointerException`. This enables safe checking before using a primitive value.

### 6.2. Primitive Patterns Do Not Replace Domain Validation

For example, an `Integer` can convert exactly to `int`, yet that does not guarantee the value is valid per business rules:

```java
Integer ageFromRequest = 250;

if (ageFromRequest instanceof int age) {
    // Conversion succeeds, yet 250 is still not a valid age.
    if (age >= 0 && age <= 130) {
        registerAge(age);
    }
}
```

A primitive pattern answers only whether a type conversion is safe. Business rules such as age limits, monetary amounts, quantities, or statuses still require separate checks.

## 7. Using Pattern Variables in `switch` and `when`

The Java 25 preview extends pattern matching to primitive selectors. Pattern variables can be used in the case arm and in a `when` guard.

Example classifying `double` scores:

```java
static String rating(double score) {
    return switch (score) {
        case 0.0d -> "No score yet";

        case double value when value > 0.0d && value < 2.5d ->
            "Needs improvement: " + value;

        case double value when value >= 2.5d && value < 5.0d ->
            "Satisfactory: " + value;

        case 5.0d -> "Excellent";

        default -> "Invalid score";
    };
}
```

In each guard, the variable `value` is in scope only within that case's pattern label. If the pattern does not match or the guard evaluates to false, the switch proceeds to inspect the next label.

### 7.1. Ordering Constants, Guarded Patterns, and General Patterns Properly

Case patterns are checked in order. The compiler detects a dominated pattern if an earlier pattern always matches every value that a later pattern could match.

In a `switch` with primitive patterns, pay attention to unconditionally exact conversions. For example, if the selector is `float`, every `float` value converts exactly to `double`. Thus, `case double d` covers every `float` value and can make narrower patterns placed after it unreachable.

```java
static String describe(float value) {
    return switch (value) {
        case 0.0f -> "zero";

        case float positive when positive > 0.0f ->
            "positive: " + positive;

        case float negative when negative < 0.0f ->
            "negative: " + negative;

        case float other ->
            "zero-like or special: " + other;
    };
}
```

The final pattern `case float other` covers the remaining cases. Do not place an unguarded pattern that already covers all values before cases that require specific handling.

### 7.2. Selectors of Type `long`, `float`, `double`, and `boolean`

In the Java 25 preview, a `switch` selector may be any of these primitives and their corresponding boxed types. For `long`, `float`, `double`, or `boolean` selectors, case constants must use the matching type.

Example with `float`:

```java
static String classify(float value) {
    return switch (value) {
        case 0.0f -> "zero";
        case 1.0f -> "one";
        case float n when n > 1.0f -> "greater than one";
        case float n -> "negative or between zero and one";
    };
}
```

Do not replace `1.0f` with `1` for a float selector. Case constants must be type-compatible according to the preview language feature rules.

## 8. Primitive Patterns Inside Record Patterns

Record patterns let you extract record components directly within a condition. When a component is a primitive type, a primitive pattern can test converting that component to another type.

```java
record Cup(double volume) {}

static void inspectCup(Cup cup) {
    if (cup instanceof Cup(float volume)) {
        System.out.println("Volume as float: " + volume);
    } else {
        System.out.println("Volume cannot be represented exactly as float");
    }
}
```

The record accessor returns `double`. The pattern `float volume` matches only if the value can be represented exactly as `float`.

Example:

```java
Cup a = new Cup(34.567f);
Cup b = new Cup(34.567d);

inspectCup(a); // Matches: double is the widened result of float.
inspectCup(b); // Does not match: this double value is not exactly representable as float.
```

The pattern variable `volume` is usable only after the entire record pattern matches. For a record with multiple components, every component pattern must match for the pattern variables to be initialized.

### 8.1. Combining Record Patterns and Guards

```java
record Measurement(double value, String unit) {}

static void acceptTemperature(Object input) {
    if (input instanceof Measurement(float value, String unit)
            && unit.equals("C")
            && value >= -273.15f) {
        storeTemperature(value, unit);
    }
}
```

The code executes in order:

1. Checks whether the object is a `Measurement`.
2. Deconstructs `value` and `unit`.
3. Converts `double` to `float` exactly.
4. Checks unit and range.
5. Calls `storeTemperature` only when all conditions hold.

In real applications, choosing `float` vs. `double` should be based on business precision requirements. Primitive patterns do not replace data-type selection decisions.


## 9. Compiling and Running Java 25 Preview

Primitive type patterns are a preview feature of Java 25. Preview must be enabled at both compile time and runtime.

Example file `PrimitivePatternDemo.java`:

```java
public class PrimitivePatternDemo {

    static void printByte(int raw) {
        if (raw instanceof byte value) {
            System.out.println("byte = " + value);
        } else {
            System.out.println("out of byte range: " + raw);
        }
    }

    static String classify(double value) {
        return switch (value) {
            case 0.0d -> "zero";
            case double n when n > 0.0d && n < 100.0d -> "positive";
            case double n when n < 0.0d -> "negative";
            default -> "large or special value";
        };
    }

    public static void main(String[] args) {
        printByte(100);
        printByte(1000);

        System.out.println(classify(12.5d));
        System.out.println(classify(-2.0d));
    }
}
```

Compile with JDK 25:

```bash
javac --enable-preview --release 25 -Xlint:preview PrimitivePatternDemo.java
```

Run with JDK 25:

```bash
java --enable-preview PrimitivePatternDemo
```

Both steps require `--enable-preview`. If enabled only at the compiler and not at runtime, the JVM refuses to load class files that depend on a preview feature. If omitted at the compiler, javac reports that preview features are disabled.

### 9.1. Checking the Active JDK

```bash
java --version
javac --version
```

Ensure `java` and `javac` belong to the same JDK 25. In CI, containers, and IDEs, verify the toolchain because it is easy to compile with one JDK and run with another.

### 9.2. Do Not Carry Java 25 Preview Classes to Newer JDKs

Class files depending on a release's preview feature are tied to that release. Do not assume a class compiled with Java 25 preview will run on Java 26 or 27 simply because the newer runtime also has primitive patterns in a different preview iteration.

When moving to a newer JDK:

1. Read the JEP and language guide of that exact target release.
2. Update code if preview rules changed.
3. Recompile using the target release's compiler and `--enable-preview`.
4. Run using the same release's runtime.
5. Re-run all tests for boundary values and conditional flows.

## 10. Status Across Releases and Impact on Code

Primitive type patterns went through multiple preview rounds. This information must be preserved in Java 25 documentation so learners do not mistake a release's preview examples for permanent syntax.

| Release | JEP | Status |
|---|---|---|
| Java 23 | JEP 455 | First preview |
| Java 24 | JEP 488 | Second preview |
| Java 25 | JEP 507 | Third preview |
| Java 26 | JEP 530 | Fourth preview; updated unconditional exactness and dominance |
| Java 27 | JEP 532 | Java SE 27 documentation currently lists fifth preview |

As of the reference date November 27, 2026, primitive type patterns have not become a permanent feature. Therefore:

- Examples in this lesson are written for Java 25 / JEP 507.
- When using Java 26 or Java 27, consult the rules of the corresponding preview JEP.
- Do not distribute Java 25 preview class files expecting them to run on another JDK.
- If an organization does not allow preview features in production, do not enable this syntax in product code; use explicit checks and conversions already available in Java.

### 10.1. Notable Changes from Java 25 to Java 26

Java 26 updated the definition of unconditional exactness and tightened switch dominance checking. This can cause certain pattern combinations accepted in the earlier version to be rejected by the compiler or require reordering cases.

In particular, when an earlier pattern always matches every value that a later pattern can receive, the later pattern is dominated. Do not rely on arbitrary case ordering; place specific/guarded cases before general patterns and test with the target release compiler.

## 11. Common Pitfalls When Using Primitive Pattern Variables

| Error | Cause | Fix |
|---|---|---|
| Pattern variable not in scope in `else` | Pattern initializes only when condition is true | Use pattern variable inside true branch or after guard clause |
| Pattern variable unusable on right-hand side of `||` | Right-hand side may run when pattern fails | Use `&&` if subsequent condition needs the pattern variable |
| `int` fails to match `byte` even when value looks small | Checks actual runtime value, not desired declared type | Print value, verify range and precision |
| `float` fails to match `int` | Fractional part or lossy conversion | Use pattern only when exact conversion is required |
| Null wrapper fails to match primitive pattern | Null cannot unbox to primitive | Handle non-matching branch or check null per business rules |
| Switch fails to compile due to pattern dominance | Earlier pattern covers later pattern | Reorder cases and review unconditional exact conversions |
| Compiles successfully yet runtime rejects class | Preview disabled at runtime or wrong JDK release | Run with matching JDK and add `--enable-preview` |
| Newer Java refuses to run older preview class | Preview class file is bound to its compiled release | Recompile on the target JDK |
| Code runs yet business data is wrong | Exact conversion does not mean domain-valid value | Add business validation after the pattern |

### 11.1. Avoid Casting as a Quick Fix

Do not fix a non-matching pattern by casting first and then pattern-matching on the lossy result:

```java
int raw = 1000;

// Do not do this if the requirement is to check exact conversion.
byte truncated = (byte) raw;

if (truncated instanceof byte value) {
    process(value);
}
```

The pattern above tests only the altered `truncated` value and no longer knows the original value was `1000`. Test the source variable directly:

```java
if (raw instanceof byte exactValue) {
    process(exactValue);
}
```

### 11.2. Separate Type Checking from Business Validation

A successful pattern match only means the type conversion is safe. For example, `-1` is a valid `byte`, yet it may not be a valid inventory quantity:

```java
static void reserve(int rawQuantity) {
    if (rawQuantity instanceof byte quantity && quantity > 0) {
        reserveStock(quantity);
    } else {
        rejectQuantity(rawQuantity);
    }
}
```

Here there are two distinct layers of conditions: exact conversion and positive quantity. Separating them clarifies the responsibility of each check.

## 12. Designing Tests for Primitive Patterns

Do not test only a typical value. Test type boundaries, precision-loss values, and flow-scoping branches.

### 12.1. Test Suite for `int` to `byte`

| Value | Expected |
|---:|---|
| `Byte.MIN_VALUE` | Matches |
| `-127` | Matches |
| `0` | Matches |
| `Byte.MAX_VALUE` | Matches |
| `Byte.MIN_VALUE - 1` | Does not match |
| `Byte.MAX_VALUE + 1` | Does not match |
| `1000` | Does not match |

### 12.2. Test Suite for Floating-Point Numbers

| Source Value | Target Pattern | Expected |
|---|---|---|
| `42.0d` | `int` | Matches |
| `42.5d` | `int` | Does not match |
| `-0.0d` | `int` | Does not match due to sign loss |
| `Double.NaN` | `int` | Does not match |
| `Double.POSITIVE_INFINITY` | `int` | Does not match |
| `1000.01f` | `double` | Matches |
| `16_777_217` as int | `float` | Does not match due to precision loss |

### 12.3. Testing Flow Scoping

Compile the following cases:

- Pattern variable used inside the true branch.
- Pattern variable used on the right-hand side of `&&`.
- Pattern variable used after a guard clause with `return` or `throw`.
- Pattern variable not usable inside the `else` branch.
- Pattern variable not usable on the right-hand side of `||` when the left-hand side is a pattern that may fail.

Some invalid cases must be verified at the compile-test stage. Running only runtime tests is insufficient to verify the compiler's variable scoping rules.


## 13. Lab: Safe Data Converter

### 13.1. Objective

Build a utility class that receives numeric data from an API and processes it only when it can convert exactly to the target type. Use primitive patterns to bind pattern variables and guards to enforce business rules.

### 13.2. Lab Code

```java
public final class SafeNumericProcessor {

    static void processByte(int raw) {
        if (raw instanceof byte value && value >= 0) {
            System.out.println("Accepted byte: " + value);
        } else {
            System.out.println("Rejected int: " + raw);
        }
    }

    static void processWholeNumber(double raw) {
        if (raw instanceof int value) {
            System.out.println("Accepted int: " + value);
        } else {
            System.out.println("Not an exact int: " + raw);
        }
    }

    static void processObject(Object raw) {
        if (raw instanceof int value) {
            System.out.println("Unboxed integer: " + value);
        } else {
            System.out.println("Not convertible to int");
        }
    }

    static String describe(float raw) {
        return switch (raw) {
            case 0.0f -> "zero";
            case float value when value > 0.0f && value <= 100.0f ->
                "within positive range: " + value;
            case float value when value < 0.0f ->
                "negative: " + value;
            case float value ->
                "outside normal range: " + value;
        };
    }

    public static void main(String[] args) {
        processByte(100);
        processByte(1000);

        processWholeNumber(42.0d);
        processWholeNumber(42.5d);

        processObject(Integer.valueOf(12));
        processObject(null);
        processObject("12");

        System.out.println(describe(0.0f));
        System.out.println(describe(12.5f));
        System.out.println(describe(-1.0f));
        System.out.println(describe(150.0f));
    }
}
```

Compile and run:

```bash
javac --enable-preview --release 25 -Xlint:preview SafeNumericProcessor.java
java --enable-preview SafeNumericProcessor
```

### 13.3. Extension Exercises

1. Write a method `toShortIfExact(int raw)` returning a `Short` if the pattern matches and `Optional.empty()` if it does not.
2. Write a method testing whether a `double` can convert exactly to `long`.
3. Create a record `SensorReading(double value, String unit)` and use a record pattern to accept a `float` component only when the conversion is exact.
4. Write a switch expression classifying `long` values by thresholds, using the pattern variable in `when` guards.
5. Write a compile test proving a pattern variable cannot be used on the right-hand side of `||`.
6. Re-run the same test suite on JDK 26 or JDK 27 preview and note any changes required by the compiler.

## 14. Adoption Checklist

Before using primitive type patterns:

- [ ] Verified the JDK release and preview status of the feature.
- [ ] Enabled preview on both compiler and runtime during testing.
- [ ] Pattern variables are used only where the compiler guarantees the pattern matched.
- [ ] Used `&&` when a subsequent condition needs the pattern variable.
- [ ] Never used a pattern variable on a path that can run when the pattern fails.
- [ ] Tested boundary values and precision-loss cases.
- [ ] Handled wrapper nulls and unboxing.
- [ ] Separated conversion safety from business validation.
- [ ] Verified switch dominance and exhaustiveness.
- [ ] Never ran Java 25 preview class files on another runtime.
- [ ] Read the JEP/language guide for the target release before upgrading the JDK.
- [ ] Never treated a preview feature as a production compatibility contract.

## 15. Official Documentation and Version Scope

- [JEP 507 — Primitive Types in Patterns, instanceof, and switch (Third Preview)](https://openjdk.org/jeps/507): scope of primitive type patterns in Java 25.
- [Java SE 25 — Type Patterns](https://docs.oracle.com/en/java/javase/25/language/type-patterns.html): primitive type patterns, pattern variables, and examples with `float`, `double`, `int`.
- [Java SE 25 — Safe Casting with instanceof and switch](https://docs.oracle.com/en/java/javase/25/language/safe-casting-instanceof-switch.html): testing conversion, safe conversion, and dominance.
- [Java SE 25 — Record Patterns](https://docs.oracle.com/en/java/javase/25/language/record-patterns.html): primitive type patterns in record components.
- [Java SE 25 — Pattern Matching with switch](https://docs.oracle.com/en/java/javase/25/language/pattern-matching-switch.html): `when` guards, pattern variables in switch, and primitive selectors.
- [Java SE 25 — Preview Features](https://docs.oracle.com/en/java/javase/25/language/preview-language-vm-features.html): how to enable preview when compiling and running.
- [Java SE 25 — JLS Primitive Types in Patterns, instanceof, and switch](https://docs.oracle.com/en/java/javase/25/docs/specs/primitive-types-in-patterns-instanceof-switch-jls.html): testing conversion, exactness, pattern matching, and flow rules.
- [JEP 530 — Java 26 Fourth Preview](https://openjdk.org/jeps/530): updates to unconditional exactness and dominance.
- [Java SE 26 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/26/language/java-language-changes-release.html): fourth preview status.
- [JEP 532 — Java 27 Fifth Preview](https://openjdk.org/jeps/532): subsequent preview iteration.
- [Java SE 27 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html): documentation currently lists primitive patterns in fifth preview.

*Reference scope: November 27, 2026.* This lesson explains the syntax and rules of Java 25 / JEP 507. The feature remains in preview status in current Java 26 and Java 27 documentation; previews may change or be withdrawn. When testing on another JDK, use matching compiler and runtime releases, read the corresponding JEP, and recompile all classes. Do not treat Java 25 preview class files as cross-version compatible artifacts.
