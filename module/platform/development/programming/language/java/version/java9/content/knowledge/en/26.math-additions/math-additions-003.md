# Full Product of Two ints Using Math.multiplyFull

## Objectives

After this lesson, you will be able to:

- Explain why multiplying two `int` values can overflow before being assigned to a `long` variable.
- Use `Math.multiplyFull(int, int)` to obtain the exact product of two 32-bit integers.
- Distinguish between `multiplyFull`, casting before multiplication, and `multiplyExact`.
- Determine when `long` is sufficient and when `BigInteger` must be used.
- Test negative and positive boundary values as well as cases where the result exceeds the `int` range.

## 1. The problem: a product can exceed the int range

Java `int` is a 32-bit signed integer with range:

`Integer.MIN_VALUE = -2^31` to `Integer.MAX_VALUE = 2^31 - 1`.

Multiplying two `int` values is still performed in the `int` type. If the mathematical result falls outside this range, the value overflows according to Java's integer rules; multiplication does not automatically throw `ArithmeticException`.

Example:

~~~java
int a = 50_000;
int b = 50_000;

int product = a * b;
System.out.println(product);
~~~

The mathematical product is 2,500,000,000, which is greater than `Integer.MAX_VALUE` (2,147,483,647). Therefore, the `product` variable receives the overflowed value:

~~~text
-1794967296
~~~

A common mistake is assigning that result to a `long`:

~~~java
long product = a * b; // Still overflows
~~~

Both operands are still `int`, so the multiplication happens in `int` first. Only after the overflowed result is produced does Java widen that value to `long`. Changing the type of the receiving variable cannot recover the lost bits.

If you want to use ordinary multiplication, you must widen at least one operand before multiplying:

~~~java
long product = (long) a * b;
~~~

Now the multiplication is performed in `long`, so the product of the two `int` values is preserved accurately.

## 2. Math.multiplyFull since Java 9

Java 9 added `Math.multiplyFull(int x, int y)`. The method takes two `int` operands and returns the full product as a `long`:

~~~java
long product = Math.multiplyFull(a, b);
~~~

For any two `int` values, the mathematical product always fits within the `long` range:

- The largest magnitude of an operand is \(2^{31}\).
- The largest magnitude of the product does not exceed \(2^{31} \times 2^{31} = 2^{62}\).
- `long` has a range from \(-2^{63}\) to \(2^{63}-1\), so it can hold every product of two `int` values.

Therefore, `Math.multiplyFull(int, int)` can return the exact product of every pair of `int` values, even when the result cannot be represented as an `int`. With this overload, there is no need to handle product overflow by catching an exception.

Example:

~~~java
int a = 50_000;
int b = 50_000;

long product = Math.multiplyFull(a, b);
System.out.println(product);
~~~

Output:

~~~text
2500000000
~~~

The result is returned directly as a `long`, without going through an `int` multiplication step.

## 3. Comparing the three ways to multiply

| Expression | Type performing multiplication | Behavior when product exceeds int |
|---|---|---|
| `long p = a * b;` | `int` | Overflows before widening |
| `long p = (long) a * b;` | `long` | Preserves the exact product of two ints |
| `long p = Math.multiplyFull(a, b);` | API returning full `long` product | Preserves the exact product of two ints |

Casting before multiplication and `multiplyFull` can both yield the exact result. `multiplyFull` clearly expresses the intent to compute the full product of two `int` values, which is especially useful when reading numerical code or when preferring an API designed specifically for this case.

Note: the cast must happen before the multiplication. Both of the following are too late:

~~~java
long p1 = (long) (a * b); // a * b already evaluated in int
long p2 = 1L * (a * b);   // Expression in parentheses already overflowed
~~~

## 4. Difference from Math.multiplyExact

`Math.multiplyExact` addresses a different requirement: performing multiplication and reporting an error if the result cannot be represented by the return type.

For two `int` operands:

~~~java
int safe = Math.multiplyExact(1_000, 2_000);
// safe == 2_000_000

int overflow = Math.multiplyExact(50_000, 50_000);
// Throws ArithmeticException
~~~

Comparison:

- **`Math.multiplyFull(int, int)`:** returns the exact product as a `long`, even when the product exceeds the `int` range.
- **`Math.multiplyExact(int, int)`:** returns an `int`; if the product does not fit in an `int`, throws `ArithmeticException`.
- **`(long) a * b`:** performs the multiplication in `long`, suitable when you only need to widen the operands before multiplying.

Choose according to your program's contract. If the result must retain the full product of two `int` values, use `multiplyFull` or widen an operand before multiplying. If the result must fit in an `int` and overflow must be detected, use `multiplyExact`.

## 5. Complete runnable example

Create the file **MultiplyFullDemo.java**:

~~~java
public class MultiplyFullDemo {

    private static long fullProduct(int left, int right) {
        long actual = Math.multiplyFull(left, right);
        long widenedMultiplication = (long) left * right;

        if (actual != widenedMultiplication) {
            throw new AssertionError("Unexpected full product");
        }
        return actual;
    }

    private static void printProduct(int left, int right) {
        System.out.println(
                left + " * " + right + " = "
                        + fullProduct(left, right));
    }

    public static void main(String[] args) {
        int a = 50_000;
        int b = 50_000;

        int intProduct = a * b;
        long widenedTooLate = a * b;
        long fullProduct = Math.multiplyFull(a, b);
        long widenedBeforeMultiply = (long) a * b;

        System.out.println("int multiplication = " + intProduct);
        System.out.println("widened after multiply = " + widenedTooLate);
        System.out.println("multiplyFull = " + fullProduct);
        System.out.println("cast before multiply = " + widenedBeforeMultiply);

        try {
            Math.multiplyExact(a, b);
            throw new AssertionError("Expected int overflow");
        } catch (ArithmeticException expected) {
            System.out.println("multiplyExact(int, int) = overflow detected");
        }

        printProduct(Integer.MAX_VALUE, Integer.MAX_VALUE);
        printProduct(Integer.MIN_VALUE, Integer.MIN_VALUE);
        printProduct(Integer.MIN_VALUE, Integer.MAX_VALUE);
        printProduct(-50_000, 50_000);
    }
}
~~~

Compile and run with JDK 17 or later:

~~~bash
javac --release 17 -Xlint:all -d out MultiplyFullDemo.java
java -cp out MultiplyFullDemo
~~~

Exact output:

~~~text
int multiplication = -1794967296
widened after multiply = -1794967296
multiplyFull = 2500000000
cast before multiply = 2500000000
multiplyExact(int, int) = overflow detected
2147483647 * 2147483647 = 4611686014132420609
-2147483648 * -2147483648 = 4611686018427387904
-2147483648 * 2147483647 = -4611686016279904256
-50000 * 50000 = -2500000000
~~~

The `fullProduct` method also cross-checks the `multiplyFull` result against multiplication after widening an operand. The boundary pairs verify the largest positive product, the product of the two smallest negative values, and a negative product of large magnitude.

## 6. When is BigInteger needed?

`multiplyFull(int, int)` returns `long`, because the product of two `int` values always fits in a `long`. This is not true for two arbitrary `long` operands: their product can exceed the 64-bit range.

If business logic needs to preserve the exact product of arbitrarily large integers, use `BigInteger`:

~~~java
import java.math.BigInteger;

BigInteger left = new BigInteger("9000000000000000000");
BigInteger right = new BigInteger("9000000000000000000");

BigInteger product = left.multiply(right);
System.out.println(product);
~~~

Do not replace `multiplyFull(int, int)` with `BigInteger` if the data domain is guaranteed to be two `int` values and `long` meets the requirements. Choose the result type according to data bounds and the required contract.

## 7. Common mistakes

### Only changing the receiving variable type to long

`long result = x * y` still multiplies in `int`. Cast at least one operand before multiplication or call `Math.multiplyFull`.

### Casting after multiplying

`(long) (x * y)` does not fix an overflow that has already occurred. The cast must be placed on an operand before the `*` operator.

### Confusing multiplyFull with multiplyExact

`multiplyFull` returns the full result in a wider type. `multiplyExact` checks whether the result fits in the return type and throws an exception if it does not.

### Assuming all integer multiplications throw an exception on overflow

The integer `*` operator does not automatically throw an exception on overflow. You must use the `multiplyExact` API if you want to detect that case.

### Thinking multiplyFull supports any pair of longs

This lesson uses the overload that accepts two `int` values. The product of two arbitrary `long` values is not guaranteed to fit in a `long`; if arbitrary precision is needed, use `BigInteger`.

### Failing to test boundary values

Examples with small numbers often fail to expose overflow. Always test `Integer.MAX_VALUE`, `Integer.MIN_VALUE`, negative numbers, and products exceeding `int`.

## 8. Checklist

- [ ] Verified the types of both operands before multiplication.
- [ ] Avoided assigning `int * int` to `long` expecting automatic overflow prevention.
- [ ] Used `Math.multiplyFull(int, int)` when needing the full `long` product.
- [ ] Distinguished `multiplyFull` from `multiplyExact`.
- [ ] Cast an operand before multiplication if using ordinary `long` multiplication.
- [ ] Used `BigInteger` when the data domain exceeds `long`'s capacity.
- [ ] Tested large positive numbers, negative numbers, and `int` boundary values.
- [ ] Compiled the example using an appropriate Java level.
