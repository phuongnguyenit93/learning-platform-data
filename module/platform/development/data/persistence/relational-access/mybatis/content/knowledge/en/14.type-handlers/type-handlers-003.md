# Handling BigDecimal and Preserving Value Precision

`BigDecimal` is commonly used for decimal values requiring exact base-10 arithmetic, such as unit prices, rates, or measured quantities with explicit rounding rules. However, merely changing a Java property's type to `BigDecimal` is not enough to guarantee the entire data path preserves the intended value.

Precision can be lost before MyBatis receives the parameter, when the application rounds, when the database coerces to the column's scale, or when SQL computes using an unsuitable type.

In the **TypeHandler** chapter of the **MYBATIS** module, the goal is to understand how the standard handler moves `BigDecimal` across JDBC and to design a consistent contract across Java types, arithmetic, SQL parameters, and schema.

## 1. What Does BigDecimal Guarantee?

A `BigDecimal` represents a value according to the formula:

```text
value = unscaledValue × 10^(-scale)
```

For example:

```java
BigDecimal amount = new BigDecimal("1234.50");
```

can be understood as:

```text
unscaledValue = 123450
scale = 2
precision = 6
```

In the common case with non-negative scale:

- Scale indicates the number of decimal places in the representation.
- Precision indicates the number of digits in the unscaled value.

`BigDecimal` can also have a negative scale. For instance, `new BigDecimal("1E+3")` represents 1000 with scale -3. Thus, "scale is always the number of digits printed after the decimal point" is not a complete description for every value.

`BigDecimal` supports large digit counts within resource and operation configuration limits. It does not make every division terminating, nor does it choose a rounding policy automatically.

### Numeric value vs. representation

```java
BigDecimal first = new BigDecimal("2.0");
BigDecimal second = new BigDecimal("2.00");
```

Both objects have the same numeric value but different scales. Whether the application needs to preserve numeric value, scale, or both must be clearly defined.

## 2. Do Not Introduce Double Error into BigDecimal

A common source of surprises:

```java
BigDecimal value = new BigDecimal(0.1);
```

The literal `0.1` has type `double`. Its binary value is not the exact decimal 0.1, and the constructor above preserves the exact representation of that `double` value.

The visible result can be:

```text
0.1000000000000000055511151231257827021181583404541015625
```

If the source data is decimal, construct it from a decimal representation:

```java
BigDecimal value = new BigDecimal("0.1");
```

Or, when you already have a `double` and want to use its canonical string representation:

```java
BigDecimal value = BigDecimal.valueOf(0.1);
```

However, `valueOf` does not recover information already lost in `double` arithmetic:

```java
BigDecimal value = BigDecimal.valueOf(0.1 + 0.2);
// Represents the computed double value: 0.30000000000000004
```

To perform exact decimal addition from the start:

```java
BigDecimal total = new BigDecimal("0.1")
    .add(new BigDecimal("0.2"));
// 0.3
```

MyBatis cannot receive an already corrupted value and guess the original decimal the user intended to enter.

## 3. Role of BigDecimalTypeHandler

With an appropriate mapping, MyBatis provides a standard handler for `BigDecimal`. In both directions, the core behavior corresponds to:

```java
// Write non-null parameter.
preparedStatement.setBigDecimal(index, value);

// Read result.
BigDecimal value = resultSet.getBigDecimal(columnName);
```

Besides reading by column name, the handler also supports other JDBC read paths such as column index and `CallableStatement` output parameters.

The handler helps preserve the right data type at the Java–JDBC boundary. By default, it does not:

- Convert every value to two decimal places.
- Pick `HALF_UP` or `HALF_EVEN`.
- Validate business limits.
- Turn a `DOUBLE` column into `DECIMAL`.
- Recover digits lost from earlier inputs or calculations.

To preserve precision, examine the entire path:

```text
Input
  -> BigDecimal in Java
  -> Arithmetic and normalization
  -> MyBatis TypeHandler
  -> JDBC driver
  -> DECIMAL/NUMERIC column
  -> SQL expressions
  -> TypeHandler reading result
  -> Java value and output
```

A single segment in the chain using an approximate type or unintended rounding can corrupt the result even when every other segment uses `BigDecimal`.

## 4. Aligning with DECIMAL and NUMERIC in the Schema

Consider the column:

```sql
unit_price DECIMAL(12, 2)
```

Under the standard precision/scale model of this type:

- At most 12 digits in total.
- 2 decimal places.
- At most 10 integer digits.

A positive boundary value is:

```text
9999999999.99
```

The value:

```text
10000000000.00
```

requires 11 integer digits and therefore does not fit that column.

When writing a value with too many decimal digits or exceeding precision, the database may round or raise an error depending on DBMS, column type, and configuration. Do not rely on unverified implicit coercion behavior.

### BigDecimal does not make an approximate column exact

If the column is `FLOAT` or `DOUBLE`, stored data may be binary floating-point approximations. Reading it with `getBigDecimal` does not recover the original decimal number.

For data requiring an exact decimal contract, choose the matching column type and SQL expression types. Changing only the Java result type is insufficient.

### Schema must match the actual quantity

Not every decimal value requires scale 2. Unit prices, rates, weights, or intermediate values may require different scales.

Do not apply a global handler saying "every BigDecimal rounds to two decimal places" across the whole system just because one price column uses `DECIMAL(12,2)`.

## 5. Explicit MyBatis Mapping

Consider the object:

```java
public class ProductPrice {
    private Long productId;
    private BigDecimal unitPrice;

    // Getters and setters.
}
```

Mapper:

```java
public interface ProductPriceMapper {
    int updatePrice(
        @Param("productId") long productId,
        @Param("unitPrice") BigDecimal unitPrice
    );

    ProductPrice findById(
        @Param("productId") long productId
    );
}
```

XML:

```xml
<mapper namespace="com.example.product.ProductPriceMapper">

    <resultMap id="priceResult"
               type="com.example.product.ProductPrice">
        <id property="productId" column="product_id"/>

        <result property="unitPrice"
                column="unit_price"
                javaType="java.math.BigDecimal"
                jdbcType="DECIMAL"/>
    </resultMap>

    <update id="updatePrice">
        UPDATE product_prices
        SET unit_price = #{unitPrice,jdbcType=DECIMAL}
        WHERE product_id = #{productId}
    </update>

    <select id="findById"
            resultMap="priceResult">
        SELECT product_id, unit_price
        FROM product_prices
        WHERE product_id = #{productId}
    </select>

</mapper>
```

With appropriate Java types and metadata, MyBatis can use the standard `BigDecimal` handler without needing a custom handler.

Here:

- `javaType` describes the Java value to produce.
- `jdbcType` supplies JDBC information.
- The `DECIMAL(12,2)` schema remains the column's own constraint.
- The service is responsible for preparing a valid value before calling the Mapper.

### jdbcType is not a rounding directive

```xml
#{unitPrice,jdbcType=DECIMAL}
```

does not mean "automatically convert to scale 2." The JDBC type does not carry the column's full precision/scale contract.

Nor should metadata such as `numericScale` be treated as a universal replacement for `setScale` on IN parameters. With the standard `BigDecimal` handler, values are passed via `setBigDecimal`; rules regarding `CallableStatement` OUT parameters have a different scope.

If data must be normalized before writing, make that explicit in code and verify it against the real driver.

## 6. Choosing to Reject or Round Before Writing

There are two distinct policies.

### Policy A: do not accept lost digits

If the column only stores scale 2 and the application requires values to be exactly representable at that scale:

```java
public static BigDecimal requireExactPrice(BigDecimal price) {
    if (price == null) {
        throw new IllegalArgumentException("price is required");
    }

    if (price.signum() < 0) {
        throw new IllegalArgumentException(
            "price must not be negative"
        );
    }

    final BigDecimal normalized;
    try {
        normalized = price.setScale(
            2,
            RoundingMode.UNNECESSARY
        );
    } catch (ArithmeticException ex) {
        throw new IllegalArgumentException(
            "price cannot be represented exactly at scale 2",
            ex
        );
    }

    if (normalized.precision() > 12) {
        throw new IllegalArgumentException(
            "price exceeds DECIMAL(12,2)"
        );
    }

    return normalized;
}
```

The example assumes non-negative prices and a `DECIMAL(12,2)` column. The precision check runs after normalizing to scale 2.

Values:

| Input | Result |
| --- | --- |
| `12` | `12.00` |
| `12.3` | `12.30` |
| `12.3400` | `12.34`, no numeric value lost. |
| `12.345` | Rejected because rounding is required. |
| `9999999999.99` | Fits column limit. |
| `10000000000.00` | Rejected because precision is exceeded. |

`UNNECESSARY` does not require the input's scale to be less than or equal to 2. It allows dropping trailing zeros if doing so does not change the numeric value.

### Policy B: allow intentional rounding

If business logic defines a rounding mode:

```java
BigDecimal normalized = input.setScale(
    2,
    RoundingMode.HALF_UP
);
```

or:

```java
BigDecimal normalized = input.setScale(
    2,
    RoundingMode.HALF_EVEN
);
```

The two modes do not always yield the same result. Choose the mode based on the business contract, not habit or default database behavior.

After rounding, still check column limits. Rounding can increase the integer part, for example pushing a value very close to the upper bound past what precision allows.

## 7. BigDecimal Is Immutable: Use the Return Value

The following does not modify `price`:

```java
price.setScale(2, RoundingMode.HALF_UP);
mapper.updatePrice(productId, price);
```

`BigDecimal` is immutable. Retain the result:

```java
BigDecimal normalized =
    price.setScale(2, RoundingMode.HALF_UP);

mapper.updatePrice(productId, normalized);
```

The same applies to `add`, `subtract`, `multiply`, `divide`, and other transformations.

If a normalization step was written yet the original value is still passed into the Mapper, the database receives unnormalized data.

## 8. Arithmetic Must Preserve the Precision Policy

### Addition and multiplication

```java
BigDecimal unitPrice = new BigDecimal("19.95");
BigDecimal quantity = new BigDecimal("3");

BigDecimal total = unitPrice.multiply(quantity);
// 59.85
```

Operations without a bounding `MathContext` can preserve exact decimal results when the result has a terminating representation.

However, the intermediate result's scale may exceed the target column's scale. Do not write it immediately while ignoring the storage contract.

### Division

```java
BigDecimal result = BigDecimal.ONE.divide(
    new BigDecimal("3")
);
```

The result does not have a terminating decimal representation. Without supplying an appropriate rule, division can throw `ArithmeticException`.

An explicitly declared option:

```java
BigDecimal result = BigDecimal.ONE.divide(
    new BigDecimal("3"),
    4,
    RoundingMode.HALF_UP
);
// 0.3333
```

Scale 4 here is a decision about the division result, not automatically suitable for every target column.

### MathContext is not synonymous with scale

`MathContext` controls precision, meaning the number of significant digits in the calculation. It is not simply "number of digits after the decimal point."

If exactly two decimal places are required at the storage boundary, use an explicit scale policy. If precision is needed for intermediate computations, design a dedicated `MathContext` according to requirements.

### When rounding occurs affects totals

Suppose three values are each `0.005`, using `HALF_UP` and scale 2:

- Round each value to `0.01`, then sum: `0.03`.
- Sum first to `0.015`, then round: `0.02`.

There is no single right rounding point for every business domain. Specify whether rounding happens at line items, totals, or another boundary, then apply it consistently.

TypeHandler should not silently add yet another round of rounding invisible to the author of the calculations.

## 9. equals and compareTo Answer Different Questions

```java
BigDecimal first = new BigDecimal("2.0");
BigDecimal second = new BigDecimal("2.00");

boolean sameObjectValue = first.equals(second);    // false
boolean sameNumber = first.compareTo(second) == 0; // true
```

`equals` considers both numeric representation and scale. `compareTo` compares by numeric value.

This affects:

- Assertions in tests.
- Comparing values before and after persistence.
- Using `BigDecimal` as a `Map` key or `Set` element.
- Change detection in the application.

If the contract only requires the same numeric value, use the appropriate comparison rather than assuming a different returned scale means precision was lost.

If the contract requires scale 2, verify it separately:

```java
if (expected.compareTo(actual) != 0) {
    throw new AssertionError("numeric value differs");
}

if (actual.scale() != 2) {
    throw new AssertionError("scale differs");
}
```

Apply a scale check like this only when that is a requirement of the layer being verified. The scale returned by the driver and SQL expressions should be confirmed in the real environment, not extrapolated from every simple case.

## 10. SQL Can Also Alter Precision

Even when source columns are `DECIMAL`, SQL expressions have their own typing rules:

```sql
SELECT quantity * unit_price AS line_total
FROM order_items
```

The precision and scale of `line_total` depend on the database's type inference rules.

Similarly:

```sql
SELECT SUM(unit_price) AS total_price
FROM product_prices
```

and:

```sql
SELECT AVG(unit_price) AS average_price
FROM product_prices
```

can return metadata and scales different from the source column.

Watch out for:

- Integer division losing fractional parts before the result is CAST.
- Casting to a narrower `DECIMAL` rounding or causing errors.
- Mixing `DECIMAL` with an approximate operand changing calculation types.
- `SUM` over no matching rows returning `NULL`.
- `COALESCE` or numeric literals participating in DBMS type inference rules.

Reading the result as `BigDecimal` avoids a `double` conversion in Java, but does not undo what the SQL expression already did.

If a fixed output scale is required from an aggregate, design the SQL and Java normalization step under a clear contract, then verify against the actual dialect.

## 11. Distinguishing NULL and 0

`BigDecimal.ZERO` is the numeric value 0. Java `null` and SQL NULL represent the absence of a value under the application model.

Do not automatically convert:

```text
NULL -> 0
```

just to avoid null checks if the two states mean different things.

A handler reading with `getBigDecimal` can receive `null` for SQL NULL. The application must handle it according to the contract of the column or expression.

In the write direction:

```xml
#{unitPrice,jdbcType=DECIMAL}
```

supplies a clear JDBC type when the value is `null`. However, if the column disallows NULL or business logic requires a price, the service must still reject missing input.

For `SUM` or `AVG`, defaulting an absent result to 0 must also be a business decision, not a side effect of a handler.

## 12. Formatting and Transmitting Data Externally

A `BigDecimal` value may be rendered in scientific notation by its standard string representation:

```java
BigDecimal value = new BigDecimal("1E+3");

String first = value.toString();       // 1E+3
String second = value.toPlainString(); // 1000
```

This does not by itself mean the value is wrong. However, receiving systems may have a different formatting contract.

`stripTrailingZeros()` can also alter scale and cause scientific notation to appear. Do not call it and assume the value still keeps a fixed scale for reporting.

If displaying `1000.00` is needed, apply a dedicated formatting or scale rule at the output layer. Display formatting should not unintentionally mutate values used for calculations.

### Be careful with JSON and systems using double

If a value passes through a party that only uses approximate numbers, digits can be lost before reaching Java or after leaving Java.

An API contract may use a string decimal representation or exact number handling configuration, depending on the parties' needs. The key is avoiding an implicit `double` conversion along the path and assuming `BigDecimal` at the storage layer suffices.

Similarly, when reading data from files or external systems, specify decimal separator, grouping separator, and scientific notation rather than stripping characters ad hoc.

## 13. When Is a Custom TypeHandler Needed?

For `BigDecimal` and regular `DECIMAL` columns, the built-in handler is usually sufficient. Scale and limit checks can live in a domain normalizer before calling the Mapper.

A custom handler may fit when:

- A legacy system stores a quantity in a different representation.
- A consistent storage conversion rule applies to a dedicated value type.
- A vendor-specific JDBC type must be handled.

If writing a rounding handler, explicitly answer:

1. Which columns does it apply to?
2. What are the scale and rounding mode?
3. Are out-of-range values rejected or transformed?
4. Does the read direction modify the value?
5. Could it affect `BigDecimal` values representing other quantities?

A dedicated domain type can isolate the rule's scope better than altering every `BigDecimal` globally.

Do not use a handler to mask schema errors, silently truncate numbers, or turn invalid data into a default value.

## 14. Verifying the Entire Value Path

Cases to cover for a `DECIMAL(12,2)` column and corresponding policy:

| Group | Values or Scenarios |
| --- | --- |
| Simple values | `0`, `1.20`, `1234.56`. |
| Varying input scales | `1`, `1.2`, `1.2000`. |
| Requiring rounding | `1.234`, `1.235`, midpoints per rounding mode. |
| Precision boundary | `9999999999.99` and values exceeding boundary. |
| Negative | Allowed or rejected per quantity. |
| Null | Clearly distinguished from 0. |
| Arithmetic | Non-terminating division, multi-row sum, high-scale intermediates. |
| SQL | `CAST`, `SUM`, `AVG`, and expressions with different types. |
| Output | Plain string, scientific notation, data over API. |

Do not perform only a round-trip "write then read with the same mapping." Verify independently:

- Java value right before calling Mapper.
- Bound type and value.
- Actual value in the column.
- Value read by the handler.
- Comparison rules by numeric value and by scale.
- Final value returned to external systems.

If both directions round incorrectly in the same way, a round-trip test may fail to reveal that the original data was altered.

Testing with the real database and JDBC driver is necessary to confirm behavior for scale overflow, precision overflow, NULL, and result metadata.

## 15. Principles to Keep

- Construct `BigDecimal` from exact decimal sources; avoid `double` arithmetic in between.
- Choose `DECIMAL` or `NUMERIC` appropriately instead of relying on approximate columns.
- Align precision, scale, and rounding policies per quantity.
- Use the return values of `BigDecimal` operations.
- Let the standard handler transfer values over JDBC while validating at the business boundary.
- Distinguish numeric value, scale, and display format.
- Verify inputs, Java calculations, SQL, and output data alike.

Preserving precision is an end-to-end contract. `BigDecimal` and the appropriate TypeHandler provide the foundation on the Java–JDBC side; clear schema, calculations, and rounding policies ensure values retain their exact meaning from start to finish.
