# High Half of the Product of Two longs Using multiplyHigh

Multiplying two `long` values can produce a result requiring up to 128 bits, whereas the `long` type can only store 64 bits. Starting in Java 9, `Math.multiplyHigh(long x, long y)` returns the **high 64 bits** of the 128-bit product when the two operands are interpreted as signed integers.

The low 64 bits can still be obtained using ordinary `x * y` multiplication. Combining these two parts gives a 128-bit representation of the product across two `long` variables. This API is useful when wide integer arithmetic is needed or when handling multiplication whose intermediate result exceeds the range of a single `long`.

## 1. Why is the high half of a multiplication needed?

Java `long` is a 64-bit signed integer with a value range from `Long.MIN_VALUE` to `Long.MAX_VALUE`. When multiplying two long values, the mathematical product can require up to 128 bits.

Ordinary long multiplication retains only the low 64 bits of the result. If the product exceeds the long range, Java does not throw an exception automatically; the upper bits are discarded under two's complement integer arithmetic.

Example:

~~~java
long low = Long.MAX_VALUE * 2;
System.out.println(low);
~~~

The result is:

~~~text
-2
~~~

The mathematical value of the product is 18,446,744,073,709,551,614, but the low 64 bits interpreted as a signed long yield `-2`. To know what upper bits were discarded, you need an API that computes the high half of the product.

## 2. Math.multiplyHigh

Java 9 added the method:

~~~java
public static long multiplyHigh(long x, long y)
~~~

The method returns the most significant 64 bits of the 128-bit product of two signed long operands. You can think of the full product as two halves:

~~~text
128-bit product = [ high 64 bits ][ low 64 bits ]
~~~

Where:

- `high = Math.multiplyHigh(x, y)` obtains the high 64 bits.
- `low = x * y` obtains the low 64 bits.
- Both values are stored in long variables, with each variable representing one half of the 128-bit product's bits.

`multiplyHigh` does not return the full product, nor does it detect overflow with an exception. It computes the exact high half of the product under signed integer semantics.

## 3. How to understand the high and low parts

Given two operands `x` and `y`, the mathematical product can be represented as a signed 128-bit integer in two's complement form. Split that representation into two 64-bit halves:

| Component | How to obtain | Meaning |
|---|---|---|
| High part | `Math.multiplyHigh(x, y)` | High 64 bits of the 128-bit product |
| Low part | `x * y` | Low 64 bits of the product, held in a long |

Examples:

- `3 * 5 = 15`: high is 0, low is 15.
- `Long.MAX_VALUE * 2`: high is 0, low is interpreted as -2.
- `-3 * 5 = -15`: high is -1, low is -15.
- `Long.MIN_VALUE * 2 = -2^64`: high is -1, low is 0.

For negative products, the high part typically contains sign-extension bits. This is the correct result of a signed 128-bit representation, not an indication of a calculation error.

## 4. Illustrative table of examples

| x | y | high | low |
|---:|---:|---:|---:|
| 3 | 5 | 0 | 15 |
| `Long.MAX_VALUE` | 2 | 0 | -2 |
| -3 | 5 | -1 | -15 |
| `Long.MIN_VALUE` | 2 | -1 | 0 |
| `Long.MIN_VALUE` | `Long.MIN_VALUE` | 4611686018427387904 | 0 |

The case `Long.MAX_VALUE * 2` is notable: the high part is 0, yet the low part is negative. This shows that looking at only the high part or only the low part in isolation is insufficient to decide whether the product fits in the signed long range.

## 5. Comparing multiplyHigh with multiplyExact

The two APIs solve different needs:

| API | Result | When product exceeds long range |
|---|---|---|
| `Math.multiplyHigh(x, y)` | Returns high 64 bits of the 128-bit product | Still returns the high part, throws no overflow error |
| `x * y` | Returns low 64 bits | High bits are discarded, result may wrap |
| `Math.multiplyExact(x, y)` | Returns product if representable as a long | Throws `ArithmeticException` |

If the goal is to know whether the product can be represented in a single long, use `Math.multiplyExact`:

~~~java
long product = Math.multiplyExact(x, y);
~~~

If you need the high part of the product to continue wider calculations, use `Math.multiplyHigh`. Do not replace `multiplyExact` with `multiplyHigh` when the business requirement is to reject overflow.

At the bit level, a signed product is representable in 64 bits when the high part equals the sign extension of the low part. However, when you simply need a long product with overflow checking, `multiplyExact` states the intent clearly and avoids writing manual bit conditions.

## 6. Negative operands and the smallest negative number

`Math.multiplyHigh` handles negative operands under signed long semantics. There is no need to take absolute values before calling it.

Some useful boundary cases:

- `-1 * 5 = -5`: high is -1, low is -5.
- `Long.MIN_VALUE * 2 = -2^64`: high is -1, low is 0.
- `Long.MIN_VALUE * Long.MIN_VALUE = 2^126`: high is (2^{62}), low is 0.

Do not take `Math.abs(x)` and `Math.abs(y)` manually before multiplying. `Math.abs(Long.MIN_VALUE)` remains `Long.MIN_VALUE` because the corresponding positive value cannot be represented as a long. Taking absolute values manually like that breaks boundary cases.

## 7. Distinguishing signed and unsigned multiplication

`Math.multiplyHigh` computes the high part by treating both operands as signed integers. If the data represents two 64-bit unsigned integers, the high part of the unsigned product can differ.

Java 18 and later add:

~~~java
Math.unsignedMultiplyHigh(long x, long y)
~~~

This method returns the high 64 bits of the product when both operands are interpreted as 64-bit unsigned values. It is a separate API and is not available in Java 9 through Java 17.

Choose the right method according to how the data is interpreted:

- Signed integers: `Math.multiplyHigh`, available since Java 9.
- Unsigned integers: `Math.unsignedMultiplyHigh`, available since Java 18.

Do not use `multiplyHigh` for unsigned data just because the storage type is still long. The same bit pattern can represent different signed and unsigned values.

## 8. Runnable example with Java 17+

Create the file **MultiplyHighDemo.java**:

~~~java
import java.math.BigInteger;

public class MultiplyHighDemo {
    static void showProduct(long x, long y) {
        long high = Math.multiplyHigh(x, y);
        long low = x * y;

        BigInteger exact = BigInteger.valueOf(x)
                .multiply(BigInteger.valueOf(y));

        long expectedHigh = exact.shiftRight(Long.SIZE).longValue();

        if (high != expectedHigh) {
            throw new AssertionError("Incorrect high half");
        }

        System.out.printf(
                "%d * %d => high=%d, low=%d%n",
                x, y, high, low
        );
    }

    public static void main(String[] args) {
        showProduct(3, 5);
        showProduct(Long.MAX_VALUE, 2);
        showProduct(-3, 5);
        showProduct(Long.MIN_VALUE, 2);
        showProduct(Long.MIN_VALUE, Long.MIN_VALUE);
    }
}
~~~

Compile and run:

~~~bash
javac MultiplyHighDemo.java
java MultiplyHighDemo
~~~

Stdout output:

~~~text
3 * 5 => high=0, low=15
9223372036854775807 * 2 => high=0, low=-2
-3 * 5 => high=-1, low=-15
-9223372036854775808 * 2 => high=-1, low=0
-9223372036854775808 * -9223372036854775808 => high=4611686018427387904, low=0
~~~

In the example, `BigInteger` is used as an arbitrary-width reference calculation to verify the high half. `shiftRight(64)` extracts the high half under signed integer representation. Ordinary long multiplication supplies the low half.

The example compiles on Java 9 because `Math.multiplyHigh` was introduced in that version and `BigInteger` existed in earlier Java releases. The sample code also runs on Java 17+.

## 9. When to use it?

`Math.multiplyHigh` is useful when an algorithm needs the high part of the product of two 64-bit numbers, such as:

- Building integer operations wider than 64 bits.
- Computing intermediate steps in wide-integer arithmetic algorithms.
- Performing multiplication with high/low split for use in hash algorithms, modular arithmetic, or bit manipulation.
- Implementing algorithms that need the high part of a product without manually writing complex multiplication and bit-shift sequences.

This API does not replace an arbitrary-precision arithmetic library like `BigInteger` when you need to represent very large numbers in full, perform multiple wide additions/subtractions, or divide 128-bit numbers. It only directly provides the high half of the product of two longs.

If you only need to multiply and require overflow to report an error, use `Math.multiplyExact`. If you need the full product larger than 64 bits and multiple subsequent operations, consider `BigInteger` or a well-tested custom wide-number type.

## 10. Common mistakes

**Thinking multiplyHigh returns the entire product**

The method only returns the high 64 bits. Obtain the low part with `x * y` if you need to assemble a 128-bit representation.

**Confusing high with the remainder or division result**

High is the most significant half of the bits of the 128-bit product. It is not a remainder, not a quotient, and not division by a constant.

**Using multiplyHigh to check for overflow**

The method does not throw `ArithmeticException` when the product exceeds the long range. Use `Math.multiplyExact` if you need overflow-checked multiplication.

**Forgetting that ordinary long multiplication wraps**

`x * y` keeps the low 64 bits. When the product cannot be represented in a long, the result can be negative or differ from the mathematical product.

**Using multiplyHigh for unsigned numbers**

`multiplyHigh` interprets operands as signed. Use `unsignedMultiplyHigh` on Java 18+ if you need the high part of an unsigned product.

**Taking absolute values manually to avoid negative numbers**

`Long.MIN_VALUE` has no positive absolute value representable as a long. Use operations with proper signed semantics instead of flipping signs manually.

## 11. Usage checklist

- Determine whether the data is signed or unsigned.
- Use `Math.multiplyHigh` for the high half of a signed 64-bit product; the API has been available since Java 9.
- Obtain the low half using ordinary long multiplication if you need both halves together.
- Use `Math.multiplyExact` if you need to detect products not representable as a long.
- Use `Math.unsignedMultiplyHigh` only when running on Java 18+ and the data is unsigned.
- Test with large positive numbers, negative numbers, `Long.MIN_VALUE`, and `Long.MAX_VALUE`.
- Use `BigInteger` as a reference calculation when verifying 128-bit algorithms.

`Math.multiplyHigh` accurately retrieves the high half of the product of two longs under signed integer semantics. Combined with the low half, it provides a foundation for computations requiring 128-bit products without confusing it with overflow-checked long multiplication.
