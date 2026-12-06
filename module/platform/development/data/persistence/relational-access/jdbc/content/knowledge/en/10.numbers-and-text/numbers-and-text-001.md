# Choosing Integer Types by Value Range in JDBC

When working with a relational database through **JDBC (Java Database Connectivity)**, developers must choose data types on **both sides**: the column type in SQL and the variable type in Java. Choosing a type based solely on current sample values easily causes bugs as data grows. For example, an order ID currently at `12345` may fit in an `int` today, but after a few years the system may generate IDs larger than `2_147_483_647`.

The most important principle is to **identify the valid value range of the data, including growth potential, and then choose a type that can represent that entire range**. When reading and writing via JDBC, you also need to verify the actual types supported by the DBMS and the JDBC driver.

## 1. Value Ranges of Java Integer Types

All primitive integer types in Java are **signed integers**. Their sizes and limits are defined by the Java language:

| Java Type | Bits | Minimum Value | Maximum Value | Common Use Case |
| --- | ---: | ---: | ---: | --- |
| `byte` | 8 | -128 | 127 | Very small values when an 8-bit range is truly needed |
| `short` | 16 | -32,768 | 32,767 | Small values, rarely needed directly in business code |
| `int` | 32 | -2,147,483,648 | 2,147,483,647 | Quantities, counters, and indices with clear bounds |
| `long` | 64 | -9,223,372,036,854,775,808 | 9,223,372,036,854,775,807 | Large identifier keys, long-term counters |
| `BigInteger` | Depends on magnitude | Unbounded | Unbounded | Integers exceeding the `long` range |

`BigInteger` is a **class** in `java.math`, not a primitive type. It represents integers with arbitrary precision, within available memory resources. Using `BigInteger` in Java does **not** make an SQL column automatically store integers of arbitrary length: the column's limits must still be designed separately.

For example, the following declarations are all valid:

```java
int availableUnits = 500_000;
long orderId = 3_500_000_000L; // L: long literal
BigInteger externalId = new BigInteger("18446744073709551615");
```

The code above requires `import java.math.BigInteger;`. If you omit the `L` suffix on an integer literal that exceeds the `int` range, Java can report a compile error; casting from `long` to `int` also risks losing data.

## 2. Distinguishing SQL Storage Types from Types Used in Java

Database management systems commonly provide the following integer types. This table is a **general mapping guideline**, not a guarantee that every SQL product has the exact same value range:

| SQL Column Type | Suitable Java Type | Common JDBC Operations | Notes |
| --- | --- | --- | --- |
| `TINYINT` | `byte`, `short`, or `int` | `getByte` / `getShort` / `getInt`, `setInt` | Signed/unsigned range varies by DBMS |
| `SMALLINT` | `short` or `int` | `getShort` / `getInt`, `setInt` | Using `int` in Java is still reasonable for arithmetic |
| `INTEGER` / `INT` | `int` | `getInt`, `setInt` | Usually corresponds to a 32-bit signed integer |
| `BIGINT` | `long` | `getLong`, `setLong` | Suitable when the column stores 64-bit signed integers |
| `DECIMAL(p, 0)` / `NUMERIC(p, 0)` | `BigDecimal`; convert to `BigInteger` when needed | `getBigDecimal`, `setBigDecimal` | `p` limits the number of digits; `scale = 0` to store integers |

**Do not force every SQL `SMALLINT` to become a Java `short`.** For example, if a `package_count SMALLINT` column has a constraint from 0 to 1,000, using `int` in Java is still convenient and safe, provided you validate the data before writing. The column type determines storage capacity/limits, while the Java variable type must also support business logic processing.

Pay special attention to differences across DBMSs:

- MySQL has signed `TINYINT` (typically -128 to 127) and `TINYINT UNSIGNED` (0 to 255); `BIGINT UNSIGNED` can be larger than `Long.MAX_VALUE`.
- SQL Server has `TINYINT` from 0 to 255. Reading all of these values directly with Java's signed `byte` is inappropriate.
- PostgreSQL does not provide a standard `TINYINT` column type; `SMALLINT`, `INTEGER`, and `BIGINT` are the common choices.
- SQLite has its own data type and dynamic storage rules; do not assume that an `INTEGER` declaration enforces the exact same limits as Java's `int`.

Therefore, before deciding on a mapping, read the documentation of the **DBMS and JDBC driver version in use**. For columns created by someone else, you can inspect `ResultSetMetaData` to check the type, precision, and signedness; metadata is supporting information and does not replace the schema contract.

## 3. Choosing Types from Business Value Ranges

Answer these four questions in order:

1. **What are the minimum and maximum values?** Can stock quantities be negative? Do identifiers increase continuously?
2. **Is there a possibility of exceeding the limit in the future?** System-wide event IDs can surpass 2.1 billion even if there are only a few thousand records today.
3. **What type does the SQL column use, and is it `UNSIGNED`?** Do not choose `int` if a `BIGINT` column can hold values larger than `Integer.MAX_VALUE`.
4. **Can intermediate calculations overflow?** Two `int` operands can produce a result larger than `int` even when each operand is valid.

Examples:

| Business Data | Expected Range | Design Suggestion |
| --- | --- | --- |
| Number of packages in a goods receipt | 0–1,000 | SQL `SMALLINT`; Java `int`, with boundary checks |
| Stock units per item | 0–2,000,000,000 | SQL `INTEGER`; Java `int` |
| Long-term incrementing record ID | May exceed 2,147,483,647 | Signed SQL `BIGINT`; Java `long` |
| External system ID, up to 18,446,744,073,709,551,615 | Exceeds `Long.MAX_VALUE` | SQL `DECIMAL(20,0)`; Java `BigInteger` via JDBC `BigDecimal` |

**Choose by valid limits, not by the number of digits in sample data.** For a field that only accepts values 0–1,000, `SMALLINT` works well even though Java typically handles it as `int`. For identifier keys that need to grow long-term, `BIGINT`/`long` is usually more practical than `INTEGER`/`int`.

## 4. Example: Designing a Table and Reading/Writing Data with JDBC

Suppose a warehouse system stores item IDs, package counts, and stock unit quantities. The business ranges are:

- `item_id`: positive number, may grow beyond 2.1 billion.
- `package_count`: from 0 to 1,000.
- `quantity`: from 0 to 2,000,000,000.

An illustrative SQL schema:

```sql
CREATE TABLE warehouse_stock (
    item_id       BIGINT PRIMARY KEY,
    package_count SMALLINT NOT NULL
                  CHECK (package_count BETWEEN 0 AND 1000),
    quantity      INTEGER NOT NULL
                  CHECK (quantity BETWEEN 0 AND 2000000000)
);
```

`CHECK` is a database-side control layer. Constraint syntax and enforcement behavior should be verified on the deployed DBMS.

The following Java code uses `long` for the item ID and `int` for the two quantities. It performs boundary checks **before** sending data through `PreparedStatement`:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.OptionalInt;

public final class WarehouseStockRepository {
    private WarehouseStockRepository() {}

    public static void insert(
            Connection connection,
            long itemId,
            int packageCount,
            int quantity) throws SQLException {

        if (itemId <= 0
                || packageCount < 0 || packageCount > 1_000
                || quantity < 0 || quantity > 2_000_000_000) {
            throw new IllegalArgumentException("Gia tri nam ngoai mien cho phep");
        }

        String sql =
                "INSERT INTO warehouse_stock " +
                "(item_id, package_count, quantity) VALUES (?, ?, ?)";

        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, itemId);      // SQL BIGINT
            statement.setInt(2, packageCount); // SQL SMALLINT, da kiem tra mien
            statement.setInt(3, quantity);     // SQL INTEGER
            statement.executeUpdate();
        }
    }

    public static OptionalInt findQuantity(
            Connection connection, long itemId) throws SQLException {

        String sql = "SELECT quantity FROM warehouse_stock WHERE item_id = ?";
        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, itemId);
            try (ResultSet result = statement.executeQuery()) {
                if (!result.next()) {
                    return OptionalInt.empty();
                }
                // quantity duoc khai bao NOT NULL trong schema.
                return OptionalInt.of(result.getInt("quantity"));
            }
        }
    }
}
```

Key points to understand:

- `setLong` preserves the 64-bit range of `item_id`. `setInt` works with `package_count` because the data has already been restricted to the storage range of `SMALLINT`; whether the conversion is accepted still depends on the specific driver and schema.
- `?` is a parameter passed separately via `PreparedStatement`; there is no need to concatenate numeric values into the SQL string.
- `try-with-resources` closes `PreparedStatement` and `ResultSet` after use; `Connection` belongs to the caller, so the example does not close it.
- `OptionalInt.empty()` means **no row was found**. The value `quantity = 0` is still a valid result, distinct from not found.

If an operation can update `quantity`, keeping constraints in SQL is especially important: checks in Java do not eliminate writes from other services or cumulative additions that exceed bounds.

## 5. Avoiding Data Loss During Type Conversions

### 5.1. Narrowing `long` to `int`

The following example **compiles but produces an incorrect result**:

```java
long orderId = 3_500_000_000L;
int narrowed = (int) orderId; // Mat phan bit cao, gia tri bi thay doi
```

If you must convert to `int`, use a checked conversion:

```java
int safeValue = Math.toIntExact(orderId);
// Nem ArithmeticException khi orderId nam ngoai mien int.
```

Similarly, do not choose `ResultSet.getInt("id")` just because existing IDs are still small when the column is `BIGINT`. Once the column exceeds the `int` limit, driver casting behavior can fail or fail to preserve the value; use `getLong` if the data lies within the `long` range.

### 5.2. Overflow in Intermediate Operations

```java
int boxes = 1_500_000;
int unitsPerBox = 2_000;

long wrongTotal = boxes * unitsPerBox;        // Nhan bang int truoc
long correctTotal = (long) boxes * unitsPerBox; // Nhan bang long
```

The first multiplication is performed using `int`, so it overflows before being assigned to `long`. If you need an exception thrown when addition, subtraction, or multiplication overflows, Java provides methods such as `Math.addExact` and `Math.multiplyExact`.

On the SQL side, also consider the result type of `SUM` or arithmetic expressions: how aggregate operations widen types can vary across DBMSs. Reading the final result with `getLong` does not automatically fix a calculation that already overflowed on the SQL side.

### 5.3. Distinguishing SQL `NULL` from 0

Primitive getters, such as `getInt` and `getLong`, return **0** when the SQL column has a `NULL` value. To distinguish the two cases, call `wasNull()` **immediately after the corresponding getter**:

```java
int threshold = result.getInt("warning_threshold");
Integer warningThreshold = result.wasNull() ? null : threshold;
```

Do not call another getter between `getInt` and `wasNull`, because `wasNull` reports the status of **the most recently read column**. With drivers that properly support JDBC 4.1+, you can also consider `getObject("warning_threshold", Integer.class)` to receive `null` directly.

### 5.4. Numbers Exceeding `long`: Using `DECIMAL` and Exact Conversion

Some external systems use non-negative integer IDs that exceed the `long` limit, such as the maximum value of a 64-bit **unsigned** integer. Java's `BigInteger` can handle them, and with a `DECIMAL(20,0)` column you should convert via `BigDecimal` when communicating over JDBC:

```java
import java.math.BigDecimal;
import java.math.BigInteger;

BigInteger externalId = new BigInteger("18446744073709551615");

// Ghi vào tham so cua cot DECIMAL(20,0).
statement.setBigDecimal(1, new BigDecimal(externalId));

// Doc tu ResultSet cua cot DECIMAL(20,0).
BigDecimal numericValue = result.getBigDecimal("external_id");
BigInteger exactId = numericValue == null
        ? null
        : numericValue.toBigIntegerExact();
```

`toBigIntegerExact()` rejects numbers with a non-zero fractional part instead of silently truncating them. `DECIMAL(20,0)` holds at most 20 decimal digits: you still need to check length limits against the schema before writing. If an integer is kept only for display as an identifier from an external system, evaluate whether a **character string** is more appropriate than a numeric type, especially when the code has leading zeros and requires no arithmetic operations.

## 6. Inspecting the Schema and Choosing Getters in JDBC

When taking over a table whose definition is unclear, you can inspect the metadata of the query result:

```java
ResultSetMetaData meta = result.getMetaData();
int index = result.findColumn("item_id");

int jdbcType = meta.getColumnType(index); // Vi du: java.sql.Types.BIGINT
int precision = meta.getPrecision(index);
int scale = meta.getScale(index);
boolean signed = meta.isSigned(index);
```

This snippet requires `import java.sql.ResultSetMetaData;`. `getColumnType` returns a `java.sql.Types` code, while `precision`, `scale`, and `signed` provide additional information reported by the driver. Do not rely on these metrics as the sole check: cross-reference them with DDL, `CHECK` constraints, `UNSIGNED` options, and driver documentation.

For count queries:

```java
// COUNT(*) co the lon hon gioi han int.
long totalRows = result.getLong("total_rows");
```

Choose `long` for counters that might exceed 2.1 billion, such as the total number of transactions across the entire system. For a specific column that can contain `NULL`, still apply `wasNull()` as shown above.

## 7. Common Design Mistakes and How to Avoid Them

| Mistake | Consequence | How to Handle |
| --- | --- | --- |
| Choosing `int` for a long-term incrementing `BIGINT` key | IDs exceeding 2.1 billion may fail to read/write safely | Use `long` and `setLong`/`getLong` |
| Assuming `TINYINT` is always signed | Values 128–255 do not fit in Java `byte` | Verify the SQL type and use `short`/`int` if needed |
| Assuming `BIGINT UNSIGNED` always fits in `long` | Data exceeds `Long.MAX_VALUE` | Use a `BigInteger`/`BigDecimal` strategy or change the schema |
| Unchecked narrowing cast | Loss of bits or altered values | Check the range; use `Math.toIntExact` if converting to `int` |
| Reading a nullable column with `getInt` and treating 0 as real data | Cannot distinguish `NULL` from 0 | Call `wasNull()` immediately after the getter |
| Assigning `int * int` to `long` | Overflow occurs before assignment | Cast one operand to `long` before multiplying |
| Validating data only in Java | SQL may receive data from multiple sources | Combine Java validation with database constraints |

## 8. Self-Check Knowledge

**Scenario 1.** An `order_id BIGINT` column currently has a maximum ID of 500,000. Should we read it with `getInt` to save memory?

**Hint:** No. The column type allows a range larger than `int`; you should use `long`/`getLong` when the schema uses signed `BIGINT`.

**Scenario 2.** A `TINYINT UNSIGNED` column can receive the value 200. Does Java `byte` have enough range to represent it?

**Hint:** No. Signed `byte` only goes up to 127; consider `short` or `int` and the corresponding getter.

**Scenario 3.** Is the expression `long total = 2_000_000 * 2_000;` safe?

**Hint:** No. Both operands default to `int`, so the multiplication overflows before assignment. Fix it to `2_000_000L * 2_000`.

**Scenario 4.** An external integer ID has 20 digits and is larger than `Long.MAX_VALUE`. Should you use `getLong` or `getBigDecimal`?

**Hint:** With a `DECIMAL(20,0)` column, choose `getBigDecimal` and then `toBigIntegerExact()` if you need to work with `BigInteger`.

## Key Takeaways

With JDBC, deciding on integer types is an **end-to-end decision from business value range → SQL schema → JDBC read/write API → Java arithmetic**. `int` is convenient for quantities with clear bounds, `long` is suitable for many large keys and counters, and values exceeding 64 bits require an exact data strategy such as `DECIMAL(p,0)` combined with `BigDecimal`/`BigInteger`. Always account for negative values, `NULL`, unsigned types, and the risk of overflow in intermediate steps.
