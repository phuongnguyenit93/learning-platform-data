# JEP 488: Primitive Types in Patterns, instanceof, and switch (Second Preview)

> **Lesson scope — Primitive Patterns, Java 24.** JEP 488 extends pattern matching to use primitive types in `instanceof`, `record patterns`, and `switch`; it also allows `long`, `float`, `double`, and `boolean` as `switch` selectors. This is the **second preview in JDK 24**, not a finalized standard feature. According to Java 27 documentation available as of **2026-11-29**, this capability **remains in fifth preview (JEP 532)**. Because non-LTS JDK 24 has reached the end of its regular update cycle, the JDK 24 examples are for learning and reproduction; when building new applications, choose a still-supported JDK and re-verify the preview status for your exact target version.

## 1. What problem does JEP 488 solve?

Before this preview, pattern matching in `instanceof`, `switch`, and `record` focused on reference types; primitive types were not uniformly supported. When converting an `int` to a `byte`, developers typically had to check the value range manually:

```java
int raw = 120;

if (raw >= Byte.MIN_VALUE && raw <= Byte.MAX_VALUE) {
    byte small = (byte) raw;
    System.out.println(small);
}
```

A standalone cast `(byte) raw` is **unsafe with respect to preserving value**: for example, `(byte) 130` produces `-126` instead of reporting an error. JEP 488 allows you to express checking and binding the value in a single step:

```java
int raw = 120;

if (raw instanceof byte small) {
    System.out.println(small);
}
```

**Meaning:** when the condition holds, the variable `small` is a `byte` value whose conversion **causes no loss of information**. If `raw = 130`, the `if` branch will not execute.

JEP 488 does not introduce new primitive types; it adds **value-testing contexts** and pattern matching rules. Representative capabilities include:

| Capability | Example | Benefit |
| --- | --- | --- |
| Primitive type pattern | `value instanceof byte b` | Checks representability and binds a variable of the target type |
| Type comparison with primitive | `value instanceof byte` | Checks exact conversion, **without creating a variable** |
| Record pattern with primitive | `point instanceof Point(byte x, byte y)` | Deconstructs and checks each component |
| Extended `switch` selector | `switch (longValue)`, `switch (flag)` | Branches on `long`, `float`, `double`, `boolean` |
| Pattern and `when` guard | `case byte b when b >= 0 ->` | Combines exact representability with a business condition |

The types `byte`, `short`, `char`, `int`, `long`, `float`, `double`, and `boolean` are all within the design scope. Conversions involving `boolean` follow the `boolean` type; there is no cast from `boolean` to `int` as in some other languages.

## 2. Decision rule: *exact testing conversion*

In JEP 488, `instanceof` with a primitive does not ask "does the object have class `byte`?". A primitive value **has no runtime class identity** like an object. It asks: **can the value be converted from the source type to the target type exactly?**

The check may use conversions such as primitive widening/narrowing, boxing/unboxing, and combinations permitted by a **testing context**. The mere existence of a Java cast is not enough for a pattern to match: **the converted value must correspond exactly to the original value** according to the specification rules.

| Source → target | Example value | Matches? | Explanation |
| --- | --- | --- | --- |
| `int` → `byte` | `127` | Yes | Within `[-128, 127]` |
| `int` → `byte` | `128` | No | Regular cast would change the value |
| `long` → `int` | `2_000_000_000L` | Yes | Exactly representable |
| `long` → `int` | `3_000_000_000L` | No | Exceeds `int` range |
| `int` → `double` | Any `int` value | Yes | Widening `int` → `double` is always exact |
| `int` → `float` | `16_777_216` | Yes | Exactly representable at this exponent |
| `int` → `float` | `16_777_217` | No | `float` cannot represent that integer |
| `double` → `int` | `42.0` | Yes | No fractional part, within target range |
| `double` → `int` | `42.5` | No | Cast would discard the fractional part |
| `double` → `int` | `Double.NaN` | No | NaN is not an integer that can be converted exactly |

Runtime check example:

```java
int counter = 16_777_217;

System.out.println(counter instanceof float);   // false
System.out.println(counter instanceof double);  // true
```

**Do not confuse "widening" with "lossless".** In Java, `int` → `float` is a widening primitive conversion, yet it can lose precision. In a testing context, the **specific** value determines the result. Conversely, some conversions are **unconditionally exact**: the compiler knows for sure that every source value converts exactly, such as `int` → `long`, `int` → `double`, and `float` → `double`.

### Why is this different from a traditional cast?

```java
int input = 130;

// Compiles; data is altered, no exception.
byte truncated = (byte) input;  // -126

// Evaluates to false, conversion branch does not run.
boolean safe = input instanceof byte;
```

`instanceof byte` only checks and returns a boolean. `instanceof byte b` both checks and provides the **pattern variable** `b` within the scope where the compiler proves the pattern has matched.

## 3. Runnable example: range checking without data truncation

Create **`PrimitivePatterns24.java`**:

```java
public class PrimitivePatterns24 {
    static void process(int input) {
        if (input instanceof byte small) {
            System.out.println(input + " -> valid byte: " + small);
        } else {
            System.out.println(input + " -> out of byte range");
        }
    }

    public static void main(String[] args) {
        process(127);
        process(128);
        process(-128);
        process(-129);
    }
}
```

On JDK 24 (preview):

```sh
javac --enable-preview --release 24 PrimitivePatterns24.java
java --enable-preview PrimitivePatterns24
```

Output:

```text
127 -> valid byte: 127
128 -> out of byte range
-128 -> valid byte: -128
-129 -> out of byte range
```

If you omit `--enable-preview` at the compile step on **JDK 24**, code using primitive patterns will not be accepted. If you compile classes that depend on preview features, running them on JDK 24 also requires `java --enable-preview`.

You should only rely on the variable `small` **inside the matched branch**. Outside that branch, the compiler does not guarantee that the pattern variable has a value.

## 4. `instanceof` and `record patterns` with primitive components

Record patterns have been a standard feature since Java 21 (**JEP 440**). What is **new in JEP 488** is that a component pattern can have a **primitive type different from the declared component type** and be matched using an exact testing conversion.

```java
public class ReadingDemo {
    record Reading(int channel, long timestamp) {}

    static void inspect(Reading r) {
        if (r instanceof Reading(byte channel, long time)) {
            System.out.println("Byte channel: " + channel + ", at " + time);
        } else {
            System.out.println("Channel ID out of byte range");
        }
    }

    public static void main(String[] args) {
        inspect(new Reading(42, 1000L));
        inspect(new Reading(300, 1001L));
    }
}
```

Similar compile/run commands:

```sh
javac --enable-preview --release 24 ReadingDemo.java
java --enable-preview ReadingDemo
```

Output:

```text
Byte channel: 42, at 1000
Channel ID out of byte range
```

A record pattern matches only when **the record matches and all component patterns match**. In the example, `channel` has declared type `int`, and the pattern `byte channel` checks the value 42/300; `long time` extracts the `long` value intact.

If you only need to extract values with their declared types, you can use:

```java
if (r instanceof Reading(var channel, var time)) {
    // channel is inferred as int, time as long.
    System.out.println(channel + ":" + time);
}
```

Distinction: **`var` does not automatically check whether `int` can be represented as `byte`**. When business rules require a narrower range, use the `byte` pattern and handle the non-matching branch.

## 5. Extended `switch` for `long`, `float`, `double`, `boolean`

JEP 488 extends the **selector types** of `switch`. Previously, the primitive types allowed directly as selectors were `byte`, `short`, `char`, and `int`; with this preview you can also select on `long`, `float`, `double`, and `boolean` (and their corresponding wrapper types).

### `long` and `boolean` example

```java
public class PrimitiveSwitchDemo {
    static String categorize(long amount) {
        return switch (amount) {
            case 0L -> "No transaction";
            case long n when n > 0L -> "Positive value: " + n;
            case long n -> "Negative value: " + n;
        };
    }

    static String permission(boolean allowed) {
        return switch (allowed) {
            case true -> "Allowed";
            case false -> "Denied";
        };
    }

    public static void main(String[] args) {
        System.out.println(categorize(50L));
        System.out.println(categorize(-1L));
        System.out.println(permission(true));
    }
}
```

On JDK 24:

```sh
javac --enable-preview --release 24 PrimitiveSwitchDemo.java
java --enable-preview PrimitiveSwitchDemo
```

Output:

```text
Positive value: 50
Negative value: -1
Allowed
```

Here `case long n` is an **unconditional** pattern covering all remaining `long` values. For `boolean`, the two cases `true`/`false` already cover every value, so an additional `default` is not required.

### `double` example with a guard

```java
static String describeScore(double score) {
    return switch (score) {
        case 0.0d -> "Equal to 0";
        case double d when d > 0.0d && d <= 10.0d -> "Within range 0–10";
        case double d -> "Out of range or special value";
    };
}
```

The final `case double d` matches all remaining `double` values, including cases that do not satisfy the guard. Writing a `switch` with floating-point requires **thorough testing of NaN, infinity, the sign of zero, and number representation**; do not assume decimal equivalence or `==` comparison in all cases.

**Case constants must be compatible with the selector:** for example, `switch(floatValue)` uses `case 1.0f`, whereas `case 1` may be rejected by the compiler because an `int` literal does not have the same type as a `float` selector under case constant rules. Do not rely on implicit conversions as in ordinary arithmetic expressions.

## 6. Exhaustiveness and case ordering (*dominance*)

Pattern rules in `switch` help detect missing or unreachable branches at compile time.

### Narrowing case needs a fallback

```java
static String classify(int value) {
    return switch (value) {
        case byte b -> "Within byte range: " + b;
        case int i -> "Outside byte range: " + i;
    };
}
```

The pattern `byte b` accepts only `int` values that convert to `byte` without losing data. The pattern `int i` matches all remaining `int` values, so the entire `switch` expression is **exhaustive**.

If you omit `case int i` without a `default`, the `switch` expression will produce an error because it **does not cover all `int` values**.

### Broad-before-narrow ordering can prevent compilation

```java
// WRONG example, used to illustrate a dominance error.
static String wrong(int value) {
    return switch (value) {
        case int i -> "All ints";
        case byte b -> "Never reached"; // dominated
    };
}
```

The compiler recognizes that `case int i` already covers every value matching `case byte b`. The fix is to place **narrower cases before broader ones**, or use guards if further branching is needed.

### `when` guard for business checks

```java
static String classifyPositiveByte(int value) {
    return switch (value) {
        case byte b when b >= 0 -> "Non-negative byte: " + b;
        case byte b -> "Negative byte: " + b;
        case int i -> "Not in byte range: " + i;
    };
}
```

The ordering above matters: the first guard considers only non-negative `byte` values; the second pattern handles negative `byte` values; the final pattern receives all remaining `int` values.

**Key difference:** `case byte b` checks **exact convertibility**; `when b >= 0` checks a **business condition after the pattern matches**. A guard is a `boolean` expression and does not make a primitive conversion safer.

### `switch` on `float` and exhaustiveness

```java
static String inspectFloat(float value) {
    return switch (value) {
        case int i -> "Exactly representable as int: " + i;
        case double d -> "Preserved exactly as double: " + d;
    };
}
```

Not every `float` converts exactly to `int`; however, **every `float` converts exactly to `double`**, so the second case suffices as a fallback. With only `case int i`, the `switch` expression is not exhaustive. This is an example of an **unconditionally exact conversion**: the compiler knows `float` → `double` is always safe without having to check individual values.

## 7. Distinguishing preview syntax from finalized features

JEP 488 **does not encompass** all of Java's pattern matching. Several related features were already standardized before Java 24, so **you do not need to enable preview just to use them**.

| Technique | Status |
| --- | --- |
| `instanceof String s` and type patterns with **reference types** | Standard feature since Java 16 (**JEP 394**) |
| `switch` patterns with reference types, e.g., `case String s ->` | Standard since Java 21 (**JEP 441**) |
| Record patterns with component types not needing new primitive testing rules | Standard since Java 21 (**JEP 440**) |
| `instanceof byte b`, primitive patterns, `long/float/double/boolean` selectors | **Preview in Java 24 (JEP 488)**, still **preview in Java 27 (JEP 532)** |
| Stream Gatherers (**JEP 485**) and Class-File API (**JEP 484**) | Final in Java 24, **not** part of JEP 488 |

Virtual threads, AOT Class Loading & Linking, and post-quantum cryptography are other JDK 24 capabilities; using them **does not automatically enable** primitive patterns. The status of each API or JVM mechanism must be checked separately.

## 8. Enabling preview for the right version when compiling, running, and testing

### Reproducing JDK 24 accurately

```sh
java --version
javac --version

javac --enable-preview --release 24 PrimitivePatterns24.java
java --enable-preview PrimitivePatterns24
```

Requirement: `java` and `javac` must actually be **JDK 24**. To see more detailed warnings:

```sh
javac --enable-preview --release 24 -Xlint:preview PrimitivePatterns24.java
```

To verify that this is a Java 24 preview feature, **intentionally** try compiling without enabling preview:

```sh
javac --release 24 PrimitivePatterns24.java
```

This command is expected to **fail to compile** when the code uses JEP 488. The `--release 24` flag only specifies the target version; it **does not enable preview**.

`.class` files containing Java 24 preview features are marked with class-file version **major 68, minor 65535**. These preview classes can only be run with **JDK 24 with preview enabled**; do not carry that preview bytecode directly over to JDK 25+.

### Recompiling on JDK 27 if researching the current preview version

According to Oracle Java 27, primitive patterns remain **JEP 532 (Fifth Preview)**. After setting the actual compiler and runtime to **JDK 27**, the configuration will be:

```sh
javac --enable-preview --release 27 PrimitivePatterns24.java
java --enable-preview PrimitivePatterns24
```

This is **recompiling from source**, not re-running classes already compiled under JDK 24. When switching versions, verify the specification and test results rather than assuming every preview iteration preserves identical behavior.

The command `javac --enable-preview --release 24` **cannot be used to tell a JDK 27 compiler to compile an older Java 24 preview**: preview is only allowed for the **compiler's own current release**. Conversely, JDK 24 does not support `--release 27`.

### Configuration across environments

| Execution environment | What to verify |
| --- | --- |
| IDE | Correct Project SDK/JDK version; preview language level; VM arguments `--enable-preview` |
| Maven/Gradle | Compiler **and** test-runner JVM options enabled; matching toolchain |
| CI | Pin JDK/vendor/build, print `java --version` and `javac --version`, run positive/negative tests |
| Running JAR | `java --enable-preview -jar app.jar` with the **same JDK release** |
| Container | Right base image/JDK version; `--enable-preview` present in the JVM entrypoint |
| Upgrade | Clean build from source on target JDK, test classes/APIs/semantics, confirm new JEP status |

For example: in Maven, configuring `maven.compiler.release=24` and `maven.compiler.enablePreview=true` handles the compiler side when the plugin supports it; the JVM running Surefire/Failsafe also needs `--enable-preview` if it loads preview classes. With Gradle, you normally must add `--enable-preview` to `JavaCompile` and `Test`/`JavaExec`. Do not just tweak editor settings while overlooking testing or runtime.

## 9. Avoiding numeric conversion bugs when handling real data

Primitive patterns are useful when transforming range-constrained data: small device IDs, binary protocol fields, decoders, statistical data, and records carrying numeric data. However, **patterns do not replace business domain validation**.

For example, the value 120 converts exactly to `byte`, yet may still be invalid if a device only permits channel IDs `0..63`:

```java
static boolean validChannel(int raw) {
    return raw instanceof byte b && b >= 0 && b <= 63;
}
```

This code checks both **type-conversion integrity** and **business constraints**. For float/double, you also need to test `NaN`, infinity values, very large/small numbers, and binary representation discrepancies.

When you must support a JDK **without primitive patterns** or do not want to depend on preview features, **standard and still-supported** mechanisms are the right choice:

```java
static boolean fitsByte(int raw) {
    return raw >= Byte.MIN_VALUE && raw <= Byte.MAX_VALUE;
}

static int checkedLongToInt(long raw) {
    return Math.toIntExact(raw); // ArithmeticException if outside int range
}
```

Do not replace exact checks with a bare cast; a primitive cast can lose data **without reporting an error**. `Math.toIntExact` checks the `long` → `int` conversion, though it is not a general-purpose replacement for every type pair (especially with `float/double`).

## 10. Recommended test matrix

At a minimum, include the following cases when using JEP 488 in a preview environment:

| Category | Test data | What to verify |
| --- | --- | --- |
| `byte` boundaries | `-129, -128, 127, 128` | Only `[-128,127]` matches `byte` |
| `int` boundaries from `long` | `Integer.MIN_VALUE`, `Integer.MAX_VALUE`, two out-of-range values | No wrap-around when using patterns |
| Float precision | `16_777_216`, `16_777_217` from `int` | Only the first value matches `float` |
| Floating-point to integer | `42.0, 42.5, NaN` | Only integral values within range match `int` |
| Special floats | `NaN`, `+Infinity`, `-Infinity`, `+0.0`, `-0.0` | Matching rules and formatted output follow the JDK spec |
| `switch` | Narrow/broad cases, true/false guards, both `boolean` values | Exhaustiveness/dominance, branch order |
| Preview flags | Omit flags at compile or run | Controlled failure on the target JDK |
| Migration | Recompile with JDK 27 when using primitive preview | Compare behavior, lint, warnings, and APIs |

For real projects, you also need to test untrusted data, conversion integrity, and the production JDK environment, rather than only observing terminal examples.

## 11. JEP roadmap and adoption choices through late 2026

| Version | JEP | Status |
| --- | --- | --- |
| **Java 23** | **JEP 455** | First Preview |
| **Java 24** | **JEP 488** | **Second Preview**, no significant changes from the first |
| **Java 25 LTS** | **JEP 507** | Third Preview |
| **Java 26** | **JEP 530** | Fourth Preview |
| **Java 27** | **JEP 532** | **Fifth Preview**, not yet final |

This table is a **status history of a feature**; it is not a reason to choose an unmaintained JDK branch. When stable development is required:

1. **Verify the need:** Do you truly need primitive pattern syntax, or can standard validation be used?
2. **Choose a release still receiving patches:** for example, JDK 25 LTS with a distribution that has an appropriate update policy.
3. **Accept preview risk deliberately:** document the JEP, version, JVM/compiler flags, and a plan to drop the preview dependency if the specification changes.
4. **Recompile when upgrading:** keep tests covering exact conversions, coverage, dominance, and special floating-point values.
5. **Do not assume preview APIs/syntax are immutable:** a later release may alter requirements or finalize differently from an earlier iteration.

**Technical conclusion:** JEP 488 makes working with primitives safer and expresses intent more clearly, especially when transforming numeric data. However, the usefulness of an idea **does not equal the stability of its syntax**. Deployment processes must distinguish Java SE standards from JDK-dependent previews, and avoid locking new systems onto JDK 24, which has ended regular maintenance.

## Official references

- [JEP 488 — Primitive Types in Patterns, instanceof, and switch (Second Preview)](https://openjdk.org/jeps/488) — goals and Java 24 scope.
- [Java SE 24 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/24/language/java-language-changes-release.html) — confirms **second preview** status, unchanged significantly from Java 23.
- [Java SE 24 — Primitive Types in Patterns, instanceof, and switch: Preview JLS](https://docs.oracle.com/en/java/javase/24/docs/specs/primitive-types-in-patterns-instanceof-switch-jls.html) — exact testing conversions, dominance, exhaustiveness, and `instanceof`.
- [Java SE 24 — Type Patterns](https://docs.oracle.com/en/java/javase/24/language/type-patterns.html) — primitive type patterns, e.g., `float`/`double`/`int`.
- [Java SE 24 — Record Patterns](https://docs.oracle.com/en/java/javase/24/language/record-patterns.html) — primitive component patterns.
- [Java SE 24 — Safe Casting with instanceof and switch](https://docs.oracle.com/en/java/javase/24/language/safe-casting-instanceof-and-switch.html) — comparing unsafe casts and exact tests.
- [Java SE 24 — Switch Expressions and Statements](https://docs.oracle.com/en/java/javase/24/language/switch-expressions-and-statements.html) — `long`/`float`/`double`/`boolean` selectors and case labels.
- [Java SE 24 — Preview Language and VM Features](https://docs.oracle.com/en/java/javase/24/language/preview-language-vm-features.html) — compiler/launcher flags to enable preview.
- [Java SE 27 — Java Language Changes Summary](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-summary.html) — JEP 507/530/532 and newer status.
- [Java SE 27 — Primitive Types in Patterns, instanceof, and switch](https://docs.oracle.com/en/java/javase/27/language/primitive-types-patterns-instanceof-switch.html) — confirms the feature remains in preview.
- [JEP 532 — Primitive Types in Patterns, instanceof, and switch (Fifth Preview)](https://openjdk.org/jeps/532) — update for Java 27.
- [Oracle — Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) — LTS/non-LTS lifecycle for choosing an updated JDK release.
