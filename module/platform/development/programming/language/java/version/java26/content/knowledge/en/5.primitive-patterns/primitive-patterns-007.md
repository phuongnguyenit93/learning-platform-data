# `switch` with primitive selectors and compatible labels

Java 26 extends `switch` so that the selector expression can have any primitive type: `byte`, `short`, `char`, `int`, `long`, `float`, `double`, and `boolean`. Their corresponding boxed types (`Byte`, `Short`, `Character`, `Integer`, `Long`, `Float`, `Double`, `Boolean`) are also supported. Consequently, you can branch directly on `long`, floating-point, or boolean values, and use primitive type patterns to test whether a type conversion preserves the value.

This extension belongs to the **preview feature** Primitive Types in Patterns, `instanceof`, and `switch`: the fourth preview in Java 26 (JEP 530). As of 2026-11-27, Java 27 continues the fifth preview (JEP 532) and it has not yet become a permanent feature. Examples using `long`, `float`, `double`, `boolean` selectors or primitive type patterns must be compiled and run with preview enabled. [Java Language Updates 26](https://docs.oracle.com/en/java/javase/26/language/java-language-changes-release.html) · [Java Language Changes Summary 27](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-summary.html).

## 1. Distinguishing selector, constant labels, and pattern labels

A `switch` has three parts to read separately:

- **Selector expression** is the expression inside `switch (...)`. Its static type determines which `case` labels are compatible.
- **Constant label** is a label containing a constant value, such as `case 10L`, `case 1.5f`, or `case true`. It compares the selector against a specific value.
- **Pattern label** is a label describing a type and optionally declaring a pattern variable, such as `case byte b` or `case long n`. It checks whether the value can be converted exactly to the type in the pattern; if it matches, the pattern variable is initialized with the converted value.

For example, in `switch (amount)`, `amount` is the selector. `case 100L` is a constant label, while `case long n` is a pattern label. The two label kinds have different compatibility rules: constants must match the selector type via assignment compatibility or JLS exact-type rules; patterns must be applicable to the selector type via testing conversions.

Java 26 supports both `switch` statements and `switch` expressions. Use the arrow syntax `->` so that each branch executes independently without falling through to the next branch:

```java
String result = switch (statusCode) {
    case 200 -> "OK";
    case 404 -> "Not Found";
    default -> "Other status";
};
```

A `switch` expression returns a value; every path must yield a value or throw an exception. A `switch` statement is used to perform actions. When a statement is an enhanced switch (for instance, with the new `long`, `float`, `double`, `boolean` selectors, or with pattern/null labels), the switch block must also be exhaustive. Therefore, verify the completeness of branches rather than assuming a statement can always omit a value.

## 2. Which selector accepts which constant labels?

The JLS distinguishes the traditional group of selector types from the group added in Java 26:

| Selector type | Compatible constant label | Example |
|---|---|---|
| `byte`, `short`, `char`, `int` | Constant expression must be assignment-compatible with the selector type. | `switch (int n) { case 1 -> ...; }` |
| `Byte`, `Short`, `Character`, `Integer` | Constant expression must be assignment-compatible with the selector type; boxed value is unboxed on comparison. | `switch (Integer n) { case 1 -> ...; }` |
| `long` | The type of the constant expression must be strictly `long`. | `case 1L -> ...` |
| `float` | The type of the constant expression must be strictly `float`. | `case 1.0f -> ...` |
| `double` | The type of the constant expression must be strictly `double`. | `case 1.0d -> ...` |
| `boolean` | The type of the constant expression must be strictly `boolean`. | `case true -> ...` |
| `Long`, `Float`, `Double`, `Boolean` | Constant expression must have the corresponding primitive type: `long`, `float`, `double`, `boolean`. | `switch (Long n) { case 1L -> ...; }` |

With `long`, `float`, `double`, or `boolean` selectors, do not rely on regular numeric conversions when writing constant labels. For example, `case 1` is incompatible with a `long` selector, and `case 1` is also incompatible with a `float` selector; write `case 1L` and `case 1.0f` respectively. For `double`, use a `double` literal such as `1.0d` or `1.0`.

```java
static String classifyLong(long value) {
    return switch (value) {
        case 0L -> "zero";
        case 1L, 2L, 3L -> "small positive";
        default -> "other";
    };
}

static String classifyFloat(float value) {
    return switch (value) {
        case 0.0f -> "zero";
        case 1.0f, 2.0f -> "one or two";
        default -> "other";
    };
}
```

These two examples use constant labels and therefore do not need pattern variables. `case` constants must be constant expressions according to the JLS; a regular variable whose value happens not to change in practice does not automatically become a constant expression. A `static final` primitive constant can be used if its initializer is a constant expression.

### Boolean selector

`boolean` has exactly two values. Thus, a switch expression can be exhaustive using just the two labels `true` and `false`:

```java
static String describe(boolean enabled) {
    return switch (enabled) {
        case true -> "enabled";
        case false -> "disabled";
    };
}
```

Do not add `default` after both `case true` and `case false` are present; for a `boolean` or `Boolean` selector, the JLS specifies that combining both constants with `default` is a compile-time error because `default` has no remaining values to handle.

### Boxed selector types

`Long`, `Float`, `Double`, and `Boolean` are reference types, so the selector variable can hold `null`. When data may be null, handle it explicitly with `case null`:

```java
static String describe(Boolean enabled) {
    return switch (enabled) {
        case null -> "not provided";
        case true -> "enabled";
        case false -> "disabled";
    };
}
```

`default` does not replace `case null`: if the selector is a null reference and the switch has no matching null label, `default` is not selected and switch execution fails. If the input can be null, express that case as a separate branch or check for null before switching.

## 3. Floating-point constant labels have special rules

With a `float` or `double` selector, constant labels are compared using floating-point **representation equivalence**, not directly with arithmetic `==`. Key points to remember:

- `+0.0f` and `-0.0f` are distinguished, so they can be used as two distinct constant labels.
- Positive infinity and negative infinity are equivalent to themselves and distinct from other values.
- All NaN bit patterns are treated as the same value for constant labels.
- Two differently written literals that round to the same `float` or `double` representation are duplicate labels and cause a compile error.

The following example illustrates special `float` values:

```java
static final float NAN = Float.NaN;

static int classifySpecialFloat(float value) {
    return switch (value) {
        case Float.NEGATIVE_INFINITY -> -2;
        case -0.0f -> -1;
        case 0.0f -> 1;
        case Float.POSITIVE_INFINITY -> 2;
        case NAN -> 3;
        default -> 0;
    };
}
```

Do not write two constant labels representing the same value. For example, `1.0f` and `0.999999999f` round to the same `float` value, so the compiler reports a duplicate case label. This rule is especially notable when creating labels from decimal literals with many digits.

## 4. Pattern labels use testing conversions

Pattern labels do not require the pattern type to match the selector type identically. The JLS uses **testing conversion** to determine whether a value can be converted accurately to the pattern type. A conversion is considered a match if the result loses no information and throws no exception. If the conversion loses magnitude, precision, range, or sign, the pattern does not match and the switch evaluates the next label.

For example, an `int` selector can be tested against a `byte` pattern:

```java
static String classifyInt(int value) {
    return switch (value) {
        case byte b -> "fits in byte: " + b;
        default -> "outside byte range: " + value;
    };
}
```

If `value` is within the `byte` range from `-128` to `127`, converting `int` to `byte` preserves the value and the pattern matches. If `value` is `200`, converting to `byte` alters the value; the pattern does not match and the `default` branch is selected. Pattern matching does not silently truncate bits like a normal `(byte) value` cast.

This also applies to floating-point conversions. With a `float` selector, the pattern `int i` matches only when the float value can convert to int without losing a fractional part, overflowing range, or losing information. For instance, `1000.0f` can match `int`, whereas `1000.25f` does not match that pattern.

```java
static String describeMeasurement(float value) {
    return switch (value) {
        case int whole when whole >= 0 -> "non-negative integer: " + whole;
        case int whole -> "negative integer: " + whole;
        default -> "not exactly representable as int: " + value;
    };
}
```

The labels `case int whole` here are primitive type patterns; `when` constrains values after the pattern has matched. `NaN`, infinity, or numbers with fractional parts that cannot be represented exactly as `int` go to `default`. In Java 26, primitive type patterns and using guards on top-level primitive patterns belong to the preview feature.

## 5. Distinguishing constant compatibility from pattern applicability

This is the most common source of confusion when writing the new `switch`:

| Syntax | Check kind | Condition |
|---|---|---|
| `case 10L` | Constant label | Constant expression has a type matching the `long` selector strictly. |
| `case 10.0f` | Constant label | Constant expression has type `float`, not `int` or `double`. |
| `case byte b` | Pattern label | Selector has a testing conversion to `byte`; at runtime the conversion must be exact. |
| `case long n` | Pattern label | Selector has a testing conversion to `long`; variable `n` receives the converted value if exact. |
| `case int n when n > 0` | Guarded pattern label | Pattern must match first; then the `when` expression must return `true`. |

For example, with a `float f` selector, the constant label `case 1.0f` is compatible, while `case 1` is incompatible because the constant has type `int`. However, a pattern `case int n` can be applied to a `float` selector: it checks each value to see whether it can convert exactly to `int`. Do not use pattern rules to infer that constant labels are allowed to convert in the same way.

### Choosing a pattern type by intent

- Choose a pattern of the same type as the selector when you want to capture every value of that type and bind a variable name for use in the branch.
- Choose a narrower type when you want to specifically capture values representable exactly in that narrower type.
- Choose a wider type when widening is exact for all selector values and you want to process them in the target type.
- Use `when` to check business conditions after the pattern's conversion has succeeded.
- Place specific constant labels before broad patterns when special values need separate handling.

## 6. Pattern dominance and label ordering

The compiler checks **dominance** to detect labels that can never be selected. A label is dominated when every value that could match it has already been caught by a preceding unguarded label. This can happen between two primitive patterns of different types, or between a pattern and a constant label.

The following example causes a compile error:

```java
static void invalid(float value) {
    switch (value) {
        case int i -> System.out.println("as int: " + i);
        case byte b -> System.out.println("as byte: " + b); // dominated
        default -> System.out.println("other: " + value);
    }
}
```

Every `float` value that converts exactly to `byte` also converts exactly to `int`. Therefore, the preceding `case int i` already catches every value that `case byte b` could catch; the compiler rejects the second label. If you want to classify by narrower range first, place `case byte b` before `case int i`:

```java
static String classifyIntByWidth(int value) {
    return switch (value) {
        case byte b -> "byte range: " + b;
        case int i -> "remaining int range: " + i;
    };
}
```

In this example, `case byte b` receives only the values representable exactly as byte. `case int i` catches the remaining ints; because the `int` pattern is unconditional for an `int` selector, the switch expression is already exhaustive and needs no `default`.

A pattern can also dominate a subsequent constant label. For example, with an `int` selector, `case float f` placed before `case 100` catches the value `100` because converting `100` from int to float is value-based unconditionally exact. Consequently, the compiler rejects the later `case 100`. When mixing label kinds, order specific constants before patterns with broad coverage.

Guarded patterns are not treated as unconditional labels for dominance, because the compiler cannot conclude from types alone that a `when` expression is always true. Even so, write them in a readable order: special constants, narrow or guarded patterns, then broad unguarded patterns at the end. Never place a pattern covering the entire selector before branches that still need to be processed.

## 7. Switch exhaustiveness

A `switch` expression always needs to cover every possible value or terminate with an exception. An enhanced `switch` statement must also be exhaustive. A block can be exhaustive when it has `default`, `case null, default`, or a set of constants/unguarded patterns covering the selector type.

With primitive selectors:

- `boolean` can be exhaustive using both `case true` and `case false`; no `default` is needed.
- `long`, `float`, and `double` typically use `default` to handle unlisted values, or an unguarded pattern covering the whole type at the end.
- A pattern of the same type as the primitive selector, e.g., `case long n` in `switch (long value)`, is unconditional and covers all values of that type.
- Guarded patterns do not cover values when the guard returns `false`; a subsequent label or `default` is required.

With wrapper selectors, remember that `null` is a separate case. `case true` and `case false` cover the two non-null Boolean values; if a `Boolean` variable can be null, add `case null`. Exhaustiveness is analyzed over the values of the type and does not cause null to automatically match a primitive pattern; handle null explicitly before relying on primitive patterns.

## 8. Comprehensive example: classifying thresholds and value ranges

A measurement reader might receive `long` for counters, `double` for measurements, and `boolean` for toggle flags. Primitive switch helps express value branches clearly:

```java
static String describeCounter(long count) {
    return switch (count) {
        case 0L -> "empty";
        case long n when n < 0L -> "invalid negative counter";
        case long n when n < 1_000L -> "small counter: " + n;
        case long n -> "large counter: " + n;
    };
}

static String describeRatio(double ratio) {
    return switch (ratio) {
        case Double.NaN -> "not a number";
        case Double.POSITIVE_INFINITY -> "positive infinity";
        case Double.NEGATIVE_INFINITY -> "negative infinity";
        case -0.0d -> "negative zero";
        case 0.0d -> "zero";
        case double d when d > 0.0d && d < 1.0d -> "fraction below one";
        case double d when d >= 1.0d -> "one or greater";
        case double d -> "negative finite value";
    };
}

static String describeFeature(boolean enabled) {
    return switch (enabled) {
        case true -> "feature enabled";
        case false -> "feature disabled";
    };
}
```

In `describeCounter`, the final `case long n` label is an unconditional pattern. Earlier patterns have guards and therefore accept only the specified ranges; the final branch handles all remaining values. In `describeRatio`, special constants are handled first, then guards partition finite intervals. The final `case double d` label is an unconditional pattern for the `double` selector, so the switch is exhaustive. `describeFeature` uses two boolean constants to cover the entire domain.

When using special floating-point values, verify the exact constant representations and label order. Specifically, `NaN`, infinity, and the two signed zeros are valid `float`/`double` values; do not assume they follow normal comparisons inside guards.

## 9. Preview status and compilation

Primitive types in patterns, `instanceof`, and `switch` is a preview feature in Java 26 (JEP 530, fourth preview). Java 27 continues the preview (JEP 532, fifth preview), and Java 27 JLS documentation notes no normative changes to the proposal compared to the Java 26 preview. This means syntax and rules may still change or be withdrawn in later releases; do not treat them as a finalized language contract.

Compile with JDK 26 when testing the Java 26 preview:

```bash
javac --release 26 --enable-preview -d out src/PrimitiveSwitch.java
java --enable-preview -cp out PrimitiveSwitch
```

If testing Java 27's fifth preview, use JDK 27 to compile and run:

```bash
javac --release 27 --enable-preview -d out src/PrimitiveSwitch.java
java --enable-preview -cp out PrimitiveSwitch
```

Preview must be enabled in both the compiler and runtime. Class files using preview features are tied to the release they were compiled with and cannot be loaded on another release, even if the new runtime also enables preview. Therefore, recompile with the target JDK when moving from Java 26 to Java 27; do not use Java 26 preview class files as artifacts to run on Java 27.

Traditional switches using `byte`, `short`, `char`, `int`, enum, or `String` selectors with constant labels under previously stabilized rules continue to work normally without enabling preview. The part requiring preview is extending selectors to `long`, `float`, `double`, `boolean`, primitive type patterns, and related primitive matching capabilities. If an existing switch begins using primitive patterns or new selectors, the entire class using preview features must be compiled and run for the matching preview release.

## 10. Common errors and troubleshooting

| Symptom | Cause | Resolution |
|---|---|---|
| `case 1` incompatible with `long` selector | Constant has type `int`, whereas `long` selector requires a `long` constant. | Use `case 1L`. |
| `case 1` incompatible with `float` selector | Java 26 does not implicitly convert an int constant to float under this constant label rule. | Use `case 1.0f`. |
| Two float labels reported as duplicate | Two different literals share the same `float` representation. | Check IEEE 754 rounding and remove equivalent labels. |
| Narrow pattern reported as dominated | A preceding pattern already catches all values the later pattern can catch. | Place narrow patterns before broad patterns or adjust guards. |
| Primitive pattern does not match some values | Testing conversion would lose information or cannot complete exactly. | Check range and precision; use a fallback branch. |
| Switch expression is not exhaustive | Constants and patterns do not cover all values; guards may exclude some values. | Add `default` or a final unconditional pattern. |
| Switch with wrapper encounters null | Wrappers are reference types and the selector can be null. | Add `case null` or validate null before switching. |
| Compiler reports preview disabled | Preview was not enabled when compiling. | Use the JDK of the same release and `--enable-preview`. |
| JVM rejects preview class file | Running a preview class file on a different release than the one that compiled it. | Recompile using the target JDK and run on that same release. |

## 11. Checklist when designing a primitive switch

- [ ] Identified the static type of the selector, including when the selector is a wrapper.
- [ ] Distinguished constant labels from pattern labels.
- [ ] For `long`, `float`, `double`, and `boolean`, used constants of strictly compatible types.
- [ ] For patterns, verified that testing conversion can be exact for the values to be handled.
- [ ] Checked `float`/`double` for NaN, infinity, signed zero, and duplicate-representation constants.
- [ ] Ordered narrow patterns before broad patterns and checked dominance.
- [ ] Handled `when` guards and avoided relying on guarded patterns to prove exhaustiveness.
- [ ] Ensured the switch expression or enhanced switch statement is exhaustive.
- [ ] If the selector is a wrapper, explicitly decided how to handle null.
- [ ] Identified which parts of the code use preview and enabled preview at both compile and run time.
- [ ] Recompiled with the matching JDK release when switching from Java 26 to Java 27.

## Official references

- [Java Language Updates — Primitive Types in Patterns, `instanceof`, and `switch` (Java 26)](https://docs.oracle.com/en/java/javase/26/language/primitive-types-patterns-instanceof-switch.html)
- [Primitive Types in Patterns, `instanceof`, and `switch` — JLS Fourth Preview (Java 26)](https://docs.oracle.com/javase/specs/jls/se26/preview/specs/primitive-types-in-patterns-instanceof-switch-jls.html)
- [Switch Expressions and Statements — Java 26](https://docs.oracle.com/en/java/javase/26/language/switch-expressions-statements.html)
- [Type Patterns — Java 26](https://docs.oracle.com/en/java/javase/26/language/type-patterns.html)
- [Safe Casting with `instanceof` and `switch` — Java 26](https://docs.oracle.com/en/java/javase/26/language/safe-casting-instanceof-switch.html)
- [Java Language Changes Summary — Java 27](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-summary.html)
- [Primitive Types in Patterns, `instanceof`, and `switch` — JLS Fifth Preview (Java 27)](https://docs.oracle.com/javase/specs/jls/se27/preview/specs/primitive-types-in-patterns-instanceof-switch-jls.html)
- [Preview Language and VM Features — Java 26](https://docs.oracle.com/en/java/javase/26/language/preview-language-vm-features.html)
- [The `javac` Command — Java 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javac.html)
- [JVM Specification — Preview Features and Class File Restrictions](https://docs.oracle.com/en/java/javase/26/docs/specs/jvms/jvms-1.html)

*Content updated: 2026-11-27. Extended primitive switch selectors and primitive patterns remain preview in Java 27; re-check the Java Language Changes Summary and JLS of the target release before introducing them into production code.*
