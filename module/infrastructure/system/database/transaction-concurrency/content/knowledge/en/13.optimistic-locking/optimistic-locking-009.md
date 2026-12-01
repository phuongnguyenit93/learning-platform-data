# The ABA Problem When State Returns to an Old Value

Optimistic locking generally allows multiple readers to read the same record without locking it throughout processing. When writing, the application checks whether the current data still matches the version it read. If the record has changed, the update operation is rejected to avoid overwriting a newer change.

A subtle bug arises when an application compares only the current business value. A value can change from A to B and then back to A. A stale transaction that read A will see A at write time and think the data never changed, even though two state transitions occurred in between. This is the ABA problem.

The common solution is checking a version token that changes on every update, rather than comparing only the current business value. When state transitions A → B → A, the token still advances from 7 → 8 → 9. A stale operation carrying token 7 cannot write over version 9, even though the business value is A again.

## 1. Optimistic Locking and Version Checking

Suppose an order has status `PENDING`. Two staff members open the detail page and read the record at its current version. Both can work independently in the application; when saving, each operation must verify the record was not modified by someone else.

One optimistic locking implementation uses a `version` column:

```sql
CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    status VARCHAR(30) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0
);
```

When reading, the application retrieves both the value and the version:

```sql
SELECT order_id, status, version
FROM orders
WHERE order_id = :order_id;
```

When updating, the application uses the read version as a condition:

```sql
UPDATE orders
SET status = :new_status,
    version = version + 1
WHERE order_id = :order_id
  AND version = :expected_version;
```

If the affected row count is 1, the operation updated the exact version it relied upon. If the affected row count is 0, the record may have been deleted or the version may have changed; the application must re-read and handle the conflict according to business rules.

The condition `version = :expected_version` is an atomic compare-and-update in the database. Conceptually, it is often called compare-and-swap (CAS): change only if the current value still matches the token the caller expects.

## 2. How Does ABA Happen?

Suppose an order has status `READY` and version 7. Staff member A reads the record to prepare shipment. Meanwhile, another process changes the status to `CANCELLED`, and later the order is restored back to `READY`.

Change timeline:

| Time | Actor | Status | Version |
|---|---|---|---:|
| T0 | A reads order | `READY` | 7 |
| T1 | B cancels order | `CANCELLED` | 8 |
| T2 | C restores order | `READY` | 9 |
| T3 | A submits update based on data read at T0 | `READY` | 9 |

If A only checks `status = 'READY'`, the condition still evaluates to true at T3. A can persist a decision made before the order was canceled and restored. The application missed the intermediate state-transition history.

That is the sequence:

```text
A  →  B  →  A
READY  CANCELLED  READY
```

The final value equals the initial value, yet the record is no longer in the same historical state. If business logic cares about whether "the record has changed since it was read," comparing only the current value is insufficient.

### Value-Only Check Fails

For example, the following statement can accept a stale update:

```sql
UPDATE orders
SET status = 'SHIPPED'
WHERE order_id = :order_id
  AND status = 'READY';
```

The condition only confirms that the current status is `READY`. It does not confirm that this status is still the same `READY` state that staff member A read. After `READY → CANCELLED → READY`, the condition still matches.

### Checking with Version

If A read version 7, the statement must include both the expected status and the version:

```sql
UPDATE orders
SET status = 'SHIPPED',
    version = version + 1
WHERE order_id = :order_id
  AND status = 'READY'
  AND version = 7;
```

After B and C modify the record, the current version is 9. A's statement updates zero rows because `version = 7` is no longer true. The application knows the operation relied on stale data and can reload the order to decide the next step.

## 3. Why Does Versioning Detect ABA?

A business value describes the current state. A version token describes the generation or edit count of the record. Two states can share the same business value while having different versions.

| Attribute | Before change | After A → B → A |
|---|---|---|
| `status` | `READY` | `READY` |
| `version` | 7 | 9 |
| Status comparison | Matches | Still matches |
| Version comparison | Matches 7 | Does not match 7 |

The critical requirement is that the version must change whenever any change occurs within the scope optimistic locking needs to detect. If a write path updates `status` without incrementing `version`, the token no longer reflects the full change history and ABA can return.

A version is usually a monotonically increasing integer over the record's lifecycle. The application must never reset it back to an old value, reuse previously used tokens, or omit incrementing the version on some update paths. If a record may be replaced by a new entity with the same ID, consider adding a generation/identity token to distinguish the two lifecycles.

## 4. An Example with Inventory Quantity

ABA does not happen only with status columns. Any value capable of returning to a prior value can cause the problem.

Suppose an admin screen reads an inventory quantity of 10. While the admin is viewing it, the system processes an order and then returns the stock:

```text
available_quantity = 10
        |
        | Order is confirmed
        v
available_quantity = 8
        |
        | Order is canceled, inventory is returned
        v
available_quantity = 10
```

The stale admin view still sees 10 when saving and might think the data never changed. Yet between the read and write, an order was processed and refunded; side effects such as transaction history, reservations, reports, or inventory events may have changed.

If business rules require detecting every update since the read, use a version:

```sql
UPDATE inventory
SET available_quantity = :new_quantity,
    version = version + 1
WHERE product_id = :product_id
  AND version = :expected_version;
```

The version detects the sequence of changes even when `available_quantity` returns to 10. For simple inventory deductions, an atomic conditional update remains the way to enforce the `available_quantity >= 0` invariant; the version addresses a different requirement: detecting whether data changed since the user or transaction read it.

## 5. What Kinds of Tokens Can Be Used?

### 5.1. Incrementing Version Number

This is the most common and easily verified approach:

```sql
UPDATE document
SET body = :new_body,
    version = version + 1
WHERE document_id = :id
  AND version = :expected_version;
```

Advantages include easy comparison, clock independence, and clear indication of every edit. Choose a sufficiently large data type and ensure it is never reset or overflowed within an observable lifetime.

### 5.2. Database-Managed Row Version

Some database engines provide a type or token representing a row's version. For example, SQL Server has the `rowversion` type, which automatically generates a new binary value whenever the row is updated. The application can read the token and use it in the `WHERE` condition when updating.

Engine-generated tokens reduce the risk of the application forgetting to increment the version, though scope and semantics depend on the product. Understand when the token changes, whether it works across tables, and how the ORM maps it.

### 5.3. Timestamp or `updated_at`

Using the update time as a token seems convenient, yet timestamps are not always sufficiently reliable:

- Precision may be lower than update throughput, causing two changes to share the same timestamp.
- System clocks can skew or be adjusted.
- Some applications manually set timestamps or update them only on certain write paths.
- Two equal timestamp values do not prove no intermediate change occurred.

Timestamps are useful for display or auditing, but should not be assumed safe as version tokens without proving uniqueness and update rules.

### 5.4. Content Hash

A hash identifies the current content. However, if content changes A → B → A, the hash also returns to its original value. A hash only checks content equality; it does not record that a modification took place. Therefore, a content hash alone does not solve ABA when the requirement is detecting every edit.

### 5.5. UUID or Generation Token

A new random token can be generated after every update. If tokens are never reused, it also distinguishes generations. This is useful when unpredictable tokens are desired or when records have delete-and-recreate lifecycles. In return, you must ensure all write paths replace the token properly and handle token generation within the transaction.

## 6. Deleting and Recreating with the Same ID Can Also Cause ABA

Suppose an application uses `order_id = 500` to identify an order. A client reads order 500, and then the order is deleted. A new order is created with the same ID and identical initial state.

If the client only checks `order_id` and `status`, it can mistakenly update the new entity using data read from the old lifecycle. This is an identity form of ABA: the ID and values look identical, yet the entity was replaced.

This can be handled by one of these approaches:

- Never reuse previously issued IDs.
- Use a distinct generation token or UUID for each entity lifecycle.
- Use `(id, generation)` as the logical identity and update condition.
- Initialize the version from a non-reused source when recreating a record.

Example:

```sql
UPDATE orders
SET status = :new_status,
    version = version + 1
WHERE order_id = :id
  AND generation_id = :expected_generation
  AND version = :expected_version;
```

The `generation_id` condition prevents an old client from writing to a new entity sharing the same ID. The version continues detecting changes within the same lifecycle.

## 7. All Write Paths Must Obey Versioning Together

A version column works only if every change within the protected scope updates the token. Write paths commonly missed include:

- Direct SQL from a background job.
- Bulk updates or bulk deletes via an ORM.
- Stored procedures.
- Triggers or data-sync jobs.
- Admin scripts or migrations modifying data.
- Another service writing to the same table.

For example, the following statement changes the status without incrementing the version:

```sql
UPDATE orders
SET status = 'CANCELLED'
WHERE order_id = :id;
```

If the system relies on version 7 to detect changes, this statement leaves the token at 7. A stale client carrying version 7 will fail to notice that the status was modified.

Standardize token updates in a single controllable place: standard repository update statements, ORM mechanisms, shared stored procedures, or carefully designed triggers. If using triggers, ensure the application receives the new version after updates and does not inadvertently increment the version twice.

With ORMs, optimistic locking is typically supported via a version attribute or corresponding annotation. However, bulk JPQL/SQL and native queries can bypass automatic version checks or fail to synchronize the persistence context. Read framework documentation, inspect actual generated SQL, and write tests for every update path.

## 8. ABA and Multi-Row Updates

A version on one row only detects changes to that row. It does not automatically detect all changes in a business rule spanning multiple rows.

For example, one transaction reads the status of two on-call doctors, then updates one row. Another transaction reads the same data and updates the remaining row. If each row has its own version, each transaction can still update the row it did not see change. The invariant "always at least one doctor on call" can still suffer write skew.

In this case, add a mechanism protecting the composite invariant:

- A shared version/guard row that every involved transaction must update or lock.
- A constraint capable of expressing the rule.
- Serializable isolation or an equivalent read-write dependency detection mechanism.
- An atomic update operation on an aggregate row representing the resource.

Do not confuse per-row optimistic locking with full transaction serializability. A version token resolves conflicts within the scope represented by that token; multi-row invariants require a sufficiently broad coordination scope.

## 9. Handling When Compare-and-Swap Updates Zero Rows

When a version-conditioned update returns an affected row count of 0, the application must determine the appropriate cause:

1. The record no longer exists.
2. The record was already updated by another transaction.
3. The generation token no longer matches because the record was replaced.
4. A business condition such as current status is no longer true.

Do not automatically resend the same command with the new version while keeping the old decision intact. Doing so turns conflict detection into a blind overwrite. The right workflow is usually reloading the record, showing the diff or re-evaluating business conditions, and asking the user to confirm or make a fresh decision.

For example, if staff member A wanted to transition an order to `SHIPPED` while the order was canceled and restored, reloading the new version does not mean the old shipping action is automatically valid. The application must re-check current state transition rules and the actor's permissions.

If business rules allow automatic retries, re-run the entire transaction with fresh data, limit attempt counts, and ensure external side effects are not duplicated. If the conflict requires human resolution, return an explicit conflict result.

## 10. Principles for Safe Version Token Design

- Change the version within the same transaction as business data changes.
- Every write path within the optimistic locking scope must increment or replace the token.
- Never reset the version to an older value within the same record lifecycle.
- Choose a data type large enough to prevent overflow or token reuse.
- Use a generation token when IDs can be reused for a new entity.
- Do not assume timestamps or content hashes are ABA-proof tokens.
- Check the affected row count of conditional `UPDATE` statements.
- On conflict, reload and re-evaluate business rules; never blindly retry stale decisions.
- Protect multi-row invariants with a multi-row coordination mechanism.

## 11. How to Test the ABA Problem

A test must construct the exact sequence of changes and retain the old token:

1. Create an order in `READY` status, version 7.
2. Transaction or client A reads `READY`, version 7, and pauses.
3. Client B changes status to `CANCELLED`, increments version to 8, and commits.
4. Client C restores status to `READY`, increments version to 9, and commits.
5. Client A attempts to update based on `READY` status and version 7.
6. Verify a status-only comparison statement would match, whereas a version-comparison statement updates 0 rows.
7. Verify the application returns a conflict or reloads to re-evaluate state.

Test pseudocode:

```text
initial = createOrder(status = READY, version = 7)

staleView = clientA.read(initial.id)       // READY, 7

clientB.update(READY -> CANCELLED)         // version 8
clientC.update(CANCELLED -> READY)         // version 9

affected = clientA.compareAndSwap(
    id = initial.id,
    expectedVersion = staleView.version,
    newStatus = SHIPPED
)

assert affected == 0
assert database.status == READY
assert database.version == 9
```

Additional tests should cover bulk updates, background-job write paths, delete-and-recreate with the same ID, versions near data type limits, and two clients updating concurrently from one version. Testing only two clients writing to a row once does not prove the system handles ABA.

## 12. Checklist Before Using Optimistic Locking

- [ ] The application stores both business values and the version/generation token on read.
- [ ] Write statements verify the read token and update the token in the same atomic operation.
- [ ] An A → B → A sequence still changes the token.
- [ ] No write path silently modifies data while bypassing the token.
- [ ] Bulk updates, native SQL, stored procedures, and background jobs have been reviewed.
- [ ] Reused IDs have a generation token or a policy forbidding ID reuse.
- [ ] The application checks the affected row count and handles conflicts explicitly.
- [ ] Retries reload and re-evaluate business logic instead of blindly resending old decisions.
- [ ] Multi-row invariants have protection mechanisms at the appropriate scope.
- [ ] ABA tests exist with two or more overlapping clients/transactions.

ABA reminds us that two states with equal values are not necessarily the same data version. Optimistic locking must verify change history via a version or generation token, not merely compare current state. When tokens are updated consistently across all write paths and applications handle conflicts by re-evaluating business rules, a change returning to an old value cannot trick a write operation using stale data.
