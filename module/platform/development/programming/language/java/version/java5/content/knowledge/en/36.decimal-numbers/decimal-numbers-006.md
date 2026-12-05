# UNNECESSARY and When ArithmeticException Is Thrown

## 1. Context and Objectives

When computing with `BigDecimal`, a system sometimes requires the result to be represented exactly at the specified precision or scale. If an operation is forced to discard a non-zero digit, automatic rounding can hide invalid data or violate business rules.

`RoundingMode.UNNECESSARY` addresses this situation by requiring the operation not to round. If the result cannot be represented exactly at the target precision or scale, Java throws `ArithmeticException`.

This is an intentional rounding mode, not an algorithm for rounding toward 0 or to the nearest number. It can be viewed as an executable check: "the result must be exact within the declared bounds; if rounding is required, report an error".

`RoundingMode.UNNECESSARY` has been part of the `java.math` API since Java 5 and is still used in modern Java. `BigDecimal` overloads taking `RoundingMode` or `MathContext` allow applying this policy when changing scale, limiting precision, or dividing numbers.

After this lesson, you will be able to:

- Explain the meaning of `UNNECESSARY` and distinguish it from other rounding modes.
- Identify when an operation needs to discard a non-zero digit and will throw `ArithmeticException`.
- Use `UNNECESSARY` with `setScale`, `round`, `divide`, and `MathContext`.
- Distinguish unnecessary rounding from other causes of `ArithmeticException`.
- Use this mode to validate input precision and calculation contracts.
- Handle the exception properly without silently switching to another rounding policy.

## 2. Exact Meaning of UNNECESSARY

`RoundingMode.UNNECESSARY` means the result must be exact without discarding numerical information. If the operation needs rounding to meet the target scale or precision, the operation throws `ArithmeticException`.

Example:

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal exact = new BigDecimal("1.2300");
BigDecimal result = exact.setScale(2, RoundingMode.UNNECESSARY);

System.out.println(result); // 1.23
~~~

The operation above reduces scale from 4 down to 2, but only discards two trailing zeros. The numeric value does not change, so no rounding is needed; the call succeeds.

Conversely:

~~~java
BigDecimal value = new BigDecimal("1.234");
BigDecimal result = value.setScale(2, RoundingMode.UNNECESSARY);
// ArithmeticException: cần bỏ chữ số 4 khác 0.
~~~

To have scale 2, the result would have to change from 1.234 to an approximate value such as 1.23. Because `UNNECESSARY` does not permit choosing an approximate value, the call fails.

### 2.1. It Does Not Mean Forbidding Fractional Parts

`UNNECESSARY` does not mean the number must be an integer or must not have decimal digits. It only requires not losing information when converting to the target precision.

| Value | Operation | Result |
| --- | --- | --- |
| `1.25` | `setScale(2, UNNECESSARY)` | Succeeds, `1.25`. |
| `1.2` | `setScale(4, UNNECESSARY)` | Succeeds, `1.2000`. |
| `1.2300` | `setScale(2, UNNECESSARY)` | Succeeds, `1.23`. |
| `1.234` | `setScale(2, UNNECESSARY)` | Throws `ArithmeticException`. |
| `125.00` | `setScale(0, UNNECESSARY)` | Succeeds, `125` because only zeros are discarded. |

`UNNECESSARY` cares about whether rounding is required, not forbidding changes to representation. Dropping zeros does not change the numeric value.

## 3. UNNECESSARY with setScale

`setScale(newScale, RoundingMode)` is where this mode's behavior is easiest to see:

~~~java
BigDecimal a = new BigDecimal("25.6700");
BigDecimal b = a.setScale(2, RoundingMode.UNNECESSARY);
BigDecimal c = a.setScale(5, RoundingMode.UNNECESSARY);

System.out.println(b); // 25.67
System.out.println(c); // 25.67000
~~~

- When decreasing scale, Java checks the discarded digits. If they are all 0, the value is preserved exactly.
- When increasing scale, Java appends zeros to the end of the fractional part; this operation does not change the value.
- When decreasing scale and a non-zero digit must be discarded, Java throws `ArithmeticException`.

Example where input data must be representable with at most two fractional digits:

~~~java
public static BigDecimal requireAtMostTwoFractionDigits(
        BigDecimal amount) {
    return amount.setScale(2, RoundingMode.UNNECESSARY);
}
~~~

The function above accepts `12`, `12.3`, `12.30`, and `12.3000`, because those values can be represented exactly at scale 2. It rejects `12.301`, because forcing it to scale 2 requires rounding.

If a business rule requires the input string to have no more than two characters after the decimal point, that is a different syntax rule. `setScale(2, UNNECESSARY)` checks exact representability, not the number of digits the user typed. For example, `12.3000` is still accepted.

## 4. UNNECESSARY with MathContext and Precision

`MathContext` limits the number of significant digits, not the number of digits after the decimal point. When using `RoundingMode.UNNECESSARY`, the result is only accepted if it can be reduced to the required precision without losing any non-zero part.

Example:

~~~java
import java.math.BigDecimal;
import java.math.MathContext;
import java.math.RoundingMode;

MathContext mc = new MathContext(3, RoundingMode.UNNECESSARY);

BigDecimal exact = new BigDecimal("12.300").round(mc);
System.out.println(exact); // 12.3

BigDecimal inexact = new BigDecimal("12.301").round(mc);
// ArithmeticException: phải loại bỏ chữ số khác 0.
~~~

`12.300` can be represented with three significant digits as `12.3`; the discarded zeros do not change the value. `12.301` needs to drop a non-zero part to leave three significant digits, so it is not accepted.

### 4.1. Precision Is Not Scale

A number with many digits after the decimal point can still achieve a small precision if the excess digits are only zeros. Conversely, a number with few digits after the decimal point can still exceed precision.

| Value | Initial precision | Context | Result |
| --- | ---: | --- | --- |
| `12.300` | 5 | Precision 3, `UNNECESSARY` | Succeeds: `12.3`. |
| `12.301` | 5 | Precision 3, `UNNECESSARY` | `ArithmeticException`. |
| `123.000` | 6 | Precision 3, `UNNECESSARY` | Succeeds: `123`. |
| `123.001` | 6 | Precision 3, `UNNECESSARY` | `ArithmeticException`. |

Choose `MathContext` when the requirement is expressed in significant digits; choose `setScale` when the requirement is expressed in digits after the decimal point.

## 5. UNNECESSARY with Division

Division often produces results requiring rounding. `UNNECESSARY` helps detect quotients that cannot be represented exactly at the chosen precision or scale.

### 5.1. Dividing to Fixed Scale

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal one = new BigDecimal("1");
BigDecimal eight = new BigDecimal("8");

BigDecimal exact = one.divide(
        eight, 3, RoundingMode.UNNECESSARY);
System.out.println(exact); // 0.125

BigDecimal rejected = one.divide(
        eight, 2, RoundingMode.UNNECESSARY);
// ArithmeticException: 0.125 không biểu diễn chính xác ở scale 2.
~~~

With scale 3, the quotient `0.125` is represented exactly. With scale 2, the value cannot be preserved with only two fractional digits; the operation must round, so it is rejected.

### 5.2. Dividing by MathContext Precision

~~~java
import java.math.BigDecimal;
import java.math.MathContext;
import java.math.RoundingMode;

MathContext mc = new MathContext(5, RoundingMode.UNNECESSARY);

BigDecimal exact = new BigDecimal("2").divide(
        new BigDecimal("8"), mc);
System.out.println(exact); // 0.25

BigDecimal rejected = new BigDecimal("1").divide(
        new BigDecimal("3"), mc);
// ArithmeticException: thương tuần hoàn cần làm tròn.
~~~

`2 / 8 = 0.25` has a finite decimal representation and uses fewer than five significant digits, so it succeeds. `1 / 3` has a repeating decimal expansion; with finite precision 5, an exact result cannot be retained, so an exception occurs.

### 5.3. Distinguishing from divide Without Context

The `divide(divisor)` overload also requires an exact decimal result. If the quotient has a non-terminating decimal expansion, it throws `ArithmeticException` because it cannot return an exact result with a finite number of digits.

This is the exactness requirement of that overload, not because the caller chose `RoundingMode.UNNECESSARY`. When wanting to bound precision and proactively choose the no-rounding mode, use the overload taking `MathContext` or scale with `RoundingMode`.

## 6. Which Operations Can Throw ArithmeticException?

`ArithmeticException` is an unchecked exception signaling an arithmetic error. With `UNNECESSARY`, the cause is that the operation requires rounding, but the policy does not permit it.

| Operation | Error condition caused by `UNNECESSARY` |
| --- | --- |
| `setScale(scale, UNNECESSARY)` | Decreases scale and must discard at least one non-zero digit. |
| `round(mathContext)` | Value exceeds precision and must discard a non-zero part. |
| `add(value, mathContext)` | Sum exceeds precision and must be rounded. |
| `subtract(value, mathContext)` | Difference exceeds precision and must be rounded. |
| `multiply(value, mathContext)` | Product exceeds precision and must be rounded. |
| `divide(value, mathContext)` | Quotient is not represented exactly within the chosen precision. |
| `divide(value, scale, UNNECESSARY)` | Quotient cannot be represented exactly at the requested scale. |

Example of multiplication:

~~~java
MathContext mc = new MathContext(3, RoundingMode.UNNECESSARY);

BigDecimal exact = new BigDecimal("12.0").multiply(
        new BigDecimal("0.5"), mc);
System.out.println(exact); // 6.00

BigDecimal rejected = new BigDecimal("12.34").multiply(
        new BigDecimal("0.56"), mc);
// ArithmeticException: 6.9104 cần hơn ba chữ số có nghĩa.
~~~

Not every `ArithmeticException` is caused by `UNNECESSARY`. Division by 0 also causes `ArithmeticException`; division without context for a repeating quotient can also cause the exception because the overload requires an exact result. Read the operation and error message to determine the cause.

## 7. UNNECESSARY as a Precision Contract Check

A useful application is turning a precision requirement into an executable condition. For example, a system receives a monetary amount and the contract stipulates that the amount must be representable exactly with two decimal places:

~~~java
public static BigDecimal validateMoney(BigDecimal input) {
    if (input == null) {
        throw new IllegalArgumentException("amount is required");
    }

    return input.setScale(2, RoundingMode.UNNECESSARY);
}
~~~

The function accepts values that can be represented exactly at scale 2. If the input requires rounding, `ArithmeticException` is thrown for the caller to decide how to handle.

Another example is checking that a ratio has at most four significant digits:

~~~java
public static BigDecimal validateRatio(BigDecimal ratio) {
    MathContext context =
            new MathContext(4, RoundingMode.UNNECESSARY);
    return ratio.round(context);
}
~~~

The two functions check two different contracts: one contract by scale, one contract by precision. Do not substitute them for each other.

### 7.1. Do Not Silently Switch to HALF_UP on Error

A dangerous handling pattern is catching `ArithmeticException` and automatically re-calling the operation with `HALF_UP`. That behavior turns a contract violation error into a rounded value without the caller knowing.

Instead, explicitly choose one of these policies:

- Reject the data and return a validation error to the caller.
- Request the source to resend data with appropriate precision.
- If business logic allows rounding, perform it in an explicitly designated step with an agreed-upon rounding mode.
- Log the rejection reason so source data can be investigated.

Do not change the rounding mode just to make the exception disappear.

## 8. Handling ArithmeticException Intentionally

Example of a validation function with a clear business message:

~~~java
public static BigDecimal parseAmountForTwoDecimals(String input) {
    BigDecimal amount = new BigDecimal(input);
    try {
        return amount.setScale(2, RoundingMode.UNNECESSARY);
    } catch (ArithmeticException e) {
        throw new IllegalArgumentException(
                "Amount has non-zero digits beyond two decimal places",
                e);
    }
}
~~~

Here:

- `NumberFormatException` can occur when the string is not a valid number.
- `ArithmeticException` occurs when the value is syntactically valid but cannot be represented at scale 2 without rounding.
- `IllegalArgumentException` provides a message fitting the function's input contract.

Do not catch `ArithmeticException` too broadly around a block containing multiple different operations and conclude all of them are "too many fractional digits". Only catch close to the operation that can fail and translate the exception with specific cause information.

## 9. Points to Distinguish When Designing

| Question | How to choose |
| --- | --- |
| Is rounding allowed when scale decreases? | If not, use `setScale(scale, UNNECESSARY)`. |
| Must the result have at most N significant digits? | Use `MathContext(N, UNNECESSARY)`. |
| Must the quotient be exact at N digits after the decimal point? | Use `divide(divisor, N, UNNECESSARY)`. |
| Can a repeating quotient be rounded? | If not, `UNNECESSARY` will reject with finite precision; if yes, choose a rounding mode per business logic. |
| Can data only have at most N user-entered digits? | Validate the input string; `setScale` does not check the number of typed characters. |
| Does an exception occur when dividing by 0? | This is another arithmetic error, not the rounding requirement of `UNNECESSARY`. |

## 10. Common Mistakes

| False assumption | Reality |
| --- | --- |
| `UNNECESSARY` rounds toward 0. | It does not round; if rounding is required, it throws `ArithmeticException`. |
| `UNNECESSARY` forbids all decimal digits. | Decimal values are still valid if represented exactly at the target precision/scale. |
| Decreasing scale always causes an exception. | If the discarded digits are all 0, the result remains exact and is accepted. |
| Increasing scale causes loss of precision. | Increasing scale adds zeros, which does not change the numeric value. |
| `setScale(2, UNNECESSARY)` checks that the string has at most two fractional characters. | It checks whether the value can be represented exactly at scale 2; `12.3000` is still accepted. |
| Precision in MathContext is the number of digits after the decimal point. | Precision is significant digits; scale is the number of digits to the right of the decimal point. |
| Dividing 1 by 3 with UNNECESSARY can return an approximate result. | With finite precision, a repeating quotient needs rounding so it is rejected. |
| Every ArithmeticException is due to UNNECESSARY. | Division by 0 and non-terminating exact division can also cause the exception. |
| Should automatically switch to HALF_UP when encountering an exception. | Doing so silently changes an exactness policy to a rounding policy and can hide invalid data. |

## 11. Self-Check Exercises

**Question 1.** Does `new BigDecimal("1.2300").setScale(2, UNNECESSARY)` succeed or fail?

**Answer:** Succeeds, because only trailing zeros are dropped and the value remains exact; the result is `1.23`.

**Question 2.** What does `new BigDecimal("1.234").setScale(2, UNNECESSARY)` cause?

**Answer:** Throws `ArithmeticException`, because the non-zero digit 4 must be discarded to reach scale 2.

**Question 3.** Does `new BigDecimal("12.300").round(new MathContext(3, UNNECESSARY))` need rounding?

**Answer:** No. It can be represented exactly as `12.3`, so the operation succeeds.

**Question 4.** Why does `1 / 8` succeed at scale 3 but fail at scale 2 with UNNECESSARY?

**Answer:** `0.125` is represented exactly at scale 3; scale 2 forces discarding a non-zero digit.

**Question 5.** Is `UNNECESSARY` equivalent to `RoundingMode.DOWN`?

**Answer:** No. DOWN truncates toward 0; UNNECESSARY rejects if truncation loses a non-zero part.

**Question 6.** Is `ArithmeticException` when dividing by 0 related to UNNECESSARY?

**Answer:** No. That is a division-by-0 error; the exception can appear regardless of the rounding mode.

**Question 7.** Why should you not catch the exception and recompute with HALF_UP?

**Answer:** Because that silently changes an exactness policy into a rounding policy and can mask invalid data.

## Key Takeaways

`RoundingMode.UNNECESSARY` requires the operation to preserve the exact value at the target precision or scale. Dropping trailing zeros remains valid; discarding a non-zero digit to meet the limit throws `ArithmeticException`. Use it with `setScale`, `round`, or `divide` when a precision contract must be validated. Distinguish rounding errors from other causes such as division by 0, catch the exception close to the relevant operation only, and do not automatically switch to another rounding mode.

### References

- [Java SE API — RoundingMode](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/RoundingMode.html): contract of UNNECESSARY and rounding modes.
- [Java SE API — BigDecimal](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/BigDecimal.html): setScale, round, divide, MathContext, and ArithmeticException cases.
- [Java SE API — MathContext](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/MathContext.html): precision and rounding mode for decimal operations.
