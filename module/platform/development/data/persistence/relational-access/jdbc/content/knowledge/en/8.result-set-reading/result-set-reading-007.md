# Calling `wasNull` Immediately After the Relevant Read in JDBC

## 1. Why Is `ResultSet.wasNull()` Needed?

In **JDBC (Java Database Connectivity)**, Java applications access relational databases through interfaces such as `Connection`, `PreparedStatement`, and `ResultSet`. A `SELECT` statement can return columns that allow **SQL `NULL`**: for example, `manager_id` with no assigned manager, `discount_percent` not yet defined, or `verified` not yet recorded.

The problem arises when an application reads a nullable column using a getter that returns a **Java primitive type**. Types like `int`, `long`, `boolean`, and `double` cannot hold `null`. Under the JDBC contract, if the column being read is SQL `NULL`, those getters return default values such as `0`, `false`, or `0.0`. Looking at that value alone, the application cannot tell whether it is real data or SQL `NULL`.

`ResultSet.wasNull()` resolves this ambiguity:

```java
int managerId = rows.getInt("manager_id");
boolean missingManager = rows.wasNull(); // Call IMMEDIATELY after getInt.
```

If `manager_id` in the current row is SQL `NULL`, `getInt` returns `0` and `wasNull()` returns `true`. If the column holds an actual `0`, `getInt` still returns `0` but `wasNull()` returns `false`.

**Core rule:** `wasNull()` reports whether **the most recently read column** had an SQL `NULL` value. Therefore, when you need the result for a specific column, you must call it **immediately after that exact column's getter, before reading any other column**.

## 2. API Contract and Scope

In `java.sql.ResultSet`, the method signature is:

```java
boolean wasNull() throws SQLException;
```

| Aspect | Meaning |
| --- | --- |
| Target object | The `ResultSet` currently being iterated |
| Return value `true` | The value of **the column just read** was SQL `NULL` |
| Return value `false` | The value of the column just read was **not** SQL `NULL` |
| Exception | May throw `SQLException` on JDBC error or invalid result set state |
| Scope | Based on the last column read; **not** the status of the whole row or entire query |

You do not pass a column name or index to `wasNull()`. The relevant column is determined by the immediately preceding getter call, such as `getInt("quantity")` or `getBoolean(3)`.

Typical sequence:

```mermaid
flowchart TD
    A["ResultSet.next() → positioned on current row"] --> B["Read the target column: getInt/getLong/getBoolean/..."]
    B --> C["Call wasNull() immediately"]
    C --> D{"Is value SQL NULL?"}
    D -- "true" --> E["Represent missing data: null / Optional / business branch"]
    D -- "false" --> F["Use the value just read"]
    E --> G["Only then read another column"]
    F --> G
```

**Do not** call `wasNull()` before reading a column of the current row and assume it will inspect a particular column. The method's result is meaningful only when tied to a column read that was just performed.

## 3. Which Getters Especially Need `wasNull`?

Getters returning primitive types cannot separately express an SQL `NULL` state:

| JDBC getter | Java return type | When SQL `NULL` | Valid value that can collide |
| --- | --- | --- | --- |
| `getBoolean(...)` | `boolean` | `false` | `false` |
| `getByte(...)` | `byte` | `0` | `0` |
| `getShort(...)` | `short` | `0` | `0` |
| `getInt(...)` | `int` | `0` | `0` |
| `getLong(...)` | `long` | `0L` | `0L` |
| `getFloat(...)` | `float` | `0.0f` | `0.0f` |
| `getDouble(...)` | `double` | `0.0d` | `0.0d` |

This is why you should not pass `rows.getBoolean("verified")` directly into an `if` branch when the column allows SQL `NULL` and business logic needs to distinguish **not yet verified** from **verified false**.

Getters returning **reference types** such as `getString`, `getBigDecimal`, `getDate`, `getTimestamp`, `getBytes`, and `getObject` can return Java `null` for SQL `NULL`. In those cases the application can check the returned reference directly; `wasNull()` is still valid if you want to query SQL NULL status explicitly.

Example:

```java
String nickname = rows.getString("nickname");
if (nickname == null) {
    System.out.println("No nickname yet");
}
```

By contrast:

```java
int score = rows.getInt("score");
if (score == 0) {
    // NOT enough: is score actually 0 or SQL NULL?
}
```

It is precisely because both cases produce `0` that `wasNull()` is necessary.

## 4. Simple Example: Distinguishing `0` from SQL `NULL`

Suppose the `employees` table stores remaining vacation days; `remaining_days` can contain `0` or SQL `NULL`:

```sql
-- Illustrative schema; adjust syntax to your DBMS.
CREATE TABLE employees (
    id BIGINT PRIMARY KEY,
    full_name VARCHAR(150) NOT NULL,
    remaining_days INTEGER NULL,
    verified BOOLEAN NULL,
    manager_id BIGINT NULL
);
```

Sample data:

| `id` | `full_name` | `remaining_days` | `verified` | `manager_id` |
| --- | --- | --- | --- | --- |
| 101 | An | `0` | `false` | SQL `NULL` |
| 102 | Bình | SQL `NULL` | SQL `NULL` | `101` |
| 103 | Chi | `7` | `true` | `101` |

When reading An's and Bình's rows with `getInt("remaining_days")`, **both** yield Java `0`. However:

```java
int days = rows.getInt("remaining_days");
boolean daysMissing = rows.wasNull();

if (daysMissing) {
    System.out.println("Remaining vacation days not determined");
} else {
    System.out.println("Remaining vacation days: " + days);
}
```

For An, `daysMissing == false` and `days == 0`, meaning **0 days remaining has been confirmed**. For Bình, `daysMissing == true`, meaning **no data exists yet**. The two states must be displayed and processed differently.

## 5. Complete Java Example: Mapping a Nullable Row

The code below reads an employee list via JDBC. It preserves missing-data information using boxed types `Integer`, `Boolean`, and `Long`. Columns are selected with clear names, and `wasNull()` is checked **immediately after each primitive getter**.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;
import javax.sql.DataSource;

public final class EmployeeReader {
    private final DataSource dataSource;

    public EmployeeReader(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public List<EmployeeView> findAll() throws SQLException {
        String sql = """
            SELECT id, full_name, remaining_days, verified, manager_id
            FROM employees
            ORDER BY id
            """;

        List<EmployeeView> employees = new ArrayList<>();

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql);
             ResultSet rows = statement.executeQuery()) {

            while (rows.next()) {
                long id = rows.getLong("id"); // id is PRIMARY KEY NOT NULL.
                String name = rows.getString("full_name");

                int rawDays = rows.getInt("remaining_days");
                boolean daysMissing = rows.wasNull(); // Matches remaining_days.
                Integer days = daysMissing ? null : rawDays;

                boolean rawVerified = rows.getBoolean("verified");
                boolean verifiedMissing = rows.wasNull(); // Matches verified.
                Boolean verified = verifiedMissing ? null : rawVerified;

                long rawManagerId = rows.getLong("manager_id");
                boolean managerMissing = rows.wasNull(); // Matches manager_id.
                Long managerId = managerMissing ? null : rawManagerId;

                employees.add(new EmployeeView(
                    id, name, days, verified, managerId
                ));
            }
        }
        return employees;
    }

    public static final class EmployeeView {
        public final long id;
        public final String name;
        public final Integer remainingDays;
        public final Boolean verified;
        public final Long managerId;

        public EmployeeView(long id, String name,
                Integer remainingDays, Boolean verified, Long managerId) {
            this.id = id;
            this.name = name;
            this.remainingDays = remainingDays;
            this.verified = verified;
            this.managerId = managerId;
        }
    }
}
```

The snippet assumes `DataSource` is configured, the `employees` table exists, and the driver supports the corresponding column types. `try-with-resources` closes `ResultSet`, `PreparedStatement`, and `Connection` after reading completes, even if an error occurs.

Note the three nullable reads in the example:

1. Read `remaining_days` with `getInt`, then call `wasNull()`, and only then convert `int` to `Integer` or `null`.
2. Read `verified` with `getBoolean`, call `wasNull()` before reading the next column, and preserve all three states `true`, `false`, `null`.
3. Read `manager_id` with `getLong`, call `wasNull()` immediately after the getter, and retain the nullable `Long` value.

Because `id` is declared `PRIMARY KEY NOT NULL`, the example reads `id` as a primitive `long` without saving `wasNull`. For any column that **can be nullable**, choosing a primitive Java type must be carefully weighed.

## 6. Critical Mistake: Reading Another Column Before Calling `wasNull`

Consider this **wrong** code:

```java
// WRONG: wasNull() here checks full_name, not remaining_days.
int days = rows.getInt("remaining_days");
String name = rows.getString("full_name");
boolean daysMissing = rows.wasNull();
```

`wasNull()` on the last line asks whether **`full_name`, which was just read**, had SQL `NULL`. If `full_name` is non-nullable, the result will almost always be `false` even when `remaining_days` is `NULL`. The application may turn missing data into `0` and make wrong decisions.

The right way:

```java
int days = rows.getInt("remaining_days");
boolean daysMissing = rows.wasNull(); // Check immediately after days getter.

String name = rows.getString("full_name"); // Read other column afterward.
```

**JDBC does not maintain a per-column list of `wasNull` statuses** for the application to retrieve later. Only information about the most recent column read is available. To avoid mistakes, keep each `getXxx(...)` and its `wasNull()` call right next to each other within a few lines.

## 7. Second Mistake: Calling `wasNull` After Two Primitive Getters

Suppose you need to read both login count and verification status:

```java
// WRONG: only determines the NULL status of verified.
int loginCount = rows.getInt("login_count");
boolean verified = rows.getBoolean("verified");
boolean wasNull = rows.wasNull();
```

The trailing `wasNull` relates only to `verified`. If `login_count` is `NULL` while `verified` is genuinely `false`, `wasNull` will be `false`; the fact that `login_count` was missing is lost.

Right:

```java
int loginCount = rows.getInt("login_count");
boolean loginCountMissing = rows.wasNull();

boolean verified = rows.getBoolean("verified");
boolean verifiedMissing = rows.wasNull();
```

When both nullable values need to be stored, convert them immediately to boxed types:

```java
Integer nullableLoginCount =
        loginCountMissing ? null : loginCount;
Boolean nullableVerified =
        verifiedMissing ? null : verified;
```

Each column gets its own result to avoid confusion. `login_count` and `verified` in this snippet are examples of nullable columns in an application table, not necessarily belonging to the `employees` schema from the earlier section.

## 8. The Boolean Case: `false` Does Not Necessarily Mean "No"

Booleans are often where bugs hide most silently. Suppose a `consent_granted BOOLEAN NULL` column has three business meanings:

| SQL value | `getBoolean` result | `wasNull` result | Application meaning |
| --- | --- | --- | --- |
| `TRUE` | `true` | `false` | User consented |
| `FALSE` | `false` | `false` | User declined |
| `NULL` | `false` | `true` | Choice not yet recorded |

If you write:

```java
boolean consent = rows.getBoolean("consent_granted");
if (!consent) {
    // Does not distinguish "declined" from "no choice yet".
}
```

The application may misinterpret `NULL` as a `false` answer. For features that require distinguishing these states, use:

```java
boolean rawConsent = rows.getBoolean("consent_granted");
boolean unknown = rows.wasNull();

if (unknown) {
    System.out.println("Choice not yet recorded");
} else if (rawConsent) {
    System.out.println("Consented");
} else {
    System.out.println("Declined");
}
```

The example illustrates preserving three data states only. Rules for how to act on consent, refusal, or unknown must be defined in the business layer; `wasNull` does not decide business behavior on its own.

## 9. Reference Getters and `getObject`

With object-returning getters, Java `null` can directly represent SQL `NULL`:

```java
String nickname = rows.getString("nickname");
java.math.BigDecimal bonus = rows.getBigDecimal("bonus");
java.sql.Date terminationDate = rows.getDate("termination_date");

if (bonus == null) {
    System.out.println("No bonus value yet");
}
```

When these getters read SQL `NULL`, they return Java `null` per their getter contract. Therefore, if you only need to check for missing data, calling `wasNull()` is unnecessary. However, calling `wasNull()` **immediately after the getter** is still valid when you want to explicitly assert that the SQL column held `NULL`.

### 9.1. `getObject(columnLabel)`

`ResultSet.getObject(String)` returns an `Object` appropriate to the SQL type. For SQL `NULL`, the result is Java `null`:

```java
Object rawValue = rows.getObject("manager_id");
if (rawValue == null) {
    System.out.println("No manager assigned");
}
```

When using untyped `getObject(...)`, the **concrete Java type** chosen by the driver may vary by SQL type, DBMS, or configuration. Do not cast to `Long` just because a column looks like an integer without verifying the mapping.

### 9.2. `getObject(columnLabel, Class<T>)`

JDBC provides an overload accepting the desired Java type:

```java
// When the driver supports this mapping:
Long managerId = rows.getObject("manager_id", Long.class);
```

On drivers supporting that mapping, the result can be `Long` or Java `null` when the column is SQL `NULL`. However, **not every driver supports every type conversion** through this overload; `SQLException` or unsupported-feature errors are possibilities to account for.

For code needing broad driver compatibility, the `getLong(...)` followed by `wasNull()` pattern is explicit, easy to understand, and adheres closely to the JDBC contract.

## 10. Writing Helpers So You Never Forget the Call Order

In a repository or data-mapping class, you can wrap the `getXxx` + `wasNull` pair into a small helper:

```java
import java.sql.ResultSet;
import java.sql.SQLException;

public final class NullableResultSetReader {
    private NullableResultSetReader() {}

    public static Integer getNullableInt(
            ResultSet rows, String column) throws SQLException {
        int value = rows.getInt(column);
        return rows.wasNull() ? null : value;
    }

    public static Long getNullableLong(
            ResultSet rows, String column) throws SQLException {
        long value = rows.getLong(column);
        return rows.wasNull() ? null : value;
    }

    public static Boolean getNullableBoolean(
            ResultSet rows, String column) throws SQLException {
        boolean value = rows.getBoolean(column);
        return rows.wasNull() ? null : value;
    }
}
```

Usage:

```java
Integer days =
        NullableResultSetReader.getNullableInt(rows, "remaining_days");
Boolean verified =
        NullableResultSetReader.getNullableBoolean(rows, "verified");
Long managerId =
        NullableResultSetReader.getNullableLong(rows, "manager_id");
```

The helper guarantees that the `wasNull` call happens right after the corresponding getter and before any subsequent column read. This is a **benefit for correctness and readability**; there is no need for overly generic helpers or reflection when reading a few columns directly is already clear.

Never write a helper that "reads all columns first and checks `wasNull` afterward", because then only the very last read corresponds to `wasNull`.

## 11. Order of `ResultSet.next()` and Reads Within Each Row

`ResultSet` has a cursor pointing to the current row. Initially, the cursor sits **before the first row**. You must call `next()` to move to a valid row before calling getters.

```java
try (ResultSet rows = statement.executeQuery()) {
    while (rows.next()) {
        int quantity = rows.getInt("quantity");
        boolean quantityMissing = rows.wasNull();

        // Process current row.
        if (!quantityMissing) {
            System.out.println(quantity);
        }
    }
}
```

Each loop iteration must re-read the value and check `wasNull` for the **current row**. Never save a `wasNull` flag from a previous row and apply it to the next row; SQL `NULL` status can differ from row to row.

If the `ResultSet` is closed, the cursor is not on a valid row, or the column does not exist, calling a getter may throw `SQLException`. `wasNull` does not fix those errors. Keep all reads inside the `try-with-resources` scope and the body of `while (rows.next())` or `if (rows.next())`.

## 12. Distinguishing SQL `NULL` from Application Default Values

Some applications have a business requirement such as "if remaining vacation days are missing, display 0". That is an **application-layer transformation decision**, distinct from the underlying database value actually being 0.

Example:

```java
int days = rows.getInt("remaining_days");
boolean missing = rows.wasNull();

// Value for display, if defined by business rules.
int daysForDisplay = missing ? 0 : days;

// Source state is still preserved for other business logic.
boolean dataWasMissing = missing;
```

If `wasNull` is skipped, the system loses source information and might write `0` back over `NULL` on a subsequent update. That changes the meaning of the data without an explicit business decision.

| Data from DBMS | Java `getInt` | `wasNull` | Possible display value per chosen rule |
| --- | --- | --- | --- |
| SQL `NULL` | `0` | `true` | `0`, "Not updated", or blank depending on business rules |
| Number `0` | `0` | `false` | `0` |
| Number `5` | `5` | `false` | `5` |

Even if the first two rows both display "0" under a presentation rule, the underlying data is not equivalent.

## 13. `wasNull` and SQL Three-Valued Logic

`ResultSet.wasNull()` tells Java whether **the returned column value** was SQL `NULL`, but it is no substitute for understanding SQL `NULL` in `WHERE` expressions:

```sql
-- Find rows where manager_id has not been assigned.
SELECT id, manager_id
FROM employees
WHERE manager_id IS NULL;
```

If you write `WHERE manager_id = NULL`, the SQL comparison evaluates to `UNKNOWN`, not `TRUE`; thus it typically matches no `NULL` rows. You must use `IS NULL` or an expression with appropriate SQL semantics.

Conversely, a query can **turn SQL NULL into another value right in the SELECT**:

```sql
SELECT id,
       COALESCE(remaining_days, 0) AS display_days
FROM employees;
```

When reading `display_days`, `getInt("display_days")` may return `0` and `wasNull()` will be `false`, even if `remaining_days` in the base table is `NULL`. Reason: `wasNull` queries **the value of the expression in the query result**, not the state of the source column before `COALESCE` ran.

Similarly, `COUNT(*)` is a count value, and `SUM(...)` and `AVG(...)` have their own SQL behavior with `NULL`. If you need to preserve whether original data was missing, select an additional column or expression suited to that goal, and read it explicitly in Java.

## 14. Reading Columns by Name or by Position?

JDBC allows:

```java
int daysByName = rows.getInt("remaining_days");
boolean missingByName = rows.wasNull();

int daysByIndex = rows.getInt(3);
boolean missingByIndex = rows.wasNull();
```

In this example, index `3` makes sense if `remaining_days` actually stands third in the `SELECT` list; `ResultSet` column indices count from **1**. Both approaches share the same `wasNull` rules.

Reading by **column label** is usually easier to maintain in repositories with explicit queries, especially when using aliases:

```sql
SELECT remaining_days AS vacation_balance
FROM employees;
```

In Java:

```java
int days = rows.getInt("vacation_balance");
boolean missing = rows.wasNull();
```

Do not confuse the label `vacation_balance` with the original column name `remaining_days` once an alias is set. Choose explicit column lists and unique aliases when mapping DTOs.

## 15. Error Handling and Behavior Verification

One way to verify this lesson is to prepare test data containing **two rows that produce the same getter value yet differ in SQL NULL**. Using the declared `employees` table:

| Test case | `remaining_days` data | Expected `getInt` | Expected `wasNull` |
| --- | --- | --- | --- |
| Actual 0 | `0` | `0` | `false` |
| Unknown value | SQL `NULL` | `0` | `true` |
| Positive value | `7` | `7` | `false` |

For `verified`:

| Test case | `verified` data | Expected `getBoolean` | Expected `wasNull` |
| --- | --- | --- | --- |
| True | `TRUE` | `true` | `false` |
| False | `FALSE` | `false` | `false` |
| Unknown | SQL `NULL` | `false` | `true` |

Other useful tests include reading two consecutive nullable columns, reading multiple consecutive rows, reading aliased columns, and testing SQL with `COALESCE`. The goal is to confirm **preservation of NULL semantics**, not merely that Java code runs without throwing an exception.

Some common bugs:

| Bug | Cause | Fix |
| --- | --- | --- |
| SQL `NULL` shown as 0 or `false` | Using only primitive getters | Check `wasNull()` right after the getter |
| `wasNull` reflects another column | Another getter appeared in between | Keep `getXxx` and `wasNull` adjacent |
| Previous row's value affects next row | Reusing missing-data flag across loop iterations | Re-read and re-check on every row |
| Calling getter with no current row | Forgot `next()` or cursor passed end | Check `next()` before reading |
| Trying to read column with non-existent label | Wrong column label/alias | Match `SELECT` and column labels |
| `getObject(..., Long.class)` fails on driver | Driver lacks desired mapping support | Use `getLong` + `wasNull`, or check driver-supported types |
| `wasNull` is `false` even though source column is nullable | SQL used `COALESCE` or another expression | Inspect the value of the actual SELECT expression |

When `SQLException` occurs, you can inspect `getSQLState()`, `getErrorCode()`, and the error message to diagnose column, cursor state, or type-conversion issues. Do not assume every data-reading error is caused by a `NULL` column.

## 16. Self-Check Exercises

**Question 1.** The `remaining_days` column is SQL `NULL`. What does `getInt("remaining_days")` return, and which method do you call to know data was missing?

**Answer:** `getInt` returns `0`. Call `wasNull()` immediately after `getInt`; the result is `true` if the column just read was SQL `NULL`.

**Question 2.** Code calls `getLong("manager_id")`, then `getString("full_name")`, and finally `wasNull()`. Which column does the `wasNull` result refer to?

**Answer:** `full_name`, because it was the most recently read column. To know the status of `manager_id`, call `wasNull` immediately after `getLong("manager_id")`.

**Question 3.** `getBoolean("verified")` returns `false`. Can you conclude the SQL value is `FALSE`?

**Answer:** Not yet. The column could be SQL `NULL` or `FALSE`. Use `wasNull` to tell them apart.

**Question 4.** The `nickname` column read via `getString` returns Java `null`. Is it mandatory to call `wasNull` to detect SQL `NULL`?

**Answer:** Not mandatory if you only need to know the value is absent; reference-type getters already return Java `null` for SQL `NULL`. You may still call `wasNull` immediately after the getter if an explicit check is needed.

**Question 5.** The query `SELECT COALESCE(remaining_days, 0) AS days FROM employees` returns `0` for a row where `remaining_days` is SQL `NULL`. What do `getInt("days")` and `wasNull()` return?

**Answer:** `getInt` returns `0` and `wasNull()` is `false`, because the `COALESCE` expression already converted SQL `NULL` to `0` in the query result.

**Question 6.** To map a `manager_id BIGINT NULL` column to `Long` without depending on `getObject(..., Long.class)`, what should you do?

**Answer:** Call `long raw = rows.getLong("manager_id")`; immediately afterward call `boolean missing = rows.wasNull()`; then compute `Long managerId = missing ? null : raw`.

**Question 7.** Why is calling `wasNull()` once at the end of a row insufficient to know whether three previously read columns were SQL `NULL`?

**Answer:** Because `wasNull()` only reflects **the most recent column read**, and does not store independent status for all columns. Each primitive getter must be checked individually right after its read if nullable.

## 17. Key Takeaways

In JDBC, **`ResultSet.wasNull()` must be called immediately after the relevant getter when you need to distinguish SQL `NULL` from a primitive getter's default value**. This method inspects **the column just read**, not the entire row or a column implicitly intended by the author. When mapping relational data to Java objects, preserve all three states when required by business logic—especially for `boolean`—and consider `getObject` or reference-type getters when supported by the driver. Placing `getXxx` and `wasNull` side by side is a small habit that prevents silent bugs from turning missing data into `0` or `false`.
