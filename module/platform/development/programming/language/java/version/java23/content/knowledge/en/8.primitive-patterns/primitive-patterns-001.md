# Primitive Patterns

## Status: first preview in Java 23, fifth preview in Java 27

As of November 29, 2026, it is important to distinguish the last release that includes the feature from its future direction:

- Java SE 27 is the latest GA release containing Primitive Patterns. The feature is in its fifth preview via [JEP 532](https://openjdk.org/jeps/532), following its first preview in Java 23 via [JEP 455](https://openjdk.org/jeps/455).
- On November 9, 2026, the Java language stewards announced that development of Primitive Patterns is stopping. Draft [JEP 8393282](https://openjdk.org/jeps/8393282), which proposed a sixth preview for JDK 28, will be withdrawn; the feature will be removed from JDK 28 and will no longer be available in that release, even when `--enable-preview` is enabled.

Therefore, Primitive Patterns **never became a stable feature**. JDK 27 is the last release where you can try this feature; it must not be treated as part of Java 28 and later.

### What problem do Primitive Patterns solve?

Prior to this change, Java pattern matching primarily checked reference types. Conversions between primitive types usually required explicit casting or manual range checks. Casting a numeric value to a narrower type can lose data without throwing an exception. For example, casting an `int` to a `byte` can alter the value if the number lies outside the representable range of `byte`.

Primitive Patterns extend pattern matching to work directly with primitive types. In Java 27, the main scope includes:

- Allowing primitive types in pattern contexts, including type patterns and record pattern components.
- Extending `instanceof` to test whether a conversion between types is safe, including primitive types.
- Allowing `switch` to accept all primitive types (`byte`, `short`, `char`, `int`, `long`, `float`, `double`, `boolean`) along with their corresponding wrapper types.
- Allowing the `when` clause to add guard conditions to patterns in `switch`.

The core principle of the JDK 27 preview is that **the check succeeds only when the conversion can be performed exactly**, without losing information and without throwing an exception. This lets a program verify a conversion before using the converted value. The sections below describe the scope of this final preview to explain what the feature provided; this is not a guarantee that those syntaxes will exist in future JDKs.

### Checking primitive conversions with `instanceof`

`instanceof` can be used in two ways. The type comparison form only returns a `boolean`; the pattern matching form also declares a variable that receives the converted value when the check succeeds.

```java
static void inspect(int value) {
    // Check only: can value be converted exactly to byte?
    if (value instanceof byte) {
        System.out.println((byte) value);
    }

    // Check and also bind a byte variable if the conversion is exact.
    if (value instanceof byte small) {
        System.out.println("Byte value: " + small);
    } else {
        System.out.println("Value is outside the byte range");
    }
}
```

With `value = 42`, the pattern `byte small` matches and the variable `small` receives the value `42`. With `value = 128`, the pattern does not match because `128` cannot be represented by `byte`. The program does not silently narrow the value into another number as a regular `(byte) value` cast would.

This rule also applies to conversions between numeric types with different precisions:

```java
static void inspect(float value) {
    if (value instanceof double asDouble) {
        System.out.println("double: " + asDouble);
    }

    if (value instanceof int asInt) {
        System.out.println("int: " + asInt);
    }
}

static void example() {
    inspect(1000.01f);
}
```

Converting `float` to `double` preserves the binary value already stored in `float`, so the `double` pattern matches. The printed output may be `1000.010009765625`: `double` preserves the exact stored `float` value, rather than recovering the ideal decimal `1000.01`. The `int` pattern does not match because converting `1000.01f` to `int` discards the fractional part.

### Using primitive types in `switch`

In Java 27, a `switch` expression or statement can accept `long`, `float`, `double`, and `boolean`, in addition to the already supported primitive types (`byte`, `short`, `char`, `int`). Their corresponding wrapper types are also supported. When the selector is `long`, `float`, `double`, or `boolean`, constant labels must have a type compatible with the selector or its wrapper type.

Patterns and `when` allow grouping value classification into a single `switch`:

```java
static String classify(float value) {
    return switch (value) {
        case 0f -> "zero";
        case float number when number > 0f && number <= 10f -> "small positive";
        case float number -> "other";
    };
}
```

The final `case float number` label matches all remaining `float` values. A `when` guard applies only to the pattern immediately preceding it. Because the final pattern covers the entire selector type, this `switch` expression does not need an additional `default`.

### Primitive Patterns in record patterns

Primitive patterns can also check record components. For example, a record may store a component as `double`, while the call site checks whether that value can be converted exactly to `float` or `int`:

```java
record Measurement(double value) { }

static void inspect(Measurement measurement) {
    if (measurement instanceof Measurement(float value)) {
        System.out.println("Float value: " + value);
    }

    if (measurement instanceof Measurement(int value)) {
        System.out.println("Int value: " + value);
    }
}
```

Each component pattern matches only when the conversion from the stored value to the declared pattern type is safe. For example, a `double` that exactly represents a `float` value can match `float`; a `double` with a fractional part that cannot be converted exactly to `int` does not match the `int` pattern.

### Preview history and changes across JDK releases

| JDK | JEP | Status and key takeaways |
|---|---|---|
| Java 23 | [JEP 455](https://openjdk.org/jeps/455) | First preview. Primitive type patterns are extended to pattern contexts; `instanceof` and `switch` are extended to work with primitive types. |
| Java 24 | [JEP 488](https://openjdk.org/jeps/488) | Second preview; no significant changes from the first preview. |
| Java 25 | [JEP 507](https://openjdk.org/jeps/507) | Third preview; no significant changes. |
| Java 26 | [JEP 530](https://openjdk.org/jeps/530) | Fourth preview. The definition of *unconditional exactness* was expanded and dominance checking between patterns in `switch` became stricter. |
| Java 27 | [JEP 532](https://openjdk.org/jeps/532) | Fifth and final preview; no significant normative specification changes compared to the previous preview. |
| Java 28 (planned) | [Draft JEP 8393282](https://openjdk.org/jeps/8393282) | Proposal for a sixth preview was withdrawn. OpenJDK announced the feature will be removed from JDK 28, even when `--enable-preview` is enabled. |

This history shows that the number of previews does not guarantee a feature will be finalized. Java 27 still lists Primitive Patterns under preview features, not finalized language features. The adjustments in Java 26 regarding conversion exactness and dominance also show that the specification continued to evolve during the preview period.

### Why was the feature withdrawn?

The November 9, 2026 announcement stated that Project Valhalla is researching a new direction for numerics in Java, including the possibility of user-defined numeric types. These new numeric types will also need to support exact numeric conversions. Because Valhalla's numeric design is still evolving, the stewards felt it was premature to lock down Primitive Patterns' current definition of *exact numeric conversion*.

Withdrawing a preview is rare, though anticipated by the Java process. Under [JEP 12](https://openjdk.org/jeps/12#Process-issues), a preview feature can be removed in the next JDK release through a tracking issue in the JDK Bug System; no new JEP is required to complete the removal.

### Constant Patterns as the mentioned alternative direction

The Primitive Patterns withdrawal announcement noted that the team intends to introduce another feature named **Constant Patterns**. This design carries forward part of the existing work, including broader primitive support for `switch`, and allows certain constants to appear as nested patterns inside record patterns, such as `case Point(0, 0)`. The goal is to express patterns more concisely and composably, while reducing some cases that required `when`.

Constant Patterns is a separate design direction, not a new name for all of Primitive Patterns. The November 9, 2026 announcement only outlined the plan and stated that a draft JEP would be published later; one should not assume that full `instanceof` support with primitives or exact conversion checking has been retained, or is already usable in JDK 27/28.

### Trying it on JDK 27

JDK 27 is the final release that includes Primitive Patterns. To try the feature on this JDK, preview must be enabled at both compile time and runtime:

```bash
javac --enable-preview --release 27 PrimitivePatternsDemo.java
java --enable-preview PrimitivePatternsDemo
```

`--release 27` selects the Java 27 language level; `--enable-preview` enables the preview features of that exact JDK release. JDK 27 must be used for both `javac` and `java`. Code using preview features from an older Java version is not guaranteed to compile or run on a newer version, as preview specifications may continue to change.

In an IDE or build tool, configure the toolchain to JDK 27 and enable preview for both the compiler and runtime. Enabling the flag only for the compiler is not sufficient to run the program.

### How should this be applied right now?

- If a project requires stable Java source code, do not put Primitive Patterns into production code: the feature exists only in the JDK 27 preview and has been announced for removal in JDK 28.
- If maintaining experimental code on JDK 27, keep the toolchain on JDK 27 and enable preview at both compile and run time. Before moving to JDK 28, remove primitive patterns and any `switch` constructs supported only by this preview; `--enable-preview` on JDK 28 will not restore the feature.
- For code that needs to run on future JDKs, use range checks, explicit conversions, or `if`/`else` branches appropriate to business rules. For switching on `long`, `float`, `double`, or `boolean`, choose an alternative construct supported by the target JDK.

The accurate current status to remember is: **Primitive Patterns was first previewed in Java 23, previewed for the fifth and final time in Java 27, then withdrawn from the roadmap and announced for removal from JDK 28**. There is no sixth preview and no stable release of this feature under the announced decision.

### Official documentation

- [Java Language Changes by Release — Java SE 27](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html)
- [Java Language Changes Summary — Java SE 27](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-summary.html)
- [Type Patterns — Java SE 27](https://docs.oracle.com/en/java/javase/27/language/type-patterns.html)
- [Record Patterns — Java SE 27](https://docs.oracle.com/en/java/javase/27/language/record-patterns.html)
- [Switch Expressions and Statements — Java SE 27](https://docs.oracle.com/en/java/javase/27/language/switch-expressions-statements.html)
- [Safe Casting with `instanceof` and `switch` — Java SE 27](https://docs.oracle.com/en/java/javase/27/language/safe-casting-instanceof-switch.html)
- [Preview Features — Java SE 27](https://docs.oracle.com/en/java/javase/27/language/preview-language-vm-features.html)
- [Java Language Specification: Primitive Types in Patterns, `instanceof`, and `switch` (Fifth Preview)](https://docs.oracle.com/javase/specs/jls/se27/preview/specs/primitive-types-in-patterns-instanceof-switch-jls.html)
- [Withdrawing the Primitive Patterns Preview Feature — Inside Java, 11-11-2026](https://inside.java/2026/11/11/withdraw-primitive-patterns-preview/)
- [Primitive Patterns withdrawal announcement on Amber spec-experts, 09-11-2026](https://www.mail-archive.com/amber-spec-experts@openjdk.org/msg00923.html)
- [JEP 12: process for withdrawing a preview feature](https://openjdk.org/jeps/12#Process-issues)
