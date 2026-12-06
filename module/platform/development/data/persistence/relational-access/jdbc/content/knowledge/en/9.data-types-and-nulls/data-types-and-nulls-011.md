# Designing a Consistent Null Convention at the Data Access Boundary

## 1. Why is a consistent `NULL` convention needed end-to-end?

**JDBC (Java Database Connectivity)** is the Java API for accessing relational databases. In a real-world application, data passes through multiple layers: HTTP or user interfaces, Java domain objects, the repository layer, the JDBC driver, and SQL tables. If each layer interprets “no value” differently, the program can easily write wrong data or misread query results.

For example, a customer system has a column `reward_points INTEGER NULL`:

- `NULL` may mean **points are not yet determined**.
- `0` may mean **determined and equal to zero points**.
- Finding no **customer row** is a third situation, distinct from a row existing with `reward_points` equal to `NULL`.
- In a partial-update request, **omitting the `rewardPoints` field** may mean “keep unchanged”, whereas sending `"rewardPoints": null` may mean “clear the value”.

If a repository reads `NULL` via `ResultSet.getInt()` and returns `0` directly, those four cases are easily mixed up.

The goal of a unified convention is to clearly define the **meaning, representation, reading, writing, and conversion** of `NULL` at every boundary, rather than assuming all missing data should turn into `0`, `false`, or an empty string.

## 2. Distinguishing SQL `NULL`, Java `null`, and regular values

| Case | Common meaning | What to avoid |
|---|---|---|
| SQL `NULL` | No value or not applicable for the column | Treating it as number `0`, `false`, `''`, or string `'NULL'` |
| Java `null` | Object reference pointing to no object | Using it for every “absent” meaning, including omitted parameters and row-not-found |
| SQL `0` | Numeric value equal to zero | Substituting for `NULL` when “undetermined” differs from “zero” |
| SQL `FALSE` | Logical false value | Substituting for `NULL` when business logic has an “unknown” state |
| SQL `''` | Empty string on DBMSs that distinguish it from `NULL` | Assuming all DBMSs handle it identically; Oracle has specific empty-string behavior |
| No row in `ResultSet` | Query returned no matching record | Treating it as a row whose columns are all `NULL` |
| Field omitted in request | Client did not send data for that field | Treating it by default as a request to set SQL `NULL` |

Every column must have a **concrete business convention**. For instance, a secondary phone number may validly be `NULL`, whereas a login username usually requires `NOT NULL`. Design should start from data meaning and schema constraints, not from whichever Java type feels most convenient.

## 3. Defining the data contract from database to domain

A verifiable convention consists of four decisions per field:

1. **Can it be missing?** Determine `NULL`/`NOT NULL` on the column and what absence means.
2. **How is it read?** Choose the JDBC getter and Java type that can represent `NULL` without losing information.
3. **How is it written?** Choose the corresponding setter, using `setNull(index, Types.X)` when genuinely intending to write SQL `NULL`.
4. **How is it represented at the API boundary?** Distinguish resource not found, nullable data fields, and fields omitted during updates.

Example contract for a customer table:

```sql
CREATE TABLE customers (
    id BIGINT PRIMARY KEY,
    display_name VARCHAR(100) NOT NULL,
    nickname VARCHAR(100),
    reward_points INTEGER,
    marketing_opt_in BOOLEAN,
    birth_date DATE
);
```

This is illustrative DDL; `BOOLEAN` syntax and types may need adjustment for a specific DBMS.

| Column | SQL | Java type in read model | Convention |
|---|---|---|---|
| `id` | `BIGINT NOT NULL` via primary key | `long` | Always present when a row is valid |
| `display_name` | `VARCHAR NOT NULL` | non-`null` `String` | Required; blank-string validation can be added at the business layer |
| `nickname` | `VARCHAR NULL` | nullable `String` | `null` means secondary display name not yet set |
| `reward_points` | `INTEGER NULL` | nullable `Integer` | Distinguishes unknown from `0` |
| `marketing_opt_in` | `BOOLEAN NULL` | nullable `Boolean` | Distinguishes undecided from opted-in (`true`) and opted-out (`false`) |
| `birth_date` | `DATE NULL` | nullable `LocalDate` | Distinguishes birth date not provided from a valid date |

If business logic actually **disallows** an unknown state for `marketing_opt_in`, change the design to `NOT NULL` with an explicit default rule instead of keeping a nullable column out of convenience.

## 4. Reading `NULL` from `ResultSet`: the easiest place to lose data

Some JDBC getters return Java primitive types. When a SQL column contains `NULL`, `getInt()`, `getLong()`, and `getBoolean()` return primitive defaults such as `0` or `false`. **You must call `wasNull()` to distinguish cases where the column is genuinely `NULL`.**

```java
int rawPoints = rs.getInt("reward_points");
Integer points = rs.wasNull() ? null : rawPoints;

boolean rawChoice = rs.getBoolean("marketing_opt_in");
Boolean choice = rs.wasNull() ? null : rawChoice;
```

In this example, `rs` is a `ResultSet` positioned on a valid row. Call `wasNull()` **immediately after the getter being checked**, before reading another column, because this method reports whether **the most recently read column** was SQL `NULL`.

**Incorrect** example:

```java
int points = rs.getInt("reward_points");
String nickname = rs.getString("nickname");

// Wrong: wasNull() here checks nickname, NOT reward_points.
if (rs.wasNull()) {
    System.out.println("Points are undetermined");
}
```

Correct example:

```java
int points = rs.getInt("reward_points");
boolean pointsWasNull = rs.wasNull();

String nickname = rs.getString("nickname");

if (pointsWasNull) {
    System.out.println("Points are undetermined");
} else {
    System.out.println("Points: " + points);
}
```

For getters returning **reference objects**, `getString()` and `getBigDecimal()` typically return Java `null` directly when the column is SQL `NULL`. You do not need to call `wasNull()` merely to check `null` in those cases. For instance:

```java
String nickname = rs.getString("nickname"); // SQL NULL → Java null.
BigDecimal amount = rs.getBigDecimal("amount"); // SQL NULL → Java null.
```

The `BigDecimal` examples assume `java.math.BigDecimal` is imported and the table has an appropriate column. Reading and writing decimal data should use exact types, without silently turning `NULL` into `0` or converting through `double` when business logic requires exactness.

### `getObject()` and typed getters

`getObject(column)` returns `null` when the column has SQL `NULL`, while the Java object type for non-`NULL` values is chosen by the driver per JDBC mappings.

```java
Object pointsValue = rs.getObject("reward_points");
if (pointsValue == null) {
    System.out.println("No points yet");
}
```

Modern JDBC provides `getObject(column, Class<T>)`, convenient for reading supported types:

```java
Integer points = rs.getObject("reward_points", Integer.class);
LocalDate birthDate = rs.getObject("birth_date", LocalDate.class);
```

The snippet above requires `import java.time.LocalDate;`. `LocalDate` belongs to temporal mappings introduced in JDBC 4.2; typed-getter behavior also depends on **driver version and level of support**. If a driver does not support a specific mapping, use the corresponding JDBC getter and convert carefully, such as `getDate()` followed by `toLocalDate()` after a `null` check.

## 5. Reading “no row” differs from reading “row with `NULL` column”

Consider the query:

```sql
SELECT id, nickname
FROM customers
WHERE id = ?;
```

`ResultSet.next()` returning `false` means **no matching record exists**; whereas `next()` returning `true` and `getString("nickname") == null` means **the record exists, but nickname has not been set**.

```java
try (ResultSet rs = statement.executeQuery()) {
    if (!rs.next()) {
        // Customer not found.
    } else {
        String nickname = rs.getString("nickname");
        if (nickname == null) {
            // Customer exists, but has no nickname yet.
        }
    }
}
```

The recommended repository convention is: **use `Optional<Customer>` for lookup results that may not exist**, while nullable fields inside `Customer` represent missing column values per the domain contract. `Optional.empty()` does not mean a row full of `NULL`s.

Do not use sentinel values like `Customer(id=0)` or the string `"NOT_FOUND"` to represent missing rows; they can collide with valid data or break model typing.

## 6. Complete repository example: mapping with and without `NULL`

The following example uses **Java 17** (`record` syntax) and a configured `DataSource`. The table uses the structure from section 3. The snippet separates three things: customer does not exist, customer exists with some missing fields, and customer has values such as `0` or `false`.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.LocalDate;
import java.util.Optional;
import javax.sql.DataSource;

record CustomerRow(
        long id,
        String displayName,
        String nickname,          // Nullable.
        Integer rewardPoints,     // Nullable; 0 is a real value.
        Boolean marketingOptIn,   // Nullable; false is a real value.
        LocalDate birthDate       // Nullable.
) {}

public final class CustomerRepository {
    private final DataSource dataSource;

    public CustomerRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public Optional<CustomerRow> findById(long customerId) throws SQLException {
        String sql = "SELECT id, display_name, nickname, reward_points, " +
                     "marketing_opt_in, birth_date FROM customers WHERE id = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(sql)) {

            ps.setLong(1, customerId);

            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    return Optional.empty(); // No row.
                }

                long id = rs.getLong("id"); // NOT NULL primary key.
                String name = rs.getString("display_name");
                String nickname = rs.getString("nickname");

                int pointsValue = rs.getInt("reward_points");
                Integer points = rs.wasNull() ? null : pointsValue;

                boolean optInValue = rs.getBoolean("marketing_opt_in");
                Boolean optIn = rs.wasNull() ? null : optInValue;

                LocalDate birthDate = rs.getObject("birth_date", LocalDate.class);

                return Optional.of(new CustomerRow(
                        id, name, nickname, points, optIn, birthDate));
            }
        }
    }
}
```

If the driver does not yet support `getObject("birth_date", LocalDate.class)`, convert from `java.sql.Date`:

```java
java.sql.Date sqlDate = rs.getDate("birth_date");
LocalDate birthDate = sqlDate == null ? null : sqlDate.toLocalDate();
```

Do not run both `birth_date` read snippets back-to-back in the same method as mandatory code; they are **two alternatives** depending on the driver.

At the domain/API boundary, clearly document that `nickname`, `rewardPoints`, `marketingOptIn`, and `birthDate` can be `null`. You can use nullable annotations per project conventions, dedicated result types, or validation rules on object construction. What matters is that **all repositories obey the same contract**, instead of one returning `null`, another defaulting to `0`, and another throwing an exception.

## 7. Writing typed SQL `NULL` with `PreparedStatement`

For potentially absent parameters, JDBC provides `setNull(index, sqlType)`. Specify the desired SQL type using `java.sql.Types`:

```java
import java.sql.Types;

if (nickname == null) {
    statement.setNull(1, Types.VARCHAR);
} else {
    statement.setString(1, nickname);
}

if (rewardPoints == null) {
    statement.setNull(2, Types.INTEGER);
} else {
    statement.setInt(2, rewardPoints);
}

if (marketingOptIn == null) {
    statement.setNull(3, Types.BOOLEAN);
} else {
    statement.setBoolean(3, marketingOptIn);
}
```

This assumes `statement` is an open `PreparedStatement`, variables have types `String`, `Integer`, `Boolean` respectively, and the schema uses `VARCHAR`, `INTEGER`, `BOOLEAN`. On DBMSs mapping booleans to another type, select the `Types` code matching the actual column and driver capabilities.

Do not rely on `statement.setObject(index, null)` as a portable rule across all SQL statements. Java `null` carries no SQL type, especially in statements with insufficient context or stored procedure parameters. Some drivers accept it, while others may fail to infer the intended type.

You can also use `setObject(index, null, Types.INTEGER)` or the `JDBCType` variant if supported by the driver. Team conventions should pick **one clear style** to make code review and debugging easier; for common SQL types, `setNull(index, Types.X)` is very straightforward.

### Customer profile update example

```java
public int updateProfile(long id, String nickname, Integer rewardPoints)
        throws SQLException {
    String sql = "UPDATE customers SET nickname = ?, reward_points = ? " +
                 "WHERE id = ?";

    try (Connection connection = dataSource.getConnection();
         PreparedStatement ps = connection.prepareStatement(sql)) {

        if (nickname == null) {
            ps.setNull(1, Types.VARCHAR);
        } else {
            ps.setString(1, nickname);
        }

        if (rewardPoints == null) {
            ps.setNull(2, Types.INTEGER);
        } else {
            ps.setInt(2, rewardPoints);
        }

        ps.setLong(3, id);
        return ps.executeUpdate();
    }
}
```

This snippet is an **illustrative method in a repository class holding a `dataSource` field** and importing the required JDBC classes and `Types`. The method's contract is: a `null` parameter means **write SQL `NULL`**, not “keep the old value”. Hence it is an overwrite of the two listed fields, **not a PATCH**. The return value is the update count; `0` may mean no matching row (or equivalent behavior per DBMS).

## 8. `INSERT`: omitting a column, using `DEFAULT`, and sending `NULL` are three different decisions

Suppose the definition is:

```sql
CREATE TABLE tasks (
    id BIGINT PRIMARY KEY,
    status VARCHAR(20) DEFAULT 'NEW',
    note VARCHAR(200)
);
```

Three illustrative statements:

```sql
-- A: Omit the status column; DBMS may apply DEFAULT 'NEW'.
INSERT INTO tasks (id, note) VALUES (1, 'Note');

-- B: Pass explicit SQL NULL for status.
INSERT INTO tasks (id, status, note) VALUES (2, NULL, 'Note');

-- C: Request DEFAULT explicitly if the DBMS supports this syntax.
INSERT INTO tasks (id, status, note) VALUES (3, DEFAULT, 'Note');
```

Under standard SQL behavior, A uses the default value, B writes `NULL` (because the column is nullable), and C requests the default value. When the column is declared `NOT NULL`, B may be rejected. **Do not assume `NULL` is automatically replaced with `DEFAULT`**; DBMS rules and special modes may differ, so check the target environment.

If the API allows “keep default”, the repository must know **whether to omit the column from the `INSERT` statement** or use the DBMS's default syntax, rather than mechanically binding `NULL`.

## 9. Partial `UPDATE`: three states are needed, not just `null`

For an HTTP PATCH request, three meanings may differ:

| Request content | Common intent |
|---|---|
| Property `nickname` absent | **Do not change** current nickname |
| `"nickname": null` | **Clear** existing nickname, if schema and permissions allow |
| `"nickname": "An"` | **Replace** nickname with `"An"` |

If you only use a single `String nickname` variable, both “field omitted” and “null sent” can become Java `null`, losing information. `Optional<String>` on its own also has only `empty` or `present`; `Optional.ofNullable(null)` is `empty`, so **a single `Optional` is insufficient to distinguish all three states**.

A clearer model **records whether the field was supplied**, and if supplied, its value may be `null`:

```java
// Java 17: illustrates a field's value in a PATCH request.
public record FieldPatch<T>(boolean supplied, T value) {
    public static <T> FieldPatch<T> omitted() {
        return new FieldPatch<>(false, null);
    }

    public static <T> FieldPatch<T> supplied(T value) {
        return new FieldPatch<>(true, value);
    }
}

FieldPatch<String> unchanged = FieldPatch.omitted();
FieldPatch<String> cleared = FieldPatch.supplied(null);
FieldPatch<String> renamed = FieldPatch.supplied("An");
```

Here `unchanged`, `cleared`, and `renamed` represent three distinct states. The JSON parser/controller must **preserve the distinction between an absent field and a field containing JSON `null`**; not every default binding library does so when using plain nullable POJOs.

At the repository layer, you can construct the `UPDATE` statement from **fixed column names allowlisted by the application**, including only columns where `supplied() == true`, then bind the corresponding values. Never concatenate client-supplied column names directly into SQL. If no fields are supplied, skip the `UPDATE` or return a “no changes” result per the API contract.

When a field is submitted as `null`, check whether the schema permits `NULL` and whether the caller has permission to clear that value. **A SQL-valid `NULL` is not necessarily valid under business rules.**

## 10. SQL uses three-valued logic: `TRUE`, `FALSE`, `UNKNOWN`

`NULL` in SQL does not behave like Java `null` in all expressions. When comparing against `NULL`, the result is normally **`UNKNOWN`**, not `TRUE` or `FALSE`.

```sql
-- Incorrect for finding rows where nickname is NULL:
SELECT id FROM customers WHERE nickname = NULL;

-- Correct:
SELECT id FROM customers WHERE nickname IS NULL;

-- Find rows where nickname is not NULL:
SELECT id FROM customers WHERE nickname IS NOT NULL;
```

In a `WHERE` clause, only rows whose condition evaluates to `TRUE` are kept; rows evaluating to `FALSE` **or `UNKNOWN`** are excluded.

| SQL expression | When column holds `NULL` | Logical result |
|---|---|---|
| `nickname = 'An'` | No value to compare | `UNKNOWN` |
| `nickname <> 'An'` | No value to compare | `UNKNOWN` |
| `nickname = NULL` | Comparing against `NULL` with `=` | `UNKNOWN` |
| `nickname IS NULL` | Checking missing-value state | `TRUE` |
| `nickname IS NOT NULL` | Checking non-missing state | `FALSE` |

When needing to return all customers **without a nickname or with a nickname different from `"An"`**, write it explicitly:

```sql
SELECT id
FROM customers
WHERE nickname <> 'An' OR nickname IS NULL;
```

A notable trap is `NOT IN` when the subquery/list contains `NULL`: the expression can yield `UNKNOWN` for rows you expected to match. When needing exclusion filters, consider `NOT EXISTS` and handle `NULL` conditions explicitly per business logic, rather than assuming `NOT IN` always produces the desired result.

### `COALESCE` is not an arbitrary replacement for `NULL`

`COALESCE(nickname, '(not set)')` selects the first non-`NULL` value, which is useful for **presenting data**:

```sql
SELECT id, COALESCE(nickname, '(not set)') AS display_nickname
FROM customers;
```

However, this SQL query turns the `NULL` state into a display string. If the repository uses that result as the domain value and forgets to distinguish `NULL`, the application loses the ability to tell whether a customer has set a nickname. Only apply fallbacks at **the right scope and meaning**, such as reporting views or UI formatting, not by default at the data access layer.

## 11. Pick a boundary convention and apply it consistently

A practical set of conventions for a Java + JDBC project might be:

| Situation | Recommended convention |
|---|---|
| Single-record lookup query finds no row | Repository returns `Optional.empty()` or an explicit “not found” result type |
| Query finds row, column is `NULL` | Mapper preserves missing state in an appropriate Java type (nullable `Integer`, `Boolean`, `String`, `LocalDate`) |
| SQL `NOT NULL` column | Map to a required Java field; validate on domain construction if needed |
| Binding a `NULL` parameter | Use `setNull(index, Types.X)` per column/parameter SQL type |
| Writing an intentionally chosen `0` or `false` | Bind the real value; never equate it with `NULL` |
| Partial-update request | Represent `omitted`, `clear`, and `set` separately; do not use one Java `null` for all three |
| Displaying missing values | Apply fallbacks at the presentation boundary, without silently altering domain values |
| Error or missing data violating schema | Report clear errors/diagnostics; never fabricate replacement values |

Choosing between nullable fields in records, `Optional` return types, or a custom algebraic type for field state is an **architectural convention**, not a mandatory JDBC rule. What matters is a unified contract that is documented and tested, not forcing every project into the exact same Java model.

## 12. Database constraints must reflect business conventions

Checks in Java do not replace SQL constraints. Data may be written by another service, background job, admin script, or an older application version.

```sql
CREATE TABLE payments (
    id BIGINT PRIMARY KEY,
    amount DECIMAL(12,2) NOT NULL,
    note VARCHAR(200)
);
```

Here `amount` is required while `note` can be missing. The Java layer should reject `amount == null` before calling JDBC, yet the DBMS still needs `NOT NULL` to protect data when other write paths exist.

On the other hand, do not add `NOT NULL` to a column merely because current code dislikes handling `null`. If business logic includes an “undetermined” state, using sentinel values like `1970-01-01`, `-1`, or `"UNKNOWN"` can introduce misleading data unless the sentinel is truly a well-defined and controlled convention.

Changing a column from nullable to `NOT NULL` requires auditing existing data, planning backfill/migration, and ensuring compatibility with running application versions. Never just update the mapper and assume the database becomes consistent on its own.

## 13. Testing the `NULL` contract from read to write

A valuable integration test suite should cover:

1. **Column actually has SQL `NULL`:** `getInt` returns `0` while `wasNull()` returns `true`; repository yields `Integer null`.
2. **Column has value `0`:** `getInt` returns `0` and `wasNull()` returns `false`; repository keeps `Integer.valueOf(0)`.
3. **Boolean `NULL` and `FALSE`:** both cases are distinguished as `Boolean null` and `Boolean.FALSE`.
4. **No row found:** returns `Optional.empty()` rather than constructing an object with `null` fields.
5. **Writing `NULL`:** setter uses the right `Types` code; reading back yields SQL `NULL`, not the string `'null'` or number `0`.
6. **Omitting a column with default:** verify omitting the column differs from passing SQL `NULL` on the DBMS in use.
7. **PATCH:** test all three paths—`omitted`, `supplied(null)`, and `supplied(value)`.
8. **`NOT NULL` constraint:** attempting to write `NULL` into a required column is handled as a data error, not converted to a dummy value.
9. **`WHERE` conditions with `NULL`:** verify `IS NULL`, `IS NOT NULL`, and conditions involving three-valued logic.
10. **Driver support:** verify `getObject(..., LocalDate.class)` and `setNull`/`Types` combinations on the actual deployed JDBC driver and DBMS.

Tests that only compare **output JSON strings** can miss bugs between SQL `NULL` and `0` if a presentation-layer fallback already ran. Include at least some direct repository or database tests to inspect raw data.

## 14. Common mistakes when designing a `NULL` convention

| Error-prone practice | Consequence | Fix |
|---|---|---|
| Reading nullable `INTEGER` with `getInt()` without `wasNull()` | `NULL` turns into `0` | Read `wasNull()` immediately or use an appropriate object getter |
| Calling `wasNull()` after reading another column | Checks the wrong column | Call immediately after the getter being checked |
| Returning `null` for both “no row” and “row with `NULL` column” | API lacks ability to distinguish them | Use `Optional`/explicit result type for record lookups |
| Calling `setString(index, "null")` | Stores the four characters `'null'`, not SQL `NULL` | Use `setNull(index, Types.VARCHAR)` |
| Calling `setObject(index, null)` without considering SQL type | Driver may fail to infer the right type | Use `setNull` or a typed setter |
| Using `Optional.ofNullable(value)` for all three PATCH states | Cannot separate omitted field from field sent as JSON `null` | Use a three-state model with a `supplied` flag |
| Automatically converting all empty strings to `NULL` | Loses valid empty-string meaning | Normalize only when required by business convention; account for the specific DBMS |
| Using `COALESCE` in every `SELECT` | Domain loses track of missing data | Preserve original values in data access; apply fallbacks at the display boundary |
| Assuming a nullable column may always be cleared by business rules | Technically writable, yet violates business rules | Check permissions, workflow, and constraints before writing |

## 15. Summary exercise

Suppose the `subscriptions` table has these columns:

```sql
CREATE TABLE subscriptions (
    id BIGINT PRIMARY KEY,
    renewal_day INTEGER,
    auto_renew BOOLEAN
);
```

Three illustrative rows:

| `id` | `renewal_day` | `auto_renew` |
|---:|---:|---|
| 1 | `NULL` | `NULL` |
| 2 | `0` | `FALSE` |
| 3 | `15` | `TRUE` |

Suppose the program calls `rs.getInt("renewal_day")` and `rs.getBoolean("auto_renew")` for each row, then reads `wasNull()` **immediately after each getter**:

| Row | `getInt` value | `wasNull` after `getInt` | `getBoolean` value | `wasNull` after `getBoolean` |
|---:|---:|---|---|---|
| 1 | `0` | `true` | `false` | `true` |
| 2 | `0` | `false` | `false` | `false` |
| 3 | `15` | `false` | `true` | `false` |

Why can't you just check `getInt() == 0` to detect that `renewal_day` is missing? Because both row 1 and row 2 return `0`, yet only row 1 actually has SQL `NULL`. Similarly, rows 1 and 2 both return `false` from `getBoolean` while carrying different business meanings.

If an API request sends `"autoRenew": null`, you must know whether it is a **clear command** or represents an **undetermined current value** depending on the request type. If the field does not appear in a PATCH, that is normally a **request to keep unchanged**, not to change the SQL value to `NULL`.

**Key takeaway:** A sound `NULL` convention must distinguish **no row found**, **column with SQL `NULL`**, **valid values like `0`/`false`**, and **omitted fields in updates**. With JDBC, call `wasNull()` in the right spot for primitive getters, preserve Java types that can represent missing data, bind SQL `NULL` with an explicit type, and protect the contract with tests and database constraints.
