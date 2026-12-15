# Checking exact conversions with `instanceof` on primitive values

## 1. Goal and Java 24 context

In Java, casts such as `(byte) number` or `(int) amount` can convert a primitive value to another type **without reporting an error even when data is lost**. For instance, `(byte) 1000` yields `-24`; `(int) 12.75` yields `12`. Such conversions can silently corrupt data received from APIs, files, measurement systems, or binary protocols.

**Primitive Types in Patterns, `instanceof`, and `switch`** extends `instanceof` to ask whether a **specific value** can be converted to the target type **exactly**. There are two key forms:

```java
int quantity = 120;

boolean fits = quantity instanceof byte; // true: check only
if (quantity instanceof byte b) {         // true: check and bind variable byte b
    System.out.println(b);
}
```

In the `JAVA_VERSION_JAVA24` module, this feature belongs to JEP 488, **Second Preview** of Java 24. To keep this knowledge applicable as of **2026-11-29**, status must be distinguished by JDK release:

| Java version | JEP | Status |
| --- | --- | --- |
| Java 23 | [JEP 455](https://openjdk.org/jeps/455) | First Preview. |
| **Java 24** | **[JEP 488](https://openjdk.org/jeps/488)** | **Second Preview**; this is the lesson context. |
| Java 25 LTS | [JEP 507](https://openjdk.org/jeps/507) | Third Preview. **JDK 25 LTS does not mean every feature in it is final.** |
| Java 26 | [JEP 530](https://openjdk.org/jeps/530) | Fourth Preview; updated *unconditional exactness* rules and pattern precedence in `switch`. |
| **Java 27** | **[JEP 532](https://openjdk.org/jeps/532)** | **Fifth Preview**; **not yet a permanent Java SE feature**. |

Examples using `instanceof` on primitive values in this article require `--enable-preview` on the **exact JDK 24 or 27 version**. Do not use it by default in projects requiring Java 21/25 LTS whose policy disallows preview features. **Stream Gatherers** and the **Class-File API** became final in JDK 24, but that does **not** make primitive `instanceof` final.

After this lesson, you will be able to explain what *exact testing conversion* means, predict outcomes for integers, floating-point numbers, and special values, use type patterns safely, and write stable alternatives when production disallows preview features.

## 2. How does an exact testing conversion differ from a regular cast?

### 2.1. Casts can lose information

Java's primitive conversions fall into:

- **Widening primitive conversions**, e.g., `byte -> int`, `int -> long`, `int -> float`, `long -> double`. Most expand the representable range, yet **not every widening preserves every value exactly**.
- **Narrowing primitive conversions**, e.g., `int -> byte`, `double -> int`, `double -> float`. These can drop high bits, round, change sign, truncate fractional parts, overflow, or reduce precision.

```java
int first = 1000;
byte truncated = (byte) first;  // -24, loses both magnitude and sign

double price = 42.75;
int truncatedPrice = (int) price; // 42, loses fractional part

int big = 16_777_217;
float approximate = (float) big; // 16_777_216.0f, loses 1 unit
```

**Convertibility** (*cast allowed*) and **exact conversion** (*exact conversion*) are two different requirements. The extended `instanceof` checks the second requirement: **true when converting to the target type loses no value information and throws no exception during conversion testing**.

### 2.2. `instanceof T` is a check, not a cast

```java
int current = 127;

if (current instanceof byte) {
    byte safe = (byte) current; // only cast after the check succeeds
    System.out.println(safe);
}
```

The right-hand side `byte` is **a type**. The result of the entire expression is `boolean`. The variable `current` still has type `int`; `instanceof` **does not change the source variable's type**.

When using a **type pattern**, the JDK simultaneously checks and creates a variable of the target type, avoiding a redundant cast:

```java
int current = 127;

if (current instanceof byte safe) {
    System.out.println(safe); // safe has type byte
}
```

The variable `safe` can only be used in the scope where the compiler knows the pattern matched. When the check fails, no variable is bound. Both forms above are **preview for primitives** on Java 24/27; traditional `object instanceof SomeClass` and reference type patterns have been standard features previously.

### 2.3. Core evaluation rules

```mermaid
flowchart TD
    A[Source value v of type S] --> B{Does S have a testing conversion to T?}
    B -->|No| C[Compile-time error]
    B -->|Yes| D{Is converting value v exact?}
    D -->|Yes| E[instanceof T is true]
    D -->|No| F[instanceof T is false]
    E --> G{Using instanceof T variable?}
    G -->|Yes| H[Bind pattern variable of type T]
    G -->|No| I[Receive boolean only]
```

This check has a **static part** (the compiler determines whether the type pair supports a testing conversion) and a **dynamic part** (when needed, the JVM inspects *the held value*). Do not infer solely from type ranges when floats/doubles or `char` conversions are involved.

## 3. Integer checks: `int` to `byte`, `short`, `char`

Important limits:

| Type | Integer value range |
| --- | --- |
| `byte` | `-128` to `127` |
| `short` | `-32_768` to `32_767` |
| `char` | `0` to `65_535` (UTF-16 code unit, **not** all Unicode code points) |
| `int` | `-2_147_483_648` to `2_147_483_647` |
| `long` | `-9_223_372_036_854_775_808` to `9_223_372_036_854_775_807` |

Examples with `int`:

```java
int good = 127;
int tooLarge = 128;
int negative = -1;
int unicodeUnit = 65_535;

System.out.println(good instanceof byte);          // true
System.out.println(tooLarge instanceof byte);      // false
System.out.println(negative instanceof char);      // false
System.out.println(unicodeUnit instanceof char);   // true
System.out.println(65_536 instanceof char);        // false
```

Key point to remember: `short` and `char` are both 16-bit, but **`short` is signed and `char` is unsigned**. `(char) (-1)` yields `65535`, yet `-1 instanceof char` is `false` because the conversion loses the original sign/numeric meaning.

In business logic, this is a helpful guard before narrowing an `int` into an 8-bit or 16-bit field of a binary format. Checking via `instanceof byte b` avoids writing manual range-condition pairs, provided the environment allows preview.

## 4. Widening can still lose precision: `int -> float`, `long -> double`

A very common misconception is that "widening is always safe". In reality, `float` uses a **24-bit significand** and `double` uses a **53-bit significand**, so not every `int` and `long` can be represented exactly in the target floating-point type.

```java
int powerOfTwo = 16_777_216;       // 2^24
int next = 16_777_217;             // 2^24 + 1

System.out.println(powerOfTwo instanceof float); // true
System.out.println(next instanceof float);       // false

long precise = 9_007_199_254_740_992L; // 2^53
long imprecise = 9_007_199_254_740_993L;

System.out.println(precise instanceof double);   // true
System.out.println(imprecise instanceof double); // false
```

Numbers beyond these thresholds **can still** be represented exactly if their bit patterns fit. For example, `16_777_218` is representable as `float` even though `16_777_217` is not. Therefore, do not interpret `instanceof float` as checking whether an `int` falls inside **a fixed numeric interval**.

An illustrative table:

| Source value | Target type | `instanceof` | Reason |
| --- | --- | --- | --- |
| `100` (`int`) | `long` | `true` | Every `int` is exactly representable as `long`. |
| `16_777_216` (`int`) | `float` | `true` | Exact at the `2^24` boundary. |
| `16_777_217` (`int`) | `float` | `false` | `float` must round down to `16_777_216`. |
| `9_007_199_254_740_992L` | `double` | `true` | `2^53` is exactly representable. |
| `9_007_199_254_740_993L` | `double` | `false` | Cannot preserve the last unit. |
| `3.5f` | `double` | `true` | `float -> double` is an exact widening. |

There is no guarantee that "*approximate* representation is enough": `instanceof` returns `false` when rounding occurs, even if off by just one unit.

## 5. Floating-point to integer: fractional parts, limits, and special values

A `double` or `float` value converts exactly to `int` only if it represents **an integer within `int` range**, and does not fall into special information-losing cases:

```java
double a = 42.0;
double b = 42.5;
double over = 2_147_483_648.0;

System.out.println(a instanceof int);    // true
System.out.println(b instanceof int);    // false (loses fractional part)
System.out.println(over instanceof int); // false (outside int range)
```

**Three cases to test separately** when converting from floating-point to integer:

```java
double negativeZero = -0.0;
double nan = Double.NaN;
double infinity = Double.POSITIVE_INFINITY;

System.out.println(negativeZero instanceof int); // false
System.out.println(nan instanceof int);          // false
System.out.println(infinity instanceof int);     // false
System.out.println(0.0 instanceof int);          // true
```

- `-0.0` and `+0.0` compare equal under `==`, yet converting `-0.0` to an integer type **loses the sign of zero**; exactness testing therefore returns `false`.
- `NaN` does not represent an integer value; an ordinary cast produces `0`, but `instanceof int` does **not** accept it.
- `+Infinity`/`-Infinity` do not lie within `int` or `long` range; ordinary integer casts saturate to extreme bounds, while `instanceof` returns `false`.

**For conversions between two floating-point types**, the specification treats converting `+0.0`, `-0.0`, `NaN`, and infinities as exact under exact testing conversion semantics:

```java
System.out.println(Double.NaN instanceof float);              // true
System.out.println(Double.POSITIVE_INFINITY instanceof float);// true
System.out.println(-0.0d instanceof float);                   // true
System.out.println(0.1d instanceof float);                    // false
System.out.println(0.5d instanceof float);                    // true
```

Do not equate **exactness per the conversion specification** with bit-for-bit equality of all NaN payloads; Java explicitly defines these special cases.

## 6. Runnable example: `PrimitiveExactnessDemo.java`

The following example combines both target-type checks and pattern variable usage, printing comparable results:

```java
public class PrimitiveExactnessDemo {
    static void printByteIfExact(int value) {
        if (value instanceof byte narrowed) {
            System.out.println(value + " -> byte: " + narrowed);
        } else {
            System.out.println(value + " -> byte: not exact");
        }
    }

    static void printIntIfExact(double value) {
        if (value instanceof int whole) {
            System.out.println(value + " -> int: " + whole);
        } else {
            System.out.println(value + " -> int: not exact");
        }
    }

    public static void main(String[] args) {
        printByteIfExact(127);
        printByteIfExact(128);
        printByteIfExact(-129);

        printIntIfExact(42.0);
        printIntIfExact(42.5);
        printIntIfExact(-0.0);
        printIntIfExact(Double.NaN);

        int nearLimit = 16_777_217;
        long nearLongLimit = 9_007_199_254_740_993L;
        System.out.println("int -> float exact: "
                + (nearLimit instanceof float));
        System.out.println("long -> double exact: "
                + (nearLongLimit instanceof double));
    }
}
```

Expected output:

```text
127 -> byte: 127
128 -> byte: not exact
-129 -> byte: not exact
42.0 -> int: 42
42.5 -> int: not exact
-0.0 -> int: not exact
NaN -> int: not exact
int -> float exact: false
long -> double exact: false
```

No `ClassCastException` is thrown merely because an `int` value does not match `byte`: the `else` branch executes instead. With `instanceof byte narrowed`, the compiler allows accessing `narrowed` only in the branch where the pattern matched; this reduces the risk of using an invalid conversion result.

## 7. Compiling and running with the preview mechanism

**On JDK 24**, put JDK 24 in your `PATH`/toolchain:

```bash
javac --enable-preview --release 24 PrimitiveExactnessDemo.java
java --enable-preview PrimitiveExactnessDemo
```

**On JDK 27**, the syntax remains in preview and must be recompiled **using JDK 27**:

```bash
javac --enable-preview --release 27 PrimitiveExactnessDemo.java
java --enable-preview PrimitiveExactnessDemo
```

Check the actual version:

```bash
java -version
javac -version
```

Important practical rules:

1. `--enable-preview` must be present at **both compile time and run time** for code/classes using primitive `instanceof`.
2. When compiling preview features with `javac`, `--release` (or `--source`) must specify the **compiler's own current version**. For example, do **not** use JDK 27's `javac` with `--enable-preview --release 24`.
3. Bytecode using preview features is tied to a **special class-file version**; do not move JDK 24 classes directly to JDK 25/27. When upgrading, **recompile on the target JDK** and check for source errors.
4. Maven, Gradle, IDEs, and test runners must enable preview consistently for **compile**, **unit/integration tests**, and **runtime**. Enabling the flag in `javac` while forgetting the test JVM can cause `UnsupportedClassVersionError` or preview errors at runtime.
5. `--enable-preview` enables **preview features present in the target JDK**; it does not turn every JDK into Java 27 and does not make Java 21 understand this syntax.

A common error when running without the flag is a message like `UnsupportedClassVersionError: Preview features are not enabled`. Check **which Java launcher is actually executing**, as terminals, IDEs, containers, and CI machines may use different JDKs.

## 8. Why is a "cast and cast back" check insufficient?

A seemingly reasonable hand-written check is:

```java
int x = Integer.MAX_VALUE;
boolean roundTrip = ((int) ((float) x)) == x;
System.out.println(roundTrip);      // true — wrong conclusion!
System.out.println(x instanceof float); // false — right conclusion
```

Reason: `int -> float` rounds `2_147_483_647` to `2_147_483_648.0f`; converting `float -> int` then **saturates** back to `Integer.MAX_VALUE`. Two errors can cancel out when compared to the original value, making `roundTrip` return `true` even though the first step was **inexact**.

Specification [JLS 5.7.1](https://docs.oracle.com/en/java/javase/27/docs/specs/primitive-types-in-patterns-instanceof-switch-jls.html) uses the concept of an **exactly promoted type**: promoting both the source value and the converted result to a domain where they can be compared **without introducing new information loss**. For instance, when checking `int -> float`, comparison uses `double`; when checking `long -> float/double`, an exact domain like `BigDecimal` is used in the specification.

This explains why `instanceof` helps reduce bugs at data boundaries. Do not replace it with a generic round-trip cast and assume the result is always right.

## 9. Use cases and avoiding preview dependencies in production

In a telemetry processing system, measurement messages may arrive in wide types (`int`, `long`, `double`) and then need to be packed into protocols with 8/16/32-bit fields. Exact checking is useful when converting a **sensor index** to `byte`, a **UTF-16 code unit** to `char`, a **large value** to `double`, or a **floating-point measurement** to a smaller integral unit.

Example when production already permits preview on **JDK 27**:

```java
static byte narrowToByte(int value) {
    if (value instanceof byte exact) {
        return exact;
    }
    throw new IllegalArgumentException("value is outside byte range: " + value);
}
```

Currently, however, the feature is still in preview. If you need a guaranteed stable API on **JDK 21/25 LTS**, use long-standardized checks. For `int -> byte`, a range check suffices:

```java
static byte narrowToByteStable(int value) {
    if (value < Byte.MIN_VALUE || value > Byte.MAX_VALUE) {
        throw new IllegalArgumentException("value is outside byte range: " + value);
    }
    return (byte) value;
}
```

For `double -> int`, a preview-free alternative must check **finiteness**, **fractional part**, **bounds**, and **-0.0**:

```java
import java.util.OptionalInt;

public final class StableConversion {
    public static OptionalInt toIntExactly(double value) {
        if (!Double.isFinite(value)
                || Double.doubleToRawLongBits(value)
                   == Double.doubleToRawLongBits(-0.0d)
                || value < Integer.MIN_VALUE
                || value > Integer.MAX_VALUE
                || Math.rint(value) != value) {
            return OptionalInt.empty();
        }
        return OptionalInt.of((int) value);
    }
}
```

`OptionalInt.empty()` indicates a value that cannot be converted exactly; calling code decides whether to fail, log, or keep the wider type. **Do not rely on `(int) value == value` alone** to conclude safety: you must account for `NaN`, infinities, `-0.0`, and Java casting behavior.

For `int -> float`, a stable check matching the representation domain can be written as:

```java
static boolean fitsFloatExactly(int value) {
    return (double) value == (double) ((float) value);
}
```

Here `int -> double` and `float -> double` are exact conversions for all respective values, so the `double` comparison detects rounding during the `int -> float` step. This is a **solution specific to that type pair**, not a pattern to apply blindly to every numeric pair.

### Rules for choosing a solution

| Need | Appropriate approach |
| --- | --- |
| Learning JEP 488 in a JDK 24 environment, demoing JEP 532 on JDK 27 | Use `instanceof byte`, `instanceof int n` with `--enable-preview`, tested on the exact JDK. |
| General-purpose library targeting Java 21/25 without accepting preview | Use range checks, `Double.isFinite`, `Math.rint`, or type-pair-specific conversion helpers. |
| Converting business numeric data with strict precision requirements | Define units, rounding policy, numeric domain, and overflow handling clearly; for currency consider `BigDecimal` and avoid implicit `double`. |
| Migrating JDK 24 to JDK 27 | Review JEP changes, rebuild, enable preview for the right version, test boundaries and CI pipelines. |
| Avoiding unfinalized syntax in public APIs | Keep conversion logic inside private helper classes and expose standard type contracts with clear rejection behavior. |

## 10. Common misconceptions and edge cases to test

| Misconception/mistake | Correct fact |
| --- | --- |
| "With Java 24 out, primitive `instanceof` is standard." | Java 24 is the **second preview**; JDK 27 is still the fifth preview. |
| "Widening is guaranteed to always be exact." | `int -> float` or `long -> double` can round values. |
| "`instanceof byte` turns an `int` variable into a `byte`." | It only returns a boolean; only `instanceof byte b` binds a pattern variable of type `byte`. |
| "Using `(T) value` without an error means the conversion is safe." | Primitive casts can lose information silently. |
| "Casting to T, casting back to S, and comparing is enough." | Can fail due to saturation, rounding, or wrap-around; e.g., `Integer.MAX_VALUE`. |
| "`-0.0` is the integer 0 under exactness." | `-0.0 instanceof int` returns `false` due to losing the sign of zero. |
| "`NaN` cannot convert exactly to any type." | `NaN` to another floating-point type is considered exact under special rules; to an integer type it is inexact. |
| "Adding `--enable-preview` on any JDK makes it run." | Requires a JDK that has the feature and matching class-file version; Java 21 does not support this syntax. |
| "Java 25 is LTS so primitive `instanceof` is final." | LTS of the **runtime** does not dictate the status of **individual JEPs**; JDK 25 is still third preview. |

When testing a conversion function where precision matters, at a minimum check:

1. **Bounds**: `Byte.MIN_VALUE`, `Byte.MAX_VALUE`, `Integer.MIN_VALUE`, `Integer.MAX_VALUE`, and just below/above thresholds.
2. **Floating-point precision**: `2^24`, `2^24+1`, `2^53`, `2^53+1`, `0.1`, `0.5`.
3. **Unsigned values**: `char` with negative inputs, `65535`, `65536`.
4. **Special values**: `+0.0`, `-0.0`, `NaN`, `+Infinity`, `-Infinity`.
5. **Environment**: compiler and runtime JDKs, test runner preview flags, supported preview rounds in the target JDK.

### Practice exercises

1. Write a method returning `Optional<Byte>` or `OptionalInt` from `int` using `instanceof byte b`, and write a stable version using `Byte.MIN_VALUE/MAX_VALUE`. Compare with `-129`, `-128`, `127`, `128`.
2. Predict the results of `16_777_216 instanceof float`, `16_777_217 instanceof float`, `16_777_218 instanceof float`; run and explain using significand bit counts.
3. Write tests for `double -> int` with `12.0`, `12.5`, `-0.0`, `Double.NaN`, and `Double.POSITIVE_INFINITY`.
4. Compare the round-trip check against `instanceof float` on `Integer.MAX_VALUE`. Explain why one comparison returns `true` while exactness checking returns `false`.
5. Compile the examples on JDK 24 and JDK 27 with the proper preview flags; note the JEP version differences, and do not run preview bytecode from the older release directly on the newer JDK.

## 11. Official documentation

- [OpenJDK JEP 488 — Primitive Types in Patterns, `instanceof`, and `switch` (Second Preview)](https://openjdk.org/jeps/488): status and purpose of the feature in Java 24.
- [Oracle JDK 24 — JLS Preview: Primitive types in patterns, `instanceof`, and `switch`](https://docs.oracle.com/en/java/javase/24/docs/specs/primitive-types-in-patterns-instanceof-switch-jls.html): formal definitions of **testing contexts**, **exact testing conversions**, `-0.0` and special values, and pattern rules.
- [Oracle JDK 25 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html): JEP 507, third preview status.
- [Oracle JDK 26 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/26/language/java-language-changes-release.html): JEP 530, updates to unconditional exactness and switch dominance.
- [Oracle JDK 27 — Primitive Types in Patterns, `instanceof`, and `switch`](https://docs.oracle.com/en/java/javase/27/language/primitive-types-patterns-instanceof-switch.html): confirms the feature **remains preview**, JEP 532.
- [Oracle JDK 27 — Safe Casting with `instanceof` and `switch`](https://docs.oracle.com/en/java/javase/27/language/safe-casting-instanceof-switch.html): examples of checking before narrowing types.
- [Oracle JDK 27 — JLS Preview (Fifth Preview)](https://docs.oracle.com/javase/specs/jls/se27/preview/specs/primitive-types-in-patterns-instanceof-switch-jls.html): latest target version details, exactness checks.
- [Oracle JDK 27 — Preview Language and VM Features](https://docs.oracle.com/en/java/javase/27/language/preview-language-vm-features.html): how to compile and run with `--enable-preview`.

**Key takeaway:** `instanceof` with primitive types is an **exact conversion check based on the actual value**, not just checking whether a cast is syntactically legal. It catches range loss, precision loss, zero-sign loss, and floating-point edge cases. However, **through Java 27 it remains a preview feature**; choose the right flags and JDK version when learning, while stable applications should use conversion helpers with explicit contracts until the feature is standardized.
