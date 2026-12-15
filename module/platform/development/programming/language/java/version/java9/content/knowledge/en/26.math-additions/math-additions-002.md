# Rounding Differences Between fma and Two Separate Operations

## 1. What is fused multiply-add?

A fused multiply-add (FMA) operation evaluates the expression:

```text
x * y + z
```

as a single combined operation: the exact product of `x` and `y` is added to `z`, and only then is the entire result rounded once to the target floating-point type.

Since Java 9, the `java.lang.Math` class provides `Math.fma`; `StrictMath` also provides `StrictMath.fma`. Both have overloads for `float` and `double`.

```java
double fused = Math.fma(x, y, z);
```

For three `double` arguments, the result is equivalent to computing the mathematically exact `x * y + z` on the binary values represented by the three variables, and then rounding once to `double`. For the `float` overload, the result is rounded once to `float`.

FMA is especially useful in numerical computing because separate multiplication and addition usually perform two roundings: once after multiplication and once after addition.

## 2. How do two separate operations round?

The `double` type in Java represents numbers in a 64-bit binary floating-point format. Most decimal real numbers cannot be represented exactly with a finite number of bits, so values are rounded to the nearest `double`.

When separating multiplication and addition:

```java
double product = x * y;
double result = product + z;
```

the process consists of two steps:

1. Compute the product `x * y`, then round the product to `double` to store in `product`.
2. Add the rounded value to `z`, then round the sum result to `double`.

Information lost in the first rounding cannot be recovered in the subsequent addition. Even when the final result of the exact expression is representable, a rounded intermediate value can cause the separate calculation to yield a different result.

With FMA, the intermediate product is not rounded separately. Addition is performed on the exact product, and only the final result is rounded.

## 3. Example showing a clear difference in results

Choose the values:

```text
epsilon = 2^-27
x = 1 + epsilon
y = 1 - epsilon
z = -1
```

The values `x`, `y`, and `z` are all exactly representable as `double`. The exact product is:

```text
x * y = (1 + 2^-27)(1 - 2^-27)
      = 1 - 2^-54
```

The two adjacent `double` numbers surrounding this product are `1.0` and `1.0 - 2^-53`. The exact value `1.0 - 2^-54` lies halfway between them. The round-to-nearest, ties-to-even rule selects `1.0`.

Therefore, the separate calculation performs:

```text
rounded product = 1.0
separate result = 1.0 + (-1.0) = 0.0
```

FMA preserves the exact product until adding `-1.0`:

```text
(1 - 2^-54) + (-1)
= -2^-54
```

The value `-2^-54` is exactly representable as a `double`, so FMA returns a non-zero value.

## 4. Runnable Java program

The example uses `Math.scalb(1.0d, -27)` to construct an exact power of two. This avoids relying on writing an approximate decimal number for epsilon.

```java
public class FmaRoundingDemo {
    public static void main(String[] args) {
        double epsilon = Math.scalb(1.0d, -27);
        double x = 1.0d + epsilon;
        double y = 1.0d - epsilon;
        double z = -1.0d;

        double product = x * y;
        double separate = product + z;
        double fused = Math.fma(x, y, z);

        System.out.println("epsilon = " + epsilon);
        System.out.println("x = " + x);
        System.out.println("y = " + y);
        System.out.println("rounded product = " + product);
        System.out.println("separate result = " + separate);
        System.out.println("fma result = " + fused);
        System.out.println("separate hex = " + Double.toHexString(separate));
        System.out.println("fma hex = " + Double.toHexString(fused));
        System.out.println("fma exact expected = "
                + (-Math.scalb(1.0d, -54)));
    }
}
```

Save the source code in `FmaRoundingDemo.java`, then compile and run with Java 17 or later:

```bash
javac --release 17 -Xlint:all FmaRoundingDemo.java
java FmaRoundingDemo
```

Output:

```text
epsilon = 7.450580596923828E-9
x = 1.0000000074505806
y = 0.9999999925494194
rounded product = 1.0
separate result = 0.0
fma result = -5.551115123125783E-17
separate hex = 0x0.0p0
fma hex = -0x1.0p-54
fma exact expected = -5.551115123125783E-17
```

The hexadecimal representation makes the result clear: the separate calculation returns zero, whereas FMA returns `-2^-54`. The example was compiled with `javac --release 17 -Xlint:all` and executed with the output above.

## 5. Math.fma and StrictMath.fma

Both APIs serve the same purpose and follow the same FMA rules:

```java
double a = Math.fma(x, y, z);
double b = StrictMath.fma(x, y, z);
```

- `Math.fma` belongs to the `Math` class and is the standard choice for the FMA operation.
- `StrictMath.fma` belongs to the `StrictMath` class and provides the same operation under the `StrictMath` contract.

Do not replace FMA with the expression `x * y + z` if the program specifically requires single-rounding semantics. Conversely, if you need to preserve the result of two separate rounding steps, write and store the intermediate product explicitly.

## 6. Where does FMA help reduce error?

FMA is often useful in algorithms that repeat multiply-add operations:

### Evaluating polynomials in Horner's form

The polynomial:

```text
a*x*x + b*x + c
```

can be arranged in Horner's form:

```text
(a*x + b)*x + c
```

Use FMA for each step:

```java
double value = Math.fma(Math.fma(a, x, b), x, c);
```

Each FMA call performs one multiply-add with a single rounding. This generally reduces intermediate roundings compared to separate multiplications and additions.

### Dot product

When accumulating the products of two numeric arrays:

```java
double sum = 0.0d;
for (int i = 0; i < left.length; i++) {
    sum = Math.fma(left[i], right[i], sum);
}
```

Each iteration computes `left[i] * right[i] + sum` using a single FMA operation. This avoids rounding the product separately before adding it to the sum. The running accumulation still rounds on each iteration, so FMA does not eliminate all algorithmic error.

## 7. FMA does not mean every result is always "better"

FMA computes the exact result of the multiply-add expression on the represented input values, then rounds once. This is a stronger mathematical guarantee than two separate rounding steps, but limitations still apply:

- Input variables may already be approximations of the original real data.
- A single rounding at the final result can still introduce error.
- Errors due to the algorithm, problem conditioning, or cancellation can still exist.
- FMA results may differ from those of legacy programs that relied on two rounding steps.
- Not every expression should be converted to FMA; verify numerical requirements and result semantics.

If a program must remain strictly compatible with published results or a legacy computation format, replacing separate multiply-add with FMA can alter the output even though FMA is more accurate for the corresponding mathematical expression.

## 8. Performance and determinism notes

`Math.fma` explicitly expresses the intent to use a fused operation. The JVM may leverage hardware FMA support, but do not assume every machine achieves the same speedup. When performance matters, benchmark on your actual JDK, CPU, and data.

Starting in Java 17, Java floating-point expressions always use strict semantics. The example above uses `javac --release 17` for clear, reproducible intermediate behavior. FMA remains an operation requested explicitly via `Math.fma` or `StrictMath.fma`; a regular multiply-add expression must not be treated as a substitute contract for that API.

## 9. When should you use which operation?

| Requirement | How to write it |
|---|---|
| Need a multiply-add with single rounding | `Math.fma(x, y, z)` |
| Need to preserve two separate rounding steps | `double p = x * y; double r = p + z;` |
| Evaluating Horner's form or dot product needing fewer intermediate roundings | Use `Math.fma` in each step |
| Need to maintain results compatible with separate calculation | Keep separate multiplication and addition, verify with tests |
| Unsure about numerical sensitivity of the algorithm | Compare errors over a representative data domain before switching |

## 10. Code review checklist

1. Does the expression have the form `x * y + z` or a multiply-add inside a loop?
2. Do the numerical requirements call for one rounding or two roundings?
3. Are the inputs close to a midpoint between two representable values where intermediate rounding can change the result?
4. Is the result used in an error-sensitive algorithm, such as Horner's method or a dot product?
5. Would switching to FMA change results promised by the API or output data?
6. Do test examples verify both decimal values and hexadecimal representations at boundary cases?
7. If performance is a concern, has it been benchmarked on the target runtime environment?

`Math.fma` and `StrictMath.fma` are Java 9 APIs for performing fused multiply-add with a single rounding. The core difference is that FMA adds to the exact product before rounding; separate multiplication and addition round the product first and then add.