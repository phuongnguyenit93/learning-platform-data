# Distinguishing SQL NULL from Primitive Default Values When Reading a ResultSet

In the **ResultSet Reading** chapter, a very common bug is reading a numeric column containing SQL `NULL` with `ResultSet.getInt(...)` and assuming the actual data is `0`. Similarly, `getBoolean(...)` returns `false` when a column is `NULL`, causing the program to confuse "unknown" with "false". If those values are used to calculate money, evaluate conditions, or update records, the application can make wrong decisions without any exception being thrown.

**JDBC (Java Database Connectivity)** is the Java API for accessing relational databases. JDBC provides two essential mechanisms to preserve the meaning of `NULL` when reading a `ResultSet`: calling **`wasNull()` immediately after a primitive getter**, or using an appropriate **object-returning getter**. This article explains the rules, Java examples, data-mapping patterns, and common pitfalls.

## 1. What Is SQL NULL?

In SQL, `NULL` represents a value that is **missing, unknown, or not applicable** in the data model. It is not synonymous with:

- The number `0`.
- The boolean value `FALSE`.
- The empty string `''`.
- A default date/time.
- A non-existent row.

Consider an illustrative table:

```sql
CREATE TABLE customer_profiles (
    profile_id   BIGINT PRIMARY KEY,
    login_count  INTEGER NULL,
    subscribed   BOOLEAN NULL,
    display_name VARCHAR(100) NULL
);

INSERT INTO customer_profiles
    (profile_id, login_count, subscribed, display_name)
VALUES
    (1, NULL, NULL, NULL),
    (2, 0, FALSE, ''),
    (3, 8, TRUE, 'Lan');
```

This is illustrative syntax for a DBMS supporting the `BOOLEAN` type and multi-row `INSERT`. Some DBMSs use different boolean representations or insert syntax; adjust for the database system in use.

The three rows carry different meanings:

| `profile_id` | `login_count` | `subscribed` | `display_name` | Meaning |
|---|---:|---|---|---|
| `1` | `NULL` | `NULL` | `NULL` | No login count, subscription status, or display name data yet |
| `2` | `0` | `FALSE` | `''` | Confirmed login count is 0, not subscribed, name is empty |
| `3` | `8` | `TRUE` | `'Lan'` | Specific values present |

DBMS-specific features may treat empty strings and `NULL` as equivalent in certain types or contexts, such as empty character strings in Oracle Database. Therefore, examples distinguishing `''` from `NULL` in string columns should be verified on the target DBMS.

In SQL, to test for `NULL`, use `IS NULL` or `IS NOT NULL`:

```sql
SELECT profile_id
FROM customer_profiles
WHERE login_count IS NULL;

SELECT profile_id
FROM customer_profiles
WHERE login_count = 0;
```

The two queries select different subsets of data. The expression `login_count = NULL` does not work like normal equality comparison because SQL uses three-valued logic: `TRUE`, `FALSE`, and `UNKNOWN`.

## 2. Why Do Primitive Getters Cause Confusion?

In Java, primitive types such as `int`, `long`, `double`, and `boolean` **cannot hold `null`**. Therefore, JDBC specifies that the corresponding getters on `ResultSet` return a placeholder value when the SQL column is `NULL`:

| `ResultSet` getter | Java return type | When SQL value is `NULL` | Valid value easily confused with it |
|---|---|---|---|
| `getByte(...)` | `byte` | `0` | Byte equal to 0 |
| `getShort(...)` | `short` | `0` | Short integer equal to 0 |
| `getInt(...)` | `int` | `0` | Integer equal to 0 |
| `getLong(...)` | `long` | `0L` | Long integer equal to 0 |
| `getFloat(...)` | `float` | `0.0f` | Floating-point number equal to 0 |
| `getDouble(...)` | `double` | `0.0d` | Floating-point number equal to 0 |
| `getBoolean(...)` | `boolean` | `false` | Boolean actually equal to FALSE |

This is the **return value of the JDBC getter** when reading `NULL`, not a claim that the stored database value was replaced with `0` or `false`.

Example:

```java
int count = resultSet.getInt("login_count");
boolean subscribed = resultSet.getBoolean("subscribed");
```

If both columns are `NULL`, the two variables above receive `0` and `false` respectively. Yet if the real data is `0` and `FALSE`, the program receives the exact same values. **Looking at primitive results alone cannot distinguish the two cases.**

### 2.1. `wasNull()` Supplies the Missing Information

`ResultSet.wasNull()` returns `true` if **the most recently read column value** was SQL `NULL`, and `false` otherwise.

```java
int rawCount = resultSet.getInt("login_count");
boolean countWasNull = resultSet.wasNull();

if (countWasNull) {
    System.out.println("Login count is unknown (SQL NULL)");
} else {
    System.out.println("Login count: " + rawCount);
}
```

For a `NULL` column, `rawCount` is `0` while `countWasNull` is `true`. For a column holding an actual `0`, `rawCount` is still `0` while `countWasNull` is `false`.

**Call order matters:** `wasNull()` describes *the getter just executed*; it takes no column name and does not inspect an arbitrary earlier column.

## 3. Calling wasNull() Immediately After the Right Getter

### 3.1. Correct Usage

```java
int loginCount = resultSet.getInt("login_count");
boolean loginCountIsNull = resultSet.wasNull();

boolean subscribed = resultSet.getBoolean("subscribed");
boolean subscribedIsNull = resultSet.wasNull();
```

Right after reading `login_count`, the application saves the `wasNull()` result before reading `subscribed`. Likewise, it checks the boolean immediately after `getBoolean(...)`.

A shorter form converts the primitive value to its Java wrapper type:

```java
int countValue = resultSet.getInt("login_count");
Integer loginCount = resultSet.wasNull() ? null : countValue;

boolean subscribedValue = resultSet.getBoolean("subscribed");
Boolean subscribed = resultSet.wasNull() ? null : subscribedValue;
```

The result preserves all cases:

| SQL column | Java value |
|---|---|
| `login_count IS NULL` | `Integer loginCount = null` |
| `login_count = 0` | `Integer loginCount = 0` |
| `login_count = 8` | `Integer loginCount = 8` |
| `subscribed IS NULL` | `Boolean subscribed = null` |
| `subscribed = FALSE` | `Boolean subscribed = false` |
| `subscribed = TRUE` | `Boolean subscribed = true` |

### 3.2. Incorrect Usage: Calling Another Getter Before wasNull()

```java
// WRONG: wasNull() here refers to subscribed, not login_count.
int loginCount = resultSet.getInt("login_count");
boolean subscribed = resultSet.getBoolean("subscribed");

if (resultSet.wasNull()) {
    // Insufficient basis to conclude login_count is NULL.
}
```

For example, if a row has `login_count = NULL` and `subscribed = FALSE`: `getInt(...)` returns `0`, `getBoolean(...)` returns `false`, and the trailing `wasNull()` reflects **the `subscribed` column**, returning `false`. The program will miss the SQL `NULL` in `login_count`.

### 3.3. Practical Rules

- Call `wasNull()` right after the getter you want to check, before any other column getter.
- Do not call `wasNull()` before reading any column and try to infer a result.
- Either `getInt(1)` or `getInt("login_count")` works; `ResultSet` column positions start at **1**, and the string parameter is the *column label*, typically the column name or `AS` alias.
- Each time `ResultSet.next()` advances to a new row, re-read the column and recompute its `NULL` status for that row; do not reuse flags from the previous row.
- Do not share a `ResultSet` across multiple threads and expect `wasNull()` to reflect each thread's own getter; `ResultSet` and its cursor should be owned and used within a clear scope.

## 4. Object-Returning Getters Can Represent null

Not every JDBC getter returns a primitive. Getters returning **reference types** can directly return Java `null` when the SQL column is `NULL`.

| Getter | Typical return type | When SQL is `NULL` |
|---|---|---|
| `getString(...)` | `String` | `null` |
| `getBigDecimal(...)` | `BigDecimal` | `null` |
| `getDate(...)` | `java.sql.Date` | `null` |
| `getTime(...)` | `java.sql.Time` | `null` |
| `getTimestamp(...)` | `java.sql.Timestamp` | `null` |
| `getBytes(...)` | `byte[]` | `null` |
| `getObject(...)` | `Object` | `null` |

Example:

```java
String name = resultSet.getString("display_name");

if (name == null) {
    System.out.println("SQL NULL");
} else if (name.isEmpty()) {
    System.out.println("Empty string");
} else {
    System.out.println("Display name: " + name);
}
```

Because `String` can hold `null`, `wasNull()` is not needed here to distinguish `NULL` from `""`. Similarly, `BigDecimal` preserves both the missing state and decimal precision for monetary values.

### 4.1. Using getObject(...) for Nullable Values

`getObject(int)` or `getObject(String)` returns `null` if the SQL column is `NULL`:

```java
Object rawCount = resultSet.getObject("login_count");

if (rawCount == null) {
    System.out.println("Column login_count is SQL NULL");
} else {
    System.out.println("Column has value: " + rawCount);
}
```

**Note on Java type:** `getObject(...)` does not guarantee the exact same object type across all drivers and DBMSs. A numeric column may map to different Java types depending on the SQL type and driver. Therefore, do not cast blindly:

```java
// May fail with ClassCastException if the driver returns another Number type.
Integer count = (Integer) resultSet.getObject("login_count");
```

When a specific Java type is needed, JDBC offers the typed overload:

```java
Integer loginCount = resultSet.getObject("login_count", Integer.class);
Boolean subscribed = resultSet.getObject("subscribed", Boolean.class);
```

With a driver supporting the corresponding conversion, an SQL `NULL` column yields Java `null`. However, **support for `getObject(column, Class<T>)` and conversions to `Integer`/`Boolean` depends on the driver, DBMS, and column type**. The method can throw `SQLException`, including `SQLFeatureNotSupportedException`, when the conversion is unsupported.

For broad compatibility, **`getInt(...)` followed by `wasNull()`** remains a reliable choice when interpreting nullable integer columns.

### 4.2. Do Not Use Primitive Types for Genuinely Nullable Properties

A DTO with only `int` cannot distinguish `NULL` from `0`:

```java
// Design that loses the "unknown" meaning.
record IncompleteProfile(long id, int loginCount, boolean subscribed) {}

// Design that preserves SQL NULL.
record Profile(long id, Integer loginCount,
               Boolean subscribed, String displayName) {}
```

The `record` example requires Java 16+; on older Java versions, use a class with corresponding wrapper fields. A field that cannot be `NULL` in the schema and has a `NOT NULL` constraint may use a primitive; only use wrappers when a missing value has business meaning.

## 5. Complete Example: Reading Row by Row and Mapping to a DTO

Assume the `customer_profiles` table has been created as in section 1 and the application has a JDBC-configured `DataSource`. The code below reads all three nullable columns and preserves every data state.

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;

public final class ProfileReader {

    // Java 16+; replace with a class if the project runs on older Java.
    public record Profile(
            long id,
            Integer loginCount,
            Boolean subscribed,
            String displayName) {}

    public static List<Profile> loadProfiles(DataSource dataSource)
            throws SQLException {
        String sql = """
                SELECT profile_id, login_count, subscribed, display_name
                FROM customer_profiles
                ORDER BY profile_id
                """;

        List<Profile> profiles = new ArrayList<>();

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql);
             ResultSet result = statement.executeQuery()) {

            while (result.next()) {
                // profile_id is PRIMARY KEY NOT NULL.
                long id = result.getLong("profile_id");

                // Primitive getter: save wasNull() immediately after each read.
                int rawCount = result.getInt("login_count");
                Integer loginCount = result.wasNull() ? null : rawCount;

                boolean rawSubscribed = result.getBoolean("subscribed");
                Boolean subscribed =
                        result.wasNull() ? null : rawSubscribed;

                // Object getter: null represents SQL NULL.
                String displayName = result.getString("display_name");

                profiles.add(new Profile(
                        id, loginCount, subscribed, displayName));
            }
        }

        return profiles;
    }
}
```

This snippet uses Java 16+ for `record` and Java 15+ for text blocks. On older Java, write the DTO as a class and pass the SQL query as a normal string. In a real application, `DataSource` must point to a database containing the illustrative table and data.

With the three sample rows, expected mapping results:

| `id` | `loginCount` (Java) | `subscribed` (Java) | `displayName` (Java) |
|---|---|---|---|
| `1` | `null` | `null` | `null` |
| `2` | `0` | `false` | `""` (if the DBMS distinguishes empty string from `NULL`) |
| `3` | `8` | `true` | `"Lan"` |

When using this DTO in the service layer, you can handle states clearly:

```java
ProfileReader.Profile profile = profiles.get(0);

if (profile.loginCount() == null) {
    // No statistical data yet: do not claim the customer logged in 0 times.
}

if (profile.subscribed() == null) {
    // Subscription status is unknown.
} else if (profile.subscribed()) {
    // Subscribed is TRUE.
} else {
    // Confirmed FALSE.
}
```

**Do not write `profile.subscribed() == false`** if the field is a nullable `Boolean`: comparing against the literal `false` can auto-unbox and throw `NullPointerException`. Use `Boolean.TRUE.equals(profile.subscribed())` when you only want to test for `TRUE`, or branch explicitly as shown above when distinguishing all three states.

## 6. SQL NULL Differs from Schema DEFAULT

There are two layers of "default values" to distinguish:

1. **SQL DEFAULT**: the column rule applied when an `INSERT` omits the column's value or uses the `DEFAULT` keyword per DBMS syntax.
2. **Value returned by a JDBC getter when encountering SQL NULL**: `0` / `false` for primitive getters. That value **does not alter the stored data**.

Example:

```sql
CREATE TABLE counters (
    counter_id BIGINT PRIMARY KEY,
    total_count INTEGER DEFAULT 5
);

-- total_count omitted: the schema default is typically applied.
INSERT INTO counters (counter_id) VALUES (1);

-- Explicit NULL passed: column is nullable so NULL is stored.
INSERT INTO counters (counter_id, total_count) VALUES (2, NULL);

-- Actual 0 passed.
INSERT INTO counters (counter_id, total_count) VALUES (3, 0);
```

Conceptual result of `SELECT counter_id, total_count FROM counters`:

| ID | `total_count` in DB | `getInt(...)` | `wasNull()` |
|---|---|---:|---|
| `1` | `5` | `5` | `false` |
| `2` | `NULL` | `0` | `true` |
| `3` | `0` | `0` | `false` |

If `NOT NULL` is also declared, inserting `NULL` is generally rejected according to DBMS rules and SQL mode settings. Do not assume the DBMS automatically substitutes the default for `NULL`.

In Java, an unassigned `int` variable follows different initialization rules depending on whether it is a **field** or a **local variable**: primitive fields receive Java's default value (such as `0`), whereas local variables must be assigned before use. Those rules are not SQL `DEFAULT` rules and do not determine the value of a `ResultSet` column.

## 7. COALESCE and Intentionally Replacing SQL NULL with Another Value

Sometimes business logic genuinely wants to treat `NULL` as `0`. You can make that choice in SQL with `COALESCE`:

```sql
SELECT
    profile_id,
    COALESCE(login_count, 0) AS login_count_for_display
FROM customer_profiles;
```

In that case, right in the **query result**, `login_count_for_display` no longer distinguishes `NULL` from `0` in the source data. `ResultSet.getInt("login_count_for_display")` reads the `0` produced by SQL and `wasNull()` will be `false` for that column.

This is a valid choice when you only need to display a total with a clear fallback, but unsuitable if the application needs to distinguish "not yet tracked" from "tracked and equal to 0".

You can also apply the default in the Java layer:

```java
int raw = resultSet.getInt("login_count");
Integer nullableCount = resultSet.wasNull() ? null : raw;

// Only at the business point where NULL is explicitly treated as 0:
int countForDisplay = nullableCount == null ? 0 : nullableCount;
```

Preserving the nullable value until the business decision requires substitution avoids losing information prematurely.

## 8. Advanced Situations Where the Meaning of NULL Is Easily Lost

### 8.1. LEFT JOIN: Unmatched Rows and NULL Columns

With `LEFT JOIN`, columns from the right-hand table are `NULL` when no matching row exists. Example:

```sql
SELECT c.customer_id,
       p.profile_id AS joined_profile_id,
       p.login_count
FROM customers AS c
LEFT JOIN customer_profiles AS p
    ON p.profile_id = c.customer_id;
```

Seeing `getInt("login_count") == 0` **does not tell you** whether the customer has no profile, has a profile with `login_count = NULL`, or has a profile with `login_count = 0`.

To distinguish them:

```java
long joinedProfileId = resultSet.getLong("joined_profile_id");
boolean profileMissing = resultSet.wasNull();

int countValue = resultSet.getInt("login_count");
Integer loginCount = resultSet.wasNull() ? null : countValue;

if (profileMissing) {
    // No matching profile record on the right side of the JOIN.
} else if (loginCount == null) {
    // Profile record exists, but login_count column is NULL.
} else {
    // Profile exists and login count is known, possibly 0.
}
```

The example assumes `customer_profiles.profile_id` is a non-`NULL` primary key. Reading only a nullable column after a `LEFT JOIN` is insufficient to determine whether a right-hand row exists.

### 8.2. Aggregate Functions Can Return SQL NULL

In SQL, `COUNT(*)` returns the row count, including `0` for an empty overall result under an ungrouped query. By contrast, `SUM` and `AVG` can return `NULL` if there are no valid numeric values to aggregate:

```sql
SELECT SUM(login_count) AS total_logins
FROM customer_profiles
WHERE profile_id > 100000;
```

When no rows match the condition, `SUM(login_count)` typically returns one row with the value `NULL`. Calling `getLong("total_logins")` without checking `wasNull()` turns "no data to sum" into `0`.

```java
long total = resultSet.getLong("total_logins");
Long nullableTotal = resultSet.wasNull() ? null : total;
```

For sums of decimals or numbers that may exceed `long`, read into `BigDecimal` or an appropriate type instead of defaulting to integer casting.

### 8.3. Choosing Getters Compatible with the SQL Type

`getInt(...)` is not always suitable for numeric columns, because SQL `BIGINT` can overflow `int`, `DECIMAL` can have fractional parts, and drivers differ in conversion rules. Pick a getter matching the data:

- `INTEGER` → `getInt(...)` + `wasNull()` or `getObject(..., Integer.class)` if supported by the driver.
- `BIGINT` → `getLong(...)` + `wasNull()` or the corresponding wrapper type.
- `DECIMAL` for money → `getBigDecimal(...)`, receiving `null` directly on SQL `NULL`.
- `BOOLEAN` → `getBoolean(...)` + `wasNull()`, provided the DBMS/driver maps booleans as expected.
- Strings → `getString(...)`; dates/times → object getters matching the temporal type.

If the SQL type or conversion is incompatible, the driver may throw `SQLException`. `wasNull()` handles detecting `NULL`; it **does not fix precision loss or type-conversion errors**.

## 9. Testing Three States Instead of Two

If a property can be `NULL`, the test suite should cover at least:

1. **SQL NULL** — verify the primitive getter returns the default, `wasNull() == true`, and the DTO wrapper is `null`.
2. **Actual default value** (`0` or `FALSE`) — verify the getter returns the same value as the first case, but `wasNull() == false` and the DTO preserves the value.
3. **Non-default value** (e.g., `8` or `TRUE`) — verify the mapping returns the exact value.

In addition, test reading two consecutive nullable getters within the same row:

| `login_count` | `subscribed` | Expected after `getInt` | Expected after `getBoolean` |
|---|---|---|---|
| `NULL` | `FALSE` | `0`, `wasNull = true` | `false`, `wasNull = false` |
| `0` | `NULL` | `0`, `wasNull = false` | `false`, `wasNull = true` |
| `8` | `TRUE` | `8`, `wasNull = false` | `true`, `wasNull = false` |

This test set is especially effective at catching bugs where `wasNull()` is called **after another column's getter**. Integration tests should run on the target driver and DBMS, particularly for boolean columns simulated as numbers or strings by a DBMS.

## 10. Common Mistakes and Fixes

| Wrong code or assumption | Problem | Fix |
|---|---|---|
| `getInt("score") == 0` means score is 0 | May be SQL `NULL` | Call `wasNull()` right after `getInt(...)` |
| `!getBoolean("active")` means value is `FALSE` | May be SQL `NULL` | Use `wasNull()` and `Boolean` if three states are needed |
| Calling `wasNull()` after reading another column | Checks the wrong column | Save `wasNull()` immediately after the getter being checked |
| Direct cast `(Integer) getObject(...)` | Driver may return another `Number` type | Use an appropriate getter or driver-supported conversion |
| DTO uses `int` for a nullable column | Loses missing-value information | Use `Integer` or a clear domain model |
| Using `COALESCE(nullable_col, 0)` everywhere | Loses distinction between `NULL` and `0` | Only use when business logic intentionally picks a default |
| Assuming `DEFAULT 5` turns every `NULL` into 5 | `DEFAULT` and `NULL` have different semantics | Review `INSERT`, constraints, and DBMS rules |
| Seeing `rs.next()` return `false` and thinking a column is `NULL` | No row exists to read | Distinguish "record not found" from "column in row is NULL" |
| Reading `BIGINT` with `getInt(...)` | Risk of type overflow | Choose `getLong(...)` or a matching data type |
| Using wrapper `Boolean` directly in `if (value)` | Unboxing `null` can cause NPE | Check `null` or use `Boolean.TRUE.equals(value)` first |

## 11. Self-Check Exercises

**Question 1.** The `login_count` column contains SQL `NULL`. What does `rs.getInt("login_count")` return, and what do you call to know whether it was actually `NULL`?

**Answer:** `getInt(...)` returns `0`. Call `rs.wasNull()` **immediately after** `getInt(...)`; a `true` result indicates the column was SQL `NULL`.

**Question 2.** The `subscribed` column holds an actual `FALSE`. What are the results of `getBoolean(...)` and `wasNull()`?

**Answer:** `false` and `false`, respectively; if the SQL column were `NULL`, `getBoolean(...)` would also be `false`, but `wasNull()` would be `true`.

**Question 3.** After `getInt("login_count")`, the program calls `getString("display_name")` and then `wasNull()`. Which column is this flag checking?

**Answer:** `display_name`, because it was the most recently read value.

**Question 4.** Can you use `Integer count = rs.getObject("login_count", Integer.class)` to receive Java `null`?

**Answer:** Yes, when the driver supports that conversion; verify against the actual driver/DBMS. A widely portable alternative is `getInt(...)` followed by `wasNull()`.

**Question 5.** Is a numeric column's `DEFAULT 5` the value `getInt(...)` returns when the SQL column is `NULL`?

**Answer:** No. `DEFAULT` affects how values are assigned when writing data per SQL syntax, whereas `getInt(...)` returns `0` when reading SQL `NULL`.

**Question 6.** Why might a `LEFT JOIN` require checking the right-hand table's primary key as well?

**Answer:** Because a `NULL` value in a right-hand data column can result either from **no matching row** or from **a matching row where that specific column is `NULL`**. A non-nullable primary key distinguishes the two cases.

**Question 7.** Should `COUNT(*)` and `SUM(amount)` both be read as guaranteed non-`NULL`?

**Answer:** No. `COUNT(*)` returns a non-`NULL` count under standard SQL semantics; `SUM(amount)` can return SQL `NULL` when there are no numeric values to aggregate.

## 12. Key Takeaways

In JDBC, **`0` and `false` may be real values or merely what primitive getters return when SQL is `NULL`**. To tell them apart, call **`ResultSet.wasNull()` immediately after the primitive getter**, or use an object-returning getter and an appropriate nullable Java model. Only replace `NULL` with a default when business logic genuinely requires it; preserving true data semantics makes queries, statistics, and business processing far more reliable.
