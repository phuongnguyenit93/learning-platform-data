# Checking Scientific Notation and Number Writing Rules

JSON allows numbers to be represented in standard notation or scientific notation. For example, `1000000`, `1e6`, and `1E+6` represent the same numeric value. Jackson can read these forms and write numbers from Java types to JSON, but the textual output depends on the Java type, how the value was constructed, and generator configuration.

When working with numeric data, three concerns should be separated:

- **Numeric value:** the mathematical value the application intends to represent.
- **Java type:** `int`, `long`, `double`, `BigInteger`, `BigDecimal`, or another type used to store the value.
- **JSON writing format:** integer form, decimal form, or scientific notation; this is the textual representation of the value.

This distinction is especially important for exact decimals such as prices, rates, and measurements. `double` uses binary floating-point representation and may round; `BigDecimal` represents decimals with arbitrary precision and allows clearer control over how numbers are written. Jackson also has an option to write `BigDecimal` in plain notation instead of scientific notation.

## 1. JSON allows scientific notation

In JSON, a number may have a negative sign, an integer part, a fractional part, and an exponent part. The exponent part starts with `e` or `E`, optionally followed by `+` or `-`.

Valid examples:

```json
{
  "whole": 1200,
  "decimal": 12.50,
  "small": 1e-8,
  "large": 6.02E+23,
  "negative": -3.5e2
}
```

These examples correspond to numeric values; the letter `e` does not turn the value into a string. Scientific notation is interpreted as multiplication by a power of 10:

| JSON representation | Mathematical value |
| --- | ---: |
| `1e3` | 1000 |
| `1.25e2` | 125 |
| `1e-3` | 0.001 |
| `-2.5E+4` | -25000 |

JSON also has strict syntax rules. Some invalid examples:

```text
.5       // Leading + is not allowed and integer part is missing
01       // Leading zero is not allowed before a multi-digit integer part
1.       // Fractional part must have at least one digit
1e       // Exponent part must have at least one digit
NaN      // Not a valid number in JSON
Infinity // Not a valid number in JSON
```

JSON numbers use a period `.` as the decimal separator and do not allow thousands grouping separators. For example, `1234.56` is valid; `1,234.56` and `1234,56` are not valid JSON numbers.

### 1.1. Number differs from a string containing a number

The following two JSON snippets have different data types:

```json
{ "amount": 1e3 }
```

```json
{ "amount": "1e3" }
```

In the first case, `amount` is a JSON number. In the second case, `amount` is a JSON string containing the characters `1e3`. If the Java property has a numeric type, Jackson may perform coercion from string to number depending on configuration, but that is a different type-conversion rule. If the API contract defines the field as a number, send a JSON number rather than relying on coercion from string.

## 2. How does Jackson read scientific numbers?

The Jackson parser recognizes a number token according to JSON syntax. When Databind maps that token to a Java type, the target type determines how the value is stored.

Example reading directly into `BigDecimal`:

```java
import com.fasterxml.jackson.databind.ObjectMapper;

import java.math.BigDecimal;

ObjectMapper mapper = new ObjectMapper();

BigDecimal value = mapper.readValue("1.25e3", BigDecimal.class);
System.out.println(value);
```

`BigDecimal` can accurately represent the decimal value of the token `1.25e3`, corresponding to 1250. The input notation can be scientific notation; the target type does not have to be `double`.

If reading into `double`:

```java
double value = mapper.readValue("1.25e3", Double.class);
```

Jackson creates a binary floating-point value. This type is suitable for many scientific and engineering calculations, but does not guarantee exact representation of every decimal number.

## 3. Choosing the appropriate Java type for numeric data

| Java Type | Characteristics | Common situations |
| --- | --- | --- |
| `int`, `long` | Range-bounded integers | Counters, quantities, numeric codes if leading zeros do not need preservation |
| `BigInteger` | Arbitrary-magnitude integers | Integers exceeding the `long` range |
| `float`, `double` | Binary floating point, finite precision | Scientific calculations, measurements, simulations |
| `BigDecimal` | Arbitrary-precision decimal with scale | Money, rates, decimals requiring precision control |

### 3.1. Why shouldn't double be used for money?

Many decimal numbers do not have a finite binary representation. Therefore, the value `0.1` is stored in `double` as an approximation. When performing multiple operations, representation errors can accumulate.

Example:

```java
double a = 0.1;
double b = 0.2;
System.out.println(a + b); // Usually prints 0.30000000000000004
```

For money or data requiring deterministic rounding rules, use `BigDecimal`:

```java
BigDecimal a = new BigDecimal("0.1");
BigDecimal b = new BigDecimal("0.2");

BigDecimal total = a.add(b);
System.out.println(total); // 0.3
```

Construct `BigDecimal` from a decimal string or an exact data source. `new BigDecimal(0.1)` receives an already approximated `double`, so it retains the exact representation of that binary approximation rather than the decimal `0.1` the author typically intended. `BigDecimal.valueOf(0.1)` is generally safer to use than the constructor accepting `double`, but for JSON or monetary data, constructing directly from a string is the clearest approach.

## 4. In what form does Jackson write BigDecimal?

`BigDecimal` can store a value in plain or scientific notation. How `BigDecimal.toString()` chooses a representation may use scientific notation when the scale or exponent fits. For example:

```java
BigDecimal small = new BigDecimal("0.0000000123");
BigDecimal large = new BigDecimal("1E+9");

System.out.println(small.toString());
System.out.println(small.toPlainString());

System.out.println(large.toString());
System.out.println(large.toPlainString());
```

`toString()` may return scientific notation; `toPlainString()` creates a decimal representation without exponents. By default, Jackson may write `BigDecimal` based on its `toString()` representation, so JSON output sometimes contains `E` or `e`.

Example of two JSON forms that can represent the same value:

```json
{ "amount": 1.23E-8 }
```

```json
{ "amount": 0.0000000123 }
```

Both are JSON numbers. Plain form is often easier to read for humans or some integrated systems; scientific notation can be significantly shorter for very large or very small numbers.

### 4.1. Writing BigDecimal using plain notation

Jackson Core provides `JsonGenerator.Feature.WRITE_BIGDECIMAL_AS_PLAIN`. Enable this feature on `JsonFactory` so generators created by the factory write `BigDecimal` using plain notation:

```java
import com.fasterxml.jackson.core.JsonGenerator;
import com.fasterxml.jackson.databind.ObjectMapper;

ObjectMapper mapper = new ObjectMapper();
mapper.getFactory().configure(
        JsonGenerator.Feature.WRITE_BIGDECIMAL_AS_PLAIN,
        true
);
```

After configuring, when serializing a `BigDecimal` such as `new BigDecimal("1E+9")`, the generator writes the number in plain form rather than exponent notation. This configuration belongs to the mapper's factory, so it should be set during initialization before the mapper is shared and used.

A complete example:

```java
import com.fasterxml.jackson.core.JsonGenerator;
import com.fasterxml.jackson.databind.ObjectMapper;

import java.math.BigDecimal;

public class NumberOutputExample {
    public static void main(String[] args) throws Exception {
        ObjectMapper mapper = new ObjectMapper();
        mapper.getFactory().configure(
                JsonGenerator.Feature.WRITE_BIGDECIMAL_AS_PLAIN,
                true
        );

        BigDecimal amount = new BigDecimal("1E+9");
        String json = mapper.writeValueAsString(amount);

        System.out.println(json); // 1000000000
    }
}
```

This feature is for `BigDecimal`. Do not expect it to force every `double` or `float` to be written in plain notation. How floating-point types are written also depends on Java's numeric representation and the generator.

### 4.2. Exponent or plain notation is a contract choice

JSON allows both representations, so there is no single form that is right for every system. Choose based on the recipient's requirements:

- If consumers support standard JSON numbers and do not require a specific textual form, scientific notation is valid.
- If integrated systems require plain decimal numbers, configure `WRITE_BIGDECIMAL_AS_PLAIN` for `BigDecimal`.
- If you need to preserve the exact way a user entered a number, store the original string additionally; parsing and re-serializing does not guarantee preserving the lexical form.
- If a consumer requires numbers with grouping separators or locale formatting, that is no longer a standard JSON number. Use a string under an explicit contract rather than inserting commas into a JSON numeric token.

## 5. Precision when deserializing untyped numbers

When JSON is read into a property with an explicit type like `BigDecimal`, Jackson knows the target type to create. But if read into `Object`, `Number`, or an untyped structure, Jackson must pick a default Java type for the number.

For JSON floating-point numbers, the default behavior typically uses `Double`. If the number has many decimal digits, passing through `double` can lose precision. You can enable `DeserializationFeature.USE_BIG_DECIMAL_FOR_FLOATS` so floating-point numbers in untyped contexts are read as `BigDecimal`:

```java
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;

ObjectMapper mapper = new ObjectMapper();
mapper.enable(DeserializationFeature.USE_BIG_DECIMAL_FOR_FLOATS);

Object payload = mapper.readValue("1.234567890123456789", Object.class);
System.out.println(payload.getClass()); // BigDecimal
```

This feature primarily affects situations where the target type is untyped `Object`/`Number` or similar structures. If a DTO declares a field as `BigDecimal`, use that type directly; you do not need to enable the feature just to read a field that already has an explicit type.

### 5.1. Large integers in untyped contexts

For JSON integers, Jackson typically chooses an appropriate integer type based on value size. If you need to force integers in untyped contexts to `BigInteger`, you can enable:

```java
mapper.enable(DeserializationFeature.USE_BIG_INTEGER_FOR_INTS);
```

This is useful when processing dynamic payloads that may contain integers exceeding the `long` limit, or when the application wants to maintain a wide integer range. Consider the Java type expected by downstream code because untyped results will be `BigInteger` instead of `Integer`/`Long`.

## 6. BigDecimal preserves scale and trailing zeros

`BigDecimal` stores a value using an unscaled value and a scale. Therefore, `1.0` and `1.00` have the same mathematical value but different scales. This can matter in business domains such as currency or calculations requiring retention of significant decimal places.

Example:

```java
BigDecimal oneDecimal = new BigDecimal("1.0");
BigDecimal twoDecimals = new BigDecimal("1.00");

System.out.println(oneDecimal.equals(twoDecimals));    // false
System.out.println(oneDecimal.compareTo(twoDecimals)); // 0
```

`equals()` considers both value and scale; `compareTo()` compares numeric value. When serializing, scale can affect the number of decimal digits written. Do not call `stripTrailingZeros()` automatically if the number of decimal places carries meaning in the contract.

Example:

```java
BigDecimal amount = new BigDecimal("123.4500");
System.out.println(amount.toPlainString()); // 123.4500
System.out.println(amount.stripTrailingZeros().toPlainString()); // 123.45
```

If the API stipulates that monetary amounts always have two decimal places, apply the scale and rounding mode according to business rules before serializing. Jackson writes the `BigDecimal` value; it does not decide currency rounding rules for the application.

## 7. Do not format JSON numbers by locale

APIs that format numbers for user interfaces may use commas as decimal separators or periods as grouping separators depending on locale. JSON numbers do not use those rules.

For example, a locale-aware formatter might produce the string:

```text
1.234,56
```

This is not a valid JSON number. If placed into JSON as a numeric token, the parser will reject it. If placed in double quotes, it is a string and the recipient must interpret the locale rules itself.

For JSON, let Jackson write numeric values from Java types. If the UI needs to display `1.234,56`, format it in the presentation layer or send a separate string field under contract, without changing the numeric token representation.

## 8. Input and output notation do not have to match

A parser converts a JSON token into a Java value. After parsing, the application typically retains the Java value and type, not the exact original character sequence.

For example, the input JSON might be:

```json
{ "amount": 1e3 }
```

After reading into `BigDecimal`, re-serializing might produce `1000`, `1E+3`, or another valid form depending on the value type, scale, and generator configuration. Do not expect Jackson to preserve the original `1e3` spelling verbatim.

If a business requirement is to store the exact way a user entered the input, such as keeping the exponent, trailing zeros, or exponent plus sign, keep the raw JSON token/original string alongside the parsed value. A numeric value and its original written form are two distinct pieces of information.

## 9. Example DTO using BigDecimal

A DTO that receives and returns prices can be declared as:

```java
import java.math.BigDecimal;

public record PaymentRequest(
        String currency,
        BigDecimal amount
) {}
```

JSON request:

```json
{
  "currency": "VND",
  "amount": 125000.50
}
```

Jackson maps `amount` directly to `BigDecimal`. When written back, the generator may use scientific notation if `BigDecimal`'s internal representation selects that form. If the contract requires plain notation, enable `WRITE_BIGDECIMAL_AS_PLAIN` on the factory.

For monetary data, the application should also validate:

- Whether the currency is valid.
- Whether the amount is negative or exceeds business limits.
- Whether the scale matches the currency.
- Whether a specific rounding mode is needed.
- Whether exponent notation is allowed by consumers.

Jackson only handles numeric mapping; validation and currency rules belong to the domain/application layer.

## 10. Configuration points to note

1. `WRITE_BIGDECIMAL_AS_PLAIN` only affects how `BigDecimal` is written; it does not change the value's Java type and does not coerce `double` into `BigDecimal`.
2. Configuration on `JsonFactory` affects generators created from that factory. Configure the mapper/factory during initialization.
3. `USE_BIG_DECIMAL_FOR_FLOATS` primarily affects floating-point numbers in untyped contexts; fields typed as `BigDecimal` already have an explicit target type.
4. `USE_BIG_INTEGER_FOR_INTS` can change the Java type of integers in untyped contexts.
5. Scientific notation is a valid JSON number. Only use string when the contract genuinely defines the field as a string.
6. `BigDecimal` retains scale; stripping trailing zeros can alter presentation meaning or comparison rules using `equals()`.
7. Plain notation with an extremely large exponent can produce a very long string. Bound input magnitude and scale to avoid huge payloads or resource exhaustion.

## 11. Takeaways

- JSON supports exponent notation such as `1e3`, `1.25E-4`, and `-2E+6`.
- `1e3` is a number; `"1e3"` is a string.
- Use `BigDecimal` for decimals requiring precision; construct from strings to avoid carrying over errors from `double`.
- Jackson may write `BigDecimal` using scientific notation; `JsonGenerator.Feature.WRITE_BIGDECIMAL_AS_PLAIN` requests plain format output.
- `USE_BIG_DECIMAL_FOR_FLOATS` helps preserve better precision when reading floating-point numbers into untyped targets.
- `BigDecimal` retains scale and can retain trailing zeros; do not strip them automatically if scale is meaningful.
- JSON numbers do not use locale formatting; do not insert grouping separators or decimal commas into numeric tokens.
- Parsing and re-serializing does not guarantee preserving the original lexical form. If verbatim preservation is needed, store the original string/token.

When designing a numeric contract, decide the Java type, precision, scale, and JSON form accepted by consumers. Then configure Jackson at the proper scope and test with very large numbers, very small numbers, positive/negative exponents, multi-digit decimals, and values with trailing zeros.
