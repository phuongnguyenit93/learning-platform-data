# Distinguishing NULL, Empty String, Zero, and Default Values in JDBC

When a Java application works with a relational database through **JDBC (Java Database Connectivity)**, the same data field can be in very different states: having no value (`NULL`), having a text value containing no characters (`''`), having a numeric value equal to zero (`0`), or being filled in automatically by the database according to a `DEFAULT` rule. Lumping these states together into a single concept of “empty” can cause the application to miscalculate, lose information, or perform unintended updates.

This lesson in the **Data Types and NULLs** chapter explains SQL semantics and how to represent them using `PreparedStatement` and `ResultSet` in JDBC. The goal is to clearly determine **which value is stored**, **which condition actually matches**, and **when the DBMS applies a default**.

## 1. Four concepts to distinguish

| Case | Meaning in many relational DBMSs | Common Java value |
| --- | --- | --- |
| **SQL `NULL`** | No SQL value at the column position; unknown/not applicable depending on business logic | `null` for reference types |
| **Empty string `''`** | A string value of length 0; distinct from `NULL` in systems such as PostgreSQL and MySQL | `""` (a non-`null` `String` object) |
| **Number `0`** | An actual number equal to zero, used in comparisons/arithmetic | `0` (`int`), `0L` (`long`), etc. |
| **`DEFAULT` value** | A schema rule or expression used by the DBMS in applicable situations | Not a fixed Java value; depends on the column definition |

**`DEFAULT` is not a data type or a fourth state of a cell after storage.** It is a *value-selection rule*. After executing an `INSERT`, the actual value may be a string, number, date/time, or `NULL`, depending on the `DEFAULT` definition and DBMS behavior.

For example:

- Display name `NULL`: not yet provided or unknown.
- Display name `''`: the user intentionally left an empty string, if business rules allow it.
- Reward points `0`: the user has **0 points**, a meaningful fact for addition/subtraction.
- Reward points `DEFAULT 0`: the DBMS automatically assigns **0** when an insert triggers the default. Once saved, you cannot tell solely by looking at 0 whether it was passed by the user or applied by default.

There is no universal business rule stating that `NULL` always means “not entered” and `''` always means “cleared”. Actual meaning must be defined by the data model and API contract.

## 2. Example table with NULL, empty string, 0, and DEFAULT

To illustrate accurately, this section uses **PostgreSQL**. The `CREATE TABLE` and `INSERT` statements below can be run on a PostgreSQL database where the account has privileges to create/write tables:

```sql
CREATE TABLE customer_profile (
    id            BIGINT PRIMARY KEY,
    display_name  VARCHAR(100) DEFAULT 'Anonymous',
    reward_points INTEGER NOT NULL DEFAULT 0,
    contact_note  VARCHAR(255)
);
```

Here:

- `display_name` **allows `NULL`** and has `DEFAULT 'Anonymous'`.
- `reward_points` **disallows `NULL`** and has `DEFAULT 0`.
- `contact_note` allows `NULL` and declares no explicit `DEFAULT`.
- `id` is the primary key, supplied by the application in the example.

Try inserting three different records:

```sql
-- A: Omit all three optional columns.
INSERT INTO customer_profile (id) VALUES (1);

-- B: Explicitly pass empty strings and zero.
INSERT INTO customer_profile
    (id, display_name, reward_points, contact_note)
VALUES (2, '', 0, '');

-- C: Explicitly pass NULL for the two nullable columns.
INSERT INTO customer_profile
    (id, display_name, reward_points, contact_note)
VALUES (3, NULL, 0, NULL);
```

When running the query:

```sql
SELECT id, display_name, reward_points, contact_note
FROM customer_profile
ORDER BY id;
```

Semantic result:

| `id` | `display_name` | `reward_points` | `contact_note` | Explanation |
| --- | --- | ---: | --- | --- |
| 1 | `'Anonymous'` | 0 | `NULL` | The two columns with defaults receive default values; `contact_note` receives `NULL` |
| 2 | `''` | 0 | `''` | Empty strings and zero are passed directly |
| 3 | `NULL` | 0 | `NULL` | Explicit `NULL` is kept in nullable columns; not replaced with `'Anonymous'` |

**Key point:** in record 3, `DEFAULT 'Anonymous'` does *not* replace an explicitly passed `NULL`. In record 1, `DEFAULT` is used because that column does not appear in the insert column list.

## 3. When is a DEFAULT value applied?

In SQL and JDBC, **omitting a column**, **passing SQL `NULL`**, and **requesting `DEFAULT`** are three distinct actions.

| Action during `INSERT` | PostgreSQL example | With `display_name DEFAULT 'Anonymous'` |
| --- | --- | --- |
| Omit the column from the insert statement | `INSERT INTO customer_profile(id) VALUES (4)` | DBMS fills `'Anonymous'` |
| Explicitly write `DEFAULT` | `INSERT ... (id, display_name) VALUES (5, DEFAULT)` | DBMS fills `'Anonymous'` |
| Explicitly write `NULL` | `INSERT ... (id, display_name) VALUES (6, NULL)` | Column stores `NULL` |
| Write an empty string | `INSERT ... (id, display_name) VALUES (7, '')` | Column stores `''` |
| Write a string | `INSERT ... (id, display_name) VALUES (8, 'Linh')` | Column stores `'Linh'` |

Rows in the table containing `...` are **shorthand notation for comparison**, not complete SQL statements ready to copy and run directly. SQL `DEFAULT` may be used with different syntax across DBMSs; the examples in this section describe PostgreSQL behavior.

With the `reward_points INTEGER NOT NULL DEFAULT 0` column:

```sql
-- Succeeds: omit reward_points -> uses DEFAULT 0.
INSERT INTO customer_profile (id) VALUES (10);

-- Succeeds: explicitly pass numeric value 0.
INSERT INTO customer_profile (id, reward_points) VALUES (11, 0);

-- NOT NULL constraint error: NULL is not replaced by DEFAULT 0.
INSERT INTO customer_profile (id, reward_points) VALUES (12, NULL);
```

In many DBMSs, a column without an explicit `DEFAULT` receives `NULL` when omitted, **if the column allows `NULL`**. If a column is required and has no default value, the insert statement is usually rejected. Generated/identity columns, triggers, and special SQL modes can alter behavior; rely on the specific schema and DBMS documentation.

### DEFAULT during UPDATE

In PostgreSQL, a value can be reset to the column's default:

```sql
UPDATE customer_profile
SET display_name = DEFAULT
WHERE id = 2;
```

This statement assigns `'Anonymous'` to row 2. Conversely:

```sql
UPDATE customer_profile
SET display_name = NULL
WHERE id = 2;
```

The second statement stores `NULL`, not applying `DEFAULT`. Updating a row without mentioning a column in the `SET` clause normally **keeps the column's existing value**; the default does not re-trigger automatically.

## 4. SQL NULL and three-valued logic

In SQL, `NULL` **is not compared like an ordinary value**. A comparison expression with `NULL` usually evaluates to logical **UNKNOWN**, in addition to `TRUE` and `FALSE`. A standard `WHERE` clause only keeps rows where the condition evaluates to `TRUE`.

| SQL expression | Result under three-valued logic |
| --- | --- |
| `NULL = NULL` | UNKNOWN |
| `NULL <> NULL` | UNKNOWN |
| `0 = 0` | TRUE |
| `'' = ''` | TRUE in PostgreSQL (and DBMSs that distinguish empty strings) |
| `NULL = 0` | UNKNOWN |
| `NULL = ''` | UNKNOWN |
| `NULL IS NULL` | TRUE |
| `NULL IS NOT NULL` | FALSE |

Therefore, these two queries are **not equivalent**:

```sql
-- Wrong if trying to find NULL: "= NULL" evaluates to UNKNOWN.
SELECT id FROM customer_profile WHERE display_name = NULL;

-- Correct: use the IS NULL operator.
SELECT id FROM customer_profile WHERE display_name IS NULL;
```

To find actual empty strings in PostgreSQL:

```sql
SELECT id
FROM customer_profile
WHERE display_name = '';
```

To find zero reward points:

```sql
SELECT id
FROM customer_profile
WHERE reward_points = 0;
```

These three queries test **three different conditions**. Avoid writing `WHERE column = ?` with a `NULL` parameter hoping it behaves like `IS NULL`: when SQL `NULL` is bound, `= ?` still typically evaluates to UNKNOWN.

### Distinguishing results via SQL functions

`COALESCE(expression, fallback)` returns the first non-`NULL` argument; `NULLIF(a, b)` returns `NULL` if the two expressions are equal (according to DBMS comparison rules).

```sql
-- display_name NULL -> 'Anonymous'
-- display_name ''   -> '' (remains an empty string)
SELECT id, COALESCE(display_name, 'Anonymous') AS shown_name
FROM customer_profile;

-- If business rules treat both NULL and '' as "no name":
SELECT id,
       COALESCE(NULLIF(display_name, ''), 'Anonymous') AS shown_name
FROM customer_profile;
```

These functions alter the **result expression value**, not the stored data automatically. Also consider the impact on index usage if placing functions on columns in filter conditions of large queries.

## 5. Empty strings are not always treated the same across DBMSs

For instance, PostgreSQL distinguishes `NULL` and `''`. MySQL also distinguishes them in common string types. However, **Oracle Database currently treats zero-length character strings as `NULL` in many character-type contexts such as `VARCHAR2`**. Consequently, inserting `''` may be handled as `NULL` on Oracle.

Do not write cross-DBMS rules assuming **every** DBMS can store `NULL` and empty string as two separate states.

| DBMS | Common interpretation for zero-length strings |
| --- | --- |
| PostgreSQL | `''` differs from `NULL` |
| MySQL | `''` differs from `NULL` |
| SQL Server | `''` differs from `NULL` (type and comparison rules may need further checking) |
| Oracle Database | Zero-length character strings are typically treated as `NULL` |

Additionally, a **whitespace-only string** (`" "`) is not `""` in Java either. Databases may apply trailing-space comparison rules or specific collations. If business rules disallow whitespace-only names, define an explicit normalization rule; do not infer it solely from SQL `NULL` state.

## 6. Java null, empty String, and primitive values

In Java, `null` is a state of **reference types** (e.g., `String`, `Integer`), while `int` is a primitive type **that has no `null` value**:

```java
String missingName = null; // No String object.
String emptyName = "";     // String with 0 characters, distinct from null.

Integer unknownPoints = null; // Can represent an absent-value state.
int zeroPoints = 0;           // Numeric value 0, not null.
```

In memory of a newly created Java object, an `int` field has a Java default of 0 and a `String` field has a Java default of `null`. **Those are Java defaults**, completely independent of a SQL table's `DEFAULT`. The DBMS only applies its `DEFAULT` rule when it receives an appropriate SQL statement; a Java variable equal to 0 does not automatically turn into a `DEFAULT` directive.

Distinguish:

| Java-side value | Intended SQL meaning | JDBC method |
| --- | --- | --- |
| `String name = null` | Write SQL `NULL` to a string column | `setNull(index, Types.VARCHAR)` |
| `String name = ""` | Write an empty string | `setString(index, "")` |
| `int count = 0` | Write the number 0 | `setInt(index, 0)` |
| “Use the column default” | Let the DBMS apply `DEFAULT` | Omit the column in SQL `INSERT`, or use the DBMS's `DEFAULT` syntax |

`PreparedStatement` **does not have a generic standard JDBC binding method like “`setDefault(index)`”**. If you want to apply a default, the application must construct the corresponding SQL structure. Do not substitute `setNull()` or a string literal `"DEFAULT"` for a default.

## 7. Writing semantically accurate data with PreparedStatement

The following Java example works with the `customer_profile` table created in section 2. The same `Connection` can be used for multiple operations, though transaction control and connection lifecycle must be managed by the caller.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Types;

public final class CustomerProfileRepository {
    private CustomerProfileRepository() {}

    // Use DEFAULT for display_name and reward_points.
    public static void insertUsingDefaults(
            Connection connection, long id) throws SQLException {

        String sql = "INSERT INTO customer_profile (id) VALUES (?)";
        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, id);
            statement.executeUpdate();
        }
    }

    // Store exact NULL, empty string, or a non-empty string.
    public static void insertExplicitValues(
            Connection connection, long id, String displayName,
            int rewardPoints, String contactNote) throws SQLException {

        String sql = "INSERT INTO customer_profile " +
                "(id, display_name, reward_points, contact_note) " +
                "VALUES (?, ?, ?, ?)";
        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, id);

            if (displayName == null) {
                statement.setNull(2, Types.VARCHAR);
            } else {
                statement.setString(2, displayName);
            }

            statement.setInt(3, rewardPoints);

            if (contactNote == null) {
                statement.setNull(4, Types.VARCHAR);
            } else {
                statement.setString(4, contactNote);
            }

            statement.executeUpdate();
        }
    }

    public static void printById(
            Connection connection, long id) throws SQLException {

        String sql = "SELECT display_name, reward_points, contact_note " +
                "FROM customer_profile WHERE id = ?";
        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, id);

            try (ResultSet result = statement.executeQuery()) {
                if (!result.next()) {
                    System.out.println("Profile not found");
                    return;
                }

                String name = result.getString("display_name");
                int points = result.getInt("reward_points");
                boolean pointsIsNull = result.wasNull();
                String note = result.getString("contact_note");

                System.out.println("name=" + name
                        + ", points=" + points
                        + ", pointsIsNull=" + pointsIsNull
                        + ", note=" + note);
            }
        }
    }
}
```

Example usage with IDs **not yet existing** in the table:

```java
CustomerProfileRepository.insertUsingDefaults(connection, 100L);
CustomerProfileRepository.insertExplicitValues(
        connection, 101L, "", 0, "");
CustomerProfileRepository.insertExplicitValues(
        connection, 102L, null, 0, null);
```

Expected stored results:

- ID 100: `display_name = 'Anonymous'`, `reward_points = 0`, `contact_note = NULL`.
- ID 101: `display_name = ''`, `reward_points = 0`, `contact_note = ''`.
- ID 102: `display_name = NULL`, `reward_points = 0`, `contact_note = NULL`.

**`PreparedStatement` cannot distinguish “explicitly specified 0” from “default-generated 0” once the DBMS has stored the same number 0.** If the origin of a value matters, the data model must store additional information (such as a status flag or change history), rather than inferring it from the final value.

### Sending the string "NULL" is not SQL NULL

```java
statement.setString(1, "NULL");             // 4-character string.
statement.setString(1, "");                 // Empty string.
statement.setNull(1, Types.VARCHAR);       // SQL NULL.
```

These are three **independent illustrative operations** on a suitable placeholder; calling them sequentially on the same position before execution causes the last call to overwrite the previously bound value. With `setNull`, choose the `Types` constant matching the column or parameter expected by the DBMS. Support and conversion rules for some special types may vary by driver.

## 8. Reading NULL from ResultSet: pay special attention to primitive getters

Getters returning reference types can return Java `null` if the SQL column is `NULL`:

```java
String name = result.getString("display_name");
if (name == null) {
    System.out.println("SQL NULL");
} else if (name.isEmpty()) {
    System.out.println("Empty string");
} else {
    System.out.println("Name: " + name);
}
```

For `getInt()`, `getLong()`, and `getBoolean()`, there is no primitive `null` value to return. JDBC specifies that these getters return the primitive default value when reading SQL `NULL`, such as **0** for `getInt` and `false` for `getBoolean`. You must call **`ResultSet.wasNull()` immediately after the getter** if the column can be `NULL`.

```java
int score = result.getInt("optional_score");
boolean scoreWasNull = result.wasNull();

Integer scoreValue = scoreWasNull ? null : score;
```

This snippet assumes the query being read has a nullable `optional_score` column. If you call another getter before `wasNull()`, you may receive the SQL `NULL` status of the **most recently read column**, no longer that of `optional_score`.

In the `customer_profile` example, `reward_points` is `NOT NULL`, so `pointsIsNull` per the schema must be `false`. For genuinely nullable columns, `wasNull()` is critical to avoid confusing SQL `NULL` with 0.

Some drivers support reading wrapper types directly:

```java
Integer nullableScore = result.getObject("optional_score", Integer.class);
```

When the driver supports the JDBC `getObject(column, Class<T>)` conversion, SQL `NULL` is represented as Java `null` for this reference type. Verify driver/column-type support in the deployment environment.

## 9. When do SQL NULL, empty strings, or 0 affect aggregate results?

SQL functions typically handle `NULL` differently from 0:

```sql
-- Count rows regardless of whether columns contain NULL.
SELECT COUNT(*) AS all_profiles FROM customer_profile;

-- Count rows where display_name is NOT NULL.
-- Empty strings are still counted if the DBMS distinguishes '' from NULL.
SELECT COUNT(display_name) AS named_values FROM customer_profile;
```

In PostgreSQL, `COUNT(display_name)` counts `''` as well because it is a non-`NULL` value. If you want to count **non-empty names**, write an explicit business condition:

```sql
SELECT COUNT(*) AS nonempty_names
FROM customer_profile
WHERE display_name IS NOT NULL
  AND display_name <> '';
```

For numeric data that can be `NULL`:

- `SUM(column)` and `AVG(column)` normally **ignore** `NULL` values.
- The number `0` is a real value: `SUM` adds 0, while `AVG` includes 0 in the count of non-NULL items, which can change the average.
- When there are no non-`NULL` values to sum, `SUM` can return `NULL`; `COUNT(column)` returns 0.
- `COALESCE(SUM(column), 0)` can be used when the UI requires displaying 0, but understand this is a **result transformation**, not a change to source data.

For example, given score values `{NULL, 0, 10}`: `COUNT(*) = 3`, `COUNT(points) = 2`, `SUM(points) = 10`, `AVG(points) = 5`. Arbitrarily converting `NULL` to `0` before averaging would yield a different result because the divisor increases.

## 10. The PATCH problem: distinguishing “field omitted” from “NULL sent”

In partial-update APIs, there is another important distinction **beyond the four column values**: the caller may **omit the field** in the request.

Suppose the system has an operation updating `display_name`:

| Request data | Possible business intent | SQL to execute |
| --- | --- | --- |
| Property `displayName` absent | Keep the currently stored name | Do not include `display_name` in `SET` |
| `"displayName": null` | Clear value, store SQL `NULL` | `SET display_name = NULL` or bind `setNull()` |
| `"displayName": ""` | Set empty string (if allowed) | `SET display_name = ?` and `setString(..., "")` |
| `"displayName": "Linh"` | Set a non-empty name | `SET display_name = ?` and `setString(..., "Linh")` |
| Request has “restore default name” flag | Use the DBMS-defined default | `SET display_name = DEFAULT` if supported by the DBMS |

If the request is decoded into a single `String displayName`, both an **absent field** and a **field sent as `null`** can yield Java `null`, losing the user's intent. To distinguish them, the request-handling layer must track **field presence** using a suitable structure, such as a `present` flag paired with the value, a sum type (*sealed type*), or a JSON library mechanism.

**A single `Optional<String>` cannot natively represent all three states** (“absent”, “present and `null`”, “present and string”) if those states were already merged during decoding. Design an explicit API contract before writing SQL.

## 11. Constraints and edge cases to check

| Topic | Risk of confusion | How to handle |
| --- | --- | --- |
| `NOT NULL` | Passing `NULL` expecting `DEFAULT` to fill in | Omit the column or use appropriate `DEFAULT` syntax; honor constraints |
| `UNIQUE` | Assuming multiple `NULL`s always follow the same rules as normal values | Check DBMS, constraint/index definition, and `NULL` handling |
| `CHAR` and `VARCHAR` columns | Trailing-space and empty-string handling may differ | Confirm column type, collation, and comparison rules |
| Oracle empty strings | `''` may be treated as `NULL` | Do not depend on distinguishing them if the DBMS does not support it |
| `DEFAULT CURRENT_TIMESTAMP` | Thinking Java calculates the value when the variable is `null` | Let the DBMS apply the default in the appropriate SQL statement |
| `ResultSet.getInt()` | Nullable column reads as 0 and is treated as real data | Call `wasNull()` right after the getter |
| `COUNT(column)` | Treating the result as total row count | Use `COUNT(*)` if all rows must be counted |
| `COALESCE()` | Treating the query fallback value as stored data | Distinguish display output from table values |
| Partial-update API | Merging omitted fields with `null` submissions | Track field presence and define PATCH policy |

A note on **DBMS default rules**: a default can be a dynamic expression (`CURRENT_TIMESTAMP`), a number generated from a sequence, or a static value. Only inspecting the schema tells you exactly what is assigned. A trigger can also modify values after insertion, so read-back results must be understood against all database rules.

## 12. Knowledge self-check

**Question 1.** A table has a nullable column `display_name VARCHAR(100) DEFAULT 'Anonymous'`. If `INSERT` passes `display_name = NULL`, what value does the column receive?

*Hint:* In PostgreSQL, the column stores `NULL`. `DEFAULT` does not automatically replace an explicitly passed SQL `NULL`.

**Question 2.** If `ResultSet.getInt("score")` returns 0, is the data in the DB guaranteed to be the number 0?

*Hint:* No. For nullable columns, SQL `NULL` also produces 0 from `getInt`; `wasNull()` must be called immediately after the getter.

**Question 3.** Do `WHERE name = ''` and `WHERE name IS NULL` return the same results in PostgreSQL?

*Hint:* No. The first query checks for empty strings; the second checks for SQL `NULL`.

**Question 4.** If a table has `reward_points INTEGER NOT NULL DEFAULT 0`, should you call `setNull(index, Types.INTEGER)` to request the default 0?

*Hint:* No. SQL `NULL` violates `NOT NULL`; omit the column in `INSERT` or request `DEFAULT` using DBMS syntax.

**Question 5.** Does `COUNT(display_name)` count a record where `display_name = ''`?

*Hint:* Yes, in systems like PostgreSQL because an empty string is not `NULL`.

**Question 6.** In a PATCH API, should a request without `displayName` and a request with `"displayName": null` carry the same meaning by default?

*Hint:* No. A common convention is that an omitted field means “no change”, while explicit `null` means “clear value”; define the API contract clearly.

**Question 7.** On Oracle, can you assume by default that `''` and `NULL` are stored and distinguished in a character column just like in PostgreSQL?

*Hint:* Do not assume this. Oracle typically treats zero-length character strings as `NULL`; verify with actual data and column types.

## Key takeaways

In JDBC, **SQL `NULL` is the absence of a value**, **`''` is a zero-length string** on DBMSs that distinguish it, and **`0` is an actual numeric value**. **`DEFAULT` is a schema-level rule**, usually triggered by omitting the column in `INSERT` or using appropriate `DEFAULT` syntax; it does not automatically replace an explicitly passed SQL `NULL`. When writing, use `PreparedStatement.setNull()`, `setString()`, and `setInt()` according to exact intent. When reading—especially with primitive getters—call `ResultSet.wasNull()` to distinguish `NULL` from 0. Finally, always define the business contract for omitted, empty, zero, and partial-update values, and verify DBMS/driver differences before implementation.
