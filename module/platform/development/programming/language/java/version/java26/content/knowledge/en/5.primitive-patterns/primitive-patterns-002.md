# Lab exercise using the current Java 27 preview specification

This lab exercise is located in the **JAVA_VERSION_JAVA26** module, but the assignment requires using the current Java 27 preview specification to practice testing an unstable language feature. Two milestones must be clearly distinguished: Java 26 has the fourth preview under **JEP 530**; Java 27 has the fifth preview under **JEP 532**. Java 27 documentation notes that the fifth preview introduces no significant normative changes compared to the fourth preview.

There is a very important lifecycle update at this time: on 2026-11-11, the Java team announced that development of Primitive Types in Patterns, `instanceof`, and `switch` is being stopped. The draft JEP for a sixth preview will be withdrawn and the feature will be removed from JDK 28. Therefore, JDK 27 is the current environment for reproducing and studying this preview specification; the lab exercise is valuable for understanding usage, checking safety, and evaluating a preview, but this feature should not be used as a foundation for new production code or expected to continue compiling on JDK 28.

## 1. Identify the right release and feature status

| Release | Specification | Status |
|---|---|---|
| Java 23 | JEP 455 | First preview |
| Java 24 | JEP 488 | Second preview |
| Java 25 | JEP 507 | Third preview |
| Java 26 | JEP 530 | Fourth preview; adjustments to unconditional exactness and dominance |
| Java 27 | JEP 532 | Fifth preview; JLS documentation notes no normative changes compared to the fourth preview |
| Java 28 | Draft JEP 8393282 for sixth preview announced to be withdrawn | Feature announced to be removed from JDK 28 |

JDK 27 was released on 2026-09-15. In Java SE 27 documentation, Primitive Types in Patterns, `instanceof`, and `switch` is still marked as a **preview language feature**. This means the syntax and semantics available in release 27 can be experimented with, but have not become a stable part of the language.

Do not confuse JDK 27's fifth preview with JDK 26's fourth preview. When practicing, always read the JEP and Java Language Specification for the exact release you are running. In particular, do not use Java 27 syntax and then compile or run with JDK 26 merely because the project resides in the Java 26 module directory.

## 2. What does the primitive patterns feature extend?

Before this feature, pattern matching primarily tested reference types. Primitive patterns extend pattern matching so that primitive types can be used in pattern contexts, while also extending `instanceof` and `switch` to primitive types.

The main parts include:

- **Type patterns with primitive types:** patterns can declare variables of type `int`, `long`, `float`, `double`, `byte`, `short`, `char`, or `boolean`.
- **Primitive types in record patterns:** record component patterns can test and convert to a primitive type when the conversion is exact.
- **Primitive values in switch:** switch selectors can be primitive types, including `long`, `float`, `double`, and `boolean`, along with their corresponding wrapper types.
- **Safe casting with instanceof and switch:** it is possible to test at runtime whether a conversion between two types preserves the value.
- **When clauses:** values captured by a top-level primitive type pattern can be constrained using a `when` conditional expression.

The core point is not to allow arbitrary casting. A pattern only matches when the testing conversion succeeds without losing information. Consequently, a program can validate a numeric conversion beforehand instead of casting and silently receiving a truncated or rounded value.

## 3. Practicing type patterns and instanceof with primitive types

The simplest example is checking which types a `float` value can be converted to exactly:

    public class PrimitiveTypePatterns {
        public static void main(String[] args) {
            float value = 1000.01f;

            if (value instanceof float f) {
                System.out.println("float: " + f);
            }

            if (value instanceof double d) {
                System.out.println("double: " + d);
            }

            if (value instanceof int i) {
                System.out.println("int: " + i);
            }
        }
    }

With the value above, the `float` pattern matches because no conversion is needed. The `double` pattern also matches because every `float` value can be represented exactly as a `double`. The `int` pattern does not match because converting `1000.01f` to `int` loses the fractional part.

Sample output:

    float: 1000.01
    double: 1000.010009765625

The `double` value looks different from the original decimal string because `float` already stored the nearest binary value before being widened to `double`. The widening conversion preserves the exact binary value currently held by the `float`; it does not recover the original ideal decimal number.

You can use a pattern to check a wrapper object before extracting its primitive value:

    static void inspect(Object value) {
        if (value instanceof int number) {
            System.out.println("Can extract int exactly: " + number);
        } else {
            System.out.println("Cannot convert exactly to int");
        }
    }

    // Example calls:
    inspect(Integer.valueOf(42));
    inspect(Long.valueOf(42));
    inspect(null);

An `Integer` value can be unboxed into `int`. A `Long` object is not automatically narrowed to `int` in this testing conversion. A `null` value does not match a primitive pattern.

## 4. Testing whether a numeric conversion is safe

A regular numeric cast can lose data without throwing `ClassCastException`. For example:

    int original = 2345323;
    byte converted = (byte) original;
    System.out.println(converted);

The result of the cast can differ vastly from the original value. Primitive `instanceof` allows testing whether the conversion is exact before using the result:

    static void printByteIfSafe(int value) {
        if (value instanceof byte small) {
            System.out.println("Valid byte value: " + small);
        } else {
            System.out.println("Cannot convert to byte while preserving value");
        }
    }

    // 127 can be represented exactly as a byte.
    printByteIfSafe(127);

    // 128 exceeds the signed byte range.
    printByteIfSafe(128);

With `127`, the pattern matches and the variable `small` is initialized. With `128`, the pattern does not match because converting to `byte` cannot preserve the value. No lossy cast is performed to return an incorrect result.

Testing conversions can include widening, narrowing, boxing, unboxing, and certain combinations of reference/primitive conversions. However, the fact that a conversion can be tested does not mean every value converts exactly. The runtime determines exactness based on the specific value.

Examples:

| Conversion | Test result |
|---|---|
| `byte` to `int` | Always exact |
| `float` to `double` | Always exact for the current `float` value |
| `int` to `byte` | Exact only if the value is within the `byte` range |
| `int` to `float` | May lose precision for large integers |
| `float` to `int` | Exact only when the value can convert to an integer without losing information |
| `double` to `long` | May lose fractional part, overflow range, or lose special information |

In particular, conversions from floating-point numbers to integral types are not exact for `NaN`, infinity, or negative zero (`-0.0`), because the conversion can lose information. When validating financial data, measurements, or numeric range limits, understand the conversion rules clearly and do not replace business validation with a cast.

## 5. Using primitive patterns in record patterns

Record patterns can test the types of record components, even when the declared type and the pattern type differ. For example:

    record Cup(double volume) { }

    static void inspectCup(Cup cup) {
        if (cup instanceof Cup(double value)) {
            System.out.println("double: " + value);
        }

        if (cup instanceof Cup(float value)) {
            System.out.println("Can convert exactly to float: " + value);
        }

        if (cup instanceof Cup(int value)) {
            System.out.println("Can convert exactly to int: " + value);
        }
    }

    // The float value is widened exactly to double when passed into the record.
    Cup cup = new Cup(34.567f);
    inspectCup(cup);

The `volume` component has type `double`. The pattern `Cup(double value)` always matches a non-null record. The pattern `Cup(float value)` matches only if the `double` value can be represented exactly as a `float`. The pattern `Cup(int value)` matches only if the value is an integer that can be represented exactly as an `int`.

In the example, `34.567f` is widened to `double` when creating the record. Because that `double` value originated from a `float`, the `float` pattern can convert it back exactly. The `int` pattern does not match because the value has a fractional part.

For a record component of a wrapper type, a primitive pattern may require unboxing. If the component is `null`, the primitive pattern does not match. Handle the null case explicitly if input data allows null.

## 6. Using primitive selectors and when in switch

The Java 27 preview allows switch selectors to use primitive types. Case labels can be constants of the same type, primitive type patterns, or guarded patterns with `when`.

Example of classifying a `double` rating score:

    static String toRating(double rating) {
        return switch (rating) {
            case 0d -> "0 stars";
            case double value when value > 0d && value < 2.5d
                -> "Poor";
            case double value when value >= 2.5d && value < 5d
                -> "Fair";
            case 5d -> "Best";
            default -> "Out of rating range";
        };
    }

Here:

- `case 0d` matches the value zero.
- The pattern `double value` captures the selector value into the variable `value`.
- `when` restricts the range of values accepted by the pattern label.
- `default` handles the remaining values, including negative values, values greater than 5, and `NaN`.

For `long`, `float`, or `double` selectors, constants in `case` labels must match the selector type or its corresponding wrapper type. For example, a switch on `float` uses `0f`, `2.5f`; a switch on `double` uses `0d`, `2.5d`. Do not arbitrarily mix integer constants with floating-point constants, as implicit conversion can alter precision.

An unguarded pattern can dominate subsequent patterns if every value matching the later pattern is guaranteed to match the earlier pattern as well. For example:

    static void example(float value) {
        switch (value) {
            case int whole ->
                System.out.println("Integer: " + whole);
            // case byte small -> // Compile-time error: dominated by int pattern
            //     System.out.println(small);
            default ->
                System.out.println("Other value");
        }
    }

Every value that can be converted exactly from `float` to `byte` also lies within the set of values that can be converted exactly to `int`. Thus, the preceding `int` pattern dominates the `byte` pattern. The compiler detects unreachable cases to prevent dead code branches.

## 7. Compiling and running on the exact JDK 27

Because the feature is a preview in Java 27, both the compiler and runtime must use JDK 27. Check first:

    java --version
    javac --version
    Get-Command java, javac -All | Select-Object Name, Source

Both `java` and `javac` must point to JDK 27. If multiple JDKs are installed on the machine, inspect both executable paths and IDE/build tool toolchain configurations.

Compile the example with:

    javac --enable-preview --release 27 -encoding UTF-8 -d out src/PrimitiveTypePatterns.java

Run with:

    java --enable-preview -cp out PrimitiveTypePatterns

The two flags have different meanings:

- `--release 27` selects the language rules, bytecode, and APIs of Java 27.
- `--enable-preview` allows the compiler to accept preview features of that release.
- At runtime, `java --enable-preview` allows the JVM to load classes that depend on JDK 27 preview features.

If preview is enabled only at compile time and forgotten at runtime, the JVM rejects class files that depend on preview features. If the compiler or runtime uses a different release, the result is also invalid. Class files depending on preview features are tied to the release that produced them; you cannot take a Java 27 preview class file and run it on JDK 26 or JDK 28 merely by enabling preview.

With Gradle, the toolchain and compiler/test runtime must all target JDK 27. Example Groovy DSL for an experimental project:

    java {
        toolchain {
            languageVersion = JavaLanguageVersion.of(27)
        }
    }

    tasks.withType(JavaCompile).configureEach {
        options.release = 27
        options.compilerArgs.add("--enable-preview")
    }

    tasks.withType(Test).configureEach {
        jvmArgs("--enable-preview")
    }

    tasks.withType(JavaExec).configureEach {
        jvmArgs("--enable-preview")
    }

Add preview flags only to source sets or tasks that genuinely need to test the feature. The Gradle wrapper version must support JDK 27. The JDK configuration of the IDE, Gradle daemon, compiler toolchain, test worker, and running application should each be checked separately.

## 8. Practicing with a reproducible workflow

Perform the following steps in a separate experimental directory:

1. Install JDK 27 and confirm `java --version` and `javac --version` both report release 27.
2. Create the class `PrimitiveTypePatterns` containing examples of `instanceof`, safe casting, record patterns, and primitive switch.
3. Compile using `javac --enable-preview --release 27`.
4. Run using `java --enable-preview` from the same JDK 27.
5. Test boundary values such as `127`, `128`, `16_777_217`, `NaN`, infinity, and `-0.0` to observe exact conversions.
6. Try changing the order of pattern cases to observe dominance errors detected by the compiler.
7. Record the JDK release, JEP, compile/run flags, and observed output so the experiment can be reproduced.
8. Clean the output directory and recompile whenever switching JDKs or changing preview releases.

A good lab exercise should demonstrate which values match a pattern, why a conversion is exact or lossy, and which flags the compiler and runtime require. Do not conclude that the feature is stable merely because the program runs successfully on JDK 27.

## 9. Usage decisions after the withdrawal announcement

On 2026-11-11, the Java team announced that development of Primitive Types in Patterns, `instanceof`, and `switch` is being discontinued. Draft JEP 8393282 for the sixth preview will be withdrawn and the feature has been announced to be removed from JDK 28.

This establishes clear usage boundaries:

- **JDK 27:** can be used to practice with the JEP 532 fifth preview using preview flags and the exact JDK 27.
- **JDK 26:** has the JEP 530 fourth preview; do not use Java 27 preview code as a substitute for a release 26 configuration.
- **JDK 28:** do not continue relying on primitive patterns; the feature has been announced for removal from this release.
- **Production code:** do not introduce preview primitive patterns into public APIs, shared libraries, or release branches requiring continuous upgrades. If already prototyped, keep the code in a separate branch and maintain a plan to rewrite it using existing stable Java syntax.

The fact that a feature has appeared in multiple previews does not guarantee it will become final. Before using any preview feature, check the latest status of the JEP, release notes, and Java Language Specification. If a feature has been withdrawn, update your technical plans rather than continuing to rely on examples from older documentation.

## Official documentation

- [Oracle — Java Language Changes by Release 27](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html): confirms JEP 532 is Java 27's fifth preview with no significant changes from previous previews.
- [Oracle — Primitive Types in Patterns, instanceof, and switch (Java 27)](https://docs.oracle.com/en/java/javase/27/language/primitive-types-patterns-instanceof-switch.html): overview of primitive pattern contexts, `instanceof`, switch, record patterns, and when clauses.
- [Java Language Specification 27 — Primitive Types in Patterns, instanceof, and switch (Fifth Preview)](https://docs.oracle.com/javase/specs/jls/se27/preview/specs/primitive-types-in-patterns-instanceof-switch-jls.html): exact specification of testing conversions, primitive patterns, switch compatibility, and dominance.
- [Oracle — Preview Features (Java 27)](https://docs.oracle.com/en/java/javase/27/language/preview-language-vm-features.html): how to enable preview in the compiler/runtime and compatibility limits across releases.
- [Oracle — JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html): JDK 27 release date and list of preview features.
- [Oracle — Java Language Changes by Release 26](https://docs.oracle.com/en/java/javase/26/language/java-language-changes-release.html): reference for Java 26's JEP 530 fourth preview.
- [Inside Java — Withdrawing the Primitive Patterns Preview Feature](https://inside.java/2026/11/11/withdraw-primitive-patterns-preview/): announcement on 2026-11-11 regarding stopping development, withdrawing the sixth preview proposal, and removing the feature from JDK 28.

Content and status are verified against Java SE 26/27 documentation and the Java team announcement as of 2026-11-27. This is a preview lab exercise on JDK 27, not a recommendation to use primitive patterns for new production code.
