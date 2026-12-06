# Checking Queries Expected to Return at Most One Record

In **JDBC (Java Database Connectivity)**, `ResultSet` lets a Java program iterate through rows returned by an SQL statement from a relational database. For list queries, applications usually loop with `while (rs.next())`. However, for queries looking up **one customer by key**, **one configuration setting by name**, or **one record by a business key pair**, the requirement may be **at most one row**.

"At most one row" means accepting **0 or 1 row** and treating **2 or more rows as a violated assumption**. This is a rule about *result cardinality*, not a rule to automatically take the first row. Calling `rs.next()` once and returning data can accidentally hide duplicate-data bugs, `JOIN` errors, or missing filter conditions in a query.

This lesson in the **ResultSet Reading** chapter explains how to check all three states `0 / 1 / >1` accurately, presents complete JDBC code, distinguishes "at most one" from "exactly one", and outlines the limits of checking in the application layer.

## 1. Clearly Defining the Result Contract

Suppose we need to find a customer by the `(tenant_id, email)` pair. By design, there may be no matching customer yet, or there may be one customer. If multiple rows match, the application needs to detect an anomaly.

| SQL rows returned | "At most one record" | "Must be exactly one record" | How the application handles it |
| --- | --- | --- | --- |
| **0** | Valid | Invalid | Return `Optional.empty()`/`null` per contract or report not found |
| **1** | Valid | Valid | Read and return the record |
| **2 or more** | Invalid | Invalid | Report a uniqueness violation; do not silently take the first row |

In modern Java applications, `Optional<T>` expresses the **0 or 1 object** contract cleanly. When business logic requires **exactly one** object, return type `T` and raise an error for both zero rows and multiple rows. These two contracts should be named and handled separately.

**Point to distinguish:** a row with an SQL `NULL` column is still **one row**. `ResultSet.next()` determines row existence; `getString(...) == null` or `getObject(...) == null` speaks only to the value of **one column**, not the number of rows.

## 2. How Does `ResultSet.next()` Work?

With a standard **forward-only** `ResultSet`, the cursor starts **before the first row**:

~~~text
Initial state:
  [before row 1] -> [row 1] -> [row 2] -> ... -> [after last row]

First next() call:
  true  -> moves to row 1
  false -> result set is empty, no row 1

Second next() call (only when the first was true):
  true  -> row 2 exists; result violates the "at most one" expectation
  false -> row 1 is the only row in the iterated result set
~~~

Therefore, it takes **at most two calls to `next()`** to check this expectation—there is no need to count all rows.

~~~mermaid
flowchart TD
    A["Execute query, obtain ResultSet"] --> B{"1st rs.next()?"}
    B -->|"false"| C["0 rows: Optional.empty()"]
    B -->|"true"| D["Read / map the first row"]
    D --> E{"2nd rs.next()?"}
    E -->|"false"| F["1 row: return object"]
    E -->|"true"| G["At least 2 rows exist: report expectation violation"]
~~~

Note that the second `next()` call **moves the cursor**. If you need to map the first row, you must do so **before** calling `next()` the second time, or store the data appropriately. You cannot assume you can rewind to the first row on every `ResultSet`.

## 3. Complete Java Example: Reading 0 or 1 Customer

Assume the `customer` table has columns `id`, `tenant_id`, `full_name`, and `email`. The method below takes a caller-managed connection, an **authenticated** tenant ID, and the email to look up.

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;
import java.util.Optional;

public final class CustomerLookup {
    private CustomerLookup() {}

    // Record requires Java 16 or later.
    public record Customer(long id, String fullName, String email) {}

    public static Optional<Customer> findAtMostOne(
            Connection connection,
            long authenticatedTenantId,
            String email
    ) throws SQLException {
        Objects.requireNonNull(connection, "connection");
        Objects.requireNonNull(email, "email");

        String sql = """
                SELECT id, full_name, email
                FROM customer
                WHERE tenant_id = ? AND email = ?
                """;

        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setLong(1, authenticatedTenantId);
            ps.setString(2, email);

            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    return Optional.empty(); // 0 rows.
                }

                // Map while cursor is still on the first row.
                Customer customer = new Customer(
                        rs.getLong("id"),
                        rs.getString("full_name"),
                        rs.getString("email")
                );

                if (rs.next()) {
                    // At least two rows exist. Do not return the first row to hide the error.
                    throw new IllegalStateException(
                            "Query returned more than one customer");
                }

                return Optional.of(customer); // Exactly 1 row.
            }
        }
    }
}
~~~

This code illustrates Java 17 (supporting `record` and text blocks). On older Java, replace `record` with a POJO and text blocks with normal strings; **the two-`rs.next()` logic stays the same**.

Design rationale:

1. `PreparedStatement` binds `tenant_id` and `email` as parameters, avoiding putting input values into SQL syntax.
2. The first `rs.next()` checks whether a row exists. A `false` result yields `Optional.empty()`.
3. When a first row exists, the application maps the needed columns before moving the cursor.
4. The second `rs.next()` checks **whether a next row exists**. If so, it throws an error for the violated expectation.
5. Only when the second `next()` returns `false` does it return `Optional.of(customer)`.
6. `try-with-resources` closes `ResultSet` and `PreparedStatement` both on `return` and when exceptions are thrown.

The method **does not close `Connection` itself**, because connection ownership belongs to the caller. If the connection came from a pool, the caller must close/return it to the pool at the appropriate business boundary.

`authenticatedTenantId` must come from a trusted authentication/authorization context. Using `PreparedStatement` prevents SQL injection in values, but does not replace access-control checks.

## 4. Why Is a Single `if (rs.next())` Not Enough?

The following snippet often appears in introductory examples:

~~~java
try (ResultSet rs = ps.executeQuery()) {
    if (rs.next()) {
        return new Customer(
                rs.getLong("id"),
                rs.getString("full_name"),
                rs.getString("email"));
    }
    return null;
}
~~~

It returns a result if a first row exists, yet **never verifies whether a second row exists**. If SQL returns five customers, the method silently returns the first one. That pattern is only appropriate when the contract is **"take any single row / the first row defined by ordering"**, or when uniqueness is guaranteed elsewhere and we do not need to detect violations here.

For an "at most one" contract, add:

~~~java
if (!rs.next()) {
    return Optional.empty();
}

Customer first = mapCustomer(rs);
if (rs.next()) {
    throw new IllegalStateException("More than one record found");
}
return Optional.of(first);
~~~

In this abbreviated snippet, `mapCustomer(rs)` is a placeholder helper mapping the current row; the complete example in the previous section writes the mapping directly. Do not treat the abbreviated snippet as a standalone compilable method.

### Avoid Using `ResultSet.getRow()` to Count Results

`rs.getRow()` returns the index of the **current row** (per the JDBC contract), not the total number of rows in the result set. While the cursor is on the first row, `getRow() == 1` still **does not prove** there is only one row.

`rs.isLast()` or moving with `rs.last()` to read the row number is also not a good default: those operations depend on result set type and driver support, and may require buffering or complex cursor movement. **Two calls to `next()`** work on the standard `TYPE_FORWARD_ONLY` type and suffice to detect two or more rows.

## 5. "At Most One" Differs from "Exactly One"

The two requirements are similar, yet behavior in the 0-row case differs:

**At most one row:** the user may not exist yet. A 0-row result is normal.

~~~java
Optional<CustomerLookup.Customer> maybeCustomer =
        CustomerLookup.findAtMostOne(connection, tenantId, email);

if (maybeCustomer.isPresent()) {
    System.out.println(maybeCustomer.get().fullName());
} else {
    System.out.println("No matching customer yet");
}
~~~

**Exactly one row:** business logic knows a configuration has already been initialized or a primary-key record must exist. Not finding it is an expectation error:

~~~java
CustomerLookup.Customer customer =
        CustomerLookup.findAtMostOne(connection, tenantId, email)
                .orElseThrow(() ->
                        new java.util.NoSuchElementException(
                                "Required customer not found"));
~~~

`findAtMostOne` still catches the multiple-row error, while `orElseThrow` handles 0 rows. In real APIs, you can expose two distinctly named methods such as `findOptional(...)` and `getRequired(...)` so callers immediately understand the contract.

Do not return `new Customer(0, "", "")` to mean "no row": ID 0 or empty strings might be valid data or cause confusion with a real record.

## 6. When Should `LIMIT 2` or `FETCH FIRST 2 ROWS ONLY` Be Used?

Calling `next()` twice **avoids** reading every row in Java. Even so, the driver or DBMS may have already started producing or transmitting large volumes of data for an SQL query returning many rows. If the DBMS supports it, capping results at **at most two rows** can reduce transfer and read work while still detecting expectation violations.

Example for PostgreSQL/MySQL/SQLite and DBMSs with matching syntax:

~~~sql
SELECT id, full_name, email
FROM customer
WHERE tenant_id = ? AND email = ?
LIMIT 2;
~~~

Example using standard SQL syntax supported by some DBMSs:

~~~sql
SELECT id, full_name, email
FROM customer
WHERE tenant_id = ? AND email = ?
FETCH FIRST 2 ROWS ONLY;
~~~

Support, clause placement, and execution details depend on the DBMS and version. A JDBC option is `Statement.setMaxRows(2)` to limit the number of rows in the `ResultSet` produced by the statement, though actual effectiveness should be verified with the driver:

~~~java
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setMaxRows(2);
    ps.setLong(1, authenticatedTenantId);
    ps.setString(2, email);
    try (ResultSet rs = ps.executeQuery()) {
        // Call rs.next() twice as in the complete example.
    }
}
~~~

**Never set a limit of 1 when the goal is detecting duplicate records**:

~~~sql
-- Wrong for the goal of VERIFYING uniqueness:
SELECT id, full_name
FROM customer
WHERE tenant_id = ? AND email = ?
LIMIT 1;
~~~

If the DB actually has 10 duplicate rows, `LIMIT 1` lets the program see only one row; the second `rs.next()` call returns `false` even though the underlying data violates expectations. **Limiting to two rows** is enough to detect `>1`; limiting to one row masks it.

When the goal is **picking a preferred row among many**, `ORDER BY ... LIMIT 1` can be completely valid, but that is a different contract: "get the top row according to a defined order", not "verify the result set has at most one row".

## 7. Checking in Java Does Not Replace a Database UNIQUE Constraint

Suppose `(tenant_id, email)` must be unique. Calling `rs.next()` twice detects duplicates **on read**, but does not prevent another operation from inserting a duplicate record into the DB.

If uniqueness is a **business invariant**, enforce the constraint in the database:

~~~sql
ALTER TABLE customer
ADD CONSTRAINT uq_customer_tenant_email
UNIQUE (tenant_id, email);
~~~

The syntax above is common illustrative SQL; check your DBMS and schema structure. Assuming both `tenant_id` and `email` are `NOT NULL`, the constraint ensures no two rows share the same pair of values according to the DB's comparison/index rules.

| Control layer | What it can do | What it cannot solve alone |
|---|---|---|
| **Calling `rs.next()` twice** | Detects that the current query returns at least 2 rows | Does not prevent duplicate data from being written to the DB |
| **`UNIQUE` constraint/index** | Prevents duplicates on the DB-defined key, even under concurrent writes | Does not guarantee an arbitrary `JOIN` or projection returns only one row |
| **Business check before `INSERT`** | Provides friendly messages or policy checks | Can suffer a race condition between check and write |
| **Transaction** | Groups operations and controls isolation level | Starting a transaction alone does not guarantee uniqueness |

When columns allow `NULL`, how a `UNIQUE` constraint handles multiple null values can vary across DBMSs and configurations. If the goal is uniqueness by email, define appropriate null, case, collation, and email-normalization policies.

### Race Condition: Two Requests Both See "Not Found Yet"

~~~text
Request A: SELECT by email -> 0 rows
Request B: SELECT by email -> 0 rows
Request A: INSERT customer (...)
Request B: INSERT customer (...)
~~~

Both initial read queries were accurate at their moment in time, yet without a strong enough constraint, the two `INSERT` statements can create duplicate data. A DB `UNIQUE` constraint protects the invariant under contention; one request may receive a constraint error and must handle it per business rules.

Even `SELECT ... FOR UPDATE` on a row that **does not exist yet** is not a portable uniqueness-enforcement mechanism across all DBMSs and isolation levels. Do not rely on "checked beforehand" in place of a constraint.

## 8. A `JOIN` Can Multiply Rows Even When the Entity Is Unique

Suppose the `customer` table has only one customer with `id = 42`, yet that customer has three orders:

~~~sql
SELECT c.id, c.full_name, o.id AS order_id
FROM customer AS c
JOIN orders AS o ON o.customer_id = c.id
WHERE c.id = ?;
~~~

The result may contain:

| `c.id` | `full_name` | `order_id` |
| --- | --- | --- |
| 42 | Mai | 701 |
| 42 | Mai | 702 |
| 42 | Mai | 703 |

If the method expects **at most one row** and calls `rs.next()` twice, it will throw an error—accurate under the *query row-count* contract, though not necessarily a violation of the *single customer* invariant. The issue is that a one-to-many `JOIN` duplicated the customer row.

When you only need to check **whether the customer has any orders**, you can use `EXISTS`:

~~~sql
SELECT c.id, c.full_name
FROM customer AS c
WHERE c.id = ?
  AND EXISTS (
      SELECT 1
      FROM orders AS o
      WHERE o.customer_id = c.id
  );
~~~

This query does not generate an extra result row per order. If you also need the list of orders, fetch the customer entity first and query the order list separately, or design a proper one-to-many mapper; **do not force a "single-row" API to handle a query returning multiple relational rows and call it duplicate data**.

### Using `DISTINCT` Can Hide Signals You Want to Detect

~~~sql
SELECT DISTINCT c.id, c.full_name
FROM customer AS c
JOIN orders AS o ON o.customer_id = c.id
WHERE c.id = ?;
~~~

`DISTINCT` can collapse multiple rows with identical selected column values into one row. That is sometimes appropriate when business logic only needs one customer; however, it can also **mask duplicate data** if you are trying to check a logical key not enforced by the DB. Clarify whether your goal is **result-row uniqueness**, **entity uniqueness**, or **business-key uniqueness** before changing the query.

## 9. `NULL` Data Is Not "Not Found"

For example, a user row has `nickname = NULL`:

~~~sql
SELECT id, nickname
FROM app_user
WHERE id = ?;
~~~

When the query returns one row, the first `rs.next()` returns `true` even though `rs.getString("nickname")` is `null`.

~~~java
if (!rs.next()) {
    // No rows.
    return Optional.empty();
}

long id = rs.getLong("id");
String nickname = rs.getString("nickname"); // May be null.

if (rs.next()) {
    throw new IllegalStateException("Multiple rows");
}
// Exactly one row exists, regardless of whether nickname is null.
~~~

With `getInt`/`getLong` on nullable SQL columns, primitive-returning methods can return `0`. Call `rs.wasNull()` immediately after that read if you need to distinguish `NULL` from numeric 0, or choose an appropriate nullable mapping.

Never use `getString("nickname") != null` as a check for row existence. Only `next()` answers whether a current row exists.

## 10. Should You Run `SELECT COUNT(*)` First?

Another approach is counting first:

~~~sql
SELECT COUNT(*)
FROM customer
WHERE tenant_id = ? AND email = ?;
~~~

Then, if count equals 1, run `SELECT` again to fetch the contents. This approach is usually **unnecessary** for the requirement "return 0/1 object and detect duplicates":

- It requires an extra SQL round-trip to fetch the actual data.
- `COUNT(*)` may have to scan more rows than simply fetching two rows, depending on the query plan.
- Between the count query and the data query, another transaction could change the row count if isolation does not keep both queries on a suitable snapshot.
- An earlier count of 1 **does not guarantee** the subsequent query still has exactly one row.

If business logic genuinely needs the **exact count** for statistics or pagination, `COUNT(*)` is the right tool. If you only want to tell **0, 1, or 2+**, fetching at most two rows and calling `next()` twice is usually cleaner.

When you need to verify uniqueness **across the entire DB**, use data constraints and an appropriate verification plan outside the application. A query capped at two rows only tells whether **the result set for that filter at execution time** has at least two rows.

## 11. Handling "More Than One Record" Errors in the Application Layer

When the second `next()` call returns `true`, the application can throw a dedicated exception:

~~~java
public final class NonUniqueResultException
        extends IllegalStateException {
    public NonUniqueResultException(String message) {
        super(message);
    }
}
~~~

Then replace `IllegalStateException` in the earlier example with `NonUniqueResultException` so the service layer can categorize the error clearly.

Depending on business logic, you can distinguish:

- **Not found (0):** normal for optional lookups; return `Optional.empty()` or HTTP 404 in an ID-lookup API per contract.
- **One record (1):** return the data.
- **Multiple records (>=2):** data quality bug or query bug; log it to investigate and fix the invariant or query. Never randomly pick one row and return it as success.

Log messages should include the **query/feature name**, error type, and correlation identifier when needed, while avoiding printing full personal data such as emails or profiles. An expectation violation is not necessarily a user error and should not leak internal schema details in API responses.

**Do not assume a multiple-row exception must be `SQLException`:** an expectation violation can be detected by application logic after JDBC has successfully returned data. Choosing checked vs. unchecked exceptions depends on project conventions. When the DB itself rejects a `UNIQUE` constraint, that error usually arrives via `SQLException` or a framework-mapped exception.

## 12. Testing All Edge Cases

A useful integration test suite needs controllable test tables, managed transactions/cleanup, and queries matching production.

| Matching data | Expected result | Code bug typically caught |
| --- | --- | --- |
| **0 rows** | `Optional.empty()` | Calling `getXxx` before `next()`, throwing unnecessary errors |
| **1 row** | `Optional.of(record)` | Calling `next()` again before saving the first row's data |
| **2 rows** | Reports uniqueness violation | Returning the first row or using `LIMIT 1` |
| **3+ rows** | Reports same violation as 2 rows | Unnecessarily counting all rows |
| **1 row with a NULL column** | Still treated as 1 row | Confusing null with "does not exist" |
| **One-to-many JOIN** | Determines exact SQL row count | Confusing row count with unique entity count |
| **Two concurrent writes** | DB still protects unique key | Relying only on a pre-`INSERT` `SELECT` check |
| **Query with `LIMIT 2`** | Detects second row | Missing the second `next()` |
| **Query with `LIMIT 1`** | Insufficient information to check | Falsely reporting data as unique |

### Tracing Execution Flow with Hypothetical Data

~~~text
Scenario A: 0 rows
  1st rs.next() = false
  -> Optional.empty()

Scenario B: 1 row
  1st rs.next() = true
  map row 1
  2nd rs.next() = false
  -> Optional.of(row 1)

Scenario C: at least 2 rows
  1st rs.next() = true
  map row 1
  2nd rs.next() = true
  -> report error; do not return row 1
~~~

If a test creates duplicate data on a column that already has `UNIQUE`, the DB may reject the test data before you even run the query. To test the "multiple rows" branch, you can run a query against a test table without that constraint, or use a `JOIN` query that intentionally returns multiple rows. Never drop constraints protecting production data just to run a test.

## 13. Mistakes to Avoid in Production

| Code / assumption | Consequence | Correct practice |
|---|---|---|
| `if (rs.next()) return ...` with no further check | Hides multiple duplicate rows | Call `rs.next()` a second time |
| `SELECT ... LIMIT 1` to check uniqueness | DB returns at most 1 even if many rows exist | Cap at 2 rows or leave uncapped |
| Using `getRow()` to infer total row count | Only shows current cursor position | Use `next()` to detect a second row |
| Calling `rs.next()` a second time before reading row 1 | Loses row 1 position on forward-only result sets | Map row 1 first, then check further |
| Running `COUNT(*)` then `SELECT` and assuming immutability | Counts may differ under concurrent changes | Check directly on one ResultSet; use constraints |
| Using a one-to-many `JOIN` query and expecting one row | Confuses relational rows with a unique entity | Design SQL/mappers for actual cardinality |
| Checking `getString(...) == null` for row existence | Confuses SQL NULL with missing row | Use `rs.next()` for row count |
| Checking only before `INSERT`, with no `UNIQUE` | Two requests can concurrently insert duplicates | Enforce DB constraint and handle constraint errors |
| Forgetting to close `ResultSet`/`PreparedStatement` | Cursor and DB resource leaks | Use `try-with-resources` |
| Returning the first row when multiple rows exist | Masks data bugs that may affect users | Fail in a controlled way and investigate root cause |

## 14. Practical Workflow for Writing an "At Most One Record" Method

1. **Define what uniqueness means:** by primary key, business key, entity, or SQL row after `JOIN`.
2. **Choose the return contract:** `Optional<T>` for 0 or 1; type `T` with a "not found" error if it must be exactly 1.
3. **Write complete SQL filters:** include required tenant/authorization conditions and needed columns; bind values with `PreparedStatement`.
4. **Do not use `LIMIT 1` to prove uniqueness:** if limiting rows, cap at **2 rows**.
5. **Call the first `rs.next()`:** if `false`, handle 0 rows.
6. **Map the first row:** do this while the cursor is still on row 1.
7. **Call the second `rs.next()`:** if `true`, report that at least two rows exist; if `false`, return the single record.
8. **Close resources:** close `ResultSet`/`PreparedStatement` with `try-with-resources` and manage `Connection` according to ownership.
9. **Protect the invariant in the DB:** add `UNIQUE` when data must truly stay unique; handle write contention.
10. **Test 0/1/2+ rows**, `NULL` cases, row-multiplying `JOIN`s, and error paths.

**Rule of thumb:** for a JDBC query expecting **at most one record**, the first `rs.next()` answers "is there a row?", and the second answers "is there more than one row?". Only return the object after confirming the second call is `false`. If uniqueness is a lasting data requirement, enforce it as well with the corresponding constraint in the database.
