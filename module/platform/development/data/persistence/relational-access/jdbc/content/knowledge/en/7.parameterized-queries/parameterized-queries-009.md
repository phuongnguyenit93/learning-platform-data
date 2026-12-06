# Handling Empty IN Lists and Variable-Length Parameter Lists

In **JDBC (Java Database Connectivity)**, queries often need to filter records by a list of IDs, product codes, or statuses provided by the application. For example: "Find customers whose ID is in `[12, 35, 48]`". SQL typically expresses this with `IN`:

~~~sql
SELECT id, full_name
FROM customer
WHERE id IN (12, 35, 48);
~~~

However, with `PreparedStatement`, the application should not concatenate input values into SQL. Instead, each value must be **bound** through a `?` marker. The challenge arises when the element count varies: three IDs require three `?` marks; one ID requires one `?`; and **zero IDs** requires deciding on clear semantics and avoiding generating `IN ()`.

This lesson from the **Parameterized Queries** chapter shows how to construct safe marker lists, handle empty lists for `SELECT` and data-modification statements, distinguish `IN` from `NOT IN`, control `NULL` behavior, and choose strategies for large lists. The focus is on **business semantics, valid SQL syntax, and parameterization boundaries in JDBC**.

## 1. `IN` takes a set of values, whereas `?` represents one value

For three IDs, the parameterized SQL is:

~~~sql
SELECT id, full_name
FROM customer
WHERE id IN (?, ?, ?);
~~~

Corresponding bind calls:

~~~java
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, 12L);
    ps.setLong(2, 35L);
    ps.setLong(3, 48L);
    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            // Read result row.
        }
    }
}
~~~

Parameter indices in JDBC start at **1**. The first `?` maps to `setLong(1, ...)`, the second to `setLong(2, ...)`, and so on.

A common mistake is writing `IN (?)` and binding the entire list as one string:

~~~java
String sql = "SELECT id FROM customer WHERE id IN (?)";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, "12,35,48"); // Does not become three SQL parameters.
}
~~~

Here the SQL still has only **one** parameter slot. The string `"12,35,48"` is **a single value**, not automatically split into `12`, `35`, and `48`. The driver/DBMS may raise a data-type error, cast it, or treat it as a single string, so never expect `IN (?)` to expand a list in standard JDBC.

Similarly, passing a `List<Long>` directly via `setObject(1, ids)` is **not** a standard JDBC mechanism to expand `?` into multiple markers. If a DBMS supports SQL array types or table-valued parameters, you must use its **supported API and syntax**; that is distinct from expanding a standard `IN` list.

## 2. Generating the exact number of `?` marks for variable-length lists

For a list with `n` elements where `n > 0`, generate `n` markers by repeating the constant string `"?"`, then bind each element in turn.

~~~java
import java.util.Collections;
import java.util.List;

List<Long> ids = List.of(12L, 35L, 48L);

String markers = String.join(", ",
        Collections.nCopies(ids.size(), "?"));
String sql = "SELECT id FROM customer WHERE id IN (" + markers + ")";

System.out.println(markers); // ?, ?, ?
System.out.println(sql);
// SELECT id FROM customer WHERE id IN (?, ?, ?)
~~~

This snippet only **joins fixed SQL tokens** (`?`, commas, parentheses), never inserting untrusted values into the SQL statement. The actual values are passed via `PreparedStatement.setXxx(...)`.

The marker count must match the number of bound values:

| List | Markers to Generate | Bind Positions |
| --- | --- | --- |
| `[12]` | `?` | 1 |
| `[12, 35]` | `?, ?` | 1, 2 |
| `[12, 35, 48]` | `?, ?, ?` | 1, 2, 3 |
| `[]` | **Do not build `IN ()`** | Handle separately per business meaning |

If a `List<Long>` contains a null element, `setLong` cannot pass `null` because Java's `long` parameter is a primitive. This lesson enforces the policy that **IDs must be non-null**; cases involving SQL `NULL` values are analyzed separately below.

## 3. Empty lists must be handled as a business decision

Many DBMSs reject the syntax:

~~~sql
-- Avoid generating this:
SELECT id FROM customer WHERE id IN ();
~~~

Do not rely on whether a particular DBMS accepts or how it interprets `IN ()`. More importantly, distinguish **two different intents**:

1. **The user asked to search within a specified set of IDs, and that set is empty.** No ID can match, so the expected result is an empty set.
2. **The user did not provide an ID filter.** The application may want to skip the `id IN ...` condition; this is different behavior and must be explicitly specified, especially for multi-tenant queries or `UPDATE`/`DELETE` operations.

Never casually equate `null` and `[]`. An API contract might define:

| Filter Value | Chosen Meaning in Example |
| --- | --- |
| `null` | No filter provided; may apply different query logic or reject |
| `[]` | Filter provided with zero IDs; return empty result |
| `[12, 35]` | Return only IDs 12 and 35 |

This is an **application convention**, not a default JDBC rule. If a business API requires at least one ID, it can reject empty lists with a validation error; if it means "match everything in the empty set", it should return an empty result.

### Approach A — Return an empty collection directly in Java

For queries that only read selected IDs, you can short-circuit early:

~~~java
if (ids.isEmpty()) {
    return List.of();
}
~~~

Pros: avoids unnecessary DB round trips and avoids generating invalid SQL syntax. Only apply this when returning an empty collection **matches the method's contract**. If the query also performs other mandatory checks, authorization, or DB-level auditing, do not skip those responsibilities carelessly.

### Approach B — Use an always-false expression when valid SQL is required

When constructing a larger query that needs an executable SQL structure, replace an empty `IN` condition with a fixed always-false predicate:

~~~sql
SELECT id, full_name
FROM customer
WHERE tenant_id = ?
  AND 1 = 0;
~~~

For a non-empty list, generate:

~~~sql
SELECT id, full_name
FROM customer
WHERE tenant_id = ?
  AND id IN (?, ?, ?);
~~~

In both cases, still bind `tenant_id` and keep all other mandatory predicates. `1 = 0` matches the "belongs to empty set" condition; when combining multiple expressions with `AND`/`OR`, parenthesize properly and verify the entire expression's meaning.

Do not substitute `IN (NULL)` for an empty list merely to avoid a syntax error. In SQL three-valued logic, comparisons with `NULL` can produce **UNKNOWN**; that expression is especially dangerous if reused for `NOT IN`.

## 4. Complete example: finding customers by an ID list

Suppose table `customer` has columns `id`, `tenant_id`, and `full_name`. A method takes an authenticated tenant ID and a list of requested IDs. It returns an empty list when no IDs are provided; for a non-empty list, it generates dynamic markers and binds every value.

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

public final class CustomerQueries {
    private CustomerQueries() {}

    public static final class Customer {
        public final long id;
        public final String fullName;

        public Customer(long id, String fullName) {
            this.id = id;
            this.fullName = fullName;
        }
    }

    public static List<Customer> findByIds(
            Connection connection,
            long authenticatedTenantId,
            List<Long> requestedIds
    ) throws SQLException {
        Objects.requireNonNull(connection, "connection");
        Objects.requireNonNull(requestedIds, "requestedIds");

        if (requestedIds.isEmpty()) {
            return List.of();
        }
        // Illustrative limit; adjust to your DBMS and business needs.
        if (requestedIds.size() > 500) {
            throw new IllegalArgumentException("Too many IDs");
        }

        // Snapshot ensures marker count matches the values bound.
        // List.copyOf also rejects null elements.
        List<Long> ids = List.copyOf(requestedIds);
        String markers = String.join(", ",
                Collections.nCopies(ids.size(), "?"));

        String sql = "SELECT id, full_name FROM customer "
                + "WHERE tenant_id = ? AND id IN (" + markers + ") "
                + "ORDER BY id";

        List<Customer> customers = new ArrayList<>();
        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setLong(1, authenticatedTenantId);
            for (int i = 0; i < ids.size(); i++) {
                ps.setLong(i + 2, ids.get(i));
            }

            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) {
                    customers.add(new Customer(
                            rs.getLong("id"),
                            rs.getString("full_name")));
                }
            }
        }
        return customers;
    }
}
~~~

This code uses `List.of`/`List.copyOf` (Java 9/10+). `connection` is managed by the caller, so this method closes `PreparedStatement`/`ResultSet` but **does not close `Connection`**.

With `authenticatedTenantId = 7` and `requestedIds = [12, 35, 48]`, the resulting SQL has the structure:

~~~sql
SELECT id, full_name
FROM customer
WHERE tenant_id = ? AND id IN (?, ?, ?)
ORDER BY id;
~~~

The parameters are bound in order:

| JDBC Index | Value | Meaning |
| --- | --- | --- |
| 1 | 7 | Authenticated tenant |
| 2 | 12 | First ID |
| 3 | 35 | Second ID |
| 4 | 48 | Third ID |

**Security note:** `authenticatedTenantId` must come from a trusted authentication/authorization context. Using a client-supplied tenant ID without verification still allows unauthorized cross-tenant access even when every value is safely bound.

In some systems, duplicate IDs such as `[12, 12]` do not need two markers; you can deliberately deduplicate before building the SQL. `IN` checks set membership and does not guarantee results appear in the input list's order. If a specific order like `[48, 12, 35]` is needed, sort explicitly in Java or use a DBMS-appropriate SQL mechanism.

## 5. Queries with additional fixed parameters: avoiding index drift

When SQL combines fixed predicates and a dynamic `IN`, it is easy to bind at the wrong index. For example:

~~~sql
SELECT id
FROM orders
WHERE tenant_id = ?
  AND status = ?
  AND id IN (?, ?, ?)
  AND created_at >= ?;
~~~

Binding order must match the **left-to-right order of `?` markers**:

~~~java
String sql = "SELECT id FROM orders "
        + "WHERE tenant_id = ? AND status = ? "
        + "AND id IN (" + markers + ") "
        + "AND created_at >= ?";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    int index = 1;
    ps.setLong(index++, authenticatedTenantId);
    ps.setString(index++, requiredStatus);

    for (Long id : ids) {
        ps.setLong(index++, id);
    }
    ps.setObject(index, createdSince); // e.g., LocalDateTime for a TIMESTAMP column.

    try (ResultSet rs = ps.executeQuery()) {
        // Read data.
    }
}
~~~

Here `markers` and `ids` are created and validated as before; `createdSince` is a `LocalDateTime` appropriate when `created_at` represents local time and the driver supports JDBC 4.2. If the column stores an absolute instant, use the temporal type and binding appropriate for your DBMS/driver.

The `index` variable prevents off-by-one or misaligned indices when the ID count changes. Notice `index++` increments **after** passing the index to `setXxx`. Do not rely on `getParameterMetaData()` as a universal way to count parameters: some drivers do not fully support metadata or must query the DBMS, so manage marker counts and binding lists explicitly.

### Generating dynamic SQL safely does not mean concatenating data

~~~java
// Unsafe: directly concatenating input data.
String unsafe = "WHERE id IN (" + rawIdsFromRequest + ")";

// Safer: only concatenating fixed markers.
String markers = String.join(", ",
        Collections.nCopies(ids.size(), "?"));
String safe = "WHERE id IN (" + markers + ")";
// Then bind each ID via PreparedStatement.
~~~

Even when values are validated as numbers, generating and binding markers remains clearer, more consistent, and easier to audit than interpolating values into SQL.

## 6. Empty `NOT IN` has different semantics from empty `IN`

`IN` asks: "Is the value in the set?". `NOT IN` asks: "Is the value outside the set?".

Under standard set semantics:

| Condition | For Empty List `[]` | Reasonable Implementation Under Set Semantics |
| --- | --- | --- |
| `id IN ids` | No ID matches | Return empty or `1 = 0` |
| `id NOT IN ids` | No ID is excluded | **Omit the exclusion condition** or use an always-true condition |

For example: find customers in tenant 7 excluding banned IDs. If the banned ID list is empty, the query should typically keep all customers **the tenant is authorized to view**, rather than returning empty:

~~~sql
-- No IDs to exclude:
SELECT id, full_name
FROM customer
WHERE tenant_id = ?;
~~~

With a non-empty exclusion list:

~~~sql
SELECT id, full_name
FROM customer
WHERE tenant_id = ?
  AND id NOT IN (?, ?);
~~~

The rule "omit `NOT IN` when the list is empty" only applies when business logic genuinely says **"exclude no IDs"**. If the API requires at least one ID or has another safety policy, follow that contract.

**Warning:** omitting `id NOT IN ...` never means omitting `tenant_id = ?`, record status, or any access-control predicates. Keep **optional filters** separate from **mandatory authorization conditions**.

## 7. `NULL` makes `IN`/`NOT IN` more complex

SQL uses three-valued logic: **TRUE**, **FALSE**, and **UNKNOWN**. Comparisons using `=` or `<>` against `NULL` typically yield `UNKNOWN`, and `WHERE` only keeps rows where the condition evaluates to `TRUE`.

Illustrative example:

~~~sql
-- Assume column id is non-NULL.
WHERE id IN (12, NULL)

-- Not equivalent to "exclude 12, keep all other IDs":
WHERE id NOT IN (12, NULL)
~~~

When `id = 12`, `id IN (12, NULL)` is `TRUE`. For another ID, the condition can become `UNKNOWN` rather than `FALSE`; in `WHERE`, neither selects the row. More notably, `id NOT IN (12, NULL)` does not select other IDs as you might expect: comparisons involving `NULL` lead to `UNKNOWN`.

| Expression | `id = 12` | `id = 35` |
| --- | --- | --- |
| `id IN (12, NULL)` | TRUE | UNKNOWN |
| `id NOT IN (12, NULL)` | FALSE | UNKNOWN |
| `id IN (12, 35)` | TRUE | TRUE |
| `id NOT IN (12, 35)` | FALSE | FALSE |

That is why the lookup method in our main example **rejects Java null elements**, instead of treating null as a valid ID.

If you need to find rows where a `nullable_code` column is `NULL`, model that condition **explicitly**:

~~~sql
-- Example: find codes in the list or NULL codes per business rules.
WHERE (nullable_code IN (?, ?) OR nullable_code IS NULL)
~~~

Never use `IN (NULL)` as a "safe placeholder" for an empty list. With `NOT IN`, that choice can cause the entire query to return zero rows. When the left-hand column itself is nullable, even `NOT IN` with a **non-null list** generally will not match rows where that column is `NULL`; keeping them requires an explicit `IS NULL` condition as dictated by business logic.

## 8. Empty lists in `UPDATE` and `DELETE`

With `SELECT`, an always-false predicate usually just yields zero rows. With **data-modifying** statements, omitting a condition improperly can have severe consequences.

Suppose you want to delete only the selected customers:

~~~sql
DELETE FROM customer
WHERE tenant_id = ?
  AND id IN (?, ?);
~~~

If the ID list is empty, **never** simply drop `AND id IN (...)` and execute:

~~~sql
-- Dangerous if the intent was only to delete selected IDs.
DELETE FROM customer WHERE tenant_id = ?;
~~~

That SQL would delete **every customer of the tenant**. Under a contract meaning "update/delete only the IDs in the list", the clear approach is to return `0` immediately without running SQL:

~~~java
public static int deleteSelected(
        Connection connection, long authenticatedTenantId, List<Long> ids)
        throws SQLException {
    Objects.requireNonNull(ids, "ids");
    if (ids.isEmpty()) {
        return 0;
    }
    if (ids.size() > 500) {
        throw new IllegalArgumentException("Too many IDs");
    }
    List<Long> selected = List.copyOf(ids);
    String placeholders = String.join(", ",
            Collections.nCopies(selected.size(), "?"));
    String sql = "DELETE FROM customer WHERE tenant_id = ? "
            + "AND id IN (" + placeholders + ")";

    try (PreparedStatement ps = connection.prepareStatement(sql)) {
        ps.setLong(1, authenticatedTenantId);
        for (int i = 0; i < selected.size(); i++) {
            ps.setLong(i + 2, selected.get(i));
        }
        return ps.executeUpdate();
    }
}
~~~

Imports for `Connection`, `PreparedStatement`, `SQLException`, `List`, `Objects`, and `Collections` match the previous example. This method illustrates empty-list handling only; real systems must also verify delete permissions, FK constraints, transactions, auditing, and other business rules.

If business rules **require** writing an audit entry even when zero IDs are provided, handle auditing explicitly and independently rather than silently skipping it.

## 9. Using optional filters without unintentionally widening scope

An API often combines multiple predicates: mandatory tenant, optional status, optional ID list. When building queries, name meanings clearly:

~~~text
authenticatedTenantId : mandatory, from authenticated context
statusFilter          : omitted may mean any status
selectedIds           : [] means empty selection set
excludedIds           : [] means nothing excluded
~~~

The query rules can be expressed as follows:

~~~mermaid
flowchart TD
    A["Receive selectedIds"] --> B{"ID filter provided?"}
    B -->|"No"| C["Apply API policy for missing filter"]
    B -->|"Yes"| D{"Is list empty?"}
    D -->|"Yes"| E["SELECT: return [] / WHERE 1=0; DML: no-op or reject"]
    D -->|"No"| F["Generate n ? markers and bind n values"]
    C --> G["Always preserve mandatory authorization predicates"]
    E --> G
    F --> G
~~~

Depending on design, `null` may be rejected outright or represent "no filter". The core rule is **never turn an empty list into a query matching all rows** just because string handling is more convenient.

## 10. List length and parameter count limits

A long `IN (?, ?, ..., ?)` has real operational costs:

- Some DBMSs cap the number of expressions in `IN`, total parameters, or SQL statement length.
- SQL statements with different marker counts have **different text**, which can cause the DBMS/driver to cache or prepare many query variants.
- Longer SQL increases parse/plan cost and message size; very large ID counts can lead to poor query plans.
- Sending huge numbers of values in one request also requires resource limits regardless of SQL injection safety.

There is no single maximum number across **all** JDBC drivers and DBMSs. The `500` limit in the examples is an **illustrative application policy**, not a JDBC limit. Verify actual limits for your DBMS type, version, and environment.

### Splitting lists into multiple queries (chunking)

When you cannot or should not bind all IDs in one statement, you can split them into moderately sized chunks:

~~~java
int chunkSize = 200; // Illustrative policy, not a JDBC limit.
for (int start = 0; start < ids.size(); start += chunkSize) {
    int end = Math.min(start + chunkSize, ids.size());
    List<Long> chunk = ids.subList(start, end);

    // Call query method per chunk with its own markers and bindings.
    // Merge results per business rules, avoiding duplicate entries.
}
~~~

Chunking avoids marker limits, but is **not strictly equivalent** to a single large SQL statement in every scenario:

- If data changes between reads, results may reflect different points in time depending on isolation/transactions.
- Per-chunk `ORDER BY` does not produce a **global order**; `LIMIT/OFFSET` pagination cannot simply be applied per chunk and merged arbitrarily.
- For `UPDATE`/`DELETE`, multiple statements may need to share the **same transaction** for atomicity; errors must be handled along transaction boundaries.
- Consider deduplicating IDs, capping query counts, and avoiding excessive DB round trips.

For very large lists or operations requiring joins, evaluate DBMS-appropriate mechanisms rather than growing marker counts without bound.

## 11. PostgreSQL option: SQL arrays with `ANY`

For **PostgreSQL**, you can bind an array as **one SQL array parameter** and use the `= ANY(...)` operator instead of generating many `?` marks. This is a **PostgreSQL-specific** solution, not a general JDBC `IN (?)` expansion feature.

~~~sql
SELECT id, full_name
FROM customer
WHERE tenant_id = ?
  AND id = ANY (?::bigint[]);
~~~

Example binding via `java.sql.Array`:

~~~java
import java.sql.Array;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.List;
import java.util.Objects;

public static void findByPostgresArray(
        Connection connection, long tenantId, List<Long> ids)
        throws SQLException {
    Objects.requireNonNull(ids, "ids");
    // Do not include nulls in the example ID list.
    Long[] values = List.copyOf(ids).toArray(new Long[0]);

    Array sqlArray = connection.createArrayOf("bigint", values);
    String sql = "SELECT id, full_name FROM customer "
            + "WHERE tenant_id = ? AND id = ANY (?::bigint[])";
    try {
        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setLong(1, tenantId);
            ps.setArray(2, sqlArray);
            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) {
                    // Map result row.
                }
            }
        }
    } finally {
        sqlArray.free();
    }
}
~~~

PostgreSQL evaluates **`x = ANY('{}'::bigint[])` as FALSE** for an empty array, so this represents an empty `IN` filter without generating `IN ()`. However, if an array contains SQL `NULL`, comparisons can yield `UNKNOWN`, similar to the `NULL` pitfalls above.

`createArrayOf`, element type name `"bigint"`, `::bigint[]` syntax, and `Array.free()` support must be verified with the driver. Array parameters can reduce SQL text variants from varying list lengths, but **are not automatically faster for every query**; test against real data and indexes.

Do not apply this example verbatim to MySQL, SQL Server, or other DBMSs without checking their corresponding syntax and APIs.

## 12. Alternative options for large lists

Beyond marker lists and SQL arrays, DBMSs support other ways to structure this:

| Option | Suitable When | What to Watch For |
| --- | --- | --- |
| **N markers `IN (?,...)`** | Small/medium lists, broad JDBC portability needed | Empty-list handling, marker limits, SQL variants |
| **SQL array + `ANY` / vendor syntax** | DBMS supports array types well | Vendor-specific API/SQL types; null/empty checks |
| **Table-valued parameter** | DBMS/driver supports table parameters (e.g., some SQL Server APIs) | Vendor mechanism, not generic JDBC |
| **Temporary/staging table** | Very large lists, needing joins with other columns | Table lifecycle, transactions, session state cleanup with pools |
| **Join with business table** | ID set already resides in DB with clear relations | Avoid fetching IDs to Java only to send them right back |
| **Chunked queries** | Transitional solution when hitting parameter limits | Extra round trips, ordering, and transactional consistency |

For example, when the target set already lives in the DB, a subquery is often cleaner than reading a `List<Long>` into Java and rebuilding `IN`:

~~~sql
SELECT c.id, c.full_name
FROM customer AS c
WHERE c.tenant_id = ?
  AND c.id IN (
      SELECT a.customer_id
      FROM active_customer AS a
      WHERE a.tenant_id = ?
  );
~~~

Here both tenant parameters must be bound from the authenticated context. The query structure and existence of `active_customer` are illustrative.

If using a **temporary table** on pooled connections, understand whether the DBMS keeps temp tables across commits or subsequent checkouts. Closing a logical `Connection` usually only returns the physical connection to the pool; leftover session state can affect other requests.

## 13. Testing edge cases

Do not test only with three IDs. The following scenarios catch SQL syntax bugs, indexing bugs, and semantic errors:

| Scenario | Input Value | Expectation |
| --- | --- | --- |
| Empty set for `IN` | `[]` | Does not produce `IN ()`; returns empty or always-false condition |
| Single ID | `[12]` | Exactly one marker; binds that ID |
| Multiple IDs | `[12,35,48]` | Three markers; no values concatenated into SQL |
| Duplicate IDs | `[12,12,35]` | Does not produce duplicate rows solely from duplicate IDs in `IN` |
| Null element present | `[12,null]` | Rejects/handles per contract instead of silently ignoring |
| No filter | `null` | Distinct behavior from `[]`, honoring API contract |
| Empty `NOT IN` | `[]` | Excludes no IDs while preserving authorization predicates |
| `NOT IN` with null | `[12,null]` | Avoids unexpected empty results from SQL UNKNOWN |
| Parameters before/after `IN` | Tenant + IDs + timestamp | Indices bound in exact left-to-right order |
| List exceeds limit | Several thousand IDs | Rejected, chunked, or handled via supported DBMS feature |
| Delete with empty list | `[]` | Does not turn into `DELETE` across entire tenant |
| Empty SQL array | Empty array on supporting DBMS | Behavior matches driver docs and business rules |

In JDBC integration tests, verify **both actual data and affected row counts**, not merely that the SQL throws no error. Test failure paths and rollbacks if modifying data in chunks.

### Self-assessment questions

1. Why is `IN (?)` with `setString(1, "12,35,48")` not equivalent to `IN (?,?,?)`?
2. For an empty list `[]`, when should you return `List.of()` and when should you emit `WHERE 1=0`?
3. Why must `[]` and "no filter supplied" be distinguished?
4. How should an empty `NOT IN` list be handled differently from `IN`?
5. How does a `NULL` element alter the result of `NOT IN`?
6. If SQL has two parameters before `IN` and one after `IN`, how can you avoid binding the wrong index?
7. When can chunking affect ordering, pagination, or consistency?
8. Is `= ANY(?)` with an SQL array a standard JDBC `IN` list-expansion feature?

## 14. Best practices for writing dynamic `IN` with JDBC

1. **Lock down the input contract:** is the list required or optional; what do `null` and `[]` mean?
2. **Handle empty lists before building SQL:** for `IN`, return empty or use an always-false predicate when appropriate; for `NOT IN`, typically omit only the exclusion predicate.
3. **Preserve mandatory filters:** tenant, access rights, status, and business constraints must not vanish when a list is empty.
4. **Generate the exact count of fixed markers:** `String.join(", ", Collections.nCopies(n, "?"))` for `n > 0`.
5. **Bind each value:** use `setLong`, `setString`, or the matching JDBC type; index from **1** accounting for markers before and after the list.
6. **Define a clear `NULL` policy:** reject null elements if IDs cannot be null; use `IS NULL` when genuinely matching nulls.
7. **Bound input size:** base limits on DBMS/driver capabilities and real needs; consider SQL arrays, temp tables, or joins for large lists.
8. **Test both reads and writes:** explicitly verify that empty-list `UPDATE`/`DELETE` never broadens to unintended records.

**Core takeaway:** `PreparedStatement` binds **values**, while the `IN` structure must be built with the exact number of parameter slots or via a set-based mechanism supported by your DBMS. Handling empty lists faithfully to business semantics and keeping authorization predicates intact makes JDBC queries both safe and predictable.
