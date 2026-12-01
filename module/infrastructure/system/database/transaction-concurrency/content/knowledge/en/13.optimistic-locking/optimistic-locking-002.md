# Version Column and Conditional UPDATE Statement

Optimistic locking is a technique for detecting update conflicts by checking whether data is still at the version a transaction read. Instead of locking a row at read time and holding the lock throughout processing, the application reads the data along with a **version**, performs its computation, and then issues a conditional UPDATE statement. The database accepts the change only if the version in the database still matches the version the application read.

The two core components are:

- **Version column:** a value that changes after each successful update, usually an incrementing integer.
- **Conditional UPDATE:** updates only when the identifier and version still match the data that was read.

If another transaction updated the row earlier, the version has changed. The subsequent transaction's UPDATE no longer matches the condition and updates no rows. The application detects the conflict via the affected row count, then re-reads the data, merges changes, or notifies the user.

This approach fits workloads with many reads and relatively few write conflicts, such as editing profiles, documents, configurations, or orders. It does not eliminate internal database locks; it changes when and how the application detects conflicts.

## 1. The Lost Update Problem Without Version Checking

Suppose a product has an inventory quantity of 10. Two requests read this quantity concurrently:

- Request A reads 10 and wants to subtract 2.
- Request B reads 10 and wants to subtract 3.

If each request computes the result in the application and writes an absolute value without checking whether the data has changed, the following can happen:

~~~text
Request A                         Request B
---------                         ---------
Read quantity = 10                Read quantity = 10
Compute 10 - 2 = 8                Compute 10 - 3 = 7
UPDATE quantity = 8
                                  UPDATE quantity = 7
                                  COMMIT
COMMIT
~~~

If A writes 8 and then B writes 7, the final result is 7. A's change has been overwritten. The system loses part of an update even though both requests read a valid value.

This is a **lost update**. The issue is not that the UPDATE statement is non-atomic; each individual UPDATE statement can still be atomic. The issue is that the new value was computed from an older version that the application did not re-verify at write time.

If the business intent is to reduce inventory by 2 and then by 3, the expected result might be 5. Writing an absolute value computed from the same read caused one update to be lost.

## 2. Adding a Version Column to a Table

A table can store the version as follows:

~~~sql
CREATE TABLE products (
    product_id BIGINT PRIMARY KEY,
    product_name VARCHAR(200) NOT NULL,
    available_quantity INTEGER NOT NULL,
    version BIGINT NOT NULL DEFAULT 0
);
~~~

Each row starts with a version, for example 0. When the application reads the product, it retrieves both the data and the version:

~~~sql
SELECT product_id, product_name, available_quantity, version
FROM products
WHERE product_id = 42;
~~~

Example result:

| product_id | product_name | available_quantity | version |
|---:|---|---:|---:|
| 42 | Keyboard | 10 | 7 |

The application keeps version 7 alongside the data it just read. When preparing to write, the application must tell the database to update only if the version is still 7.

A version column typically has the following characteristics:

- Declared NOT NULL so every row has a valid version token.
- Has an initial value, usually 0 or 1.
- Incremented after every successful update.
- Modified in the same UPDATE statement as the business data.
- Must not derive its new value merely by trusting client-supplied data; the application must use the read version and verify it at the database.

A version does not have to be a timestamp. An incrementing integer is usually easy to compare and independent of clocks across machines. A UUID or another token can be used if the design calls for it, provided every change generates a new token that is never reused in a way that causes conflicts to be missed.

## 3. Conditional UPDATE: Checking Version at Write Time

Suppose the application read the product row at version 7. It wants to reduce the quantity from 10 to 8. The conditional UPDATE statement is:

~~~sql
UPDATE products
SET available_quantity = 8,
    version = version + 1
WHERE product_id = 42
  AND version = 7;
~~~

There are two possible outcomes:

- **One row updated:** the row still had version 7 when the database evaluated the condition. The update succeeds and the version increments to 8.
- **Zero rows updated:** the product does not exist or the version is no longer 7. The application must determine whether this is a conflict or a not-found case according to its API rules.

After A updates successfully:

| product_id | available_quantity | version |
|---:|---:|---:|
| 42 | 8 | 8 |

Request B still holds version 7. If B executes:

~~~sql
UPDATE products
SET available_quantity = 7,
    version = version + 1
WHERE product_id = 42
  AND version = 7;
~~~

The database finds no row matching both conditions because the current version is 8. The number of updated rows is 0. B does not overwrite A's change.

The crucial point is that **the version check condition and the data modification live in the same UPDATE statement**. Do not split this into a SELECT version followed by an unconditional UPDATE, because another transaction can still update the row between the two statements.

## 4. How Two Competing Transactions Are Detected

The execution flow can be illustrated as follows:

~~~text
Database: quantity = 10, version = 7
              |
       +------+------+
       |             |
       v             v
   Request A      Request B
   read version 7 read version 7
       |             |
   compute qty    compute qty
   to 8           to 7
       |             |
       v             v
   UPDATE ...      UPDATE ...
   WHERE version=7 WHERE version=7
       |             |
       v             v
   1 row updated    No match
   version = 8      affected rows = 0
       |             |
       v             v
   Success          Conflict
                     |
                     v
              Re-read or report error
~~~

Both requests can read the same version. The database decides which request updates first. Once one UPDATE increments the version, remaining UPDATEs based on the older version no longer match.

In a relational database, an UPDATE statement still requires internal write synchronization mechanisms. An engine may acquire a row lock during the UPDATE execution to coordinate two competing write statements. Therefore, optimistic locking does not mean the database uses no locks. "Optimistic" means the application does not proactively hold a lock from read time throughout processing; conflicts are detected at write time.

## 5. Combining Version and Business Conditions in One UPDATE

The version protects updates based on the data that was read. It does not replace business conditions. An UPDATE statement can simultaneously check:

- Row identifier.
- The version the application read.
- Business status allowing the update.
- Conditions on quantity, balance, or limits.

Example of decrementing inventory only if the row has not changed and the quantity is still sufficient:

~~~sql
UPDATE products
SET available_quantity = available_quantity - 2,
    version = version + 1
WHERE product_id = 42
  AND version = 7
  AND available_quantity >= 2;
~~~

If one row is updated, both the version and inventory condition were satisfied. If zero rows are updated, one of the following occurred:

- The product does not exist.
- The version has changed.
- The current quantity is no longer sufficient.
- The product status does not allow updating, if the statement includes an additional status condition.

The application can re-read the row to distinguish these cases if it needs to return a specific message. Do not run a checking SELECT and assume the data will stay unchanged until the next write; when deciding whether to update, put the decision condition directly into the UPDATE itself.

Example of transitioning an order status:

~~~sql
UPDATE orders
SET status = 'CONFIRMED',
    version = version + 1
WHERE order_id = 1001
  AND version = 4
  AND status = 'PENDING';
~~~

The statement confirms the order only if it is still at version 4 and status PENDING. If another request already canceled or confirmed the order earlier, the UPDATE affects no row. The status condition enforces the state transition rule; the version condition detects whether the data changed since it was read.

## 6. Why Must the Version Be Incremented in the Same UPDATE?

A common implementation mistake is checking the version but forgetting to increment it:

~~~sql
-- Insufficient: version does not change after the update.
UPDATE documents
SET title = 'New title'
WHERE document_id = 42
  AND version = 7;
~~~

If the version stays 7, another request also holding version 7 can still satisfy the condition on a subsequent update. The conflict-detection mechanism stops working.

The version must be updated alongside the data:

~~~sql
UPDATE documents
SET title = 'New title',
    version = version + 1
WHERE document_id = 42
  AND version = 7;
~~~

When the database executes the statement successfully, the version moves from 7 to 8 in the same operation. Do not increment the version with a separate UPDATE after updating the data, because another transaction could interleave between the two statements or a failure could leave the data and version out of sync.

You must also ensure that every write path capable of modifying versioned data follows this rule. If a batch job, manual SQL script, or another service updates data without incrementing the version, a request holding an old version may fail to detect that change.

## 7. Checking the Affected Row Count

The application needs to read the updated row count from JDBC, the ORM, or the database driver. With a unique primary key, typical results are:

- **1:** update succeeded.
- **0:** no row matched the conditions.
- **Greater than 1:** recheck the condition or uniqueness assumption; with a proper primary key, this result should not happen.

JDBC example:

~~~java
String sql = """
    UPDATE products
    SET available_quantity = ?,
        version = version + 1
    WHERE product_id = ?
      AND version = ?
    """;

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setInt(1, newQuantity);
    statement.setLong(2, productId);
    statement.setLong(3, expectedVersion);

    int affectedRows = statement.executeUpdate();

    if (affectedRows == 1) {
        // Update succeeded.
    } else if (affectedRows == 0) {
        // Row not found or version changed.
        // Re-read if detailed classification is needed.
    } else {
        throw new IllegalStateException("Unexpected affected row count");
    }
}
~~~

This snippet only illustrates checking the UPDATE result. Transaction boundaries, commit/rollback, and exception mapping must be managed in the appropriate application layer.

With an UPDATE that increments the version, every successful execution modifies at least the version column. This helps avoid some driver differences between reporting matched rows versus rows whose values actually changed. Even so, you should understand the affected-row count contract of the driver in use.

Do not merely check that the statement did not throw an exception. An UPDATE affecting 0 rows is usually a valid outcome at the SQL level, but represents a conflict at the business level.

## 8. Handling Workflows When the Version Does Not Match

When affected rows equal 0, the application needs to choose a policy suited to the use case.

### 8.1. Re-Read and Attempt to Merge

For a document edit form, you can re-read the latest version and compare fields:

1. The user read version 7.
2. Someone else saved version 8.
3. The first request submits changes based on version 7.
4. The UPDATE does not match, returning 0 rows.
5. The application reads version 8 and displays the differences for the user to decide how to handle them.

Do not automatically overwrite version 8 with stale data if the business requires preserving others' changes. You can merge non-conflicting fields or ask the user to edit again.

### 8.2. Retry the Entire Operation When Business Rules Allow

Some operations can re-read, recompute, and retry updating with the new version. For example, incrementing a counter by 1 can be expressed directly with addition in SQL. In that case, there is no need to rely on an absolute value from an earlier read:

~~~sql
UPDATE counters
SET counter_value = counter_value + 1,
    version = version + 1
WHERE counter_id = 42;
~~~

This statement performs the increment on the current value in the database while still incrementing the version. If a limit condition is needed, it can be added to the WHERE clause.

For complex operations based on multiple read values, a retry must re-read the entire state and recompute the decision. Never just replace expectedVersion with the new version while keeping results computed from old data, as that can validate a decision that is no longer correct.

### 8.3. Return Conflict to the Client

For resource-editing APIs, the application can return HTTP 409 Conflict or a conflict response defined in the API contract. The response should help the client understand that the resource has changed and provide the information needed to reload it.

Some APIs use ETag/If-Match to express the same idea at the HTTP protocol level:

- The server returns an ETag corresponding to the resource version.
- The client sends the ETag in the If-Match header when updating.
- The server updates only if the ETag still matches.
- If it does not match, the server returns 412 Precondition Failed per HTTP semantics.

The ETag can be derived from the version or another representation token. Ensure the ETag changes whenever the relevant representation changes, and do not use a weak token when strong comparison is required.

## 9. Version Columns in ORMs, Especially JPA

In Java applications using JPA, optimistic locking can be declared with the @Version annotation:

~~~java
@Entity
@Table(name = "products")
public class Product {

    @Id
    private Long productId;

    private String productName;

    private Integer availableQuantity;

    @Version
    private Long version;
}
~~~

When an entity is read, the persistence provider remembers the version. When flushing or committing changes, the provider typically generates a conditional UPDATE equivalent to:

~~~sql
UPDATE products
SET product_name = ?,
    available_quantity = ?,
    version = ?
WHERE product_id = ?
  AND version = ?;
~~~

If no row is updated because the version changed, the provider reports an optimistic locking error, typically via OptimisticLockException or a framework-wrapped exception. Exact detection timing depends on flush, commit, and the provider.

Several points to keep in mind:

- The @Version field must be managed by the provider; the application should not arbitrarily increment the version when using this mechanism.
- Do not copy a version from a request body onto a managed entity and expect the provider to protect everything automatically.
- Handle exceptions at the appropriate transaction boundary; once a transaction is marked rollback-only, do not continue using it.
- With DTOs, you can pass the version the client read and use it as the update condition in the service or repository.
- Native SQL or bulk updates may take an execution path that does not automatically apply the @Version mechanism like normal entity updates. When using those write paths, ensure the version is checked and incremented properly, and refresh or clear the persistence context if needed.

Service example with a managed entity:

~~~java
@Transactional
public void renameProduct(Long id, String newName) {
    Product product = repository.findById(id)
        .orElseThrow(() -> new NotFoundException("Product not found"));

    product.setProductName(newName);
    // The persistence provider checks and updates @Version on flush/commit.
}
~~~

If two transactions both read the entity at version 7, the transaction that commits first advances the version to 8. The other transaction, upon flushing, fails to update the row with version 7 and receives an optimistic locking exception.

## 10. Integer Versions, Timestamps, and Other Tokens

There are several ways to represent a version, but you must evaluate which detects changes reliably.

| Version type | Advantages | Limitations |
|---|---|---|
| Incrementing integer | Easy to compare, clock-independent, clear changes | Must ensure every write path increments the version; must consider data type limits over the system's lifetime |
| Timestamp | Easy to correlate with update time, usable as a token | Precision may be insufficient; two close updates can share the same timestamp; clocks and rounding may differ |
| UUID/random token | Each update can generate a new token, no ordering needed | Does not indicate version order; must generate a new token each time and store/compare consistently |
| Content hash | Can detect representation changes | Expensive to compute; must precisely define which fields belong to the representation and handle normalized data |

An incrementing integer is the simplest and most common choice for optimistic locking in relational databases. Timestamps can be suitable for ETags or cache validators, but low-precision timestamps should not be used as the sole version if multiple updates can occur within the same time unit.

A version is a synchronization token, not necessarily the number of times a user edited a record. A transaction may update multiple fields while incrementing the version only once. The key rule is that any change capable of invalidating data read by a client must change the token.

## 11. Protection Scope of Versions and Limitations

Row-level versions protect concurrent updates on that individual row. They do not automatically protect invariants spanning multiple rows or multiple tables.

For example, suppose a rule states that total booked seats must not exceed a classroom's capacity. If each request updates a different booking row, the version of each individual booking row may fail to detect two requests collectively exceeding the total limit. You need to protect a shared resource or use an atomic update on a quota row:

~~~sql
UPDATE class_capacity
SET reserved_count = reserved_count + 1,
    version = version + 1
WHERE class_id = 100
  AND reserved_count < capacity;
~~~

If one row is updated, a seat has been reserved. If 0 rows are updated, the class may be full or nonexistent. Reservations and cancellations/releases should be handled within the same business model.

Other limitations:

- **Version bypassed in a write path:** a batch job or script updating data without incrementing the version can prevent other requests from detecting changes.
- **Multi-row updates:** each row needs its own appropriate token, or an aggregate-level protection mechanism is needed if invariants span multiple rows.
- **Transactions with external side effects:** a rollback or optimistic conflict does not undo emails, payments, or HTTP requests already executed. Side effects should be decoupled using Outbox and idempotency.
- **Excessive retries:** if conflicts are frequent, continuous retries increase load and latency. Re-evaluate contention levels, data design, or use pessimistic locking for hot spots.
- **Version not returned to the client:** if a client edits based on stale data without sending back a version token, the server cannot perform optimistic locking against the version the client read.

Optimistic locking is especially effective when conflicts are relatively rare. If many transactions continuously update the same hot row, conflicts and retries can become a significant overhead. In that case, you may need data partitioning, atomic updates, batching operations, or pessimistic locking.

## 12. When to Use Conditional UPDATE vs. Version?

The two techniques are closely related but not identical.

- **Conditional UPDATE** is a broad SQL technique: update only when conditions in the WHERE clause are satisfied. Conditions can be version, status, quantity, balance, or ownership.
- **Version-based optimistic locking** is a specific case: using a read version token to detect a concurrent change since read time.

Example checking only a business condition:

~~~sql
UPDATE inventory
SET available_quantity = available_quantity - 1
WHERE product_id = 42
  AND available_quantity > 0;
~~~

Example checking version:

~~~sql
UPDATE documents
SET title = 'Updated title',
    version = version + 1
WHERE document_id = 42
  AND version = 7;
~~~

Example combining both:

~~~sql
UPDATE inventory
SET available_quantity = available_quantity - 2,
    version = version + 1
WHERE product_id = 42
  AND version = 7
  AND available_quantity >= 2
  AND status = 'ACTIVE';
~~~

The combined statement requires that the data has not changed since the read, the product has sufficient quantity, and the status is still ACTIVE. When affected rows equal 0, the application can re-read to determine which condition is no longer true.

## 13. Design Checklist

When adding optimistic locking to a table or API, determine:

1. Which record is the unit of contention to protect: a single row or a multi-row aggregate?
2. How is the version column initialized, and is its data type appropriate?
3. Do all update paths modify the version?
4. Does the UPDATE verify the exact version the client or transaction read?
5. Does the application check the affected-row count and distinguish conflict from not-found?
6. On conflict, should the business logic re-read, merge changes, retry, or return an error to the client?
7. Are there external side effects that should be decoupled from the transaction?
8. Are conflicts rare enough for optimistic locking to be effective?
9. Does the API return a version or ETag for the client to send back on updates?
10. Do bulk/native updates and background jobs follow the same version rules?

## Conclusion

A version column and a conditional UPDATE statement form a simple yet effective optimistic locking mechanism. The application reads data alongside a version, performs its computations without holding a row lock throughout processing, and updates only if the version still matches. Incrementing the version in the same UPDATE enables subsequent writes to detect that the data has changed.

When affected rows equal 0, the application must handle the conflict according to business rules: re-read and merge, recompute, or return a conflict to the client. Business conditions such as sufficient quantity or allowed status can be placed in the same WHERE clause for the database to enforce atomically. Versioning protects concurrent changes within the scope of the token's target; for multi-row invariants or hot data, combine it with constraints, atomic updates, appropriate isolation levels, or another locking strategy.
