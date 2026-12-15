# instanceof and exact representation conversions

In traditional Java, `instanceof` primarily tested relationships between reference types. Starting in Java 26, a preview feature extends this check to primitive types: a program can ask whether a value converts to a target primitive type without losing information.

For example, when converting `int` to `byte`, a normal cast always produces a `byte` value, even when the original value is outside the `byte` range. The result may have its sign flipped or lose part of its data. With primitive `instanceof`, the check succeeds only if the value converts exactly; the pattern form also provides the variable holding the converted result.

## 1. Feature status across JDKs

| JDK | JEP | Status |
|---|---|---|
| Java 23 | JEP 455 | First preview |
| Java 24 | JEP 488 | Second preview |
| Java 25 | JEP 507 | Third preview |
| Java 26 | JEP 530 | Fourth preview |

On JDK 26, primitive types in patterns, `instanceof`, and `switch` are still in preview, not a final Java SE feature. The fourth preview refines the definition of unconditionally exact conversions and tightens dominance rules in `switch`. Therefore, this syntax should not be described as a standardized, stable API.

Java SE 27 documentation currently also lists JEP 532 as the fifth preview. This continues to indicate that the design is still being evaluated across preview releases. When choosing a newer JDK, check the JEP and language documentation for that exact version instead of assuming JDK 26 preview code will remain unchanged.

## 2. Difference between casting and exact conversion checks

Primitive numeric casting in Java can lose information without throwing `ClassCastException`. For example:

```java
int original = 2_345_323;
byte narrowed = (byte) original;

System.out.println(narrowed); // 107
```

The value `2_345_323` cannot be represented as a `byte`, yet the cast still performs a narrowing conversion and produces `107`. If this data represents a status code, quantity, or financial amount, silently altering the value can cause hard-to-detect bugs.

With primitive `instanceof`, a check can determine beforehand whether the conversion preserves information:

```java
int value = 42;

if (value instanceof byte) {
    System.out.println((byte) value); // 42
}
```

Here `instanceof` is used as a **type comparison operator**. It returns only `true` or `false`; it does not create a variable and does not perform a cast to assign to another variable. If you want both to test and to receive the converted value, use a type pattern:

```java
int value = 42;

if (value instanceof byte smallValue) {
    System.out.println(smallValue); // 42, type byte
}
```

The variable `smallValue` is initialized only when the conversion is exact and the `instanceof` condition succeeds. This is the preferred form when the program needs to use the target value immediately.

## 3. What is an exact conversion?

A *testing conversion* is *exact* if it produces a result without losing information and without throwing an exception. If information is lost, the conversion is *inexact*, so the check does not match.

Information can be lost in the following ways:

- **Magnitude:** the magnitude of the value changes.
- **Precision:** significant bits or fractional parts are lost.
- **Range:** the value exceeds the representable range of the target type.
- **Sign:** the sign of the value is changed or lost.

Example with narrowing from `int` to `byte`:

```java
int fits = 42;
int tooLarge = 1_000;

System.out.println(fits instanceof byte);     // true
System.out.println(tooLarge instanceof byte); // false

if (tooLarge instanceof byte b) {
    // Does not execute: 1000 cannot be represented exactly as a byte.
    System.out.println(b);
}
```

The range of `byte` is from `-128` to `127`. The value `42` is within range and is preserved; `1_000` is out of range and does not match. The check does not return an overflowed value like a cast does.

### 3.1. Widening conversions can also lose precision

Not every widening conversion is exact. For example, `int` is wider than `float` in terms of representable integer precision. `float` has 24 bits of binary precision, so it cannot represent all large `int` integers:

```java
int exactlyRepresentable = 16_777_216;
int losesPrecision = 16_777_217;

System.out.println(exactlyRepresentable instanceof float); // true
System.out.println(losesPrecision instanceof float);       // false
```

When `16_777_217` is converted to `float`, it is rounded to an adjacent value. Although this is a widening primitive conversion according to Java's conversion categories, it is not exact for that specific value.

Conversely, converting `float` to `double` is a type-wise exact widening conversion: every `float` value can be represented in `double` without losing information. Converting `long` to `double` is not always exact because `double` cannot represent every 64-bit integer value.

### 3.2. Converting from floating-point to integer

When converting `double` or `float` to an integral type, the fractional part may be discarded and the value may also fall outside the target type's range. Primitive `instanceof` succeeds only when the target value can represent the source value exactly:

```java
double whole = 12.0;
double fractional = 12.5;

if (whole instanceof int n) {
    System.out.println(n); // 12
}

System.out.println(fractional instanceof int); // false
```

`12.5` does not match `int` because dropping the fractional part loses information. Infinite values, `NaN`, out-of-range values, and signed zero must also be evaluated according to JLS exactness rules; do not replace this check with an assumption that every floating-point-to-integer cast is safe.

## 4. Using primitive patterns to receive the converted value

Patterns combine checking and binding in a single expression. This avoids repeating a cast after the check:

```java
static void printAsByte(int input) {
    if (input instanceof byte value) {
        System.out.println("Valid byte: " + value);
    } else {
        System.out.println("Cannot convert exactly to byte: " + input);
    }
}

static void printAsInt(double input) {
    if (input instanceof int value) {
        System.out.println("Valid int: " + value);
    } else {
        System.out.println("Cannot convert exactly to int: " + input);
    }
}
```

The pattern variable has the primitive type written in the pattern. The variable is in scope only along control-flow paths where the compiler proves the pattern has definitely matched, such as inside the `if` branch. That variable cannot be used after the branch if it has not been initialized on all paths.

Primitive patterns are useful when receiving numeric data from multiple sources and wanting to proceed only if the data fits the target type. They do not replace business validation: after an exact conversion, the application must still check business constraints such as non-negative quantities, maximum monetary limits, or valid identifiers.

## 5. Patterns with wrappers and null values

The extension also enables testing conversions from wrappers to primitives through unboxing. For example:

```java
Integer boxed = 42;

if (boxed instanceof int value) {
    System.out.println(value); // 42
}

Integer missing = null;
System.out.println(missing instanceof int); // false
```

When `boxed` holds an `Integer`, the value can be unboxed to `int` without losing information. When the wrapper is `null`, the check does not match; it does not throw `NullPointerException` like a direct unboxing operation would. With a broader reference source type like `Object`, the check must also verify whether the runtime object can be converted to the appropriate wrapper and then unboxed.

Do not confuse a primitive pattern with checking a wrapper class using a reference pattern:

```java
Object value = Integer.valueOf(42);

if (value instanceof Integer integerValue) {
    // Variable type is Integer; this is a stable reference type pattern.
}

if (value instanceof int primitiveValue) {
    // Variable type is int; primitive pattern is part of JDK 26 preview.
}
```

The reference type pattern in the first example has been a standard feature since earlier Java releases. The primitive type pattern in the second example requires enabling preview on JDK 26.

## 6. Distinguishing value-based exactness and unconditional exactness

The JLS uses two concepts to describe exactness:

| Concept | Meaning | Example |
|---|---|---|
| Runtime value-exact | The result of the specific conversion loses no information | `int` with value `42` converted to `byte` |
| Type-based unconditionally exact | Knowing only the source and target types suffices to conclude all values convert exactly | `byte` to `int`, `float` to `double` |
| Value-based unconditionally exact | The value is a constant expression and the compiler determines that the specific conversion is always exact | Constant `42` from `int` to `byte` |

Both *unconditionally exact* forms are important to the compiler when checking dominance and `switch` exhaustiveness. For example, converting `byte` to `int` is always exact because every `byte` value lies within the `int` range. Converting the constant `42` from `int` to `byte` is also known by the compiler to be exact at compile time, even though `int` to `byte` conversion in general is not exact for all values.

Distinguishing these two concepts makes `switch` compile errors easier to read: a pattern may not cover all values if its conversion can lose information. JDK 26 also refines dominance rules to prevent a preceding pattern from shadowing a later branch in cases where the conversion is not guaranteed exact.

## 7. Interaction with switch

Primitive patterns are part of the same preview feature and are not limited to `instanceof`. `switch` can use primitive patterns and check exact conversions when selecting a branch. Example from the Java SE 26 Language Guide:

```java
static void showFloat(float value) {
    switch (value) {
        case double widened ->
            System.out.println("double representation: " + widened);
    }
}
```

`float` to `double` is always exact, so the `double` pattern can accept every `float` value. If the pattern is changed to `case int narrowed`, the conversion can lose the fractional part or exceed the `int` range; the compiler cannot treat such a branch as covering all `float` values.

When using multiple `case` patterns, specific branches must be placed before general branches in accordance with dominance rules. A pattern cannot appear after an earlier pattern that already covers all of its values. Use `when` to add business conditions when needing to subdivide matched cases; a guard does not turn an inexact conversion into an exact one.

## 8. Compiling and running on JDK 26

Because primitive patterns, primitive `instanceof`, and `switch` extensions in JDK 26 are still in preview, preview must be enabled when compiling and running. Use the exact JDK 26 for both steps:

```bash
javac --release 26 --enable-preview PrimitiveInstanceofDemo.java
java --enable-preview PrimitiveInstanceofDemo
```

If using Maven or Gradle, configure the compiler to enable preview for the relevant source set and ensure the JVM running tests/apps also receives `--enable-preview`. Enabling only the compiler flag is insufficient if the application runs on a JVM that does not allow preview features.

Preview features are tied to a specific release. Bytecode compiled with JDK 26 preview must run on JDK 26 with `--enable-preview`; this flag cannot serve as a compatibility guarantee with JDK 25 or JDK 27. On each JDK upgrade, re-read the JEP and language documentation of the new version and recompile the source code.

If a project requires stable Java SE compatibility without preview dependencies, use explicit range checks or arithmetic conditions before casting, or keep data in a wider primitive type. Introduce primitive patterns into production only when the team accepts the preview policy, tests on the exact JDK, and is prepared to update code if the specification changes.

## 9. Rules for application

- Use `instanceof targetPrimitive variable` when you need to check and immediately receive the exactly converted value.
- Use `instanceof targetPrimitive` when you only need a true/false answer about convertibility.
- Do not use a standalone narrowing cast as a validation check; casting does not prove the value was preserved.
- For `float`/`double` data, account for fractional parts, range, `NaN`, infinity, and the sign of zero.
- With wrappers, remember that `null` does not match primitive patterns; check for null separately if missing data needs to be distinguished from mismatched types.
- Do not treat preview features as final APIs. Pin the JDK, enable preview at compile and run time, and re-verify on every version upgrade.

## References

- [JEP 530: Primitive Types in Patterns, instanceof, and switch (Fourth Preview)](https://openjdk.org/jeps/530)
- [Java SE 26 Language Guide: Primitive Types in Patterns, instanceof, and switch](https://docs.oracle.com/en/java/javase/26/language/primitive-types-patterns-instanceof-switch.html)
- [Java SE 26 Language Guide: Safe Casting with instanceof and switch](https://docs.oracle.com/en/java/javase/26/language/safe-casting-instanceof-switch.html)
- [Java SE 26 JLS Preview Specification: Exactness of Testing Conversions](https://docs.oracle.com/en/java/javase/26/docs/specs/primitive-types-in-patterns-instanceof-switch-jls.html)
- [Java Language Changes by Release: Java SE 27](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html)
