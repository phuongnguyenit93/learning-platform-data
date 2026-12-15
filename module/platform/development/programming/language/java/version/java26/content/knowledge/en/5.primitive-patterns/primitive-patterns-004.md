# Type patterns with primitive types

*Version status as of 2026-11-27.*

Java 26 extends pattern matching so that a type pattern can declare a variable of a primitive type such as `int`, `double`, or `boolean`. Consequently, `instanceof` and `switch` can test whether a value converts exactly to the target type while simultaneously binding the result to a pattern variable. This feature is specified in **JEP 530 – Primitive Types in Patterns, instanceof, and switch (Fourth Preview)**.

This remains a preview language feature in Java 26, not stable Java SE syntax. Java 27 continues the fifth preview under JEP 532; Oracle documentation notes no significant semantic changes compared to the Java 26 version. Therefore, clearly specify the JDK used to compile and run any examples containing primitive type patterns.

## 1. What is a primitive type pattern?

A type pattern consists of a type and a pattern variable. When a value matches the pattern, Java initializes the pattern variable with the value converted to the declared type.

With reference types, the familiar syntax is:

```java
Object value = "Java";

if (value instanceof String text) {
    System.out.println(text.toUpperCase());
}
```

Java 26 allows using primitive types in type patterns:

```java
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
```

Output:

```text
float: 1000.01
double: 1000.010009765625
```

The pattern `float f` matches because the value is already a `float`. The pattern `double d` also matches because converting from `float` to `double` preserves the exact binary value of the `float`. The pattern `int i` does not match because converting from `float` to `int` drops the fractional part.

Note that `1000.01f` was already rounded to the `float` format when the variable was initialized. Converting that `float` value to `double` does not restore the original decimal number; it simply represents the exact binary value stored in the `float` variable.

Primitive types that can appear in type patterns include:

| Type | Meaning |
|---|---|
| `boolean` | True or false value |
| `byte` | 8-bit signed integer |
| `short` | 16-bit signed integer |
| `char` | UTF-16 code unit, 16-bit unsigned value |
| `int` | 32-bit signed integer |
| `long` | 64-bit signed integer |
| `float` | 32-bit floating-point number |
| `double` | 64-bit floating-point number |

A primitive type pattern is not a runtime class check of an object like `instanceof String s`. With primitive values, Java checks the convertibility of the value to the target type and matches only when that conversion is exact.

## 2. Matching rule: conversion must be exact

A value matches a type pattern when it can be converted to the declared type without losing information and without throwing an exception. This is the most important point when using primitive type patterns.

Example with a narrowing conversion from `int` to `byte`:

```java
static void printByteIfSafe(int value) {
    if (value instanceof byte b) {
        System.out.println("byte value: " + b);
    } else {
        System.out.println("Outside byte range or cannot convert exactly");
    }
}

public static void main(String[] args) {
    printByteIfSafe(42);
    printByteIfSafe(2345323);
}
```

Output:

```text
byte value: 42
Outside byte range or cannot convert exactly
```

The number `42` can be represented exactly as a `byte`, so the pattern matches. The number `2345323` lies outside the `byte` range, so the pattern does not match. There is no silent overflowing cast like writing `(byte) value`.

This differs from a regular cast:

```java
int value = 2345323;

byte narrowed = (byte) value;
System.out.println(narrowed); // 107
```

A primitive cast can still lose information without throwing `ClassCastException`. A primitive type pattern checks beforehand whether the value can be converted exactly, and only then provides the converted pattern variable.

### Example with floating-point numbers

Some conversions classified as widening can still lose precision. For example, `int` to `float` does not preserve all `int` values exactly:

```java
static void checkFloat(int value) {
    if (value instanceof float f) {
        System.out.println("Exact conversion: " + f);
    } else {
        System.out.println("Cannot represent exactly as float");
    }
}

public static void main(String[] args) {
    checkFloat(1234);
    checkFloat(1234567890);
}
```

The value `1234` can be represented exactly as a `float`, so it matches. The value `1234567890` cannot be represented exactly as a `float`, so the pattern does not match. The term *widening* refers only to value range according to Java's conversion rules; it does not guarantee that all significant bits are preserved.

Some common cases:

| Conversion | Condition for pattern match |
|---|---|
| `int` to `long` | Always exact |
| `float` to `double` | Always exact for the current `float` value |
| `int` to `float` | Only when the specific value is represented exactly as `float` |
| `double` to `float` | Only when the specific value loses neither precision nor range |
| `int` to `byte` | Only when the value is within the `byte` range |
| `float` to `int` | Only when the conversion loses no fractional part, range, or other information |

Do not rely solely on the names widening/narrowing to predict the outcome. Pattern rules are based on the exactness of the conversion for the actual runtime value.

## 3. Using primitive type patterns with instanceof

Before Java 26, `instanceof` primarily checked compatibility relationships between reference types. With JEP 530, this operator can test conversions between primitive types, and pattern matching can declare primitive pattern variables.

Example of checking a safe conversion:

```java
static void printIfNarrowingIsSafe(int value) {
    if (value instanceof byte b) {
        System.out.println("byte = " + b);
    }
}
```

Here `instanceof byte b` does two things:

1. Checks whether `value` converts exactly to `byte`.
2. If so, initializes the pattern variable `b` with type `byte` for use in the true branch.

Multiple patterns can be used to classify by representability:

```java
static String smallestIntegralType(int value) {
    if (value instanceof byte b) {
        return "byte: " + b;
    }

    if (value instanceof short s) {
        return "short: " + s;
    }

    if (value instanceof char c) {
        return "char: " + (int) c;
    }

    return "int: " + value;
}
```

The order of checks matters because type ranges overlap. For example, a small value might convert exactly to `byte`, `short`, `char`, and `int`. When checking narrower types first, the program selects the narrowest representation among the listed cases. If you want to classify according to different business rules, order the patterns accordingly and document the criteria clearly.

### Distinguishing type comparison and pattern matching

Java 26 also allows using `instanceof` with primitive types in a test-only form:

```java
int value = 42;

if (value instanceof byte) {
    System.out.println("Can convert exactly to byte");
}
```

The form `value instanceof byte` only returns a boolean. It does not create a `byte` variable and does not perform a conversion to supply the result to the body. If you need to use the converted value, use a type pattern:

```java
if (value instanceof byte b) {
    System.out.println("Value after check: " + b);
}
```

The second form avoids repeating a cast and binds the use of the converted value to the safety check condition.

## 4. Pattern variables and scope

A pattern variable is initialized only when the pattern matches. Java applies flow scoping rules: a pattern variable can only be referenced in locations where the compiler can prove that the pattern has matched.

Example:

```java
int value = 100;

if (value instanceof byte b) {
    // b exists only in this branch
    System.out.println(b);
}

// Cannot reference b here.
```

It can be combined with short-circuit conditional operators:

```java
int value = 100;

if (value instanceof byte b && b > 0) {
    System.out.println("Positive byte: " + b);
}
```

If the pattern does not match, the right-hand side of `&&` is not evaluated, so `b` cannot be used uninitialized. With `||`, pay attention to flow scoping: a pattern variable cannot be used in a branch where the pattern might have failed.

Name pattern variables according to business meaning, such as `port`, `smallValue`, or `exactFloat`. Avoid overly generic names that make it unclear whether the variable holds the original type or the converted type.

## 5. Combining primitive type patterns with switch

JEP 530 extends `switch` so that the selector can be a primitive type, including `long`, `float`, `double`, and `boolean`. A type pattern can convert the selector to another type if the conversion is exact.

Example of classifying a `double` value by the primitive type that can represent it exactly:

```java
static String classify(double value) {
    return switch (value) {
        case byte b  -> "byte: " + b;
        case short s -> "short: " + s;
        case int i   -> "int: " + i;
        case long l  -> "long: " + l;
        case float f -> "float: " + f;
        case double d -> "double: " + d;
    };
}
```

Narrower patterns come first because they only match a subset of values representable exactly. The pattern `double d` at the end covers all values of the `double` selector, ensuring the switch expression is exhaustive. For `42.0d`, the pattern `byte b` matches first; for `42.5d`, integral types and `float` only match if their corresponding conversion preserves the exact value. If no narrower type matches, `double d` receives the value.

Another example using a `when` guard to classify floating-point numbers:

```java
static String describe(float value) {
    return switch (value) {
        case float f when Float.isNaN(f) -> "NaN";
        case float f when f < 0.0f -> "negative";
        case 0.0f -> "zero";
        case float f -> "positive";
    };
}
```

The pattern `float f` matches every value of a `float` selector. The first two branches use guards to check additional conditions. The final pattern catches the remaining values, making the switch expression exhaustive. Guarded branches do not cover the entire value domain on their own because the `when` condition can evaluate to false.

## 6. Wrapper types, unboxing, and null

Primitive type patterns are also useful when working with wrappers. For example, an `Integer` value can be unboxed to test and initialize a pattern variable of type `int` if the conversion is exact:

```java
Integer boxed = 42;

if (boxed instanceof int value) {
    System.out.println(value + 1);
}
```

When the source is a reference type, the required conversion may include a reference type check and unboxing. If the reference is `null`, the primitive pattern does not match; the `if` branch does not execute. There is no automatic unboxing of `null` into a primitive causing a `NullPointerException` during pattern matching.

Example of handling nullable wrapper data:

```java
Integer boxed = readOptionalInteger();

if (boxed instanceof int value) {
    process(value);
} else {
    handleMissingOrWrongValue();
}
```

If the static type of the variable is a specific wrapper, the compiler knows the required unboxing. If the source has type `Object`, the check also depends on whether the runtime value can be converted safely through the corresponding wrapper type. Always inspect the static type of the source expression when analyzing a pattern, especially with generic types and type erasure.

## 7. Changes and limitations to remember in Java 26

JEP 530 is the fourth preview of the feature, following previews in Java 23, Java 24, and Java 25. Java 26 introduces important adjustments regarding unconditional exactness and dominance rules in `switch`.

- **Exact testing conversion:** a conversion tested at runtime is considered a match only if the result loses no information. This applies to both widening conversions that may lose precision and narrowing conversions.
- **Unconditionally exact conversion:** some conversions are proven exact for all values of the source type; others are only exact for a specific constant expression. This concept affects switch exhaustiveness and dominance.
- **Dominance:** a preceding pattern must not make a subsequent pattern unreachable. Because a primitive pattern may match a wider or narrower set of values depending on the conversion, case ordering and JLS dominance rules must be checked.
- **Primitive and reference are not identical:** primitive patterns test value conversions; reference patterns test objects and runtime types. Do not assume the pattern rules for `String s` apply identically to `int i`.

In Java 27, the feature continues as a fifth preview (JEP 532), and Oracle documentation notes no significant semantic changes compared to Java 26. Even so, preview code must still be compiled and run with the exact JDK of the corresponding release.

## 8. Compiling and running with the right JDK

Because primitive type patterns are still in preview, preview must be enabled in both the compiler and runtime. The example below uses JDK 26:

```bash
javac --enable-preview --release 26 -d out PrimitivePatternDemo.java
java --enable-preview -cp out PrimitivePatternDemo
```

If testing on JDK 27, you must compile and run using JDK 27:

```bash
javac --enable-preview --release 27 -d out27 PrimitivePatternDemo.java
java --enable-preview -cp out27 PrimitivePatternDemo
```

Do not use class files compiled with JDK 26 preview to run on JDK 27 or vice versa. `--enable-preview` is not a switch to run an old preview on a new runtime; preview features are tied to a specific release.

Notes for configuring IDEs and pipelines:

- Set the language level and compiler JDK to the target release.
- Enable preview features for both compile and run configurations.
- For Maven, Gradle, or IDEs, verify that the respective configuration passes preview flags to both the compiler and the JVM running tests.
- Do not enable preview for an entire product simply because an educational example needs it; isolate experimental code and define a replacement plan if the feature changes.
- When the feature becomes final in a future JDK, re-check the JLS and remove preview flags according to that release's instructions. Do not assume preview syntax stabilizes automatically without verification.

## 9. When should you use it?

Primitive type patterns are suitable when a program needs to verify a safe numeric conversion before using the converted value, especially at data boundaries, decoders, value classifiers, or storage-type selection logic.

For example, when receiving an integer from a data source and wanting to choose the smallest type that preserves the value, patterns help avoid overflowing casts:

```java
static Object compactNumber(int value) {
    if (value instanceof byte b) {
        return b;
    }
    if (value instanceof short s) {
        return s;
    }
    if (value instanceof char c && value >= 0) {
        return c;
    }
    return value;
}
```

This example only illustrates the type-selection technique; in real applications, consider whether `char` suits the data's semantics. `char` is an unsigned UTF-16 code unit, not a general-purpose integer type to replace `short`.

There is no need to use primitive patterns for simple conversions already proven safe at compile time, such as assigning `int` to `long`. It is most useful when the outcome depends on runtime values and when both testing and conversion need to be expressed in a single clear construct.

## References

1. [JEP 530 – Primitive Types in Patterns, instanceof, and switch (Fourth Preview)](https://openjdk.org/jeps/530)
2. [Oracle Java SE 26 – Type Patterns with Primitive Types](https://docs.oracle.com/en/java/javase/26/language/type-patterns.html)
3. [Oracle Java SE 26 – Safe Casting with instanceof and switch](https://docs.oracle.com/en/java/javase/26/language/safe-casting-instanceof-switch.html)
4. [Oracle Java SE 26 – Primitive Types in Patterns, instanceof, and switch](https://docs.oracle.com/en/java/javase/26/language/primitive-types-patterns-instanceof-switch.html)
5. [Java Language Specification, Java SE 26 – Primitive Types in Patterns, instanceof, and switch (Fourth Preview)](https://docs.oracle.com/en/java/javase/26/docs/specs/primitive-types-in-patterns-instanceof-switch-jls.html)
6. [Oracle Java Language Changes by Release – Java SE 27 (Fifth Preview)](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html)
7. [JEP 532 – Primitive Types in Patterns, instanceof, and switch (Fifth Preview)](https://openjdk.org/jeps/532)
