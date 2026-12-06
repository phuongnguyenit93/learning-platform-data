# Managing Precision, Scale, and Rounding Rules in JDBC

When a Java application works with selling prices, balances, taxes, rates, or measured quantities, the question is not just "how many digits can be stored?". You must determine **how many significant digits** (*precision*), **how many digits after the decimal point** (*scale*), and **when and by which rule rounding is permitted**. If the application and the database disagree on these three points, an `INSERT` statement may be rejected, a monetary amount may change unexpectedly, or line-item totals may diverge from the invoice total.

In JDBC, `PreparedStatement` and `ResultSet` pass and receive exact numeric values through the driver; `BigDecimal` enables Java to perform controlled decimal arithmetic. However, **JDBC does not decide business rounding rules for you**. The application must agree on a policy before writing data and verify the behavior of the database management system in use.

## 1. Distinguishing Precision, Scale, and Rounding

### Precision and Scale in an SQL Column

For a column declared as `DECIMAL(p, s)` or `NUMERIC(p, s)` in common usage across relational database management systems:

- **Precision (`p`)**: maximum total number of decimal digits of the represented value.
- **Scale (`s`)**: number of digits reserved for the fractional part (to the right of the decimal point).
- When `0 <= s <= p`, the integer part has at most `p - s` digits.

Example:

```sql
CREATE TABLE product_price (
    product_id BIGINT PRIMARY KEY,
    amount     DECIMAL(12, 2) NOT NULL
);
```

`amount` has at most **12 digits**, of which **2 digits are after the decimal point** and **10 digits are for the integer part**. The largest positive value under this limit is `9999999999.99`; `10000000000.00` exceeds the range.

| Column Declaration | Max Integer Part | Fractional Part | Suitable Example |
| --- | ---: | ---: | --- |
| `DECIMAL(12, 2)` | 10 digits | 2 digits | `1234567890.12` |
| `DECIMAL(8, 4)` | 4 digits | 4 digits | `1234.5678` |
| `DECIMAL(5, 0)` | 5 digits | 0 digits | `12345` |
| `DECIMAL(9, 6)` | 3 digits | 6 digits | `12.345678` |

This is the **declared limit of the column**, not a measurement of how many digits currently exist in a Java object. Syntax, `p`/`s` ranges, support for negative scales, and handling of out-of-range values depend on the DBMS. Do not assume every product rounds or throws errors the same way.

### Precision and Scale of `BigDecimal`

Java represents a `BigDecimal` using an integer *unscaled value* together with a `scale`; mathematically:

\[
\text{value} = \text{unscaledValue} \times 10^{-\text{scale}}
\]

`precision()` returns the number of digits in the *unscaled value* (ignoring sign and leading zeros); `scale()` is the scale exponent of that representation. When scale is positive, it corresponds to the number of decimal places; scale can also be **0 or negative**.

```java
BigDecimal a = new BigDecimal("123.4500");
System.out.println(a.precision()); // 7
System.out.println(a.scale());     // 4

BigDecimal b = new BigDecimal("0.00120");
System.out.println(b.precision()); // 3
System.out.println(b.scale());     // 5

BigDecimal c = new BigDecimal("1000").stripTrailingZeros();
System.out.println(c);            // 1E+3
System.out.println(c.scale());    // -3
```

Worth noting: `new BigDecimal("12.30")` and `new BigDecimal("12.3")` have **the same mathematical value but different scales**. A `BigDecimal`'s `precision()` also does not tell you which column a value may be stored in without considering that column's declared scale and precision.

### Rounding Is a Separate Decision

Suppose you need to write `12.345` into `DECIMAL(12, 2)`. There are at least three valid design approaches:

1. **Reject** because the data has a fractional part that cannot be stored accurately to two decimal places.
2. **Round before writing** according to a published business rule, such as `HALF_UP`.
3. **Change the storage model**, for example using `DECIMAL(12, 3)` if the third digit is meaningful data that must be retained.

Do not leave this decision implicitly to the driver or database. Depending on the DBMS and configuration, the value might be rounded, rejected, or cause an out-of-range error; the application must have explicit rules and test against the actual target database.

## 2. Java Rounding Modes

`BigDecimal.setScale(targetScale, roundingMode)` sets the desired number of decimal places. If reducing the scale discards significant digits, `RoundingMode` specifies how the discarded part is handled.

| `RoundingMode` | Rule | Example Rounding to 2 Decimal Places |
| --- | --- | --- |
| `HALF_UP` | Nearest neighbor; ties round away from zero | `1.235 -> 1.24`, `-1.235 -> -1.24` |
| `HALF_EVEN` | Nearest neighbor; ties round toward the even last digit | `1.245 -> 1.24`, `1.255 -> 1.26` |
| `DOWN` | Discard remainder, toward zero | `-1.239 -> -1.23` |
| `UP` | If remainder is non-zero, round away from zero | `-1.231 -> -1.24` |
| `FLOOR` | Round toward negative infinity | `-1.231 -> -1.24` |
| `CEILING` | Round toward positive infinity | `-1.231 -> -1.23` |
| `UNNECESSARY` | Forbid rounding: throws `ArithmeticException` if non-zero digits would be dropped | `1.230 -> 1.23`; `1.235 -> error` |

`HALF_UP` and `HALF_EVEN` appear frequently in financial or statistical requirements, but **there is no single mode right for every business domain**. `HALF_EVEN` can reduce bias when many exact midpoints occur; this does not replace specific regulations for calculating prices, taxes, or fees. For negative values, `DOWN`, `FLOOR`, and `CEILING` produce different results; include negative numbers in your test suite.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal value = new BigDecimal("1.245");

System.out.println(value.setScale(2, RoundingMode.HALF_UP));   // 1.25
System.out.println(value.setScale(2, RoundingMode.HALF_EVEN)); // 1.24
System.out.println(value.setScale(2, RoundingMode.DOWN));      // 1.24

System.out.println(new BigDecimal("12").setScale(2));         // 12.00
System.out.println(new BigDecimal("12.340").setScale(
        2, RoundingMode.UNNECESSARY));                         // 12.34
// new BigDecimal("12.345").setScale(2, RoundingMode.UNNECESSARY)
// -> ArithmeticException: Rounding necessary
```

**Distinguish two easily confused APIs:** `setScale(2, ...)` manages **2 digits after the decimal point**; `round(new MathContext(4, ...))` manages **4 significant digits** of an operation or result. They are not equivalent:

```java
import java.math.MathContext;

BigDecimal x = new BigDecimal("123.456");

System.out.println(x.setScale(2, RoundingMode.HALF_EVEN));
// 123.46 (two digits after the decimal point)

System.out.println(x.round(new MathContext(4, RoundingMode.HALF_EVEN)));
// 123.5 (four significant digits)
```

`MathContext.DECIMAL64` likewise governs **operation precision**, which does not mean data will fit a `DECIMAL(16, 2)` column or automatically keep two decimal places.

## 3. Choosing Types and Safe Decimal Arithmetic

For values requiring exact decimal representation, use `BigDecimal` throughout the flow **data ingestion → calculation → normalization → JDBC write → JDBC read**.

### Initializing from Strings or Integers

```java
BigDecimal price = new BigDecimal("19.99");
BigDecimal rate = new BigDecimal("0.085");
BigDecimal count = BigDecimal.valueOf(3);

BigDecimal tax = price.multiply(rate);
System.out.println(tax); // 1.69915, not yet rounded

BigDecimal taxToCharge = tax.setScale(2, RoundingMode.HALF_UP);
System.out.println(taxToCharge); // 1.70
```

Avoid `new BigDecimal(0.1)` because the `double` argument already carries binary representation error. If a data source must provide a `double`, `BigDecimal.valueOf(double)` is generally preferable to the direct `double` constructor because it converts via decimal string representation; even better is receiving clean input as a string or `BigDecimal` to avoid early precision loss.

### Division Always Needs a Precision/Scale Policy

A decimal division may have no finite representation, such as `1 / 3`. Calling `BigDecimal.divide(divisor)` then throws `ArithmeticException`. Always specify scale/rounding mode or use an appropriate `MathContext`:

```java
BigDecimal one = BigDecimal.ONE;
BigDecimal three = new BigDecimal("3");

BigDecimal share = one.divide(three, 2, RoundingMode.HALF_EVEN);
System.out.println(share); // 0.33

BigDecimal ratio = one.divide(
        three, new MathContext(10, RoundingMode.HALF_EVEN));
System.out.println(ratio); // 0.3333333333
```

When splitting money among multiple people, rounding each share independently can cause the sum of shares to differ from the original amount. Business rules must define how the remainder is allocated—such as distributing one smallest currency unit at a time to certain recipients—rather than rounding independently and assuming the sum always matches.

### Do Not Confuse `equals` with Numeric Value Comparison

```java
BigDecimal first = new BigDecimal("1.0");
BigDecimal second = new BigDecimal("1.00");

System.out.println(first.equals(second));    // false: different scale
System.out.println(first.compareTo(second)); // 0: equal in numeric value
```

When comparing numeric values, use `compareTo`. When normalizing data to match a storage contract, use `setScale`. `stripTrailingZeros()` is useful for display or certain normalization cases, but it can produce a **negative scale**; do not use it in place of a column's defined scale policy.

## 4. Validating Data Before Writing via JDBC

Suppose the `product_price.amount` table column must hold **exact values** with `DECIMAL(12, 2)`: the application allows trailing zeros in the fractional part (`12.340` → `12.34`), but rejects a third significant fractional digit (`12.345`). We can normalize with `UNNECESSARY` and check precision **after setting scale to 2**.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;
import java.util.Optional;
import javax.sql.DataSource;

public final class PriceRepository {
    private static final int DB_PRECISION = 12;
    private static final int DB_SCALE = 2;

    private PriceRepository() {}

    public static BigDecimal normalizeAmount(BigDecimal input) {
        Objects.requireNonNull(input, "input");

        final BigDecimal amount;
        try {
            // Only drop trailing zeros; do not silently round monetary amounts.
            amount = input.setScale(DB_SCALE, RoundingMode.UNNECESSARY);
        } catch (ArithmeticException ex) {
            throw new IllegalArgumentException(
                    "Monetary amount must be represented exactly with 2 decimal places", ex);
        }

        // After setScale(2), precision checks the DECIMAL(12, 2) limit.
        if (amount.precision() > DB_PRECISION) {
            throw new IllegalArgumentException("Amount exceeds DECIMAL(12, 2)");
        }
        return amount;
    }

    public static void updateAmount(
            DataSource dataSource, long productId, BigDecimal input)
            throws SQLException {
        BigDecimal amount = normalizeAmount(input);

        String sql = "UPDATE product_price SET amount = ? WHERE product_id = ?";
        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setBigDecimal(1, amount);
            statement.setLong(2, productId);
            statement.executeUpdate();
        }
    }

    public static Optional<BigDecimal> findAmount(
            DataSource dataSource, long productId) throws SQLException {
        String sql = "SELECT amount FROM product_price WHERE product_id = ?";
        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, productId);
            try (ResultSet result = statement.executeQuery()) {
                if (!result.next()) {
                    return Optional.empty();
                }
                return Optional.of(result.getBigDecimal("amount"));
            }
        }
    }
}
```

The example assumes the `amount` column has a `NOT NULL` constraint; therefore `Optional.empty()` represents **row not found**, not an SQL `NULL` value. For nullable columns, `ResultSet.getBigDecimal(...)` can return `null` and must be handled according to the application's contract.

Key points in the example:

- `setBigDecimal` and `getBigDecimal` are the appropriate JDBC APIs for `DECIMAL`/`NUMERIC`, avoiding conversion through `float` or `double`.
- `?` in `PreparedStatement` is SQL parameterization; numeric values and formatting are passed through the driver, not concatenated manually as strings.
- `normalizeAmount` **rejects implicit rounding**. If business rules allow rounding, you can replace `UNNECESSARY` with an approved `HALF_UP`/`HALF_EVEN`, while still checking limits after rounding.
- `amount.precision() <= 12` is a useful check **after scale has been normalized to 2** for a `DECIMAL(12, 2)` column. Do not mechanically apply this check to all data types, floating-point types, or special scale rules of individual database systems.
- `SQLException` still needs to be handled at the calling layer: connection loss, database constraints, or column definition mismatches cannot be eliminated solely by validating `BigDecimal`.

If the problem requires rounding taxes or fees, structure the workflow in two transparent steps:

```java
BigDecimal rawTax = new BigDecimal("19.99")
        .multiply(new BigDecimal("0.085")); // 1.69915

// Business boundary: record tax to the 0.01 unit.
BigDecimal roundedTax = rawTax.setScale(2, RoundingMode.HALF_UP);

// Storage boundary: confirm the final number fits the column.
BigDecimal persistableTax = PriceRepository.normalizeAmount(roundedTax);
```

**Choose rounding boundaries intentionally.** For example, "round tax per line then sum" and "sum unrounded taxes across lines then round" are not necessarily equal. Business regulations must define which approach is the source of truth and store sufficient input data so results can be audited when necessary.

## 5. Reading Precision/Scale Metadata via JDBC

JDBC allows inspecting metadata of columns in a `ResultSet`:

```java
import java.sql.ResultSetMetaData;

try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(
             "SELECT amount FROM product_price WHERE product_id = ?")) {
    statement.setLong(1, productId);

    try (ResultSet result = statement.executeQuery()) {
        ResultSetMetaData meta = result.getMetaData();
        int column = 1;
        System.out.println("SQL type: " + meta.getColumnTypeName(column));
        System.out.println("Precision: " + meta.getPrecision(column));
        System.out.println("Scale: " + meta.getScale(column));
    }
}
```

`getPrecision` and `getScale` provide information reported by the driver for **a column in the query result**. For a direct `DECIMAL(12, 2)` column, you typically expect precision `12` and scale `2`; computed expressions, `CAST` operations, aliases, views, and driver differences can alter metadata or make it harder to interpret. To inspect table column declarations, `DatabaseMetaData.getColumns(...)` provides fields such as `COLUMN_SIZE` and `DECIMAL_DIGITS`; schema/catalog naming, interpretation, and reliability still depend on the DBMS.

**Do not use query metadata as runtime business policy.** Data models and rounding rules must be established during design, kept synchronized with migrations/DDL, and verified via integration tests with the actual driver. Metadata is suitable for compatibility checks, diagnostics, or detecting misconfiguration.

## 6. Common Errors and How to Handle Them

| Symptom | Common Cause | How to Handle |
| --- | --- | --- |
| `12.345` fails to store accurately in `DECIMAL(12,2)` | Input scale exceeds storage scale | Reject or round per business rules before `setBigDecimal` |
| `9999999999.995` fails after rounding | Rounding can produce `10000000000.00`, exceeding 10 integer digits | Check precision **after** rounding |
| `0.1` turns into a very long decimal string | Creating `BigDecimal` directly from `double` | Use a decimal string or `BigDecimal.valueOf` when `double` is unavoidable |
| Division `1/3` throws `ArithmeticException` | No rounding specified for non-terminating result | Use `divide(divisor, scale, roundingMode)` or `MathContext` |
| `new BigDecimal("1.0").equals(new BigDecimal("1.00"))` returns `false` | `equals` also compares scale | Use `compareTo(...) == 0` when comparing numeric values |
| Invoice total is off by a few smallest units | Steps rounded at inconsistent points | Clearly define whether rounding happens per line, per tax, or at the final total |
| Works on one DB but differs on another | SQL casting, limits, and rounding rules differ | Test on the target DB/driver; avoid relying on implicit casts |

Several design choices should be aligned early:

1. **Define the unit and resolution of each quantity.** For example, selling prices with two decimal places, whereas exchange rates or measurements may need more digits. Do not apply the same scale to every kind of data.
2. **Separate calculation precision from storage precision.** Intermediate values can keep higher precision and only quantize at a defined business step.
3. **Explicitly define behavior for over-scale or over-precision data.** Returning a validation error, requesting adjustment, or rounding must each be an intentional decision.
4. **Keep logic consistent between Java and SQL.** `ROUND`, `CAST`, or expressions like `amount * rate` in the DB may apply their own rules and precision/scale inference; if calculating on both sides, test with the same boundary dataset.
5. **Protect consistency when writing multiple records.** For aggregate updates, use an appropriate transaction; define remainder allocation rules so line sums still match the final total.

## 7. Recommended Test Cases

For the contract "`DECIMAL(12,2)`, no rounding on write", the following cases should be tested in both the Java layer and JDBC integration tests:

| Input | Expected Normalization Result | Reason |
| --- | --- | --- |
| `12` | `12.00` | Trailing zeros can be added to reach scale 2 |
| `12.340` | `12.34` | Dropping redundant trailing zeros preserves value |
| `12.345` | Rejected | Would drop significant digit `5` |
| `9999999999.99` | `9999999999.99` | Largest positive value for `DECIMAL(12,2)` |
| `10000000000.00` | Rejected | Has 11 integer digits |
| `-0.01` | `-0.01` | Negative sign does not alter scale rules |
| `0.005` | Rejected | Significant third digit; do not pick rounding silently |

If business logic uses `HALF_UP` to store `DECIMAL(12,2)`, add tests: `1.235 -> 1.24`, `-1.235 -> -1.24`, `0.005 -> 0.01`, and `9999999999.995` **rejected after rounding** due to exceeding precision. If using `HALF_EVEN`, add midpoints with even/odd last digits (`1.245 -> 1.24`, `1.255 -> 1.26`).

## 8. Self-Check Knowledge

**Question 1.** How many integer digits at most does `DECIMAL(8,3)` allow? Does `BigDecimal("12345.678")` fit?

**Answer:** 5 integer digits; `12345.678` fits this limit.

**Question 2.** Why does `new BigDecimal("7.500").setScale(2, RoundingMode.UNNECESSARY)` succeed while `new BigDecimal("7.505").setScale(2, RoundingMode.UNNECESSARY)` fails?

**Answer:** The first case only drops a redundant trailing zero without losing value; the second case would discard the significant digit `5`.

**Question 3.** What happens if a `DECIMAL(12,2)` column receives `9999999999.995` rounded with `HALF_UP`?

**Answer:** The result is `10000000000.00`, exceeding the 10-digit integer limit. It must be detected and rejected **before writing**, rather than only checking input size.

**Question 4.** Should you use `ResultSet.getDouble("amount")` and construct `BigDecimal` from the result when reading money?

**Answer:** No. Use `ResultSet.getBigDecimal("amount")` to preserve exact decimal representation and avoid detouring through `double`.

**Key takeaway:** SQL `DECIMAL(p,s)` sets storage limits; `BigDecimal` provides decimal representation and arithmetic; `RoundingMode` expresses the rounding decision. Define business rules, normalize, and check boundaries **before** `PreparedStatement.setBigDecimal`, then verify against the actual database/driver.
