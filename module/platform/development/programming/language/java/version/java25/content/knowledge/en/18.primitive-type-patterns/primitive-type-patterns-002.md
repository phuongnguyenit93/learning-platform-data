# Primitive Type Checks and Exact Conversions with instanceof

## 1. Current Status: This Is a Discontinued Preview Feature

This lesson belongs to the **Primitive Type Patterns** chapter of the **JAVA_VERSION_JAVA25** module. The original goal in JDK 25 was to extend pattern matching so primitive values and safe numeric conversions could be checked directly inside `instanceof` expressions.

However, the status must be updated before learning the syntax:

| Milestone | JEP | Status |
| --- | --- | --- |
| JDK 23 | JEP 455 | First preview |
| JDK 24 | JEP 488 | Second preview |
| JDK 25 | JEP 507 | Third preview |
| JDK 26 | JEP 530 | Fourth preview |
| JDK 27 | JEP 532 | Fifth preview |
| 11/11/2026 | Java team announcement | Discontinued development; withdrew sixth preview proposal |
| JDK 28 | Announced plan | Removal of the feature from the JDK |

As of November 27, 2026, JDK 27 has been released and the feature can still be tried as a JDK 27 preview. However, the Java team has decided to discontinue development; the sixth preview planned for JDK 28 was withdrawn and the feature will be removed from JDK 28. Therefore, **do not build new production code on primitive patterns or primitive instanceof**. The lesson still presents JDK 25 semantics so you understand the design, can read experimental code, and know how to replace it with stable Java.

This point is especially important given the goal of learning knowledge that remains applicable: reference type checking with `instanceof` and pattern variables remains stable Java, whereas using a primitive type on the right-hand side of `instanceof` or in a type pattern is a preview feature that never became part of the standard language.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish stable reference-type `instanceof` checks from primitive type comparisons in preview.
2. Understand type patterns, pattern variables, and the conditions for a pattern match to succeed.
3. Explain testing conversions and the concept of exact conversion.
4. Distinguish runtime value-dependent exact conversions from unconditionally exact conversions.
5. Understand why `int instanceof byte` can be true or false depending on the value.
6. Recognize the impact of boxing, unboxing, null, and the static type of an expression.
7. Compile JDK 25 preview examples properly when maintaining or reproducing experimental code.
8. Write replacement production code using stable reference pattern matching, range checks, and exact conversion APIs.

## 2. Background: Stable instanceof Before Primitive Patterns

In stable Java, `instanceof` checks whether a reference value can be viewed as a target reference type. Pattern matching for `instanceof` allows declaring a variable right at the test:

```java
Object value = "Java";

if (value instanceof String text) {
    System.out.println(text.toUpperCase());
}
```

If the value refers to a `String`, the expression returns `true` and the variable `text` is initialized within its valid scope. If the value is `null` or refers to an incompatible type, the expression returns `false`.

An equivalent but more verbose style checks first and then casts:

```java
Object value = "Java";

if (value instanceof String) {
    String text = (String) value;
    System.out.println(text.toUpperCase());
}
```

Pattern matching combines the check and variable declaration, allowing the compiler to enforce flow scoping and avoid repeated casts.

### 2.1. Primitives and Wrappers Are Two Distinct Type Groups

Java has eight primitive types:

| Primitive | Wrapper |
| --- | --- |
| `boolean` | `Boolean` |
| `byte` | `Byte` |
| `short` | `Short` |
| `char` | `Character` |
| `int` | `Integer` |
| `long` | `Long` |
| `float` | `Float` |
| `double` | `Double` |

Wrappers are reference types and can hold `null`. Primitives cannot hold `null`. Therefore:

```java
Object value = Integer.valueOf(42);

if (value instanceof Integer number) {
    int primitive = number; // unboxing
    System.out.println(primitive);
}
```

This is stable Java code. It checks whether the object is an `Integer`, then unboxes the value. It does not ask whether an arbitrary numeric value can convert exactly to `int`.

For example, a `Long` object holding 42L is not an `Integer`:

```java
Object value = Long.valueOf(42L);

System.out.println(value instanceof Integer); // false
```

Even though 42 can be represented as an `int`, reference type checking still tests the runtime type identity of the object. Distinguishing this from exact numeric conversion is the foundation of this lesson.

## 3. Primitive instanceof and Primitive Type Patterns in JDK 25 Preview

JEP 507 (JDK 25, third preview) extends the testing context so an expression can be compared/converted between primitive types and reference types under defined rules. Two main forms exist:

- **Type comparison:** tests whether a value can convert exactly to the target type; declares no variable.
- **Type pattern:** tests and, if successful, initializes a pattern variable of the target type.

The following example illustrates JDK 25 preview syntax:

```java
// JDK 25 preview only — not permanent Java syntax
int quantity = 42;

if (quantity instanceof byte) {
    System.out.println("The value fits exactly in byte");
}

if (quantity instanceof byte smallQuantity) {
    System.out.println(smallQuantity);
}
```

With `quantity = 42`, converting from `int` to `byte` loses no information, so the check succeeds. If `quantity = 1000`, the value cannot be represented as `byte` without changing magnitude, so the check returns `false`. The pattern variable `smallQuantity` is initialized only in the successful match branch.

### 3.1. Type Comparison Creates No Variable

```java
int value = 1000;

if (value instanceof byte) {
    // Only knows that an exact conversion can be performed.
    // No byte variable is created.
}
```

If you need to use the converted result, a type pattern provides the variable:

```java
int value = 1000;

if (value instanceof byte small) {
    consumeByte(small);
}
```

There is no lossy cast inside the successful branch: the pattern variable's value is the value converted exactly to the target type.

### 3.2. Primitive Type Patterns Can Accept Data from Wrappers

In the preview, a testing conversion can also include unboxing and widening primitive conversion:

```java
Short boxed = Short.valueOf((short) 12);

if (boxed instanceof int number) {
    System.out.println(number); // 12
}
```

`Short` is unboxed to `short` and then widened to `int`. Neither step loses information, so the conversion is exact.

With a potentially null wrapper, the test does not throw `NullPointerException` simply due to unboxing. If the reference value is null, the check does not match:

```java
Integer boxed = null;

boolean matches = boxed instanceof int; // false
```

This is the behavior of the preview primitive testing context.

## 4. Testing Conversion and Exact Conversion

A testing context is the context in which Java checks whether a value can be compared or converted to a target type. In the JDK 25 preview, the testing context is broader than a normal assignment context in several respects; it can include identity, widening/narrowing primitive conversions, boxing, unboxing, and certain reference conversion combinations.

**Being allowed to attempt a conversion does not mean every value matches.** The compiler determines which conversion combinations are valid; the runtime determines whether the conversion is exact for a given value.

### 4.1. Exact Means No Information Loss and No Exception

According to the JDK 25 preview JLS, a testing conversion of a value is exact if the result loses no magnitude, precision, range, or sign, and throws no exception during the conversion steps.

If the conversion loses any of that information or a step throws an exception, the conversion is inexact and the check fails. Intermediate results of an inexact conversion are discarded as if the conversion never happened.

This differs from a regular numeric cast. A primitive cast can silently truncate bits, round, or saturate to the target type's bounds without throwing an exception. Preview primitive patterns match only when the value can be represented exactly.

### 4.2. Narrowing Can Be Exact for Certain Values

Example of converting `int` to `byte`:

```java
int fits = 100;
int tooLarge = 1000;

System.out.println(fits instanceof byte);      // true
System.out.println(tooLarge instanceof byte);  // false

if (fits instanceof byte small) {
    System.out.println(small); // 100
}
```

`int` has a wider range than `byte`. The conversion is a narrowing primitive conversion, yet narrowing is not always inexact: values in the range `Byte.MIN_VALUE` through `Byte.MAX_VALUE` are represented exactly.

A traditional cast yields a semantically different result:

```java
int tooLarge = 1000;
byte truncated = (byte) tooLarge;

System.out.println(truncated); // -24
```

Casting does not check whether the value fits in a byte; it keeps the low-order bits and may flip the sign. Thus, you cannot replace an exact test with a cast and assume the result is safe.

### 4.3. Widening Can Also Lose Precision

The name widening only indicates that the target type has a wider representation domain under Java's classification; it does not guarantee every value is preserved identically.

Example of `int` to `float`:

```java
int exactlyRepresentable = 16_777_216;
int roundedValue = 16_777_217;

System.out.println(exactlyRepresentable instanceof float); // true
System.out.println(roundedValue instanceof float);         // false
```

IEEE 754 `float` has 24 bits of significand precision (including the implicit bit), so it cannot represent every consecutive integer at all magnitudes. `16_777_216` is representable; `16_777_217` rounds to a different float value. Even though converting `int` to `float` is a widening primitive conversion, a specific value may be inexact.

Similarly, `long` to `double` is not always exact. `double` has 53 bits of significand precision; not every integer above \(2^{53}\) is represented exactly.

### 4.4. Floating-Point to Integral Is Exact Only When Nothing Is Lost

Converting a floating-point value to an integral type can truncate the fractional part, saturate at bounds, or apply special rules for NaN/infinity. In a testing conversion, lossy cases do not match:

```java
double whole = 12.0;
double fraction = 12.5;
double nan = Double.NaN;
double infinity = Double.POSITIVE_INFINITY;
double negativeZero = -0.0d;

System.out.println(whole instanceof int);         // true
System.out.println(fraction instanceof int);      // false
System.out.println(nan instanceof int);           // false
System.out.println(infinity instanceof int);      // false
System.out.println(negativeZero instanceof int);  // false
```

`12.0` can be represented exactly as `int`. `12.5` loses its fractional part if converted to an integral type. NaN and infinity have no corresponding integral value. Converting `-0.0` to integer 0 loses the negative sign of zero, so it is not exact under preview rules.

### 4.5. Multi-Step Conversions Must Be Exact at Every Step

A testing conversion may consist of multiple component conversions. If even a single step is inexact or throws an exception, the entire test fails to match.

Example of `Short` to `int`:

```java
Short value = 123;

if (value instanceof int number) {
    // unboxing: Short -> short
    // widening: short -> int
    System.out.println(number);
}
```

Unboxing produces a primitive `short`; widening to `int` preserves the value. Both steps are exact, so the pattern match succeeds.

### 4.6. Why Not Check Using a Simple Round-Trip Cast?

A common technique is casting to the target type, casting back, and comparing. This approach does not always detect information loss because the two conversions can cancel out each other's distortion.

Example of `byte` to `char`:

```java
byte value = -128;

char converted = (char) value;
byte roundTrip = (byte) converted;

System.out.println(roundTrip == value); // true
System.out.println((int) converted);    // 65408
```

The round-trip returns -128, so the comparison appears to prove the conversion is safe. However, `char` is an unsigned 16-bit integer; the converted value is 65408, no longer -128. Magnitude and sign information changed.

The preview JLS uses an intermediate type called the **exactly promoted type** to compare the original and converted values in a common domain capable of representing both. For `byte` and `char`, the intermediate type is `int`:

```java
byte value = -128;
char converted = (char) value;

boolean exact = (int) converted == (int) value;
System.out.println(exact); // false
```

Do not write your own generic round-trip cast function for arbitrary pairs of numeric types. Exactness rules must account for IEEE 754, signed/unsigned representations, overflow, and the appropriate intermediate type.

## 5. Always-Exact Conversions vs. Value-Dependent Exact Conversions

The JDK 25 preview JLS distinguishes two concepts:

- **Exact testing conversion:** exact only for certain values at runtime. For example, `int` to `byte` is exact for 100 but not for 1000.
- **Unconditionally exact testing conversion:** proven exact for every value of the source type; the compiler knows this at compile time.

The unconditionally exact categories in the JDK 25 preview include:

1. Identity conversion.
2. Exact widening primitive conversion.
3. Widening reference conversion.
4. Boxing conversion.
5. Boxing conversion followed by widening reference conversion.

Example where `byte` to `int` is always exact:

```java
byte small = 10;

if (small instanceof int value) {
    System.out.println(value);
}
```

Conversely, `int` to `byte` is exact only depending on value, so it is not unconditional. This distinction matters to the compiler when checking pattern dominance and switch exhaustiveness: a pattern can be treated as covering all values of the source type only if the conversion is unconditionally exact.

**Version note:** JDK 26 revised the terminology and unconditional exactness rules in the fourth preview; JDK 27 continued with the fifth preview. Do not retroactively apply all rules of later previews to JDK 25. When reading experimental code, always check the exact JDK/source release used to compile it.

## 6. Testing JDK 25 Preview Code Properly

Primitive types in patterns, `instanceof` and `switch` is a preview feature in JDK 25. To reproduce the lesson's examples with JDK 25, both the compiler and JVM must enable preview:

```bash
javac --enable-preview --release 25 PrimitiveInstanceofPreview.java
java --enable-preview PrimitiveInstanceofPreview
```

`--release 25` selects the Java 25 language/API target; `--enable-preview` enables preview features for that release. Adding the flag only at compile time or only at run time is insufficient.

### 6.1. Preview Bytecode Is Tied to the Compiled Release

Preview features are shipped to gather feedback and may change or be withdrawn. Class files compiled with a release's preview run only on the JVM corresponding to that release; do not treat preview bytecode as a cross-JDK compatible artifact.

For example, experimental code compiled with JDK 25 must run on JDK 25 with `--enable-preview`. JDK 27 has the fifth preview and may have semantic differences from JDK 25; recompile on JDK 27 if you need to test that version. Do not try to run JDK 25 preview class files as a Java 27 artifact.

### 6.2. Verifying the Toolchain Version

```bash
java --version
javac --version
```

In Maven/Gradle, compiler release and preview flags must be applied consistently across compile/test/run. If an IDE uses a different JDK than the terminal, compilation results can differ. For production code, do not enable preview merely to use syntax that has been announced for removal from Java.

### 6.3. Preview Features Are Not Stable APIs

A preview is not like a deprecated API:

- A deprecated API still belongs to the platform, though it carries a warning or removal roadmap.
- A preview feature is not yet locked in as a permanent part of Java SE; the design can change or disappear.
- When a preview is withdrawn, code relying on that syntax must be rewritten to compile on newer releases.

Therefore, the preview examples in this lesson are useful only for reading/evaluating code compatible with JDK 25/26/27. Do not use them as a coding standard for new production services.

## 7. Writing Production Code in Stable Java

Business goals typically fall into one of two distinct tasks:

1. Checking whether an object belongs to a specific reference type.
2. Converting a numeric value to a narrower type without losing information.

Stable Java already has clear ways to accomplish both goals; primitive instanceof is unnecessary.

### 7.1. Checking Wrappers with Reference Patterns

If the input is `Object` and the contract accepts only `Integer`:

```java
static int requireInteger(Object value) {
    if (value instanceof Integer number) {
        return number;
    }
    throw new IllegalArgumentException("Expected an Integer");
}
```

This is permanent pattern matching for instanceof. It checks the exact object type while treating `null` as non-matching.

Do not confuse this with checking "whether a value fits in an int." A `Long` containing 42L is still not an `Integer`. If an API accepts multiple `Number` types, define an explicit conversion policy rather than implicitly relying on wrapper classes.

### 7.2. Using Number with Contract-Driven Conversion

`Number` provides `intValue()`, `longValue()`, `floatValue()`, and `doubleValue()`. These methods are appropriate when the contract allows conversion per each wrapper's rules, but they **do not guarantee exactness**. They can truncate fractional parts or lose range/precision.

Example:

```java
Number value = Long.valueOf(4_000_000_000L);

int truncated = value.intValue();
System.out.println(truncated); // -294967296
```

If inputs can exceed the target type's range, do not call `intValue()` and treat the result as safe. Use an exact API or check range bounds before casting.

### 7.3. Using Math.toIntExact for long to int

`Math.toIntExact(long)` is a stable Java API for converting `long` to `int` with overflow detection:

```java
long valid = 2_000_000_000L;
long overflow = 4_000_000_000L;

int a = Math.toIntExact(valid); // succeeds
int b = Math.toIntExact(overflow); // ArithmeticException
```

If the value exceeds `Integer.MIN_VALUE` or `Integer.MAX_VALUE`, the method throws `ArithmeticException`. This is the clear choice when you need exact conversion from a 64-bit integer to 32-bit.

### 7.4. Range Checking Before Converting int to byte

`Math.toIntExact` solves only `long → int`. For `int → byte`, you can write a range-checking helper:

```java
static byte toByteExact(int value) {
    if (value < Byte.MIN_VALUE || value > Byte.MAX_VALUE) {
        throw new ArithmeticException("Value does not fit in byte");
    }
    return (byte) value;
}
```

After verifying the range, the cast is safe because every value within byte bounds is represented accurately.

### 7.5. Converting double to int with an Explicit Policy

If business logic requires an exact integer, you must reject NaN, infinity, fractional parts, overflow, and also negative zero if the contract treats the sign of zero as information:

```java
static int toIntExact(double value) {
    if (!Double.isFinite(value)
            || value < Integer.MIN_VALUE
            || value > Integer.MAX_VALUE
            || value != Math.rint(value)) {
        throw new ArithmeticException("Value is not an exact int");
    }

    int result = (int) value;

    // Compare bits to detect -0.0, because -0.0 == 0.0 is true.
    if (Double.doubleToRawLongBits((double) result)
            != Double.doubleToRawLongBits(value)) {
        throw new ArithmeticException("Conversion changes the value");
    }

    return result;
}
```

This is a policy helper for cases requiring a double value that is exactly representable as an int. If business logic permits rounding, explicitly define the rounding mode and use `Math.round`, `Math.rint`, or `BigDecimal` per the contract; do not cast and implicitly accept truncation.

### 7.6. Using BigDecimal for Business Decimal Numbers

For currency, taxes, or decimal values requiring exactness, use `BigDecimal` rather than trying to convert through `float`/`double`:

```java
BigDecimal amount = new BigDecimal("123.00");

int wholeUnits = amount.intValueExact(); // 123

BigDecimal fractional = new BigDecimal("123.45");
// fractional.intValueExact() throws ArithmeticException
```

`BigDecimal.intValueExact()` requires the value to have no fractional part and to fit within the `int` range. `longValueExact()` has the same rule for `long`. When parsing monetary amounts, use decimal strings or an exact decimal source; do not construct from a double calculation if decimal representation must be preserved.

## 8. Static Types, Generics, and Record Patterns in Preview

### 8.1. The Static Type of an Expression Affects Conversion

In the JDK 25 preview, the compiler does not inspect only the runtime type of the object. The static/inferred type of the expression also determines which testing conversions are valid.

Example from the preview JLS:

```java
List<Short> values = List.of((short) 7);

if (values.get(0) instanceof int number) {
    System.out.println(number); // 7
}
```

The inferred type of `values.get(0)` is `Short`. The testing conversion is unboxing `Short → short` followed by widening `short → int`. Both are exact.

Do not simplify the example to a raw `List` and assume the result will be the same. When the static type is just `Object`, different narrowing reference and unboxing rules apply; the compiler cannot assume the element is a `Short` merely because a particular run returns Short. This is why generics and type erasure must be understood when reading preview semantics.

### 8.2. Primitive Patterns in Record Patterns

JEP 507 also allows primitive type patterns to appear in record component patterns. Illustrative example:

```java
record Measurement(short raw, long sequence) {}

static void inspect(Object value) {
    if (value instanceof Measurement(int raw, long sequence)) {
        System.out.println(raw);
        System.out.println(sequence);
    }
}
```

The `raw` component has type `short` while the pattern declares `int`; the conversion `short → int` is exact widening. Record patterns and reference pattern matching are already part of modern Java, but **the primitive component pattern in this example still depends on the withdrawn preview feature**. For production code, use the original component type or convert explicitly inside the method body.

### 8.3. Scope of a Pattern Variable

When a pattern matches successfully in an `&&` condition, the pattern variable can be used on the right-hand side and inside the corresponding branch:

```java
int value = 42;

if (value instanceof byte small && small > 0) {
    System.out.println(small);
}
```

This is a preview example. Flow scoping of pattern variables ensures the compiler guarantees the variable is read only where it is definitely initialized. Do not assume the variable exists in every branch after an `instanceof` expression; scoping rules remain governed by flow analysis.

## 9. Replacement Patterns for Common Scenarios

| Need | Stable Java to Use |
| --- | --- |
| Check if object is Integer | `value instanceof Integer i` |
| Check if object is a Number | `value instanceof Number n` then apply policy |
| Convert long to int and detect overflow | `Math.toIntExact(longValue)` |
| Convert BigInteger to exact int | `bigInteger.intValueExact()` |
| Convert BigDecimal to int with no fraction | `bigDecimal.intValueExact()` |
| Convert int to byte | Check `Byte.MIN_VALUE`/`Byte.MAX_VALUE` before casting |
| Convert double to exact int | Check finite, integral, range, and representation round-trip |
| Handle monetary amounts | Use `BigDecimal`, not `float`/`double` |

### 9.1. Converting Number via a Type Allowlist

If an API accepts `Number`, you can explicitly define the supported wrappers/numeric types:

```java
import java.math.BigDecimal;
import java.math.BigInteger;
import java.util.Objects;

// Method body inside a utility class; toIntExact(double) is in section 7.5.
static int toIntExact(Number value) {
    Objects.requireNonNull(value, "value");

    if (value instanceof Integer i) {
        return i;
    }
    if (value instanceof Short s) {
        return s.intValue();
    }
    if (value instanceof Byte b) {
        return b.intValue();
    }
    if (value instanceof Long l) {
        return Math.toIntExact(l);
    }
    if (value instanceof BigInteger bi) {
        return bi.intValueExact();
    }
    if (value instanceof BigDecimal bd) {
        return bd.intValueExact();
    }
    if (value instanceof Double d) {
        return toIntExact(d);
    }
    if (value instanceof Float f) {
        return toIntExact(f.doubleValue());
    }

    throw new IllegalArgumentException(
            "Unsupported numeric type: " + value.getClass().getName());
}
```

This helper has a clear policy: it accepts the listed numeric types and rejects other `Number` implementations. It does not blindly call `Number.intValue()`. In a real system, a different policy may be chosen, such as allowing rounding; in that case, name the method accordingly and document the rounding rule.

### 9.2. Avoiding Lossy Conversion Patterns

Do not use the following patterns when exactness is required:

```java
// Can overflow and flip sign:
byte b = (byte) someInt;

// Can lose fractional parts, overflow, or turn NaN into 0:
int i = (int) someDouble;

// Can lose precision:
float f = someInt;

// Does not prove exact conversion:
boolean looksSafe = (int) (byte) someInt == someInt;
```

If business logic permits data loss, document the intended behavior clearly. For example, casting to extract the low 8 bits can be valid in binary protocol handling, but that is intentional truncation rather than exact conversion.

## 10. Troubleshooting and Upgrade Decisions

| Symptom | Cause | Resolution |
| --- | --- | --- |
| `javac` reports preview feature disabled | Preview not enabled or wrong JDK release | Use matching JDK release and `--enable-preview` at compile/run |
| Compiles on JDK 25, fails on JDK 27 with same flags | Preview flags are bound to the current release; JDK 27 has fifth preview | Recompile with `--release 27` and evaluate changes; do not reuse preview bytecode |
| `instanceof byte` returns false | Value not exactly representable in byte | Validate range and value before casting |
| `int instanceof float` false despite widening | int value rounds when represented as float | Check precision, not just the label "widening" |
| Null wrapper fails to match | Null cannot unbox to primitive | Use null check or reference pattern |
| `Number.intValue()` returns negative/wrong result | Overflow or inexact narrowing | Use `Math.toIntExact`, `BigInteger/BigDecimal.intValueExact`, or range validation |
| Round-trip cast returns true yet data changed | Two narrowing conversions can mask loss | Do not use general round-trip; use exact APIs or explicit conversion rules |
| Preview source fails to run on another JDK | Preview class files are bound to their release | Recompile with target release; better yet, migrate to stable Java |

### 10.1. Roadmap for Handling Existing Preview Code

If a codebase already uses primitive patterns from JDK 25/26/27:

1. Identify the exact JDK and preview release the code was compiled with.
2. Locate all expressions with a primitive on the right-hand side of `instanceof`, primitive type patterns in `switch`, and nested record patterns.
3. Classify the intent: wrapper type checking, numeric range checking, or lossless/lossy conversion.
4. Replace type checks with stable reference patterns when the contract requires a specific wrapper.
5. Replace numeric conversions with `Math.toIntExact`, `BigInteger/BigDecimal.intValueExact`, or range/integrality validation.
6. Add tests for range boundaries, overflow, fractional values, NaN, infinity, negative zero, and null.
7. Remove `--enable-preview` if no other preview features remain in the project.

You do not need to rewrite a wrapper check that already uses the stable `instanceof Integer i` syntax. Only syntax involving primitive testing/patterns needs migration.

## 11. Practice Exercises and Self-Assessment Questions

### Exercise 1 — Distinguishing Type Checks from Value Checks

For each input, identify the business question that needs answering:

- Does the `Object` refer to an `Integer`?
- Does the `Long` fall within the `int` range?
- Is the `double` a finite integer exactly representable as `int`?
- Does the `int` fall within the `byte` range?

Write each case using the appropriate stable Java API. Do not use primitive `instanceof` in production code.

### Exercise 2 — Testing Overflow

Write tests for `Math.toIntExact(long)` with:

- `Integer.MIN_VALUE` and `Integer.MAX_VALUE` as `long`.
- A value smaller than `Integer.MIN_VALUE`.
- A value larger than `Integer.MAX_VALUE`.

Verify that the two boundaries succeed and the two out-of-range cases throw `ArithmeticException`.

### Exercise 3 — Testing double to int

Use the `toIntExact(double)` helper in section 7.5 to test:

- `12.0` and `-12.0`.
- `12.5`.
- `Double.NaN` and both infinity values.
- `-0.0`.
- `Integer.MAX_VALUE + 1.0d`.

Record which cases are accepted and why. If business logic wants rounding instead of exact conversion, write a separate method with an agreed rounding rule.

### Exercise 4 — Migrating from Preview

Suppose legacy code has:

```java
if (input instanceof byte small) {
    save(small);
}
```

Replace it with the `toByteExact(int)` helper or a domain data type whose constructor validates the range. Add tests for `-128`, `127`, `-129`, and `128`. Do not replace it with a bare cast.

### Self-Assessment Questions

1. What does `instanceof Integer i` check in stable Java?
2. How does primitive type comparison in the JDK 25 preview differ from reference type comparison?
3. Why can `int instanceof byte` be true for some values and false for others?
4. Which properties must an exact testing conversion preserve?
5. Why can widening `int → float` still be inexact?
6. Why does `-0.0 instanceof int` fail to match in the preview?
7. Why is a round-trip cast not a general exactness check?
8. How does unconditionally exact differ from runtime value-dependent exactness?
9. Why can `Short` unbox and widen to `int` in the preview example?
10. Which flags does JDK 25 require to compile and run a preview feature?
11. Why is a preview class file of one release not a compatible artifact for another release?
12. Which API should be used for `long → int` conversion with overflow detection?
13. Why does `Number.intValue()` not guarantee exactness?
14. What is the current status of primitive patterns and the JDK 28 roadmap?

## 12. Checklists and References

### 12.1. Checklist When Reading Primitive-Pattern Preview Code

- [ ] Identify whether the code was compiled with JDK 25, 26, or 27; do not mix rules across preview releases.
- [ ] Determine whether the expression uses type comparison or a type pattern.
- [ ] Check the static type of the expression, including generics and boxing/unboxing.
- [ ] Verify whether the conversion is permitted at compile time.
- [ ] Check runtime value exactness: magnitude, precision, range, sign, and exceptions.
- [ ] Account for null before unboxing a wrapper.
- [ ] Do not use primitive patterns as a foundation for new production code.
- [ ] Have a plan to replace preview syntax before upgrading the JDK.

### 12.2. Checklist for Production Code

- [ ] Use the reference pattern `instanceof Wrapper value` when verifying an exact wrapper class.
- [ ] Use `Math.toIntExact` for `long → int`.
- [ ] Use `BigInteger.intValueExact` or `BigDecimal.intValueExact` when the source is a large integer or decimal.
- [ ] For conversions without a dedicated exact API, check range, finiteness, and fractional parts before casting.
- [ ] Do not rely on `Number.intValue()` when overflow or precision loss must be detected.
- [ ] Include tests for boundaries, overflow, fractional values, NaN, infinity, negative zero, and null.
- [ ] Do not enable `--enable-preview` in production builds just to keep primitive patterns.

### 12.3. References

- [JEP 507 — Primitive Types in Patterns, instanceof, and switch (Third Preview)](https://openjdk.org/jeps/507): preview scope in JDK 25.
- [Oracle Java SE 25 — JLS Preview Specification](https://docs.oracle.com/en/java/javase/25/docs/specs/primitive-types-in-patterns-instanceof-switch-jls.html): testing contexts, exact testing conversions, unconditionally exact conversions, pattern matching, and `instanceof` in JDK 25.
- [JEP 530 — Primitive Types in Patterns, instanceof, and switch (Fourth Preview)](https://openjdk.org/jeps/530): changes in the JDK 26 preview; refer to this only when reading code targeting that release.
- [JEP 532 — Primitive Types in Patterns, instanceof, and switch (Fifth Preview)](https://openjdk.org/jeps/532): JDK 27 preview status.
- [JDK 27 is Now Available](https://inside.java/2026/09/15/jdk-27-available/): confirms JDK 27 and primitive patterns fifth preview.
- [Withdrawing the Primitive Patterns Preview Feature](https://inside.java/2026/11/11/withdraw-primitive-patterns-preview/): announcement of discontinuation, withdrawal of the sixth preview proposal, and planned removal from JDK 28.
- [JEP 12 — Preview Features](https://openjdk.org/jeps/12): purpose, limitations, and usage of preview features.
- [Java SE API — Math.toIntExact](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Math.html#toIntExact(long)): converts long to int and detects overflow.
- [Java SE API — BigInteger.intValueExact](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/BigInteger.html#intValueExact()): converts BigInteger to int if lossless.
- [Java SE API — BigDecimal.intValueExact](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/BigDecimal.html#intValueExact()): converts BigDecimal to int if exact and in range.

**Conclusion:** JDK 25 introduced primitive type patterns and primitive `instanceof` as a third preview, featuring exact testing conversion so matches succeed only when conversion loses no information. The feature continued in preview in JDK 26 and JDK 27, but the Java team announced discontinuation on November 11, 2026 and scheduled its removal from JDK 28. Therefore, understand the semantics to read/migrate preview code; for new code, use stable reference patterns and exact conversion APIs such as `Math.toIntExact`, `BigInteger.intValueExact`, and `BigDecimal.intValueExact` along with explicit range checks.
