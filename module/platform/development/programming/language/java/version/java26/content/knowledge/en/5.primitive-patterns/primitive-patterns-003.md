# Numeric conversion problem with accuracy checking

## Objectives

After this lesson, you can:

- Recognize when a numeric type conversion may lose range, precision, or sign.
- Distinguish widening conversions from truly exact conversions.
- Use JDK 26 primitive patterns to experiment with safe conversion checks within preview scope.
- Analyze cases converting `int` to `byte`, `double` to `int`, and `long` to `double`.
- Write stable checks for production applications without depending on preview features.

## 1. Real-world problem

A system receives numeric values from APIs, CSV files, sensors, or databases. The source data might be `long`, `double`, or a generic type, whereas the target field can only store `byte`, `int`, or `long`.

Examples:

- A status code needs to be stored as a `byte`, but the input data is an `int`.
- A quantity received from JSON is a `double`, while business logic requires an `int` integer.
- A large ID is converted from `long` to `double` for calculation or display, but it is necessary to know whether digits are lost.

Direct casting can alter data without throwing an exception. If the application writes truncated or rounded values to the database, errors can propagate into reports, billing, or business decisions.

The goal of this problem is to convert only when the target value represents the source value according to the chosen accuracy criteria. Otherwise, the program must reject it, require alternative handling, or keep the source type.

## 2. Understanding widening and narrowing conversions properly

Java has two common groups of primitive conversions:

- **Widening primitive conversion:** converts to a type with a wider representation range according to Java's rules, e.g., `int` to `long`, `int` to `float`, `long` to `double`.
- **Narrowing primitive conversion:** converts to a type with a narrower representation range, e.g., `int` to `byte`, `double` to `int`, `long` to `int`.

The name "widening" does not mean every bit of information is always preserved. Some widening conversions can still lose precision:

| Conversion | Always exact? | Reason |
|---|---|---|
| `int` → `long` | Yes | Every `int` value can be represented exactly as a `long`. |
| `int` → `double` | Yes | `double` has enough precision to represent every `int` value exactly. |
| `float` → `double` | Yes | Every `float` value is represented exactly in `double`. |
| `int` → `float` | No | `float` only has 24 bits of significand precision; large integers may be rounded. |
| `long` → `double` | No | `double` has 53 bits of significand precision; not every 64-bit integer is represented exactly. |
| `int` → `byte` | Only when in [-128, 127] | Outside this range, high bits are discarded and the result may change sign. |
| `double` → `int` | Only when finite, within `int` range, and having no fractional part | Regular casting truncates the fractional part and handles out-of-range values using special rules. |

Example of narrowing:

~~~java
int source = 2345323;
byte result = (byte) source;
System.out.println(result); // 107
~~~

The value 2,345,323 cannot be represented as a `byte`. The cast still runs and keeps only the lower bits, producing 107. Similarly, casting `double` to `int` truncates the fractional part toward 0; `(int) 2.9` is 2 and `(int) -2.9` is -2.

When converting `double` to an integral type, `NaN` becomes 0; infinite or overly large values are clamped to the maximum or minimum value of the target type. These rules do not automatically raise an exception. Therefore, checking before casting is essential if business logic requires preserving the value.

## 3. What do primitive patterns in JDK 26 check?

Primitive patterns extend pattern matching to express conversion tests between primitive types. For example:

~~~java
int value = 120;

if (value instanceof byte b) {
    System.out.println("Can convert exactly to byte: " + b);
} else {
    System.out.println("Cannot represent exactly as byte");
}
~~~

In this context, `instanceof byte b` does not check the class of an object. It tests whether the primitive value can be converted to `byte` without losing information. If the condition is true, the pattern variable `b` holds the converted value.

Another example:

~~~java
double value = 42.0;

if (value instanceof int whole) {
    System.out.println("Exact integer: " + whole);
} else {
    System.out.println("Cannot convert exactly to int");
}
~~~

With `42.0`, the test succeeds because the value can be represented exactly as an `int`. With `42.25`, the test fails because converting to `int` loses the fractional part. Values outside the `int` range, `NaN`, and infinity are also not values that can be converted exactly to `int`.

Key point: a primitive pattern both tests convertibility and provides the converted variable on success. It does not turn a lossy cast into a safe cast.

## 4. Example: checking an integer before storing it in a byte

Suppose the `statusCode` field only stores values from -128 to 127. The input data is `int`.

~~~java
static void saveStatus(int value) {
    if (value instanceof byte status) {
        persist(status);
    } else {
        reject("Status code exceeds byte range: " + value);
    }
}
~~~

`persist` and `reject` are illustrative business methods. When `value` is within the `byte` range, the pattern succeeds and the variable `status` already has type `byte`. Otherwise, the program enters the rejection branch instead of storing a wrapped value.

This can be expanded into a switch to choose the smallest storage type that can represent the value:

~~~java
static String smallestIntegerType(int value) {
    return switch (value) {
        case byte b -> "byte: " + b;
        case short s -> "short: " + s;
        case int i -> "int: " + i;
    };
}
~~~

With `value = 100`, the `byte` branch is chosen. With `value = 200`, the `short` branch is chosen. For values outside the `short` range, the `int` branch is chosen.

Label order matters. Every `byte` value can convert exactly to `short`, and every `short` value can convert exactly to `int`. Therefore, placing a wider type first can cause subsequent narrower labels to trigger a compiler error because they are dominated by the preceding pattern. Place narrower types first, wider types later; the `int` pattern serves as the final catch-all branch.

## 5. Example: checking whether a double converts exactly to int

An API might return a quantity as a decimal number. Business logic only accepts integers within the `int` range.

~~~java
static void processQuantity(double value) {
    if (value instanceof int quantity) {
        process(quantity);
    } else {
        reject("Quantity is not an exact int: " + value);
    }
}
~~~

Cases to distinguish:

| Source value | `instanceof int` test result | Reason |
|---|---|---|
| `42.0` | Succeeds | Integral value and within `int` range. |
| `42.25` | Fails | Converting to `int` drops the fractional part. |
| `2147483648.0` | Fails | Exceeds `Integer.MAX_VALUE`. |
| `NaN` | Fails | Not a finite integer value. |
| `POSITIVE_INFINITY` | Fails | Cannot be represented as an `int`. |

`process` and `reject` are illustrative functions. In a real application, the failure branch might return HTTP 400, log invalid data, or send the message to a manual-processing queue.

Do not use `Math.round(value)` as an exactness check. `Math.round` actively rounds and returns the nearest integer; it does not confirm that the source value was already an integer.

## 6. Example: long to double and the 2^53 limit

The `double` type has 53 bits of significand precision (including the implicit bit for normalized numbers). Therefore, every integer in the range from `-2^53` to `2^53` is represented exactly, but outside this range there are integers that cannot be represented distinctly.

~~~java
long exact = 9_007_199_254_740_992L;     // 2^53
long inexact = 9_007_199_254_740_993L;  // 2^53 + 1

if (exact instanceof double d) {
    System.out.println("Converted exactly: " + d);
}

if (inexact instanceof double d) {
    System.out.println("Converted exactly: " + d);
} else {
    System.out.println("double cannot preserve ID exactly: " + inexact);
}
~~~

The value `2^53 + 1` lies between two consecutive representable `double` values in that region; converting to `double` rounds it to an adjacent value. If an ID, account number, or identifier key must be preserved intact, do not convert it to `double` merely for convenience in calculation or display. Keep `long` or represent the ID as a string.

## 7. Exactness and switch rules

JDK 26 continues refining the definition of unconditionally exact conversions and dominance rules for pattern labels in `switch`.

Two useful concepts exist:

- **Type-based unconditionally exact:** a conversion is always exact for all values of the source type, e.g., `float` to `double`, `byte` to `short`, `int` to `double`.
- **Value-based unconditionally exact:** a conversion is not always exact for all values of the source type, but the compiler knows a specific constant converts without losing information, e.g., the constant `42` from `int` to `byte`.

This distinction helps the compiler determine which patterns can cover or make other patterns unreachable. For example, `case int i` covers every `int` value, so a `case byte b` pattern cannot be placed after it. For constants and conversions provably exact, the compiler can also detect labels dominated by a preceding pattern.

Do not try to memorize an arbitrary order for every case. Determine the set of values each pattern can match, then place narrower patterns before wider patterns and put the final catch-all branch at the end of the switch. If the compiler reports dominance or a non-exhaustive switch, read the error message and inspect the conversion relationship between the selector type and pattern types.

## 8. Preview status in Java 26 and current usage decisions

Primitive types in patterns, `instanceof`, and `switch` is a **preview feature** in JDK 26, per JEP 530 (Fourth Preview). It is not a stable Java SE API. To experiment on JDK 26, preview must be enabled when compiling and running:

~~~bash
javac --release 26 --enable-preview PrimitiveConversionPreview.java
java --enable-preview PrimitiveConversionPreview
~~~

Use the exact JDK 26 for both commands. Preview features are tied to a specific release; class files compiled with preview from one release cannot by default run on another release.

**Important status update:** on 2026-11-11, the Java team announced that development of Primitive Types in Patterns, `instanceof`, and `switch` is being stopped; the draft JEP for the next preview will be withdrawn and the feature is scheduled to be removed from JDK 28. Therefore, although JDK 26 still includes the preview for learning and verification, you should not start using this syntax as a foundation for production code or libraries needing long-term compatibility. If existing code depends on primitive patterns, plan to replace them with explicit conversion checks before upgrading to the release that removes the feature.

Knowledge regarding value ranges, widening/narrowing, and precision loss still applies to current Java. What to avoid is depending on preview syntax that has been withdrawn from the development roadmap.

## 9. How to write stable checks for production

The same problem can be solved with stable Java APIs and checks, without needing primitive patterns.

### int to byte

~~~java
static Optional<Byte> toByteExact(int value) {
    if (value < Byte.MIN_VALUE || value > Byte.MAX_VALUE) {
        return Optional.empty();
    }
    return Optional.of((byte) value);
}
~~~

Check the range before casting. Once within [-128, 127], converting `int` to `byte` preserves the value.

### double to int

~~~java
static OptionalInt toIntExact(double value) {
    if (!Double.isFinite(value)
            || value < Integer.MIN_VALUE
            || value > Integer.MAX_VALUE
            || value != Math.rint(value)) {
        return OptionalInt.empty();
    }

    return OptionalInt.of((int) value);
}
~~~

This method rejects NaN, infinity, out-of-range values, and numbers with fractional parts. `Math.rint` is used to check that the value is already an integer; the cast only occurs after all conditions have been verified.

If the business domain distinguishes `-0.0` from `+0.0`, handle the sign of zero separately before converting to an integral type because integral types cannot store the sign of zero.

### long to int

When the source is `long`, `Math.toIntExact` can be used:

~~~java
static int toIntExact(long value) {
    return Math.toIntExact(value);
}
~~~

If the value exceeds the `int` range, the method throws `ArithmeticException`. This is the standard choice for `long` to `int` conversions requiring overflow checks.

### Decimal numbers and BigDecimal

When input data represents business decimal numbers, such as money or fractional quantities, use `BigDecimal` and the `*ValueExact()` methods:

~~~java
BigDecimal amount = new BigDecimal("123.00");
int wholeAmount = amount.intValueExact();

BigDecimal invalidAmount = new BigDecimal("123.45");
int rejected = invalidAmount.intValueExact(); // ArithmeticException
~~~

`intValueExact()`, `longValueExact()`, `shortValueExact()`, and `byteValueExact()` check both fractional parts and representability within the target type's range. For data coming from decimal strings, construct `BigDecimal` from a string like `new BigDecimal("0.10")`. Avoid `new BigDecimal(0.10)` because the `double` value already carries an approximate binary representation before being passed to `BigDecimal`.

## 10. Practice exercise

Build a validation method for input received from a billing service. The service sends amounts as `double`, while the system stores amounts in cents using `long`.

Requirements:

1. Accept a `double` value representing the monetary amount in currency units.
2. Reject NaN, infinity, and negative values if business rules disallow them.
3. Convert to cents by multiplying by 100.
4. Check whether the result is an exact integer and within the `long` range.
5. Persist only after the check succeeds; if it fails, return an error with a specific reason.

Test these values:

| Input | What to check |
|---|---|
| `12.34` | Expected cent value is 1234. |
| `0.10` | Does binary representation error affect the multiplication and check? |
| `12.345` | Has a fractional cent; should business rounding rules apply or should it be rejected? |
| `NaN` | Must be rejected. |
| `POSITIVE_INFINITY` | Must be rejected. |
| Overly large value | Does it overflow the `long` range after multiplying by 100? |

For financial systems, a better solution is usually to receive monetary amounts as decimal strings or `BigDecimal`, then explicitly apply business scale and rounding rules. Do not rely on multiplying a `double` and comparing with `Math.rint` as a substitute for monetary rounding rules.

## 11. Checklist for numeric conversions

- [ ] Identify the valid value range of the target type.
- [ ] Determine whether the requirement is to preserve the value exactly, allow rounding, or reject.
- [ ] Do not assume widening conversions are always exact.
- [ ] Do not use a narrowing cast as a validation check.
- [ ] Handle NaN, infinity, negative zero, and boundary values separately if the source type is floating point.
- [ ] For `long` to `int`, consider `Math.toIntExact`.
- [ ] For `BigInteger` or `BigDecimal`, use `*ValueExact()` methods when overflow or fractional parts need to be detected.
- [ ] Do not put JDK 26 primitive patterns into production code because it is a preview feature with an announced discontinuation and removal plan.

## Conclusion

A safe numeric conversion must consider both value range and precision. Primitive patterns in JDK 26 illustrate how to check whether a primitive value can be converted to a target type without losing information, but this syntax is only a preview under JEP 530. Following the discontinuation announcement on 2026-11-11 and the plan to remove it from JDK 28, treat it as study material on exactness and pattern matching; production code should use explicit range checks, `Math.toIntExact`, or stable `BigDecimal/BigInteger.*ValueExact()` methods.

## References

- [JDK 26 – Primitive Types in Patterns, instanceof, and switch](https://docs.oracle.com/en/java/javase/26/language/primitive-types-patterns-instanceof-switch.html)
- [JDK 26 – Safe Casting with instanceof and switch](https://docs.oracle.com/en/java/javase/26/language/safe-casting-instanceof-switch.html)
- [JDK 26 – Dominance and Unconditionally Exact Conversions](https://docs.oracle.com/en/java/javase/26/language/pattern-matching-switch.html)
- [Java Language Specification, Java SE 26 – Chapter 5: Conversions and Contexts](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-5.html)
- [JEP 530 – Primitive Types in Patterns, instanceof, and switch (Fourth Preview)](https://openjdk.org/jeps/530)
- [Withdrawing the Primitive Patterns Preview Feature – Inside Java, 11 November 2026](https://inside.java/2026/11/11/withdraw-primitive-patterns-preview/)
