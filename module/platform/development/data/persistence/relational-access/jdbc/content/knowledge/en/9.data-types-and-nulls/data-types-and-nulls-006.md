# Handling Boolean Values and Representations Supported by JDBC Drivers

## 1. Why aren't booleans in SQL as simple as Java's `boolean`?

**JDBC (Java Database Connectivity)** is the standard API enabling Java to access relational databases. When reading or writing a field representing an on/off flag, applications often want to use `boolean` or `Boolean`. On the database side, however, that value might be stored using `BOOLEAN`, `BIT`, numbers `0/1`, or strings `Y/N`, depending on the DBMS, version, schema, and JDBC driver.

A more important issue than type-name differences is that **SQL can represent `NULL`**, whereas Java's primitive `boolean` only has `true` or `false`. Ignoring `NULL` when reading a `ResultSet` can cause the application to misinterpret “undetermined” as “no”.

For example, a table tracking notification consent has three states:

| Database value | Business meaning | Appropriate Java value |
|---|---|---|
| `TRUE` | User has consented | `Boolean.TRUE` |
| `FALSE` | User has declined | `Boolean.FALSE` |
| `NULL` | No choice made yet or unconfirmed | `null` |

If a field is only permitted to have two states, the schema can enforce `NOT NULL` and specify a valid default. If the business logic genuinely has three states, using a nullable `Boolean` or a three-state enum conveys the meaning better.

This lesson in the **Data Types and NULLs** chapter focuses on four questions: how databases store booleans; which types JDBC drivers return; how to read/write without losing `NULL` state; and how to design code clearly across different drivers.

## 2. Two states in Java, three states in SQL

### 2.1. `boolean` and `Boolean`

~~~java
boolean enabled = false; // Only true or false.

Boolean accepted = Boolean.TRUE;
Boolean rejected = Boolean.FALSE;
Boolean unanswered = null;
~~~

`boolean` is a primitive: it cannot hold `null`. `Boolean` is a reference type: it can hold `true`, `false`, or `null`.

This leads to a type-selection rule:

- Column guaranteed `NOT NULL` with two-state semantics: can map to `boolean`.
- Column allowing SQL `NULL`: use `Boolean`, an enum, or an explicit state-representing type.
- If `NULL` is invalid per business rules even though the database allows it, validate and report a data error instead of silently turning `NULL` into `false`.

Unsafe example:

~~~java
Boolean consent = null;
if (consent) { // Throws NullPointerException due to auto-unboxing.
    sendNotification();
}
~~~

When you only want to act on `true`:

~~~java
if (Boolean.TRUE.equals(consent)) {
    sendNotification();
}
~~~

This expression does not throw `NullPointerException`, though you still must decide separate behavior for `NULL` if business rules distinguish “not yet answered” from “declined”.

### 2.2. SQL's three-valued logic

In SQL, a boolean expression can evaluate to `TRUE`, `FALSE`, or `UNKNOWN`; conditions involving `NULL` typically yield `UNKNOWN`.

| `active` | `active = TRUE` | `NOT (active = TRUE)` |
|---|---|---|
| `TRUE` | TRUE | FALSE |
| `FALSE` | FALSE | TRUE |
| `NULL` | UNKNOWN | UNKNOWN |

In a `WHERE` clause, only rows whose condition evaluates to **TRUE** are retained; both `FALSE` and `UNKNOWN` are excluded.

Example on a database supporting SQL `BOOLEAN`:

~~~sql
SELECT id FROM accounts WHERE active = TRUE;
SELECT id FROM accounts WHERE active = FALSE;
SELECT id FROM accounts WHERE active IS NULL;
~~~

To find rows with `NULL`, you must use `IS NULL`, not `active = NULL`. Boolean literal/predicate syntax and `BOOLEAN` support vary across DBMSs; this illustration assumes the database supports a SQL boolean type.

**Business consequence:** “not enabled” might be defined as only `FALSE`, or as both `FALSE` and `NULL`. These two interpretations are not the same; clarify requirements before writing SQL or Java code.

## 3. Ways boolean flags are stored in databases

There is no single representation used identically by every database and JDBC driver:

| System / schema type | Common representation | What to verify with JDBC |
|---|---|---|
| PostgreSQL | `BOOLEAN` with `TRUE`/`FALSE`/`NULL` | Driver supports reading `getBoolean` and binding boolean for the corresponding column |
| MySQL | `BOOLEAN`/`BOOL` as an alias for `TINYINT(1)` | Check data values, metadata, and Connector/J conversion settings |
| Microsoft SQL Server | `BIT` accepting 0, 1, or `NULL` | Distinguish SQL Server's `BIT` type from bitstrings in other DBMSs |
| Oracle Database prior to SQL `BOOLEAN` support (pre-23c) | Often uses `NUMBER(1)`, `CHAR(1)`, or similar conventions | Requires 0/1 or Y/N mapping per schema; do not assume every driver accepts `setBoolean` |
| Newer Oracle Database versions with SQL `BOOLEAN` | Has a SQL boolean type, depending on version and driver | Check SQL features, JDBC driver version, and conversion support |
| SQLite | Commonly uses 0/1 numbers by convention; no standalone BOOLEAN storage class like PostgreSQL | Check column, actual data, and driver; non-0/1 values may need rejection |
| Legacy systems or custom schemas | `CHAR(1)` storing `Y/N`, `T/F`, `1/0`; `SMALLINT/INTEGER` numbers | Use explicit decoding rules and validate invalid data |

This table describes **common cases**, not a conversion list every driver is required to implement. Both the database version and driver configuration can affect the JDBC type reported via metadata or the object type returned by `getObject`.

Additional note: `BIT` can carry different meanings across DBMSs. For instance, `BIT` in SQL Server is commonly used as a logical flag, whereas PostgreSQL has a `bit string` type distinct from `boolean`. Therefore, **do not infer meaning solely from type names** when migrating a schema to another database.

### 3.1. Choosing schema based on business semantics

For a database supporting SQL `BOOLEAN`, for example:

~~~sql
CREATE TABLE accounts (
    id      BIGINT PRIMARY KEY,
    active  BOOLEAN
);
~~~

Here, `active` can be `NULL`. If every account must have a defined status:

~~~sql
CREATE TABLE accounts (
    id      BIGINT PRIMARY KEY,
    active  BOOLEAN NOT NULL
);
~~~

If using MySQL and needing to ensure the flag only accepts 0/1, remember that `BOOLEAN` there is an alias for `TINYINT(1)` and can store other numbers per numeric rules; add an **appropriate check constraint and input validation** according to the database version. Similarly, an `INTEGER` column storing a flag should have a domain constraint and handle invalid legacy data.

## 4. Reading boolean columns properly with `getBoolean` and `wasNull`

`ResultSet.getBoolean(...)` returns primitive `boolean`. Per the JDBC contract, when the SQL column is `NULL`, this getter returns `false`. Thus **calling `getBoolean` alone is insufficient** when you need to preserve three states.

### 4.1. Minimal example

~~~java
boolean raw = rs.getBoolean("active");
boolean sqlNull = rs.wasNull(); // Must be checked right after the corresponding getter.
Boolean active = sqlNull ? null : raw;
~~~

Results:

| SQL `active` | `getBoolean("active")` | `wasNull()` | `active` |
|---|---|---|---|
| TRUE | true | false | `Boolean.TRUE` |
| FALSE | false | false | `Boolean.FALSE` |
| NULL | false | true | `null` |

`wasNull()` reflects **the most recently read column value**. Do not read another column before checking it:

~~~java
boolean active = rs.getBoolean("active");
String label = rs.getString("label");
boolean wasActiveNull = rs.wasNull(); // WRONG intent: checks "label".
~~~

Correctly written:

~~~java
boolean active = rs.getBoolean("active");
boolean wasActiveNull = rs.wasNull();
String label = rs.getString("label");
~~~

If the schema guarantees `active NOT NULL`, you can use a primitive and optionally verify unexpected data:

~~~java
boolean active = rs.getBoolean("active");
if (rs.wasNull()) {
    throw new java.sql.SQLException("active data was unexpectedly NULL");
}
~~~

### 4.2. Complete repository example

Example using an `accounts(id, active)` table with a SQL boolean `active` column, a configured `javax.sql.DataSource`, and a compatible JDBC driver:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Optional;
import javax.sql.DataSource;

record AccountStatus(long id, Boolean active) {}

public final class AccountStatusRepository {
    private final DataSource dataSource;

    public AccountStatusRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public Optional<AccountStatus> findById(long accountId)
            throws SQLException {
        String sql = "SELECT id, active FROM accounts WHERE id = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, accountId);

            try (ResultSet rs = statement.executeQuery()) {
                if (!rs.next()) {
                    return Optional.empty(); // Record does not exist.
                }

                long id = rs.getLong("id");
                boolean raw = rs.getBoolean("active");
                boolean activeIsNull = rs.wasNull();
                return Optional.of(
                        new AccountStatus(id, activeIsNull ? null : raw));
            }
        }
    }
}
~~~

The example uses Java 17+ for `record`. You must distinguish **no row found** (method returns `Optional.empty()`) from **row with `active = NULL`** (returns an `AccountStatus` whose `active` component is `null`). These are two different business states.

All `ResultSet` reads happen before closing `ResultSet`, `PreparedStatement`, and `Connection`. Once mapped into `AccountStatus`, the Java object can be used after the connection is returned to the pool.

## 5. Should `getObject(..., Boolean.class)` be used?

JDBC supports a typed getter overload:

~~~java
Boolean active = rs.getObject("active", Boolean.class);
~~~

This can be a clean way to read boolean columns when supported by the driver: if SQL `NULL`, the method returns `null` per the typed `getObject` contract; if non-`NULL` and convertible, it returns a `Boolean`.

However, **conversion capability and target-type support depend on the driver and actual SQL type**. Do not assume `getObject(..., Boolean.class)` will always convert `CHAR('Y')` or `NUMBER(1)` to `Boolean`. The driver may throw `SQLException` if the conversion is unsupported.

A practical guideline:

1. For boolean/bit columns confirmed to be supported by the driver, `getBoolean` + `wasNull` is explicit and widely used.
2. Use typed `getObject(..., Boolean.class)` if you have verified the driver contract and want a nullable `Boolean` directly.
3. For legacy `0/1` or `Y/N` columns, map according to the **defined data convention** and reject invalid values rather than relying on implicit conversion.

The untyped overload — `rs.getObject("active")` — may return objects of different classes depending on the driver and configuration. Do not blindly cast the result to `Boolean`.

## 6. Reading numeric `0/1` flags

Many legacy schemas use `SMALLINT`, `INTEGER`, `NUMBER(1)`, or `TINYINT` to store:

- `1`: true/enabled/agreed.
- `0`: false/disabled/declined.
- `NULL`: undetermined, if allowed by the column.

In this case, the application should **check strictly for 0 and 1**, rather than assuming “any non-zero number is true” if business schema rules allow only two values.

~~~java
import java.sql.ResultSet;
import java.sql.SQLException;

public final class NumericFlagMapper {
    public static Boolean readFlag(ResultSet rs, String columnLabel)
            throws SQLException {
        int value = rs.getInt(columnLabel);
        if (rs.wasNull()) {
            return null;
        }

        return switch (value) {
            case 0 -> Boolean.FALSE;
            case 1 -> Boolean.TRUE;
            default -> throw new SQLException(
                    "Invalid flag value in column " + columnLabel
                            + ": " + value);
        };
    }
}
~~~

This snippet is for **integer columns with a 0/1 domain**; the example uses modern Java 17+ `switch` syntax. For `DECIMAL` columns that could contain fractional parts, use an appropriate getter like `getBigDecimal` so `1.5` is not accidentally truncated to an integer before validation. Also distinguish actual values from driver conversion errors.

Example:

~~~sql
SELECT id, enabled_flag
FROM legacy_accounts
WHERE id = ?;
~~~

~~~java
Boolean enabled = NumericFlagMapper.readFlag(rs, "enabled_flag");
~~~

If the column holds `2` or `-1`, the method throws `SQLException` so operators notice bad data instead of silently interpreting it as `true`.

### A specific note about MySQL

MySQL treats `BOOLEAN`/`BOOL` as an alias for `TINYINT(1)`. Whether the driver presents `TINYINT(1)` as JDBC type `BIT`/`BOOLEAN` or `TINYINT` can depend on Connector/J settings and versions. If a schema genuinely uses `TINYINT(1)` to store a **count** or non-flag value, forcing every such column to `Boolean` is semantically wrong.

Therefore, inspect **the schema, data, and driver configuration** before choosing getters and Java types. SQL values `0/1` do not by themselves establish a business contract without constraints or input validation.

## 7. Reading string `Y/N` or `T/F` flags

Some systems store status via `CHAR(1)` or `VARCHAR` instead of SQL boolean:

~~~sql
-- Illustrating a legacy column:
-- newsletter_flag CHAR(1) allowing 'Y', 'N', NULL
SELECT id, newsletter_flag
FROM users
WHERE id = ?;
~~~

In this case, use `getString` and map explicitly:

~~~java
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Locale;

public final class YesNoFlagMapper {
    public static Boolean readFlag(ResultSet rs, String columnLabel)
            throws SQLException {
        String raw = rs.getString(columnLabel);
        if (raw == null) {
            return null;
        }

        return switch (raw.trim().toUpperCase(Locale.ROOT)) {
            case "Y" -> Boolean.TRUE;
            case "N" -> Boolean.FALSE;
            default -> throw new SQLException(
                    "Invalid Y/N flag in column " + columnLabel);
        };
    }
}
~~~

`trim()` handles trailing padding spaces common in `CHAR`; `Locale.ROOT` keeps case conversion independent of the JVM host locale. However, the application should not arbitrarily accept `YES`, `T`, or `1` if the official schema specifies only `Y` and `N`.

If a system uses `T/F`, define a dedicated mapper or parameterize the **accepted value set**. An overly permissive “guess boolean” helper can mask dirty data or alter business semantics.

**Do not rely implicitly on `getBoolean("newsletter_flag")`:** drivers may not support converting `Y/N` to boolean or may follow different rules. For character flags, explicit mapping is more database-portable and easier to test.

## 8. Writing booleans with `PreparedStatement`

### 8.1. SQL boolean/bit columns

When the database/driver supports an appropriate boolean type, use `setBoolean` to bind a primitive value:

~~~java
String sql = "UPDATE accounts SET active = ? WHERE id = ?";

try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setBoolean(1, true);
    statement.setLong(2, accountId);
    int affected = statement.executeUpdate();
}
~~~

The example above sits inside a method with `dataSource`, `accountId`, and `SQLException` handling. JDBC parameters are numbered starting from **1**. The driver is responsible for converting the Java value to the representation fitting the target column if supported.

To write a nullable value, do not call `setBoolean` with a `Boolean` variable that is `null`: Java will **auto-unbox** it and throw `NullPointerException`. Instead:

~~~java
import java.sql.Types;

Boolean newStatus = null; // Example: status unknown.

if (newStatus == null) {
    statement.setNull(1, Types.BOOLEAN);
} else {
    statement.setBoolean(1, newStatus);
}
~~~

`setNull(index, sqlType)` requires the parameter's SQL type. For columns actually reported by the driver as `BIT` rather than `BOOLEAN`, or databases using a custom type, you may need `Types.BIT` or a driver-compatible binding mechanism. When SQL null types vary across systems, inspect the schema and driver documentation; do not assume `Types.BOOLEAN` works for all numeric/character columns.

You may encounter patterns like `setObject(index, nullableBoolean, Types.BOOLEAN)` or typed overloads of `setObject`. These must be evaluated against driver capabilities, especially when the value is `null` and the target SQL type is ambiguous. Branched `setNull` and `setBoolean` makes intent clearer.

### 8.2. Legacy numeric and string columns

For integer columns using the 0/1 convention:

~~~java
if (flag == null) {
    statement.setNull(1, java.sql.Types.INTEGER);
} else {
    statement.setInt(1, flag ? 1 : 0);
}
~~~

For `CHAR(1)` columns storing `Y/N`:

~~~java
if (flag == null) {
    statement.setNull(1, java.sql.Types.CHAR);
} else {
    statement.setString(1, flag ? "Y" : "N");
}
~~~

In both examples, `flag` is a nullable `Boolean` in scope, and `statement` is a valid `PreparedStatement`. Use `Types.SMALLINT`, `Types.TINYINT`, `Types.NUMERIC`, or `Types.VARCHAR` when that is the actual column type. Do not use `Types.INTEGER` for every numeric flag while ignoring schema and parameter types.

**Why bind values instead of concatenating SQL?** `PreparedStatement` separates data from statement syntax, helping handle `NULL` and column types properly while mitigating SQL injection.

### 8.3. A complete update example with nullable boolean

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.Types;
import javax.sql.DataSource;

public final class AccountStatusWriter {
    private final DataSource dataSource;

    public AccountStatusWriter(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public boolean updateActive(long accountId, Boolean active)
            throws SQLException {
        String sql = "UPDATE accounts SET active = ? WHERE id = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {

            if (active == null) {
                statement.setNull(1, Types.BOOLEAN);
            } else {
                statement.setBoolean(1, active);
            }
            statement.setLong(2, accountId);

            return statement.executeUpdate() == 1;
        }
    }
}
~~~

The example assumes `accounts.active` has SQL type `BOOLEAN` and allows `NULL`, the driver supports the corresponding binding, and `id` is the primary key. Returning `false` from this method means **not exactly one row was updated**, which differs from storing boolean `false` in the column. These are two distinct kinds of values to keep separate.

## 9. Metadata: verifying how the driver sees the column

When connecting to an unfamiliar schema, `ResultSetMetaData` helps check how the JDBC driver reports the column type:

~~~java
import java.sql.ResultSetMetaData;
import java.sql.SQLException;

ResultSetMetaData meta = rs.getMetaData();
int column = rs.findColumn("active");

int jdbcType = meta.getColumnType(column);
String databaseType = meta.getColumnTypeName(column);
String javaClass = meta.getColumnClassName(column);

System.out.println("JDBC type code: " + jdbcType);
System.out.println("Database type: " + databaseType);
System.out.println("Java class for getObject: " + javaClass);
~~~

This example assumes an open `ResultSet rs` and a declared `SQLException`. `getColumnType` returns a code from `java.sql.Types`, `getColumnTypeName` returns the type name reported by the database/driver, and `getColumnClassName` describes the Java type typically created when calling `getObject` per the implementation.

Metadata is a **technical signal about the driver**, not a replacement for the business data contract. Even if a `TINYINT(1)` column reports the `Boolean` class, that does not prove all column values are valid 0/1 flags. Conversely, if a `BIT` column reports a special type, verify the appropriate getter/binder and real data.

When schema information is needed even without rows, `DatabaseMetaData.getColumns(...)` can provide column metadata subject to driver support and account privileges. Schema/catalog lookup and table-name case normalization also vary by database.

## 10. Designing code that is portable across JDBC drivers

No single getter call guarantees correctness across every boolean storage convention. Maintainable code usually places **mapping rules in the repository or adapter layer** rather than spreading driver differences throughout business logic.

~~~mermaid
flowchart TD
    DB[("Database: BOOLEAN / BIT / 0-1 / Y-N")] --> JDBC["JDBC driver<br/>Connection + ResultSet"]
    JDBC --> M{"SQL type and schema convention?"}
    M -->|"Supported BOOLEAN/BIT"| B["getBoolean + wasNull<br/>or verified getObject(Boolean.class)"]
    M -->|"0/1 integer"| N["getInt + wasNull<br/>validate only 0 or 1"]
    M -->|"CHAR Y/N"| S["getString<br/>validate only Y or N"]
    B --> D["Domain Boolean / enum"]
    N --> D
    S --> D
~~~

Choosing an approach:

| Question | Approach |
|---|---|
| Can the column be SQL `NULL`? | Use `Boolean` or an enum with an absent-data state; preserve `NULL` when needed |
| Does the column have a true BOOLEAN/BIT type? | Prefer `getBoolean` + `wasNull` and `setBoolean`/`setNull` if supported by the driver |
| Is the column 0/1 numeric? | Use a numeric getter, validate the exact value domain, and bind the matching number |
| Is the column Y/N? | Use a string getter, accept only defined codes, and bind strings |
| Switching databases or upgrading drivers? | Inspect metadata, read the corresponding version docs, and test actual behavior |
| Can the schema be changed? | Choose types/constraints reflecting the exact business domain, not just driver conversions |
| Does `NULL` have clear business meaning? | If no choice has been made, keep the third state; if invalid, use `NOT NULL` and validate inputs |

### Necessary checks during driver integration

In a test environment with the **real driver and database**, verify:

1. **true**, **false**, and **NULL** are read according to the chosen rule.
2. Writing all three states and reading them back preserves meaning; separately test `NOT NULL` columns.
3. Legacy 0/1 and Y/N encodings do not silently accept out-of-domain values.
4. `getObject(..., Boolean.class)` (if used) is supported by the driver as expected.
5. Metadata and conversion behavior do not change unexpectedly when upgrading driver versions or changing configuration.
6. `WHERE` queries with `TRUE`, `FALSE`, and `IS NULL` return the exact record set required by business logic.

These points should be verified with actual database integration tests. Checking the Java type of a mocked `ResultSet` is insufficient to prove how the driver converts SQL values in production.

## 11. Mistakes likely to corrupt data

### 11.1. Reading `getBoolean` and forgetting `wasNull`

~~~java
boolean agreed = rs.getBoolean("consent"); // NULL also reads as false.
~~~

If “not yet asked” differs from “declined”, this snippet **loses information**. Read `wasNull()` right afterward or use a driver-verified typed getter.

### 11.2. Auto-unboxing a nullable `Boolean`

~~~java
Boolean active = null;
statement.setBoolean(1, active); // NullPointerException on auto-unboxing.
~~~

You must use a separate `setNull(...)` branch when the value is `null`.

### 11.3. Treating every non-zero number as true

~~~java
boolean active = rs.getInt("flag") != 0;
~~~

If the schema specifies 0/1, values like 2 or -1 may represent corrupted data. The snippet above also loses SQL `NULL` because `getInt` returns 0 for `NULL`. Check `wasNull` and reject out-of-domain values.

### 11.4. Calling `getBoolean` on a Y/N column without verifying the driver

Character conversion behavior is not necessarily identical across JDBC drivers; an explicit mapper `Y → true`, `N → false`, `NULL → null` keeps the contract clear and predictable.

### 11.5. Assuming SQL `BOOLEAN` is identical across all databases

In MySQL, `BOOLEAN` is an alias for `TINYINT(1)`. SQL Server commonly uses `BIT`; some older Oracle releases do not support SQL `BOOLEAN` the way newer releases do. SQL literal syntax, metadata, constraints, and binding methods must be verified against the exact database.

### 11.6. Confusing “no record found” with “boolean value is NULL”

~~~java
if (!rs.next()) {
    // Record does not exist.
} else {
    // Record exists, though active column may be NULL.
}
~~~

Do not use a single nullable `Boolean` to simultaneously represent **row not found**, **status unset**, and **true/false** if they have distinct business meanings.

### 11.7. Using `Boolean.TRUE.equals` and accidentally merging FALSE and NULL

~~~java
if (Boolean.TRUE.equals(consent)) {
    // Only when consented.
}
~~~

This statement is `null`-safe, but the `else` branch includes both `false` and `null`. If you need to distinguish “declined” from “not yet asked”, branch separately or use an `AGREED / REJECTED / UNKNOWN` enum.

## 12. Illustrative business scenario

A marketing system has a `newsletter_consent` field with three states:

- `TRUE`: permitted to send newsletters based on valid consent.
- `FALSE`: user declined.
- `NULL`: no response yet or data not yet confirmed.

A flawed design reads `NULL` as `false` and shares one state for both “declined” and “not yet asked”. That can hide data needing follow-up and skew reports.

On the Java side, a nullable `Boolean` can be used when the data layer needs to retain all three values. At the business layer, an enum expresses this more clearly:

~~~java
enum ConsentState {
    AGREED, REJECTED, UNKNOWN
}

static ConsentState toConsentState(Boolean consent) {
    if (consent == null) {
        return ConsentState.UNKNOWN;
    }
    return consent ? ConsentState.AGREED : ConsentState.REJECTED;
}
~~~

When querying for unanswered records, write an `IS NULL` condition on the status column; do not assume `WHERE NOT consent` will include SQL `NULL` rows.

At the design level, also determine whether `NULL` means “unknown” or “not applicable”, because those two meanings may require **two separate domain states** instead of merging into a single SQL value.

## 13. Project implementation checklist

- [ ] I know the column's **actual SQL type**: `BOOLEAN`, `BIT`, numeric, or character.
- [ ] I know the **permitted value domain**: only true/false, 0/1, Y/N, or also SQL `NULL`.
- [ ] I clearly distinguish primitive `boolean` from nullable `Boolean` in Java.
- [ ] When using `getBoolean` on a nullable column, I call `wasNull()` **immediately after the getter**.
- [ ] For 0/1 or Y/N columns, I map with explicit rules and reject out-of-domain data.
- [ ] When binding nullable values, I use `setNull` with the appropriate SQL type, avoiding auto-unboxing `null`.
- [ ] I do not rely on `getObject` or metadata to infer business rules without testing the real driver.
- [ ] SQL conditions for true/false/NULL match user requirements accurately.
- [ ] I have verified behavior when upgrading drivers, switching databases, or altering schemas.

## 14. Self-check questions

1. If SQL `active = NULL`, what does `rs.getBoolean("active")` return? Which method must be called immediately afterward to tell the original value was `NULL`?
2. When should `Boolean` be used instead of `boolean` in Java?
3. Why is `rs.getInt("flag") != 0` unsafe for a numeric column that might contain `NULL` or invalid values like 2?
4. Why can't you assume `getBoolean("flag")` interprets `Y/N` characters identically across all drivers?
5. With `Boolean status = null`, why can `statement.setBoolean(1, status)` fail immediately in Java?
6. How does MySQL interpret the `BOOLEAN` type, and why does that affect domain validation?
7. How can `getObject("active", Boolean.class)` be useful, and what should be verified before using it?
8. Does `WHERE active = FALSE` fetch rows where `active IS NULL`? If business logic needs both groups, how should the condition be written?
9. Why isn't the JDBC driver reporting `BIT` or `BOOLEAN` via metadata sufficient to decide business states?

**Key point to remember:** a flag in a database can be stored as **BOOLEAN, BIT, 0/1, or Y/N**. First read the schema contract and JDBC driver capabilities accurately. With `getBoolean`, **SQL `NULL` also produces primitive `false`**, so `wasNull()` is required right after the getter to preserve the third state. When data is legacy numeric or character-based, explicit mapping and domain validation prevent data discrepancies across DBMSs.

### Official references

- [Java SE 21 — `ResultSet` (`getBoolean`, `wasNull`, `getObject`)](https://docs.oracle.com/en/java/javase/21/docs/api/java.sql/java/sql/ResultSet.html)
- [Java SE 21 — `PreparedStatement` (`setBoolean`, `setNull`, `setObject`)](https://docs.oracle.com/en/java/javase/21/docs/api/java.sql/java/sql/PreparedStatement.html)
- [Java SE 21 — `Types` (`BOOLEAN`, `BIT`, SQL type codes)](https://docs.oracle.com/en/java/javase/21/docs/api/java.sql/java/sql/Types.html)
- [Java SE 21 — `ResultSetMetaData`](https://docs.oracle.com/en/java/javase/21/docs/api/java.sql/java/sql/ResultSetMetaData.html)
- [PostgreSQL — Boolean type](https://www.postgresql.org/docs/current/datatype-boolean.html)
- [MySQL 8.4 — Numeric type syntax, BOOL/BOOLEAN](https://dev.mysql.com/doc/refman/8.4/en/numeric-type-syntax.html)
- [Microsoft SQL Server — bit (Transact-SQL)](https://learn.microsoft.com/en-us/sql/t-sql/data-types/bit-transact-sql)
- [SQLite — Datatypes in SQLite](https://www.sqlite.org/datatype3.html)
