# Building a numeric data classifier with primitive patterns

> **Chapter:** Primitive Patterns — **JAVA_VERSION_JAVA24**. This hands-on lesson builds a numeric classifier based on whether a value converts exactly to `byte`, `short`, `int`, and `long`, combining `instanceof`, `switch`, and `when` conditions. It serves as a concrete case for evaluating language features when upgrading JDKs, alongside other Java 24 topics such as Stream Gatherers, the Class-File API, virtual threads, AOT, and post-quantum cryptography.

**Status note as of November 2026:** Primitive types in patterns, `instanceof`, and `switch` remains a **preview feature**, even in Java 27. It did not become a standard feature in Java 25 like some other Java 24 features. This lesson uses examples conceptually compatible across preview rounds, lists the run flags for each version, and provides a stable Java syntax alternative for systems without preview enabled.

## 1. Goal and real-world scenario

Suppose you receive telemetry measurements, calculation results, or values parsed from files. You need to answer two distinct questions:

1. **What is the smallest integer type that can store an integer value without data loss?** For instance, `127` fits in `byte`, while `128` needs at least `short`; `2_147_483_648L` needs `long`.
2. **Is a floating-point value an integer exactly representable by some integer type?** For instance, `8.0d` can be represented as `byte`, whereas `8.5d` is not an integer; `NaN` and infinities require separate handling.

Primitive patterns express both questions as **information-preserving conversion checks**, without casting first and hoping the result remains accurate.

**Learning outcomes:** After this lesson, you will distinguish an expression's storage type from its representable value range, understand `instanceof` checks with pattern variables, write `switch` with `when` in the right order, handle special `double` cases, test boundaries, and choose between preview code and stable Java code.

## 2. Distinguishing patterns from ordinary casts

In traditional Java, you might write:

~~~java
long value = 128L;
byte narrowed = (byte) value;
System.out.println(narrowed); // -128: information lost
~~~

The original value `128` exceeds the `byte` range (`-128` to `127`). The `(byte)` cast still executes yet loses data. To check safely before casting, you can write:

~~~java
long value = 128L;

if (value >= Byte.MIN_VALUE && value <= Byte.MAX_VALUE) {
    byte narrowed = (byte) value;
    System.out.println(narrowed);
} else {
    System.out.println("Does not fit in byte");
}
~~~

With primitive patterns, checking and variable binding happen together:

~~~java
long value = 128L;

if (value instanceof byte b) {
    System.out.println("Fits in byte: " + b);
} else {
    System.out.println("Does not fit in byte");
}
~~~

The third snippet **compiles only with preview enabled** on JDK 24–27. `value instanceof byte b` asks whether the `long` value can convert to `byte` **exactly**; if so, it declares pattern variable `b` holding the converted value. With `128L`, the test evaluates to false and the `else` branch runs.

| Syntax | Meaning |
|---|---|
| `(byte) value` | Cast; can truncate data, does not report out-of-range values. |
| `value instanceof byte` | Checks whether safe conversion to `byte` is possible; does not create a `byte` variable. |
| `value instanceof byte b` | Checks and declares pattern variable `b` if matched. |
| `case byte b -> ...` | In `switch`, tests pattern `byte b` to select the branch. |
| `case byte b when b < 0 -> ...` | Selects the branch only when the pattern matches **and** the guard condition holds. |

**Common pitfall:** `instanceof byte` in this example **does not ask whether the original variable was declared as `byte`**. The variable remains `long`; the question is whether its **specific value** can be represented accurately in `byte`. <u>This concept is called *testing conversion* and *exactness*</u> in the Java specification.

## 3. Preparing the environment for the right version

Check both compiler and runtime:

~~~shell
java --version
javac --version
~~~

| JDK | JEP and status | How to compile code using primitive patterns | How to run compiled classes |
|---|---|---|---|
| **24** | JEP 488 — **Second Preview** | `javac --enable-preview --release 24 NumericClassifier.java` | `java --enable-preview NumericClassifier` |
| **25** | JEP 507 — **Third Preview** | `javac --enable-preview --release 25 NumericClassifier.java` | `java --enable-preview NumericClassifier` |
| **26** | JEP 530 — **Fourth Preview** | `javac --enable-preview --release 26 NumericClassifier.java` | `java --enable-preview NumericClassifier` |
| **27** | JEP 532 — **Fifth Preview** | `javac --enable-preview --release 27 NumericClassifier.java` | `java --enable-preview NumericClassifier` |

These are the milestones published by Oracle as of writing. Java 26 adjusted some rules on *unconditionally exact conversions* and *dominance* checking, while Java 27 continues the preview with no significant new semantic changes per the preview spec. Because preview designs can still change, **re-test when changing JDKs** rather than assuming old pattern code stays forever compatible.

You can run the source file directly without emitting `.class` files next to the source:

~~~shell
# Run on JDK 24 itself
java --enable-preview --source 24 NumericClassifier.java
~~~

~~~shell
# Example if running JDK 27
java --enable-preview --source 27 NumericClassifier.java
~~~

The `--enable-preview` option must appear during **both compiling and launching classes that use preview features**. The `--release` or `--source` argument must match the **currently active JDK version** when enabling preview; you cannot use JDK 27's compiler with `--enable-preview --release 24` to run Java 24's exact preview. If you only have JDK 21 LTS or a release without primitive patterns, use the stable alternative in section 9.

## 4. Designing the classifier by representability

The classifier has **two separate entry points**:

- `classify(long value)`: knowing the data is a 64-bit integer, finds the **smallest** integer type able to hold the value.
- `classify(double value)`: checks which integer type can exactly represent an **existing** floating-point value; otherwise classifies special cases.

Integer type ranges:

| Type | Bit width | Range |
|---|---:|---|
| `byte` | 8 | `-128` to `127` |
| `short` | 16 | `-32,768` to `32,767` |
| `int` | 32 | `-2,147,483,648` to `2,147,483,647` |
| `long` | 64 | `-9,223,372,036,854,775,808` to `9,223,372,036,854,775,807` |

We test from the **narrowest** type to the **widest**. This is essential: a small value like `12` fits multiple types; placing `case long l` first would allow that broad branch to catch every `long` value and prevent later branches from **ever being selected**, causing the compiler to report a *dominated case label* error.

~~~mermaid
flowchart TD
    A["long/double value"] --> B{"Special value?<br/>(double only)"}
    B -->|"NaN / ±Infinity / -0.0"| X["Classify separately"]
    B -->|"No"| C{"Exact conversion<br/>to byte?"}
    C -->|"Yes"| D["byte group"]
    C -->|"No"| E{"Exact conversion<br/>to short?"}
    E -->|"Yes"| F["short group"]
    E -->|"No"| G{"Exact conversion<br/>to int?"}
    G -->|"Yes"| H["int group"]
    G -->|"No"| I{"Exact conversion<br/>to long?"}
    I -->|"Yes"| J["long group"]
    I -->|"No"| K["Keep double:<br/>fractional or outside long"]
~~~

**Nature of the algorithm:** We are **grouping by lossless convertibility**, not guessing the original type of data from a file. `8L`, `8.0d`, and an expression of type `byte` can all be placed into the "fits `byte`" group, even though their origins and compile-time types differ.

## 5. Complete implementation: NumericClassifier.java

Create **`NumericClassifier.java`** below. The methods use a named class and standard `public static void main(String[] args)`; **only the primitive patterns in `instanceof`/`switch` are preview**.

~~~java
public class NumericClassifier {

    // Group integer by the smallest type able to hold the value without data loss.
    static String classify(long value) {
        return switch (value) {
            case byte b when b < 0 -> "negative byte: " + b;
            case byte b -> "non-negative byte: " + b;
            case short s -> "short: " + s;
            case int i -> "int: " + i;
            case long l -> "long: " + l;
        };
    }

    // Group existing double values by exact conversion.
    static String classify(double value) {
        return switch (value) {
            case double d when Double.isNaN(d) ->
                    "NaN";
            case double d when Double.isInfinite(d) ->
                    d > 0 ? "+Infinity" : "-Infinity";
            case double d when Double.doubleToRawLongBits(d)
                    == Long.MIN_VALUE ->
                    "negative zero (-0.0)";

            case byte b when b < 0 -> "negative byte: " + b;
            case byte b -> "non-negative byte: " + b;
            case short s -> "short: " + s;
            case int i -> "int: " + i;
            case long l -> "long: " + l;

            case double d -> "does not fit integer type: " + d;
        };
    }

    public static void main(String[] args) {
        long[] integers = {
            -129L, -128L, -1L, 0L, 127L, 128L,
            32_767L, 32_768L, 2_147_483_647L, 2_147_483_648L
        };

        System.out.println("=== long values ===");
        for (long value : integers) {
            System.out.println(value + " => " + classify(value));
        }

        double[] decimals = {
            8.0d, 8.5d, -0.0d, Double.NaN,
            Double.POSITIVE_INFINITY, 1.0e20d
        };

        System.out.println("=== double values ===");
        for (double value : decimals) {
            System.out.println(value + " => " + classify(value));
        }
    }
}
~~~

### Why does the program have two `classify` methods?

In Java, **overloading** resolves signatures by parameter type:

- `classify(128L)` selects `classify(long)`, handling all 64-bit integer values without converting to `double`.
- `classify(8.5d)` selects `classify(double)`; `double` can represent fractional parts and special values `NaN` and `Infinity`.

If you forced every `long` to `double` before classifying, large integers (e.g., greater than `2^53`) could be rounded right at the input step. This design deliberately **preserves the input type** of each group to avoid losing data before primitive patterns get a chance to check.

### Output to observe

| Input value | Selected branch | Reason |
|---|---|---|
| `-129L` | `short` | Does not fit `byte`; fits `short`. |
| `-128L` | `byte b when b < 0` | Fits `byte` and negative. |
| `0L` | `byte b` | Fits `byte`, non-negative. |
| `127L` | `byte b` | Upper bound of `byte`. |
| `128L` | `short s` | Exceeds upper bound of `byte`. |
| `32_768L` | `int i` | Exceeds `short`. |
| `2_147_483_648L` | `long l` | Exceeds `int`. |
| `8.0d` | `byte b` | `8.0` converts exactly to integer `8`. |
| `8.5d` | Final `double d` | Fractional part cannot convert exactly to integer types. |
| `-0.0d` | `double d` with bit-check guard | Preserves the sign of floating-point negative zero. |
| `Double.NaN` | `double d when Double.isNaN(d)` | `NaN` is not a finite numeric value. |
| `Double.POSITIVE_INFINITY` | `double d when Double.isInfinite(d)` | Infinity does not convert exactly to an integer type. |
| `1.0e20d` | Final `double d` | Exceeds `long` range. |

**Meaning of the result:** The program classifies the *current input value*; it does not store separate bytecode per group and does not automatically "shrink" the original variable in memory. The variable `value` still has declared type `long` or `double`. Only pattern variable `b`, `s`, `i`, or `l` has the narrowed type inside the selected branch.

## 6. Analyzing primitive patterns and case ordering

Consider:

~~~java
return switch (value) {
    case byte b when b < 0 -> "negative byte";
    case byte b -> "non-negative byte";
    case short s -> "short";
    case int i -> "int";
    case long l -> "long";
};
~~~

With `long value = 125L`:

1. `case byte b when b < 0`: converts to `byte` exactly, yet the guard is **false**, so evaluation moves to the next branch.
2. `case byte b`: converts exactly, this branch matches, and the `switch` completes.
3. `short`/`int`/`long` are never evaluated.

With `long value = 128L`, neither `byte` branch matches; `case short s` takes the value. With `Long.MAX_VALUE`, only `case long l` matches.

**Dominance rule:** A broader unguarded branch placed earlier can shadow a narrower branch later:

~~~java
// WRONG: intentional example that does not compile
static String wrong(long value) {
    return switch (value) {
        case long l -> "long";
        case byte b -> "byte"; // branch dominated by case long
    };
}
~~~

The compiler catches the error instead of leaving dead code. A guard like `when b < 0` makes the matched value set **narrower**; therefore an unguarded `case byte b` can be placed right after it.

### Why not put `case double d` first?

For a `double` selector, `case double d` can match every `double` value, so it would shadow all remaining branches if placed **unguarded** at the top. We use it at the top only with `when` to detect `NaN`, infinities, and `-0.0`; the **unguarded** `case double d` is placed last to ensure the `switch` covers every value.

Ordering from **special cases** → **narrow integer types** → **wide integer types** → **double fallback** keeps the code easy to verify and minimizes dominance errors across preview iterations.

## 7. Exactness: safe conversion with double

Just because Java allows writing `doubleValue instanceof int i` does **not** mean every `double` converts safely to `int`.

~~~java
double a = 42.0d;
double b = 42.5d;
double c = 1.0e20d;

System.out.println(a instanceof int); // true
System.out.println(b instanceof int); // false
System.out.println(c instanceof int); // false

if (a instanceof int i) {
    System.out.println("Integer value: " + i);
}
~~~

In a testing context, Java considers a conversion **exact** for a specific value when no information is lost. When the pattern matches, variable `i` is created with type `int` and the safely converted value.

By contrast, manual casting can still lose data:

~~~java
System.out.println((int) 42.5d);  // 42: loses fractional part
System.out.println((int) 1.0e20d); // 2147483647: saturates at int max
~~~

Do not use cast results to infer that the original data genuinely fit the target type.

### Value-dependent exactness vs. unconditional exactness

- **Value-dependent exactness:** `long -> byte` is safe only when the value lies within `byte` range; `double -> int` applies only to values convertible without loss.
- **Unconditionally exact:** conversions guaranteed to preserve every value of the source type, such as `byte -> short`, `int -> long`, and `float -> double`. A corresponding pattern can serve as a catch-all branch for all source values.
- *Unconditionally exact* and *dominance* rules were refined in the Java 26 preview. When comparing multiple JDKs, run each JDK's compiler rather than relying solely on intuition about type ordering.

### `NaN`, infinity, and signed zero

`Double.NaN`, `Double.POSITIVE_INFINITY`, and `Double.NEGATIVE_INFINITY` are not finite integers. Java has both `+0.0d` and `-0.0d`; `-0.0d == 0.0d` evaluates to `true`, so comparing with `0` alone is insufficient if the application must distinguish signs.

In the program, `Double.doubleToRawLongBits(d) == Long.MIN_VALUE` accurately detects the IEEE 754 bit pattern of `-0.0d`. This detail is valuable in numeric computing, though not required by every classifier. If your inputs do not need to distinguish the two zeros, you can simplify this rule, provided you **state** the conversion policy explicitly.

For financial or decimal pricing data, use `BigDecimal` and comparisons/checks aligned with business precision. `double` is a binary floating-point format and can round values upon parsing, **before** the classifier ever runs.

## 8. Combining record patterns with primitive patterns

When numeric data is paired with a sensor name, you can model it with a `record`:

~~~java
record Sample(String source, double value) {}

public class SampleClassifier {
    static String category(Object item) {
        return switch (item) {
            case Sample(String name, double v) when Double.isNaN(v) ->
                    name + ": no numeric value";
            case Sample(String name, double v) when v < 0 ->
                    name + ": negative";
            case Sample(String name, double v) when v >= 0 ->
                    name + ": non-negative";
            default -> "Unsupported data";
        };
    }

    public static void main(String[] args) {
        System.out.println(category(new Sample("A", 9.5d)));
        System.out.println(category(new Sample("B", Double.NaN)));
    }
}
~~~

Output:

~~~text
A: non-negative
B: no numeric value
~~~

`Sample(String name, double v)` is a **record pattern**; `double v` is a primitive type pattern used inside a nested pattern. Guards classify only after the record pattern matches. In the Java 24 preview, primitive patterns are permitted inside **record patterns**, in addition to `instanceof` and `switch`. When running this file, you must also enable preview for the exact JDK as shown in section 3.

**Especially important:** If code frequently handles many data types and records, clearly separate **source types** (e.g., `Sample`, `Integer`, `Double`) from **value categories** (negative, non-negative, within `byte` range, etc.) to avoid mixing the two classifications.

## 9. Stable alternative: classifying `long` without preview

For systems deployed on a stable JDK where enabling preview is undesirable, traditional range checking remains very clear:

~~~java
public class StableNumericClassifier {
    static String classify(long value) {
        if (value >= Byte.MIN_VALUE && value <= Byte.MAX_VALUE) {
            return "byte: " + value;
        }
        if (value >= Short.MIN_VALUE && value <= Short.MAX_VALUE) {
            return "short: " + value;
        }
        if (value >= Integer.MIN_VALUE && value <= Integer.MAX_VALUE) {
            return "int: " + value;
        }
        return "long: " + value;
    }

    public static void main(String[] args) {
        System.out.println(classify(127L));
        System.out.println(classify(128L));
        System.out.println(classify(2_147_483_648L));
    }
}
~~~

Compile and run without `--enable-preview`:

~~~shell
javac StableNumericClassifier.java
java StableNumericClassifier
~~~

Output:

~~~text
byte: 127
short: 128
long: 2147483648
~~~

This approach is well suited for integer classification in production, remains compatible with older JDKs, and does not change while primitive patterns are in preview. When classifying `double` accurately, add checks for `Double.isFinite`, fractional parts, target bounds, and edge cases; avoid naive checks like `(int) d == d` that overlook `NaN`, infinities, bounds, and `-0.0` semantics.

**Choosing an approach:** Use primitive patterns when exploring the feature, writing code that explicitly expresses *testing conversions*, or when a project **accepts preview on a specific JDK** with version-pinned tests. For public libraries, multi-JDK systems, or long-lived runtimes, use standardized syntax and avoid preview bytecode dependencies.

## 10. Testing the classifier: boundary values must be included

This problem is more prone to bugs at **type boundaries** than on random values. At a minimum, test:

| Group to test | Suggested value set | Expected |
|---|---|---|
| `byte` bounds | `-129`, `-128`, `127`, `128` | `short`, `byte`, `byte`, `short` |
| `short` bounds | `-32_769`, `-32_768`, `32_767`, `32_768` | `int`, `short`, `short`, `int` |
| `int` bounds | `-2_147_483_649L`, `-2_147_483_648L`, `2_147_483_647L`, `2_147_483_648L` | `long`, `int`, `int`, `long` |
| Fractional numbers | `8.0d`, `8.5d`, `-8.5d` | Integral values fit `byte`, others stay `double` |
| Sign of zero | `0.0d`, `-0.0d` | Distinguish if required by business logic |
| Special values | `Double.NaN`, `Double.POSITIVE_INFINITY`, `Double.NEGATIVE_INFINITY` | Dedicated branches |
| Large numbers | `1.0e20d`, `Long.MAX_VALUE` (keep `long` type) | No incorrect `double -> long` cast; full `long` value |

Additional verification techniques:

- Compare `long` classification using primitive patterns against the stable `MIN_VALUE`/`MAX_VALUE` version across many inputs.
- Compile the same file on **JDK 24, 25, 26, and 27 themselves** with their respective preview flags when comparing spec changes.
- Add `Double.doubleToRawLongBits` checks if outputs or business rules must distinguish `+0.0` and `-0.0`.
- If numeric inputs arrive as user-supplied strings, test `NumberFormatException`, whitespace, invalid characters, type ranges, and rounding policies before classifying.

### Common errors and fixes

| Symptom | Common cause | Resolution |
|---|---|---|
| Compiler reports preview feature is disabled | Missing `--enable-preview`, or missing matching `--release`/`--source` | Enable preview matching the compiling JDK version. |
| `invalid source release` or preview only supported for current release | Preview enabled while `--release` does not match compiler version | Use `--release` matching the compiler; do not compile Java 24 preview with `--release 24` on JDK 27. |
| `case label is dominated` | Broad unguarded pattern precedes a narrower pattern | Reorder from narrow to broad; put catch-all branch last. |
| `switch expression does not cover all possible input values` | Only conditional narrowing branches declared | Add a catch-all branch `case long l` or `case double d`, depending on selector. |
| Cast result differs from original number | Narrowing cast lost information | Use `instanceof` primitive patterns to check exactness beforehand. |
| `8.5d` classified as `8` | Cast happened before classification | Keep `double` until pattern matching; do not cast early. |
| Very large integers produce unexpected results | Turned `long` into `double` or parsed as floating-point with rounding | Keep `long` for 64-bit integer data; use `BigInteger`/`BigDecimal` if wider range or decimal exactness is required. |
| Error running preview class on another JVM version | Preview bytecode is tied to its exact version | Run on the exact JDK that compiled it with preview enabled, or recompile on the target JDK. |

## 11. Practice exercises and completion criteria

1. **Classify byte/short/int/long:** Rewrite `classify(long)` yourself and test `-128`, `127`, `128`, `32_768`, `Integer.MAX_VALUE + 1L`. Explain why branch order determines the outcome.
2. **Use `instanceof`:** Write `boolean fitsByte(long value)` using only `value instanceof byte`. Then write a version with `byte b` and print `b` if it matches.
3. **Floating-point interval:** Add a branch classifying `double` values between `0` and `1` using `case double d when d > 0 && d < 1`. Place it in the right order so the catch-all branch does not dominate it.
4. **Special cases:** Add `Double.NEGATIVE_INFINITY` and `Double.MIN_VALUE` to the test array; check the matching branches.
5. **No precision loss:** Test `9_007_199_254_740_992L` and `9_007_199_254_740_993L` with the `classify(long)` overload, then test after casting to `double`. Explain why a difference of one unit disappears due to floating-point precision limits.
6. **Switch JDK versions:** Check the table in section 3 and write the exact command to run `NumericClassifier.java` on your current JDK. Explain why primitive patterns must not be concluded to be a standard Java 27 feature.
7. **Preview-free:** Write tests comparing `StableNumericClassifier.classify(long)` and `NumericClassifier.classify(long)` at boundaries; ensure both yield the same type category, even if output phrasing differs.

You have completed this lesson when you can **run the classifier yourself, explain each branch via an exact conversion, list special `double` values, and choose between preview and preview-free options aligned with upgrade goals**.

## 12. Official references

1. Oracle, [Java 24 — Safe Casting with instanceof and switch](https://docs.oracle.com/en/java/javase/24/language/safe-casting-instanceof-and-switch.html): exact conversion semantics, `instanceof byte b`, `switch`, and dominance.
2. Oracle, [Java 24 — Switch Expressions and Statements](https://docs.oracle.com/en/java/javase/24/language/switch-expressions-and-statements.html): `long`, `float`, `double`, `boolean` selectors and using `case`, `when`.
3. Oracle, [Java 24 Preview JLS — Primitive Types in Patterns, instanceof, and switch (Second Preview)](https://docs.oracle.com/javase/specs/jls/se24/preview/specs/primitive-types-in-patterns-instanceof-switch-jls.html): formal rules of JEP 488.
4. Oracle, [Java 26 — Language Changes by Release](https://docs.oracle.com/en/java/javase/26/language/java-language-changes-release.html): JEP 530 and changes to exactness and dominance compared to the prior round.
5. Oracle, [Java 27 — Java Language Changes Summary](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-summary.html): confirms JEP 532 remains Fifth Preview, along with JEP 507 and JEP 530 history.
6. Oracle, [Java 27 — Primitive Types in Patterns, instanceof, and switch](https://docs.oracle.com/en/java/javase/27/language/primitive-types-patterns-instanceof-switch.html): guide for the latest preview round.
7. OpenJDK, [JEP 488](https://openjdk.org/jeps/488), [JEP 507](https://openjdk.org/jeps/507), [JEP 530](https://openjdk.org/jeps/530), [JEP 532](https://openjdk.org/jeps/532): goals, design, and progression of preview rounds.
