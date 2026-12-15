# Math.scalb and Multiplying by a Power of Two

`Math.scalb(x, n)` computes the value corresponding to **x times 2 to the power n**, following the rounding rules of the resulting floating-point type. It is suitable when an algorithm needs to rescale in base two, especially when you want to avoid constructing a separate power-of-two value that might overflow or underflow to zero before the multiplication.

The API has existed since Java 6 and remains applicable in the modern JDK. Understanding it requires connecting mathematical multiplication to the finite range of `float` and `double`.

## 1. Reading the Two Parameters in Their Exact Roles

Signatures:

```java
public static double scalb(double d, int scaleFactor)
public static float scalb(float f, int scaleFactor)
```

`scaleFactor` is the exponent of two, not a direct multiplier.

| Call | Mathematical operation | Result |
| --- | --- | --- |
| `Math.scalb(1.5, 3)` | 1.5 × 2³ | `12.0` |
| `Math.scalb(1.5, -2)` | 1.5 × 2⁻² | `0.375` |
| `Math.scalb(1.5, 0)` | 1.5 × 1 | `1.5` |

A positive exponent increases magnitude; a negative exponent decreases magnitude, within the representable result range. Because powers of two are always positive, a non-NaN result preserves the sign of the first argument, including signed zero.

The API contract requires the result to match a floating-point multiplication rounded exactly once. See [Math.scalb(double,int)](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Math.html#scalb(double,int)) and the [float overload](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Math.html#scalb(float,int)).

## 2. Why Is Base Two Special for Binary Floating-Point Numbers?

A normalized number can be pictured as:

```text
sign × significand × 2^exponent
```

Within the range that remains exactly representable, multiplying by a power of two primarily shifts the exponent scale rather than creating a new sequence of binary digits. For example, `1.5` is `1.1` in binary; multiplying by `2³` gives `1100`, which is `12`.

However, this model does not imply that `scalb` is always exact and invertible for every input. When the result enters the subnormal region or goes out of range, rounding, information loss, and overflow must be considered.

### Two Distinct Milestones of `double`

| Constant | Meaning |
| --- | --- |
| `Double.MIN_NORMAL` | Smallest positive normal number, 2⁻¹⁰²² |
| `Double.MIN_VALUE` | Smallest nonzero positive number, 2⁻¹⁰⁷⁴ |

`MIN_VALUE` is not the smallest (most negative) number. Positive values between zero and `MIN_NORMAL` are subnormal numbers, whose relative precision decreases as they approach zero.

See [Double constants](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Double.html#MIN_NORMAL).

## 3. Complete Program: From Simple Scaling to Representation Boundaries

Create the file `ScalbDemo.java`:

```java
public class ScalbDemo {
    public static void main(String[] args) {
        show("up", 1.5, 3);
        show("down", 1.5, -2);
        show("normal-to-subnormal", Double.MIN_NORMAL, -1);
        show("overflow", Double.MAX_VALUE, 1);
        show("half-min", Double.MIN_VALUE, -1);
        show("three-min-halved", 3.0 * Double.MIN_VALUE, -1);
        show("negative-half-min", -Double.MIN_VALUE, -1);
        show("negative-zero", -0.0, 100);
        show("infinity", Double.NEGATIVE_INFINITY, -100);
        System.out.println("nan=" + Double.isNaN(Math.scalb(Double.NaN, 10)));
        System.out.println("float=" + Math.scalb(1.5f, 3));
        System.out.println("scalb.tiny-up=" + Math.scalb(Double.MIN_VALUE, 1074));
        System.out.println("pow.tiny-up=" + (Double.MIN_VALUE * Math.pow(2.0, 1074)));
        System.out.println("scalb.large-down=" + Math.scalb(Double.MAX_VALUE, -1075));
        System.out.println("pow.large-down=" + (Double.MAX_VALUE * Math.pow(2.0, -1075)));
    }

    private static void show(String label, double value, int scale) {
        double result = Math.scalb(value, scale);
        System.out.println(label + "=" + result + ", hex=" + Double.toHexString(result));
    }
}
```

`Double.toHexString` makes the binary structure visible. The letter `p` in the hex representation introduces a **base-two** exponent; it is not a base-16 exponent.

### Compiling and Running

Save the file as UTF-8 without BOM. Open a terminal in the directory containing the file, using JDK 17 or later with `javac` and `java` on `PATH`:

```powershell
New-Item -ItemType Directory -Force out | Out-Null
javac --release 17 -d out ScalbDemo.java
java -cp out ScalbDemo
```

Stdout verified on Microsoft OpenJDK 21.0.9:

```text
up=12.0, hex=0x1.8p3
down=0.375, hex=0x1.8p-2
normal-to-subnormal=1.1125369292536007E-308, hex=0x0.8p-1022
overflow=Infinity, hex=Infinity
half-min=0.0, hex=0x0.0p0
three-min-halved=9.9E-324, hex=0x0.0000000000002p-1022
negative-half-min=-0.0, hex=-0x0.0p0
negative-zero=-0.0, hex=-0x0.0p0
infinity=-Infinity, hex=-Infinity
nan=true
float=12.0
scalb.tiny-up=1.0
pow.tiny-up=Infinity
scalb.large-down=4.4408920985006257E-16
pow.large-down=0.0
```

Extremely small decimal numbers are hard to read by eye; the hex form beside them helps verify the binary value of the result.

## 4. Explaining the Boundary Cases

### 4.1. Entering the Subnormal Range Does Not Mean Reaching Zero

`scalb(Double.MIN_NORMAL, -1)` divides the smallest normal milestone by two. The result is a positive subnormal number that is still nonzero and, in this case, exactly representable:

```text
0x0.8p-1022
```

The subnormal range allows magnitude to decrease gradually instead of every result below the normal threshold immediately becoming zero.

### 4.2. Overflow Can Still Happen in the Final Result

`scalb(Double.MAX_VALUE, 1)` multiplies the largest finite number by two, exceeding the range of `double`, so it returns `Infinity`.

`scalb` avoids certain errors caused by intermediate values; it does not infinitely expand the type's range and does not throw an exception to report floating-point overflow.

### 4.3. Rounding Near Zero Can Lose Information

Let `m = Double.MIN_VALUE`. The mathematical value `m / 2` lies halfway between `0` and `m`. Under round-to-nearest, ties-to-even, the result is `+0.0`.

The value `3m / 2` lies halfway between `m` and `2m`; the chosen result is `2m`, as seen on the `three-min-halved` line.

"Even" here refers to the last bit of the rounded representation, not to checking whether a decimal number is divisible by two in everyday intuition.

For the negative input `-m`, the same scaling returns `-0.0`, preserving the source sign. The negative sign of zero appears directly on stdout.

### 4.4. Scaling Down Is Not Always Reversible

Illustrative snippet:

```java
double x = Double.MIN_VALUE;
double smaller = Math.scalb(x, -1);     // 0.0
double restored = Math.scalb(smaller, 1); // still 0.0
```

Once the first step has lost information, the next step cannot recreate the original value. The `scalb` documentation also notes that scaling down and back up may not return the original value when results are subnormal.

## 5. Why Not Always Write `x * Math.pow(2.0, n)`?

On paper, both expressions follow the same formula. In the machine, the expression using `pow` materializes an intermediate result first and then multiplies.

### Intermediate Power Overflowing

```java
Math.scalb(Double.MIN_VALUE, 1074)
```

has the mathematical result `2⁻¹⁰⁷⁴ × 2¹⁰⁷⁴ = 1`, and the program receives `1.0`.

Meanwhile:

```java
Double.MIN_VALUE * Math.pow(2.0, 1074)
```

computes `2¹⁰⁷⁴` first. That value cannot be represented as a finite `double`, so the intermediate step becomes `Infinity`, pulling the final result to `Infinity`.

### Intermediate Power Rounding to Zero

In the opposite direction:

```java
Math.scalb(Double.MAX_VALUE, -1075)
```

yields a positive finite result around `4.44 × 10⁻¹⁶`.

However, `Math.pow(2.0, -1075)` rounds to `0.0` before multiplying by `MAX_VALUE`, so the two-step calculation produces `0.0`.

These examples show a difference in **evaluation path over finite floating-point numbers**, not a difference in the mathematical formula over real numbers. When the requirement is specifically multiplying by an integer power of two, `scalb` directly expresses the intent and rounding contract.

## 6. Sign, NaN, and Infinity

| First input | `scalb` result |
| --- | --- |
| NaN | NaN |
| `+Infinity` or `-Infinity` | Infinity with the same sign |
| `+0.0` or `-0.0` | Zero with the same sign |
| Nonzero finite number | Result per scaling and rounding rules; preserves sign if not NaN |

Scaling an infinite value does not bring it back to finite. Scaling `-0.0` by a positive exponent does not turn it into a nonzero negative number either.

Use `Double.isNaN` or `Double.isFinite` when the algorithm needs to classify results. The decision to permit infinity/NaN must come from computational requirements, not merely from the fact that the method call did not throw an error.

## 7. Choosing Types and Writing Correct Expressions

### `float` and `double`

```java
float narrow = Math.scalb(1.5f, 3);
double wide = Math.scalb(1.5, 3);
```

The `f` suffix selects a `float` value; the literal `1.5` is a `double`. The exponent argument is `int` in both overloads.

Choose the type of the input value intentionally. The two types differ in range and precision, so a scaling operation that stays finite in `double` may already exceed the range of `float`.

### `^` Is Not Exponentiation in Java

The formula `x × 2^n` in mathematical text uses caret notation for exponentiation. In Java code, `^` is bitwise or boolean XOR for compatible operand types, not an exponentiation operator.

Similarly, `1 << n` is an integer bit shift. It has its own type rules, shift-distance masking, and integer overflow behavior, so it is not a general way to construct powers of two for floating-point numbers with negative or large exponents.

Use:

```java
double factor = Math.scalb(1.0, n);
```

when you genuinely need a standalone representable `double` factor. If the goal is to multiply `x` by that scale, call `Math.scalb(x, n)` directly to avoid creating a non-representable intermediate factor.

### Capturing the Return Value

`scalb` does not modify the input variable:

```java
double x = 1.5;
double scaled = Math.scalb(x, 3);
// x is still 1.5; scaled is 12.0
```

## 8. Practical Applications and Limitations

This operation is useful in algorithms that adjust binary scale, separate magnitude and exponent, or process numeric data across many orders of magnitude.

However, choosing an appropriate scale is only one part of an algorithm. Subsequent additions/subtractions can still lose precision; other steps can still overflow. Do not treat a `scalb` call as proof that an entire computation is numerically stable.

When testing, include at least these groups:

- Normal values with positive, negative, and zero exponents.
- Values near the normal/subnormal boundary.
- Values at risk of overflow and underflow to zero.
- Negative signs, signed zero, infinity, and NaN.
- The `float` or `double` type matching the actual data.

## 9. Self-Check

1. Predict `Math.scalb(-1.5, -2)` and explain its sign.
2. Why can `Double.MIN_NORMAL / 2` still be nonzero?
3. Why can scaling `Double.MIN_VALUE` down and then back up fail?
4. At which intermediate step do the last two examples in the program fail when using `pow`?
5. Why does `1 << n` not replace general floating-point scaling?

Treat `scalb` as **scaling by a power of two with a correctly rounded result**, while still respecting the finite range, subnormal numbers, and special values of floating-point types.
