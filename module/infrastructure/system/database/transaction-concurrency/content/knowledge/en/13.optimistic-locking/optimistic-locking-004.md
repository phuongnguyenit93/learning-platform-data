# Incrementing the Version and Updating Data in the Same Atomic Operation

Optimistic Locking allows multiple transactions to read the same data without pre-locking the row. When a transaction wants to write, it checks whether the data is still at the version it read. A common approach is adding a version column to the table and performing the version check simultaneously with the UPDATE.

The core pattern has the form:

~~~sql
UPDATE product
SET price = 120.00,
    version = version + 1
WHERE id = 501
  AND version = 7;
~~~

The statement updates the row with id = 501 only if the current version still equals 7. If the update succeeds, version is incremented to 8 in that very same statement. If another transaction already updated the row and incremented the version earlier, the condition version = 7 is no longer true; the statement updates zero rows.

The decisive point is that checking and incrementing the version must occur in the same atomic operation. If the application runs SELECT version, compares it in memory, and then executes an UPDATE without a version condition, two transactions can still both pass the check and overwrite each other's data.

## 1. Why Is a Version Needed?

### 1.1. The Lost Update Scenario

Suppose the product table stores product prices:

~~~sql
CREATE TABLE product (
    id BIGINT PRIMARY KEY,
    price DECIMAL(12, 2) NOT NULL
);

INSERT INTO product (id, price)
VALUES (501, 100.00);
~~~

Two users open the product edit screen at the same time. Both read the price 100.00.

- User A changes the price to 120.00.
- User B changes the price to 110.00.
- A saves first.
- B saves afterward.

If the application only executes UPDATE by id, the final result can be 110.00. A's change of 120.00 has been overwritten without B knowing that the data changed since B opened the screen.

~~~sql
-- A
UPDATE product
SET price = 120.00
WHERE id = 501;

-- B
UPDATE product
SET price = 110.00
WHERE id = 501;
~~~

This is a lost update at the business layer. Both UPDATE statements are syntactically valid, but B's save operation relied on a stale copy of the data.

### 1.2. Attaching a Version Number to a Row

A version column can be added:

~~~sql
ALTER TABLE product
ADD COLUMN version BIGINT NOT NULL DEFAULT 0;
~~~

Each time an update succeeds, version increases by one. The application reads both the data and the version:

~~~sql
SELECT id, price, version
FROM product
WHERE id = 501;
~~~

Suppose both A and B read:

| id | price | version |
|---:|---:|---:|
| 501 | 100.00 | 7 |

Both hold version = 7 in their editing state. When A saves, the statement checks the version and increments it:

~~~sql
UPDATE product
SET price = 120.00,
    version = version + 1
WHERE id = 501
  AND version = 7;
~~~

One row is updated; version becomes 8.

When B saves with the old version:

~~~sql
UPDATE product
SET price = 110.00,
    version = version + 1
WHERE id = 501
  AND version = 7;
~~~

No row is updated because the current version is already 8. The application detects that the data changed and can prompt for reload, merge, or report a conflict to the user.

### 1.3. Version as a Marker of the Read State

The version does not necessarily describe the number of times a user edited the record. It is a marker to determine whether a row has changed since the read upon which the write operation depends.

A row might have:

~~~text
id = 501
price = 120.00
version = 8
~~~

If another update modifies description without incrementing version, a transaction holding an old description can overwrite that change undetected. Therefore, version must be incremented whenever any change within the protected scope occurs.

If multiple tables together form a business object, a single row's version may not be enough. A later section explains this limitation.

## 2. Checking and Incrementing Version in the Same UPDATE Statement

### 2.1. The Compare-and-Swap Pattern

The standard pattern is:

~~~sql
UPDATE table_name
SET column_a = :new_value,
    version = version + 1
WHERE id = :id
  AND version = :expected_version;
~~~

Three things happen in one statement:

1. The database engine locates the row with the matching identifier.
2. The version condition must match the version the application read.
3. If the condition is still true, the database engine updates the data and increments the version.

This is a form of compare-and-swap (CAS): write the new value only if the current state still equals the expected state. In this example, the compared value is version.

Checking the condition and modifying the row are executed atomically by the database engine's transaction mechanism. There is no window for the application between reading the current version and writing where another transaction can slip in and render the condition stale undetected.

### 2.2. Why Must the Version Be Incremented Directly Inside the UPDATE?

A common mistake:

~~~sql
SELECT version
FROM product
WHERE id = 501;

-- Application checks version = 7.

UPDATE product
SET price = 120.00
WHERE id = 501;

UPDATE product
SET version = version + 1
WHERE id = 501;
~~~

There are two separate UPDATE statements and the price update has no version condition. Another transaction can update between steps or before the price write runs. Incrementing the version afterward does not prove that the data was written based on the right version.

Another flawed variant:

~~~sql
SELECT version
FROM product
WHERE id = 501;

-- Compare in the application.

IF version = expected_version THEN
    UPDATE product SET price = new_price WHERE id = 501;
END IF;
~~~

Even if the version check passes at SELECT time, another transaction can still modify the row before the UPDATE. This is a race condition window between checking and writing.

Put the version condition directly into the WHERE clause of the UPDATE that modifies the data.

### 2.3. Updating Multiple Columns

All columns being modified should be updated together with the version:

~~~sql
UPDATE product
SET name = :name,
    price = :price,
    description = :description,
    version = version + 1
WHERE id = :id
  AND version = :expected_version;
~~~

If one transaction changes price and another changes description, both still compete on the same version. The later transaction detects that the version changed and must handle the conflict.

This protects the entire row. If business rules allow independent updates to distinct attribute groups, separate versions per part or field-level update statements with clear rules can be designed. However, splitting versions increases complexity and can leave cross-column invariants unprotected.

### 2.4. Incrementing Version Even When Business Values Do Not Change

Suppose a statement updates with the same current value:

~~~sql
UPDATE product
SET price = 100.00,
    version = version + 1
WHERE id = 501
  AND version = 7;
~~~

The version still increments. This is usually the desired behavior because it confirms that a write operation based on version 7 took place and invalidates stale reads.

If the statement only assigns price = 100.00 without incrementing version, some drivers or database engines may report 0 changed rows when values did not change. That makes interpreting the row count harder and can prevent the change from being recognized as a new version.

Some database engines distinguish matched rows from actually modified rows. Incrementing the version in the same UPDATE guarantees an actual modification when the operation succeeds, though the application must still understand the exact semantics of the driver in use.

## 3. Two Concurrent Transactions

### 3.1. Execution Schedule When Both Read Version 7

Suppose the current price is 100.00 and version = 7.

~~~text
Time            Transaction A                Transaction B
----------------------------------------------------------------
t1              SELECT price, version
                -> 100.00, 7

t2                                          SELECT price, version
                                            -> 100.00, 7

t3              UPDATE ... WHERE version=7
                -> updates 1 row
                -> version = 8

t4              COMMIT

t5                                          UPDATE ... WHERE version=7
                                            -> updates 0 rows
                                            -> conflict
----------------------------------------------------------------
~~~

A and B do not need to lock the row from read time. Both can read version 7. The conflict is detected at write time.

When B executes UPDATE, the database engine ensures the statement cannot write under the stale version condition if the row was already modified by A. Depending on the database engine and isolation level, B may have to wait for A to finish before re-evaluating the condition, or may receive a serialization error. The critical outcome is that B cannot silently overwrite the row based on version 7.

### 3.2. What Happens If A Rolls Back?

If A executes UPDATE but subsequently executes ROLLBACK, A's value and version are not confirmed.

When B proceeds, if the version is still 7 and the row still exists, B's condition can evaluate to true. B is allowed to update based on version 7.

This demonstrates why version must change alongside the data within the same transaction. If the application increments version outside the transaction or in a separate transaction, data and version can get out of sync.

### 3.3. Who Wins?

With optimistic locking, the winner is usually the first transaction to successfully execute the conditional UPDATE and commit. The other transaction detects a conflict when the version condition no longer holds or when the database engine returns a conflict error.

"First" here does not necessarily mean the user who clicked the button first. It depends on the actual order of write operations and how the database engine coordinates contention.

Optimistic locking does not guarantee that write operations never wait. Two UPDATEs on the same row may still have to wait on each other at the database layer. The difference is that the application does not lock the row upfront throughout reading and computation; it uses the version to detect whether data changed before writing.

## 4. Interpreting the Updated Row Count

### 4.1. One Row Updated

If the UPDATE targets a unique primary key and returns an updated row count of 1, the compare-and-swap operation succeeded.

~~~sql
UPDATE product
SET price = 120.00,
    version = version + 1
WHERE id = 501
  AND version = 7;
~~~

The application can treat the write as having passed the version check. If inside a larger transaction, COMMIT must still succeed before reporting that the change is confirmed.

### 4.2. Zero Rows Updated

If row count equals 0, one of several situations may have occurred:

- Row id = 501 no longer exists.
- The row still exists, but version is no longer 7.
- The user lacks permission to update the row and a security policy prevented the row from being selected.
- An additional condition in WHERE is no longer true.
- The database engine or driver reports row counts under different semantics than the application assumes.

For a statement using only primary key and expected version, the two most common causes are that the row was deleted or the version changed.

The application can run a new SELECT to distinguish them, if distinguishing matters to the business logic:

~~~sql
SELECT id, price, version
FROM product
WHERE id = 501;
~~~

If no row remains, return "not found." If the row exists with a different version, return "data has changed." Note that the subsequent SELECT only reflects the state at the moment of the new read; another transaction can still modify the data afterward.

Some APIs intentionally avoid distinguishing the two cases to avoid leaking resource existence or to simplify the interface. This is a business and security decision.

### 4.3. Do Not Use Row Count as Proof of Commit

A row count of 1 indicates that the UPDATE matched and performed the update within the current transaction. If the transaction later executes ROLLBACK or COMMIT fails, the change does not become committed data.

The processing flow should separate:

1. UPDATE returns one row.
2. Transaction COMMIT succeeds.
3. Application emits a success notification or executes post-commit side effects.

If an email is sent or an event is published before COMMIT and the transaction rolls back, external systems may receive notifications about a change that was never confirmed. A transactional outbox can be used to record the event in the same transaction and publish it after commit.

### 4.4. UPDATE ... RETURNING

Some database engines support returning the row after updating. For example, PostgreSQL:

~~~sql
UPDATE product
SET price = 120.00,
    version = version + 1
WHERE id = 501
  AND version = 7
RETURNING id, price, version;
~~~

If a row is returned, the application receives the new state in the same operation. If no row is returned, the condition did not match.

SQL Server has the OUTPUT syntax:

~~~sql
UPDATE product
SET price = 120.00,
    version = version + 1
OUTPUT inserted.id, inserted.price, inserted.version
WHERE id = 501
  AND version = 7;
~~~

Syntax and result retrieval depend on the database engine. MySQL typically uses affected rows and can run a subsequent SELECT in the same transaction if the new version is needed.

## 5. Versioning for INSERT and DELETE

### 5.1. INSERT New Rows

When creating a new row, the application initializes version according to a consistent convention, usually 0 or 1:

~~~sql
INSERT INTO product (id, name, price, version)
VALUES (501, 'Keyboard', 100.00, 0);
~~~

A DEFAULT can be set in the schema:

~~~sql
ALTER TABLE product
ALTER COLUMN version SET DEFAULT 0;
~~~

ALTER COLUMN syntax varies across database engines. Define the default directly in the schema or in the INSERT statement so all data creation paths follow the same rule.

If version = 0 is used on creation, the first update advances it to 1. If version = 1 is used, the first update advances it to 2. The starting value matters less than consistency across all application components.

### 5.2. DELETE with a Version Condition

Deleting a row also needs to verify the read version:

~~~sql
DELETE FROM product
WHERE id = 501
  AND version = 7;
~~~

If the row was already updated to version 8, the DELETE does not match. The application detects that the user is attempting to delete a stale copy of the data.

There is no need to increment the version before deleting because the row will no longer exist. The version condition in DELETE acts as the compare-and-swap.

If deletion fails due to a version mismatch, the application can reload and ask the user to confirm deleting the new state. Automatically re-deleting with the new version could erase someone else's changes that the user never saw.

### 5.3. Soft Delete

If using a deleted_at column or DELETED status, the operation is an UPDATE and must increment version:

~~~sql
UPDATE product
SET deleted_at = CURRENT_TIMESTAMP,
    version = version + 1
WHERE id = 501
  AND version = 7;
~~~

Every query reading active data must apply the appropriate soft-delete condition. A soft delete is still a state transition and must participate in optimistic locking like any other modification.

## 6. Conditional Updates for Inventory and Balances

Version is not the only way to check conditions before writing. Version can be combined with business conditions in the same UPDATE.

### 6.1. Non-Negative Inventory Decrement

Suppose the inventory table has:

~~~sql
CREATE TABLE inventory (
    sku VARCHAR(50) PRIMARY KEY,
    available INT NOT NULL,
    version BIGINT NOT NULL DEFAULT 0
);
~~~

A transaction wants to reserve 3 items, only if inventory is sufficient:

~~~sql
UPDATE inventory
SET available = available - 3,
    version = version + 1
WHERE sku = 'BOOK-01'
  AND version = 12
  AND available >= 3;
~~~

This operation simultaneously checks:

- The right product.
- Version is still 12.
- Available inventory is at least 3.
- If all conditions hold, decrements inventory and increments version atomically.

If row count equals 0, it could be because version changed, the row does not exist, or inventory is insufficient. The application must determine how to handle it according to business rules.

### 6.2. Atomic Conditional Updates Do Not Always Need a Version

If you only need to guard a balance/inventory invariant, a conditional UPDATE may suffice:

~~~sql
UPDATE inventory
SET available = available - 3
WHERE sku = 'BOOK-01'
  AND available >= 3;
~~~

The database engine evaluates the condition and updates the row atomically. If row count equals 1, inventory was deducted; if 0, the row does not exist or stock is insufficient.

Adding a version is useful when the application has read a specific state and needs to detect any change to the row since that read. If business logic only needs to guarantee available is non-negative, the condition available >= 3 expresses the invariant more directly.

Both can be combined if the application needs both guarantees. Do not add a version simply because every UPDATE "must" have one; identify which conditions actually require protection.

### 6.3. Balance Updates

A funds transfer example might check for a non-negative balance:

~~~sql
UPDATE account
SET balance = balance - 100,
    version = version + 1
WHERE id = 10
  AND version = 5
  AND balance >= 100;
~~~

If the statement succeeds, the row is updated based on version 5 and sufficient balance. However, a transfer also requires updating the recipient account in the same transaction, handling lock ordering between the two accounts, and ensuring both changes commit or roll back together.

Per-row versioning does not replace transactions for multi-row business operations.

## 7. Example with JDBC

### 7.1. Reading Version and Data

~~~java
String selectSql = """
    SELECT id, price, version
    FROM product
    WHERE id = ?
    """;

try (PreparedStatement statement = connection.prepareStatement(selectSql)) {
    statement.setLong(1, productId);

    try (ResultSet resultSet = statement.executeQuery()) {
        if (!resultSet.next()) {
            throw new ProductNotFoundException(productId);
        }

        BigDecimal price = resultSet.getBigDecimal("price");
        long expectedVersion = resultSet.getLong("version");

        // Use this data for computation or display.
    }
}
~~~

The application retains expectedVersion alongside the read data. Even if a user spends a long time editing on screen, expectedVersion remains the version from the initial load.

### 7.2. Updating and Checking Row Count

~~~java
String updateSql = """
    UPDATE product
    SET price = ?,
        version = version + 1
    WHERE id = ?
      AND version = ?
    """;

try (PreparedStatement statement = connection.prepareStatement(updateSql)) {
    statement.setBigDecimal(1, newPrice);
    statement.setLong(2, productId);
    statement.setLong(3, expectedVersion);

    int updatedRows = statement.executeUpdate();

    if (updatedRows == 0) {
        throw new OptimisticLockConflictException(productId);
    }

    if (updatedRows != 1) {
        throw new IllegalStateException(
            "Expected to update one product, got " + updatedRows
        );
    }
}
~~~

With a unique primary key, valid row counts are usually 0 or 1. If a statement targets multiple rows, define clearly how the row count should be interpreted.

This example only illustrates the execution part. In a real application, manage transactions, roll back on error, and report success only after commit.

### 7.3. Using Explicit Transactions

~~~java
connection.setAutoCommit(false);

try {
    // Read data and expectedVersion if needed.
    // Run UPDATE with version condition.
    // Check updated row count.

    connection.commit();
} catch (SQLException | RuntimeException ex) {
    connection.rollback();
    throw ex;
}
~~~

If the transaction updates only one row and the UPDATE statement is the entire business operation, auto-commit may be sufficient. If multiple statements must succeed together, wrap them in an explicit transaction.

When using a connection pool, never return a connection to the pool with an open transaction or autoCommit=false state left behind. Finish the transaction and restore connection state according to the pool/framework management rules.

## 8. Optimistic Locking with JPA and Hibernate

### 8.1. Using @Version

JPA supports optimistic locking through an attribute marked with @Version:

~~~java
@Entity
@Table(name = "product")
public class Product {

    @Id
    private Long id;

    private BigDecimal price;

    @Version
    private Long version;

    // getters/setters
}
~~~

When an entity is read, the persistence provider retains its current version. When the entity is modified and flushed, the provider emits a version-conditioned UPDATE according to its mechanism and increments the version.

The generated SQL typically looks similar to:

~~~sql
UPDATE product
SET price = ?,
    version = ?
WHERE id = ?
  AND version = ?;
~~~

Column names, how the version is incremented, and flush timing depend on the provider and mappings. Do not assume the generated SQL matches the illustrative example verbatim.

### 8.2. OptimisticLockException

If the row was modified by another transaction, Hibernate/JPA's UPDATE may fail to update the expected row. The provider reports an optimistic locking error, typically via OptimisticLockException or a Hibernate/Spring-specific exception.

The error can surface at:

- Calling flush.
- Executing a query that triggers a persistence context flush.
- Transaction commit.

Therefore, catching exceptions only around the save call without covering transaction commit can miss the moment the error is actually thrown.

### 8.3. Do Not Manually Modify Version When Using @Version

When the provider manages @Version, do not manually increment the version field in business code:

~~~java
product.setVersion(product.getVersion() + 1); // Do not do this manually
~~~

The provider needs to control the old and new version values to detect conflicts. Manually altering the version can cause errors, violate the persistence context's expectations, or break optimistic locking.

If direct updates via JPQL bulk update or native SQL are needed, understand that bulk statements typically bypass per-entity lifecycle and dirty checking. They may not automatically increment @Version or synchronize entity state held in the persistence context.

### 8.4. Bulk Updates and Native SQL

A JPQL bulk update such as:

~~~java
@Modifying
@Query("""
    update Product p
    set p.price = :price
    where p.id = :id
    """)
int updatePrice(Long id, BigDecimal price);
~~~

can update data without applying per-entity automatic optimistic locking. If version protection is needed, include the version in the condition and increment it in the same statement:

~~~java
@Modifying
@Query("""
    update Product p
    set p.price = :price,
        p.version = p.version + 1
    where p.id = :id
      and p.version = :expectedVersion
    """)
int updatePrice(
    Long id,
    Long expectedVersion,
    BigDecimal price
);
~~~

Then check the updated row count. If the persistence context holds a Product with the same id, refresh or clear the context appropriately to avoid continuing to use an entity with a stale version.

Do not mix native SQL updates and managed entities in the same transaction without a clear state synchronization strategy.

## 9. Protection Scope and Limitations of Versioning

### 9.1. A Single-Row Version Protects One Row

Suppose a transaction reads two rows:

~~~sql
SELECT available FROM inventory WHERE sku = 'A';
SELECT available FROM inventory WHERE sku = 'B';
~~~

It checks A's version when updating A, but does not check B's version. If B changes after the read, a business result computed from both A and B may already be stale.

If a transaction depends on multiple rows, protect all data influencing the decision or use an appropriate isolation mechanism/constraint.

### 9.2. Version Does Not Automatically Protect Predicates

Suppose a room must not have two overlapping bookings. The application queries and receives 0 rows, then inserts a booking.

There is no row in the query result from which to obtain a version. Two transactions that both read an empty result and insert a booking can still violate the rule if only using a version on the new row.

Protection options include:

- An appropriate exclusion constraint if supported by the database engine.
- Locking a representative row for the room before checking and inserting the booking.
- SERIALIZABLE with serialization failure handling.
- A data structure or aggregate row representing the scope to protect.

A version on a representative row can also work if all related transactions update or increment that row's version under the same protocol. If any write flow bypasses the representative row, the guarantee breaks.

### 9.3. Multiple Tables in One Aggregate

A business object may span an order table and an order_item table. If a user reads the entire order and edits a line item, a version on the order table protects changes only if every order_item update path coordinates with the order's version.

You can maintain a version on the aggregate root row and increment it in the same transaction whenever any child component changes. Alternatively, use individual row versions and protect cross-row invariants with another mechanism.

The design must clearly define aggregate boundaries and all write paths. A version field is only effective when every involved writer obeys the same rule.

### 9.4. Version Does Not Replace Data Constraints

Optimistic locking resolves conflicts between transactions operating on stale versions. It does not replace:

- PRIMARY KEY and UNIQUE to prevent duplicate data.
- FOREIGN KEY to protect referential integrity.
- CHECK to enforce row-level conditions.
- Transactions to ensure a group of changes succeed together.
- SERIALIZABLE or range protection mechanisms when cross-row invariants are required.

For example, two transactions inserting the same email still require a UNIQUE constraint. A version field on two different newly inserted rows cannot prevent them from creating duplicate emails.

## 10. Choosing a Version Type and Increment Rule

### 10.1. Incrementing Integer

BIGINT is usually a straightforward choice:

~~~sql
version BIGINT NOT NULL DEFAULT 0
~~~

Advantages:

- Exact comparison.
- Easy to increment with version = version + 1.
- Independent of clock precision.
- Easy to map in JDBC and ORMs.

Consider integer limits if a single row is updated at an extremely high frequency over a long period. BIGINT has a huge range, yet increments still have an upper bound and can fail on overflow.

### 10.2. Timestamp

Some systems use updated_at or a timestamp as a version marker. This approach carries risks:

- Timestamp precision may be lower than update throughput.
- Two updates may receive the exact same timestamp value.
- System clocks can skew or be adjusted.
- Time zones and value normalization can cause confusion.
- Timestamp comparisons require matching precision between the application and database.

If using a timestamp, guarantee that each write produces a distinct value sufficient to detect conflicts. An incrementing integer is generally simpler and more reliable for single-row optimistic locking.

### 10.3. UUID or Version Token

Some designs replace an integer version with a new random token on every update:

~~~sql
UPDATE document
SET content = :content,
    version_token = :new_token
WHERE id = :id
  AND version_token = :expected_token;
~~~

The token must be freshly generated with sufficient uniqueness and changed atomically with the data. This can fit cases where clients pass opaque ETags or version tokens, though it is inconvenient for tracking update counts.

### 10.4. Disallow NULL

Version should be NOT NULL. If version is NULL, the comparison:

~~~sql
WHERE version = NULL
~~~

does not evaluate like standard equality in SQL; the result is UNKNOWN. This can cause UPDATEs to fail to match or force the application to handle special cases.

Initialize version for every row and use an appropriate DEFAULT. When adding the column to an existing table, run a migration to backfill existing rows before enforcing NOT NULL if required by the database engine.

## 11. Retries and Conflict Merging

### 11.1. Do Not Automatically Re-Write with the New Version Without Re-Reading

When UPDATE returns 0 rows, the application can reload the new data. However, do not simply swap expectedVersion to the new version and resend the exact values computed from the stale copy.

For example, B reads balance = 1000 and wants to subtract 200. A already subtracted 100, so the current balance is 900. If B simply changes expectedVersion from 7 to 8 and resends a command setting balance = 800, that result would happen to be wrong if the intent was subtracting 200—or even if intended, if B computed an absolute value or overwrote multiple fields based on stale state, resending can wipe out A's change.

Safe workflow:

1. Load the new data and version.
2. Determine whether the user's change is still valid.
3. Recompute derived values from the new data if necessary.
4. Ask the user to merge if two changes cannot be combined automatically.
5. Issue a new UPDATE with the new expectedVersion.
6. If it conflicts again, apply a bounded retry policy.

### 11.2. Distinguishing Relative and Absolute Operations

Relative operation:

~~~sql
UPDATE account
SET balance = balance - 100,
    version = version + 1
WHERE id = 10
  AND version = 7;
~~~

Absolute operation:

~~~sql
UPDATE product
SET price = 120.00,
    version = version + 1
WHERE id = 501
  AND version = 7;
~~~

Relative operations can be recomputed on the new state if business rules allow. Absolute operations usually express an intent to set a specific value; if the data changed, conflicts with another user's edits must be considered.

Not every operation can be merged automatically. The decision depends on business semantics, not merely SQL capabilities.

### 11.3. Retrying the Entire Transaction When Needed

If a transaction involves multiple reads and writes, an optimistic locking error can invalidate the entire computation. In that case, reload the data and re-run the whole business unit.

Do not retry only the final UPDATE statement if earlier decisions depended on stale data.

If the error occurs at commit, the current transaction may already be rollback-only. Start a fresh transaction for the next attempt.

### 11.4. Retry Limits and Backoff

Unbounded retries can make a hot resource worse. You should:

- Limit the number of attempts.
- Use exponential backoff and jitter when many clients compete.
- Track conflict counts.
- Return a retryable error when the limit is exceeded.
- Switch to explicit locking or queuing if a resource experiences continuous conflicts.

If a user is editing a form, returning "the data was updated by someone else" and letting them reload/merge is usually better than silently retrying multiple times without the user knowing.

## 12. Integrating with HTTP ETag and If-Match

Optimistic versioning can extend to APIs. The server returns a version or ETag:

~~~http
HTTP/1.1 200 OK
ETag: "product-501-v7"
Content-Type: application/json
~~~

The client sends the update request with If-Match:

~~~http
PUT /products/501
If-Match: "product-501-v7"
Content-Type: application/json

{
  "price": 120.00
}
~~~

The server uses the version from the ETag as expectedVersion:

~~~sql
UPDATE product
SET price = 120.00,
    version = version + 1
WHERE id = 501
  AND version = 7;
~~~

If no row is updated because the version changed, the API can return HTTP 412 Precondition Failed when the If-Match condition no longer holds. Some APIs use 409 Conflict for business conflicts. Choose consistent semantics and document them clearly.

The ETag should be a token representing the resource state to protect. If the response contains data from multiple tables while the ETag only reflects one table's version, it may miss changes in the other tables.

ETags can also be weak or strong per HTTP semantics. With If-Match, use a strong validator when strict version conditions are required.

## 13. Testing Optimistic Locking

### 13.1. Testing Conflicts with Two Transactions

A test must prove that two transactions can read the same old version, yet only one write succeeds.

Sequence:

1. Create product with version = 7.
2. Open transaction A and transaction B.
3. Both A and B read version = 7.
4. A runs UPDATE with version = 7; verify row count = 1.
5. A runs COMMIT.
6. B runs UPDATE with version = 7; verify row count = 0 or a concurrency error depending on DB/isolation.
7. Re-read the row and verify A's value and version = 8 are preserved.

Do not test only with a single transaction, as that does not prove the race condition is prevented.

### 13.2. Using Barriers to Control Ordering

In multi-threaded tests, use CountDownLatch, CyclicBarrier, or an equivalent synchronization tool to ensure both threads have read the version before allowing either thread to write.

Using only Thread.sleep allows execution schedules to vary across runs and makes tests flaky.

### 13.3. Testing Rollback

Another test should verify that if A runs UPDATE and then ROLLBACK, the version and data revert to the previous state. B holding the old expectedVersion must be able to update successfully if no other changes occurred.

### 13.4. Testing All Write Paths

If the application has multiple update paths:

- REST API.
- Batch jobs.
- Admin tools.
- Scheduled tasks.
- Native SQL.
- ORM entity updates.
- Triggers or stored procedures.

Ensure all write paths increment the version under the same rule. Even a single flow bypassing the version can cause all other flows to miss changes.

### 13.5. Testing Deletes and Bulk Updates

Test separately:

- DELETE with an old version condition.
- Soft delete incrementing the version.
- Bulk update incrementing the version and checking the expected version.
- Updates that do not alter business values still increment the version if that is the convention.
- Row counts when nonexistent vs. when version mismatches.
- Impact on entities managed in the persistence context.

## 14. Common Design Mistakes

**Only running SELECT version and comparing in the application.**

Checking and writing are not atomic. Another transaction can modify the row after SELECT. Put expectedVersion in the WHERE clause of UPDATE.

**Updating data and incrementing version in separate statements.**

Another operation can interleave between them or one statement can fail, leaving version and data out of sync. Update both in the same UPDATE statement and same transaction.

**Having some write paths that do not increment version.**

A batch job or native SQL bypassing version lets old clients still write successfully. Standardize the rule across all writers.

**Checking only one row's version for a multi-row rule.**

One version does not represent the entire dataset the business logic read. Protect all dependencies or use SERIALIZABLE/constraints/guard rows.

**Automatically retrying with the new version while keeping the old calculation.**

Can overwrite others' changes. Must re-read and recompute or ask for a merge.

**Reporting success immediately after UPDATE before COMMIT.**

Commit can still fail. Announce success only after the transaction completes successfully.

**Using a low-precision timestamp as the version.**

Two close updates can produce the same timestamp. Use an incrementing integer or a token with sufficiently strong uniqueness.

**Manually modifying the @Version field in JPA.**

The provider manages the version. Do not manually increment this field on the entity when using the @Version mechanism.

**Ignoring the updated row count.**

Fails to detect conflicts and continues reporting success. Check the row count or exception per the driver/provider contract.

## 15. Implementation Workflow in an Application

An update flow with optimistic locking can be structured as follows:

~~~text
Client requests to read resource
        |
        v
Server reads data and version
        |
        v
Client edits data
        |
        v
Client sends data + expectedVersion
        |
        v
Server runs conditional UPDATE
        |
        +---- row count = 1 ----> COMMIT succeeds
        |                              |
        |                              v
        |                         Return new result
        |
        +---- row count = 0 ----> Conflict or resource does not exist
                                       |
                                       v
                               Reload / merge / return error
~~~

Key decisions:

1. Identify which columns and relationships are protected by the version.
2. Add a NOT NULL version with a consistent initial value.
3. Include expectedVersion in the WHERE clause of every UPDATE/DELETE requiring protection.
4. Increment version in the same atomic operation that modifies data.
5. Check the row count or exception.
6. Commit before returning a success result.
7. Handle conflicts via reload, merge, or bounded retry.
8. Ensure every write path obeys the rule.
9. Test with two transactions running genuinely concurrently.

A version field establishes a protocol among writers. It only works when all writers adhere to the same convention.

## 16. When Should You Use Version-Based Optimistic Locking?

This approach is generally suitable when:

- Many transactions read the same data while few write concurrently.
- Users may keep edit forms open for extended periods.
- You do not want to lock rows while users think.
- You need to detect whether a record was modified by someone else before saving.
- Conflicts can be handled by reloading, merging, or asking for confirmation.
- Most writes target a single row or a well-bounded aggregate.

Consider explicit locking or another mechanism when:

- A hot row is continuously updated.
- Transactions frequently have to retry.
- Pre-commit computation is expensive and often invalidated.
- Business logic depends on predicates or multiple rows that a single-row version cannot protect.
- Cross-row rules need protection via SERIALIZABLE, constraints, or guard rows.

Optimistic locking does not make every write lock-free or wait-free. It shifts part of conflict detection to write time and allows prior reads to proceed without holding row locks throughout processing.

The version condition, data modification, and version increment must reside in the same atomic statement. That is what guarantees a transaction writes only when the current state is still the exact state it read and relied upon.
