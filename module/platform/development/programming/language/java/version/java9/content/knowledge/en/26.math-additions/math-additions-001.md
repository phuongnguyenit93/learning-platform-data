# Fused Multiply-Add with Math.fma in Java

## 1. What is Math.fma?

Math.fma performs a fused multiply-add operation: it multiplies two numbers, adds a third number, and rounds only once for the final result.

Syntax:

~~~java
double result = Math.fma(a, b, c);
float resultFloat = Math.fma(x, y, z);
~~~

Mathematically, the calculation is:

\[
\operatorname{fma}(a,b,c)=a\times b+c
\]

The difference lies in how floating-point arithmetic is computed:

- The conventional expression a * b + c performs the multiplication, rounds the product to the result type, then adds c and rounds a second time.
- Math.fma computes the product and sum with sufficient intermediate precision so that rounding occurs only once at the final result.

Therefore, Math.fma can produce a different result from the expression a * b + c. This difference matters when the product and the addend nearly cancel each other out, or when the intermediate product exceeds the representable range while the final sum remains representable.

Math.fma belongs to the java.lang.Math class, so no import is needed. The float and double overloads have been available since Java 9.

## 2. Why does single rounding matter?

The float and double types store numbers in binary form with a finite number of bits. Many decimal values cannot be represented exactly. Each operation may have to round to the nearest representable value.

With the expression a * b + c, the product a * b may be rounded before adding c. If c is close to the negation of the exact product, a small discrepancy from the first rounding can become a large part of the final result.

Math.fma avoids that intermediate rounding. The method computes the exact value of the product and sum under fused multiply-add semantics and then rounds once to the float or double type.

This does not mean Math.fma produces infinite precision. The input operands are still finitely represented float or double values; the final result must also be rounded to the corresponding type. FMA only eliminates the intermediate rounding between multiplication and addition.

## 3. Example of difference due to cancellation

The following example chooses two numbers very close to 1. Their exact product is slightly less than 1, but when storing only the multiplication result as a double, this value is rounded to 1.0. When subtracting 1.0, the conventional expression produces 0.0.

Math.fma preserves that small difference until the final rounding:

~~~java
double epsilon = Math.scalb(1.0, -27);
double a = 1.0 + epsilon;
double b = 1.0 - epsilon;

double separate = a * b - 1.0;
double fused = Math.fma(a, b, -1.0);

System.out.println("separate: " + separate);
System.out.println("fused: " + fused);
~~~

Output:

~~~text
separate: 0.0
fused: -5.551115123125783E-17
~~~

The fused value corresponds to -2^-54. Conventional multiplication rounded the product before subtracting 1.0, so the small information was lost. Math.fma performs the multiply-add as a single fused operation and retains a more accurate remainder.

This is a classic example showing that two expressions with the same algebraic formula can still produce different results when computed with floating-point numbers.

## 4. FMA can avoid overflow in the intermediate result

Another benefit is that FMA does not round the intermediate product to infinity before adding the third term. If the exact product exceeds the double range while the final exact sum remains within the representable range, Math.fma can return a finite result.

~~~java
double separate = 1.0e308 * 2.0 - 1.0e308;
double fused = Math.fma(1.0e308, 2.0, -1.0e308);

System.out.println("overflow separate: " + separate);
System.out.println("overflow fused: " + fused);
~~~

Output:

~~~text
overflow separate: Infinity
overflow fused: 1.0E308
~~~

In the conventional expression, the multiplication 1.0e308 * 2.0 exceeds the double range and becomes Infinity. Subtracting 1.0e308 afterward still leaves Infinity. Math.fma computes the product and sum as a fused operation, so the final result is 1.0e308.

FMA cannot prevent all overflow cases. If the final exact result itself exceeds the data type's range, the result can still be Infinity.

## 5. The float and double overloads

Math.fma has two primary overloads:

~~~java
public static double fma(double a, double b, double c)

public static float fma(float a, float b, float c)
~~~

The overload is selected based on the operand types:

~~~java
double doubleResult = Math.fma(1.5, 2.0, 4.0);
float floatResult = Math.fma(1.5f, 2.0f, 0.25f);

System.out.println(doubleResult);
System.out.println(floatResult);
~~~

Output:

~~~text
7.0
3.25
~~~

When using the f suffix, literals like 1.5f and 2.0f have type float, so the float overload is selected. If double literals or double variables are passed, the double overload is selected.

Do not arbitrarily convert all operands to double if the algorithm requires a float result. Changing the type alters both the precision and the range of the result.

## 6. Applications in numerical formulas and algorithms

### Evaluating linear expressions

For the expression a*x + b, you can use:

~~~java
double y = Math.fma(a, x, b);
~~~

The multiplication and addition are fused. This approach is suitable for repeated computations in numerical modeling, simulation, graphics, and signal processing where rounding error needs to be controlled.

### Evaluating polynomials using Horner's method

The polynomial:

\[
p(x)=a_0x^2+a_1x+a_2
\]

can be rewritten in Horner's form:

\[
p(x)=(a_0x+a_1)x+a_2
\]

Use Math.fma to fuse each step:

~~~java
double x = 5.0;
double a0 = 2.0;
double a1 = 3.0;
double a2 = 4.0;

double result = Math.fma(Math.fma(a0, x, a1), x, a2);
System.out.println(result);
~~~

Output:

~~~text
69.0
~~~

Horner's method reduces the number of multiplications required compared to direct expansion. Using FMA for each step also reduces the number of intermediate roundings in the multiply-add pairs.

### Dot product and accumulation

In a loop computing the sum of products of two arrays, you can write:

~~~java
double sum = 0.0;

for (int i = 0; i < left.length; i++) {
    sum = Math.fma(left[i], right[i], sum);
}
~~~

Each iteration fuses the multiplication of two elements with addition into the running total. This can reduce error compared to computing the product separately and then adding it to sum.

However, the sum is still rounded after each iteration. The result also depends on the addition order, input data, and relative magnitudes of the numbers. For high-precision requirements, consider compensated summation algorithms, summation order, or an appropriate numerical library; using FMA alone does not guarantee that all errors disappear.

## 7. Special values: NaN and infinity

Math.fma follows IEEE 754 floating-point rules for special values. Several cases to note:

- If any of the three arguments is NaN, the result is NaN.
- If one operand of the multiplication is infinity and the other is 0, the multiplication is undefined and the result is NaN.
- If the product is signed infinity and the addend is infinity of the opposite sign, the result is NaN.
- If the final exact result exceeds the range of float or double, the result may be infinity.

Do not use the == comparison to check for NaN because NaN is not equal to itself. Use Double.isNaN or Float.isNaN:

~~~java
double value = Math.fma(Double.POSITIVE_INFINITY, 0.0, 1.0);

System.out.println(Double.isNaN(value));
~~~

Output:

~~~text
true
~~~

If the data domain allows NaN or infinity, decide clearly how to handle them in business logic and test the corresponding boundary cases.

## 8. Math.fma and strict floating-point in modern Java

Math.fma has been available since Java 9. Java 17 standardized floating-point expression execution under strict semantics across all platforms via JEP 306. Therefore, starting with Java 17, the strictfp keyword is no longer needed to require float and double operations to follow strict semantics.

This does not turn conventional multiply-add into an FMA operation. If fused multiply-add semantics with a single rounding are needed, call Math.fma explicitly.

Math.fma is a choice about operation semantics and precision. Do not assume that the compiler will automatically replace every a * b + c expression with this call, because the two approaches can produce different results.

## 9. When should and shouldn't you use Math.fma?

Consider using Math.fma when:

- The formula has the form a*b+c and rounding error significantly affects the result.
- Two terms nearly cancel each other out.
- You want to avoid overflow or loss of information in the intermediate product when the final sum is still finite.
- Numerical algorithms such as Horner's method, dot products, or simulations benefit from fused multiply-add.
- You need results strictly following IEEE 754 fused multiply-add semantics.

Do not treat FMA as a replacement for every multiply-add:

- If the result is not sensitive to rounding error, an FMA call may offer no practical benefit.
- FMA can yield a different result from the program's previous result; when replacing expressions, retest boundary cases.
- FMA does not turn double into an exact decimal type and does not replace BigDecimal for financial calculations requiring decimal rules.
- Do not assume FMA is always faster. Performance depends on the JVM, CPU, and workload; measure on real data if speed is a goal.
- FMA does not fix incorrect algorithm ordering, bad input data, or accumulated errors from other calculations.

## 10. Complete compilable example

**File MathFmaDemo.java:**

~~~java
public class MathFmaDemo {
    public static void main(String[] args) {
        double epsilon = Math.scalb(1.0, -27);
        double a = 1.0 + epsilon;
        double b = 1.0 - epsilon;

        double separate = a * b - 1.0;
        double fused = Math.fma(a, b, -1.0);
        System.out.println("separate: " + separate);
        System.out.println("fused: " + fused);

        double separateOverflow = 1.0e308 * 2.0 - 1.0e308;
        double fusedOverflow = Math.fma(1.0e308, 2.0, -1.0e308);
        System.out.println("overflow separate: " + separateOverflow);
        System.out.println("overflow fused: " + fusedOverflow);

        float floatResult = Math.fma(1.5f, 2.0f, 0.25f);
        System.out.println("float result: " + floatResult);

        double x = 5.0;
        double polynomial = Math.fma(Math.fma(2.0, x, 3.0), x, 4.0);
        System.out.println("polynomial: " + polynomial);
    }
}
~~~

Compile and run with Java 17 or later:

~~~bash
javac --release 17 -Xlint:all MathFmaDemo.java
java MathFmaDemo
~~~

Standard output:

~~~text
separate: 0.0
fused: -5.551115123125783E-17
overflow separate: Infinity
overflow fused: 1.0E308
float result: 3.25
polynomial: 69.0
~~~

The program demonstrates differences in results, not just API syntax. The first two lines show that FMA preserves the remainder lost when rounding a separate product. The next two lines show that FMA can avoid overflow in the intermediate result. The last two lines confirm the float overload and applying FMA to a polynomial.

## 11. Common mistakes

- **Assuming Math.fma is always identical to a*b+c:** the two approaches can differ due to the number of roundings.
- **Thinking FMA increases precision to infinity:** operands and results are still constrained by float or double.
- **Testing only ordinary numeric cases:** you should also test cancellation, large values, NaN, infinity, and zero if those cases can occur.
- **Unintended type conversion:** literals with the f suffix select the float overload; literals without a suffix are normally double.
- **Using FMA for currency:** FMA is still binary floating-point arithmetic. For currency requiring decimal rules, use BigDecimal with an appropriate rounding policy.
- **Assuming FMA is always faster:** performance depends on the execution environment. Run benchmarks when optimization is needed.
- **Assuming Java automatically fuses all multiply-adds:** call Math.fma explicitly when single-rounding semantics are required.

## 12. Key takeaways

Math.fma(a, b, c) computes a*b+c with a single rounding at the final result. This API has been available since Java 9 and provides overloads for float and double. FMA is useful when multiply-add is sensitive to rounding error, when numbers nearly cancel out, or when the intermediate product could overflow even though the final result remains finite. Use it in linear formulas, Horner's method, and accumulation when appropriate; also retest results because FMA can differ from separate multiplication followed by addition. FMA eliminates one source of rounding error, but it does not replace proper numerical algorithm design.
