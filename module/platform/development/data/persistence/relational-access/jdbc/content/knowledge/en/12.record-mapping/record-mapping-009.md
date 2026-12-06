# Detecting Mismatches Between Java Models and Query Schemas in JDBC

## 1. Why can record mapping fail even when the SQL runs cleanly?

In JDBC, a `SELECT` statement returns a `ResultSet`, and a Java application converts each row into an object, DTO, or `record`. This conversion step is commonly called **record mapping**. A syntactically valid query can still return data that no longer matches the structure the mapper expects: renamed aliases, added or removed columns, changed value types, `NULL`s introduced by a `LEFT JOIN`, or altered aggregate semantics.

For example, a mapper used to read `rs.getLong("user_id")`. After a query edit, the column is aliased as `id`; the query executes normally, yet reading `user_id` may throw a `SQLException`. More dangerously, if columns are read by **position** and column order changes, the application can silently swap two values of the same type without immediate failure.

Distinguish three contract layers:

| Layer | Description | Example |
| --- | --- | --- |
| Table schema | Columns, types, and constraints declared in the database. | `app_users.id BIGINT NOT NULL`, `display_name VARCHAR(120)`. |
| Result-set schema | Actual columns returned by **a specific `SELECT`**, including aliases and expressions. | `user_id`, `display_name`, `created_on`, `order_count`. |
| Java model | Property names, data types, and required/`null` rules. | `record UserOverview(long userId, String displayName, LocalDate createdOn, long orderCount)`. |

For a typical `ResultSet` mapper, **the result-set schema** is the direct contract. `DatabaseMetaData` describes physical tables, but it does not replace checking `SELECT` columns when queries use aliases, `JOIN`s, functions, `CAST`, `GROUP BY`, or `CASE`.

```mermaid
flowchart LR
    A[DB columns and constraints] --> B[SELECT, JOIN, CAST, alias]
    B --> C[ResultSet and ResultSetMetaData]
    C --> D[Validate mapping contract]
    D --> E[Read each row]
    E --> F[Java record / DTO]
    D --> G{Mismatch?}
    G -- Yes --> H[Fail clearly before mapping]
```

## 2. Mismatches to detect

| Category | Scenario | Risk |
| --- | --- | --- |
| Missing column | `user_id` is no longer in `SELECT` | Error reading column label or missing value. |
| Extra column | Query adds `email` or uses `SELECT *` | Mapper may ignore the change or read wrong positions. |
| Duplicate label | `u.id AS id`, `o.id AS id` | `getXXX("id")` becomes ambiguous, depending on how the driver resolves duplicate labels. |
| Renamed alias / casing change | `display_name` becomes `full_name` | Does not match contract field name. |
| Reordered columns | Two `BIGINT` columns swap places | Index-based mapper can misassign values while staying type-valid. |
| Changed SQL type | `BIGINT` to `VARCHAR`, `DATE` to `TIMESTAMP` | Type conversion error, bad data, or precision loss. |
| Unexpected `NULL` | Column from right side of `LEFT JOIN` has no matching row | `getLong()` returns `0` on SQL `NULL` if `wasNull()` is not checked. |
| Wrong range | `COUNT(*)` mapped to `int`; `DECIMAL` total to `double` | Overflow, rounding, or precision loss. |
| Semantic drift | `COUNT(o.id)` changed to `COUNT(*)` in `LEFT JOIN` | Column type stays valid yet order count can be wrong. |

The last two categories show that metadata checks are **necessary but not sufficient**: metadata catches *shape* and *type* mismatches, while *business semantics* still require tests and explicit SQL rules.

## 3. Example: establishing a query contract

Suppose a PostgreSQL system has two tables:

```sql
CREATE TABLE app_users (
    id BIGINT PRIMARY KEY,
    display_name VARCHAR(120) NOT NULL,
    created_on DATE NOT NULL
);

CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES app_users(id)
);
```

The application wants a list of users and their total order count, including users with zero orders:

```sql
SELECT
    u.id AS user_id,
    u.display_name AS display_name,
    u.created_on AS created_on,
    COUNT(o.id) AS order_count
FROM app_users AS u
LEFT JOIN orders AS o ON o.user_id = u.id
GROUP BY u.id, u.display_name, u.created_on
ORDER BY u.id;
```

`LEFT JOIN` ensures users without orders still appear; `COUNT(o.id)` returns `0` when no matching `orders` rows exist. In PostgreSQL, `COUNT` returns `BIGINT`. Based on this query, the application establishes the following contract:

| Result column label | Expected SQL type (PostgreSQL/JDBC) | Java type | Allows `NULL`? |
| --- | --- | --- | --- |
| `user_id` | `BIGINT` (`Types.BIGINT`) | `long` | No |
| `display_name` | `VARCHAR` (`Types.VARCHAR`) | `String` | No |
| `created_on` | `DATE` (`Types.DATE`) | `LocalDate` | No |
| `order_count` | `BIGINT` (`Types.BIGINT`) | `long` | No |

Example using Java 17+ with `record`:

```java
import java.time.LocalDate;

public record UserOverview(
    long userId,
    String displayName,
    LocalDate createdOn,
    long orderCount
) {}
```

Java field names can use `camelCase` while SQL labels use `snake_case`. This is an **application-defined mapping convention**, not an automatic JDBC rule; `ResultSet` does not populate a `record` automatically.

## 4. `ResultSetMetaData`: observing exact returned columns

After `executeQuery()`, call `resultSet.getMetaData()` to inspect the query result description, typically before calling `next()`:

```java
import java.sql.ResultSetMetaData;

ResultSetMetaData metadata = resultSet.getMetaData();
for (int column = 1; column <= metadata.getColumnCount(); column++) {
    System.out.printf(
        "index=%d, label=%s, name=%s, sqlType=%d (%s), javaClass=%s, nullable=%d%n",
        column,
        metadata.getColumnLabel(column),
        metadata.getColumnName(column),
        metadata.getColumnType(column),
        metadata.getColumnTypeName(column),
        metadata.getColumnClassName(column),
        metadata.isNullable(column)
    );
}
```

Important methods:

| Method | What to know |
| --- | --- |
| `getColumnCount()` | Actual column count in the result; JDBC column indices are **1-based**. |
| `getColumnLabel(i)` | **Display/lookup label**, usually the `AS` alias; suitable for checking against the mapping contract. |
| `getColumnName(i)` | Column name reported by the driver; for expressions/aliases, it need not equal the label. |
| `getColumnType(i)` | SQL type code from `java.sql.Types`, useful for structured type checks. |
| `getColumnTypeName(i)` | Database/driver-specific type name, helpful for diagnostics. |
| `getColumnClassName(i)` | Java class name the driver intends for `getObject(i)`; not every getter is forced to return this exact class. |
| `isNullable(i)` | `columnNoNulls`, `columnNullable`, or `columnNullableUnknown`; never treat `Unknown` as guaranteed non-null. |
| `getPrecision(i)`, `getScale(i)` | Precision/scale info where applicable; reporting may depend on expressions and drivers. |

For columns derived from expressions, aggregates, and `JOIN`s, metadata may not fully determine nullability or precision/scale. Verify your driver's rules and **always validate actual `NULL` values** at read time. When inspecting table schemas, `DatabaseMetaData#getColumns()` provides table structure info, yet it does not fully reflect the output of arbitrary `SELECT` queries.

## 5. Complete example: detecting drift before reading rows

A controllable pattern is: execute the query, **validate metadata against a fixed contract**, and only then map rows. The following example performs strict checks for the PostgreSQL query from section 3:

- Exactly four column labels; missing, extra, or duplicate labels are caught.
- SQL type must belong to the allowed set, regardless of query column order.
- Required Java fields must receive non-`NULL` values.
- For integers, check `wasNull()` immediately after primitive getters.

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.Date;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.ResultSetMetaData;
import java.sql.SQLException;
import java.sql.Types;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;

public final class UserOverviewRepository {
    private final DataSource dataSource;

    public UserOverviewRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public record UserOverview(
        long userId, String displayName, LocalDate createdOn, long orderCount
    ) {}

    private static final String SQL =
        "SELECT u.id AS user_id, " +
        "u.display_name AS display_name, " +
        "u.created_on AS created_on, " +
        "COUNT(o.id) AS order_count " +
        "FROM app_users u " +
        "LEFT JOIN orders o ON o.user_id = u.id " +
        "GROUP BY u.id, u.display_name, u.created_on " +
        "ORDER BY u.id";

    // Contract for query results on PostgreSQL.
    private static final Map<String, Set<Integer>> EXPECTED_TYPES = Map.of(
        "user_id", Set.of(Types.BIGINT),
        "display_name", Set.of(Types.VARCHAR),
        "created_on", Set.of(Types.DATE),
        "order_count", Set.of(Types.BIGINT)
    );

    public List<UserOverview> findAll() throws SQLException {
        List<UserOverview> result = new ArrayList<>();
        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(SQL);
             ResultSet rows = statement.executeQuery()) {

            // Validate once for the entire ResultSet schema.
            Map<String, Integer> indexes = validateColumns(rows.getMetaData());

            while (rows.next()) {
                long id = rows.getLong(indexes.get("user_id"));
                if (rows.wasNull()) {
                    throw new SQLException("user_id is NULL");
                }

                String name = rows.getString(indexes.get("display_name"));
                if (name == null) {
                    throw new SQLException("display_name is NULL");
                }

                Date sqlDate = rows.getDate(indexes.get("created_on"));
                if (sqlDate == null) {
                    throw new SQLException("created_on is NULL");
                }

                long count = rows.getLong(indexes.get("order_count"));
                if (rows.wasNull()) {
                    throw new SQLException("order_count is NULL");
                }

                result.add(new UserOverview(id, name,
                    sqlDate.toLocalDate(), count));
            }
        }
        return result;
    }

    private static Map<String, Integer> validateColumns(
            ResultSetMetaData metadata) throws SQLException {
        Map<String, Integer> indexes = new HashMap<>();

        for (int column = 1; column <= metadata.getColumnCount(); column++) {
            String rawLabel = metadata.getColumnLabel(column);
            if (rawLabel == null || rawLabel.isBlank()) {
                throw new SQLException("Column " + column + " has no valid label");
            }

            // This contract intentionally matches labels case-insensitively.
            String label = rawLabel.toLowerCase(Locale.ROOT);
            Set<Integer> allowedTypes = EXPECTED_TYPES.get(label);
            if (allowedTypes == null) {
                throw new SQLException("Unexpected column outside contract: " + rawLabel);
            }
            if (indexes.putIfAbsent(label, column) != null) {
                throw new SQLException("Duplicate column label: " + rawLabel);
            }

            int actualType = metadata.getColumnType(column);
            if (!allowedTypes.contains(actualType)) {
                throw new SQLException(
                    "Column " + rawLabel + " has SQL type " +
                    metadata.getColumnTypeName(column) + " (" + actualType +
                    "), expected: " + allowedTypes
                );
            }
        }

        Set<String> missing = new HashSet<>(EXPECTED_TYPES.keySet());
        missing.removeAll(indexes.keySet());
        if (!missing.isEmpty()) {
            throw new SQLException("Query missing columns: " + missing);
        }
        return indexes;
    }
}
```

**Note on strictness policy:** This example intentionally rejects any column outside the contract and any SQL type not in the declared set. On another database or driver, the same data might be reported under a different type code; in that case, update the accepted type set **based on verified compatibility** rather than relaxing it to accept everything. If an application permits additive columns that do not affect the mapper, you can relax the *extra column* rule while still catching missing, duplicate, and wrong-type columns.

`validateColumns()` is called **once per `ResultSet`**, since column layout is shared across all rows. In this example, reordering columns does not break mapping: column indices are resolved from validated labels. That is the benefit of storing a *label → index* lookup table after validation.

## 6. Detecting `NULL` and type conversion errors at read time

Metadata expresses expectations and partial column traits, yet actual values must be handled according to Java types:

```java
long quantity = rows.getLong("quantity");
if (rows.wasNull()) {
    throw new SQLException("quantity must not be NULL in the Java model");
}
```

Primitive getters like `getInt()`, `getLong()`, and `getBoolean()` return their respective default values when SQL returns `NULL`; call `wasNull()` **immediately after the getter** to avoid mistaking `0` or `false` for real data. For `String`, `BigDecimal`, `Date`, or objects, getters generally return `null` if the column is SQL `NULL`.

If the Java model **allows missing** quantity, use `Long` instead of `long` and read with a check:

```java
long raw = rows.getLong("quantity");
Long quantity = rows.wasNull() ? null : raw;
```

Several mismatches between Java models and SQL types require explicit handling:

| SQL type / expression | Recommended Java type | Checkpoints |
| --- | --- | --- |
| `BIGINT`, `COUNT(...)` (PostgreSQL) | `long` or `Long` | Avoid `int` if values can exceed `Integer.MAX_VALUE`. |
| `NUMERIC(p,s)` / `DECIMAL(p,s)` | `BigDecimal` | Preserve financial accuracy; check `precision`/`scale` per business rules. |
| `DATE` | `LocalDate` | Stores calendar date without time; use a driver-supported getter (`getDate().toLocalDate()` or `getObject(..., LocalDate.class)`). |
| `TIMESTAMP` | `LocalDateTime` when timezone-less | Do not assume `TIMESTAMP` represents a UTC instant. |
| `TIMESTAMP WITH TIME ZONE` | `OffsetDateTime` or fitting time model | Verify how the driver/DBMS normalizes offsets. |
| `VARCHAR`, `CHAR` | `String` | Understand space-padding, charset, and length rules. |

JDBC allows some cross-type conversions via `getXXX()` or `getObject()`, though support and conversion rules vary across drivers. Never use the mere *success* of `getString()` on a numeric column as proof that the Java model matches: implicit conversion can alter representation or mask drift.

## 7. Aliases, column names, and error-prone mapping cases

### 7.1. Prefer explicit column lists and aliases

```sql
-- Risky when tables evolve or when JOIN creates colliding column names:
SELECT *
FROM app_users AS u
JOIN orders AS o ON o.user_id = u.id;

-- Select only columns required by the Java model with explicit aliases:
SELECT u.id AS user_id, o.id AS order_id
FROM app_users AS u
JOIN orders AS o ON o.user_id = u.id;
```

When multiple tables share `id`, repeating the label `id` makes `getLong("id")` ambiguous and prone to reading the wrong ID. Distinct aliases eliminate ambiguity and make changes clearly observable.

### 7.2. Distinguishing `getColumnLabel()` from `getColumnName()`

In `SELECT u.id AS user_id`, the label is typically `user_id` while the underlying column name may be `id`. When queries use expressions, `getColumnName()` returns driver-dependent info. Therefore, when mapping by alias, inspect **`getColumnLabel()`** and do not assume the source column name matches the Java field name.

### 7.3. Case-sensitivity rules are an intentional choice

The validator in section 5 normalizes labels with `toLowerCase(Locale.ROOT)`, letting `USER_ID` and `user_id` match the same label. This rule also intentionally **treats two labels differing only in case as duplicates**. If a system uses case-sensitive quoted identifiers, adjust comparison rules accordingly and test on the actual DBMS.

## 8. Limitations of metadata checks

Not every mismatch can be caught from column lists alone:

1. **Semantic change with identical type:** `COUNT(*)` in a `LEFT JOIN` counts unmatched rows, whereas `COUNT(o.id)` skips rows where `o.id` is `NULL`. Both can return `BIGINT`.
2. **`NULL` produced by SQL:** a table's `NOT NULL` constraint does not guarantee that expressions or columns on the outer side of a `LEFT JOIN` can never be `NULL`.
3. **Computed expressions:** `SUM(amount)` can return `NULL` when zero rows match; result types may be widened relative to source column types.
4. **Dates and timezones:** a SQL type code alone cannot specify all of an application's time-interpretation rules.
5. **Technical type compatibility:** a driver may convert types without failing yet lose precision or apply a different representation convention.
6. **Nullability in metadata:** `isNullable()` can return `columnNullableUnknown`; never rely on it as the sole guard against nulls.

Therefore, combine **metadata validation + read-time value checks + business tests**, especially for aggregates, `JOIN`s, `CASE`, `CAST`, and nested queries.

## 9. Workflow for catching schema drift when systems change

A SQL edit, table migration, or driver upgrade can alter the mapping contract. A sound practice is:

1. **Establish the query contract:** list of aliases, accepted SQL types, expected nullability, and meaning of each column.
2. **Execute the real SQL** against the exact JDBC driver and DBMS in a test environment; read `ResultSetMetaData` before mapping.
3. **Compare against the contract:** catch missing, extra, or duplicate labels and SQL type changes. Log labels and SQL type codes for diagnostics without logging sensitive row data.
4. **Test boundary data:** zero orders, multiple orders, nullable values, large numbers, Unicode text, and multi-row results.
5. **Re-run after migrations or driver upgrades:** a SQL type may be reported differently or an expression may yield different results; update the contract when changes are intentional.
6. **Fail explicitly:** throw `SQLException`/contextual mapping exceptions so the caller can decide to retry, roll back, or halt processing. Never silently turn `NULL` into `0` or truncate values just to "keep going".

| Test mutation | Expected outcome from section 5 validator |
| --- | --- |
| Remove `AS user_id`, returning `id` | Reports unexpected column and/or missing `user_id`. |
| Rename `display_name` to `nickname` | Reports missing declared column. |
| Add `u.id AS extra_id` | Reports unexpected column outside contract. |
| Alias another column `AS user_id` | Reports duplicate label. |
| `CAST(u.id AS VARCHAR)` | Reports wrong SQL type for `user_id`. |
| Reorder the four columns while keeping labels and types | Still maps accurately via label-based index lookup. |
| Return `NULL` for a required Java field | Fails while reading the row value. |
| Change `COUNT(o.id)` to `COUNT(*)` | **May pass metadata checks**; business tests must catch the wrong count. |

This example fits **strict** mapping for a fixed query. For dynamic queries or modules supporting multiple DBMSs, you can extract the contract table into per-query/driver configuration. Still, do not drop required checks simply because environments report metadata slightly differently.

## 10. Takeaways

In JDBC, the boundary determining record mapping correctness lies between **the actual `ResultSet`** and **the Java model**. Explicitly define aliases, column counts, and types; use `ResultSetMetaData` to catch query-result drift; read values with matching getters; validate `NULL` when mapping to required fields; and test cases where SQL types remain valid while semantics have shifted. This approach turns schema mismatches into clear, informative errors instead of letting corrupt data silently enter the application.
