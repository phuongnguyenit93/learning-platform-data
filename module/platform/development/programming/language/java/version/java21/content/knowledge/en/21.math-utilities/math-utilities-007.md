# Reading Since, Exception Contracts, and API Characteristics Before Replacing Custom Utilities

A standard library method with the same name as an internal utility helper is not guaranteed to be a drop-in replacement. Before deleting custom code, check which Java version introduced the API, its signature and return type, input preconditions, possible exceptions, and edge cases such as overflow, NaN, and signed zero. Java SE documentation describes these details through the method declaration and the **Since**, **Parameters**, **Returns**, **Throws**, and detailed description sections.

In Java 21, **Math.clamp()** and **StrictMath.clamp()** are clear examples of new APIs that can replace some custom value-clamping helpers. However, only replace them when the old helper's contract matches the new API's contract. For addition that must detect overflow, **Math.addExact()** has a different contract from the regular addition operator; for converting long to int, **Math.toIntExact()** differs from saturating conversion with clamp.

## 1. Read API Documentation in a Fixed Order

When opening a method's Javadoc, read the following sections before deciding to replace code:

1. **Declaration and overloads**: identify parameter types, return type, generic types if any, and which overload will be selected.
2. **Since**: determine the first Java version in which the API appeared.
3. **Parameters**: understand the meaning and preconditions of each parameter.
4. **Returns**: identify the exact result, including special cases.
5. **Throws**: check the exceptions, the conditions under which they are thrown, and whether current callers can handle them.
6. **Detailed description**: read arithmetic rules, ordering, precision, overflow, NaN, signed zero, and other guarantees.

Do not stop at the method name or a simple example. Two functions that return the same number in normal cases can still differ when given boundary values or invalid data.

## 2. Meaning of Since in the Java API

In Javadoc, **Since** indicates the Java version in which the API was added. For example:

| API | Version introduced |
|---|---:|
| **Math.addExact(int, int)** | Java 8 |
| **Math.toIntExact(long)** | Java 8 |
| **Math.floorDiv(int, int)** | Java 8 |
| **Math.floorDivExact(long, long)** | Java 18 |
| **Math.clamp(long, int, int)** | Java 21 |
| **Math.clamp(long, long, long)** | Java 21 |
| **Math.clamp(float, float, float)** | Java 21 |
| **Math.clamp(double, double, double)** | Java 21 |

When a project requires Java 21, APIs with a Since version no greater than 21 can be used. If a library must run on Java 17 or earlier, you cannot call Math.clamp() directly merely because the source code is compiled on a machine with JDK 21; you must keep a compatible implementation or raise the application's minimum runtime version.

Distinguish three milestones:

- **JDK used for compiling**: the javac toolchain performing compilation.
- **Release/API target**: the set of APIs and syntax the code is allowed to use during compilation, such as the **--release 21** option.
- **Minimum runtime**: the actual JVM version required to run the application.

Compiling successfully with a newer JDK without setting an appropriate release flag does not prove the application remains compatible with older runtimes. When replacing a utility with a new API, verify the product's minimum Java policy.

## 3. Read Signatures and Overloads Before Replacing

Method names may match, but overloads determine input and return types. In Java 21, Math and StrictMath have four clamp overloads:

| Signature | Return type | Meaning |
|---|---|---|
| **clamp(long value, int min, int max)** | int | Clamps a long within a range with two int bounds |
| **clamp(long value, long min, long max)** | long | Clamps a long within a long range |
| **clamp(float value, float min, float max)** | float | Clamps a float |
| **clamp(double value, double min, double max)** | double | Clamps a double |

There is no separate **clamp(int, int, int)** overload. When passing three int arguments, the compiler widens the first argument to long and selects the **clamp(long, int, int)** overload, returning int.

~~~java
class OverloadSelection {
    static int limitPage(int page) {
        // Selects clamp(long, int, int), result is still int.
        return Math.clamp(page, 1, 500);
    }

    static int limitImportedValue(long value) {
        // Selects the long,int,int overload to clamp and return int.
        return Math.clamp(value, 0, 10_000);
    }

    static long limitLong(long value) {
        return Math.clamp(value, 0L, 10_000L);
    }
}
~~~

When replacing a utility, check the return type at all callers as well. An overload change can alter expression types, overload resolution at subsequent calls, or variable assignments.

## 4. Read the Exception Contract, Not Just the Return Type

The **Throws** section in Javadoc describes the conditions under which a method can throw an exception. Many arithmetic APIs throw unchecked exceptions; Java signatures do not force callers to declare or catch them, yet this behavior is still part of the contract.

| API | Condition | Exception |
|---|---|---|
| **Math.clamp(value, min, max)** for integer types | min is greater than max | IllegalArgumentException |
| **Math.clamp(value, min, max)** for float/double | Invalid bounds, including NaN or inverted range | IllegalArgumentException |
| **Math.addExact(a, b)** | Result overflows the type's representable range | ArithmeticException |
| **Math.toIntExact(value)** | long cannot be represented as int | ArithmeticException |
| **Math.floorDiv(a, 0)** | Divisor is 0 | ArithmeticException |

When replacing an old function with a standard API, check whether callers rely on different behavior. For instance, the old function might return a default value on bad arguments, whereas the standard API throws an exception. That is an observable behavioral change and can affect application protocols or error handling.

## 5. Example: Replacing a Custom clamp Helper with Math.clamp

Suppose a project has a helper that clamps an int value:

~~~java
class LegacyRange {
    static int clamp(int value, int min, int max) {
        if (min > max) {
            throw new IllegalArgumentException("min > max");
        }
        return Math.max(min, Math.min(value, max));
    }
}
~~~

With the contract above, Java 21 can use Math.clamp():

~~~java
class PageRange {
    static int normalizePage(int requestedPage) {
        return Math.clamp(requestedPage, 1, 500);
    }
}
~~~

Before deleting the old helper, confirm:

- Whether the range includes both min and max.
- Whether min greater than max throws the same IllegalArgumentException.
- Whether the old helper swaps the two bounds or auto-corrects them.
- Whether there are floating-point overloads and how they handle NaN and signed zero.
- Whether callers depend on a specific return type or exception.

If the old helper intentionally swaps bounds when min is greater than max, replacing it directly with Math.clamp changes the contract. You must decide whether to keep that business rule in a separate check layer or fix callers to supply valid bounds.

## 6. Floating-Point Characteristics: NaN, Infinity, and Signed Zero

For **Math.clamp(float/double)**, read the detailed description because special values affect the result:

- If value is NaN, the result is NaN.
- If min or max is NaN, the method throws IllegalArgumentException.
- If min is greater than max, the method throws IllegalArgumentException.
- The pair `min = +0.0` and `max = -0.0` is invalid.
- When the lower bound is +0.0 and value is -0.0, the result is +0.0.
- With finite bounds, negative infinity is clamped to min and positive infinity is clamped to max.

~~~java
class FloatingPointContract {
    static double normalize(double value) {
        return Math.clamp(value, 0.0, 1.0);
    }

    public static void main(String[] args) {
        System.out.println(normalize(-0.5)); // 0.0
        System.out.println(normalize(0.4));  // 0.4
        System.out.println(normalize(2.0));  // 1.0

        double result = normalize(Double.NaN);
        System.out.println(Double.isNaN(result)); // true
    }
}
~~~

If the old utility converts NaN to 0 or rejects all non-finite values, it cannot be replaced directly with clamp without keeping additional validation. Use **Double.isNaN()** when you only want to reject NaN; use **Double.isFinite()** if both NaN and the two infinity values are invalid.

## 7. Distinguishing Saturating Clamping from Overflow Checking

Two goals are often confused:

- **Saturating conversion**: out-of-range values are brought to the nearest bound.
- **Checked arithmetic**: calculations exceeding the representable range report an error.

Java 21 provides APIs for both contracts:

~~~java
class OverflowContracts {
    static int saturateToInt(long value) {
        return Math.clamp(
                value,
                Integer.MIN_VALUE,
                Integer.MAX_VALUE
        );
    }

    static int requireInt(long value) {
        return Math.toIntExact(value);
    }

    static int addChecked(int left, int right) {
        return Math.addExact(left, right);
    }
}
~~~

With saturateToInt, a long that is too large returns Integer.MAX_VALUE and a long that is too small returns Integer.MIN_VALUE. With requireInt, values outside the int range throw ArithmeticException. With addChecked, int addition overflow also throws ArithmeticException instead of silently wrapping around the integer range.

Choose the API according to business rules. Do not replace a function that reports overflow with clamp if bringing the result to a bound would mask invalid data. Conversely, do not use toIntExact if the product intentionally requires saturating conversion.

## 8. Reading Characteristics of Division and Modulo

The name divide or the `/` operator is not always equivalent to floor division. Java's integer division `/` truncates the fractional part toward 0. **Math.floorDiv()** rounds the quotient toward negative infinity; **Math.floorMod()** returns the remainder corresponding to floor division.

~~~java
class DivisionContracts {
    public static void main(String[] args) {
        System.out.println(-7 / 3);                 // -2
        System.out.println(Math.floorDiv(-7, 3));  // -3
        System.out.println(-7 % 3);                // -1
        System.out.println(Math.floorMod(-7, 3));  // 2
    }
}
~~~

If the old utility used `/` and `%`, replacing them with floorDiv/floorMod changes results for negative numbers. This may be desirable when computing buckets on a number line, calendars, or time intervals, but must be confirmed against business requirements.

The floorDiv/floorMod overloads throw ArithmeticException when the divisor is 0. For `floorDiv(long, long)`, the case of `Long.MIN_VALUE` divided by `-1` overflows and yields `Long.MIN_VALUE`; the method does not throw ArithmeticException for this overflow case. If the old utility requires reporting an error when the quotient cannot be represented, inspect **Math.floorDivExact(long, long)** (Since Java 18) instead of replacing directly with floorDiv.

## 9. Checking API Characteristics Beyond Normal Results

In addition to Since and Throws, check the following characteristics when replacing a utility:

| Characteristic | Questions to answer |
|---|---|
| Numeric types | Does the API accept int, long, float, double, or another type? |
| Value domain | Does it support negative values, extremes, NaN, and infinity? |
| Overflow | Does it wrap around, saturate, or throw an exception? |
| Rounding | Does it truncate toward 0, floor, ceiling, or round by another rule? |
| Precision | Does it guarantee error bounds or bit-for-bit results? |
| Side effects | Does it mutate input objects or shared state? |
| Nullability | Can any reference parameter be null? |
| Mutability | Is the result a new object, a view, or a mutable object? |
| Compatibility | Does the API exist in the product's minimum Java release? |

For Math and StrictMath, also check requirements on result consistency. Do not switch from Math to StrictMath or vice versa based on name alone; examine the contract of the specific method and the application's reproducibility requirements.

## 10. Process for Replacing a Custom Utility with a Standard API

Follow this sequence to avoid changing method names while accidentally altering semantics:

1. Locate all declarations of the old utility and all its callers.
2. Document the current contract: input domain, results, exceptions, overflow, and edge cases.
3. Open the Javadoc of the standard API for the exact target Java version.
4. Confirm that Since does not exceed the product's minimum runtime.
5. Compare overloads, return types, and exception contracts.
6. Compare behavior with NaN, signed zero, extreme values, and negative numbers if applicable.
7. Write tests capturing the old contract and any intentional differences.
8. Replace callers, run compatibility checks, and monitor logs/metrics if exception behavior changed.
9. Delete the old utility only when no callers remain and the new contract is accepted.

If the two contracts are not identical, you can keep a small adapter wrapping the standard API to preserve application rules. The goal is to reduce custom code while preserving defined behavior.

## 11. Example Replacement Decision Table

| What is the custom utility doing? | Java 21 API to consider | What must be verified |
|---|---|---|
| Clamping a value within a closed interval | **Math.clamp()** | Valid bounds, NaN, signed zero, and overload types |
| Converting long to int with saturation | **Math.clamp(long, int, int)** | int bounds and policy for out-of-range values |
| Converting long to int while reporting error if out of range | **Math.toIntExact()** | Callers handle ArithmeticException |
| Adding integers and detecting overflow | **Math.addExact()** | Exception instead of wraparound |
| Dividing integers using floor | **Math.floorDiv()** | Behavior with negative numbers and divisor 0 |
| Computing modulo matching floor division | **Math.floorMod()** | Remainder sign and divisor 0 case |

The APIs in the table are not interchangeable. Choose according to the mathematical meaning the old utility provides.

## 12. Checklist for Reading Javadoc Before Refactoring

- [ ] Read the documentation for the exact target Java version.
- [ ] Check **Since** and the minimum supported runtime.
- [ ] Select the right overload and confirm the return type.
- [ ] Read **Parameters**, **Returns**, and **Throws**.
- [ ] Check overflow, rounding, and value domain.
- [ ] For floating-point numbers, check NaN, infinity, and signed zero.
- [ ] Compare behavior with the old utility on both normal and edge cases.
- [ ] Determine whether exception changes affect callers.
- [ ] Add tests for the new contract before removing old code.
- [ ] Only remove the utility when no business differences remain to preserve.

## References

- [Java SE 21 API: Math](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Math.html)
- [Java SE 21 API: StrictMath](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/StrictMath.html)
- [Java SE 21 API: Double](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Double.html)
- [Java SE 21 API: Float](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Float.html)
- [Java SE 21 javac documentation: --release](https://docs.oracle.com/en/java/javase/21/docs/specs/man/javac.html)
