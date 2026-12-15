# Third Preview Scope of Primitive Types in Patterns, instanceof, and switch

## 1. Framing the Feature Before Writing Code

Java 25 brings **Primitive Types in Patterns, instanceof, and switch** into its third preview under **JEP 507**. The feature extends pattern matching to work with primitive types such as **byte**, **short**, **char**, **int**, **long**, **float**, **double**, and **boolean**. It allows checking whether a numeric conversion is safe, using primitive type patterns at the top level or inside record patterns, and using primitive selectors in **switch**.

However, this has never been a permanent language feature. As of JDK 25, it still requires enabling preview at compile time and runtime. Its current status requires even more careful reading: after subsequent previews in JDK 26 and JDK 27, the Java team announced on **November 11, 2026** that development on this feature would stop, the next preview JEP would be withdrawn, and the feature would be removed from JDK 28. Therefore, this lesson explains the exact JDK 25 scope so learners understand JEP 507 and recognize experimental code, while also guiding how to keep application code compatible with stable Java.

The lesson **Third Preview Scope of Primitive Types in Patterns, instanceof, and switch** belongs to the **Primitive Type Patterns** chapter of the **JAVA_VERSION_JAVA25** module. The content aligns with learning modern Java 25, without presenting this preview as a technique to adopt in new projects.

> **Status to Remember as of November 27, 2026**
>
> - JDK 25: JEP 507 — Third Preview.
> - JDK 26: JEP 530 — Fourth Preview.
> - JDK 27: JEP 532 — Fifth Preview.
> - November 11, 2026: the Java team decided to halt development; the planned sixth preview JEP was withdrawn and the feature is scheduled for removal in JDK 28.
>
> Primitive type patterns did not become a permanent part of Java SE. Use preview examples only for reading comprehension, controlled experimentation, or planning replacements for existing code.

### After This Lesson, You Will Be Able To

1. Distinguish pattern matching with primitive types from permanent pattern matching features for reference types.
2. Describe the scope of JEP 507 in JDK 25 and the preview lifecycle of the feature.
3. Understand how a primitive type pattern checks whether a conversion preserves value.
4. Distinguish **instanceof** used for type comparison from **instanceof** used for pattern matching and declaring a pattern variable.
5. Read primitive patterns inside record patterns.
6. Understand primitive selectors, primitive case patterns, **when** guards, exhaustiveness, and pattern dominance in **switch**.
7. Compile and run JDK 25 preview examples with the matching compiler/runtime pair.
8. Identify preview-dependent code and replace it with stable Java idioms.
9. Understand why new projects should not be built on a preview feature whose development has been discontinued.

## 2. History and Status by JDK Release

| JDK | JEP | Status |
| --- | --- | --- |
| 23 | JEP 455 | First preview |
| 24 | JEP 488 | Second preview |
| 25 | JEP 507 | Third preview |
| 26 | JEP 530 | Fourth preview |
| 27 | JEP 532 | Fifth preview |
| 28 | Planned sixth JEP | Announced withdrawal of preview proposal and planned feature removal |

JEP 507 in JDK 25 has no major changes compared to the second preview. The main scope remains:

- Allowing primitive type patterns in pattern contexts.
- Extending **instanceof** to test convertibility between primitive types and between other applicable types.
- Allowing primitive patterns in record patterns.
- Extending **switch** to work with primitive selectors and primitive patterns.
- Using exact conversion checks to avoid cases where a pattern silently loses data.

The 2026 discontinuation decision does not make historical knowledge of JEP 507 meaningless. It changes how that knowledge should be used: understanding the syntax, reading older preview code, and planning migrations is useful; treating the feature as a stable foundation for new code is not appropriate.

### 2.1. What Does Preview Mean?

A preview feature is a feature whose design, specification, and implementation are complete enough for users to try out, but which is not yet committed as a permanent part of the language. Across preview iterations, the design may change, continue previewing, or be withdrawn.

A preview feature:

- Is disabled by default.
- Requires the **--enable-preview** flag at both compile time and runtime.
- Is tied to a specific JDK release.
- May change or be removed in a later release.
- Should not be used as a stable API/language feature that public libraries commit to supporting long-term.

Appearing across multiple preview releases does not automatically make a feature final.

### 2.2. Distinguishing This Preview from Permanent Pattern Matching

Java already has permanent pattern matching features for reference types:

| Feature | Stability Status |
| --- | --- |
| Pattern matching with **instanceof** for reference types | Final since JDK 16 |
| Pattern matching with **switch** for reference types | Final since JDK 21 |
| Record patterns for record reference types | Final since JDK 21 |
| Primitive types in type patterns, **instanceof**, record patterns, and **switch** | Preview in JDK 25; later discontinued and scheduled for removal in JDK 28 |

Therefore, withdrawing primitive patterns does not mean Java is removing pattern matching in general. Patterns with **String**, classes, interfaces, enums, and record reference types remain a stable part of the language.

## 3. The Problem Primitive Type Patterns Aimed to Solve

Pattern matching with reference types typically checks whether a value can be viewed as a specific type and then creates a pattern variable with that type.

~~~java
Object value = "Java";

if (value instanceof String text) {
    System.out.println(text.toUpperCase());
}
~~~

With primitive values, traditional Java requires the developer to cast manually and check range/precision manually. For example:

~~~java
int value = 127;
byte narrowed = (byte) value;
~~~

A cast from **int** to **byte** can lose information if the value falls outside the range **-128..127**. A narrowing integer cast still returns a result, even when high-order bits are discarded.

Primitive type patterns were proposed to express the check and conversion in pattern-matching style:

~~~java
int value = 127;

if (value instanceof byte small) {
    System.out.println("Can be represented exactly as byte: " + small);
}
~~~

If the value cannot be converted exactly to **byte**, the pattern does not match. The developer does not have to cast first and then re-check the result.

The design goal was to combine type checking, convertibility testing, and result-variable declaration into a single readable construct. However, because the feature has been withdrawn from the roadmap, this style is only meaningful in JDK 25 experimental code or when reading an existing preview codebase.

## 4. Conversion Concepts to Understand First

Primitive patterns rely on **testing conversion**: a conversion evaluated at runtime to determine whether it can be performed and whether it preserves information.

Do not conflate the following three concepts:

| Concept | Meaning |
| --- | --- |
| Widening conversion | Converting to a type with a wider representation domain according to Java rules |
| Narrowing conversion | Converting to a type with a narrower representation domain, which may lose range or precision |
| Exact testing conversion | The specific conversion of the current value loses no information |

A widening conversion is not always exact. For example, **int** to **float** is widening, yet **float** cannot represent every **int** value exactly. Conversely, **float** to **double** is widening and always preserves the exact stored float value.

### 4.1. Exactness Depends on Value

Example of converting **int** to **byte**:

- **127** can be represented exactly as **byte**.
- **-128** can be represented exactly as **byte**.
- **128** cannot be represented as **byte**.
- **-129** cannot be represented as **byte**.

Example of converting **float** to **int**:

- **12.0f** can be converted to **12** without losing numerical information.
- **12.5f** cannot be converted to **int** while keeping the fractional part.
- **Float.NaN** and infinities cannot be converted to an equivalent **int** value.
- Values outside the **int** range cannot be represented exactly as **int**.

Therefore, knowing whether a target type is wider or narrower is not enough to conclude a pattern will match. The runtime must inspect the actual value.

### 4.2. Floating-Point and Rounded Values

Example:

~~~java
float value = 1000.01f;

if (value instanceof double converted) {
    System.out.println(converted);
}
~~~

The **double** pattern matches because every **float** value can be represented exactly as a **double**.

The printed value may be **1000.010009765625** instead of **1000.01**. That does not mean the **float** to **double** conversion lost information. The original **float** value was already a binary approximation of the decimal **1000.01**; converting to **double** preserves that exact binary value.

## 5. Top-Level Primitive Type Patterns

A primitive type pattern can declare a pattern variable of a primitive type.

Example from the JDK 25 scope:

~~~java
float value = 1000.01f;

if (value instanceof float f) {
    System.out.println("float value: " + f);
}

if (value instanceof double d) {
    System.out.println("double value: " + d);
}

if (value instanceof int i) {
    System.out.println("int value: " + i);
}
~~~

The first two patterns match:

- **float f** receives the value of the same type.
- **double d** receives the value exactly widened from **float**.

The **int i** pattern does not match because **1000.01f** cannot be converted to an **int** without losing its fractional part.

### 5.1. A Pattern Variable Exists Only When the Pattern Matches

~~~java
static void inspect(float value) {
    if (value instanceof double converted) {
        // converted can only be used within the valid scope of this branch.
        System.out.println(converted);
    }
}
~~~

The variable **converted** is initialized by the pattern matching operation. There is no result variable available to use if the test fails.

Scope and definite assignment rules remain just as important as with reference-type pattern variables. You must not use a pattern variable on a control-flow path where the pattern might not have matched.

### 5.2. instanceof as Type Comparison vs. Pattern Matching

In the preview, **instanceof** has two distinct forms:

**Type comparison** only tests:

~~~java
int value = 127;

if (value instanceof byte) {
    // Only confirms that conversion to byte is exact.
    // value still has type int.
    System.out.println((byte) value);
}
~~~

**Pattern matching** tests and creates the converted variable:

~~~java
int value = 127;

if (value instanceof byte small) {
    // small has type byte.
    System.out.println(small);
}
~~~

Type comparison does not change the type of the original variable. Pattern matching provides a pattern variable to use the value at the target type when the conversion is exact.

## 6. Safe Cast Checking with instanceof

An application often receives numeric values from many sources: configuration data, JSON, computation results, external APIs, or a generic algorithm. When a value must be converted to a smaller primitive type, checking before casting prevents data loss.

Example checking whether an **int** can be converted to **byte**:

~~~java
static void printIfByte(int value) {
    if (value instanceof byte b) {
        System.out.println("Byte value: " + b);
    } else {
        System.out.println("Cannot be represented exactly as byte");
    }
}
~~~

Results:

| Input | Pattern **byte b** |
| ---: | --- |
| **127** | Matches |
| **-128** | Matches |
| **128** | Does not match |
| **-129** | Does not match |

In the traditional style, the programmer must check bounds manually:

~~~java
static void printIfByteStable(int value) {
    if (value >= Byte.MIN_VALUE && value <= Byte.MAX_VALUE) {
        byte b = (byte) value;
        System.out.println("Byte value: " + b);
    }
}
~~~

The second example is an approach usable in current stable Java. It does not depend on the primitive pattern preview.

### 6.1. Checking Whether a float Can Convert to int

The primitive pattern preview can express a conversion check from a floating-point type to an integral type. This is where precision, fractional parts, NaN, infinity, and range limits require attention.

Illustrative example:

~~~java
static void inspectFloat(float value) {
    if (value instanceof int exact) {
        System.out.println("Exact int value: " + exact);
    } else {
        System.out.println("Conversion to int would lose information");
    }
}
~~~

Several cases:

| Value | Is Conversion to **int** Exact? |
| --- | --- |
| **12.0f** | Yes |
| **12.5f** | No |
| **-12.0f** | Yes |
| **Float.NaN** | No |
| **Float.POSITIVE_INFINITY** | No |
| Value outside **int** range | No |

Do not confuse the result of a regular Java cast with an exactness check. Casting from **float** to **int** can truncate fractional parts or saturate at integer limits; primitive patterns were designed not to treat a lossy conversion as a successful match.

## 7. Primitive Patterns Inside Record Patterns

Record patterns let you test a record and deconstruct its components. JEP 507 extends this capability so a component pattern can have a primitive type, even when the record's component has a different primitive type.

Example:

~~~java
record Cup(double volume) { }

Cup cup = new Cup(34.567f);

if (cup instanceof Cup(double d)) {
    System.out.println("double: " + d);
}

if (cup instanceof Cup(float f)) {
    System.out.println("float: " + f);
}

if (cup instanceof Cup(int i)) {
    System.out.println("int: " + i);
}
~~~

**Cup** stores a **double** component. The passed-in value was created from a **float** and then widened to **double**. Therefore:

- **Cup(double d)** matches.
- **Cup(float f)** can match if the double value converts back to float without losing information.
- **Cup(int i)** does not match a value with a fractional part.

A record pattern combines two steps: verifying that the object is the matching record and testing each component against its corresponding pattern.

### 7.1. Using var in Component Patterns

Record patterns also support type inference for component patterns:

~~~java
record Measurement(double value, String unit) { }

static void printMeasurement(Object input) {
    if (input instanceof Measurement(var value, var unit)) {
        System.out.println(value + " " + unit);
    }
}
~~~

This example uses **var** to infer the component types. **var** here is not a specific primitive type pattern. If you want to require converting a component to a different primitive type, primitive pattern syntax would be used; that extension belongs to the preview under discussion.

### 7.2. When Are Record Patterns Useful?

In the JDK 25 preview, primitive record patterns could help validate and extract a component in a desired numeric type without writing separate cast steps. For example, a record stores a **double** while a consumer wants a **float** when the conversion loses no information.

For current application code, prefer permanent record patterns for reference-type components, or read the component via its accessor and perform explicit validation/casting according to business rules.

## 8. Primitive Selectors and Case Patterns in switch

JEP 507 extends **switch** so the selector can be a primitive type and allows primitive type patterns in **case** labels.

Example with a **double** selector:

~~~java
static String doubleToRating(double rating) {
    return switch (rating) {
        case 0d -> "0 stars";
        case double d when d > 0d && d < 2.5d
            -> d + " is not good";
        case double d when d >= 2.5d && d < 5d
            -> d + " is better";
        case 5d -> "5 stars";
        default -> "Invalid rating";
    };
}
~~~

Example using a **long** primitive selector:

~~~java
static void describe(long value) {
    switch (value) {
        case long n when n < 1_000_000L ->
            System.out.println("Less than a million");
        case long n when n < 1_000_000_000L ->
            System.out.println("Less than a billion");
        case long n when n < 1_000_000_000_000L ->
            System.out.println("Less than a trillion");
        default ->
            System.out.println("At least a trillion");
    }
}
~~~

These examples illustrate the JDK 25 preview scope. They are not permanent syntax to adopt in new code after the decision to discontinue primitive patterns.

### 8.1. Case Constants Must Match the Selector Type

When using case constants with primitive selectors, the constant's type must follow the selector's rules.

Example:

~~~java
static String classify(long value) {
    return switch (value) {
        case 5L -> "five";
        case 10L -> "ten";
        default -> "other";
    };
}
~~~

With a **float** selector, use **float** literals such as **5f**; with a **double** selector, use **double** literals such as **5d**. Do not arbitrarily mix integer literals with floating-point selectors because a widening conversion could lose precision.

### 8.2. Primitive Patterns Can Test Conversions

A **case** pattern can test whether the selector converts exactly to the pattern type. For example, a **float** selector can match **double** because widening **float** to **double** is always exact.

~~~java
static double asDouble(float value) {
    return switch (value) {
        case double d -> d;
    };
}
~~~

An **int** pattern cannot cover all **float** values, because some values have fractional parts, are infinite, or fall outside the **int** range. Thus, if a switch expression lacks a branch handling the remaining values, the compiler may report that it is non-exhaustive.

## 9. when Guards and Pattern Variables

A **when** guard is a boolean expression that adds a condition to a pattern. The guard is evaluated after the pattern matches; the pattern variable can be used in the guard and in the arm body.

~~~java
static String classify(double value) {
    return switch (value) {
        case double d when d < 0d -> "negative";
        case double d when d == 0d -> "zero";
        case double d when d > 0d -> "positive";
        default -> "not classified";
    };
}
~~~

The arms above illustrate using a primitive pattern with a guard. In a real program, you must explicitly handle special floating-point values such as NaN and infinities if they can appear. Do not assume the three conditions above automatically classify every **double** value.

### 9.1. A Guard Does Not Turn a Pattern into a Cast

A guard runs only after the pattern match succeeds. It does not turn an unsafe conversion into a safe one.

~~~java
float value = 12.5f;

switch (value) {
    case int i when i > 0 ->
        System.out.println(i);
    default ->
        System.out.println("Cannot convert exactly to int");
}
~~~

In the example, the guard is not used to accept **12.5f** and truncate it to **12**. The **int i** pattern must match first; because the fractional part would be lost, the pattern does not match and the guarded arm does not run.

## 10. Exhaustiveness and Pattern Dominance

A **switch** expression must handle every possible value according to exhaustive switch rules. An enhanced **switch** statement also has exhaustiveness requirements in the specified situations.

If a primitive selector can hold a value not covered by any pattern, a **default** or an appropriate covering pattern must be added.

Example showing that an **int** pattern does not cover all **float** values:

~~~java
static String inspect(float value) {
    return switch (value) {
        case int i -> "int: " + i;
        // Not sufficient to cover all float values.
        default -> "not an exact int";
    };
}
~~~

### 10.1. A Wider Pattern Can Dominate a Narrower Pattern

A pattern is said to dominate another when every value that matches the later pattern also matches the earlier pattern.

Conceptual example:

- If a pattern accepts every **int** value, it covers **byte** values because every **byte** converts exactly to **int**.
- If the wider pattern appears before the narrower pattern, the narrower branch can never be selected.
- The compiler checks dominance and rejects invalid case orderings.

In the JDK 25 preview, read compiler errors carefully when ordering primitive patterns. Do not rely on case order as an arbitrary sequential test without rules; the compiler analyzes value domains and convertibility.

### 10.2. Wrapper Types and null

Wrapper types such as **Integer**, **Double**, and **Boolean** are reference types. They can hold **null**, whereas primitive values have no null value.

When a pattern or testing conversion requires unboxing, understand that wrapper data can be null. Do not assume a null wrapper is equivalent to primitive zero or false. For potentially null inputs, check for null explicitly before converting or use an appropriate pattern/reference branch.

## 11. Distinguishing Preview Patterns from Stable switch Syntax

Not every **switch** or every pattern depends on JEP 507.

| Syntax | Status |
| --- | --- |
| **switch (intValue)** with **case 1**, **case 2** | Stable |
| **switch (enumValue)** | Stable |
| **switch (referenceValue)** with type pattern **case String s** | Stable |
| **instanceof String s** | Stable |
| Record pattern on ordinary reference components | Stable |
| **switch (doubleValue)** | Primitive patterns preview in JDK 25 scope |
| **if (floatValue instanceof double d)** | Primitive type pattern preview |
| **record instanceof Record(int component)** when the primitive component pattern differs from the stored type | Primitive record pattern preview |

The distinction is not "whether pattern matching is preview." Pattern matching for reference types has been final since earlier JDKs. The preview under discussion is bringing primitive values and primitive conversions into pattern contexts.

## 12. Enabling Preview in JDK 25 to Read/Test Examples

Perform this only in a learning environment or a JDK 25-compatible experimental setup.

Compile:

~~~bash
javac --enable-preview --release 25 PrimitivePatternDemo.java
~~~

Run with the matching JDK 25:

~~~bash
java --enable-preview PrimitivePatternDemo
~~~

Notes:

1. Use the JDK 25 compiler to compile source release 25.
2. Enable **--enable-preview** on both the compiler and runtime.
3. Preview features are disabled by default.
4. Class files using preview features are tied to the release they were compiled for.
5. Do not assume JDK 25 preview class files will run on a newer JDK.
6. Do not add this flag to an entire production build just to test an example.
7. Do not use **--enable-preview** as a way to re-enable a feature withdrawn or removed in a later release.

Oracle JDK 25 clearly specifies the workflow of compiling previews with **--enable-preview** alongside **--release 25**, and running with **java --enable-preview**. The same release must be used because preview features carry no cross-version compatibility guarantee.

### 12.1. Checking Compiler/Runtime

~~~bash
java -version
javac -version
~~~

Both tools must belong to JDK 25 for this lesson's examples. If the machine has multiple JDKs installed, invoke binaries through their specific installation paths to avoid **java** and **javac** pointing to different versions.

### 12.2. Do Not Use Preview Features in Public Libraries

A library published for multiple applications needs a stable contract. If a library's public API or bytecode depends on a preview feature:

- Consumers must enable the corresponding preview.
- Compatibility across JDK releases is restricted.
- Upgrading the runtime may require modifying source code.
- The feature may be changed or removed.

Given the announced discontinuation, do not add new dependencies on this preview.

## 13. Comprehensive Example for JDK 25 Preview

The example below combines primitive type patterns, safe conversion, record patterns, and switch patterns into one file. This is historical illustrative code for the JDK 25 preview, not recommended code for new projects.

~~~java
record Reading(double value, String unit) { }

public class PrimitivePatternDemo {

    static void inspectNumber(float value) {
        if (value instanceof float f) {
            System.out.println("float: " + f);
        }

        if (value instanceof double d) {
            System.out.println("double: " + d);
        }

        if (value instanceof int i) {
            System.out.println("exact int: " + i);
        } else {
            System.out.println("not an exact int");
        }
    }

    static void inspectReading(Reading reading) {
        if (reading instanceof Reading(double d, String unit)) {
            System.out.println("reading: " + d + " " + unit);
        }

        if (reading instanceof Reading(float f, String unit)) {
            System.out.println("exact float: " + f + " " + unit);
        }
    }

    static String rate(double value) {
        return switch (value) {
            case 0d -> "zero";
            case double d when d > 0d && d < 2.5d -> "low";
            case double d when d >= 2.5d && d < 5d -> "medium";
            case 5d -> "maximum";
            default -> "outside supported range";
        };
    }

    public static void main(String[] args) {
        inspectNumber(1000.01f);
        inspectNumber(12.0f);

        inspectReading(new Reading(34.5d, "ml"));
        inspectReading(new Reading(34.0d, "ml"));

        System.out.println(rate(4.5d));
    }
}
~~~

Compile and run:

~~~bash
javac --enable-preview --release 25 PrimitivePatternDemo.java
java --enable-preview PrimitivePatternDemo
~~~

When experimenting, observe the cases where a pattern does not match. In particular, **1000.01f** is not an exact integer, whereas **12.0f** can be converted to **int** without losing information.

## 14. Stable Alternatives to Primitive Type Patterns

Because development on the feature has been discontinued and it is scheduled for removal in JDK 28, application code should express range/precision checks explicitly.

### 14.1. Safe int to byte Conversion

~~~java
import java.util.Optional;

static Optional<Byte> toByte(int value) {
    if (value < Byte.MIN_VALUE || value > Byte.MAX_VALUE) {
        return Optional.empty();
    }

    return Optional.of((byte) value);
}
~~~

This approach uses stable Java. The cast happens only after verifying the value falls within the representation range of **byte**.

### 14.2. Lossless double to int Conversion

~~~java
import java.util.OptionalInt;

static OptionalInt toExactInt(double value) {
    if (!Double.isFinite(value)) {
        return OptionalInt.empty();
    }

    if (value < Integer.MIN_VALUE || value > Integer.MAX_VALUE) {
        return OptionalInt.empty();
    }

    if (value != Math.rint(value)) {
        return OptionalInt.empty();
    }

    return OptionalInt.of((int) value);
}
~~~

This approach checks that:

- The value is finite.
- The value is within the **int** range.
- The value has no fractional part.
- The cast is performed only after the checks.

If business logic has a rounding rule, intentionally use **Math.round**, **Math.floor**, or **Math.ceil**. Do not use a cast as an implicit rounding mechanism.

### 14.3. Use Stable Pattern Matching for Wrapper/Reference Types

If the data truly consists of wrapper objects, reference-type pattern matching remains stable:

~~~java
static void inspectObject(Object value) {
    if (value instanceof Integer integer) {
        System.out.println("Integer object: " + integer);
    } else if (value instanceof Double decimal) {
        System.out.println("Double object: " + decimal);
    } else {
        System.out.println("Other reference value");
    }
}
~~~

This approach checks the actual object type. It is not equivalent to checking whether a primitive value converts exactly to another numeric type, but it is appropriate when inputs are wrapper objects.

### 14.4. Use if/else for Primitive Selectors

When classifying a **double**, use explicit, intentional conditions:

~~~java
static String stableRating(double rating) {
    if (!Double.isFinite(rating)) {
        return "invalid";
    }

    if (rating == 0d) {
        return "zero";
    }

    if (rating > 0d && rating < 2.5d) {
        return "low";
    }

    if (rating >= 2.5d && rating < 5d) {
        return "medium";
    }

    if (rating == 5d) {
        return "maximum";
    }

    return "outside supported range";
}
~~~

Explicit conditions may be more verbose than switch patterns, but they run on stable Java and clearly state the policy for NaN, infinity, and value ranges.

## 15. Risks of Using Primitive Patterns in Application Code

### 15.1. Dependence on Same-Release Compiler and Runtime

A class compiled with a preview feature has no guarantee of running on another release. This increases build, test, packaging, and deployment costs.

### 15.2. Less Visible Numeric Conversion Behavior

A primitive pattern may perform a conversion upon a successful match. If readers do not understand exactness, they may mistake the pattern for a simple type comparison.

### 15.3. Special Floating-Point Rules

NaN, infinity, positive zero, negative zero, binary precision, and representation ranges can make match results counterintuitive. In business code, arithmetic rules should be stated explicitly.

### 15.4. Pattern Dominance Can Invalidate Cases

A wider pattern can cover a narrower pattern. The compiler may reject a switch block because a subsequent branch can never be selected. With numeric conversions, dominance checking depends on exactness relationships.

### 15.5. Withdrawal Decision Increases Migration Cost

As of November 11, 2026, the Java team announced discontinuation of development. JDK 28 is scheduled to remove the feature. Projects currently using preview code need a replacement plan before upgrading their runtime.

## 16. Process for Identifying and Migrating Preview Code

If a codebase experimented with primitive type patterns in JDK 25/26/27, follow these steps:

1. Find **instanceof** expressions with a primitive type on the right-hand side.
2. Find **case** labels declaring primitive type patterns.
3. Find record patterns with primitive component patterns.
4. Identify the intended conversion: range check, exact conversion, or rounding.
5. Rewrite using explicit range/precision checks or appropriate wrapper/reference patterns.
6. Add tests for lower bounds, upper bounds, fractional parts, NaN, infinity, and null wrappers where applicable.
7. Compile with the target JDK without preview enabled.
8. Run tests on the target upgrade runtime.
9. Remove **--enable-preview** if no other preview features are needed.

Do not replace every primitive pattern with a direct cast. A cast can lose information; you must preserve the validation condition that the previous pattern enforced.

## 17. Controlled Practice Exercises

The following exercises are solely for a JDK 25 preview environment to understand JEP 507 and read legacy preview code. Do not use the results as a decision to adopt the feature in a new project.

### Exercise A — Testing Exact Widening

Declare a **float** variable, test the **float** and **double** patterns, and explain why the **double** pattern matches.

**Pass criteria:** distinguish between the stored float value and the original decimal literal.

### Exercise B — Testing Lossy Narrowing

Use the values **127**, **128**, **-128**, and **-129** to test convertibility from **int** to **byte**.

**Pass criteria:** explain why only values within the representation range match.

### Exercise C — Testing Floating-Point Values

Test **12.0f**, **12.5f**, **Float.NaN**, and **Float.POSITIVE_INFINITY** against the **int** pattern.

**Pass criteria:** recognize that the pattern requires a lossless conversion, not merely an executable cast.

### Exercise D — Record Pattern

Create a record with a **double** component, then test **double**, **float**, and **int** component patterns.

**Pass criteria:** explain how the pattern checks conversion of the component.

### Exercise E — switch with Primitive Selectors

Test **switch** with **double** and **long** selectors, combining **case** constants, primitive type patterns, and **when** guards.

**Pass criteria:** explain the roles of guards, exhaustiveness, and pattern dominance.

### Exercise F — Rewriting Without Preview

Convert the **instanceof int**, **instanceof byte**, and **switch(double)** examples into stable Java using range checks, precision checks, and **if/else**.

**Pass criteria:** the code compiles without **--enable-preview** while preserving lossless validation rules.

## 18. Lesson Evaluation Checklist

- [ ] Know that JEP 507 is the third preview in JDK 25.
- [ ] Do not confuse primitive type patterns with permanent reference-type pattern matching.
- [ ] Understand testing conversion and exactness.
- [ ] Know that widening is not always exact.
- [ ] Distinguish **instanceof** type comparison from pattern matching.
- [ ] Understand primitive patterns inside record patterns.
- [ ] Understand primitive selectors and primitive case patterns in switch.
- [ ] Know that a **when** guard runs only after the pattern matches.
- [ ] Understand exhaustiveness and pattern dominance.
- [ ] Know how to enable preview when testing on the matching JDK 25.
- [ ] Know that previews carry no cross-release compatibility guarantee.
- [ ] Know that the Java team announced discontinuation and plans to remove the feature from JDK 28.
- [ ] Do not add primitive patterns to new production code.
- [ ] Know how to replace them with range checks, exactness checks, or stable reference patterns.
- [ ] Have tests for boundary values, fractional parts, NaN, infinity, and null wrappers where appropriate.

## 19. Official References

1. [JEP 507 — Primitive Types in Patterns, instanceof, and switch (Third Preview)](https://openjdk.org/jeps/507): JDK 25 preview scope.
2. [Oracle Java SE 25 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html): confirms JEP 507 as the third preview in Java 25.
3. [Oracle Java SE 25 — Type Patterns](https://docs.oracle.com/en/java/javase/25/language/type-patterns.html): primitive type patterns and instanceof examples.
4. [Oracle Java SE 25 — Record Patterns](https://docs.oracle.com/en/java/javase/25/language/record-patterns.html): primitive types in record component patterns.
5. [Oracle Java SE 25 — Pattern Matching with switch](https://docs.oracle.com/en/java/javase/25/language/pattern-matching-switch.html): primitive selectors, when guards, and switch patterns.
6. [Oracle Java SE 25 — Safe Casting with instanceof and switch](https://docs.oracle.com/en/java/javase/25/language/safe-casting-instanceof-switch.html): exact conversion and safe cast checks.
7. [Oracle Java SE 25 — Preview Features](https://docs.oracle.com/en/java/javase/25/language/preview-language-vm-features.html): how to enable preview, compatibility limits, and preview lifecycle.
8. [Oracle Java SE 25 — Primitive Types in Patterns JLS Changes](https://docs.oracle.com/en/java/javase/25/docs/specs/primitive-types-in-patterns-instanceof-switch-jls.html): language specification changes in JDK 25.
9. [Oracle Java SE 26 — JEP 530, Fourth Preview](https://openjdk.org/jeps/530): subsequent preview and changes in JDK 26.
10. [Oracle Java SE 27 — JEP 532, Fifth Preview](https://openjdk.org/jeps/532): fifth preview in JDK 27.
11. [Inside Java — Withdrawing the Primitive Patterns Preview Feature (11/11/2026)](https://inside.java/2026/11/11/withdraw-primitive-patterns-preview/): announcement of discontinuation, withdrawal of the planned sixth JEP, and removal plan for JDK 28.

**Expected outcome:** learners understand what JEP 507 tested in JDK 25, know how to read primitive type patterns and exact conversion rules, and accurately recognize the lifecycle of the feature. At present, primitive type patterns are not a stable foundation for new development; use this knowledge to understand preview code and replace it with explicit conversion checks or permanent reference-type patterns.
