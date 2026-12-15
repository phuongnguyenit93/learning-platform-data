# Applying Primitive Patterns in switch with Appropriate Guards

> **Chapter:** Primitive Type Patterns  
> **Focus Version:** Java 25 — JEP 507, Third Preview.  
> **Objective:** Use primitive type patterns in `switch`, combined with `when` guards to classify values by business ranges and avoid lossy casts.

## 1. Why Does switch Need Primitive Type Patterns?

Before Java 25, `switch` supported selectors such as `byte`, `short`, `char`, `int`, enums, `String`, and certain reference types. To classify `long`, `float`, `double`, or `boolean` across multiple value ranges, code usually had to combine `if/else`, casts, or boxing.

For example, a system receiving `double` measurement scores needs to distinguish:

- Non-numeric values (`NaN`).
- Values outside the allowed range.
- Whole numbers convertible exactly to `int`.
- Fractional values within the valid range.

A direct cast chain such as `(int) value` can truncate fractional digits, overflow the range, or turn `NaN` into an integer value. If the goal is to **check whether a type conversion is safe**, casting first and checking afterward easily introduces bugs.

Primitive type patterns bring type checking and convertibility checks directly into pattern matching. A `when` guard adds business conditions after the pattern has matched.

### Learning Outcomes

After this lesson, you will be able to:

1. Use primitive type patterns in `switch` statements and expressions.
2. Use `when` to constrain matched values to business ranges.
3. Distinguish case constants from case patterns.
4. Understand testing conversions and exact conversion conditions.
5. Order labels to avoid dominance and ensure an exhaustive switch.
6. Handle wrapper selectors that may be `null`.
7. Compile and run examples using the proper Java 25 preview flags.
8. Identify constraints when upgrading to a newer JDK.

## 2. Feature Status: Java 25 Is Still Preview

Primitive types in patterns, `instanceof`, and `switch` evolved across multiple preview iterations:

| JDK | JEP | Status |
|---|---|---|
| Java 23 | JEP 455 | Preview 1 |
| Java 24 | JEP 488 | Preview 2 |
| Java 25 | JEP 507 | Preview 3 |
| Java 26 | JEP 530 | Preview 4 |
| Java 27 | JEP 532 | Preview 5 |

As of 27-11-2026, Java SE 27 documentation still marks this feature as preview. Therefore, this is evolving knowledge valuable for learning, but not permanent Java syntax to adopt in production by default.

In Java 25:

- Primitive type patterns are preview.
- Primitive values as `switch` selectors (including `long`, `float`, `double`, and `boolean` along with their corresponding wrappers) are preview.
- `when` guards have existed in pattern switches since Java 21; extending them to primitive patterns belongs to JEP 507.
- Do not mistake this feature for a Java API or external library.

**Important:** preview syntax can change between JDKs. The lab below targets Java 25 and uses JEP 507. When using Java 26/27, recompile under that release's preview and inspect the corresponding JEP; do not take JDK 25 preview class files and run them directly on another JDK.

## 3. Compiling and Running Preview on JDK 25

Verify compiler/runtime:

~~~bash
java --version
javac --version
~~~

On JDK 25, compile a program using primitive patterns with:

~~~bash
javac --release 25 --enable-preview -d out PrimitiveSwitchDemo.java
~~~

Run with JDK 25 and preview enabled:

~~~bash
java --enable-preview -cp out PrimitiveSwitchDemo
~~~

Keep two conditions synchronized:

- At compile time, use `--enable-preview` and `--release 25` (or source level 25).
- At run time, use `--enable-preview` on the matching JDK 25.

If the compiler reports that preview features are not enabled, check the active JDK and both flags. If running preview classes on a different JDK release, recompile using the target release and its preview flags.

## 4. How Do Primitive Type Patterns Work in switch?

A type pattern has the form:

~~~java
case int value -> ...
~~~

The pattern declares a variable `value` of type `int`. When the selector matches the pattern, the variable is initialized with the value converted exactly to the pattern type.

Java 25 allows all primitive types as `switch` selectors:

| Selector | Example | Notes |
|---|---|---|
| `byte`, `short`, `char`, `int` | `switch (count)` | Previously supported types; primitive patterns are the new preview part |
| `long` | `switch (duration)` | Can use case constants and primitive type patterns |
| `float` | `switch (ratio)` | Case constants must be of type `float` |
| `double` | `switch (measurement)` | Case constants must be of type `double` |
| `boolean` | `switch (enabled)` | Can branch on `true` and `false` |
| Corresponding wrappers | `Long`, `Float`, `Double`, `Boolean`... | Can be `null`; must account for reference selector semantics |

Example with `long`:

~~~java
static String classifyDuration(long millis) {
    return switch (millis) {
        case 0L -> "zero";
        case long value when value < 0L -> "negative";
        case long value when value <= 60_000L -> "up to one minute";
        case long value -> "over one minute";
    };
}
~~~

Here:

1. `case 0L` handles a specific value.
2. `case long value when ...` matches the primitive type pattern and then evaluates the guard.
3. `case long value` is an unguarded pattern catching all remaining values.
4. Because the final pattern covers all `long` values, the switch expression is exhaustive.

Use the `L` suffix for `long` constants. Do not write `case 0` in a switch with a `long` selector; for `long`, `float`, and `double` selectors, case constants must have the exact matching type.

## 5. when Guards: Conditions Checked After Pattern Match

A guard has the form:

~~~java
case int value when value >= 0 && value <= 100 -> ...
~~~

Processing sequence:

1. The JVM checks whether the selector matches pattern `int value` via exact testing conversion.
2. If the pattern does not match, the guard is not evaluated; the JVM examines the next label.
3. If the pattern matches, variable `value` is initialized.
4. The `when` guard is evaluated.
5. If the guard is `true`, the label is selected; if `false`, the JVM examines the next label.

Diagram:

~~~mermaid
flowchart TD
    A["Selector value"] --> B{"Matches primitive pattern?"}
    B -->|No| C["Check next case label"]
    B -->|Yes| D["Initialize pattern variable"]
    D --> E["Evaluate when guard"]
    E -->|true| F["Execute case branch"]
    E -->|false| C
~~~

The guard must have type `boolean` or `Boolean`. Any local variable, parameter, or exception parameter referenced in the guard must be `final` or effectively final per language rules.

**Keep guards pure and readable.** A guard should inspect ranges, state, or business conditions. Avoid calling APIs with side effects, writing to a database, or sending messages inside a guard; label ordering and the fact that guards run only after pattern matching can make side effects hard to predict.

## 6. Example 1 — Classifying Integers with Guards

A billing service needs to classify monetary amounts in cents:

- Negative values: invalid data or refunds requiring special handling.
- 0: no fee incurred.
- 1 to 100,000 cents: small amount.
- Greater than 100,000 cents: large amount.

Create file `PrimitiveSwitchDemo.java`:

~~~java
public class PrimitiveSwitchDemo {

    static String classifyAmount(long cents) {
        return switch (cents) {
            case 0L ->
                "zero";

            case long value when value < 0L ->
                "negative";

            case long value when value <= 100_000L ->
                "small";

            case long value ->
                "large";
        };
    }

    public static void main(String[] args) {
        System.out.println(classifyAmount(-50));
        System.out.println(classifyAmount(0));
        System.out.println(classifyAmount(5_000));
        System.out.println(classifyAmount(250_000));
    }
}
~~~

Expected output:

~~~text
negative
zero
small
large
~~~

Analysis:

- `case 0L` is a case constant handling the exact value 0.
- The first guard catches negative values.
- The second guard catches remaining values not exceeding 100,000, i.e., 1 through 100,000.
- The final pattern `case long value` is a catch-all for remaining values.

The example uses `long` to represent cents, avoiding `double` for money. Primitive patterns help classify values; they do not replace an application's exact currency representation rules.

## 7. Example 2 — Combining Guards with Exact Conversion Checks

A key point of primitive patterns is that **a pattern is not synonymous with a regular cast**.

Suppose the selector has type `double`, yet one branch accepts only whole numbers representable exactly as `int`:

~~~java
static String classifyMeasurement(double value) {
    return switch (value) {
        case double d when Double.isNaN(d) ->
            "not a number";

        case int whole when whole >= 0 && whole <= 100 ->
            "whole value in range";

        case double d when d < 0.0d ->
            "below range";

        case double d when d > 100.0d ->
            "above range";

        case double d ->
            "fractional value in range";
    };
}
~~~

Example:

~~~java
System.out.println(classifyMeasurement(42.0d));
System.out.println(classifyMeasurement(42.5d));
System.out.println(classifyMeasurement(-2.0d));
System.out.println(classifyMeasurement(150.0d));
System.out.println(classifyMeasurement(Double.NaN));
~~~

Output:

~~~text
whole value in range
fractional value in range
below range
above range
not a number
~~~

Why does `42.0d` match `case int whole` while `42.5d` does not?

- Converting `42.0d` to `int` produces 42 with no loss of information; the testing conversion is exact.
- Converting `42.5d` to `int` drops the fractional part; the testing conversion is inexact, so the pattern does not match.
- When a conversion is inexact, the converted result is discarded as if the pattern had never matched. Its guard does not run.
- Subsequent labels continue to be evaluated; the final `double d` pattern captures remaining values.

This mechanism differs from `(int) value`: an arithmetic cast can discard fractional parts or alter the value. Primitive patterns use exactness checking to match only when the conversion preserves information.

### Exact Conversion Illustration Table

| `double` Selector | Does Pattern `int n` Match? | Reason |
|---:|---|---|
| `42.0d` | Yes | Whole value represented exactly |
| `42.5d` | No | Loses fractional part |
| `-2.0d` | Yes | Converts exactly to -2; range guard determines branch |
| `1.0e20` | No | Outside `int` representation range |
| `Double.NaN` | No | Converting to integer does not preserve value |
| `Double.POSITIVE_INFINITY` | No | Cannot be represented as `int` |

Note: `case int whole` decides only convertibility and initializes the variable. The guard must still check the business range. For example, `-2.0d` matches pattern `int`, yet guard `whole >= 0` is false; a subsequent label handles the negative value.

## 8. Example 3 — Potentially Null Wrappers and Primitive Patterns

A wrapper selector is a reference, so it can be `null`. You can combine `case null` with primitive type patterns:

~~~java
static String classifyBoxed(Integer value) {
    return switch (value) {
        case null ->
            "missing";

        case int number when number < 0 ->
            "negative";

        case int number when number == 0 ->
            "zero";

        default ->
            "positive";
    };
}
~~~

Output:

~~~java
System.out.println(classifyBoxed(null)); // missing
System.out.println(classifyBoxed(-3));   // negative
System.out.println(classifyBoxed(0));    // zero
System.out.println(classifyBoxed(8));    // positive
~~~

For an `Integer` selector:

- `case null` handles a null reference before unboxing.
- `case int number` uses a testing conversion involving unboxing from `Integer` to `int`.
- The guard runs only when the pattern matches.
- `default` receives values not handled by earlier guards.

If a reference selector is `null` and the switch lacks `case null`, the switch throws `NullPointerException`. Do not assume a primitive pattern handles null in place of an explicit null branch.

## 9. Case Constants and Selector Types Must Be Compatible

For `long`, `float`, or `double` selectors, case constants must have the same primitive type as the selector. Java does not automatically widen literals of another type in case constants for these selectors.

~~~java
static String describeTemperature(double temperature) {
    return switch (temperature) {
        case 0.0d -> "freezing point";
        case 100.0d -> "boiling point";
        case double t when t < 0.0d -> "below freezing";
        case double t when t > 100.0d -> "above boiling";
        case double t -> "between endpoints";
    };
}
~~~

The following example is invalid with a `double` selector:

~~~java
switch (temperature) {
    case 0 -> "zero"; // Cannot use int literal for double selector
    default -> "other";
}
~~~

Write `0.0d` or `0d` to denote a `double` constant. Similarly:

| Selector | Correctly Typed Literal |
|---|---|
| `long` | `0L` |
| `float` | `0.0f` |
| `double` | `0.0d` |
| `boolean` | `true` or `false` |

For a `boolean` selector, the two case constants `true` and `false` cover the entire value domain. Do not add redundant patterns or `default` after an unguarded pattern that already covers every value.

## 10. Case Ordering, Dominance, and Exhaustive Switches

`switch` evaluates labels in order of appearance. The compiler also checks dominance: if an earlier label necessarily covers every value of a later label, the later label is unreachable and causes a compile-time error.

### Recommended Ordering

For numeric selectors, order cases as:

1. Specific case constants.
2. Guarded patterns from narrow to wide ranges.
3. Unguarded pattern to catch the remainder.

~~~java
static String category(int value) {
    return switch (value) {
        case 0 -> "zero";
        case int n when n < 0 -> "negative";
        case int n when n <= 100 -> "small positive";
        case int n -> "large positive";
    };
}
~~~

### An Unguarded Pattern Can Dominate Subsequent Patterns

The following snippet is invalid:

~~~java
switch (value) {
    case int n -> "any integer";
    case int n when n > 0 -> "positive"; // Dominated by the pattern above
}
~~~

The first `case int n` is unguarded and matches every `int` value. Consequently, the later label is never reached.

Reverse the order so the guard is evaluated first:

~~~java
switch (value) {
    case int n when n > 0 -> "positive";
    case int n -> "zero or negative";
}
~~~

A guarded pattern is not considered to dominate an unguarded pattern of the same type merely because both declare the same type. This is the standard idiom for classifying a subset first and then using an unguarded pattern as the fallback branch.

### Switch Expressions Must Be Exhaustive

A switch expression must always cover every case. An unguarded pattern can serve as the final branch:

~~~java
static String label(long value) {
    return switch (value) {
        case long n when n < 0L -> "negative";
        case long n when n == 0L -> "zero";
        case long n -> "positive";
    };
}
~~~

The final `case long n` pattern is unconditional for a `long` selector, making the switch expression exhaustive. With wrapper selectors, `null` must also be considered; a primitive pattern does not turn a null reference into a valid primitive value.

## 11. Common Mistakes When Writing Guards

| Mistake | Why It Fails or Hurts Maintainability | Resolution |
|---|---|---|
| Putting `case int n` before specific guards | Unguarded pattern can dominate later cases | Place specific guards before general patterns |
| Using `case 0` for a `double` selector | Case constant does not match selector type | Use `0.0d` |
| Assuming a pattern acts like a normal cast | Pattern matches only on exact testing conversion | Check range and precision of the conversion |
| Ignoring `NaN` | Both `NaN < x` and `NaN > x` are false | Handle `Double.isNaN` before range guards |
| Not handling infinity | Infinity can slip past incomplete range guards | Check upper/lower bounds or use a catch-all guard |
| Not handling null for wrappers | Null switch selector throws NPE | Add `case null` if null is a valid input |
| Guard with side effects | Guards run only after pattern match and in label order | Keep guards pure, perform no I/O |
| Guard calls method returning nullable Boolean | Unboxing guard result can throw NPE | Return primitive boolean or guarantee non-null |
| Mixing differently typed numeric literals | Java 25 requires exact-type case constants for long/float/double | Use appropriate L, f, d suffixes |
| Using preview without compile/run flags | Compiler or JVM rejects preview feature | Synchronize --release and --enable-preview |
| Running JDK 25 preview classes on JDK 27 | Preview class files are tied to their creating release | Recompile with target JDK and its preview flags |

### Guards Are Not a Replacement for Input Validation

Guards are suitable for selecting branches by condition. If an input needs one-time validation, normalization, or business logging, perform it before the switch. Avoid repeating the same side-effecting validation across multiple guards.

## 12. Understanding the Difference Between Pattern Matching and Casting

| Construct | Behavior |
|---|---|
| `int n = (int) value` | Performs a cast; can truncate fractional parts or lose information |
| `if (value instanceof int n)` | Checks exact testing conversion; initializes `n` only if conversion is exact |
| `case int n when ...` | Checks exact pattern in switch, then evaluates guard |
| `case 10 -> ...` | Compares selector against case constant per type compatibility rules |

Safe cast example:

~~~java
static String safeInt(double value) {
    if (value instanceof int exact) {
        return "exact int: " + exact;
    }
    return "not exactly representable as int";
}
~~~

This snippet also uses the Java 25 primitive pattern preview. When it does not match, the program does not perform a lossy cast.

Use a pattern when the requirement is **an exactly convertible value**. If business logic wants rounding, truncation, or an acceptable error margin, write that policy explicitly using appropriate arithmetic APIs rather than expecting a pattern to round automatically.

## 13. Testing switch and Guard Behavior

For a preview feature, tests should cover:

- Lower bounds, upper bounds, and values just outside bounds.
- Whole values and fractional values.
- Values that are exactly convertible and inexactly convertible.
- `NaN`, positive/negative infinity for floating-point selectors.
- `null` for wrapper selectors.
- False guard branches to confirm evaluation falls through to subsequent labels.
- Case constant values and general catch-all patterns.

Manual test example:

~~~java
static void verify() {
    assert classifyMeasurement(42.0d).equals("whole value in range");
    assert classifyMeasurement(42.5d).equals("fractional value in range");
    assert classifyMeasurement(-2.0d).equals("below range");
    assert classifyMeasurement(150.0d).equals("above range");
    assert classifyMeasurement(Double.NaN).equals("not a number");

    assert classifyBoxed(null).equals("missing");
    assert classifyBoxed(-1).equals("negative");
    assert classifyBoxed(0).equals("zero");
    assert classifyBoxed(1).equals("positive");
}
~~~

These assertions illustrate the cases to verify; in real projects, use JUnit or your current test framework to automate them. Do not test only normal values: bugs typically appear at type conversion boundaries, `NaN`, infinity, and null wrappers.

## 14. Checklist and Applied Exercises

### Checklist

- [ ] Clearly identify the target JDK; examples in this lesson target JDK 25.
- [ ] Enable preview properly at both compile time and run time.
- [ ] Use primitive type patterns when checking type or exact convertibility.
- [ ] Use `when` guards for business range conditions after pattern match.
- [ ] Place constant labels before general patterns.
- [ ] Place guarded patterns before unguarded catch-all patterns.
- [ ] Ensure switch expressions are exhaustive.
- [ ] Check `null` when the selector is a wrapper/reference.
- [ ] Check `NaN` and infinity when the selector is `float`/`double`.
- [ ] Do not use primitive patterns as intentional lossy casts.
- [ ] Do not perform side effects inside guards.
- [ ] Recompile when switching JDK releases; never reuse preview class files from another release.

### Exercise A — Classifying Processing Duration

Write a method taking `long elapsedMillis`:

- 0: `"instant"`.
- Negative: `"invalid"`.
- 1 to 500: `"fast"`.
- 501 to 5,000: `"normal"`.
- Greater than 5,000: `"slow"`.

Use a case constant and guarded primitive patterns. Ensure the general pattern is last.

### Exercise B — Safe Measurement Conversion

Write a method taking `double`:

- `NaN`: invalid data.
- Whole values in the range 0 to 255: convertible exactly to `byte`.
- Out-of-range values: report threshold exceeded.
- Values with a fractional part: report not an integer.

Use `case byte b when ...` and explain why 255.0 can match whereas 255.5 does not match the `byte` pattern.

### Exercise C — Nullable Wrapper

Write a method taking `Long` to classify:

- `null`: missing data.
- Negative: negative balance.
- 0: zero balance.
- Positive: positive balance.

Try using primitive pattern `long n` after the `case null` branch.

### Self-Assessment Questions

1. Is a guard evaluated before or after the primitive type pattern matches?
2. If a guard evaluates to false, how does `switch` proceed?
3. Why can `42.0d` match pattern `int n` while `42.5d` does not?
4. How does `(int) value` differ from `case int n`?
5. Why cannot `case 0` be used for a `double` selector?
6. When does an unguarded pattern cause a dominance error?
7. Why must a `switch` with an `Integer` selector account for `null`?
8. Are primitive patterns in Java 25 a permanent feature yet?

## 15. Official Documentation

- [JEP 507 — Primitive Types in Patterns, instanceof, and switch (Third Preview)](https://openjdk.org/jeps/507): scope and changes of the feature in JDK 25.
- [Java SE 25 — Primitive Types in Patterns, instanceof, and switch JLS](https://docs.oracle.com/en/java/javase/25/docs/specs/primitive-types-in-patterns-instanceof-switch-jls.html): testing conversion, exactness, guards, dominance, and exhaustiveness.
- [Oracle Java 25 — Type Patterns](https://docs.oracle.com/en/java/javase/25/language/type-patterns.html): primitive type pattern examples and usage in switch.
- [Oracle Java 25 — Pattern Matching with switch](https://docs.oracle.com/en/java/javase/25/language/pattern-matching-switch.html): `when` guard syntax, pattern dominance, and pattern variable scope.
- [Oracle Java 25 — Java Language Changes Summary](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-summary.html): confirms JEP 507 as third preview.
- [JEP 530 — Primitive Types in Patterns, instanceof, and switch (Fourth Preview)](https://openjdk.org/jeps/530): changes in Java 26.
- [JEP 532 — Primitive Types in Patterns, instanceof, and switch (Fifth Preview)](https://openjdk.org/jeps/532): continued preview status in Java 27.
- [Oracle Java 27 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html): confirms primitive patterns remain fifth preview.

> **Remember:** A primitive type pattern tests whether a conversion is exact; a `when` guard further restricts values according to business rules. In Java 25, JEP 507 is still preview, so preview must be enabled when compiling and running. The feature continued in preview in JDK 26 and JDK 27; check the JEP for the exact release before using it in a project.
