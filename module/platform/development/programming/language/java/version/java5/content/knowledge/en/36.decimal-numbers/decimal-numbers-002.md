# Distinguishing precision from scale in BigDecimal

## 1. Why Are Precision and Scale Easily Confused?

`BigDecimal` represents decimal numbers with arbitrary precision and is commonly used for currency, prices, taxes, rates, and calculations that require explicit rounding rules. Two important properties for understanding its representation are:

- `precision()`: the number of digits in the unscaled integer part (unscaled value).
- `scale()`: the number of digits to the right of the decimal point in the current representation; this value can be negative.

The two properties are related but not interchangeable. A number can have a small precision and a large scale, such as `0.0012300`; it can also have a small precision and a negative scale, such as `1E+3`.

This lesson belongs to the **Decimal Numbers** chapter of module `JAVA_VERSION_JAVA5`. The module systematizes Java 5 foundations that are still used in modern Java. The content focuses on the representation model of `BigDecimal`, how to read `precision` and `scale`, the effects of rounding, comparing numbers, and common mistakes in business logic.

## 2. The Representation Model of BigDecimal

A `BigDecimal` is represented by two components:

- An arbitrary-length integer called `unscaledValue`.
- An integer `scale`.

The numeric value is determined by the formula:

```text
value = unscaledValue × 10^(-scale)
```

Scale indicates the position of the decimal point relative to the unscaled value.

| Representation | unscaledValue | scale | Value |
| --- | ---: | ---: | ---: |
| `123.45` | 12345 | 2 | 123.45 |
| `123.4500` | 1234500 | 4 | 123.4500 |
| `0.00123` | 123 | 5 | 0.00123 |
| `1E+3` | 1 | -3 | 1000 |
| `600.0` | 6000 | 1 | 600.0 |

The two representations `123.45` and `123.4500` have the same numeric value, but different unscaled values and scales. This is why some BigDecimal comparison operations care about both the representation and not just the mathematical value.

### 2.1. Positive, Zero, and Negative Scale

- **Positive scale:** there are digits to the right of the decimal point. For example, `12.340` has scale 3.
- **Zero scale:** the unscaled value is an integer in the current representation. For example, `1234` has scale 0.
- **Negative scale:** the unscaled value is multiplied by a positive power of 10. For example, `1E+3` has scale -3 and value 1000.

A negative scale is a valid representation, not invalid data. It can appear after `stripTrailingZeros()` or after a rounding operation with `MathContext`.

### 2.2. BigDecimal Is Immutable

`BigDecimal` is immutable. Operations such as `setScale()`, `round()`, and `stripTrailingZeros()` return a new `BigDecimal` object; they do not modify the original object.

```java
BigDecimal original = new BigDecimal("12.3400");
BigDecimal normalized = original.stripTrailingZeros();

System.out.println(original);   // 12.3400
System.out.println(normalized); // 12.34
```

If the return value is ignored, the original variable still retains the old representation. Always assign the result when you want to use the normalized or rounded value.

## 3. What Is Precision?

`precision()` returns the number of digits in `unscaledValue`. This is the number of significant digits of the current representation, not the number of digits after the decimal point.

```java
BigDecimal a = new BigDecimal("123.45");
BigDecimal b = new BigDecimal("0.0012300");
BigDecimal c = new BigDecimal("1000000");
BigDecimal d = new BigDecimal("0.0000");

System.out.println(a.precision()); // 5
System.out.println(b.precision()); // 5
System.out.println(c.precision()); // 7
System.out.println(d.precision()); // 1
```

| Value | unscaledValue | precision | Explanation |
| --- | ---: | ---: | --- |
| `123.45` | 12345 | 5 | There are five digits in the unscaled value |
| `0.0012300` | 12300 | 5 | Leading zeros in the fractional part are not in the unscaled value; the two trailing zeros are kept |
| `1000000` | 1000000 | 7 | Seven digits are kept in the representation |
| `0.0000` | 0 | 1 | Precision of the zero value is 1 |

### 3.1. Precision Is Not the Number of Digits After the Decimal Point

For `0.0012300`:

- Scale is 7 because there are seven digits after the decimal point.
- Precision is 5 because the unscaled value is 12300.

Therefore, do not use `precision()` to get the number of decimal digits to display. To know the number of digits to the right of the decimal point in the current representation, use `scale()`.

### 3.2. Leading Zeros Do Not Increase Precision

The numbers `0.00123` and `0.00000123` have the same precision, even though the decimal point positions differ:

```java
BigDecimal a = new BigDecimal("0.00123");
BigDecimal b = new BigDecimal("0.00000123");

System.out.println(a.precision()); // 3
System.out.println(b.precision()); // 3

System.out.println(a.scale()); // 5
System.out.println(b.scale()); // 8
```

Both unscaled values are 123. Scale changes to represent the position of the decimal point.

### 3.3. Trailing Zeros Can Increase Precision

`1.23` and `1.2300` have the same mathematical value but different precisions:

```java
BigDecimal a = new BigDecimal("1.23");
BigDecimal b = new BigDecimal("1.2300");

System.out.println(a.precision()); // 3
System.out.println(b.precision()); // 5

System.out.println(a.scale()); // 2
System.out.println(b.scale()); // 4
```

Trailing zeros are part of the representation and increase both scale and precision. This is useful when scale expresses the required precision of input data, such as monetary amounts entered to two or four decimal places.

## 4. What Is Scale?

`scale()` returns the number of digits to the right of the decimal point in the BigDecimal representation. Scale can be positive, zero, or negative.

```java
BigDecimal a = new BigDecimal("45.678");
BigDecimal b = new BigDecimal("45");
BigDecimal c = new BigDecimal("4.5E+3");

System.out.println(a.scale()); // 3
System.out.println(b.scale()); // 0
System.out.println(c.scale()); // -2
```

For `4.5E+3`, the unscaled value is 45 and scale is -2:

```text
45 × 10^(-(-2)) = 45 × 100 = 4500
```

### 4.1. Scale Is Not Always Equal to the Number of Visible Digits in a String

Display depends on the string conversion method. `toString()` may use scientific notation, whereas `toPlainString()` does not use exponent notation.

```java
BigDecimal value = new BigDecimal("1E+3");

System.out.println(value.toString());      // 1E+3
System.out.println(value.toPlainString()); // 1000
System.out.println(value.scale());         // -3
```

Do not infer scale by counting characters in `toString()` output. Use `scale()` because that is the representation property that BigDecimal exposes.

### 4.2. BigDecimal Scale Is Not SQL Column Precision

It is necessary to distinguish:

- `BigDecimal.precision()` is the actual number of digits in an object's unscaled value.
- `BigDecimal.scale()` is the current scale of the object.
- In an SQL `DECIMAL(p, s)` declaration, `p` is the maximum precision the column allows and `s` is the declared scale of the column.

For example, a `DECIMAL(12, 4)` column can hold the value `0.0012`. The BigDecimal object representing that value has precision 2 and scale 4, while the declared precision of the column remains 12.

Do not use `value.precision()` to infer the declared precision of a database schema. Schema metadata must be read if the application has to check column limits.

## 5. Reading the Three Properties precision, scale, and unscaledValue

Three commonly used methods:

| Method | Return type | Purpose |
| --- | --- | --- |
| `precision()` | `int` | Number of digits in the unscaled value |
| `scale()` | `int` | Number of digits to the right of the decimal point; can be negative |
| `unscaledValue()` | `BigInteger` | Unscaled integer |

```java
BigDecimal amount = new BigDecimal("123.4500");

System.out.println("value=" + amount);
System.out.println("unscaled=" + amount.unscaledValue());
System.out.println("precision=" + amount.precision());
System.out.println("scale=" + amount.scale());
```

Result:

```text
value=123.4500
unscaled=1234500
precision=7
scale=4
```

You can reconstruct the value yourself from the two components:

```java
BigDecimal amount = new BigDecimal("123.4500");

BigDecimal rebuilt = new BigDecimal(
        amount.unscaledValue(),
        amount.scale()
);

System.out.println(amount.compareTo(rebuilt) == 0); // true
System.out.println(amount.equals(rebuilt));         // true
```

The constructor taking `BigInteger` and scale creates a BigDecimal from that exact representation. This example is useful when storing or transmitting the two representation components across an intermediate format.

## 6. How Does setScale Change Scale?

`setScale(int newScale)` creates a BigDecimal with the requested scale. If increasing scale, the value can be represented exactly by appending trailing zeros. If decreasing scale and non-zero digits must be discarded, a rounding rule is needed.

### 6.1. Increasing Scale

```java
BigDecimal value = new BigDecimal("12.3");
BigDecimal expanded = value.setScale(4);

System.out.println(expanded);             // 12.3000
System.out.println(expanded.scale());     // 4
System.out.println(expanded.precision()); // 6
```

The mathematical value does not change. The unscaled value changes from 123 to 123000, so precision increases from 3 to 6.

### 6.2. Decreasing Scale Without Loss of Information

If the discarded digits are all zero, scale can be decreased without rounding:

```java
BigDecimal value = new BigDecimal("12.3400");
BigDecimal reduced = value.setScale(2);

System.out.println(reduced); // 12.34
```

No numerical information is lost; the two trailing zeros are merely removed from the representation.

### 6.3. Decreasing Scale When Rounding Is Required

If decreasing scale must discard non-zero digits, the overload without a rounding mode throws `ArithmeticException`:

```java
BigDecimal value = new BigDecimal("12.345");

BigDecimal rounded = value.setScale(
        2,
        RoundingMode.HALF_UP
);

System.out.println(rounded); // 12.35
```

For monetary business logic, the rounding mode must be chosen according to business rules or applicable regulations. Do not default to `HALF_UP` in all cases.

### 6.4. Common Rounding Modes

| RoundingMode | General rule |
| --- | --- |
| `UP` | Round away from zero if there is a discarded part |
| `DOWN` | Truncate the discarded part, moving toward zero |
| `CEILING` | Round toward positive infinity |
| `FLOOR` | Round toward negative infinity |
| `HALF_UP` | Nearest; exact midpoint rounds away from zero |
| `HALF_DOWN` | Nearest; exact midpoint rounds toward zero |
| `HALF_EVEN` | Nearest; exact midpoint chooses even last digit |
| `UNNECESSARY` | Require no rounding to occur; if rounding is needed, throw ArithmeticException |

Example of tie cases:

```java
BigDecimal a = new BigDecimal("2.5");
BigDecimal b = new BigDecimal("3.5");

System.out.println(a.setScale(0, RoundingMode.HALF_UP));   // 3
System.out.println(b.setScale(0, RoundingMode.HALF_UP));   // 4

System.out.println(a.setScale(0, RoundingMode.HALF_EVEN)); // 2
System.out.println(b.setScale(0, RoundingMode.HALF_EVEN)); // 4
```

`HALF_EVEN` is also called banker's rounding in some contexts. You should not choose a rounding mode by its name; rely on the business contract and test positive numbers, negative numbers, and tie cases.

## 7. Precision in MathContext Differs from Scale

`MathContext` limits the precision of an operation's result by the number of significant digits and a rounding mode. It does not mean keeping an exact number of digits after the decimal point.

```java
MathContext context = new MathContext(
        4,
        RoundingMode.HALF_UP
);

BigDecimal value = new BigDecimal("12345.6789");
BigDecimal result = value.round(context);

System.out.println(result);                 // 1.235E+4
System.out.println(result.precision());     // 4
System.out.println(result.scale());         // -1
System.out.println(result.toPlainString()); // 12350
```

The result has four significant digits. Scale is -1 because the value is represented as a multiple of 10.

### 7.1. MathContext and setScale Serve Two Different Requirements

| API | Controls | Target example |
| --- | --- | --- |
| `setScale(2, mode)` | Number of digits to the right of the decimal point | Display/store money with two decimal places |
| `new MathContext(5, mode)` | Number of significant digits of the result | Limit calculation precision |
| `round(context)` | Round a BigDecimal according to MathContext | Keep at most the specified number of significant digits |

Example of two different requirements:

```java
BigDecimal value = new BigDecimal("1234.5678");

BigDecimal twoDecimals = value.setScale(
        2,
        RoundingMode.HALF_UP
);

BigDecimal fourSignificantDigits = value.round(
        new MathContext(4, RoundingMode.HALF_UP)
);

System.out.println(twoDecimals);           // 1234.57
System.out.println(fourSignificantDigits); // 1.235E+3
```

The first result has scale 2. The second result has precision 4; its scale can differ from 2.

### 7.2. Operations with MathContext

Operations such as `add`, `multiply`, and `divide` have overloads that accept `MathContext`. When a context is passed, the result is rounded according to the specified precision and rounding mode.

If no context is passed, many BigDecimal operations perform exact arithmetic within representable capability; specifically, division with an infinite repeating decimal result can throw `ArithmeticException` if no limit or rounding rule is specified.

```java
BigDecimal numerator = new BigDecimal("1");
BigDecimal denominator = new BigDecimal("3");

BigDecimal quotient = numerator.divide(
        denominator,
        new MathContext(6, RoundingMode.HALF_UP)
);

System.out.println(quotient); // 0.333333
System.out.println(quotient.precision()); // 6
```

Do not use MathContext as a substitute for fixed scale if the business requirement clearly states the number of decimal digits to store or settle.

## 8. stripTrailingZeros Can Change Precision and Scale

`stripTrailingZeros()` returns a BigDecimal with unnecessary trailing zeros removed from the unscaled value. The mathematical value is preserved, but precision and scale can change.

```java
BigDecimal value = new BigDecimal("123.4500");
BigDecimal stripped = value.stripTrailingZeros();

System.out.println(value);                  // 123.4500
System.out.println(value.precision());      // 7
System.out.println(value.scale());          // 4

System.out.println(stripped);               // 123.45
System.out.println(stripped.precision());   // 5
System.out.println(stripped.scale());       // 2
```

### 8.1. Scale Can Become a Negative Number

```java
BigDecimal value = new BigDecimal("600.0");
BigDecimal stripped = value.stripTrailingZeros();

System.out.println(stripped);                // 6E+2
System.out.println(stripped.unscaledValue()); // 6
System.out.println(stripped.precision());    // 1
System.out.println(stripped.scale());        // -2
System.out.println(stripped.toPlainString()); // 600
```

Trailing zeros have been removed from the unscaled value. The negative scale represents multiplying the unscaled value by 100.

This is valid behavior. If the system needs a fixed scale, such as always displaying money with two decimal places, call `setScale(2, roundingMode)` at the business boundary instead of assuming `stripTrailingZeros()` preserves the desired scale.

### 8.2. Do Not Normalize Before Understanding Business Requirements

Scale sometimes carries business meaning:

- An entered amount `10.00` may need to keep two digits to reflect currency convention.
- A rate `0.1250` may need to keep four digits per data contract.
- A calculated result may need a fixed scale to be compatible with a database column.

Normalizing with `stripTrailingZeros()` can lose information about the original representation. Only use it when the goal is truly representation normalization, not automatically on every value.

## 9. equals and compareTo: Same Value but Different Representation

This is a very important difference in BigDecimal:

- `equals(Object)` returns true when value and scale are equal according to representation.
- `compareTo(BigDecimal)` compares numeric value; representations with different scales but the same value are considered equal.

```java
BigDecimal a = new BigDecimal("2.0");
BigDecimal b = new BigDecimal("2.00");

System.out.println(a.equals(b));         // false
System.out.println(a.compareTo(b) == 0); // true
```

`2.0` has scale 1, whereas `2.00` has scale 2. The mathematical value is the same, but the representations differ.

### 9.1. Impact When Used as Keys in Collections

Because `equals` and `hashCode` take scale into account, two BigDecimals with the same numeric value but different scales can be two different keys in a `HashMap` or two different elements in a `HashSet`.

`TreeSet` uses natural ordering based on `compareTo`; therefore two values comparing to zero can be treated as the same position in the set.

If business logic needs to treat numerically equivalent numbers as the same key, normalize according to an explicit rule or use an appropriate comparator. Do not automatically discard scale if scale is part of the data's meaning.

### 9.2. Choosing the Comparison According to the Business Question

When the goal is to compare numeric values:

```java
if (a.compareTo(b) == 0) {
    System.out.println("same numeric value");
}
```

When the goal is to verify that representations must be identical, such as the same normalized scale:

```java
if (a.equals(b)) {
    System.out.println("same value and scale");
}
```

Choose the comparison operation according to the business question. There is no single choice that is right for every situation.

## 10. Constructing BigDecimal Accurately

Precision and scale only make sense if the initial value is constructed correctly. For decimal numbers from input, prefer strings:

```java
BigDecimal price = new BigDecimal("19.99");
BigDecimal taxRate = new BigDecimal("0.075");
```

Do not use the constructor taking `double` for decimal literals that require exactness:

```java
BigDecimal unsafe = new BigDecimal(0.1);
BigDecimal safe = new BigDecimal("0.1");
BigDecimal alsoSafe = BigDecimal.valueOf(0.1);

System.out.println(unsafe);
System.out.println(safe);
System.out.println(alsoSafe);
```

`new BigDecimal(0.1)` converts the exact stored binary double value, so it often produces an unexpectedly long decimal representation. `new BigDecimal("0.1")` parses the decimal string accurately. `BigDecimal.valueOf(0.1)` uses the canonical string representation of double and is usually more appropriate than the direct double constructor if the source is necessarily a double.

If data comes from JSON, a database, or a form, control how the parser converts decimal tokens into BigDecimal so that it does not pass through double before constructing the object.

## 11. Business Example: Money and Specified Scale

Suppose a system calculates item amount and tax. Business rules require unit price and payable amount to have two decimal places; tax rate is kept at appropriate precision.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

public class DecimalPrecisionScaleDemo {

    public static void main(String[] args) {
        BigDecimal unitPrice = new BigDecimal("19.99");
        BigDecimal quantity = new BigDecimal("3");
        BigDecimal taxRate = new BigDecimal("0.075");

        BigDecimal subtotal = unitPrice.multiply(quantity);

        BigDecimal tax = subtotal.multiply(taxRate).setScale(
                2,
                RoundingMode.HALF_UP
        );

        BigDecimal total = subtotal.add(tax).setScale(
                2,
                RoundingMode.UNNECESSARY
        );

        System.out.println("subtotal=" + subtotal);
        System.out.println("tax=" + tax);
        System.out.println("total=" + total);
        System.out.println("tax precision=" + tax.precision());
        System.out.println("tax scale=" + tax.scale());
    }
}
```

In the example, subtotal is the exact multiplication of the input BigDecimals. Tax is rounded to scale 2 per the chosen policy. Total is set to scale 2 with `UNNECESSARY` to confirm that no additional rounding is needed.

This is only a technical example. Actual tax calculation rules may require rounding per line, on the invoice total, by currency, or by applicable law. The rounding point must be clearly defined in the business contract.

### 11.1. Precision and Scale in Bounds Validation

Suppose a monetary field only allows at most 9 significant digits and at most 2 decimal places. This can be checked as follows:

```java
static BigDecimal validateMoney(BigDecimal value) {
    if (value == null) {
        throw new NullPointerException("value");
    }

    if (value.scale() > 2) {
        throw new IllegalArgumentException(
                "at most two fractional digits are allowed"
        );
    }

    if (value.precision() > 9) {
        throw new IllegalArgumentException(
                "too many significant digits"
        );
    }

    return value;
}
```

The condition above is an example policy, not a universal monetary rule. Negative scale can be valid if the system accepts values as multiples of 10. If the requirement is "no more than two decimal places" by value, it must be determined whether representations like `1E+3` are accepted and normalized accordingly.

## 12. Common Mistakes

| Mistake | Consequence | How to handle |
| --- | --- | --- |
| Treating precision as the number of digits after the decimal point | Reading the wrong property | Use `scale()` for digits to the right of the decimal point |
| Assuming scale is always non-negative | Missing scientific notation representations | Accept negative scale per the BigDecimal contract |
| Thinking the number 0 has precision 0 | Incorrect bounds checking | Precision of zero is 1 |
| Ignoring trailing zeros | Losing initial representation scale and precision | Keep scale if it has business meaning |
| Using `stripTrailingZeros()` expecting scale to remain unchanged | May produce a negative scale | Set target scale explicitly after normalization if needed |
| Using `MathContext` to set decimal places | Rounding with the wrong goal | Use `setScale()` when fixed fractional digits are needed |
| Using `setScale()` to limit significant digits | Not controlling precision properly | Use `MathContext` |
| Using `equals()` to compare numeric values | `2.0` and `2.00` are considered different | Use `compareTo() == 0` when comparing arithmetically |
| Using `compareTo()` when representation must be checked | Ignoring scale differences | Use `equals()` if scale is part of the contract |
| Using `new BigDecimal(double)` for exact decimal numbers | Carrying binary representation error | Use String or `BigDecimal.valueOf()` |
| Using `UNNECESSARY` when data may need rounding | Getting `ArithmeticException` | Choose rounding mode per business rules |
| Thinking `precision()` is the declared precision of an SQL column | Incorrect schema validation | Read database metadata separately |

## 13. Checklist When Designing BigDecimal Fields

Before storing, calculating, or comparing BigDecimal, determine:

1. Does the number source come from a decimal string, database, or double?
2. Is it necessary to keep trailing zeros for business meaning?
3. What scale is allowed? Is negative scale accepted?
4. Is precision a limit on significant digits or being confused with declared database precision?
5. When decreasing scale, which rounding mode is permitted?
6. When division does not terminate, use scale and rounding mode or MathContext?
7. Does comparison need numeric value or also representation/scale?
8. Is BigDecimal used as a key in HashMap/HashSet/TreeSet?
9. Is stripTrailingZeros() called before serializing or persisting?
10. What declared precision/scale does the database column have?
11. Is the rounding point per line, on the invoice total, or at display time?
12. Do tests include negative numbers, zero, numbers with many trailing zeros, and tie cases?

## 14. Self-Check Exercises

1. What two components represent a BigDecimal?
2. What is the formula relating unscaled value, scale, and numeric value?
3. What does `precision()` return?
4. What does `scale()` return?
5. Why does `0.0012300` have precision 5 and scale 7?
6. Why is the precision of BigDecimal zero equal to 1?
7. What does a negative scale mean?
8. Under what circumstance can `stripTrailingZeros()` make scale negative?
9. When can `setScale(2)` throw an exception?
10. How does `setScale()` differ from `MathContext`?
11. How do `HALF_UP` and `HALF_EVEN` differ in tie cases?
12. Why does `new BigDecimal(0.1)` usually not produce the expected result?
13. How does `equals()` differ from `compareTo()`?
14. What happens when using `2.0` and `2.00` as keys of a HashMap?
15. Is the precision of a BigDecimal the maximum declared precision in an SQL column?
16. Why must the rounding point be determined in monetary business logic?

**Suggested answers:**

1. Unscaled value and scale.
2. `value = unscaledValue × 10^(-scale)`.
3. The number of digits in the unscaled value.
4. The number of digits to the right of the decimal point; can be negative.
5. The unscaled value is 12300, which has five digits; scale is 7.
6. The API defines the precision of zero as 1.
7. The unscaled value is multiplied by a positive power of 10.
8. When removing trailing zeros makes the representation more compact, such as `600.0` becoming `6E+2`.
9. When decreasing scale discards non-zero digits without specifying a rounding mode.
10. setScale controls the number of decimal digits; MathContext controls the number of significant digits.
11. HALF_UP moves ties away from zero; HALF_EVEN chooses an even last digit.
12. Because the constructor receives the exact binary double value, not an idealized decimal literal.
13. equals considers scale as well; compareTo compares numeric value.
14. They can be two different keys because equals/hashCode consider scale.
15. No. That is the precision of the current value; the SQL column has its own declared precision.
16. Because rounding per line or on the total can produce different results.

## 15. References

- [Java SE API — BigDecimal](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/BigDecimal.html): unscaled value/scale model, precision, scale, setScale, stripTrailingZeros, equals, and compareTo.
- [Java SE API — MathContext](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/MathContext.html): significant precision and rounding mode for BigDecimal operations.
- [Java SE API — RoundingMode](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/RoundingMode.html): rounding rules.
- [Java SE API — BigInteger](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/BigInteger.html): integer type used as the unscaled value.
- [Java SE API — NumberFormat](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/text/NumberFormat.html): locale-based number formatting at the display layer.

**Key takeaway:** BigDecimal represents values using `unscaledValue × 10^(-scale)`. Precision counts digits in the unscaled value; scale counts digits to the right of the decimal point and can be negative. Use `setScale` to control the number of decimal digits, `MathContext` to limit significant digits, and `compareTo` when comparing numeric values. Preserve scale when it carries business meaning, and always explicitly specify both the rounding mode and the rounding point.
