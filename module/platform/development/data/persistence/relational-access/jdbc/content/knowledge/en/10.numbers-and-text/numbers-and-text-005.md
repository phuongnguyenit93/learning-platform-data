# Distinguishing Exact Decimal and Floating-Point Numbers in JDBC

In the **Numbers and Text** chapter, a key decision when a Java application works with a relational database is choosing how to represent numbers. A monetary amount of `0.10`, a tax rate of `0.0750`, and a sensor reading of `23.7` all have fractional parts, yet they should not necessarily use the same data type. In JDBC, this choice simultaneously affects the **SQL column type**, the **Java type**, **how parameters are passed via `PreparedStatement`**, **how `ResultSet` is read**, and **arithmetic rules**.

The goal of this lesson is to distinguish **exact decimal** numbers from **approximate floating-point** numbers, know when to use `BigDecimal` versus `double`/`float`, and avoid errors that corrupt values in CRUD workflows.

## 1. Two Representations, Two Purposes

### Floating-Point Numbers: `float` and `double`

Java uses the IEEE 754 binary format for `float` (32-bit) and `double` (64-bit). A value is represented by a sign, significand, and base-2 exponent. Consequently, many familiar decimal fractions such as `0.1`, `0.2`, and `0.3` have no exact finite representation in binary.

```java
double a = 0.1;
double b = 0.2;

System.out.println(a + b);         // 0.30000000000000004
System.out.println(a + b == 0.3);  // false
```

This is a consequence of **approximate representation**, not a bug in JDBC or the computer. `double` typically has around 15–17 significant decimal digits; `float` has lower precision, around 6–9 digits. These two types suit measurements, simulations, scientific computing, or graphics where small inaccuracies are acceptable and controlled.

Do not use `==` to decide whether two floating-point calculation results are equivalent in business logic. If you need an approximate equality check, choose an **error tolerance appropriate to the measurement unit and value magnitude**, rather than defaulting to a single threshold for all cases.

### Exact Decimal Numbers: `BigDecimal`

`java.math.BigDecimal` represents a number using an unscaled integer (*unscaled value*) and a `scale`. Conceptually:

```text
value = unscaledValue × 10^(-scale)

12.34  = 1234 × 10^(-2)
0.0750 = 750  × 10^(-4)
```

Finite decimal values initialized from decimal digits can be preserved **exactly**; practical limits are computing resources and storage system constraints. `BigDecimal` is suited for currency, fees, taxes, exchange rates, item quantities with fixed decimal steps, and reconciliation operations.

```java
import java.math.BigDecimal;

BigDecimal a = new BigDecimal("0.1");
BigDecimal b = new BigDecimal("0.2");

System.out.println(a.add(b)); // 0.3
```

`BigDecimal` is an **immutable** object: `add`, `subtract`, `multiply`, `divide`, and `setScale` return new objects without modifying the original one.

| Criterion | Exact Decimal | Binary Floating-Point |
| --- | --- | --- |
| Java | `BigDecimal` | `float`, `double` |
| Common SQL | `DECIMAL(p,s)`, `NUMERIC(p,s)` | `REAL`, `FLOAT`, `DOUBLE PRECISION` |
| Values like `0.1` | Stores exact decimal value within type limits | Usually a binary value close to `0.1` |
| Arithmetic | Exact when result is representable; some divisions require rounding rules | Subject to IEEE 754 rounding errors |
| Trade-off | Higher resource cost; requires managing `scale` and rounding | Fast, convenient for many arithmetic computations |
| Typical use cases | Money, prices, fee rates | Temperatures, sensor signals, simulations |

> **Type-selection principle:** Whenever even a tiny discrepancy could corrupt monetary totals, reports, or reconciliation, prefer exact decimals from end to end of the data path.

## 2. Choosing SQL Column Types by Data Semantics

In relational databases, `DECIMAL(p,s)` or `NUMERIC(p,s)` are exact decimal types. `p` is the total number of significant digits allowed (*precision*); `s` is the number of digits to the right of the decimal point (*scale*).

For example, `DECIMAL(12,2)` allocates 12 digits for the entire value, including 2 digits after the decimal point. The largest positive value by format is `9999999999.99`.

```sql
CREATE TABLE invoice_line (
    id           BIGINT PRIMARY KEY,
    amount       DECIMAL(12, 2) NOT NULL,
    tax_rate     DECIMAL(7, 4),
    sensor_value DOUBLE PRECISION
);
```

Meaning of the columns:

- `amount`: monetary amount requiring two decimal places, so Java should use `BigDecimal`.
- `tax_rate`: rate that may need four digits after the decimal point, so Java should also use `BigDecimal`.
- `sensor_value`: measurement accepting representation error, so `double` can be used.

`REAL`, `FLOAT`, and `DOUBLE PRECISION` are common type names for floating-point data, but **exact precision, syntax, and specific mapping depend on the DBMS and JDBC driver**. Some systems also have special rules for `NUMERIC`, `FLOAT`, or `DECIMAL` declared without `p,s`. Therefore, check your DBMS documentation and test reads/writes with the actual driver; do not infer Java types solely from column names.

Passing `BigDecimal` into a `DECIMAL(p,s)` column can still cause out-of-range errors, `scale` errors, or database-driven rounding. **Exact** does not mean **unbounded**.

## 3. Mapping via `PreparedStatement` and `ResultSet`

With JDBC, preserve data semantics when passing parameters and retrieving results:

| Column Type | Write with `PreparedStatement` | Read with `ResultSet` |
| --- | --- | --- |
| `DECIMAL` / `NUMERIC` | `setBigDecimal(index, value)` | `getBigDecimal(column)` |
| `DOUBLE PRECISION` or equivalent | `setDouble(index, value)` | `getDouble(column)` |
| `REAL` or equivalent | `setFloat(index, value)` | `getFloat(column)` |

Example writing a monetary amount and a measurement. `DataSource` supplies the connection; `PreparedStatement` passes values as SQL parameters, avoiding string concatenation of numbers into statements:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public class InvoiceLineRepository {
    private final DataSource dataSource;

    public InvoiceLineRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void insert(long id, BigDecimal amount, double sensorValue)
            throws SQLException {
        // Monetary data must have exactly 2 decimal places.
        // UNNECESSARY throws an error if rounding is needed to achieve this scale.
        BigDecimal checkedAmount =
                amount.setScale(2, RoundingMode.UNNECESSARY);

        if (!Double.isFinite(sensorValue)) {
            throw new IllegalArgumentException("Measurement must be finite");
        }

        String sql = """
                INSERT INTO invoice_line (id, amount, sensor_value)
                VALUES (?, ?, ?)
                """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, id);
            statement.setBigDecimal(2, checkedAmount);
            statement.setDouble(3, sensorValue);
            statement.executeUpdate();
        }
    }
}
```

The example above uses a Java *text block* (Java 15+). On older versions, a regular SQL string can be used. If an application has multi-step transactions, manage `commit`/`rollback` at the appropriate transaction scope; choosing `BigDecimal` alone does not guarantee transactional consistency.

Reading the monetary amount back using the proper `BigDecimal` type:

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public BigDecimal findAmount(DataSource dataSource, long id)
        throws SQLException {
    String sql = "SELECT amount FROM invoice_line WHERE id = ?";

    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setLong(1, id);

        try (ResultSet result = statement.executeQuery()) {
            if (!result.next()) {
                return null; // No record with this id.
            }
            return result.getBigDecimal("amount");
        }
    }
}
```

Here `amount` is `NOT NULL`; therefore `null` indicates *row not found*. If the column allows `NULL`, `ResultSet.getBigDecimal(...)` returns `null` when the SQL value is `NULL`. For primitive getters such as `getDouble(...)`, JDBC returns `0.0` for SQL `NULL`; call `wasNull()` **immediately after the getter** to distinguish `NULL` data from an actual zero:

```java
double measurement = result.getDouble("sensor_value");
if (result.wasNull()) {
    // sensor_value is SQL NULL.
} else {
    // measurement is the value read from the column.
}
```

**Do not read `DECIMAL` using `getDouble` and convert back to `BigDecimal`** when precision must be preserved. Errors or digits lost in the intermediate step generally cannot be recovered.

## 4. Initializing `BigDecimal`: Avoid Introducing Errors Early

The three ways of creating objects below are not equivalent:

```java
import java.math.BigDecimal;

BigDecimal exact = new BigDecimal("0.1");
BigDecimal fromDouble = new BigDecimal(0.1);
BigDecimal fromValueOf = BigDecimal.valueOf(0.1);

System.out.println(exact);        // 0.1
System.out.println(fromDouble);   // 0.10000000000000000555...
System.out.println(fromValueOf);  // 0.1
```

- `new BigDecimal("0.1")` keeps the exact decimal value represented by the string: appropriate when input is a monetary amount from a form, file, or validated text source.
- `new BigDecimal(0.1)` converts **the actual binary value of `double`** to decimal; it exposes the representation error.
- `BigDecimal.valueOf(0.1)` uses the canonical decimal string representation of `double`, so in this case it returns `0.1`. However, this method **cannot recover digits already lost** if the `double` value previously underwent arithmetic or rounding.

When the source data is decimal, parse directly from a validated string or receive `BigDecimal` from JDBC. Avoid the path `String → double → BigDecimal`.

## 5. Scale, Rounding, and Comparison

### Division May Require Rounding

`BigDecimal` computes exact results for operations that have finite decimal outcomes within its representation capability, yet `1 / 3` has infinitely many decimal digits. Therefore, division without specifying precision or rounding throws `ArithmeticException`:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal total = new BigDecimal("10.00");
BigDecimal pieces = new BigDecimal("3");

// total.divide(pieces); // ArithmeticException: non-terminating decimal
BigDecimal each = total.divide(pieces, 2, RoundingMode.HALF_EVEN);
System.out.println(each); // 3.33
```

`RoundingMode.HALF_EVEN` rounds toward the even digit on exact ties; `HALF_UP` rounds ties away from zero (increasing magnitude). There is no single rounding rule right for every system: you must use **the rule required by business specifications, contracts, or law**. Compute with the necessary precision and round at a defined step, rather than rounding arbitrarily across multiple layers.

```java
BigDecimal price = new BigDecimal("19.995");
BigDecimal rounded = price.setScale(2, RoundingMode.HALF_UP);
System.out.println(rounded); // 20.00

// Throw an error if input does not match scale, instead of rounding automatically.
// price.setScale(2, RoundingMode.UNNECESSARY);
```

### `equals` Differs from `compareTo`

`BigDecimal.equals` checks **both value and scale**, whereas `compareTo` compares arithmetic value:

```java
BigDecimal x = new BigDecimal("2.0");
BigDecimal y = new BigDecimal("2.00");

System.out.println(x.equals(y));        // false
System.out.println(x.compareTo(y) == 0); // true
```

When checking whether two monetary amounts are equal, `compareTo(...) == 0` is usually needed. When using `BigDecimal` as a key in `HashMap` or element of `HashSet`, note that `equals` and `hashCode` are affected by `scale`; normalize `scale` according to your data domain convention if values like `2.0` and `2.00` should be treated as the same key.

## 6. Common Mistakes in JDBC Applications

| Situation | Possible Consequence | How to Handle |
| --- | --- | --- |
| Using `double` for money, then `setDouble` into `DECIMAL` | Injects binary error into monetary flow; driver or DB may convert/round | Keep `BigDecimal` from data ingestion to DB write |
| Reading `DECIMAL` with `getDouble` | Loss of precision when numbers have many digits or fractional parts | Use `getBigDecimal` |
| Setting `DECIMAL(p,s)` too small | Cannot store large numbers or numbers with too many decimal places | Choose `p,s` from business limits; test boundary values |
| Calling `divide` without handling non-terminating results | May encounter `ArithmeticException` | Choose business-approved `scale`/`MathContext` and `RoundingMode` |
| Using `BigDecimal.equals` to compare values regardless of scale | `2.0` treated as unequal to `2.00` | Use `compareTo` when comparing arithmetic values |
| Reading a nullable column with `getDouble` without calling `wasNull` | Confuses SQL `NULL` with `0.0` | Check `wasNull` immediately after the getter |
| Passing `NaN` or infinity into a floating-point column | Support behavior varies across DBs/drivers | Validate with `Double.isFinite` when the domain requires finite numbers |

Additionally, when summing in SQL, such as `SELECT SUM(amount)`, check the result type and range for your DB/driver, then read with `getBigDecimal` if the result belongs to the exact decimal domain. Avoid converting monetary totals through `double` for convenience in calculations or display. Formatting two decimal places in the UI **cannot fix values that have already lost precision**.

## 7. Practical Scenario

Suppose a JDBC service needs to store two pieces of information:

1. **Order** with `unit_price = 19.90`, `quantity = 3`, and a tax rate of `7.50%`.
2. **Sensor** sending temperature `23.7°C`, used for plotting a time-series chart.

For the order, you can use `DECIMAL(12,2)` for price and `DECIMAL(7,4)` for tax rate stored as `0.0750`. In Java:

```java
BigDecimal unitPrice = new BigDecimal("19.90");
BigDecimal quantity = new BigDecimal("3");
BigDecimal taxRate = new BigDecimal("0.0750");

BigDecimal subtotal = unitPrice.multiply(quantity);    // 59.70
BigDecimal tax = subtotal.multiply(taxRate)
        .setScale(2, RoundingMode.HALF_UP);            // 4.48
BigDecimal payable = subtotal.add(tax);               // 64.18
```

`HALF_UP` here **is only an illustrative rule**; real systems must apply the tax rounding rules required by business and local regulations. For temperature, `double` paired with an SQL floating-point type can be appropriate if the requirement is simply storing/displaying measurements within device tolerance.

Self-check before writing a repository:

- Does the data column represent a **quantity that must be exact to decimal digits** or an **approximate measurement**?
- Are the column's `precision` and `scale` sufficient for the largest value, fractional digits, and intermediate calculations?
- From the data source to `PreparedStatement`, and from `ResultSet` to computation, does any step mistakenly convert `BigDecimal` to `double`?
- Where is the rounding rule applied, and is it clear and consistent?
- Can the column contain SQL `NULL`, and does the code distinguish `NULL` from zero?

**Key takeaway:** With JDBC, choosing numeric types is an end-to-end decision from business logic → SQL → Java → arithmetic → returned data. Use `BigDecimal` with `DECIMAL`/`NUMERIC` for decimal values requiring exactness; use `float`/`double` with SQL floating-point types when binary approximation error is acceptable and controlled.
