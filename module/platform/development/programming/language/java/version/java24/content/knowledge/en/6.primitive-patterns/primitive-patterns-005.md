# Extending `switch` for `long`, `float`, `double`, and `boolean` in Java 24

## 1. Lesson scope and current status you need to know

In Java 24, **JEP 488 — Primitive Types in Patterns, `instanceof`, and `switch` (Second Preview)** experiments with allowing `switch` to branch directly on `long`, `float`, `double`, `boolean`, and their corresponding wrapper types `Long`, `Float`, `Double`, `Boolean`. This is part of the **Primitive Patterns** topic. The lesson explains how this `switch` works and its limits on **JDK 24 itself**, while showing durable alternatives when upgrading applications.

> **Important update as of 2026-11-29:** Java 27 still provides primitive patterns as a **fifth preview (JEP 532)**, yet on **2026-11-09** the Java design team announced **halting development and removing this entire preview from JDK 28**, even with `--enable-preview`. [Inside Java published the announcement on 2026-11-11](https://inside.java/2026/11/11/withdraw-primitive-patterns-preview/); see [the Amber list email on 2026-11-09](https://mail.openjdk.org/archives/list/amber-spec-experts@openjdk.org/thread/UYEK3PGOHN6R56AHJTSLPGAY363K666S/). **Do not put the syntax in this lesson into new code intended to run long-term or target JDK 28.** The `switch (long/float/double/boolean)` examples below are only for studying/verifying on JDK 24–27 and preparing to replace old code. Stable alternatives are in section 7.

Upon completing this lesson, you will be able to:

1. Identify **selectors**, `case` constants, **primitive type patterns**, `when` guards, and **exhaustiveness** of `switch`.
2. Write and run test `switch` statements/expressions for all four primitive types using **JDK 24** with proper preview flags.
3. Diagnose errors from literal suffixes (`L`, `f`, `d`), duplicate labels, unreachable branches, and differences among `-0.0`/`+0.0`/`NaN`.
4. Choose preview-independent alternatives when maintaining or upgrading to newer JDKs.

## 2. How is `switch` before and in Java 24 different?

`switch` expressions and `case ... ->` arrow labels have been **standard Java features since Java 14** (JEP 361). Pattern matching for `switch` with reference types has been a **standard feature since Java 21** (JEP 441). JEP 488 only experiments with **extending the types allowed as selectors and combining primitive types with patterns**, rather than introducing `switch` for the first time.

| Selector kind | Java 21/22 per official specification | JDK 24 + `--enable-preview` |
| --- | --- | --- |
| `byte`, `short`, `char`, `int` and corresponding wrappers | Already usable | Continues to be usable |
| `String`, enum, other reference types | Already usable per respective rules | Continues to be usable |
| `long` / `Long` | Not directly supported in official `switch` | **Yes**, part of JEP 488 preview |
| `float` / `Float` | Not directly supported in official `switch` | **Yes**, part of JEP 488 preview |
| `double` / `Double` | Not directly supported in official `switch` | **Yes**, part of JEP 488 preview |
| `boolean` / `Boolean` | Not directly supported in official `switch` | **Yes**, part of JEP 488 preview |

Shortest example on JDK 24 with preview:

```java
static String describe(long amount) {
    return switch (amount) {
        case 0L -> "zero";
        case 1L -> "one";
        default -> "many";
    };
}
```

In the example above, `amount` is a **selector** of type `long`; `0L` and `1L` are **case constants** also of type `long`; `default` handles all remaining values. The `->` syntax does not by itself make a feature preview, but the **`long` selector** in Java 24 is part of JEP 488.

## 3. `case` type compatibility rules in Java 24

With the new selectors, **`case` constant** rules are much stricter than ordinary variable assignment: a constant must have the **exact primitive type** of the selector; if the selector is a wrapper, the label must have the corresponding primitive type. Do not expect the compiler to automatically convert an `int` literal to `long`, `float`, or `double` in a `case`.

| Selector | Valid constant label | Invalid example | Reason |
| --- | --- | --- | --- |
| `long` / `Long` | `case 0L`, `case 42L` | `case 0` | `0` has type `int`, not `long` |
| `float` / `Float` | `case 0f`, `case 1.25f` | `case 0`, `case 1.25` | Respectively `int` and `double` |
| `double` / `Double` | `case 0d`, `case 1.25d` | `case 0`, `case 1f` | Respectively `int` and `float` |
| `boolean` / `Boolean` | `case true`, `case false` | `case 0`, `case 1` | Java does not treat integers as `boolean` |

Labels can use **constant expressions** of the same type, not necessarily direct literals. For example, `static final long LIMIT = 10L;` can be used in `case LIMIT`, provided it is truly a compile-time constant.

**Distinguishing constant labels from pattern labels:**

```java
static String classify(float value) {
    return switch (value) {
        case 0f -> "zero";                              // float constant
        case float x when x > 0f && x <= 10f -> "small"; // float type pattern + guard
        case float x -> "other";                         // pattern covering the rest
    };
}
```

`when` is an additional filter condition **after a pattern label**, and can use the pattern-declared variable (`x`). An unguarded `case float x` covers the entire set of `float` values; therefore specific branches and guarded branches must be placed **before** the catch-all pattern. Placing `case float x` first shadows later branches (*dominated*) and causes a compile error.

Source: [JLS Supplement for JEP 488 in Java 24 — §14.11.1](https://docs.oracle.com/en/java/javase/24/docs/specs/primitive-types-in-patterns-instanceof-switch-jls.html) and [Java 24 Language Updates — Switch Expressions and Statements](https://docs.oracle.com/en/java/javase/24/language/switch-expressions-and-statements.html).

## 4. Sample program using all four types on JDK 24

Save the following to `PrimitiveSwitch24.java`. This is **JDK 24 preview code** for testing and analysis; do not copy it as-is into applications targeting Java 28.

```java
public class PrimitiveSwitch24 {

    static String sizeOf(long count) {
        return switch (count) {
            case 0L -> "empty";
            case 1L -> "one";
            case long n when n < 0L -> "invalid";
            case long n when n >= 1_000_000_000L -> "very large";
            case long n -> "normal";
        };
    }

    static String floatValue(float value) {
        return switch (value) {
            case -0.0f -> "negative zero";
            case 0.0f -> "positive zero";
            case float x when Float.isNaN(x) -> "NaN";
            case float x when x < 0f -> "negative";
            case float x -> "remaining";
        };
    }

    static String doubleValue(double value) {
        return switch (value) {
            case 0d -> "positive zero";
            case double x when Double.isNaN(x) -> "NaN";
            case double x when x < 0d -> "negative";
            case double x -> "remaining";
        };
    }

    static String permission(boolean allowed) {
        return switch (allowed) {
            case true -> "allowed";
            case false -> "denied";
        };
    }

    public static void main(String[] args) {
        System.out.println(sizeOf(5_000_000_000L));
        System.out.println(floatValue(-0.0f));
        System.out.println(floatValue(Float.NaN));
        System.out.println(doubleValue(-2.5d));
        System.out.println(permission(true));
    }
}
```

On **JDK 24 itself**, compile and run:

```bash
java --version
javac --version
javac --enable-preview --release 24 PrimitiveSwitch24.java
java --enable-preview PrimitiveSwitch24
```

Expected output:

```text
very large
negative zero
NaN
negative
allowed
```

Or try without generating `.class` files using **source-file mode**:

```bash
java --enable-preview --source 24 PrimitiveSwitch24.java
```

The `javac` command may print a preview notice; use `-Xlint:preview` if you need to locate usages. Preview flags must be enabled **both when compiling and when running** classes that use preview features; source-file mode handles both in one command. `--release 24` on a newer JDK does not allow re-enabling **Java 24 preview**: you must use JDK 24 to reproduce exact version behavior.

### 4.1. `long`: not constrained to `int` range

`long` holds 64-bit integer values. In real applications, data like epoch-millisecond timestamps, byte counts, large counters, and numeric IDs can exceed `Integer.MAX_VALUE`. JEP 488 allows `switch (longValue)` directly in preview, avoiding lossy `(int)` casts.

In `sizeOf`, `case 0L`/`1L` match exact values; `case long n when ...` uses guards to check **ranges**; the final `case long n` ensures a branch for every remaining value. When writing code compatible with JDK 28, replace this with `if/else if`, still preserving all 64 bits.

### 4.2. `float`: cannot treat `case` like ordinary `==` comparison

`float` represents numbers according to IEEE 754. In Java 24 preview, floating-point `case` constants match by **representation equivalence**, so `+0.0f` and `-0.0f` are treated as **two distinct values in `case`**, even though the Java expression `0.0f == -0.0f` evaluates to `true`.

For example, `floatValue(-0.0f)` returns `"negative zero"`. With **NaN**, ordinary comparisons do not behave like finite numbers; `Float.NaN == Float.NaN` is `false`. When explicit checking and migration to stable code are needed, use `Float.isNaN(value)`. An unguarded `case float x` at the end still guarantees a path for unhandled values.

Two different literals in source code can represent **the exact same `float` value** after rounding. The example below is **invalid** on JDK 24 because the two `case` labels collide under representation equivalence:

```java
// Intentionally wrong example, do not put into PrimitiveSwitch24.java
static String duplicate(float value) {
    return switch (value) {
        case 1.0f -> "one";
        case 0.999999999f -> "almost one"; // error: duplicate float value after rounding
        default -> "other";
    };
}
```

In monetary processing, exact `float`/`double` case comparisons are usually inappropriate; use `BigDecimal` with explicit rounding and validation rules, or represent the smallest unit as an integer when the problem permits. Regardless, `BigDecimal` is also not a primitive selector in this preview.

### 4.3. `double`: similar to `float`, with different precision

`double` uses 64 bits and also has `NaN`, infinities, `+0.0d`, and `-0.0d`. In `doubleValue`, `case 0d` has type `double`; writing `case 0` will cause a label type error. `case double x when Double.isNaN(x)` handles NaN; `case double x when x < 0d` handles negative values; the final branch covers remaining values.

For data near arithmetic thresholds, define **epsilon, tolerance, precision, and rounding** rules explicitly at the business layer. Pattern matching does not eliminate floating-point inaccuracy. When converting to `if/else`, use `Double.isNaN`, `Double.isFinite`, `Double.compare`, or comparisons matching the concrete data contract.

### 4.4. `boolean`: two labels suffice

In `permission(boolean allowed)`, `case true` and `case false` already cover the entire `boolean` domain. According to the **Java 24 preview JLS**, if a `switch` on `boolean`/`Boolean` already has both `case true` and `case false`, **adding `default` is also a compile error**. Omitting `default` here is intentional.

With **`Boolean` (wrapper)**, there is an additional possibility of **`null`**. On JDK 24 this can be handled explicitly:

```java
// Additional example: Java 24 preview
static String permissionBoxed(Boolean value) {
    return switch (value) {
        case null -> "unspecified";
        case true -> "allowed";
        case false -> "denied";
    };
}
```

Do not copy the wrapper example into new code targeting JDK 28. In normal applications, an explicit `null` check and `if (Boolean.TRUE.equals(value))` is a more stable approach.

## 5. Exhaustiveness, branch order, and `when` labels

A **switch expression** must yield a result for every valid case. With `long`/`float`/`double` selectors, you cannot merely list a few `case` constants and ignore remaining values. Use `default` or an appropriate **catch-all type pattern**.

```java
static String classifyLong(long value) {
    return switch (value) {
        case 0L -> "zero";
        case long n when n > 0L -> "positive";
        case long n -> "negative";
    };
}
```

Guarded labels match only values satisfying their condition. The unguarded `case long n` at the end receives all negative values, since zero and positive values have already been handled. Moving `case long n` to the top shadows subsequent labels; the compiler will report *dominated* branches.

Do **not** attach `when` arbitrarily to a constant:

```java
// Invalid syntax: when is for patterns, not for constant labels
// case 0L when value >= 0L -> "zero";
```

For a `switch statement` containing **pattern labels**, the exhaustiveness requirement also applies, unlike older `switch statements` that only have `case` constants. For readability and testability, prefer `case ... ->` syntax over `case ...:` with fall-through and `break` when unneeded.

## 6. Common errors and how to diagnose them

| Symptom | Cause | Resolution |
| --- | --- | --- |
| `switch (longValue)` reports invalid selector | Using a JDK without the feature or preview not enabled | To reproduce Java 24: use `javac --enable-preview --release 24`; for new code: switch to `if/else` |
| `case 0` rejected when selector is `float` | `0` has type `int` | In Java 24 preview examples use `0f`; if converting to `if`, use an appropriate `float` value |
| `case 1f` rejected when selector is `double` | `float` literal differs from `double` selector type | Use `1d` or a `double` constant |
| Floating-point `case` labels reported as duplicates | Two literals represent the same value after rounding | Remove duplicate label; avoid business dispatch on tightly spaced floating-point literals |
| `case float x` before other branches causes errors on later ones | Unguarded pattern covers the entire type | Put constants/guards first and the catch-all branch last |
| `switch (boolean)` with `case true`, `case false`, `default` fails | In preview, two boolean labels are already exhaustive; `default` is forbidden here | Remove `default`, or replace with stable `if/else` |
| Null `Boolean` causes error or unexpected behavior | Wrapper type allows `null`, whereas primitive `boolean` does not | Handle null transparently, prefer input validation |
| Code runs on JDK 24 but fails to build on JDK 28 | Primitive patterns were announced for removal in JDK 28 | Convert all primitive preview switches to `if/else`, test on target JDK |

## 7. Stable alternative to use in new code

Given the feature withdrawal announcement, the safe approach is **`if/else` with primitive types**, dedicated IEEE 754 checks, and the ternary operator for simple boolean cases. The following code uses standard Java constructs and **does not depend on JEP 488**, making it suitable when maintaining systems on Java 24/25/26/27 or preparing for JDK 28.

Save to `StablePrimitiveDispatch.java`:

```java
public class StablePrimitiveDispatch {

    static String sizeOf(long count) {
        if (count == 0L) return "empty";
        if (count == 1L) return "one";
        if (count < 0L) return "invalid";
        if (count >= 1_000_000_000L) return "very large";
        return "normal";
    }

    static String floatValue(float value) {
        if (Float.isNaN(value)) return "NaN";
        if (Float.floatToRawIntBits(value) == Float.floatToRawIntBits(-0.0f)) {
            return "negative zero";
        }
        if (value == 0.0f) return "positive zero";
        if (value < 0.0f) return "negative";
        return "remaining";
    }

    static String doubleValue(double value) {
        if (Double.isNaN(value)) return "NaN";
        if (Double.doubleToRawLongBits(value) == Double.doubleToRawLongBits(-0.0d)) {
            return "negative zero";
        }
        if (value == 0.0d) return "positive zero";
        if (value < 0.0d) return "negative";
        return "remaining";
    }

    static String permission(boolean allowed) {
        return allowed ? "allowed" : "denied";
    }

    static String permissionBoxed(Boolean allowed) {
        if (allowed == null) return "unspecified";
        return allowed ? "allowed" : "denied";
    }

    public static void main(String[] args) {
        System.out.println(sizeOf(5_000_000_000L));
        System.out.println(floatValue(-0.0f));
        System.out.println(floatValue(Float.NaN));
        System.out.println(doubleValue(-2.5d));
        System.out.println(permission(true));
        System.out.println(permissionBoxed(null));
    }
}
```

Compile/run **without enabling preview** on a JDK supporting the stable Java syntax used here:

```bash
javac StablePrimitiveDispatch.java
java StablePrimitiveDispatch
```

Output:

```text
very large
negative zero
NaN
negative
allowed
unspecified
```

This alternative preserves the distinction between `-0.0` and `+0.0` as in the preview example. `Float.floatToRawIntBits` and `Double.doubleToRawLongBits` are necessary in this demonstration because `== 0.0` **does not distinguish the sign of zero**. In production code, distinguish zero's sign only if domain data genuinely requires it; otherwise `value == 0.0` is usually clearer. Do not use an `int` cast to simulate `switch (long)` if values can exceed 32 bits.

If a program needs to **keep a standard `switch`** for multi-branch combinations, consider classifying the input into an enum or `int` status first and then `switch`ing on the enum/int. This introduces a clearer semantic layer, though classification logic must be kept in one place and boundaries tested to avoid accidental behavior changes.

## 8. Version compatibility and upgrade decisions

| JDK version | Status of Primitive Types in Patterns, `instanceof`, and `switch` | Reasonable action |
| --- | --- | --- |
| **23** | First Preview — JEP 455 | Read only to understand development history |
| **24** | **Second Preview — JEP 488**, no significant changes from 23 | Use JDK 24 itself and `--enable-preview` if reproducing, testing, or migrating legacy code |
| **25** | Third Preview — JEP 507 | Still experimental; do not treat as a standard API/syntax |
| **26** | Fourth Preview — JEP 530 | Revised *unconditionally exact* definition and dominance checks; must recompile/test when moving to 26 |
| **27** | Fifth Preview — JEP 532; no significant changes from 26 | Usable for experimentation, yet development has been announced as halted |
| **28 (planned)** | **Will be removed**, per official 2026-11-09–11 announcements; not yet a GA release at time of writing | Replace all primitive switch/pattern previews before upgrading; `--enable-preview` will not re-enable removed syntax |

Withdrawing primitive patterns does not mean all Project Amber work is discarded. The design team's announcement mentions a new direction, **Constant Patterns**, expected to retain some constant-matching capabilities, including ideas for extending `switch` to primitives. However, at the time of writing, this is a **direction under discussion**, not a standard Java feature available today, so **do not write production code against hypothetical syntax** for it.

When upgrading from Java 24:

1. **Locate code depending on JEP 488:** `switch` with `long`/`float`/`double`/`boolean` selectors; `case long x`, `case float x`, `case double x`, `case boolean b`; and primitive checks used in `instanceof` or record patterns.
2. **Document behaviors to preserve:** floating-point literal collisions, NaN, infinities, `-0.0`, `Long.MIN_VALUE`/`MAX_VALUE` boundaries, `Boolean null`, and guard precedence order.
3. **Migrate to stable syntax:** use `if/else` and standard `Float`/`Double` APIs, or enums/intermediate states where appropriate.
4. **Recompile with the target JDK**, running behavioral tests for every branch. Do not rely on binary compatibility of class files created by older preview JDKs.
5. **Remove `--enable-preview` when no other preview features remain.** Do not remove flags based on a single file; audit the whole project and build/CI plugins.

### Minimum test cases to catch behavioral changes

| Type | Inputs to test | Reason |
| --- | --- | --- |
| `long` | `0L`, `1L`, `-1L`, `Integer.MAX_VALUE + 1L`, `Long.MIN_VALUE`, `Long.MAX_VALUE` | No loss of 64-bit data, exact branch boundaries |
| `float` | `-0.0f`, `0.0f`, `Float.NaN`, ± infinities, finite positive/negative values | IEEE 754 has special values and representation equivalence |
| `double` | `-0.0d`, `0.0d`, `Double.NaN`, ± infinities, values near thresholds | Distinguish NaN handling, sign of zero, and floating-point inaccuracy |
| `boolean` | `true`, `false`; add `null` if using `Boolean` | Ensure every branch and preserve handling of unspecified data |

## 9. Specifications and announcements to keep with this lesson

1. [JEP 488 — Primitive Types in Patterns, `instanceof`, and `switch` (Second Preview)](https://openjdk.org/jeps/488), exact Java 24 target of this lesson.
2. [Oracle JDK 24 — Switch Expressions and Statements](https://docs.oracle.com/en/java/javase/24/language/switch-expressions-and-statements.html), *Primitive Values in switch Expressions and Statements* section: selectors, exact-type labels, duplicate label examples.
3. [JLS Preview Java 24 — Primitive Types in Patterns, `instanceof`, and `switch`](https://docs.oracle.com/en/java/javase/24/docs/specs/primitive-types-in-patterns-instanceof-switch-jls.html): §14.11 on switch compatibility, dominance, exhaustiveness, and representation equivalence.
4. [Oracle JDK 24 — Preview Language and VM Features](https://docs.oracle.com/en/java/javase/24/language/preview-language-vm-features.html): how to enable preview with `javac`/`java`.
5. [Oracle Java 27 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html) and [Java 27 summary table](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-summary.html): status of JEP 507/530/532 and JDK 26 changes.
6. **[Inside Java, 2026-11-11 — Withdrawing the Primitive Patterns Preview Feature](https://inside.java/2026/11/11/withdraw-primitive-patterns-preview/)** and [Amber Spec Experts email, 2026-11-09](https://mail.openjdk.org/archives/list/amber-spec-experts@openjdk.org/thread/UYEK3PGOHN6R56AHJTSLPGAY363K666S/): confirms the decision to halt development and remove it from JDK 28; this is the most critical source when evaluating feature usage in new systems.
