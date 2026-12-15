# `switch` with primitive selectors and matching `case` labels

In Java, `switch` selects a processing branch based on the value of a selector expression. Stable selectors include `byte`, `short`, `char`, `int`, their corresponding wrappers, `String`, and `enum`. Pattern matching for `switch` on reference types has also been stable since JDK 21.

Java 23 introduced a preview extending `switch` to `long`, `float`, `double`, `boolean`, and primitive patterns. However, on **2026-11-09**, the OpenJDK development team announced the decision to stop development of Primitive Types in Patterns, `instanceof`, and `switch`. Draft JEP **8393282**, planned for the sixth preview, was withdrawn. JDK 27/JEP 532 is **the final preview that was released**; the feature is scheduled to be removed from JDK 28 and will no longer be usable in JDK 28, even when `--enable-preview` is enabled.

Therefore, the extended syntax in this article should only be viewed as experimental knowledge for understanding or maintaining code written for JDK 27. **Do not use it for new long-lived code**, nor design systems assuming the preview will remain in JDK 28. Prefer finalized selectors and patterns, or use `if/else` for types not supported by stable `switch`.

## 1. Prefer stable selectors and branching idioms

| Input data | Preferred stable idiom | Notes |
| --- | --- | --- |
| `byte`, `short`, `char`, `int` | `switch` statement or expression | Stable support; constant labels must be compatible with the selector |
| `Byte`, `Short`, `Character`, `Integer` | Check `null`, then unbox or use appropriate `switch` | Unboxing `null` causes `NullPointerException` |
| `String`, `enum` | `switch` with constant labels or pattern matching for `switch` | Pattern matching for `switch` is stable since JDK 21 |
| `long` | `if/else`, or classify into `enum`/`int` after range checking | Do not narrow `long` to `int` without verifying bounds |
| `float`, `double` | `if/else` with range conditions; use intentional floating-point comparisons | Avoid assuming measurement values are well classified by a list of literals |
| `boolean` | `if/else` or `?:` operator | Two branches rarely need `switch` |

Example classifying a `long` status code using stable conditions:

```java
static String classifyStatus(long status) {
    if (status == 0L) {
        return "not started";
    }
    if (status == 200L || status == 201L) {
        return "success";
    }
    if (status >= 400L && status < 500L) {
        return "client error";
    }
    if (status >= 500L) {
        return "server error";
    }
    return "other status: " + status;
}
```

If multiple parts of the program need the same classification, map the `long` value to an `enum` representing its business meaning and use a stable `switch` on that enum. Cast `long` to `int` only after verifying the value fits in the `int` range and narrowing suits the data's semantics.

For floating-point numbers, use range conditions and handle special cases like `NaN` separately when business rules require:

```java
static String classifyMeasurement(double value) {
    if (Double.isNaN(value)) {
        return "not a number";
    }
    if (value == 0.0d) {
        return "zero";
    }
    if (value > 0.0d && value <= 10.0d) {
        return "positive and within range";
    }
    if (value < 0.0d) {
        return "negative";
    }
    return "outside the previous ranges";
}
```

If you need to distinguish `+0.0` from `-0.0` or match an exact floating-point value, choose a comparison such as `Double.compare` matching data domain requirements. For measurement data, defining ranges or tolerances is usually better than listing closely spaced literals.

For `boolean`, a conditional expression is usually clearer:

```java
static String accessMessage(boolean authenticated) {
    return authenticated ? "Access granted" : "Please sign in";
}
```

## 2. Preview history and current decision

Primitive types in patterns, `instanceof`, and `switch` evolved across multiple preview rounds:

| Release | JEP | Status |
| --- | --- | --- |
| JDK 23 | JEP 455 | First preview |
| JDK 24 | JEP 488 | Second preview |
| JDK 25 | JEP 507 | Third preview |
| JDK 26 | JEP 530 | Fourth preview |
| **JDK 27** | **JEP 532** | **Fifth preview and final released preview** |
| JDK 28 | No sixth preview | Primitive Patterns scheduled for removal; `--enable-preview` will not restore the feature |

The 2026-11-09 announcement by Angelos Bimpoudis and Gavin Bierman on the Amber Spec Experts mailing list confirmed stopping development and withdrawing draft JEP 8393282 for the sixth preview. Primitive Types in Patterns will be removed from JDK 28 under the preview-feature withdrawal process. The announcement explained that the exact numeric conversion design should not be finalized while Project Valhalla's numeric model is still evolving.

OpenJDK mentioned a separate direction called **Constant Patterns**, which may continue considering some improvements for constants in `switch` and record patterns. This is a different design; it must not be interpreted as Primitive Patterns continuing to work or carrying over as-is into JDK 28.

Two sets of knowledge should be distinguished:

- **Stable and ready for use:** selectors `byte`, `short`, `char`, `int`, their wrappers, `String`, `enum`, along with pattern matching for `switch` on reference types since JDK 21.
- **Experimental, only in the JDK 27 preview:** selectors `long`, `float`, `double`, `boolean` and their wrappers; primitive type patterns; primitive patterns nested in record patterns; the new exact numeric conversion rules. Do not use these capabilities in new long-lived code.

## 3. Selectors and `case` labels must be type-compatible

The selector is the expression inside parentheses after the `switch` keyword. The selector's type determines which kinds of `case` labels can be used.

| Selector type | Status | Examples of compatible constant labels |
| --- | --- | --- |
| `byte`, `short`, `char`, `int` | Stable | `case 0`, `case 65`, `case 100` |
| `Byte`, `Short`, `Character`, `Integer` | Stable | Constants compatible with selector type; if potentially `null`, a `case null` label or prior check is needed |
| `long` | Only in JDK 27 preview; scheduled for removal in JDK 28 | `case 0L`, `case 100L` |
| `float` | Only in JDK 27 preview; scheduled for removal in JDK 28 | `case 0.0f`, `case 1.5f` |
| `double` | Only in JDK 27 preview; scheduled for removal in JDK 28 | `case 0.0d`, `case 2.5d` |
| `boolean` | Only in JDK 27 preview; scheduled for removal in JDK 28 | `case true`, `case false` |
| `Long`, `Float`, `Double`, `Boolean` | Only in JDK 27 preview; scheduled for removal in JDK 28 | Constants of the corresponding primitive type; if potentially `null`, a `case null` label or prior check is needed |

With primitive selectors `long`, `float`, `double`, or `boolean`, constant labels must have that exact primitive type. If the selector is the corresponding wrapper, constant labels still use the primitive type, such as `case 10L` for `Long`. Rules for pattern labels differ from constant labels: patterns are checked via testing conversions, so certain safe primitive conversions like `float` to `double` can be valid.

For example, if the selector is `float`, `case 0.0f` is valid whereas `case 0` is incompatible:

```java
static String describe(float value) {
    return switch (value) {
        case 0.0f -> "zero";
        case 1.5f -> "one point five";
        default -> "another value";
    };
}
```

If `case 0.0f` is replaced with `case 0`, the compiler reports that the `int` constant label is incompatible with the `float` selector. Similarly, a `long` selector should use `case 10L`, a `double` selector should use `case 10.0d`, and a `boolean` selector uses `case true` and `case false`.

## 4. JDK 27 preview syntax: extended primitive types as selectors

**Examples in this section are solely for reading and maintaining code tested on JDK 27.** They are not guidance for new code: OpenJDK has stopped feature development, there is no sixth preview, and removal from JDK 28 is scheduled even with `--enable-preview`.

### `long`

With `long`, you can match constant values suffixed with `L`, combine multiple values into one branch, or use a primitive type pattern to test conditions on the value:

```java
static String classifyStatus(long status) {
    return switch (status) {
        case 0L -> "not started";
        case 200L, 201L -> "success";
        case long code when code >= 400L && code < 500L -> "client error";
        case long code when code >= 500L -> "server error";
        case long code -> "other status: " + code;
    };
}
```

The `case long code when ...` branches are primitive type patterns combined with guards. The final pattern accepts all remaining `long` values, allowing the switch expression to cover the entire input domain. This is preview syntax in JDK 27.

### `float` and `double`

With floating-point numbers, a constant label matches a specific value. To handle value ranges, use a type pattern with `when`:

```java
static String classifyMeasurement(float value) {
    return switch (value) {
        case 0.0f -> "zero";
        case float number when number > 0.0f && number <= 10.0f ->
            "positive and within range";
        case float number when number < 0.0f -> "negative";
        case float number -> "outside the previous ranges or NaN";
    };
}
```

Here:

- `case 0.0f` matches zero.
- `case float number when ...` declares the pattern variable `number` so the guard can check the value range.
- The final `case float number` is a pattern covering all remaining `float` values, including `NaN`.

Avoid writing multiple closely spaced floating-point labels thinking they represent distinct decimal values. Two textually distinct `float` literals may round to the same binary representation. For instance, `1.0f` and `0.999999999f` may have identical representations and be rejected by the compiler as duplicate labels. For measurement data, value ranges are usually more appropriate than listing many floating-point constants.

### `boolean`

A `boolean` selector has exactly two values. Therefore, a switch expression can be exhaustive with the two labels `true` and `false`:

```java
static String accessMessage(boolean authenticated) {
    return switch (authenticated) {
        case true -> "Access granted";
        case false -> "Please sign in";
    };
}
```

In a simple example that just picks one of two values, the ternary operator `?:` is still usually more concise. `switch` is useful when each branch needs multiple statements, needs guards, or returns a result from a larger expression.

## 5. Primitive type patterns and constant labels serve different roles in the JDK 27 preview

A `case` label can use a constant to match a specific value or a pattern to check a type/conversion and declare a variable receiving the value.

| Label form | Example | Purpose |
| --- | --- | --- |
| Constant | `case 0L` | Matches a specific value |
| Multiple constants | `case 200L, 201L` | Groups multiple specific values into one branch |
| Primitive type pattern | `case long n` | Captures the value in pattern variable `n` |
| Guarded pattern | `case float n when n > 0.0f` | Matches only values satisfying an additional condition |

For example, a `float` selector can be safely converted to `double` in a primitive type pattern:

```java
static double toDouble(float value) {
    return switch (value) {
        case double converted -> converted;
    };
}
```

Converting from `float` to `double` is an exact widening conversion: every `float` value is represented exactly in `double`. Thus, the pattern `double converted` can accept every value of a `float` selector.

Conversely, `case int number` does not cover all `float` values: converting `100.75f` to `int` drops the fractional part, while overly large values exceed the `int` range. This is not an exact conversion for all `float` values, so a switch with only this label is not exhaustive and is rejected by the compiler. When a fallback branch is present, the pattern can be used to match values that convert exactly; values failing the conversion condition fall through to subsequent matching labels.

Rule to remember: a primitive pattern is usable only when the testing conversion is valid and safe under the language rules. The existence of an explicit cast in Java does not mean that conversion is accepted in pattern matching.

## 6. `case` labels must cover all possible values in the JDK 27 preview

A `switch` expression must always be exhaustive, meaning it must handle every possible selector value. A `switch` statement must also be exhaustive when it is an enhanced switch, such as when the selector has type `long`, `float`, `double`, `boolean`, or when the switch contains pattern labels.

For a `boolean` selector, the two labels `true` and `false` cover the entire value domain. For `long`, `default` can capture unlisted values. For `float` or `double`, an unguarded primitive type pattern at the end can capture the remaining values.

Example `switch` statement with a `long` selector:

```java
static void logPriority(long priority) {
    switch (priority) {
        case 1L -> System.out.println("low");
        case 5L -> System.out.println("normal");
        case 10L -> System.out.println("high");
        default -> System.out.println("custom: " + priority);
    }
}
```

If `default` is removed, this `switch` statement does not cover every `long` value and is not exhaustive. In a `switch` expression, missing a covering branch likewise causes a compile-time error.

The compiler also checks **dominance**: a later label must not become unreachable because an earlier label already covers all of its values. For instance, an unguarded `case float n` pattern covers every `float` value; placing a similar pattern after it is treated as unreachable/dominated. Place specific branches first, guarded patterns next, and catch-all patterns last.

## 7. Wrapper selectors and `null` values in the JDK 27 preview

The JDK 27 preview allowed using the wrappers `Long`, `Float`, `Double`, and `Boolean` as selectors. Because these are reference types, they can also hold `null`.

```java
static String describe(Boolean enabled) {
    return switch (enabled) {
        case null -> "not provided";
        case true -> "enabled";
        case false -> "disabled";
    };
}
```

`case null` handles the absent-value case separately. If a wrapper selector can be `null` but the switch lacks a `null` label, evaluating the selector can end with a `NullPointerException`. When the input is primitive `boolean`, `long`, `float`, or `double`, the selector itself cannot be `null`.

With wrappers, constant labels still use the corresponding primitive type, such as `case 1L` for a `Long` selector or `case 1.0f` for a `Float` selector. If there is no need to represent a missing state, consider checking for null beforehand or converting the data to primitive after validation.

## 8. Using arrow labels to avoid fall-through

The examples above use arrow labels (`case ... ->`). This form is appropriate for most new switches because each branch executes independently and does not automatically fall through to the next branch.

```java
static String category(int code) {
    return switch (code) {
        case 100, 101 -> "informational";
        case 200, 201, 204 -> "success";
        case 400, 401, 403, 404 -> "client error";
        case 500, 502, 503 -> "server error";
        default -> "other";
    };
}
```

In a switch expression, if a branch needs multiple statements, use a block and `yield` to return a value. The `boolean` selector example below belongs to the JDK 27 preview; in stable Java versions, use `if/else` or the `?:` operator as shown in the stable selectors section at the beginning of this article:

```java
static String describe(boolean valid) {
    return switch (valid) {
        case true -> "valid";
        case false -> {
            System.out.println("Validation failed");
            yield "invalid";
        }
    };
}
```

Colon labels (`case ...:`) remain valid in many forms of `switch`, but follow fall-through rules. Unless intentionally grouping labels into a shared block of statements, arrow labels are generally easier to read and less error-prone.

## 9. Reading and running legacy preview code on JDK 27

If you need to reproduce or maintain an older program that used the Primitive Patterns preview, only JDK 27 is the release containing the fifth preview:

```bash
javac --enable-preview --release 27 PrimitiveSwitchDemo.java
java --enable-preview PrimitiveSwitchDemo
```

`--enable-preview` must be enabled at both compile time and runtime, and JDK 27 itself must be used. This is compatibility guidance solely for legacy code. Per the 2026-11-09 decision, Primitive Patterns will be removed from JDK 28; `--enable-preview` on JDK 28 will **not** restore these selectors or patterns. Migrate such snippets to stable selectors and the branching idioms from the start of this article before upgrading the runtime to JDK 28.

## 10. Workflow for choosing suitable selectors and labels in new code

1. Prefer `byte`, `short`, `char`, `int`, `String`, or `enum` as selectors for stable `switch`.
2. For `long`, use `if/else` or map to an enum; narrow to `int` only after checking the value range.
3. For `float` and `double`, use range conditions, handle `NaN`, and choose a floating-point comparison policy suited to business rules.
4. For `boolean`, use `if/else` or the `?:` operator.
5. For wrappers, check `null` before unboxing; stable pattern matching for `switch` applies only to reference types under standardized rules.
6. Use pattern matching for `switch`, stable since JDK 21, when branching on reference types; do not confuse it with the withdrawn primitive type patterns.
7. Use Primitive Patterns syntax on JDK 27 only when maintaining legacy code; plan its removal before moving to JDK 28.

`switch` remains a good choice for stable selectors such as `int`, `String`, and `enum`; `if/else` is the direct and stable approach for `long`, `float`, `double`, and `boolean`. Primitive Patterns stopped at its fifth preview in JDK 27, the draft sixth preview was withdrawn, and the feature is scheduled for removal from JDK 28 even with `--enable-preview`. Treat the extended syntax as historical experimentation, not for new long-lived code.

## References

- [JEP 532: Primitive Types in Patterns, instanceof, and switch (Fifth Preview)](https://openjdk.org/jeps/532) — preview status in JDK 27.
- [Java Language Changes by Release — Java SE 27](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html) — history of JEP 455, 488, 507, 530, and 532.
- [Primitive Types in Patterns, instanceof, and switch — Java SE 27 Language Guide](https://docs.oracle.com/en/java/javase/27/language/primitive-types-patterns-instanceof-switch.html) — scope of primitive patterns and preview status.
- [Primitive Values in switch Expressions and Statements — Java SE 27](https://docs.oracle.com/en/java/javase/27/language/switch-expressions-statements.html) — selectors, constant label types, floating-point labels, and switch exhaustiveness.
- [Type Patterns — Java SE 27](https://docs.oracle.com/en/java/javase/27/language/type-patterns.html) — primitive type patterns.
- [Safe Casting with instanceof and switch — Java SE 27](https://docs.oracle.com/en/java/javase/27/language/safe-casting-instanceof-switch.html) — exact, safe conversions and limits in pattern matching.
- [Preview Features — Java SE 27](https://docs.oracle.com/en/java/javase/27/language/preview-language-vm-features.html) — how to compile and run preview features.
- [Withdrawing the Primitive Patterns preview feature — Amber Spec Experts, 2026-11-09](https://www.mail-archive.com/amber-spec-experts@openjdk.org/msg00923.html) — decision halting development, withdrawing draft JEP 8393282, and removing the feature from JDK 28 even with `--enable-preview`.
