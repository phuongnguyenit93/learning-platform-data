# Math.copySign and Preserving a Value's Sign

`Math.copySign(magnitude, sign)` produces a floating-point number that takes its **magnitude from the first argument** and its **sign from the second argument**. It is useful when a computation produces a new magnitude, but the algorithm needs to retain the sign of another value, including the negative sign of `-0.0`.

Both `double` and `float` overloads have existed since Java 6 and are still used in the current JDK. This lesson practices on a modern JDK, focusing on the contract of the sign-replacement operation.

## 1. Understanding the Roles of the Two Arguments

Signatures:

```java
public static double copySign(double magnitude, double sign)
public static float copySign(float magnitude, float sign)
```

How to read it:

```text
magnitude of magnitude + sign of sign -> new result
```

Examples:

| Call | Result | Explanation |
| --- | --- | --- |
| `Math.copySign(3.5, -2.0)` | `-3.5` | Takes magnitude 3.5 and negative sign |
| `Math.copySign(-3.5, 2.0)` | `3.5` | Original sign of the first argument is replaced |
| `Math.copySign(3.5, -0.0)` | `-3.5` | The negative sign of zero still matters |
| `Math.copySign(0.0, -1.0)` | `-0.0` | Magnitude unchanged, negative sign preserved |

The parameter name `sign` does not mean the second argument must be `1` or `-1`. Its magnitude is not multiplied into the result.

The method returns a new value; it does not modify the variable passed in. See [Math.copySign(double,double)](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Math.html#copySign(double,double)).

## 2. Why Does Signed Zero Need to Be Mentioned?

Java floating-point numbers have two zeros: `+0.0` and `-0.0`. They are equal under arithmetic comparison with `==`, and `-0.0 < 0.0` is `false`. However, the sign is still retained in the representation and can affect subsequent calculations.

Example:

```java
1.0 / +0.0  // Infinity
1.0 / -0.0  // -Infinity
```

The lines above illustrate expressions. For this floating-point division, Java returns a signed infinity; it does not throw `ArithmeticException` like integer division by zero.

Therefore, asking "is the value less than zero?" is different from asking "is its sign bit negative?". `copySign` performs the second check when reading the sign source.

The [Double: signed zero and comparisons](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Double.html) documentation describes this difference.

## 3. Complete Program: Inspecting Values and Bits

Create the file `CopySignDemo.java`:

```java
public class CopySignDemo {
    public static void main(String[] args) {
        show("positive-to-negative", 3.5, -2.0);
        show("negative-to-positive", -3.5, 2.0);
        show("positive-zero-sign", 3.5, +0.0);
        show("negative-zero-sign", 3.5, -0.0);
        show("zero-magnitude", +0.0, -1.0);
        show("infinite-magnitude", Double.POSITIVE_INFINITY, -1.0);
        show("infinite-sign", 2.0, Double.NEGATIVE_INFINITY);

        double negativeZero = Math.copySign(0.0, -1.0);
        System.out.println("zero.equal=" + (negativeZero == 0.0));
        System.out.println("zero.less=" + (negativeZero < 0.0));
        System.out.println("zero.reciprocal=" + (1.0 / negativeZero));
        System.out.println("naive.zero-sign=" + (Math.abs(3.5) * Math.signum(-0.0)));
        System.out.println("float.result=" + Math.copySign(2.5f, -0.0f));
        System.out.println("nan.magnitude=" + Double.isNaN(Math.copySign(Double.NaN, -1.0)));
        double negativeNaN = Double.longBitsToDouble(0xFFF8000000000000L);
        System.out.println("strict.nan-sign=" + StrictMath.copySign(7.0, negativeNaN));
    }

    private static void show(String label, double magnitude, double sign) {
        double result = Math.copySign(magnitude, sign);
        System.out.println(label + "=" + result + ", bits="
                + String.format("%016X", Double.doubleToRawLongBits(result)));
    }
}
```

`show` prints the value and the `double` bit representation in hex. For `-0.0`, the leading digit `8` in `8000000000000000` makes the set sign bit visible, even though `==` treats both zeros as equal.

The code uses `doubleToRawLongBits` to observe the floating-point representation. This is a bit-reinterpretation, not an arithmetic cast `(long) result`. See [Double.doubleToRawLongBits](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Double.html#doubleToRawLongBits(double)).

### Compiling and Running

Save the file as UTF-8 without BOM. Open a terminal in the directory containing the file, using JDK 17 or later with `javac` and `java` on `PATH`:

```powershell
New-Item -ItemType Directory -Force out | Out-Null
javac --release 17 -d out CopySignDemo.java
java -cp out CopySignDemo
```

Stdout verified on Microsoft OpenJDK 21.0.9:

```text
positive-to-negative=-3.5, bits=C00C000000000000
negative-to-positive=3.5, bits=400C000000000000
positive-zero-sign=3.5, bits=400C000000000000
negative-zero-sign=-3.5, bits=C00C000000000000
zero-magnitude=-0.0, bits=8000000000000000
infinite-magnitude=-Infinity, bits=FFF0000000000000
infinite-sign=-2.0, bits=C000000000000000
zero.equal=true
zero.less=false
zero.reciprocal=-Infinity
naive.zero-sign=-0.0
float.result=-2.5
nan.magnitude=true
strict.nan-sign=7.0
```

## 4. Reading the Result Groups

### 4.1. The Original Sign of `magnitude` Does Not Determine the Result's Sign

The first two calls produce `-3.5` and `3.5`. The magnitude remains 3.5; the sign is taken from the second argument.

Therefore, "preserving the sign" in an algorithm usually means keeping the sign of the **chosen source value**. Do not assume that `copySign` always keeps the existing sign of the first argument.

### 4.2. A Zero Sign Source Is Still Used

`positive-zero-sign` and `negative-zero-sign` have the same magnitude but different signs. This is a case that a `sign < 0.0` branch cannot distinguish.

`zero-magnitude` shows that the method can also produce a signed zero when the magnitude itself is zero.

### 4.3. Infinity Has Two Different Roles

If the magnitude is infinite, the result still has infinite magnitude with the new sign, such as `infinite-magnitude=-Infinity`.

If the sign source is infinite, only its sign is used. `Math.copySign(2.0, Double.NEGATIVE_INFINITY)` returns `-2.0`, not an infinity.

## 5. Why Hand-Written Expressions Easily Go Wrong

### Using a Comparison Branch Against Zero

Illustrative snippet:

```java
double result = sign < 0.0 ? -Math.abs(magnitude) : Math.abs(magnitude);
```

When `sign=-0.0`, the condition is `false`, so the example with magnitude 3.5 returns `+3.5`. `copySign` must return `-3.5`.

### Multiplying by `signum`

Illustrative snippet:

```java
double result = Math.abs(magnitude) * Math.signum(sign);
```

`Math.signum(-0.0)` returns `-0.0`. The result in the program is `-0.0`, losing the original magnitude of 3.5. When combined with infinities, multiplication can also produce NaN under floating-point rules.

Thus, `signum` extracts a sign indicator under its own contract; it does not replace combining a magnitude with a sign.

### Multiplying Directly by the Sign Source

```java
double result = Math.abs(magnitude) * sign;
```

This approach alters the magnitude as well. With `magnitude=3.5` and `sign=-2.0`, the result is `-7.0` rather than `-3.5`.

Using `copySign` both expresses the intent directly and avoids manually reproducing edge cases with multiple branches.

## 6. NaN: Distinguishing the Magnitude Argument from the Sign Argument

### NaN as Magnitude

```java
Math.copySign(Double.NaN, -1.0)
```

still yields NaN. Replacing the sign does not turn a non-numeric result into a valid finite number. The program uses `Double.isNaN` to check; it does not use `result == Double.NaN`.

Do not treat this example as a guarantee that every NaN payload pattern must be preserved identically across all platforms.

### NaN as Sign Source

This is where `Math.copySign` and `StrictMath.copySign` have different contracts:

| Method | When the `sign` argument is NaN |
| --- | --- |
| `Math.copySign` | Not required to treat every NaN as positive; implementations are allowed to handle it differently |
| `StrictMath.copySign` | Always treats a NaN sign source as positive |

Therefore, the program does not print a fixed sign result for `Math.copySign(7.0, negativeNaN)`. It verifies `StrictMath.copySign` and receives `7.0`, matching its contract.

See [Math.copySign NaN notes](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Math.html#copySign(double,double)) and [StrictMath.copySign](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/StrictMath.html#copySign(double,double)).

In an application, if NaN is not meaningful as a sign source, detect and handle it according to data rules before calling. Choosing `StrictMath` does not replace the business decision of whether a NaN input is valid.

## 7. Application: Changing Magnitude While Keeping the Original Sign

Suppose an algorithm has computed an adjusted magnitude `adjustedMagnitude` and wants to preserve the sign of `original`:

```java
double adjusted = Math.copySign(adjustedMagnitude, original);
```

This illustrates the case when both variables already exist. It preserves the source sign, even when `original=-0.0`. A condition that must be determined separately is whether the algorithm allows zero, infinity, or NaN.

A finite-data example:

```java
double original = -8.0;
double adjustedMagnitude = 2.5;
double adjusted = Math.copySign(adjustedMagnitude, original);
// adjusted is -2.5
```

If the problem only needs to make a number non-negative, `Math.abs` already expresses the right intent. Use `copySign` when the sign truly comes from another source or when the source sign rule must be preserved explicitly.

### Choosing `float` or `double` Intentionally

```java
float small = Math.copySign(2.5f, -0.0f);
double wide = Math.copySign(2.5, -0.0);
```

The two literals with the `f` suffix select the `float` overload; decimal literals without a suffix default to `double`. In the program, `float.result=-2.5` illustrates the first overload.

Do not convert to `float` just to change the sign if the rest of the algorithm requires `double` precision.

## 8. Common Mistakes

| Misconception | Consequence |
| --- | --- |
| Reversing the order of the two arguments | Takes the wrong magnitude and the wrong sign source |
| Assuming a negative magnitude guarantees a negative result | Ignores that the sign is replaced by the second argument |
| Using `sign < 0` to distinguish all signs | Misses the `-0.0` case |
| Multiplying by an arbitrary sign source | Changes the magnitude as well |
| Using `==` to check for NaN | Fails to detect NaN |
| Assuming a fixed `Math` sign result when the source is NaN | Relies on an assumption beyond the contract |
| Calling the method without using its return value | The input variable is not updated in place |

## 9. Self-Check

1. Predict `Math.copySign(-4.0, +0.0)` and verify it.
2. Why does `Math.copySign(4.0, -0.0)` differ from an expression using `sign < 0.0`?
3. Why does a sign source of `Double.NEGATIVE_INFINITY` not turn magnitude 2.0 into infinity?
4. Why is it necessary to distinguish NaN in the first argument from NaN in the second argument?
5. If you want to preserve the sign of an original result after changing its magnitude, which variable must be in the second argument?

Read the call as a clear sentence: **take the magnitude of the first value, and attach the sign of the second value**. For floating-point numbers, this sentence also encompasses signed zero and the API's special-case conditions.
