# Constructing BigDecimal from Strings vs. BigDecimal.valueOf

## 1. Why Does How You Construct BigDecimal Matter?

`BigDecimal` represents decimal numbers with arbitrary precision, commonly used for currencies, taxes, rates, and data requiring explicit rounding rules. However, the result depends on how the initial object is constructed.

Two common construction methods:

- `new BigDecimal(String)`: reads the decimal value from text, preserving the exact value described in the string.
- `BigDecimal.valueOf(...)`: creates a value from long or double; the overload taking double uses the canonical string representation of the double value.

Proper construction avoids introducing binary error from `double` into decimal calculations. For user data, configuration files, or monetary values already represented as text, prefer constructing BigDecimal directly from String.

## 2. BigDecimal Stores Values Using Unscaled Value and Scale

You can visualize a BigDecimal as consisting of two components:

- `unscaledValue`: the unscaled integer.
- `scale`: the number of decimal places; the value equals unscaledValue × 10 to the power of -scale.

Example:

```java
BigDecimal amount = new BigDecimal("123.45");

System.out.println(amount.unscaledValue()); // 12345
System.out.println(amount.scale());         // 2
System.out.println(amount.precision());      // 5
```

The value is computed as follows:

[
12345 \times 10^{-2} = 123.45
]

Scale is part of the representation, not just a display format. Therefore, `1.0` and `1.00` have the same numeric value but different scales.

## 3. Constructing BigDecimal Directly from String

The `BigDecimal(String)` constructor parses a decimal number representation from a string:

```java
import java.math.BigDecimal;

BigDecimal price = new BigDecimal("19.99");
BigDecimal taxRate = new BigDecimal("0.08");
BigDecimal quantity = new BigDecimal("3");

BigDecimal total = price.multiply(quantity);
BigDecimal tax = total.multiply(taxRate);

System.out.println(total); // 59.97
System.out.println(tax);   // 4.7976
```

Digits are read from the string without going through the binary representation of double. This is the appropriate choice when the data source is already decimal text.

Pass strings directly from clearly formatted sources. Do not convert a string to double and then construct BigDecimal, because that intermediate step can alter the intended decimal value.

## 4. Why Should You Not Use new BigDecimal(0.1)?

The literal `0.1` in Java has type double. Most decimal fractions, including 0.1, cannot be represented exactly in the finite binary system of double.

When passing double into the `BigDecimal(double)` constructor, BigDecimal creates the exact decimal value corresponding to the binary double value present, rather than guessing that the author wanted the decimal string "0.1".

```java
import java.math.BigDecimal;

BigDecimal fromDouble = new BigDecimal(0.1);
BigDecimal fromText = new BigDecimal("0.1");

System.out.println(fromDouble);
System.out.println(fromText);
```

Typical output:

```text
0.1000000000000000055511151231257827021181583404541015625
0.1
```

This is not a bug in BigDecimal. The constructor is accurately preserving the double value passed in. The mistake is using an approximate binary value as the source for a calculation needing exact decimal arithmetic.

## 5. How Does BigDecimal.valueOf(double) Differ from the Double Constructor?

`BigDecimal.valueOf(double)` constructs a BigDecimal from the canonical String representation of double, essentially based on `Double.toString(double)`.

```java
BigDecimal a = new BigDecimal(0.1);
BigDecimal b = BigDecimal.valueOf(0.1);
BigDecimal c = new BigDecimal("0.1");

System.out.println(a);
System.out.println(b);
System.out.println(c);
```

With the literal 0.1:

- The `new BigDecimal(0.1)` constructor preserves the exact binary double value and displays the long error portion.
- `BigDecimal.valueOf(0.1)` converts the shortest round-trip decimal representation of double into BigDecimal.
- `new BigDecimal("0.1")` reads the decimal text "0.1" directly.

Because the canonical representation of the double literal 0.1 is "0.1", the latter two approaches yield the same value and scale in this case.

When a decimal source string already exists, the String constructor remains the clearest expression of intent. `valueOf(double)` is appropriate when the input is truly a double and you want to use the canonical decimal representation of that value.

## 6. valueOf(double) Does Not Recover Information Lost Earlier

`BigDecimal.valueOf(double)` cannot know what string the user originally entered or how earlier double calculations accumulated error. It only uses the canonical decimal representation of the current double value.

Example:

```java
double sum = 0.1 + 0.2;

BigDecimal converted = BigDecimal.valueOf(sum);
BigDecimal exactDecimalSum =
        new BigDecimal("0.1").add(new BigDecimal("0.2"));

System.out.println(sum);            // 0.30000000000000004
System.out.println(converted);      // 0.30000000000000004
System.out.println(exactDecimalSum);// 0.3
```

`valueOf(sum)` accurately represents the computed double value; it cannot recover the decimal intent "0.3". If exact decimal addition is needed, construct BigDecimal from decimal data before performing operations.

## 7. valueOf(long) for Integers

When the source is an integer of type long, `BigDecimal.valueOf(long)` can be used:

```java
long cents = 12345L;

BigDecimal amountInCents = BigDecimal.valueOf(cents);
BigDecimal amount = amountInCents.movePointLeft(2);

System.out.println(amount); // 123.45
```

`valueOf(long)` constructs a BigDecimal with scale equal to 0 from the long value. There is no conversion through double, so every long value is preserved exactly.

If monetary data is stored in the smallest unit as an integer (such as cents), it can be converted to the main unit using `movePointLeft` or the `valueOf(unscaledValue, scale)` overload.

## 8. valueOf(unscaledValue, scale) for Pre-Scaled Unit Data

BigDecimal has the overload `valueOf(long unscaledVal, int scale)`. It creates a value equal to unscaledVal × 10 to the power of -scale.

```java
long cents = 12345L;

BigDecimal amount = BigDecimal.valueOf(cents, 2);

System.out.println(amount); // 123.45
System.out.println(amount.scale()); // 2
```

This approach is suitable when the system stores monetary amounts as integers in the smallest unit and the schema specifies a fixed scale.

Scale must be clearly defined according to business logic. Do not assume every currency or quantity has two decimal places. Some units have different numbers of fractional digits; some technical quantities require larger scales.

## 9. Comparing Common Construction Methods

| Construction method | Input source | Meaning |
|---|---|---|
| `new BigDecimal("0.1")` | Decimal string | Preserves the exact value written in the string |
| `BigDecimal.valueOf(0.1)` | double | Uses the canonical decimal representation of double |
| `new BigDecimal(0.1)` | double | Exact representation of the binary double value |
| `BigDecimal.valueOf(10L)` | long | Exact integer, scale 0 |
| `BigDecimal.valueOf(12345L, 2)` | unscaled long and scale | Creates 123.45 from 12345 with scale 2 |

Practical rules:

- Source is decimal text: use the String constructor.
- Source is an integer: use valueOf(long).
- Source is an unscaled integer with scale: use valueOf(long, scale).
- Source is truly a double: use valueOf(double) if the canonical decimal representation of double is needed.
- Avoid the BigDecimal(double) constructor in financial or business decimal logic.

## 10. Strings with Fractional Parts and Trailing Zeros

BigDecimal(String) preserves the scale represented in the string:

```java
BigDecimal a = new BigDecimal("12.5");
BigDecimal b = new BigDecimal("12.50");
BigDecimal c = new BigDecimal("12.500");

System.out.println(a.scale()); // 1
System.out.println(b.scale()); // 2
System.out.println(c.scale()); // 3
```

The values have the same numerical value but different scales. This matters when the number of decimal places expresses precision, currency conventions, or report formatting.

Do not remove trailing zeros from a string arbitrarily if scale is business information, such as a listed price 12.50 needing to display two decimal places.

## 11. Strings in Exponent Notation

The String constructor accepts scientific notation:

```java
BigDecimal a = new BigDecimal("1.25E+3");
BigDecimal b = new BigDecimal("4.2e-2");

System.out.println(a); // 1.25E+3
System.out.println(b); // 0.042
System.out.println(a.toPlainString()); // 1250
```

The exponent part affects scale. For example, `1.25E+3` has value 1250 and scale -1. A negative scale is valid; it means the unscaled value is multiplied by a positive power of 10.

If the input format does not allow exponents, validate the grammar separately before constructing BigDecimal or use an appropriate parser. Do not assume every string accepted by BigDecimal satisfies the application's business rules.

## 12. Invalid Strings and NumberFormatException

BigDecimal(String) throws `NumberFormatException` when the string does not have a valid numeric representation.

The syntax supports a `+` or `-` sign, decimal digits, a decimal point, and an optional signed exponent `E`/`e`. Grouping characters such as commas are not part of this constructor's syntax.

Common cases:

```java
new BigDecimal("");       // Không có chữ số
new BigDecimal("abc");    // Chữ cái không phải cú pháp số
new BigDecimal("1,25");   // Dấu phẩy không phải decimal separator mặc định
new BigDecimal("1 000");  // Có khoảng trắng bên trong
new BigDecimal(" 12.5 "); // Khoảng trắng bao quanh cũng không tự được loại bỏ
```

If data has surrounding whitespace, decide explicitly whether stripping it is allowed before parsing. For example, `trim()` can remove common ASCII whitespace; if Unicode whitespace handling is required, choose a normalization rule matching the JDK baseline and data domain.

Do not catch NumberFormatException and silently replace the value with zero. Return a validation error, prompt for re-entry, or record an invalid record per application policy.

## 13. BigDecimal(String) Does Not Use Locale

The string `"1234.56"` has a dot as the decimal point per BigDecimal syntax. The constructor does not automatically read locale-based decimal commas and does not understand grouping separators used in local presentation.

Example:

```java
new BigDecimal("1234.56"); // Hợp lệ
new BigDecimal("1234,56"); // NumberFormatException
new BigDecimal("1,234.56"); // NumberFormatException
```

If the user interface enters numbers by locale, parse using a locale-configured number formatting API, then verify the parsed result is BigDecimal. Do not blindly replace commas with dots because a comma can be a grouping separator or a decimal separator depending on locale.

## 14. Parsing Locale-Specific Decimals with DecimalFormat

`DecimalFormat` can be configured to parse results as BigDecimal via `setParseBigDecimal(true)`. Example for the German locale, where comma is the decimal separator:

```java
import java.math.BigDecimal;
import java.text.DecimalFormat;
import java.text.DecimalFormatSymbols;
import java.text.ParsePosition;
import java.util.Locale;

String input = "1.234,50";

DecimalFormatSymbols symbols =
        DecimalFormatSymbols.getInstance(Locale.GERMANY);
DecimalFormat format = new DecimalFormat("#,##0.###", symbols);
format.setParseBigDecimal(true);

ParsePosition position = new ParsePosition(0);
Object parsed = format.parse(input, position);

if (!(parsed instanceof BigDecimal)
        || position.getIndex() != input.length()) {
    throw new IllegalArgumentException("Invalid decimal input");
}

BigDecimal amount = (BigDecimal) parsed;
System.out.println(amount); // 1234.50
```

`ParsePosition` helps confirm the parser consumed the entire string. Some parsers can parse a valid prefix and leave trailing characters; checking the position avoids accepting incomplete input.

Checking full string consumption does not mean every grouping separator was placed correctly. `DecimalFormat` can parse grouping quite flexibly; if input format requires strict grouping, validate the string structure per locale before parsing or require a canonical format without grouping.

In multi-threaded applications, do not share a mutable DecimalFormat across threads without synchronization. Create instances per request/thread or guard usage under an appropriate contract.

## 15. Precision and Scale Are Not the Same

These two concepts answer two different questions:

- `precision()` is the number of digits in the unscaled value.
- `scale()` is the number of digits to the right of the decimal point in the value representation; scale can be negative.

```java
BigDecimal amount = new BigDecimal("123.4500");

System.out.println(amount.precision()); // 7
System.out.println(amount.scale());     // 4
```

For `123.4500`, the unscaled value is 1234500, precision is 7, and scale is 4.

Do not use precision as the number of digits after the decimal point. If business logic requires at most two decimal places, check scale or normalize with setScale under a specific rounding policy.

## 16. equals() and compareTo() Have Different Semantics

`BigDecimal.equals()` compares both numerical value and scale. `compareTo()` compares numeric value and treats two values with the same numerical value as equal even if their scales differ.

```java
BigDecimal a = new BigDecimal("1.0");
BigDecimal b = new BigDecimal("1.00");

System.out.println(a.equals(b));         // false
System.out.println(a.compareTo(b) == 0); // true
```

This affects collections:

- `HashMap` and `HashSet` use equals/hashCode, so they distinguish 1.0 and 1.00.
- `TreeSet` or `TreeMap` using default compareTo ordering can treat these two values as the same key.
- If business logic considers scale unimportant, use compareTo equal to 0 to compare numerical value.
- If scale carries meaning, preserve equality by representation.

Choose clear semantics for keys and comparison conditions.

## 17. stripTrailingZeros() Can Change Scale

`stripTrailingZeros()` returns a new BigDecimal with trailing fractional zeros removed when possible:

```java
BigDecimal amount = new BigDecimal("12.5000");
BigDecimal normalized = amount.stripTrailingZeros();

System.out.println(amount);     // 12.5000
System.out.println(normalized);  // 12.5
System.out.println(normalized.scale()); // 1
```

For some integer values, stripTrailingZeros can produce a negative scale:

```java
BigDecimal value = new BigDecimal("1000");
BigDecimal stripped = value.stripTrailingZeros();

System.out.println(stripped);                  // 1E+3
System.out.println(stripped.scale());          // -3
System.out.println(stripped.toPlainString());  // 1000
```

This is valid behavior. If fixed two decimal places must be displayed, use setScale(2, roundingMode) instead of assuming stripTrailingZeros preserves formatting.

## 18. valueOf(double) and Scale

Because `BigDecimal.valueOf(double)` constructs the object from the canonical string representation of double, scale reflects that string:

```java
BigDecimal a = BigDecimal.valueOf(1.0);
BigDecimal b = BigDecimal.valueOf(1.25);

System.out.println(a);         // 1.0
System.out.println(a.scale()); // 1
System.out.println(b);         // 1.25
System.out.println(b.scale()); // 2
```

If the input is double, you cannot infer how many decimal places the user originally typed. For example, literals 1.00 and 1.0 both become the same double value; the information of whether the user typed two or one trailing zero is lost before calling valueOf.

If scale is business data, keep the original string or pass unscaled value with scale instead of converting through double.

## 19. BigDecimal Is Immutable

BigDecimal operations do not modify the current object. They return a new BigDecimal:

```java
BigDecimal amount = new BigDecimal("10.00");

amount.add(new BigDecimal("2.50"));
System.out.println(amount); // 10.00

amount = amount.add(new BigDecimal("2.50"));
System.out.println(amount); // 12.50
```

Forgetting to assign the result is a common mistake. Methods like add, subtract, multiply, divide, setScale, and stripTrailingZeros do not mutate the original object.

Immutability makes sharing BigDecimal values safer across components, provided no other mutable wrapper is modified.

## 20. Rounding When Changing Scale

If the number of decimal places needs normalization, use `setScale(int, RoundingMode)` and choose the rounding mode according to business rules:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal amount = new BigDecimal("12.345");

BigDecimal halfUp = amount.setScale(2, RoundingMode.HALF_UP);
BigDecimal halfEven = amount.setScale(2, RoundingMode.HALF_EVEN);

System.out.println(halfUp);   // 12.35
System.out.println(halfEven); // 12.34
```

`HALF_UP` rounds half up away from zero; `HALF_EVEN` chooses the even last digit when exactly halfway between two values. Do not choose a rounding mode out of habit; rely on the financial, accounting, or business contract.

Do not round immediately at parse time if source data must be preserved. Separate the data-ingestion step, calculation step, and output-rule rounding step.

## 21. Dividing BigDecimal and Infinite Decimal Results

BigDecimal addition, subtraction, and multiplication can retain exact results in decimal representation. Division can produce an infinitely repeating decimal result, such as 1 divided by 3.

If divide is called without an appropriate scale or MathContext, BigDecimal throws ArithmeticException when the result cannot be represented exactly and finitely:

```java
BigDecimal one = new BigDecimal("1");
BigDecimal three = new BigDecimal("3");

// one.divide(three); // ArithmeticException: non-terminating decimal expansion

BigDecimal rounded = one.divide(
        three,
        2,
        RoundingMode.HALF_UP);

System.out.println(rounded); // 0.33
```

`MathContext` can also be used to limit the precision of the result:

```java
import java.math.MathContext;
import java.math.RoundingMode;

MathContext context =
        new MathContext(8, RoundingMode.HALF_EVEN);

BigDecimal result = one.divide(three, context);
System.out.println(result); // 0.33333333
```

Choose scale and rounding mode according to the result unit. For currency, rounding may occur per line, on the invoice total, or at ledger posting; those choices can yield different results.

## 22. Checking double Before Calling valueOf

`BigDecimal.valueOf(double)` does not accept NaN or infinity; those values have no finite BigDecimal representation and will cause `NumberFormatException`.

```java
double input = readMeasurement();

if (Double.isNaN(input) || Double.isInfinite(input)) {
    throw new IllegalArgumentException("Value must be finite");
}

BigDecimal decimal = BigDecimal.valueOf(input);
```

In a design requiring exact decimals, it is best to keep data as String or BigDecimal from the source. Only use double if the upstream source or API genuinely provides double and its conversion semantics are acceptable.

Do not use valueOf(double) as a fix for errors that already appeared in earlier double calculations.

## 23. Do Not Use Locale or Display Format as Calculation Data

A display string such as `"1.234,50"` is locale-formatted, not the standard syntax of BigDecimal(String). Separate two responsibilities:

- Parse locale input into BigDecimal.
- Calculate using BigDecimal.
- Format results by locale at the display layer.

Do not store formatted strings and re-parse them using the BigDecimal(String) constructor. Grouping separators, decimal points, and spaces can vary across locales.

When output is needed, use locale-appropriate NumberFormat/DecimalFormat; when stable interchange data is needed, specify a clear canonical decimal format, usually using a dot and no grouping separator.

## 24. Choosing Construction Method in Real Scenarios

| Data source | Recommended approach | Reason |
|---|---|---|
| JSON decimal token kept by parser as text/BigDecimal | Construct from String or configure parser to return BigDecimal | Preserves decimal intent |
| Price entered from form | Parse locale into BigDecimal or normalize string then use String constructor | Controls decimal separator |
| Values in standard CSV file using dots | `new BigDecimal(field)` after validation | Avoids double |
| Monetary amount stored in cents as long | `BigDecimal.valueOf(cents, 2)` if scale 2 matches schema | Exact and expresses scale |
| Integer from database | `BigDecimal.valueOf(long)` or fetch BigDecimal directly from JDBC | Avoids double |
| API returning double | `BigDecimal.valueOf(value)` if canonical decimal representation of double is acceptable | Uses canonical decimal form |
| Result of double calculation | Revisit source calculation; do not expect valueOf to fix error | Decimal intent information may already be lost |
| Exact binary representation of double needed | `new BigDecimal(double)` only when this is truly the goal | Preserves exact binary floating-point value |

With JDBC or JSON parsers, prefer fetching the BigDecimal type directly if the API provides it, rather than converting through double.

## 25. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| `new BigDecimal(0.1)` | Gets decimal expansion of binary double | Use `new BigDecimal("0.1")` |
| Thinking `valueOf(0.1 + 0.2)` returns 0.3 | Error already present in double remains | Construct BigDecimal from strings before calculating |
| Converting decimal String to double then valueOf | Loses original decimal intent | Parse String directly |
| Using `new BigDecimal("1,25")` | NumberFormatException | Parse by locale with DecimalFormat |
| Forgetting to check remaining text after locale parse | Accepts string with trailing garbage characters | Check that ParsePosition consumed the entire input |
| Using double to store money | Cumulative error and hard-to-control rounding | Use BigDecimal or integer smallest unit |
| Confusing precision with scale | Checking wrong number of decimal places | Use scale for digits after the decimal point |
| Using equals to compare numerical values | 1.0 differs from 1.00 under equals | Use compareTo(...) == 0 when scale does not matter |
| Calling stripTrailingZeros expecting scale to remain | Can produce negative scale | Use setScale with a specific rule |
| Calling add without keeping result | Original value does not change | Assign returned result |
| Non-terminating division without rounding | ArithmeticException | Choose scale or MathContext |
| Rounding immediately at parse time | Loses source information | Round only at specified business step |
| Using valueOf to fix double result | Cannot recover decimal intent | Avoid double from the start |
| Passing NaN/infinity into valueOf(double) | NumberFormatException | Check finite or keep BigDecimal from source |

## 26. Practice Exercises

**Context:** Build an order pricing module. Prices and taxes are entered from forms or files; a legacy system may supply prices as double; data must be calculated and displayed according to rules.

### Exercise A — Compare Construction Methods

1. Construct BigDecimal from `"0.1"`.
2. Construct BigDecimal from `0.1` using the double constructor.
3. Construct BigDecimal using `BigDecimal.valueOf(0.1)`.
4. Print value, scale, and precision of each object.
5. Explain why the String constructor fits decimal text.

### Exercise B — Detect Error Already Present in double

1. Compute `0.1 + 0.2` using double.
2. Convert the result using BigDecimal.valueOf.
3. Add two BigDecimals constructed from strings.
4. Compare the results.
5. Explain why valueOf cannot recover lost data.

### Exercise C — Monetary Data by Unscaled Value

1. Store 12345 cents in a long.
2. Construct BigDecimal using valueOf(long, 2).
3. Calculate tax and total amount.
4. Specify scale and rounding mode for the result.
5. Check output with values having trailing zeros.

### Exercise D — Locale-Based Parsing

1. Parse `"1.234,50"` under Locale.GERMANY.
2. Enable `setParseBigDecimal(true)`.
3. Use ParsePosition to confirm the entire string was consumed.
4. Test inputs with trailing characters and wrong grouping.
5. Separate the locale parsing step from the calculation step.

### Exercise E — Equality and Scale

1. Create `1.0` and `1.00`.
2. Compare using equals and compareTo.
3. Insert both into HashSet and TreeSet.
4. Try stripTrailingZeros.
5. Explain how scale affects equality/hash collections.

**Completion criteria:** choose the right constructor per source type, explain binary double error, use valueOf with proper semantics, preserve scale per business logic, parse locale with validation, and round intentionally.

## 27. Key Takeaways

- Decimal data in String form should be constructed with `new BigDecimal(String)` to preserve the exact value written in the string.
- `new BigDecimal(double)` keeps the exact binary double value and can produce a long decimal expansion.
- `BigDecimal.valueOf(double)` uses the canonical string representation of double; it does not recover decimal intent lost in double calculations.
- `BigDecimal.valueOf(long)` creates an exact integer; `valueOf(unscaled, scale)` creates a value from unscaled integer and scale.
- Scale is part of the BigDecimal representation; 1.0 and 1.00 have the same numerical value but different scales.
- Precision is the number of digits of the unscaled value, not the number of digits after the decimal point.
- equals compares scale too; compareTo compares numerical value.
- BigDecimal is immutable; the return value from add, multiply, setScale, and other operations must be retained.
- The String constructor does not use locale; localized input needs parsing with appropriately configured NumberFormat/DecimalFormat.
- Do not round at parse time; choose scale and RoundingMode at the business step.
- Non-terminating division requires scale or MathContext with a rounding mode.
- Check for NaN/infinity before calling valueOf(double).
- For money and exact decimal data, keep BigDecimal or String throughout the pipeline, avoiding conversion through double.

### Standard References

- [Java SE API — BigDecimal](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/BigDecimal.html)
- [Java SE API — BigDecimal.valueOf](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/BigDecimal.html#valueOf(double))
- [Java SE API — Double.toString](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Double.html#toString(double))
- [Java SE API — DecimalFormat](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/text/DecimalFormat.html)
- [Java SE API — ParsePosition](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/text/ParsePosition.html)
- [Java SE API — MathContext](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/MathContext.html)
- [Java SE API — RoundingMode](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/RoundingMode.html)
