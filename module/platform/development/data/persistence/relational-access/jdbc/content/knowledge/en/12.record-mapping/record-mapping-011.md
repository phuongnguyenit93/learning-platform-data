# Evaluating Manual Mapping vs. Metadata-Based Mapping in JDBC

## 1. Context and objectives

In JDBC, `ResultSet` represents data returned from a SQL statement in rows and columns. Applications typically need to convert each row into a strongly typed Java object, such as `CustomerRow`, so the business layer does not depend directly on `ResultSet`. This work is called **record mapping**.

There are two common approaches:

- **Manual mapping:** the developer reads each column via `ResultSet.getXxx(...)`, handles `NULL`s, converts types, and invokes the target object's constructor or setters.
- **Metadata-based mapping:** the program inspects `ResultSetMetaData` to discover which columns are present, their labels, and their SQL types, then applies generic rules to build a `Map`, Java object, or Java `record`.

This lesson belongs to the **Record Mapping** chapter, within the scope of **JDBC**: using drivers, `DataSource`, `PreparedStatement`, `ResultSet`, and standard Java APIs. The goal is to understand how to build both approaches, evaluate correctness, performance, and maintainability, and choose the right approach for real queries.

> **Distinction:** `ResultSetMetaData` describes **the columns in the result of a single query**. `DatabaseMetaData` describes database capabilities and structures like tables, keys, or columns. Having metadata does not mean JDBC automatically knows how to construct arbitrary domain objects like an ORM.

## 2. Sample data and mapping contract

Suppose an application reads customers from the following table (DDL syntax may require adjustment for your DBMS):

```sql
CREATE TABLE customers (
    id        BIGINT PRIMARY KEY,
    full_name VARCHAR(200) NOT NULL,
    balance   DECIMAL(18, 2),
    joined_on DATE
);
```

Object used for display or data transfer:

```java
public record CustomerRow(
    long id,
    String name,
    BigDecimal balance,
    LocalDate joined
) {}
```

In the Java file containing this record, import `java.math.BigDecimal` and `java.time.LocalDate`. The query declares aliases matching the record's component names:

```sql
SELECT id AS id,
       full_name AS name,
       balance AS balance,
       joined_on AS joined
FROM customers
WHERE id >= ?
ORDER BY id
```

**Mapping contract:** `id` is a non-`NULL` 64-bit integer; `name` is a string; `balance` is a `BigDecimal` to preserve monetary precision; `joined` is a `LocalDate` or `null`. Column labels (aliases) form the interface between the SQL query and the mapping code. Renaming tables or physical columns does not necessarily require changing the record if aliases stay stable.

## 3. Manual mapping: explicitness and direct control

The following example uses Java 17+, `DataSource` to acquire connections, `PreparedStatement` to bind parameters safely, and `try-with-resources` to close resources:

```java
import javax.sql.DataSource;
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.Date;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;

public final class CustomerRepository {
    private final DataSource dataSource;

    public CustomerRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public record CustomerRow(
        long id, String name, BigDecimal balance, LocalDate joined
    ) {}

    public List<CustomerRow> findFrom(long fromId) throws SQLException {
        String sql = """
                SELECT id AS id,
                       full_name AS name,
                       balance AS balance,
                       joined_on AS joined
                FROM customers
                WHERE id >= ?
                ORDER BY id
                """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, fromId);

            try (ResultSet rs = statement.executeQuery()) {
                List<CustomerRow> result = new ArrayList<>();
                while (rs.next()) {
                    result.add(mapCustomer(rs));
                }
                return result;
            }
        }
    }

    private static CustomerRow mapCustomer(ResultSet rs) throws SQLException {
        long id = rs.getLong("id");
        if (rs.wasNull()) {
            throw new SQLException("Column id must not be NULL");
        }

        Date joinedDate = rs.getDate("joined");
        LocalDate joined = joinedDate == null
                ? null
                : joinedDate.toLocalDate();

        return new CustomerRow(
                id,
                rs.getString("name"),
                rs.getBigDecimal("balance"),
                joined
        );
    }
}
```

Here, every conversion step is visible in code: `BIGINT` to `long`, `DECIMAL` to `BigDecimal`, `DATE` to `LocalDate`. Using column labels makes mapping less fragile to column reordering in `SELECT` than using positional indices like `rs.getString(2)`.

**Points to note regarding `NULL`:**

- `getLong`, `getInt`, and other primitive getters return default values such as `0` when SQL is `NULL`; call `rs.wasNull()` immediately after the getter being checked. Because `id` is defined as a primary key, receiving `NULL` must raise an error rather than silently creating a record with `id = 0`.
- `getString`, `getBigDecimal`, and `getDate` can return `null`. Explicitly decide whether the target object accepts `null`, rejects it, or applies a default rule.
- `getObject("joined", LocalDate.class)` can be more concise, though direct conversion from SQL `DATE` depends on driver support. `getDate(...)` followed by `toLocalDate()` is a transparent choice for this example.

For multiple queries sharing a stable shape, extract `mapCustomer(ResultSet)` into a reusable method or implement an application-defined `RowMapper<T>` interface:

```java
@FunctionalInterface
public interface RowMapper<T> {
    T map(ResultSet rs) throws SQLException;
}
```

Standard JDBC does **not** include the `RowMapper<T>` interface above; it is an application-defined abstraction. Frameworks may supply similar interfaces with their own contracts.

## 4. Mapping from metadata: reading result structure at runtime

A query can change its column count, column order, or aliases. `ResultSetMetaData` lets the program observe exactly what the driver returned:

```java
ResultSetMetaData meta = rs.getMetaData();
int count = meta.getColumnCount();

for (int i = 1; i <= count; i++) {
    String label = meta.getColumnLabel(i); // SELECT alias if specified
    String name = meta.getColumnName(i);   // underlying column name if provided by driver
    int sqlType = meta.getColumnType(i);   // java.sql.Types code
    String typeName = meta.getColumnTypeName(i);
    System.out.printf("%d: %s (%s, JDBC type %d)%n",
            i, label, typeName, sqlType);
}
```

Import `java.sql.ResultSetMetaData`. **JDBC column indices start at 1.** When a query uses `AS name`, prefer `getColumnLabel(i)` to match Java property names. `getColumnName(i)` is not a reliable substitute for aliases, and returned details can differ across drivers or SQL expressions.

### 4.1. Truly dynamic schemas: mapping each row into a Map

When building reporting screens or SQL result viewers whose columns are not known ahead of time, metadata can drive mapping into `Map<String, Object>`:

```java
ResultSetMetaData meta = rs.getMetaData();
int columnCount = meta.getColumnCount();
List<Map<String, Object>> rows = new ArrayList<>();

while (rs.next()) {
    Map<String, Object> row = new LinkedHashMap<>();

    for (int i = 1; i <= columnCount; i++) {
        String label = meta.getColumnLabel(i);
        if (row.containsKey(label)) {
            throw new SQLException("Duplicate column label: " + label);
        }
        row.put(label, rs.getObject(i));
    }
    rows.add(row);
}
```

This snippet requires importing `java.sql.*` and `java.util.*`. `LinkedHashMap` preserves query column order. **Advantage:** adding or removing columns does not require modifying Java classes. **Limitation:** consumers must know the actual runtime type of each value, and `getObject(i)` can return different Java types depending on SQL types and drivers. Moreover, duplicate column labels must be handled intentionally, since a `Map` cannot hold two values under the same key.

### 4.2. Fixed-type records: matching columns automatically by name

Metadata can locate column label positions and Java reflection can instantiate records. Here is a minimal example that intentionally **supports only** `long`, `Long`, `String`, `BigDecimal`, and `LocalDate`:

```java
import java.lang.reflect.Constructor;
import java.lang.reflect.RecordComponent;
import java.math.BigDecimal;
import java.sql.Date;
import java.sql.ResultSet;
import java.sql.ResultSetMetaData;
import java.sql.SQLException;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;

public final class RecordResultSetMapper<T> {
    private final Constructor<T> constructor;
    private final RecordComponent[] components;

    public RecordResultSetMapper(Class<T> targetType) {
        if (!targetType.isRecord()) {
            throw new IllegalArgumentException("Target type must be a record");
        }

        components = targetType.getRecordComponents();
        Class<?>[] types = Arrays.stream(components)
                .map(RecordComponent::getType)
                .toArray(Class<?>[]::new);
        try {
            constructor = targetType.getDeclaredConstructor(types);
        } catch (NoSuchMethodException e) {
            throw new IllegalArgumentException(
                    "Record constructor not found", e);
        }
    }

    public List<T> mapAll(ResultSet rs) throws SQLException {
        ResultSetMetaData meta = rs.getMetaData();
        Map<String, Integer> indexByLabel = new HashMap<>();

        // Prepare column mapping once for the ResultSet.
        for (int column = 1; column <= meta.getColumnCount(); column++) {
            String label = meta.getColumnLabel(column);
            if (label == null || label.isBlank()) {
                throw new SQLException("Invalid column label at position " + column);
            }

            String key = label.toLowerCase(Locale.ROOT);
            if (indexByLabel.putIfAbsent(key, column) != null) {
                throw new SQLException("Duplicate column label: " + label);
            }
        }

        int[] positions = new int[components.length];
        for (int i = 0; i < components.length; i++) {
            String key = components[i].getName().toLowerCase(Locale.ROOT);
            Integer column = indexByLabel.get(key);
            if (column == null) {
                throw new SQLException(
                        "Missing column for component: " + components[i].getName());
            }
            positions[i] = column;
        }

        List<T> result = new ArrayList<>();
        while (rs.next()) {
            Object[] arguments = new Object[components.length];
            for (int i = 0; i < components.length; i++) {
                arguments[i] = readValue(
                        rs, positions[i], components[i].getType());
            }
            try {
                result.add(constructor.newInstance(arguments));
            } catch (ReflectiveOperationException | IllegalArgumentException e) {
                throw new SQLException("Unable to instantiate record", e);
            }
        }
        return result;
    }

    private static Object readValue(
            ResultSet rs, int column, Class<?> targetType
    ) throws SQLException {
        if (targetType == long.class || targetType == Long.class) {
            long value = rs.getLong(column);
            if (rs.wasNull()) {
                if (targetType == long.class) {
                    throw new SQLException("Column at position " + column
                            + " is NULL but record requires long");
                }
                return null;
            }
            return value;
        }
        if (targetType == String.class) {
            return rs.getString(column);
        }
        if (targetType == BigDecimal.class) {
            return rs.getBigDecimal(column);
        }
        if (targetType == LocalDate.class) {
            Date date = rs.getDate(column);
            return date == null ? null : date.toLocalDate();
        }
        throw new SQLException(
                "Unsupported Java type: " + targetType.getName());
    }
}
```

In `findFrom` from the previous section, you can keep the SQL, `PreparedStatement` creation, and parameter binding intact, replacing the manual `while` loop with:

```java
try (ResultSet rs = statement.executeQuery()) {
    return new RecordResultSetMapper<>(CustomerRow.class).mapAll(rs);
}
```

Requirements for this to work:

1. The target record must have an accessible constructor, such as `public record CustomerRow(...)` in the example.
2. Each record component must have a matching column label; `id`, `name`, `balance`, and `joined` match the query's aliases. The example normalizes **case only**; it does not automatically convert `joined_on` to `joinedOn`.
3. Each Java type must have an implemented converter. Supporting `UUID`, `enum`, `Integer`, `Boolean`, `Timestamp`, or custom types requires extending `readValue` and `NULL` rules.
4. A record constructor may enforce invariants and throw exceptions; the example wraps such errors in `SQLException` so callers see that mapping failed.

This is a **learning-focused sample mapper**, lacking annotations/field renaming, mapper caching, flexible type conversion, nested relationship mapping, or full diagnostics. Metadata only describes SQL output; rules binding results to domain types must still be defined by the application.

## 5. Comparison across technical criteria

| Criterion | Manual mapping | Metadata-based mapping |
|---|---|---|
| **Code readability** | Every column, type, and conversion rule is explicit at the call site. | Query code is shorter; shared rules live inside the mapper and must be documented. |
| **Type safety** | Direct control over getters and constructors; type mismatches can still occur at runtime. | `Map<String,Object>` is weakly typed; record mappers have target types but conversion checks mostly happen at runtime. |
| **Column reordering** | Safe when reading by alias; fragile if relying on fixed indices. | Resolves positions via `getColumnLabel`, so order-independent. |
| **Adding/removing columns** | Usually requires updating the mapper when the object contract changes. | `Map` is flexible; record mappers still require all needed components. |
| **Custom rules** | Easy to express conversions, defaults, domain checks, and aggregate mapping. | Needs converters, field-name configs, annotations, or extra conventions. |
| **Runtime overhead** | Direct getters and constructors; minimal indirection. | Reads metadata, resolves columns, sometimes uses reflection and helper allocations; impact should be measured. |
| **Error detection** | Clearly catches wrong columns/types right at the specific mapping site. | Centralizes missing/duplicate alias checks; conversion errors typically surface at runtime. |
| **Scaling across many queries** | Similar mappings can duplicate code if not reused. | A shared mapper cuts boilerplate, at the cost of higher generic complexity. |

**Metadata is not always more flexible regarding contracts.** Mapping to a `Map` accepts varying column sets; mapping to a record still needs every column matching the record's components. Both approaches depend on real data and actual SQL contracts.

## 6. Evidence-based performance evaluation

A fair comparison examines three cost components:

1. **Query cost:** time spent by the database executing SQL, accessing storage, transferring data over the network, and loading data through the driver. This can dominate overall latency.
2. **Mapping setup cost:** reading `ResultSetMetaData`, building the label → index map, looking up the constructor, and validating columns. Perform this **once per `ResultSet`/query shape**, never per row.
3. **Per-row cost:** calling getters, converting types, instantiating objects, and invoking reflection or converters. With very large row counts, small per-row differences can add up.

The sample record mapper above builds the index table once before `while (rs.next())`; it still uses reflection to invoke the constructor on every row. On very hot paths, you can reuse initialized mappers, precompute column plans, or switch to a manual mapper if benchmarks prove it worthwhile. Never make claims like "X times faster" without measurements.

Reliable measurement practices:

- Use **the exact same query, driver, database, fetch size configuration, row count, and data types** for both approaches.
- Measure multiple runs after JVM warmup; compare latency, rows/second, memory allocation, and GC activity. To isolate mapper cost specifically, run controlled microbenchmarks such as JMH; also measure end-to-end against a real database.
- Test across multiple result sizes (e.g., 100, 10,000, 100,000 rows) including `NULL` values; never conclude from a single run.
- Both examples collect results into a `List`, so memory grows with row count. For large results, consider row-by-row processing, pagination, or controlled streaming; close `ResultSet` and connections upon completion.
- Distinguish mapper overhead from slow SQL queries, missing indexes, `N+1` queries, or suboptimal driver configuration. Switching mappers will not fix those issues.

## 7. Reliability, security, and maintainability

### 7.1. Error handling to catch contract violations early

A reliable mapper defines responses for each failure mode upfront:

| Situation | Recommended handling |
|---|---|
| Missing required alias | Throw an exception naming the component needing mapping. |
| Two columns sharing an alias | Catch duplicate labels when building the index map; never silently overwrite. |
| SQL `NULL` into `long` or `int` | Check `wasNull()` and either throw or switch the model to a nullable wrapper. |
| SQL `DECIMAL` for money | Prefer `BigDecimal`; avoid converting to `double` when decimal accuracy is required. |
| Unsupported Java type | Fail clearly and add a tested converter. |
| Alias renamed in SQL edit | Maintain stable aliases or update the mapper contract and corresponding tests. |
| Driver/SQL failure or lost connection | Let `SQLException` propagate to the error-handling layer or wrap preserving root cause. |

Never silently coerce invalid data to `null` or default values just to "get through reading": that masks data corruption.

### 7.2. SQL and metadata safety

`PreparedStatement` binds **values** safely into `?` placeholders; it cannot parameterize table names, column names, or arbitrary `ORDER BY` clauses. If users select columns for a dynamic report, validate allowed column names or aliases against an allowlist before building SQL. Metadata reflects queried results; it does not enforce data access permissions or ensure a column is non-sensitive. Likewise, restrict the Java types and classes a reflective mapper is permitted to instantiate.

When reporting errors, log the query name or relevant alias and failure reason; avoid putting sensitive row values into logs. Transaction flow (`commit`, `rollback`, `autoCommit`) and connection lifecycles remain the responsibility of the JDBC caller layer, regardless of mapping strategy.

### 7.3. Appropriate testing

Create a small test dataset in a database compatible with your driver, and verify at least:

1. A complete row and multiple rows in exact query order.
2. `balance` or `joined` set to `NULL`; `id` required to be non-`NULL`.
3. Reordering columns in `SELECT` while keeping aliases intact: both alias-based mappers must produce identical results.
4. Renaming an alias, omitting a required column, or introducing two identical aliases: the metadata mapper must fail clearly.
5. Testing `DECIMAL` values with fractional digits and boundary dates to catch precision loss or conversion skew.
6. Comparing records produced by the manual mapper and the metadata mapper on the same SQL query and dataset.

Integration testing against the real driver is critical because drivers vary in how they report labels, support `getObject(..., Class)`, and map SQL types.

## 8. Choosing an approach in a project

**Prefer manual mapping when** queries and data models are stable, custom business conversions are required, data flow needs high traceability, or measured performance targets demand it. Put mapping in a dedicated function, use aliases instead of fixed indices, and reuse across compatible queries.

**Prefer metadata mapping when** building reports with dynamic projections, generic data viewers, or many records adhering to a simple mapping convention. For dynamic reports, `Map<String,Object>` or a tabular structure usually fits better than fixed records; for schema-fixed records, use a mapper with converters and contract validation.

**Combine both approaches when** most fields map by convention yet a few require custom converters (such as status codes to enums, or timestamps to domain time types). Metadata can locate columns and handle common fields while specialized mappers handle exceptions. Avoid building an overly generic reflective mapper merely to replace a few lines of clear getters.

### Self-evaluation scenario

An application has two requirements:

- `GET /customers` API always returns `id`, `name`, `balance`, and `joined` with stable data rules.
- A reporting page lets users pick from dozens of authorized columns, sort, and export CSV.

For the API, a manual mapper or a type-checked record mapper is reasonable; choose based on maintainability and real measurements. For the report, use an allowlist to construct SQL and metadata to read the actually selected columns, then export using result labels and column order. This avoids creating a Java class for every possible column combination.

## 9. Takeaways

- Manual mapping offers clarity and tight type control; metadata handles varying result structures via shared rules.
- `ResultSetMetaData.getColumnLabel` is usually the key to pairing SQL columns with Java properties; metadata never infers domain rules automatically.
- Always handle `NULL`, duplicate/missing aliases, unsupported types, and `ResultSet` lifecycles.
- Read metadata and build the column plan once, then measure performance under representative conditions before optimizing.
- The best choice is the one that makes the data contract clear, is easy to test, and stays flexible enough for real change requirements.
