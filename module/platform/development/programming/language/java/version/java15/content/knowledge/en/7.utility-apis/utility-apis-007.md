# ArithmeticException When Absolute Value Cannot Be Represented (Java 15+)

## Objectives

Understand why taking the absolute value of a negative integer sometimes **cannot produce a positive result of the same data type**, why **Math.abs(int/long)** can return a negative number, and how **Math.absExact(int/long)** detects this condition with **ArithmeticException**. Know how to choose a handling strategy when overflow must be reported or when an exact magnitude exceeding int/long range is genuinely needed.

**Math.absExact(int)** and **Math.absExact(long)** are standard APIs added in **Java 15** and remain supported in **Java 17 and later**. ArithmeticException is an unchecked exception that does not need to be declared in a throws clause because it extends RuntimeException.

## 1. Problem: Asymmetric Signed Integer Ranges

Java uses **two's complement** signed integer representation. For an N-bit integer, there is **one more negative value** than positive values:

| Type | Minimum value | Maximum value | Absolute value of minimum value |
| --- | ---: | ---: | ---: |
| int (32-bit) | -2,147,483,648 | 2,147,483,647 | 2,147,483,648 (not representable as int) |
| long (64-bit) | -9,223,372,036,854,775,808 | 9,223,372,036,854,775,807 | 9,223,372,036,854,775,808 (not representable as long) |

Mathematically, the absolute value must be non-negative: |x| = x if x ≥ 0, and |x| = -x if x < 0. For **Integer.MIN_VALUE = -2^31**, the required result is **2^31**, yet the largest positive int is only **2^31 - 1**. Similarly, **Long.MIN_VALUE = -2^63** requires **2^63** for its absolute value, which also exceeds the long range.

**Only one special integer input per type** overflows when taking the absolute value: **Integer.MIN_VALUE** for int and **Long.MIN_VALUE** for long. All other negative numbers, 0, and positive numbers in the range have representable absolute values.

Example:

~~~java
Math.absExact(-25);                 // 25
Math.absExact(0);                   // 0
Math.absExact(Integer.MAX_VALUE);   // 2147483647
Math.absExact(Integer.MIN_VALUE);   // throws ArithmeticException
~~~

The lines above are **illustrative expressions**, not a standalone Java file. A complete program is in Section 5.

## 2. Difference Between Math.abs() and Math.absExact()

### Math.abs(int/long): Returns a Negative Value at MIN_VALUE

In most cases, **Math.abs(x)** returns the expected absolute value. However, if passed the exact lowest value of a signed integer type:

~~~java
int oldResult = Math.abs(Integer.MIN_VALUE);
long oldLongResult = Math.abs(Long.MIN_VALUE);
~~~

The respective results remain **-2147483648** and **-9223372036854775808**. **Math.abs(int/long) does not throw ArithmeticException** in this case; it returns the original negative value. This is specified Java behavior, not a JVM bug.

The danger is that a program may continue using that negative value in code that assumes an absolute value is always non-negative—such as scoring, magnitude measurement, sorting, or threshold checks.

### Math.absExact(int/long): Reports an Error When the Absolute Value Is Unrepresentable

**Math.absExact(x)** returns the absolute value **if the result can be represented accurately in the input type**. If the positive result exceeds that range, the method **throws ArithmeticException** at the call site:

~~~java
int a = Math.absExact(-25);    // 25
long b = Math.absExact(-25L);  // 25

// The following two calls throw ArithmeticException:
Math.absExact(Integer.MIN_VALUE);
Math.absExact(Long.MIN_VALUE);
~~~

**There is no return value** when an exception is thrown. Unless the exception is caught here or at a higher call layer, normal execution is interrupted. Do not describe the method as "returning a negative number and then throwing an error".

The two overloads of Math.absExact accept only **int** or **long**. There is no dedicated absExact overload for **float/double**, nor should this method be used to address floating-point issues by the same mechanism.

## 3. Mechanism Causing ArithmeticException

Consider the call:

~~~java
Math.absExact(Integer.MIN_VALUE);
~~~

Logical sequence:

1. The input is **-2,147,483,648**, which is within the valid int range.
2. The mathematical absolute value is **+2,147,483,648**.
3. That positive value is **greater than Integer.MAX_VALUE**.
4. No int result exists that is both **non-negative** and **exact** for this operation.
5. Math.absExact **throws ArithmeticException** instead of returning an overflowed result.

Likewise, **Math.absExact(Long.MIN_VALUE)** throws an exception because **+9,223,372,036,854,775,808** is greater than Long.MAX_VALUE.

**ArithmeticException** is a general exception class for exceptional arithmetic conditions, not limited to integer division by 0. In this lesson, the specific cause is **an absolute value exceeding the int/long type range**.

**Independent of where the number originates:** whether the value is declared directly, read from a file, fetched from an API, computed from an expression, or passed as a parameter, the rule is the same. The issue lies in the **integer value**, not how the literal is written.

## 4. Boundary Cases to Remember

| Expression | Result / behavior |
| --- | --- |
| Math.absExact(-1) | 1 |
| Math.absExact(0) | 0 |
| Math.absExact(1) | 1 |
| Math.absExact(Integer.MAX_VALUE) | 2147483647 |
| Math.abs(Integer.MIN_VALUE) | -2147483648; does not throw |
| Math.absExact(Integer.MIN_VALUE) | ArithmeticException |
| Math.abs(Long.MIN_VALUE) | -9223372036854775808; does not throw |
| Math.absExact(Long.MIN_VALUE) | ArithmeticException |
| Math.absExact((long) Integer.MIN_VALUE) | 2147483648, because long can hold the result |

Key point: **casting to long before computing the absolute value** resolves the Integer.MIN_VALUE case, because int has a narrower range than long.

~~~java
long correct = Math.absExact((long) Integer.MIN_VALUE); // 2147483648
long wrong = Math.abs(Integer.MIN_VALUE);               // -2147483648
~~~

On the second line, Java executes **Math.abs(int)** first and then assigns the int result to long. The value is already wrong before the type conversion, so long only receives **-2147483648**. You cannot fix integer overflow by casting **after** an operation that has already overflowed.

For **Long.MIN_VALUE**, there is no wider signed primitive integer type than long. When an exact absolute value is required for it, use **BigInteger** or another data representation suited to the requirement.

## 5. Complete Java 17+ Program

Save the file **AbsExactDemo.java**. The example shows normal values, overflow behavior, catching the exception, casting before vs. after, and computing the exact absolute value with BigInteger.

~~~java
import java.math.BigInteger;

public class AbsExactDemo {
    public static void main(String[] args) {
        System.out.println("regular int: " + Math.absExact(-35));
        System.out.println("regular long: " + Math.absExact(-35L));
        System.out.println("zero: " + Math.absExact(0));

        System.out.println("Math.abs(int MIN): " + Math.abs(Integer.MIN_VALUE));
        try {
            Math.absExact(Integer.MIN_VALUE);
        } catch (ArithmeticException ex) {
            System.out.println("absExact(int MIN): ArithmeticException");
        }

        System.out.println("Math.abs(long MIN): " + Math.abs(Long.MIN_VALUE));
        try {
            Math.absExact(Long.MIN_VALUE);
        } catch (ArithmeticException ex) {
            System.out.println("absExact(long MIN): ArithmeticException");
        }

        long widenBefore = Math.absExact((long) Integer.MIN_VALUE);
        long widenAfter = Math.abs(Integer.MIN_VALUE);
        System.out.println("Cast to long before: " + widenBefore);
        System.out.println("Cast to long after: " + widenAfter);

        BigInteger large = BigInteger.valueOf(Long.MIN_VALUE).abs();
        System.out.println("BigInteger long MIN: " + large);
    }
}
~~~

Compile and run with **JDK 17 or newer**:

~~~bash
javac --release 17 -encoding UTF-8 AbsExactDemo.java
java AbsExactDemo
~~~

**Exact stdout:**

~~~text
regular int: 35
regular long: 35
zero: 0
Math.abs(int MIN): -2147483648
absExact(int MIN): ArithmeticException
Math.abs(long MIN): -9223372036854775808
absExact(long MIN): ArithmeticException
Cast to long before: 2147483648
Cast to long after: -2147483648
BigInteger long MIN: 9223372036854775808
~~~

The catch blocks **print custom messages** to avoid depending on exact error-message text produced by a given JDK version. The try block produces no return value when Math.absExact throws ArithmeticException, so execution jumps to catch and continues with the subsequent statements.

The code has been **compiled with javac --release 17 and run successfully on JDK 24**; stdout was verified line by line.

## 6. Choosing the Right Handling Strategy in Applications

### Option A: Want to Detect Unrepresentable Data

If business logic requires the absolute value **to remain of type int or long**, use Math.absExact and define an explicit error policy. For example:

~~~java
int magnitude(int value) {
    return Math.absExact(value);
}
~~~

This is an **illustrative method** placed inside a Java class. When the input is Integer.MIN_VALUE, the exception propagates to the caller. This is usually the right choice when you want to detect bad data rather than silently using an incorrect number.

You can catch the exception at a **business boundary** to return a message, error code, or reject the operation. **Do not automatically return 0, Integer.MAX_VALUE, or Long.MAX_VALUE** without a clear business rule: substitute values lose information about the true magnitude.

If you want to provide a clearer error to an API caller, check the input directly beforehand:

~~~java
if (value == Integer.MIN_VALUE) {
    throw new IllegalArgumentException(
            "Cannot represent absolute value in int");
}
int positive = Math.absExact(value);
~~~

This is also an **illustrative code snippet inside a method with an int value variable**. An API may use IllegalArgumentException for unsuitable inputs; Math.absExact itself throws ArithmeticException when an arithmetic operation cannot return an exact result. Choose a consistent error policy matching your project's API contract.

### Option B: Need the Exact Magnitude of an int Value

If the output can be **long**, cast first and then take the absolute value:

~~~java
int value = Integer.MIN_VALUE;
long magnitude = Math.absExact((long) value); // 2147483648
~~~

Every int value has an absolute value representable in long, so this yields an exact result. Do not confuse this calculation with assigning **Math.abs(value)** to a long variable after Math.abs has already executed using the int overload.

### Option C: Need the Exact Magnitude of a long Value

Use **java.math.BigInteger**, since BigInteger can hold integers larger than the long limit:

~~~java
long value = Long.MIN_VALUE;
BigInteger magnitude = BigInteger.valueOf(value).abs();
// magnitude = 9223372036854775808
~~~

BigInteger.abs() returns a non-negative BigInteger object. This is exact integer arithmetic, unlike casting to double: for large long integers, double **cannot represent every value accurately** due to significand precision limits.

If the system needs to return a BigInteger, keep the return type as BigInteger or a decimal string; do not convert back to long when the value exceeds Long.MAX_VALUE.

## 7. Caution: Overflow Can Happen Before Math.absExact()

Math.absExact **only validates taking the absolute value of the already-computed argument**. If the expression producing that argument has already overflowed, Math.absExact will not necessarily notice the earlier error.

Example: code inside a Java method with two int variables:

~~~java
int a = Integer.MAX_VALUE;
int b = Integer.MIN_VALUE;

// WRONG: a - b overflows int first; the result becomes -1.
int incorrect = Math.absExact(a - b); // 1, does not throw

// RIGHT if a long result is desired:
long correct = Math.absExact((long) a - b); // 4294967295
~~~

The mathematical value of a - b is **4,294,967,295**, which exceeds the int range yet fits inside long. In the first expression, int subtraction overflows to -1; Math.absExact(-1) is valid and returns 1, even though the overall calculation is wrong. In the second expression, one operand is widened to long **before subtracting**, so subtraction runs in long and produces the right result.

If you want to fail instead of widening types, use **Math.subtractExact(a, b)** to guard the subtraction. You can combine Math.absExact(Math.subtractExact(a, b)), though both **subtraction and absolute value** can throw ArithmeticException; handle both steps according to application needs.

For **two long variables**, subtraction can also exceed the long range. To measure the exact mathematical distance for any pair of longs, you can use:

~~~java
BigInteger distance = BigInteger.valueOf(a)
        .subtract(BigInteger.valueOf(b))
        .abs();
~~~

In this snippet, **a and b are two long variables inside a method** with java.math.BigInteger imported. Do not perform long subtraction first and then convert the result to BigInteger, because overflow may have already occurred.

## 8. Common Pitfalls

1. **Believing Math.abs(int/long) is always non-negative.** At MIN_VALUE, both overloads return the minimum negative value itself. Use Math.absExact when you need to guarantee an accurate result or detect overflow.
2. **Assuming ArithmeticException only relates to division by 0.** Math.absExact throws this exception because the absolute result cannot be represented accurately, with no division involved.
3. **Confusing int MIN with int MAX.** Math.absExact(Integer.MAX_VALUE) is valid; only **Integer.MIN_VALUE** is the throwing boundary of the int overload.
4. **Confusing long MIN with int MIN.** Math.absExact((long) Integer.MIN_VALUE) is valid; Math.absExact(Long.MIN_VALUE) throws.
5. **Casting after the operation.** Assigning Math.abs(Integer.MIN_VALUE) to long preserves the negative result; widen to long before calling Math.abs/Math.absExact.
6. **Catching ArithmeticException and ignoring it without a policy.** Substituting 0 or an arbitrary number can corrupt metrics; define an error-reporting policy or use a wider type.
7. **Converting to double to hold exact long magnitudes.** double lacks sufficient precision for all long integers; use BigInteger when exact integer values are required.
8. **Letting addition/subtraction/multiplication overflow before calling absExact.** Math.absExact does not inspect how its argument was computed. Widen types **before the operation**, use exact methods for each step, or use BigInteger for large values.
9. **Testing only normal values.** Tests must include at least: a normal negative value, 0, MAX_VALUE, and MIN_VALUE; for long, test the long boundaries separately as well.
10. **Blaming all negative numbers for absExact errors.** Valid negative integers like -1, -35, or Integer.MIN_VALUE + 1 have exact absolute values. Do not reject all negative numbers.

## 9. Self-Check

**Question 1.** Why can Math.abs(Integer.MIN_VALUE) produce a negative result?  
**Answer:** The mathematical absolute value is +2^31, which is greater than Integer.MAX_VALUE = 2^31 - 1; taking the absolute value in int overflows.

**Question 2.** Does Math.absExact(-100L) throw an exception?  
**Answer:** No. It returns the long value 100.

**Question 3.** What does Math.absExact(Long.MIN_VALUE) return?  
**Answer:** **It does not return a long**; it throws ArithmeticException.

**Question 4.** To get the exact absolute value of Integer.MIN_VALUE when a long result is allowed, what do you write?  
**Answer:** Math.absExact((long) Integer.MIN_VALUE) returns 2147483648.

**Question 5.** What must be used to get the exact result for Long.MIN_VALUE?  
**Answer:** BigInteger.valueOf(Long.MIN_VALUE).abs() or an equivalent arbitrary-precision integer representation.

## 10. Takeaways

- **Math.absExact(int/long)** returns the exact absolute value when representable in the type; if the value is the corresponding **MIN_VALUE**, it **throws ArithmeticException**.
- **Math.abs(int/long)** can return a **negative number** specifically for MIN_VALUE; it does not report an error like Math.absExact.
- To compute the absolute value of **int MIN** as a **long**, widen the type **before calling** the operation.
- To represent the exact magnitude of **long MIN**, use **BigInteger**.
- Math.absExact does not prevent overflow in operations executed **before** the call. Always verify the full expression, not just the abs call.

## References

- Oracle, **Math.absExact(int) / Math.absExact(long)**, Java SE 21: https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Math.html#absExact(int)
- Oracle, **Math.abs(int)**, Java SE 21: https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Math.html#abs(int)
- Oracle, **BigInteger.abs()**, Java SE 21: https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/math/BigInteger.html#abs()
