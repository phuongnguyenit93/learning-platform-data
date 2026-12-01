# Version Comparison Mechanism When Updating Data

In the optimistic locking model, the application assumes that write conflicts do not occur frequently. A transaction can read data without holding a write lock while the user or program is processing. When updating, it checks whether the data is still at the version it read.

A common approach is adding a version column to each row. When reading, the application saves the version value. When writing, the `UPDATE` statement succeeds only if the version in the database still equals the value that was read. If another transaction has updated the row and incremented the version, the comparison condition is no longer true; the update statement affects no rows, and the application detects the conflict.

This is an atomic **compare-and-update** operation, commonly implemented with a SQL statement containing a `WHERE version = ?` condition. It prevents an update based on stale data from silently overwriting a newer update.

## 1. Why Is Version Comparison Needed?

Suppose a product has a price of 100 and version 7. Two staff members open the product edit screen at the same time. Both read price 100, version 7.

- Staff member A changes the price to 110 and saves first.
- Staff member B changes the price to 95 based on the previously read data and saves afterward.

If B's update statement only filters by `id`, it can overwrite 110 with 95. The system does not realize that B is saving from a stale copy of the data. This is a **lost update** situation.

With version checking, A's update increments the version from 7 to 8. When B sends an update request with version 7, the version condition no longer matches. B receives a conflict notification and can reload the latest data before deciding how to proceed.

## 2. Designing the Version Column

A table can store the version number using an incrementing integer type:

```sql
CREATE TABLE products (
    product_id BIGINT PRIMARY KEY,
    name       VARCHAR(200) NOT NULL,
    price      DECIMAL(12, 2) NOT NULL,
    version    BIGINT NOT NULL DEFAULT 0
);
```

Each row starts with a version. When a meaningful update to the protected data succeeds, the version must be incremented.

Example initial data:

| product_id | name | price | version |
|---:|---|---:|---:|
| 42 | Keyboard | 100.00 | 7 |

The application reads the row and stores both the data and the version:

```sql
SELECT product_id, name, price, version
FROM products
WHERE product_id = 42;
```

The application receives `price = 100.00` and `version = 7`. When the user edits the price, the application sends back version 7 as a verification condition confirming that the change was created from that version of the data.

`version` should be a trustworthy value managed by the database or the write layer. Do not allow the application to arbitrarily reset the version to an older value, because doing so could allow an outdated update to pass the comparison.

## 3. Update Statement with Version Condition

The update statement uses both the primary key and the version that was read:

```sql
UPDATE products
SET price = 110.00,
    version = version + 1
WHERE product_id = 42
  AND version = 7;
```

The parts of the statement serve different roles:

- `product_id = 42` identifies the row to update.
- `version = 7` confirms that the row is still at the version the application read.
- `version = version + 1` transitions the row to the new version within the same update statement.

The comparison and version increment happen within a single SQL operation. Two transactions cannot both succeed based on an old version of the same row under normal execution: the first transaction to update successfully causes the version condition of the later transaction to become false.

The application must check the affected row count:

| Affected row count | Meaning |
|---:|---|
| `1` | The row exists and the version matched; the update succeeded |
| `0` | No row matched both the primary key and the version; the row may have been deleted or the version may have changed |

A result of `0` is typically handled as an optimistic conflict or missing data. If business logic needs to distinguish between the two cases, the application can re-read to check, bearing in mind that the state can still change again after that read. A `0` must never be treated as a successful update.

## 4. Two Transactions Updating the Same Version

Suppose `T1` and `T2` both read product `42` at version 7:

| Time | Transaction T1 | Transaction T2 | Row state |
|---|---|---|---|
| 1 | Reads price 100, version 7 | | Price 100, version 7 |
| 2 | | Reads price 100, version 7 | Price 100, version 7 |
| 3 | Updates with `WHERE version = 7`, succeeds | | T1's new price, version 8 |
| 4 | | Updates with `WHERE version = 7`, no matching row | T1's new price, version 8 |
| 5 | Commits | Detects conflict and handles it | T1's new price is preserved |

The sequence can be illustrated as follows:

```text
T1: read version 7 ── UPDATE ... WHERE version = 7 ──► success, version 8

T2: read version 7 ───────────────── UPDATE ... WHERE version = 7
                                       │
                                       └─ 0 rows affected: conflict
```

T2 does not overwrite the value saved by T1. The system has turned a potentially data-losing update into a detectable and handleable conflict.

## 5. Conflict Handling Workflow at the Application Layer

When an update statement affects zero rows, the application must decide the next step based on business requirements. A common workflow includes:

1. Read the data along with its current version.
2. Let the user or business logic make changes to that data.
3. Issue `UPDATE` with the primary key and the read version, while incrementing the version.
4. Check the affected row count.
5. If the update succeeds, proceed to commit the transaction.
6. If no row matches, reload the data and report a conflict; then request a new decision or apply business-approved merge rules.

Pseudocode example:

```text
current = loadProduct(productId)
edited = applyUserChanges(current)

affected = updateProduct(
    productId = current.id,
    expectedVersion = current.version,
    newPrice = edited.price,
    incrementVersion = true
)

if affected == 1:
    reportSuccess()
else:
    latest = loadProduct(productId)
    reportConflict(latest)
```

You should not automatically resend the old value unchanged with the new version without re-reading and re-evaluating the data. Doing so only swaps the version condition so it can overwrite newer data; the risk of a lost update remains, merely delayed.

If the change is a transformation that can be safely applied to the new value, the application can recompute it on the new version. For example, a request to "increase quantity by 2" can be expressed as an atomic update `quantity = quantity + 2` if business rules allow it. However, a request to "set quantity to 10 based on the quantity 8 that was read" needs to be reconsidered when the current quantity has already changed.

## 6. Version Comparison vs. Checking Old Values

Another approach is to include the old value in the `WHERE` clause:

```sql
UPDATE products
SET price = 110.00
WHERE product_id = 42
  AND price = 100.00;
```

This is also a form of compare-before-update. However, using a version column is usually clearer and more reliable:

- A business value can change and then return to its old value. In that case, value comparison may fail to detect intermediate updates (*ABA problem*).
- Comparing every column that needs protection makes the statement long and prone to missing columns.
- Floating-point values, string normalization, `NULL`, or timestamp precision can complicate old-value comparisons.
- A monotonically increasing version column clearly indicates that the row has undergone a managed update.

If old-value comparison is used, conditions must properly handle `NULL` and exact data types, and clearly define which columns make up the state to protect.

## 7. Using Update Timestamp or Version Number?

Some systems use `updated_at` as a token to detect updates:

```sql
UPDATE products
SET price = 110.00,
    updated_at = CURRENT_TIMESTAMP
WHERE product_id = 42
  AND updated_at = :expected_updated_at;
```

This approach can work if the precision and timestamp generation mechanism are sufficient to distinguish writes. However, timestamps have several limitations:

- Time resolution may be coarser than the update rate, causing two writes to share the same timestamp value.
- Clocks on application servers can drift if timestamps are generated in the application.
- Some database engines or statements may keep the timestamp unchanged when values do not change.
- Rounding, time zones, and type conversions can cause the returned token to differ from the stored value.

An integer counter incremented within the same update statement is usually easier to control. If using a timestamp, ensure that the new value is always distinguishable from the previous value at the actual precision of the column and database engine.

## 8. Version Control in Java/JPA Applications

ORMs can automatically implement optimistic locking based on a version field. With Jakarta Persistence/JPA, you can declare `@Version` on an entity attribute:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Version;

@Entity
public class Product {
    @Id
    private Long id;

    private String name;
    private java.math.BigDecimal price;

    @Version
    private Long version;
}
```

When the application loads a managed entity and modifies its attributes, the persistence provider uses the read version value to check during writes and increments the version upon a successful update. The generated SQL is conceptually similar to:

```sql
UPDATE products
SET price = ?, version = version + 1
WHERE product_id = ?
  AND version = ?;
```

If no row is updated because the version has changed, the provider reports an optimistic locking failure, usually via `OptimisticLockException` or a framework-wrapped exception. Depending on when it is detected, the error may surface when calling `flush()` or at transaction commit.

The application typically must roll back the transaction that encountered an optimistic locking error. Afterward, it can reload the entity in a new transaction and ask the user to resolve the conflict. Do not continue using a persistence context in an error state as if the previous operation had succeeded.

### 8.1. Note on Bulk Updates

Bulk update statements using JPQL, Criteria, or native SQL typically bypass the dirty checking mechanism of managed entities. Therefore, you should not assume that `@Version` will be applied automatically to all bulk updates.

If a bulk update requires version protection, the statement must explicitly include the version condition and version increment in the write operation, and the application must handle the affected row count. After a bulk update, the persistence context may still hold stale entities; you should refresh or clear the managed state appropriately to avoid reading stale data from memory.

## 9. Scope of Protection and What Optimistic Locking Does Not Solve

Version checking on a single row protects updates to that row based on the version read. It does not automatically protect every business rule involving multiple rows or a set of rows.

For example, the rule "there must always be at least one doctor on duty" depends on multiple rows. Two transactions can read the same set of doctors and then update two different rows. If each row has its own version column, each transaction can still update its own row successfully because the same row is not updated concurrently. The overall outcome can still violate the rule.

For multi-row invariants or conditions over a result set, also consider:

- Database constraints such as `UNIQUE`, `CHECK`, or foreign keys if the rule can be expressed as a constraint.
- Coordinating locks or range locks to serialize related operations.
- The `SERIALIZABLE` isolation level or the database engine's serialization control mechanism.
- A data design that turns a multi-row rule into a single row or resource that can be checked atomically.

Optimistic locking also does not prevent other transactions from reading committed data. It focuses on detecting updates based on stale versions. The transaction isolation level still determines which changes reads can see and which read anomalies can occur.

## 10. Common Implementation Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Forgetting `version = :expectedVersion` | Stale updates can still overwrite newer data | Include the version condition in every write path that needs protection |
| Updating data without incrementing the version | Subsequent writes can still use the old token and pass the check | Atomically increment the version in the same update statement |
| Only some services follow the version convention | Write paths that bypass the check defeat the protection | Enforce update rules in a unified write layer or via appropriate constraints |
| Not checking the affected row count | Conflicts are mistaken for success | Check update results and handle `0` rows |
| Automatically retrying with old data and the new version | Can overwrite newer changes after fetching the new token | Reload, recompute, or ask the user to resolve |
| Using a timestamp with insufficient resolution | Two updates may not produce distinct tokens | Use a version counter or guarantee resolution and uniqueness |
| Bulk updates bypassing ORM versioning | Other entities may receive stale updates | Write explicit version conditions and synchronize the persistence context |
| Protecting only individual rows while rules span multiple rows | Write skew can still occur | Use constraints, range locks, or a stronger isolation level |

In addition, do not delete and recreate a row with the same primary key while resetting the version to an older value if clients may still hold the previous token. Ensure version tokens are never reused in a way that makes a stale request appear valid.

## 11. When Should You Use Optimistic Locking?

Optimistic locking is generally suitable when:

- Many transactions read while few transactions update the same row.
- The time between reading and writing can be long, such as when a user opens a form before clicking save.
- Waiting on locks during user editing would degrade user experience or scalability.
- The application can detect conflicts and prompt for reloading, merging, or reconfirming changes.

Optimistic locking is less suitable when the same row is updated continuously, conflicts are frequent, or the business process cannot tolerate aborting and retrying. In such cases, pessimistic locking or another coordination design may be more effective.

Optimistic locking does not mean the database uses no physical locks. When executing `UPDATE`, the database engine still has to coordinate writes and may hold write locks briefly. The difference is that the application does not hold an exclusive lock from the moment of reading until the user decides to save; it checks the version at write time.

## 12. Key Takeaways

- The application reads data and stores the version token alongside the data.
- When updating, the statement uses `WHERE id = ? AND version = ?` to write only if the version still matches what was read.
- A successful update must increment the version in the same atomic operation.
- One affected row means the update succeeded; zero affected rows usually indicates the data changed or no longer exists.
- On conflict, reload and decide how to merge or retry based on the latest data; never blindly resend old values.
- All relevant write paths must follow the version rule; bulk updates and non-ORM updates must be handled explicitly.
- Row-level versioning does not automatically protect invariants spanning multiple rows or query result sets.

When reviewing an update statement, ask: **Does it verify that the row is still at the exact version the application read, and does it atomically increment the version if the update succeeds?**
