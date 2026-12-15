# Dominance, exhaustiveness, and legal case labels with primitive patterns

## 1. Goals and current status

After this lesson, you will be able to:

1. Distinguish **constant `case` labels**, **pattern labels**, **guarded labels with `when`**, `case null`, and `default`.
2. Explain **dominance**: why the compiler rejects a label whose matching values are already entirely covered by an earlier label.
3. Explain **exhaustiveness**: when a `switch` must cover every value and how to prove this using primitive patterns or constants.
4. Apply `case` constant type-compatibility rules for `long`, `float`, `double`, `boolean`, and boxed types.
5. Write, run, and fix examples on **JDK 24**, and recognize changes when testing or upgrading to newer JDKs.

> **Version info, November 2026:** This topic belongs to **JEP 488 — Primitive Types in Patterns, instanceof, and switch (Second Preview)** in Java 24. This is **not yet a standard feature**: Java 25 continued with JEP 507 (third preview), Java 26 with JEP 530 (fourth preview), and **Java 27 with JEP 532 (fifth preview)**. Java 26 expanded the definition of *unconditional exactness* and tightened dominance checks; Java 27 continues the preview without significant changes from Java 26. Choose a still-supported JDK for new projects and test against the **exact version specification**; non-LTS JDK 24 has passed its regular update cycle.

In the `JAVA_VERSION_JAVA24` learning module, understanding completeness and reachability checks for `switch` branches is foundational knowledge applicable when handling numeric values, records, primitive-returning APIs, and when developing with Stream Gatherers or the Class-File API. It is independent of runtime mechanisms such as virtual threads, AOT, and post-quantum cryptography. The **primitive patterns** examples below require enabling preview on JDK 24; do not assume they are already usable as a standard feature merely because pattern matching for reference types was standardized in Java 21.

## 2. Three questions to answer when writing a switch

| Check | Meaning | Scenario example |
|---|---|---|
| **Are the labels valid?** | Are the `case` labels syntactically valid, type-compatible with the selector, free of duplicate constants, and compliant with variable naming and `null` rules? | `switch (float f)` uses `case 0f` instead of `case 0`. |
| **Is any label dominated?** | If a preceding label always catches all values of a later label, the later label can never be selected; the compiler reports an error. | `case float f` before `case 1f`. |
| **Is the switch exhaustive?** | Is there a handling path for every possible value given the **selector's type** and coverage rules? | `case true` and `case false` cover the `boolean` type. |

**Dominance** primarily compares relationships between labels **in order**, whereas **exhaustiveness** checks whether **the entire set of labels** covers the input type's domain. A `switch` can have no dominated labels and still be **non-exhaustive**, such as having only `case float f when f > 0f` with no catch-all branch.

## 3. Valid case label forms in Java 24

General syntax (abbreviated per the preview JLS, not a complete Java snippet):

```text
case CONST_1, CONST_2 -> ...
case TYPE var when condition -> ...
case TYPE var -> ...
case null -> ...                  // reference-type selector
case null, default -> ...         // special combined label for references
default -> ...
```

In addition to `->`, `switch` supports `case ...:` labels and statement groups. To avoid unintended *fall-through*, this lesson uses `->` in runnable examples. A `switch expression` can return values via `-> expression` or a block with `yield`.

### 3.1. Case constants must match the **selector type**

In Java 24 preview, `switch` additionally accepts **`boolean`, `long`, `float`, `double`** and their corresponding boxed types, alongside `byte`, `short`, `char`, `int`, enums, `String`, and reference selectors supporting patterns.

| Selector type | Illustrative valid constant labels | Invalid label examples | Rule |
|---|---|---|---|
| `long` | `case 5L` | `case 5` | Integer constants in a `long` branch must have type `long`. |
| `float` | `case 0f`, `case 2.5f` | `case 0`, `case 2.5` | Constant must be `float`; `2.5` defaults to `double`. |
| `double` | `case 0d`, `case 2.5d` | `case 0`, `case 2.5f` | Constant must be `double`. |
| `boolean` | `case true`, `case false` | `case 0`, `case 1` | Java does not use integers in place of booleans. |
| `Long`, `Float`, `Double`, `Boolean` | Corresponding primitive constants above | Incompatible constants | May also include `case null` since the selector is a reference. |

`long` example with constants and patterns:

```java
static String classifyId(long id) {
    return switch (id) {
        case 0L, 1L -> "Special";
        case long n when n < 0L -> "Invalid";
        case long n -> "Regular";
    };
}
```

`float` example:

```java
static String classifyScore(float score) {
    return switch (score) {
        case 0f -> "No score yet";
        case float s when s > 0f && s <= 10f -> "Within 0..10 scale";
        case float s -> "Outside scale or special value";
    };
}
```

Both examples are exhaustive thanks to the unguarded pattern at the end. In the `float` example, the final branch also receives values where the `when` condition fails, including special floating-point values that may occur.

**Do not treat `case` as an arbitrary comparison:** constants must be valid *constant expressions* (or enum constants); runtime expressions like `case input()` are forbidden. Duplicate constant values cause errors; for `float`/`double`, label collision is based on **representation equivalence**. For example, `1.0f` and `0.999999999f` represent the same `float` value, so both cannot be used as separate labels.

### 3.2. Pattern labels and guards

Primitive patterns take forms like `case int x`, `case float f`, `case double d`, ..., and can use `when` to restrict matching values:

```java
static String grade(double mark) {
    return switch (mark) {
        case double d when d >= 9d && d <= 10d -> "Excellent";
        case double d when d >= 5d && d < 9d  -> "Pass";
        default -> "Fail or out of range";
    };
}
```

Here, `d` is in scope only within the guard and the chosen branch's expression/block. `when` must be an expression of type `boolean` (or valid `Boolean`) attached **after a pattern**.

The following forms are **invalid**:

```java
// Illustrates SYNTAX / SEMANTIC ERRORS, do not put in build files.
case 5 when score > 0 -> "Wrong";       // 'when' cannot attach to a constant
case double -> "Wrong";                 // missing pattern variable (or '_')
case float f, double d -> "Wrong";      // multiple patterns declaring variables
```

To combine multiple constants, use `case 1L, 2L`. JDK 24 also allows combining multiple patterns that **declare no named variables** (e.g., using the unnamed pattern `_`), but forbids combining patterns where a branch would have to choose between indeterminate named variables. For readability and fewer preview-detail dependencies, write separate branches for each pattern that binds a variable.

### 3.3. `case null` is only for reference types

Primitive `boolean`, `long`, or `double` types have no `null` value; `case null` with a primitive selector is invalid.

With wrapper types `Boolean`, `Long`, `Float`, `Double`, or other reference types, `null` can be handled explicitly:

```java
static String describe(Boolean flag) {
    return switch (flag) {
        case null -> "Unknown";
        case true -> "On";
        case false -> "Off";
    };
}
```

`case null, default` is a valid special combined form for reference selectors, yet `null` cannot be combined arbitrarily with other constants such as `case null, true`. Each `switch` can have at most **one `null` label and one `default` label**. `default` does not automatically represent `null`; if you intend to handle `null`, write `case null` explicitly.

## 4. Dominance: a later label is unreachable

If **every** value a later label could match is **already** covered by an earlier unguarded label, the later label is **dominated** and causes a compile error. The compiler uses type relationships and exact conversion rules; it does not need to run the program or enumerate all values of a variable.

### 4.1. General patterns must come after constants and narrower patterns

**Wrong — general pattern before constant:**

```java
static String wrong(float f) {
    return switch (f) {
        case float x -> "Any float";
        case 0f -> "Zero"; // Error: case 0f is dominated
    };
}
```

**Right — constant first, general pattern after:**

```java
static String correct(float f) {
    return switch (f) {
        case 0f -> "Zero";
        case float x -> "Other number";
    };
}
```

Similarly, `case Integer i` cannot appear before `case 42` when the selector is `Integer`, because `Integer i` matches every non-null `Integer` value. With reference selector `Object`, `case Object o` must come **after** `case String s` and `case Integer i` if those branches exist.

### 4.2. Primitive patterns and *unconditionally exact* conversions

An **unconditionally exact** conversion guarantees no loss of information for **every** value of the source type. For example, `byte -> int`, `int -> long`, and `float -> double` (preserving the exact binary representation of float) are treated as unconditionally exact under Java 24's type rules.

**Wrong** example from a `switch (float)` scenario:

```java
static String wrongDominance(float value) {
    return switch (value) {
        case int i -> "Value representable as int";
        case byte b -> "Byte value"; // ERROR: dominated by 'case int i'
        default -> "Other";
    };
}
```

Any `float` value matching `byte b` also matches `int i`, because every `byte` converts to `int` without losing information. Adding `when` after `case byte b` **does not fix** this error, because its values remain a subset of the preceding branch.

Another example:

```java
static String wrongWide(float value) {
    return switch (value) {
        case double d -> "Any float";
        case float f -> "Never reached"; // ERROR
    };
}
```

The pattern `double d` covers every `float` value, so there cannot be a `float f` branch after it. From an exhaustiveness standpoint, **`case double d` alone suffices** for a `float` selector in JDK 24.

**Version note:** Java 26 preview (JEP 530) refined the notion of unconditional exactness (including cases provable from constant expressions) and tightened dominance checking; Java 27 follows that specification. The examples above use clear type relationships, and for upgrade projects you should recompile on the exact target JDK rather than assuming every preview case combination yields identical diagnostics between JDK 24 and 27.

### 4.3. A guarded pattern does not automatically dominate an unguarded pattern

**Right:**

```java
static String classify(long n) {
    return switch (n) {
        case long x when x < 0L -> "Negative";
        case long x when x == 0L -> "Zero";
        case long x -> "Positive";
    };
}
```

The two preceding guards do not automatically cover all values, so the final `case long x` remains reachable and makes the switch exhaustive.

**Wrong — placing an unguarded branch before a guarded one:**

```java
static String wrongGuard(long n) {
    return switch (n) {
        case long x -> "Any value";
        case long x when x < 0L -> "Negative"; // ERROR: dominated by earlier label
    };
}
```

`when true` is a constant-true guard and is treated as **unguarded** for dominance; all other general guards are not considered exhaustive merely because the author believes the condition covers everything. Therefore, the clearest practical ordering is **specific constants → guarded patterns → unguarded patterns**, placing `default` last if still needed.

## 5. Exhaustiveness: covering every value of the selector

### 5.1. When is a switch required to be exhaustive?

- **Every `switch expression`** must be exhaustive so it always produces a result.
- **Enhanced `switch statements`** must also be exhaustive. These are switches using patterns or `case null`, or having selectors of the newly extended types such as `long`, `float`, `double`, `boolean` (and the newly supported wrappers in the preview spec).
- **Classic `switch statements`** using only `int`/`char`/enum/`String` with compatible constants and no patterns or `null` may be non-exhaustive for backward compatibility. That does not make them a safer choice.

**Non-exhaustive** example on JDK 24:

```java
static String wrongCoverage(float f) {
    return switch (f) {
        case 0f -> "Zero";
        case float x when x > 0f -> "Positive";
        // ERROR: negative values and special values are unhandled
    };
}
```

Fix with `default` or a final unguarded pattern:

```java
static String complete(float f) {
    return switch (f) {
        case 0f -> "Zero";
        case float x when x > 0f -> "Positive";
        case float x -> "Remaining";
    };
}
```

**Individual guards do not prove exhaustiveness.** Even `case float x when x < 0f` combined with `case float x when x >= 0f` does not prove full coverage, and neither condition catches `NaN`.

### 5.2. Finite domains: `boolean` and `Boolean`

The `boolean` type has only two values, so only two constant labels are needed:

```java
static String onOff(boolean enabled) {
    return switch (enabled) {
        case true -> "ON";
        case false -> "OFF";
    };
}
```

No `default` is needed; in fact, **in the Java 24 specification**, adding `default` when both `case true` and `case false` are present is a compile error. For `Boolean`, which can receive `null`, write `case null` as in section 3.3 to handle it intentionally.

### 5.3. Wide domains: catch-all primitive patterns

For `long`, listing every constant is impractical; an unguarded `case long n` covers every `long`.

Similarly, for a `float` selector, an unguarded `case float f` or `case double d` covers all values due to lossless convertibility. However, **`case int i` on `float` is not exhaustive**, because many `float` values have fractional parts or exceed what `int` can represent exactly.

**Wrong** example:

```java
static String wrongFloat(float value) {
    return switch (value) {
        case int i -> "Exactly storable in int";
        // ERROR: switch expression is not exhaustive
    };
}
```

**Right** example:

```java
static String exactOrOther(float value) {
    return switch (value) {
        case int i -> "Exact int: " + i;
        default -> "Cannot convert to int preserving value";
    };
}
```

Matching `case int i` succeeds only when converting the selector value to `int` is **safe/lossless for the actual value**. This is why you must not view every primitive cast as an always-matching pattern.

### 5.4. Record patterns do not implicitly cover every component

Suppose a record holds an `int`; a pattern extracting a `byte` component accepts only `int` values that convert to `byte` exactly:

```java
record Reading(int raw) {}

static String reading(Reading r) {
    return switch (r) {
        case null -> "No record";
        case Reading(byte b) -> "Small value: " + b;
        default -> "Value exceeds byte range";
    };
}
```

`Reading(byte b)` is not exhaustive: `Reading(1_000)` does not match because 1,000 cannot be represented as a `byte`. The `default` branch handles the remaining cases. Similar reasoning applies to nested primitive patterns in multiple records, though you should check the preview version since the JLS continued clarifying exactness and dominance rules.

## 6. Avoiding false assumptions about null, default, and boxed types

| Case | Conclusion to remember |
|---|---|
| Selector is primitive (`int`, `float`, `boolean`, ...) | Never `null`, so **do not write `case null`**. |
| Selector is a wrapper (`Integer`, `Float`, `Boolean`, ...) | Can be `null`; if explicit branching is needed, use `case null`. |
| Having a type pattern covering all **non-null** values | Should not be assumed to handle `null`; rely on `switch` runtime rules and explicit `case null`. |
| Having `default` | This is the switch's fallback branch, **not a substitute** for `case null` to handle null intentionally. |
| `case null, default` | Valid special combined label for reference selectors; there is no combined form `case null, 0`. |

With nullable inputs from databases, JSON, or APIs, explicit `null` handling is especially necessary to avoid drawing false conclusions from compile-time type coverage.

## 7. Complete hands-on program on JDK 24

Save as **`PrimitiveSwitchRules.java`**:

```java
public class PrimitiveSwitchRules {

    static String longStatus(long value) {
        return switch (value) {
            case 0L -> "zero";
            case long n when n < 0L -> "negative";
            case long n -> "positive";
        };
    }

    static String floatStatus(float value) {
        return switch (value) {
            case 0f -> "zero";
            case int i -> "exact int: " + i;
            case float f when f > 0f -> "positive float";
            case float f -> "other float";
        };
    }

    static String boolStatus(boolean value) {
        return switch (value) {
            case true -> "enabled";
            case false -> "disabled";
        };
    }

    static String boxedStatus(Boolean value) {
        return switch (value) {
            case null -> "unknown";
            case true -> "yes";
            case false -> "no";
        };
    }

    public static void main(String[] args) {
        System.out.println(longStatus(-7L));
        System.out.println(floatStatus(3.5f));
        System.out.println(floatStatus(12f));
        System.out.println(boolStatus(true));
        System.out.println(boxedStatus(null));
    }
}
```

When reading `floatStatus`, notice the order: `0f` first, then `int i` matching only exact int values, followed by the positive guard, and finally `case float f` for the rest. The last pattern makes the switch exhaustive.

Confirm `java --version` **and** `javac --version` both report 24, then run:

```bash
javac --enable-preview --release 24 PrimitiveSwitchRules.java
java --enable-preview PrimitiveSwitchRules
```

Expected output:

```text
negative
positive float
exact int: 12
enabled
unknown
```

You can also use direct source-file execution:

```bash
java --enable-preview --source 24 PrimitiveSwitchRules.java
```

In the earlier `wrong...` snippets, `ERROR` comments are solely for **explaining mistakes**; do not paste those invalid snippets into a runnable file.

**Build note:** On JDK 24, both `javac` and `java` using preview features must receive `--enable-preview` for the right version. Do not use JDK 27's `javac` with `--release 24 --enable-preview` to "re-enable" Java 24's JEP 488; preview is supported only for **the current JDK release of the compiler itself**.

## 8. Quick diagnostic table

| Message or symptom | Common cause | Fix |
|---|---|---|
| `case label is dominated by a preceding case label` | A general pattern or exact-conversion-related pattern precedes a narrower pattern or constant. | Order as **constants → guarded patterns → unguarded patterns**; check type-based dominance rules. |
| `switch expression does not cover all possible input values` | Missing branch for part of the type domain; guards do not suffice to prove coverage. | Add an appropriate unguarded pattern or `default`, or supply the full constant set such as boolean's. |
| `constant label ... not compatible with switch selector type float` | Used `case 0` instead of `case 0f` or wrong literal type. | Use the right constant suffix: `L`, `f`, `d`; use `true/false` for boolean. |
| `duplicate case label` | Two equal constants or two float constants representing the same value. | Keep one label; use patterns/guards for range classification if needed. |
| `case null` rejected | Primitive selector or invalid `null` combination. | Use only with reference selectors; handle null via its own label or `case null, default`. |
| `when` reported as invalid | Guard attached to a constant or non-boolean guard expression. | Use `case T t when booleanCondition`. |
| Having both `true` and `false` plus `default` causes an error | The entire `boolean` domain is already covered by the two constants. | Remove `default`; for `Boolean` wrapper handle `null` separately. |
| Same Java 24 preview code compiles differently on Java 26/27 | Unconditional exactness and dominance checks were tightened in JEP 530. | Recompile against the **target JDK specification**, inspect ambiguous branches, and add boundary tests. |
| Preview feature disabled | Preview not enabled or compiler is not the expected version. | JDK 24: `javac --enable-preview --release 24`; run: `java --enable-preview`. |

## 9. Boundary testing and design principles

For a `switch` based on primitive patterns, the test suite should include:

1. **Interval boundaries**: values at guard range endpoints; `Byte.MIN_VALUE`, `Byte.MAX_VALUE`, values just outside byte range when using `case byte b`.
2. **Special numeric values**: `0.0f`, `-0.0f`, `Float.NaN`, `Float.POSITIVE_INFINITY`, `Float.NEGATIVE_INFINITY`; likewise for `double`.
3. **Finite domains**: both `true` and `false`; add `null` for `Boolean`.
4. **Nested patterns**: records containing numbers inside and outside narrowing conversion ranges.
5. **Cross-version build tests**: compile/lint/CI with the exact JDK supported by the project; preview JEPs may change checking rules between releases.

Additional note: both `switch` and `instanceof` primitive patterns use **value-preserving testing conversions** (*exact testing conversion*), unlike direct primitive casts that can truncate information. Meanwhile, **dominance/exhaustiveness** rules are **compile-time** proofs, typically requiring **unconditionally exact** conversions, which is stronger than a few runtime values converting successfully. This is why `case int i` can match certain `float` values yet is insufficient to conclude every `float` will match.

For production code needing Java 21 LTS or lower baseline compatibility, keep range-checking logic with `if` and standardized reference pattern matching instead of requiring preview primitive patterns. Do not put preview-dependent code into public libraries without controlling compiler, runtime, and upgrade policies.

## 10. Self-check questions

1. Why is `case float f` before `case 0f` an error? Does reversing their order make the switch exhaustive?
2. For a `float` selector, why can `case double d` be exhaustive while `case int i` cannot?
3. Why is `case byte b` after `case int i` on a `float` selector dominated? What is the difference between `byte -> int` and `float -> int` conversions?
4. List valid literals for `switch (long)`, `switch (float)`, `switch (double)`, and `switch (boolean)`.
5. How can `switch (Boolean)` encounter `null`, and why should you not rely on `default` to handle `null` implicitly?
6. Why might Java 26/27 diagnose dominance more strictly than Java 24, even though both are called primitive patterns?

### Completion checklist

- [ ] Understand and distinguish **legal case label**, **dominance**, and **exhaustiveness**.
- [ ] Write valid patterns/guards and order from constants to general patterns.
- [ ] Remember literal suffixes `L`, `f`, `d`; recognize `boolean`'s special rule.
- [ ] Know exact conversion ranges and why a pattern matching only a subset of values may not be exhaustive.
- [ ] Handle `null` explicitly when the selector is a wrapper.
- [ ] Compile/run examples on **JDK 24 with preview**.
- [ ] Know that as of **Java 27 the feature remains preview**, requiring review of JEP 530/532 dominance specs when upgrading.

## Official references

1. [Oracle JDK 24 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/24/language/java-language-changes-release.html): confirms JEP 488 is second preview.
2. [Oracle JDK 24 — Primitive Types in Patterns, instanceof, and switch (JLS preview)](https://docs.oracle.com/en/java/javase/24/docs/specs/primitive-types-in-patterns-instanceof-switch-jls.html): rules for case labels, dominance, exhaustiveness, and exactness.
3. [Oracle JDK 24 — Pattern Matching with switch](https://docs.oracle.com/en/java/javase/24/language/pattern-matching-switch.html): patterns, `when`, dominance, null.
4. [Oracle JDK 24 — Switch Expressions and Statements](https://docs.oracle.com/en/java/javase/24/language/switch-expressions-and-statements.html): constants for long/float/double/boolean and exhaustive switches.
5. [Oracle JDK 24 — Safe Casting with instanceof and switch](https://docs.oracle.com/en/java/javase/24/language/safe-casting-instanceof-and-switch.html): exact conversion examples and patterns that can/cannot be exhaustive.
6. [Oracle JDK 27 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html): JEP 507 (Java 25), JEP 530 (Java 26), and JEP 532 (Java 27).
7. [Oracle JDK 27 — Primitive Types in Patterns, instanceof, and switch](https://docs.oracle.com/en/java/javase/27/language/primitive-types-patterns-instanceof-switch.html): current fifth preview status.
8. [JLS Java SE 27 — Fifth Preview](https://docs.oracle.com/javase/specs/jls/se27/preview/specs/primitive-types-in-patterns-instanceof-switch-jls.html): changes and latest preview specification scope.
