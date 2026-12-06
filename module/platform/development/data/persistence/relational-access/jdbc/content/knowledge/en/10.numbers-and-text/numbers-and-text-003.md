# Preserving Precision with BigDecimal

When a Java application works with monetary prices, rates, quantities with fractional parts, or data requiring reconciliation, **having the right data type from Java to the database** is essential so results do not drift. In JDBC, the standard pair used to store exact decimal numbers is `java.math.BigDecimal` on the Java side and `DECIMAL(p, s)` or `NUMERIC(p, s)` on the SQL side. This lesson explains how to create, compute, validate, write, and read `BigDecimal` without accidentally losing precision.

After this lesson, you will be able to:

- Distinguish binary floating-point numbers (`float`, `double`, `FLOAT`, `REAL`) from exact decimal numbers (`BigDecimal`, `DECIMAL`, `NUMERIC`).
- Choose `precision` and `scale` appropriate for your data.
- Use `PreparedStatement.setBigDecimal` and `ResultSet.getBigDecimal` properly.
- Control rounding rules, comparisons, division, `NULL` values, and SQL column limits.
- Trace a numeric value's path from input to the database and back.

## 1. Why Can `double` Cause Rounding Errors?

`double` represents numbers in **binary** floating-point (IEEE 754). Many finite decimal fractions, such as `0.1` and `0.2`, do not have a finite binary representation. Therefore:

~~~java
System.out.println(0.1 + 0.2);
// 0.30000000000000004
~~~

This discrepancy may seem small in a single operation, but it becomes a problem when an application needs to check balances, reconcile invoices, test equality, or apply fixed rounding rules. `BigDecimal` stores a decimal value as an **unscaled integer value** (`unscaled value`) together with a **scale**, so it can represent values like `0.10`, `0.20`, and `0.30` exactly.

~~~java
import java.math.BigDecimal;

BigDecimal a = new BigDecimal("0.10");
BigDecimal b = new BigDecimal("0.20");

System.out.println(a.add(b)); // 0.30
~~~

Key takeaway: **`BigDecimal` can only preserve the input value it receives.** If data has already been rounded through `double` beforehand, converting it to `BigDecimal` cannot recover the original lost digits.

| Requirement | Suitable Choice | Reason |
| --- | --- | --- |
| Money, fees, taxes, balances, quantities requiring decimal-digit reconciliation | Java `BigDecimal` + SQL `DECIMAL/NUMERIC` | Exact decimal representation within the column's defined limits |
| Scientific measurements, geometry, calculations accepting approximate error | `double` + SQL floating-point types when appropriate | Approximate arithmetic is often faster and covers a wide range |
| Integer counts | `int`/`long` + `INTEGER`/`BIGINT` | No fractional part needed |
| Monetary amounts converted to the smallest integer unit | `long` + `BIGINT`, if value range and business rules allow | Can be exact, but requires managing units and overflow risk |

## 2. Initializing `BigDecimal` Without Introducing Errors

Prefer receiving decimal data as the original string or already parsed into an exact decimal type:

~~~java
BigDecimal price = new BigDecimal("1299.90");
BigDecimal rate = new BigDecimal("0.075");
BigDecimal zero = BigDecimal.ZERO;
BigDecimal count = BigDecimal.valueOf(42L);
~~~

Avoid constructing directly from a `double` literal:

~~~java
BigDecimal wrong = new BigDecimal(0.1);
// 0.1000000000000000055511151231257827021181583404541015625

BigDecimal decimalOfDouble = BigDecimal.valueOf(0.1);
// 0.1

BigDecimal exactFromText = new BigDecimal("0.1");
// 0.1
~~~

`BigDecimal.valueOf(double)` relies on the decimal representation of `Double.toString(double)`, and is generally more suitable than `new BigDecimal(double)` when you must accept a `double`. However, **if the source data was already rounded or lost digits in `double`, neither approach recovers the original data**. For instance, when parsing JSON for financial data, configure the parser to keep decimal numbers as `BigDecimal` or strings instead of defaulting through `double`.

Do not use string conversion to turn an already computed `double` into supposedly exact data: `new BigDecimal(String.valueOf(a + b))` still receives the `double` result that already has an error.

## 3. Understanding `precision`, `scale`, and SQL Column Limits

A `BigDecimal` has two important pieces of information:

- **Precision**: the number of significant digits in the unscaled value.
- **Scale**: the number of digits to the right of the decimal point; scale can be negative in Java.

~~~java
BigDecimal n = new BigDecimal("123.4500");

System.out.println(n.precision()); // 7
System.out.println(n.scale());     // 4
System.out.println(n.unscaledValue()); // 1234500
~~~

In SQL, `DECIMAL(p, s)` typically allows at most `p` total decimal digits, of which `s` digits are in the fractional part; the number of digits reserved for the integer part is `p - s`. For example:

~~~sql
CREATE TABLE payments (
    id BIGINT PRIMARY KEY,
    amount DECIMAL(19, 2) NOT NULL CHECK (amount >= 0)
);
~~~

`DECIMAL(19, 2)` allows at most **17 integer digits and 2 fractional digits**. The value `99999999999999999.99` fits the limit, whereas `100000000000000000.00` exceeds it. `NUMERIC(19, 2)` usually serves the same purpose; exact limits, rounding rules, and error handling still depend on the DBMS.

Do not assume that using `BigDecimal` means arbitrary-size numbers can be stored in SQL: `BigDecimal` itself has arbitrary precision within resource limits, but **storable values are constrained by the column type and driver**. A `DECIMAL(19, 2)` column may reject or round values with more than two fractional digits depending on the DBMS and configuration. Validate before passing values to JDBC.

### Enforcing Scale at the Storage Boundary

If business rules require exactly two digits after the decimal point, you can apply:

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

static BigDecimal requireAmount(BigDecimal input) {
    if (input == null) {
        throw new IllegalArgumentException("amount khong duoc null");
    }

    // Only allow dropping trailing zeros; forbid implicit rounding.
    BigDecimal amount = input.setScale(2, RoundingMode.UNNECESSARY);

    if (amount.precision() > 19) {
        throw new IllegalArgumentException("amount vuot DECIMAL(19, 2)");
    }
    if (amount.signum() < 0) {
        throw new IllegalArgumentException("amount phai khong am");
    }

    return amount;
}
~~~

Examples when calling `requireAmount`:

| Input | Result | Explanation |
| --- | --- | --- |
| `"12.3"` | `12.30` | Adds trailing zero without changing value |
| `"12.3400"` | `12.34` | Drops trailing zeros without rounding |
| `"12.345"` | `ArithmeticException` error | Must discard significant digit; `UNNECESSARY` forbids it |
| `"99999999999999999.99"` | Accepted | Fits `DECIMAL(19, 2)` |
| `"100000000000000000.00"` | `IllegalArgumentException` error | Exceeds 19 digits after normalizing scale |
| `"-0.01"` | `IllegalArgumentException` error | Violates non-negative business rule |

This is an **example policy for a monetary column with two decimal places**, not a universal rule for all currencies or measurements. For units without fractional parts, quantities needing three decimal places, or other regulations, choose the corresponding scale and adjust the schema. Do not arbitrarily truncate digits just to make data fit the column.

## 4. Reading and Writing Accurately via JDBC

Desired data path:

~~~mermaid
flowchart LR
    A["Original decimal input"] --> B["BigDecimal"]
    B --> C["Validate scale and precision"]
    C --> D["PreparedStatement.setBigDecimal"]
    D --> E["SQL DECIMAL / NUMERIC"]
    E --> F["ResultSet.getBigDecimal"]
    F --> G["BigDecimal in application"]
~~~

Use `DataSource` to obtain a connection, `PreparedStatement` to pass parameterized values, and `ResultSet` to read them back. The following code uses the `payments` table created above:

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;
import java.util.Optional;
import javax.sql.DataSource;

public final class PaymentRepository {
    private final DataSource dataSource;

    public PaymentRepository(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public void insert(long id, BigDecimal rawAmount) throws SQLException {
        BigDecimal amount = requireAmount(rawAmount);
        String sql = "INSERT INTO payments (id, amount) VALUES (?, ?)";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, id);
            statement.setBigDecimal(2, amount);
            statement.executeUpdate();
        }
    }

    public Optional<BigDecimal> findAmount(long id) throws SQLException {
        String sql = "SELECT amount FROM payments WHERE id = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, id);

            try (ResultSet rs = statement.executeQuery()) {
                if (!rs.next()) {
                    return Optional.empty();
                }

                BigDecimal amount = rs.getBigDecimal("amount");
                if (amount == null) {
                    throw new SQLException("payments.amount bat ngo NULL");
                }
                return Optional.of(amount);
            }
        }
    }

    private static BigDecimal requireAmount(BigDecimal input) {
        if (input == null) {
            throw new IllegalArgumentException("amount khong duoc null");
        }
        BigDecimal value = input.setScale(2, RoundingMode.UNNECESSARY);
        if (value.precision() > 19 || value.signum() < 0) {
            throw new IllegalArgumentException("amount khong hop le");
        }
        return value;
    }
}
~~~

Usage example given a valid `DataSource` and the `payments` table:

~~~java
PaymentRepository repository = new PaymentRepository(dataSource);

BigDecimal expected = new BigDecimal("12345678901234567.89");
repository.insert(1001L, expected);

BigDecimal actual = repository.findAmount(1001L)
    .orElseThrow(() -> new IllegalStateException("Khong tim thay payment"));

System.out.println(actual.compareTo(expected) == 0); // Expected: true
~~~

Notes on reading/writing:

1. Parameter indices in `PreparedStatement` **start at 1**. `setBigDecimal(2, amount)` assigns the second parameter properly.
2. `setBigDecimal` passes the decimal number to the driver; **it does not automatically guarantee the SQL schema has enough precision/scale**. Validating values and column definitions is still necessary.
3. `ResultSet.getBigDecimal` is the appropriate choice for `DECIMAL/NUMERIC` columns. Avoid calling `getDouble` and converting back to `BigDecimal`, as significant digits can be lost.
4. `getBigDecimal` returns `null` if the SQL cell is `NULL`. If the column allows nulls, handle it explicitly. When writing null, use `statement.setNull(index, java.sql.Types.DECIMAL)` matching the SQL type.
5. `try-with-resources` closes `ResultSet`, `PreparedStatement`, and `Connection` even when an exception occurs. The example only executes a single `INSERT`; multiple interdependent writes require an explicit transaction.
6. `Optional.empty()` in `findAmount` indicates **no record found**. With a `NOT NULL` schema, a null value returned from the column is abnormal, so the example throws `SQLException` rather than confusing it with a missing row.

### Why Not Use `setDouble` / `getDouble`?

Suppose the column stores `12345678901234567.89`. A `double` has about 15–17 significant decimal digits, so it cannot guarantee preserving all **19 significant digits** of this number. Passing through `double` breaks correctness even when the SQL column stores the value accurately.

~~~java
// Not recommended: detouring through double.
double approximate = rs.getDouble("amount");
BigDecimal recovered = BigDecimal.valueOf(approximate);

// Recommended: read the decimal directly from the DECIMAL column.
BigDecimal exact = rs.getBigDecimal("amount");
~~~

If data was previously stored in a `FLOAT`/`DOUBLE` column or already passed through `double`, merely changing `getDouble` to `getBigDecimal` **cannot repair errors already baked into the data**.

## 5. Arithmetic and Rounding Must Follow Business Rules

`BigDecimal` is an **immutable** type; arithmetic operations return new result objects:

~~~java
BigDecimal subtotal = new BigDecimal("199.95");
BigDecimal rate = new BigDecimal("0.075");

// Multiply first, only round at the point required by business rules.
BigDecimal rawTax = subtotal.multiply(rate); // 14.99625
BigDecimal tax = rawTax.setScale(2, RoundingMode.HALF_EVEN); // 15.00
BigDecimal total = subtotal.add(tax); // 214.95
~~~

Several important rules:

- `add`, `subtract`, and `multiply` can preserve exact arithmetic results when no digit-limiting `MathContext` is applied; the result may still have a larger scale than the SQL column.
- `divide` does not always produce a finite decimal result. For instance, `BigDecimal.ONE.divide(new BigDecimal("3"))` throws `ArithmeticException`. When division can be non-terminating, you must specify scale and `RoundingMode`.
- `setScale(2, RoundingMode.HALF_UP)` and `setScale(2, RoundingMode.HALF_EVEN)` can produce different results. Which rule is right depends on contracts, regulations, or business specifications.
- `RoundingMode.UNNECESSARY` is useful when you only want to **verify** data matches a scale instead of silently rounding.
- `MathContext(19, ...)` limits **the significant digits of an operation**, which is not synonymous with `scale = 2`. Do not confuse `precision` with the number of digits after the decimal point.

~~~java
BigDecimal one = BigDecimal.ONE;
BigDecimal three = new BigDecimal("3");

BigDecimal part = one.divide(three, 2, RoundingMode.HALF_UP);
// 0.33

BigDecimal midpoint = new BigDecimal("10.005");
System.out.println(midpoint.setScale(2, RoundingMode.HALF_UP));   // 10.01
System.out.println(midpoint.setScale(2, RoundingMode.HALF_EVEN)); // 10.00
~~~

**Where rounding happens also matters.** Rounding each invoice line item and then summing may differ from summing unrounded values and rounding the total once. The system must establish consistent rules for calculation, database persistence, invoice printing, and reconciliation; do not use the SQL column's scale as a default business policy.

## 6. Comparison and Text Representation

`BigDecimal.equals` compares **both value and scale**, whereas `compareTo` compares numeric value:

~~~java
BigDecimal x = new BigDecimal("1.0");
BigDecimal y = new BigDecimal("1.00");

System.out.println(x.equals(y));          // false
System.out.println(x.compareTo(y) == 0);  // true
~~~

Use `compareTo` to compare numeric values. When you want to compare with `equals` or use instances as `HashMap` keys/`HashSet` elements, standardize the scale beforehand. Be careful when mixing `HashSet` and `TreeSet` because `equals` and the natural ordering of `BigDecimal` can diverge for numerically equal values with different scales.

~~~java
BigDecimal a = new BigDecimal("1.2").setScale(2);  // 1.20
BigDecimal b = new BigDecimal("1.20").setScale(2); // 1.20

System.out.println(a.equals(b)); // true
~~~

`stripTrailingZeros()` can change the scale and even produce a negative scale (`new BigDecimal("1000").stripTrailingZeros()` can be represented as `1E+3`). If you need a fixed two decimal places, use `setScale(2, ...)` according to the chosen rule.

When sending numbers to a UI or external system, define the **data transfer format** clearly:

~~~java
BigDecimal amount = new BigDecimal("123456.70");

System.out.println(amount.toPlainString()); // 123456.70
System.out.println(amount.toString());      // May use scientific notation for other values
~~~

`toPlainString` avoids scientific notation in plain numeric strings, but it does not apply thousand separators, locale-specific commas, or currency units. Formatting for display belongs to the presentation layer; do not mix locale formatting into numeric data before sending it to JDBC.

## 7. Transactions, Batching, and Data Errors

Decimal precision is only part of correctness:

- If updating multiple tables or multiple rows as one business unit, manage transactions using `Connection.setAutoCommit(false)`, `commit()`, and `rollback()`; `BigDecimal` does not replace transaction atomicity.
- When running `PreparedStatement.addBatch()` / `executeBatch()`, normalize each value **before adding it to the batch**. An invalid record must be detected and handled according to the entire transaction's policy.
- Catch `SQLException` to distinguish data type, overflow, scale, or SQL constraint errors; exact messages and error codes depend on the driver/DBMS. Do not swallow exceptions and default bad values to `0`.
- Declare `DECIMAL(p, s)` explicitly in migrations/schemas. Out-of-range handling, rounding rules, maximum precision ranges, and metadata mappings can differ across PostgreSQL, MySQL, SQL Server, Oracle, and other DBMSs.
- You can inspect `ResultSetMetaData.getPrecision(columnIndex)` and `getScale(columnIndex)` when diagnosing schemas, but cross-check with driver specifications. Metadata does not replace actual testing.

| Symptom | Common Cause | How to Handle |
| --- | --- | --- |
| `0.1 + 0.2` yields `0.30000000000000004` | Numbers passed through `double` | Keep as string/`BigDecimal` from input |
| Saving `12.345` to `DECIMAL(19, 2)` fails or loses digits | Application scale exceeds column scale | Check with `UNNECESSARY` or round per approved policy |
| Very large value loses trailing digits when read | Read via `getDouble` or floating-point intermediate | Read directly with `getBigDecimal` |
| Two equal numbers return `false` for `equals` | Different scales | Use `compareTo` or normalize scale |
| `divide` throws `ArithmeticException` | Non-terminating division or rounding disallowed | Specify scale and `RoundingMode` |
| Write fails due to limit exceeded | Value's precision exceeds `DECIMAL(p, s)` | Review validation, schema, and business limits |

## 8. Pre-Production Self-Check Workflow

Use this checklist to audit a decimal data flow from input to the database:

1. **Input:** does the initial data retain all decimal digits, or was it already converted via `double`?
2. **Value range:** does business logic allow negatives, what is the maximum number of integer digits, and how many fractional digits are needed?
3. **Calculation:** does multiplication/division increase scale; when and by what rule is rounding permitted?
4. **JDBC boundary:** are `setBigDecimal`, `getBigDecimal`, and parameterized SQL used?
5. **Schema:** is the column type `DECIMAL/NUMERIC(p, s)` with enough precision/scale to hold valid data?
6. **Verification:** have boundary values, trailing-zero numbers, `NULL` values, values requiring rounding, and read-after-write checks been tested?

A useful integration test is writing and reading back `0.10`, `12.3400`, `99999999999999999.99`, and an out-of-range value. For valid values, compare with `compareTo` to confirm **numeric value** is unchanged, while checking scale against the data contract. For invalid values, verify the application raises an intentional error before the database silently rounds or rejects it.

### Practice Questions

1. Why is `new BigDecimal("0.1")` more accurate than `new BigDecimal(0.1)` for this decimal value?
2. How many integer digits at most does a `DECIMAL(12, 3)` column allow? Is `BigDecimal("123.4567")` suitable for storing intact?
3. Why does `BigDecimal("1.0").equals(BigDecimal("1.00"))` return `false` while `compareTo` returns `0`?
4. If an application must store `5 / 6` to two decimal places, which `divide` overload would you choose and what determines the `RoundingMode`?
5. With a `DECIMAL(19, 2)` column, how can `12.345` be detected before sending it to the driver?

**Answer hints:** (1) The string constructor receives the exact written digits, whereas the `double` constructor receives a binary approximation; (2) 9 integer digits, and `123.4567` has 4 fractional digits so it cannot be stored intact; (3) `equals` considers scale, `compareTo` considers numeric value; (4) `divide(divisor, 2, roundingMode)` with a rounding rule defined by business requirements; (5) `setScale(2, RoundingMode.UNNECESSARY)` and check precision.

Keeping the entire pipeline **exact input → `BigDecimal` → rule-based arithmetic → parameterized JDBC → SQL `DECIMAL/NUMERIC` → `BigDecimal`** is the core principle for preventing decimal discrepancies in JDBC applications.
