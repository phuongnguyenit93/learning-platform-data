# Mapping a Row to an Immutable Object or Java Record in JDBC

When querying a database with **JDBC**, a Java application receives data as a `ResultSet`: a cursor iterating over rows whose values are read by column name or index. Most business logic should not depend directly on `ResultSet`, because that cursor is tied to the connection, the SQL statement, and the JDBC resource lifecycle. Instead, applications typically **map each row into a strongly typed Java object**.

For read-only data, an **immutable object** or **Java record** is a natural choice: the data is fixed upon construction, can safely leave the `try-with-resources` block, and cannot be arbitrarily mutated by callers holding references to it. This lesson focuses on writing explicit mappings using standard APIs—`DataSource`, `PreparedStatement`, `ResultSet`, and `SQLException`—without an ORM library.

After this lesson, you should be able to:

- Design a `record` or `final` class to represent a result row.
- Write a `mapRow(ResultSet)` method that converts SQL columns into appropriately typed Java fields.
- Handle `NULL`, column aliases, numeric types, and dates intentionally.
- Separate mapping code from query execution code, ensuring data remains usable after `ResultSet` closes.
- Recognize limitations when queries return many rows, involve `JOIN` relationships, or handle large data volumes.

## 1. From SQL row to Java object

A JDBC query follows these steps:

```text
Parameterized SQL
      |
PreparedStatement.executeQuery()
      |
ResultSet  -- next() -->  Current row
                              |
                           mapRow(rs)
                              |
                     Immutable AccountRow
                              |
                     Business logic / API
```

`ResultSet` is not a pre-populated list of objects. Initially, the cursor is positioned **before the first row**. Only after `rs.next()` returns `true` do methods such as `getLong`, `getString`, and `getBigDecimal` read the columns of the current row. `next()` returns `false` when no rows remain.

A **row mapping** function typically looks like this:

```java
static AccountRow mapRow(ResultSet rs) throws SQLException {
    // Called when rs is pointing at a valid row.
    // Reads all required columns and creates a Java value independent of ResultSet.
}
```

The mapping function receives a `ResultSet` positioned at **exactly one row**. It does not call `next()`, does not close the `ResultSet`, does not run another query, and does not retain a reference to the connection. The query layer is responsible for row iteration and resource management; the mapping layer is responsible for reading columns and constructing objects.

**Running example:** a customer account management application with balance, active status, and registration date. Sample table:

```sql
CREATE TABLE customer_account (
    account_id    BIGINT PRIMARY KEY,
    display_name  VARCHAR(120) NOT NULL,
    email         VARCHAR(255) NOT NULL,
    balance       DECIMAL(12, 2) NOT NULL,
    active        BOOLEAN NOT NULL,
    registered_on DATE NOT NULL,
    closed_on     DATE NULL
);
```

This DDL uses common SQL types for illustration; exact type names and syntax details may vary across PostgreSQL, MySQL, SQL Server, Oracle, or other DBMSs. The key design point is: `account_id`, `display_name`, `email`, `balance`, `active`, and `registered_on` **cannot be `NULL`**, whereas `closed_on` can be `NULL` if the account has not been closed.

## 2. Using a Java record for immutable data

A Java **record** (finalized in Java 16) declares a group of data components and automatically generates a canonical constructor, accessor methods, `equals`, `hashCode`, and `toString`. Record component fields are `private final`; records have no setters to change those components after initialization.

Example in `AccountRow.java`:

```java
import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.Objects;

public record AccountRow(
        long id,
        String displayName,
        String email,
        BigDecimal balance,
        boolean active,
        LocalDate registeredOn,
        LocalDate closedOn) {

    // Compact constructor: validates the data contract when creating the record.
    public AccountRow {
        Objects.requireNonNull(displayName, "displayName");
        Objects.requireNonNull(email, "email");
        Objects.requireNonNull(balance, "balance");
        Objects.requireNonNull(registeredOn, "registeredOn");
        // closedOn is allowed to be null because the corresponding SQL column allows NULL.

        if (displayName.isBlank()) {
            throw new IllegalArgumentException("displayName must not be blank");
        }
    }
}
```

Usage:

```java
AccountRow row = new AccountRow(
        1001L,
        "Nguyễn An",
        "an@example.test",
        new BigDecimal("1250.00"),
        true,
        LocalDate.of(2026, 1, 15),
        null);

System.out.println(row.id());          // 1001
System.out.println(row.displayName()); // Nguyễn An
System.out.println(row.balance());     // 1250.00
System.out.println(row.closedOn());    // null: account is not closed
```

Record accessor methods are named **`id()`**, **`displayName()`**, etc., rather than following the `getId()` or `getDisplayName()` convention. `new AccountRow(...)` requires all components in the exact order and types of the constructor. JDBC **does not automatically match** SQL columns to a record merely because their names are similar; we must write the mapping or use a dedicated mapping tool.

In this example, `String`, `BigDecimal`, and `LocalDate` are all immutable types, so an `AccountRow` cannot be modified from outside via its component values once created. Validating `NOT NULL` invariants in the constructor helps catch data or query mismatches with the Java contract early. Business rules such as "balance must not be negative" should only be put in the constructor if they are **truly** system invariants; do not assume every account forbids negative balances.

### Records are shallowly immutable

**A record does not automatically turn mutable components into deeply immutable data.** For `List`, `Map`, arrays, or mutable objects, you must proactively make defensive copies or use immutable types.

```java
import java.util.List;
import java.util.Objects;

public record AccountTags(long accountId, List<String> tags) {
    public AccountTags {
        tags = List.copyOf(Objects.requireNonNull(tags, "tags"));
    }
}
```

`List.copyOf` creates a list that cannot be modified via the list API and protects its structure from mutations to the input list; full data immutability also depends on whether the elements themselves are immutable. Arrays must be copied both on input **and** when returned via the accessor. Therefore, prefer value types such as `String`, `BigDecimal`, and `java.time.LocalDate` to describe read-only records.

## 3. Writing a single-row mapping function from ResultSet

A query can select multiple columns and use **aliases** to keep result column names stable:

```sql
SELECT
    account_id AS id,
    display_name,
    email,
    balance,
    active,
    registered_on,
    closed_on
FROM customer_account
WHERE account_id = ?;
```

In JDBC, `getXxx(String)` methods look up by **column label**. With `AS id`, the first column has label `id`; map it using `rs.getLong("id")`, instead of relying on the original name `account_id`. If a column name appears multiple times in a `JOIN` result, use distinct aliases to avoid reading the wrong column.

Mapping function for the record above:

```java
import java.sql.Date;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.LocalDate;

private static AccountRow mapRow(ResultSet rs) throws SQLException {
    return new AccountRow(
            rs.getLong("id"),
            rs.getString("display_name"),
            rs.getString("email"),
            rs.getBigDecimal("balance"),
            rs.getBoolean("active"),
            readLocalDate(rs, "registered_on"),
            readLocalDate(rs, "closed_on"));
}

private static LocalDate readLocalDate(ResultSet rs, String label)
        throws SQLException {
    Date date = rs.getDate(label);
    return date == null ? null : date.toLocalDate();
}
```

`rs.getBigDecimal("balance")` preserves `DECIMAL` data in exact decimal form without passing through `double`. `rs.getDate(...)` returns `java.sql.Date`; converting to `LocalDate` lets the Java model use an immutable date type. When `closed_on` is `NULL`, `getDate` returns `null`, so `readLocalDate` also returns `null`.

Modern JDBC drivers often support mapping SQL `DATE` directly to `LocalDate` via `rs.getObject("registered_on", LocalDate.class)` under JDBC 4.2. If a driver does not support that specific type conversion, use `getDate(...).toLocalDate()` as shown and verify on the target DBMS. For `TIMESTAMP`, choose `LocalDateTime`, `Instant`, or `OffsetDateTime` accurately based on whether the data carries timezone semantics; do not assume every timestamp represents a UTC instant.

### Common reading patterns

| SQL column type | Recommended Java type | Typical read call | Points to note |
| --- | --- | --- | --- |
| `BIGINT NOT NULL` | `long` | `rs.getLong("id")` | If the column can be `NULL`, a primitive type cannot represent it |
| `VARCHAR` / `CHAR` | `String` | `rs.getString("name")` | May return `null` when SQL is `NULL` |
| `DECIMAL` / `NUMERIC` | `BigDecimal` | `rs.getBigDecimal("balance")` | Avoid going through `float` or `double` for money |
| `BOOLEAN NOT NULL` | `boolean` | `rs.getBoolean("active")` | `NULL` is read as `false` unless checked with `wasNull()` |
| `DATE` | `LocalDate` | `rs.getDate("day").toLocalDate()` | Must handle `null` before calling `toLocalDate()` |
| `TIMESTAMP` | Depends on domain | `getTimestamp` or typed `getObject` | Consider timezone semantics and driver support |

## 4. Placing the mapping in a JDBC repository

`DataSource` provides connections; `PreparedStatement` executes parameterized SQL; `ResultSet` supplies rows. The repository holds this responsibility, while the record holds only data. Full example in `AccountRepository.java` (using the `AccountRow` defined earlier):

```java
import java.sql.Connection;
import java.sql.Date;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.Optional;
import javax.sql.DataSource;

public final class AccountRepository {
    private final DataSource dataSource;

    public AccountRepository(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource, "dataSource");
    }

    public Optional<AccountRow> findById(long id) throws SQLException {
        String sql = """
                SELECT account_id AS id, display_name, email, balance,
                       active, registered_on, closed_on
                FROM customer_account
                WHERE account_id = ?
                """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, id);

            try (ResultSet rs = statement.executeQuery()) {
                if (!rs.next()) {
                    return Optional.empty();
                }
                return Optional.of(mapRow(rs));
            }
        }
    }

    public List<AccountRow> findActiveSince(LocalDate startDate)
            throws SQLException {
        Objects.requireNonNull(startDate, "startDate");

        String sql = """
                SELECT account_id AS id, display_name, email, balance,
                       active, registered_on, closed_on
                FROM customer_account
                WHERE active = ? AND registered_on >= ?
                ORDER BY account_id
                """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setBoolean(1, true);
            statement.setDate(2, Date.valueOf(startDate));

            try (ResultSet rs = statement.executeQuery()) {
                List<AccountRow> rows = new ArrayList<>();
                while (rs.next()) {
                    rows.add(mapRow(rs));
                }
                return List.copyOf(rows);
            }
        }
    }

    private static AccountRow mapRow(ResultSet rs) throws SQLException {
        return new AccountRow(
                rs.getLong("id"),
                rs.getString("display_name"),
                rs.getString("email"),
                rs.getBigDecimal("balance"),
                rs.getBoolean("active"),
                readLocalDate(rs, "registered_on"),
                readLocalDate(rs, "closed_on"));
    }

    private static LocalDate readLocalDate(ResultSet rs, String label)
            throws SQLException {
        Date date = rs.getDate(label);
        return date == null ? null : date.toLocalDate();
    }
}
```

Key steps:

1. `findById` calls `rs.next()` **once** to look up the row; returns `Optional.empty()` if there is no row. The primary key column guarantees at most one row for this query.
2. `findActiveSince` calls `rs.next()` in a `while` loop, builds a new `AccountRow` for **each** row, and returns an unmodifiable `List`.
3. `mapRow` reads only the columns of the current row, so the same method can be reused across queries sharing **the same column and alias contract**.
4. `ResultSet`, `PreparedStatement`, and `Connection` are all closed by `try-with-resources`, even if a `SQLException` or record construction error occurs. With a connection-pooled `DataSource`, `close()` typically returns the connection to the pool.
5. `AccountRow` is a value independent of `ResultSet`, so `row.balance()` or `row.registeredOn()` can still be read after the repository method returns.

The code above uses Java 17 or newer (for `record` and text blocks `"""`). On Java 16, SQL can be written using standard strings; on older Java versions, use an immutable class instead of a record. The `SQL WHERE` clause uses `?` placeholders to pass typed parameters via JDBC and avoid concatenating external input directly into SQL strings.

If the application needs multiple operations in the **same transaction**, do not let each repository method open its own connection and assume they share a transaction. Instead, pass a transaction-managed `Connection` into the query methods and keep `commit`/`rollback` responsibility in the caller layer. The principle of decoupling `mapRow` from connection lifecycles remains the same.

## 5. Handling SQL NULL without losing information

SQL `NULL` means "no value". Primitive getters on `ResultSet` behave in ways that easily cause confusion:

- `getLong`, `getInt` return `0` if the column is `NULL`.
- `getBoolean` returns `false` if the column is `NULL`.
- `getString`, `getBigDecimal`, `getDate`, and other reference-type getters may return `null`.

Therefore, **only use `long`, `int`, and `boolean` when the corresponding column is guaranteed `NOT NULL`**. If the column is nullable, use wrapper types (`Long`, `Integer`, `Boolean`) and check `wasNull()` immediately after the primitive getter.

```java
static Long nullableParentId(ResultSet rs) throws SQLException {
    long value = rs.getLong("parent_account_id");
    return rs.wasNull() ? null : value;
}

static Boolean nullableApproved(ResultSet rs) throws SQLException {
    boolean value = rs.getBoolean("approved");
    return rs.wasNull() ? null : value;
}
```

`wasNull()` indicates whether **the most recently read column** was SQL `NULL`. It must be called immediately after the corresponding `getLong` or `getBoolean`, before reading another column. Some drivers support `rs.getObject("parent_account_id", Long.class)` or `rs.getObject("approved", Boolean.class)` to receive `null` directly, though you should verify type conversion support on your actual driver.

Record declarations must align with SQL nullability:

```java
// If approved in SQL can be NULL, use Boolean instead of boolean.
record ApprovalRow(long id, Boolean approved) {}
```

For `closed_on` in the main example, `LocalDate closedOn` allows `null` and the constructor explicitly documents that intent. Avoid mechanically using `Optional` as a record component: `Optional` is generally more useful as a **method return type**, such as `findById`, than as a replacement for every nullable field in a data model. Depending on API design, you can provide helper methods interpreting `closedOn == null` without losing the original SQL value.

## 6. Mapping by column name, data types, and query contracts

`ResultSet` supports two access modes:

```java
rs.getString(2);               // By 1-based column index
rs.getString("display_name"); // By column label
```

Reading by **column label** is usually easier to maintain: reordering columns in `SELECT` does not cause `mapRow` to read the wrong value. Still, the label is a **contract**: if a query changes `display_name AS name` while the mapper still calls `getString("display_name")`, the driver may throw a `SQLException` because the label is not found.

To avoid ambiguity in `JOIN` queries, use explicit aliases:

```sql
SELECT
    a.account_id AS account_id,
    a.display_name AS account_display_name,
    p.profile_id AS profile_id,
    p.display_name AS profile_display_name
FROM customer_account a
LEFT JOIN customer_profile p ON p.account_id = a.account_id;
```

In this example, if `profile_id` is needed but the right-hand table of `LEFT JOIN` has no matching row, `profile_id` will be `NULL`; read it with `getLong` followed by `wasNull()`, or with an object getter supported by the driver. Decide whether to create a nested record, mark the data as absent, or use a flat DTO depending on the query's purpose.

**Do not use `SELECT *` for a mapper that needs an explicit contract.** Naming columns explicitly avoids colliding column names in `JOIN`s, avoids loading unnecessary data, and makes the fields a mapper depends on immediately clear during code review.

### Normalization and validation during mapping

A record constructor is a reasonable place to enforce true object invariants—for instance, that a `NOT NULL` column cannot become `null` or `displayName` cannot be blank if forbidden by the application. However, separate responsibilities clearly:

- **SQL and JDBC**: select columns, execute queries, perform JDBC type conversions (`getBigDecimal`, `getDate`, ...).
- **Mapper**: bind each column to the right Java component; may apply explicit conversion rules.
- **Constructor/domain**: protect the object's invariants.
- **Service**: execute complex business rules or calculations spanning multiple records.

For example, automatically calling `trim()` on every string in the mapper might silently alter original data. Only normalize that way when there is a clear business requirement or data contract. `BigDecimal` should preserve the value read from `DECIMAL`; precision, scale, and rounding rules should be determined by business logic and schema, not applied arbitrarily on every read.

## 7. When to use an immutable class instead of a record

Records are concise and ideal for **snapshots**, **DTOs**, search result rows, or data sent to an API layer. A `final` class remains the right choice when a project uses older Java, wants to hide internal data representation, needs JavaBean-style accessor conventions, or requires richer custom constructors and methods.

Minimal immutable class example (usable on Java versions without record support):

```java
import java.util.Objects;

public final class CustomerSummary {
    private final long id;
    private final String name;

    public CustomerSummary(long id, String name) {
        this.id = id;
        this.name = Objects.requireNonNull(name, "name");
    }

    public long getId() {
        return id;
    }

    public String getName() {
        return name;
    }
}
```

Corresponding mapping:

```java
static CustomerSummary mapCustomer(ResultSet rs) throws SQLException {
    return new CustomerSummary(
            rs.getLong("customer_id"),
            rs.getString("customer_name"));
}
```

Marking the class `final` and its fields `private final` prevents field mutation after creation and prevents subclassing from altering core behavior. However, **deep immutability** still requires defensive copying when the class holds mutable references. Furthermore, the class above **does not yet provide** value-based `equals`, `hashCode`, and `toString` as a record does; if value equality is required, you must implement them appropriately. Neither a record nor an immutable class is an ORM entity with dirty tracking: changing values in Java (by creating another record) does not automatically issue an `UPDATE` statement in JDBC.

| Criterion | Java record | Immutable `final` class |
| --- | --- | --- |
| Typical purpose | DTO, DB-read value, snapshot | DTO or domain object with custom API |
| Boilerplate | Minimal; Java generates constructor/accessors/equality | More verbose; write needed members manually |
| Accessors | `row.id()` | Custom design, commonly `row.getId()` |
| Contract validation | Compact constructor / explicit constructor | Explicit constructor |
| Protecting mutable structures | Still must copy manually | Still must copy manually |
| Version requirement | Java 16+ | Usable on older Java versions |

## 8. Limitations when mapping complex results

### One row does not necessarily equal one complete domain object

`mapRow(rs)` maps **one row** to **one value**. This convention works very well for flat queries, but a one-to-many `JOIN` can repeat the same account info across multiple rows:

```text
account_id | account_name | tag
-----------+--------------+----------
1001       | Nguyễn An    | premium
1001       | Nguyễn An    | newsletter
```

If the mapper builds a complete `AccountWithTags` for each row, it will produce two objects for the same account. To construct **one** account with its list of tags, group rows by key, build an intermediate list, and create the immutable object once all rows are collected. For large datasets, consider separate queries, pagination, aggregate queries, or an appropriate SQL approach rather than unconditionally building full object graphs from every row.

### Multi-row results and memory

`findActiveSince` uses `List.copyOf(rows)` to return a list that cannot be structurally modified via the list API. This suits moderately sized result sets. If a query returns millions of rows, collecting everything into memory can cause allocation pressure. Limit results with `WHERE`, `ORDER BY`, and pagination; when incremental reading is needed, configure `fetchSize` and streaming protocols according to the capabilities of the **specific driver and DB**.

Do not return a raw `ResultSet` or a `Stream` backed by a closed `ResultSet` from a repository. If a true sequential-reading API is required, clearly design who owns and closes `Connection`, `Statement`, and `ResultSet`, as well as how reading stops on error. For many typical cases, returning a mapped `List<AccountRow>` is simpler and safer.

### N+1 queries

If `mapRow` executes extra queries to load relationships for each row, a list of 100 accounts can trigger 101 queries (1 list query + 100 detail queries). Single-row mapping should avoid extra network or database calls; load needed data at the query layer via `JOIN`, `IN`, or well-planned batch queries.

## 9. Error handling and testing the mapping boundary

Errors can arise at multiple layers:

| Error or symptom | Possible cause | Resolution |
| --- | --- | --- |
| `SQLException: column ... not found` | Mapper reads a label missing from `SELECT` | Align aliases with the columns used in the mapper |
| `NullPointerException` calling `date.toLocalDate()` | SQL `DATE` is `NULL` | Check for `null` before converting |
| `NULL` becomes `0` or `false` | Using primitive getters without calling `wasNull()` | Use wrapper types and call `wasNull()` right after the getter |
| `SQLException` during read or conversion | Driver does not support conversion or data is incompatible | Pick a compatible getter, verify on target driver and DB |
| `IllegalArgumentException` constructing record | Constructor detects a Java contract violation | Check data, SQL conditions, and domain constraints |
| `ResultSet is closed` | Attempting to read cursor after resources closed | Construct the complete object inside the open `ResultSet` scope |
| Duplicate objects after `JOIN` | One domain object spans multiple rows | Group by parent key or use a purpose-built flat DTO |
| Slow multi-row reads | Selecting too many columns, loading too many rows, or N+1 | Select only needed columns, paginate, measure on a real DB |

Test mappers against **a real database and driver** for behaviors that vary across products. A minimal test suite for `AccountRow`:

1. **Single valid row**: `findById` returns an `Optional` containing `AccountRow`, all columns map accurately, and `balance` preserves its `BigDecimal` value.
2. **Row not found**: `findById` returns `Optional.empty()`.
3. **Nullable column**: `closed_on = NULL` maps to `closedOn() == null` without error.
4. **Multiple rows**: `findActiveSince` returns the expected count, honors `ORDER BY` order, and preserves distinct row values.
5. **Wrong column label**: changing an alias in the query triggers an easily detectable error, allowing the mapper contract to be fixed.
6. **Numeric and date boundaries**: `DECIMAL(12,2)` values, past/future dates, and database-specific types are preserved as expected.
7. **Resources**: both success and failure properly close `ResultSet`, `PreparedStatement`, and `Connection`; mapped objects remain usable afterward.

Distinguish JDBC errors from validation errors: `SQLException` typically reflects query, connection, or driver-level type conversion issues; errors from a record constructor reflect the **Java object contract**. Do not swallow them into a generic exception that hides the root cause. At the application layer, translate them into appropriate domain or system exceptions with useful context while avoiding unnecessary logging of private data.

## 10. Self-check exercises

**Exercise 1 — Reading a record.** Given the query:

```sql
SELECT account_id AS id, display_name, balance
FROM customer_account
WHERE account_id = ?;
```

Design `record AccountBalance(long id, String displayName, BigDecimal balance)` and a method `mapAccountBalance(ResultSet rs)`. The method must be called **after** `rs.next()` returns `true` and read only the three labels `id`, `display_name`, and `balance`.

**Exercise 2 — Distinguishing row not found from NULL column.** Explain why `Optional.empty()` from `findById` means something different from `closedOn() == null` when a row is found.

**Hint:** The first case means no row matched the `WHERE` clause; the second case means a row exists, but an optional attribute currently has no value.

**Exercise 3 — Checking `wasNull()`.** Suppose `manager_id BIGINT NULL` is added to the query. Write how to produce `Long managerId` without turning `NULL` into `0`:

```java
long rawManagerId = rs.getLong("manager_id");
Long managerId = rs.wasNull() ? null : rawManagerId;
```

**Exercise 4 — Understanding record limits.** Why does `record GroupRow(long id, List<String> members)` not guarantee immutable data if it simply stores the passed-in list directly?

**Hint:** The input list can still be modified from elsewhere. Use `List.copyOf` in the constructor and also check element immutability.

**Exercise 5 — Designing multi-row queries.** A `LEFT JOIN` between `customer_account` and `account_tag` can produce multiple rows for the same `account_id`. Choose between a flat DTO per row or grouping all tags by `account_id` before creating an immutable object; explain your choice based on how the result will be consumed.

## Summary

Safe JDBC row mapping starts with defining the **query column contract** and the corresponding **Java data types**. The repository uses `PreparedStatement` and `ResultSet` to read rows, calls `mapRow` on each valid row, and returns a `record` or immutable class independent of the connection. Pay attention to SQL `NULL` handling, use explicit aliases, pick appropriate getters (`getBigDecimal` for `DECIMAL`, suitable date types for `DATE`), and manage resources with `try-with-resources`. When query structure goes beyond "one row, one value", organize grouping or supplemental queries intentionally rather than mixing all logic into the mapping function.
