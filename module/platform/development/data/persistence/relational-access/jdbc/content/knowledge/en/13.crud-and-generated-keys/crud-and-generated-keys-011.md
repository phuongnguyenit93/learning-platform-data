# Distinguishing Hard Delete, Soft Delete, and Their Impact on Queries

## 1. Why Distinguish Two Ways to Delete?

In CRUD (Create, Read, Update, Delete), the *Delete* operation does not necessarily mean data physically disappears from the database. For Java applications using **JDBC** to access a relational database, there are two common strategies:

- **Hard delete (physical delete):** executes an SQL `DELETE` statement to remove the record from the table.
- **Soft delete (logical delete):** executes an `UPDATE` statement to mark the record as deleted from a business perspective while keeping the row in the table.

Choosing between them directly affects `SELECT`, `JOIN`, and `COUNT` results, referential integrity, data recovery, performance, and how JDBC code is written. Users may see the same "Delete customer" action, yet the system executes and reads data in two fundamentally different ways.

**After this lesson, you will be able to:**

1. Explain the difference between hard delete and soft delete at both the SQL and business levels.
2. Write queries that fetch only active records, including queries with `JOIN`, pagination, or aggregations.
3. Use `PreparedStatement` and `ResultSet` to implement both deletion styles safely in JDBC.
4. Identify impacts on foreign keys, unique constraints, transactions, and performance.
5. Choose a deletion policy suited to the data lifecycle.

## 2. Illustrative Data Model

Suppose a customer and order management application has these two tables:

```sql
CREATE TABLE customers (
    id         BIGINT PRIMARY KEY,
    email      VARCHAR(255) NOT NULL,
    full_name  VARCHAR(200) NOT NULL,
    deleted_at TIMESTAMP NULL
);

CREATE TABLE orders (
    id          BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    amount      DECIMAL(12, 2) NOT NULL,
    CONSTRAINT fk_orders_customer
        FOREIGN KEY (customer_id) REFERENCES customers(id)
);
```

The `deleted_at` column serves as the **single indicator** of soft-delete status:

- `deleted_at IS NULL`: the customer is *active*.
- `deleted_at IS NOT NULL`: the customer has been soft-deleted; the timestamp records when deletion occurred.

Sample data:

| `id` | `email` | `full_name` | `deleted_at` | Status |
|---|---|---|---|---|
| 101 | `mai@example.com` | Mai | `NULL` | Active |
| 102 | `an@example.com` | An | `2026-10-12 09:30:00` | Soft-deleted |
| 103 | `linh@example.com` | Linh | `NULL` | Active |

Out of the three stored rows, the application normally displays **two active customers**. An's record can still be inspected in an admin view or restored if policy permits.

> An `is_deleted BOOLEAN` column can be used instead of `deleted_at`. When you need to know *when* a record was deleted, `deleted_at` is more convenient. Avoid maintaining both columns as independent status sources without a mechanism guaranteeing they stay synchronized.

## 3. Hard Delete: `DELETE` Removes the Record

```sql
DELETE FROM customers
WHERE id = ?;
```

In JDBC, the `?` placeholder is bound via `PreparedStatement` rather than concatenating input values into SQL. Once the delete commits:

- The record no longer appears in standard queries on `customers`.
- It cannot be "restored" via a simple `UPDATE`; backups, audit history, or another recovery mechanism is needed.
- If `orders.customer_id` references this customer, a foreign key constraint like the example's will **block the delete**. If the schema specifies `ON DELETE CASCADE`, deleting the customer can cascade to deleting orders; exact behavior depends on the actual foreign key configuration.
- An uncommitted transaction can still be rolled back. "Hard delete" does not imply data vanishes from all backups, transaction logs, or physical storage immediately; storage cleanup details depend on the DBMS.

Before hard-deleting relational data, decide the policy clearly: forbid deletion while dependent rows exist, delete dependent rows inside the same transaction, or use intentionally configured referential actions.

## 4. Soft Delete: `UPDATE` Preserves the Row While Changing Status

```sql
UPDATE customers
SET deleted_at = CURRENT_TIMESTAMP
WHERE id = ?
  AND deleted_at IS NULL;
```

This statement marks only an active customer. Including `AND deleted_at IS NULL` prevents overwriting the deletion timestamp on subsequent calls. Once committed:

- The row remains in `customers`; existing primary keys and foreign keys stay intact.
- `SELECT * FROM customers` **still returns** soft-deleted records. Status filters must be added to user-facing queries.
- The application can restore the row by setting `deleted_at` back to `NULL`, subject to business rules and active constraints.
- Soft delete does not automatically trigger `ON DELETE CASCADE` foreign key actions, because the executed SQL is an `UPDATE` on a status column.
- Sensitive data remains stored: soft delete is not equivalent to permanent erasure under data-retention rules or right-to-erasure requirements.

Basic restoration:

```sql
UPDATE customers
SET deleted_at = NULL
WHERE id = ?
  AND deleted_at IS NOT NULL;
```

Never allow unconditional restoration: the record might collide with a re-issued email, depend on related data that was already purged, or violate authorization policies.

### Comparison Table

| Criterion | Hard Delete | Soft Delete |
|---|---|---|
| Primary SQL | `DELETE FROM ...` | `UPDATE ... SET deleted_at = ...` |
| Row remains in table? | No, after commit | Yes |
| Unfiltered `SELECT` | Does not see deleted row | Still sees deleted row |
| Restoration | Requires history storage or backups | Can update status back if valid |
| Foreign keys | May be blocked or trigger referential actions | Foreign keys remain intact |
| Unique constraints | Deleted row's values no longer occupy slots | Deleted row may still occupy unique values |
| Operational overhead | Must manage impacts of real deletion | Must filter status, store growing rows, and purge periodically |
| Common use cases | Temporary data, records safe to erase permanently | Accounts, catalogs, or records needing recovery/history |

## 5. Impact on `SELECT`, Search, and Aggregations

**Key rule:** whenever a table supports soft delete, every read path must explicitly define whether it needs **active records**, **deleted records**, or **all records**.

### 5.1. Listing and ID Lookups

```sql
-- User-facing list: active customers only
SELECT id, email, full_name
FROM customers
WHERE deleted_at IS NULL
ORDER BY id;

-- Lookup a single active customer
SELECT id, email, full_name
FROM customers
WHERE id = ?
  AND deleted_at IS NULL;

-- Trash or admin view of deleted records
SELECT id, email, full_name, deleted_at
FROM customers
WHERE deleted_at IS NOT NULL
ORDER BY deleted_at DESC;
```

With the sample data, the first query returns `101` and `103`; the "trash" query returns `102`. ID lookups should filter `deleted_at` directly in SQL rather than loading the row and discarding it in Java, reducing transferred data and preventing leaks through alternate code paths.

### 5.2. `COUNT`, Reports, and Pagination

```sql
-- Total stored rows, including soft-deleted records
SELECT COUNT(*) FROM customers;

-- Total active customers
SELECT COUNT(*) FROM customers
WHERE deleted_at IS NULL;

-- Total soft-deleted customers
SELECT COUNT(*) FROM customers
WHERE deleted_at IS NOT NULL;
```

With the sample data, the three results are **3, 2, and 1**, respectively. If an API returns a filtered list while computing the total count without the filter, pagination UIs will show incorrect page counts and totals.

Apply the **exact same filter** to both the data query and the count query:

```sql
-- One page of active customers (common example syntax)
SELECT id, email, full_name
FROM customers
WHERE deleted_at IS NULL
ORDER BY id
LIMIT ? OFFSET ?;

SELECT COUNT(*)
FROM customers
WHERE deleted_at IS NULL;
```

`LIMIT/OFFSET` is supported by many databases but is not universal across every driver; you may need pagination syntax tailored to your DBMS. Regardless of syntax, **status filters and search conditions must match** between the page data query and the total count query.

### 5.3. `JOIN` with Tables Containing Soft-Deleted Rows

Suppose order `501` belongs to customer `102` (An, soft-deleted). Because An still exists in the table, this query still returns order `501`:

```sql
SELECT o.id, o.amount, c.full_name
FROM orders o
JOIN customers c ON c.id = o.customer_id;
```

If business rules require only orders of **active customers**, add an explicit filter:

```sql
SELECT o.id, o.amount, c.full_name
FROM orders o
JOIN customers c ON c.id = o.customer_id
WHERE c.deleted_at IS NULL;
```

Conversely, an order-management screen might need to keep **all orders**, even when the customer has been soft-deleted. In that case, use `LEFT JOIN` and put the "active customer" condition in `ON`:

```sql
SELECT o.id, o.amount, c.full_name AS active_customer_name
FROM orders o
LEFT JOIN customers c
  ON c.id = o.customer_id
 AND c.deleted_at IS NULL;
```

The result still retains order `501`, with `active_customer_name` set to `NULL`. This is useful when preserving order history without exposing details of inactive customers.

**Be careful where you put the filter in `LEFT JOIN`:** placing `c.deleted_at IS NULL` in `WHERE` can yield different results, because unmatched rows also produce `NULL`. Decide whether you want to filter out **orders** or merely hide **customer details**, and place the condition in `WHERE` or `ON` accordingly.

### 5.4. Other Access Paths Must Also Filter

Missing status filters do not happen only in main list views:

- Email searches, detail lookups, CSV exports, and reports must specify which deletion states are permitted.
- Subqueries (`EXISTS`, `IN`), multi-table `JOIN`s, and aggregate queries must account for the deletion status of **every involved table** that uses soft delete.
- Business `UPDATE` statements often need `WHERE deleted_at IS NULL` to avoid modifying an inactive record.
- Caches, search indexes, and other APIs may need updating or invalidation upon deletion.

Do not merely hide rows in the UI: filtering rules must live in the data access layer in line with access permissions and business context.

## 6. JDBC Operations Using `DataSource` and `PreparedStatement`

The example below uses standard JDBC APIs, assuming the application configured a `DataSource` and database driver. Each method manages connections via `try-with-resources`; SQL statements use `?` parameters.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;
import java.util.Optional;
import javax.sql.DataSource;

public final class CustomerRepository {
    private final DataSource dataSource;

    public CustomerRepository(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public int hardDelete(long id) throws SQLException {
        String sql = "DELETE FROM customers WHERE id = ?";
        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, id);
            return statement.executeUpdate();
        }
    }

    public boolean softDelete(long id) throws SQLException {
        String sql = "UPDATE customers "
                + "SET deleted_at = CURRENT_TIMESTAMP "
                + "WHERE id = ? AND deleted_at IS NULL";
        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, id);
            return statement.executeUpdate() == 1;
        }
    }

    public boolean restore(long id) throws SQLException {
        String sql = "UPDATE customers "
                + "SET deleted_at = NULL "
                + "WHERE id = ? AND deleted_at IS NOT NULL";
        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, id);
            return statement.executeUpdate() == 1;
        }
    }

    public Optional<Customer> findActiveById(long id) throws SQLException {
        String sql = "SELECT id, email, full_name FROM customers "
                + "WHERE id = ? AND deleted_at IS NULL";
        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, id);
            try (ResultSet result = statement.executeQuery()) {
                if (!result.next()) {
                    return Optional.empty();
                }
                return Optional.of(new Customer(
                        result.getLong("id"),
                        result.getString("email"),
                        result.getString("full_name")
                ));
            }
        }
    }

    public long countActive() throws SQLException {
        String sql = "SELECT COUNT(*) FROM customers WHERE deleted_at IS NULL";
        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql);
             ResultSet result = statement.executeQuery()) {
            result.next();
            return result.getLong(1);
        }
    }

    public record Customer(long id, String email, String fullName) {}
}
```

Key details in this code:

- `executeUpdate()` returns the **affected row count**. In `softDelete`, `true` indicates one row moved from active to deleted; `false` can mean the ID was not found or the row was already soft-deleted.
- `executeQuery()` returns a `ResultSet` to read data; `findActiveById` returns `Optional.empty()` if no active customer has that ID.
- `PreparedStatement#setLong` binds the ID safely and avoids concatenating input strings into SQL. Never use `Statement` with user-concatenated SQL.
- `try-with-resources` closes `ResultSet`, `PreparedStatement`, and `Connection` even when a `SQLException` occurs. With a connection pool, `close()` normally returns the connection to the pool per the `DataSource` implementation.
- For individual statements, commit behavior depends on the connection's `autoCommit` setting. If deletion must accompany other changes, use the **same `Connection`** and manage transactions explicitly.

For example, when a soft delete must accompany another change (such as writing an audit log): call `connection.setAutoCommit(false)`, execute both `PreparedStatement`s on the **same connection**, and `commit()` when all succeed; if any step fails, `rollback()`. Never open two independent connections for two steps and expect one rollback to undo both.

## 7. Constraints and Error-Prone Situations

### 7.1. Foreign Keys and Historical Data

Hard-deleting a customer who still has orders can cause constraint errors or lose dependent data if cascading is configured. Soft delete preserves the `orders.customer_id` link, yet the application must decide what happens to orders:

- Should historical orders remain stored and viewable by administrators?
- Should new orders be blocked once a customer is soft-deleted?
- When looking up orders, should soft-deleted customer details be hidden or shown depending on permissions?

No single `JOIN` or cascade setting fits every business case. Foreign keys guarantee the physical existence of the referenced row; they **do not guarantee** that the customer is still active in business terms.

### 7.2. `UNIQUE` Constraints When Recreating Records

Suppose there is a `UNIQUE(email)` constraint. Soft-deleting customer `an@example.com` **does not release** that email value, because the old row remains in the table. Creating a new customer with the same email can be rejected even though the UI no longer displays the old customer.

Depending on requirements, you can restore the old customer, keep emails unique across all history, or enforce uniqueness only among active rows. In PostgreSQL, one way to implement the last option is a **partial unique index**:

```sql
-- PostgreSQL; not verbatim portable syntax across all RDBMSs
CREATE UNIQUE INDEX uq_customers_active_email
ON customers (email)
WHERE deleted_at IS NULL;
```

This is a design alternative to a table-wide `UNIQUE(email)` constraint if emails should be reusable after soft delete. Other DBMSs offer different mechanisms; verify support on your system. Email case-sensitivity and restoration conflicts still require dedicated handling.

### 7.3. Concurrency and Repeated Deletes

The condition `WHERE id = ? AND deleted_at IS NULL` prevents a repeated soft delete from overwriting the deletion timestamp. However, "read first, check, then update" across multiple statements is exposed to concurrent modifications. If the system must detect concurrent updates, add a `version` column and include `WHERE version = ?` in the update, then inspect the affected row count.

When multiple operations must succeed or fail together, use a transaction. Lock contention, isolation levels, and pre-commit visibility depend on the DBMS and connection configuration.

### 7.4. Query Performance and Storage Cost

Soft deletes grow the number of stored rows over time. If nearly all queries include `WHERE deleted_at IS NULL`, evaluate indexes suited to real query patterns—such as combining search columns with status or using partial indexes where supported. A standalone index on a low-cardinality status flag may not be effective; measure with `EXPLAIN` and realistic data instead of adding indexes blindly.

Soft delete is an `UPDATE` carrying write and index-maintenance cost depending on the DBMS. Hard delete also carries constraint-check, logging, and storage-reclamation costs. If adopting a "soft delete first, purge later" strategy, establish retention policies, batched cleanup schedules, and deletion ordering for related data to avoid accidental deletions or oversized transactions.

### 7.5. Authorization and Data Erasure Requirements

A soft-deleted row can still be queried by SQL or an API endpoint missing a filter. Thus, beyond `deleted_at`, always enforce caller authorization; in multi-tenant applications, queries must also constrain `tenant_id` per schema and authenticated context.

Complying with personal data deletion requests or retention policies may require hard deletion, anonymization, and cleanup of replicas/backups; setting `deleted_at` alone is insufficient. Also distinguish business-level deletion from deletion in the security and compliance sense.

## 8. Choosing a Strategy and Verifying Results

**Prefer hard delete** when records need no recovery or history, dependent data behavior is clear, and data policies allow permanent removal. **Prefer soft delete** when recovery, audit trails, or historical links are required and all read paths are properly filtered. Some systems combine both: soft delete during a recovery window, followed by controlled hard deletion after the retention period.

You can verify these behaviors on a test database with the following steps:

1. Insert three customers, one of whom has a non-`NULL` `deleted_at`. Compare `COUNT(*)` with `COUNT(*) WHERE deleted_at IS NULL`.
2. Soft-delete an active customer via `PreparedStatement`; verify the list query no longer shows that customer while an admin query filtering `deleted_at IS NOT NULL` still finds them.
3. Add an order referencing the soft-deleted customer; compare `INNER JOIN` with and without `c.deleted_at IS NULL`, then test `LEFT JOIN` with the filter in `ON`.
4. Attempt a hard `DELETE` on a customer who still has orders under the example's `fk_orders_customer` foreign key: observe `SQLException` due to the referential constraint. Perform this on test data and roll back as needed.
5. Call soft delete twice on the same customer; confirm the first affects one row, the second affects zero rows, and `deleted_at` is not overwritten.

### Takeaway

`DELETE` removes a record from the table after commit; soft delete makes a record **disappear from the business view** only when every relevant query filters status correctly. In JDBC applications, correctness relies simultaneously on SQL, `PreparedStatement`/`ResultSet`, transactions, and data access rules. Treat deletion status as a core query predicate and design the data lifecycle from the start.
